"""Skip re-verifying a ready version request whose inputs are all unchanged.

The collector replays every registered request on every sweep: it rereads
each request's evidence from the storage disk, rehashes it and rescoring its
alignments, about two seconds per established request. On the slow storage
disk that kept the disk busy all day although nearly every result is the
same as the sweep before.

A request's result is a function of the request, the files and directory
listings its verification touches, and the collector's own code. While a
request is verified, every path it opens, stats or lists is recorded. After
a successful verification the memo keeps each path's identity (device,
inode, type and, for anything but a directory, size, mtime and ctime), each
listing's names, and the digest of every loaded repository module. The next
sweep reuses the result only if all of those, the request file and the ready
file are exactly as recorded; any change, missing file or unreadable memo
means an ordinary full verification. Every memo also expires after about a
day, so each request is still fully replayed daily.

Merging a request's result into its ready file only ever appends, so even a
missed change could only delay a new observation, never alter a published
one.
"""
import hashlib
import json
import os
import stat
import sys
import tempfile
import time
import zlib
from contextlib import contextmanager
from pathlib import Path

SCHEMA = "ivanka.version-publication.collect-memo.v1"
RECHECK_SECONDS = 24 * 3600
SPREAD_SECONDS = 6 * 3600
ROOT = Path(__file__).resolve().parents[2]

_REAL_STAT = os.stat
_REAL_LSTAT = os.lstat
_active = None
_hook_installed = False


class Recorder:
    def __init__(self):
        self.paths = set()
        self.listed = set()
        self.usable = True

    def add(self, path, into):
        if isinstance(path, int):
            return  # an open descriptor: its file was recorded when opened
        if not isinstance(path, (str, bytes, os.PathLike)):
            self.usable = False
            return
        into.add(os.path.abspath(os.fsdecode(path)))


def _audit(event, args):
    rec = _active
    if rec is None:
        return
    if event == "open":
        rec.add(args[0], rec.paths)
    elif event in ("os.listdir", "os.scandir"):
        rec.add("." if args[0] is None else args[0], rec.listed)
    elif event in ("os.mkdir", "os.remove", "os.rmdir", "os.chmod", "os.utime",
                   "os.truncate", "shutil.copyfile", "shutil.rmtree"):
        rec.add(args[0], rec.paths)
    elif event in ("os.rename", "os.link", "os.symlink"):
        rec.add(args[0], rec.paths)
        rec.add(args[1], rec.paths)
    elif event == "subprocess.Popen":
        # Git metadata is read for labels the append-only merge keeps from
        # the first observation. Any other program's reads are not visible.
        argv = list(args[1] or ())
        if not argv or os.path.basename(os.fsdecode(argv[0])) != "git":
            rec.usable = False


def _stat(path, *args, **kwargs):
    rec = _active
    if rec is not None:
        if kwargs.get("dir_fd") is not None:
            rec.usable = False
        else:
            rec.add(path, rec.paths)
    return _REAL_STAT(path, *args, **kwargs)


def _lstat(path, *args, **kwargs):
    rec = _active
    if rec is not None:
        if kwargs.get("dir_fd") is not None:
            rec.usable = False
        else:
            rec.add(path, rec.paths)
    return _REAL_LSTAT(path, *args, **kwargs)


@contextmanager
def recording():
    """Record every path touched inside the block (single-threaded collector)."""
    global _active, _hook_installed
    if not _hook_installed:
        sys.addaudithook(_audit)
        _hook_installed = True
    rec = Recorder()
    previous = _active
    _active = rec
    os.stat, os.lstat = _stat, _lstat
    try:
        yield rec
    finally:
        os.stat, os.lstat = _REAL_STAT, _REAL_LSTAT
        _active = previous


def identity(path):
    try:
        info = _REAL_LSTAT(path)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as exc:
        return ["error", exc.errno]
    mode = stat.S_IFMT(info.st_mode)
    out = [mode, info.st_dev, info.st_ino]
    if not stat.S_ISDIR(info.st_mode):
        out += [info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns]
    if stat.S_ISLNK(info.st_mode):
        try:
            out += [os.readlink(path), identity(os.path.realpath(path))]
        except OSError as exc:
            out += ["error", exc.errno]
    return out


def listing(path):
    """A digest of a directory's names: a large folder stays a short memo entry."""
    try:
        names = sorted(os.listdir(path))
    except OSError as exc:
        return ["error", exc.errno]
    return hashlib.sha256("\0".join(names).encode("utf-8", "surrogateescape")).hexdigest()


def _file_digest(path, cache):
    if path not in cache:
        try:
            cache[path] = hashlib.sha256(Path(path).read_bytes()).hexdigest()
        except OSError:
            cache[path] = None
    return cache[path]


def code_manifest(cache):
    """Digests of every loaded module of this repository, and the interpreter."""
    files = {}
    for module in list(sys.modules.values()):
        name = getattr(module, "__file__", None)
        if not name:
            continue
        path = os.path.abspath(name)
        if path.startswith(str(ROOT) + os.sep) and path.endswith(".py"):
            files[os.path.relpath(path, ROOT)] = _file_digest(path, cache)
    return {"python": sys.version, "files": dict(sorted(files.items()))}


class Memo:
    """Per-sweep access to the memo folder beside the registry's ready files."""

    def __init__(self, registry, *, now=None):
        self.folder = Path(registry) / "collect-memo"
        self.now = time.time() if now is None else now
        self._code = {}
        self._manifests = {}
        self._digests = {}

    def _path(self, request):
        return self.folder / (request.stem + ".json.z")

    def _manifest_path(self, digest):
        return self.folder / "code" / (digest + ".json")

    def _code_matches(self, digest):
        if digest not in self._code:
            ok = False
            try:
                raw = self._manifest_path(digest).read_bytes()
                if hashlib.sha256(raw).hexdigest() == digest:
                    manifest = json.loads(raw)
                    ok = (manifest["python"] == sys.version and all(
                        _file_digest(str(ROOT / rel), self._digests) == sha
                        for rel, sha in manifest["files"].items()))
            except (OSError, ValueError, KeyError, TypeError):
                ok = False
            self._code[digest] = ok
        return self._code[digest]

    def fresh(self, request, target):
        """The recorded result still holds, or None: verify in full."""
        try:
            memo = json.loads(zlib.decompress(self._path(request).read_bytes()))
            if memo.get("schema") != SCHEMA:
                return None
            spread = int(hashlib.sha256(request.stem.encode()).hexdigest()[:8], 16)
            age = self.now - memo["verified_at"]
            if not 0 <= age < RECHECK_SECONDS + spread % SPREAD_SECONDS:
                return None
            if (identity(str(request)) != memo["request"]
                    or identity(str(target)) != memo["ready"]
                    or not self._code_matches(memo["code"])):
                return None
            for path, value in memo["inputs"].items():
                if identity(path) != value:
                    return None
            for path, (value, names) in memo["listings"].items():
                if identity(path) != value or listing(path) != names:
                    return None
            return memo["cases"]
        except (OSError, ValueError, KeyError, TypeError, zlib.error):
            return None

    def forget(self, request):
        try:
            self._path(request).unlink(missing_ok=True)
        except OSError:
            pass

    def save(self, request, target, rec, cases):
        """Keep what a successful verification touched; never fatal."""
        try:
            if not rec.usable:
                self.forget(request)
                return
            self.folder.mkdir(mode=0o700, exist_ok=True)
            manifest = json.dumps(code_manifest(self._digests), sort_keys=True).encode()
            digest = hashlib.sha256(manifest).hexdigest()
            if digest not in self._manifests:
                code = self._manifest_path(digest)
                code.parent.mkdir(mode=0o700, exist_ok=True)
                if not code.exists():
                    _write(code, manifest)
                self._manifests[digest] = True
            own = {str(request), str(target)}
            listed = sorted(rec.listed)
            memo = {"schema": SCHEMA, "verified_at": self.now, "cases": cases,
                    "request": identity(str(request)), "ready": identity(str(target)),
                    "code": digest,
                    "inputs": {p: identity(p) for p in sorted(rec.paths - own)},
                    "listings": {p: [identity(p), listing(p)] for p in listed}}
            _write(self._path(request), zlib.compress(json.dumps(memo).encode(), 6))
        except (OSError, ValueError, TypeError):
            self.forget(request)


def _write(path, data):
    """Replace a cache file whole; a lost memo only means a full verification."""
    fd, tmp = tempfile.mkstemp(prefix="." + path.name + ".", suffix=".pending", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.replace(tmp, path)
    finally:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
