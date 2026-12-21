"""Verify a supervised service checkout by exact content, not only by git.

A service run script pins the source it executes with ``git rev-parse HEAD``.
That works for an ordinary clone, but a linked worktree keeps its objects and
HEAD in the parent repository: when the parent is unavailable, every git
command fails and the service can never start even though its working tree is
intact. This guard records the exact files of a pinned checkout in a manifest
and verifies them directly. Git metadata is used as an additional check when
it is readable; it is not required. A mismatch, an extra path or a missing
path fails closed, and an optional durable status document records the result
so a repeated service failure stays observable.

The manifest and the status document are written outside the guarded source.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

SCHEMA = "ivanka.service-source-manifest.v2"
STATUS_SCHEMA = "ivanka.service-source-status.v1"
COMMIT = re.compile(r"[a-f0-9]{40}")
DIGEST = re.compile(r"[a-f0-9]{64}")
CHUNK = 1024 * 1024


def valid_mode(value):
    return type(value) is int and 0 <= value <= 0o7777


class SourceMismatch(Exception):
    """The checkout does not match the pinned manifest."""


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def digest_bytes(data):
    return hashlib.sha256(data).hexdigest()


def digest_file(path):
    value = hashlib.sha256()
    with open(path, "rb") as stream:
        while True:
            block = stream.read(CHUNK)
            if not block:
                return value.hexdigest()
            value.update(block)


def canonical(document):
    return json.dumps(document, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode()


def identity(document):
    """Digest of the authenticated fields, independent of JSON formatting."""
    return digest_bytes(canonical({"schema": document["schema"],
                                   "pin": document["pin"],
                                   "root_mode": document["root_mode"],
                                   "entries": document["entries"]}))


def checked_source(source):
    source = Path(source)
    if not source.is_absolute() or source.is_symlink() or not source.is_dir():
        raise SourceMismatch("source must be an absolute real directory")
    if source.resolve() != source:
        raise SourceMismatch("source path is not canonical")
    return source


def outside(path, source, what):
    """Return the absolute path only if neither its spelling nor its
    resolved location is inside the guarded source.

    Checking only the resolved location would accept a symlink that lives
    inside the source and points outside; the later write would then
    replace that symlink inside the source.
    """
    path = Path(path).absolute()
    for candidate in (path, path.resolve()):
        if candidate == source or source in candidate.parents:
            raise SourceMismatch(what + " must be outside the guarded source")
    return path


def git_head(source):
    """Return the checkout HEAD, or a stable unavailable reason.

    ``git -C`` searches parent directories, so a source without its own git
    metadata could otherwise borrow an enclosing repository's HEAD. Only the
    repository rooted exactly at the source counts as metadata for it.
    """
    try:
        result = subprocess.run(
            ["git", "-C", str(source), "rev-parse", "--show-toplevel", "HEAD"],
            capture_output=True, text=True, timeout=60,
            env={**os.environ, "LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0"})
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, "unavailable: " + type(exc).__name__
    if result.returncode != 0:
        lines = (result.stderr or result.stdout).strip().splitlines()
        return None, "unavailable: " + (lines[0][:160] if lines else "git failed")
    lines = result.stdout.strip().splitlines()
    head = lines[-1] if lines else ""
    if len(lines) != 2 or Path(lines[0]).resolve() != source.resolve() or not COMMIT.fullmatch(head):
        return None, "unavailable: no git metadata rooted at the source"
    return head, "head_verified"


def entries(source):
    """Yield every source entry except the root git metadata, path-sorted."""
    source = checked_source(source)

    def unreadable(error):
        raise SourceMismatch("cannot read source tree: " + str(error))

    found = []
    for current, directories, files in os.walk(source, topdown=True,
                                               followlinks=False, onerror=unreadable):
        current = Path(current)
        directories.sort()
        files.sort()
        if current == source and ".git" in directories:
            directories.remove(".git")
        if current == source and ".git" in files:
            files.remove(".git")
        for name in directories:
            path = current / name
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode):
                found.append(("symlink", path, info, os.readlink(path)))
            else:
                found.append(("directory", path, info, None))
        for name in files:
            path = current / name
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode):
                found.append(("symlink", path, info, os.readlink(path)))
            elif stat.S_ISREG(info.st_mode):
                found.append(("file", path, info, None))
            else:
                raise SourceMismatch("unsupported special file: " + str(path))
    for kind, path, info, target in sorted(found, key=lambda item: os.fsencode(str(item[1].relative_to(source)))):
        relative = path.relative_to(source).as_posix()
        if kind == "directory":
            yield {"path": relative, "type": "directory", "mode": info.st_mode & 0o7777}
        elif kind == "symlink":
            yield {"path": relative, "type": "symlink", "target": target}
        else:
            before = (info.st_size, info.st_mtime_ns, info.st_ino)
            try:
                value = digest_file(path)
            except OSError as exc:
                raise SourceMismatch("cannot read source file: "
                                     + relative + ": " + str(exc)) from exc
            after = path.lstat()
            if before != (after.st_size, after.st_mtime_ns, after.st_ino):
                raise SourceMismatch("source changed while hashing: " + relative)
            yield {"path": relative, "type": "file", "mode": info.st_mode & 0o7777,
                   "size": info.st_size, "sha256": value}


def capture(source, pin=None):
    source = checked_source(source)
    head, _ = git_head(source)
    if pin is None:
        pin = head
    if not isinstance(pin, str) or not COMMIT.fullmatch(pin):
        raise SourceMismatch("an exact 40-character pin is required when git HEAD is unavailable")
    if head is not None and head != pin:
        raise SourceMismatch("checkout HEAD differs from the requested pin")
    document = {"schema": SCHEMA, "pin": pin,
                "root_mode": source.stat().st_mode & 0o7777,
                "entries": list(entries(source))}
    document["identity_sha256"] = identity(document)
    return document


def load_manifest(path, expected_sha256=None):
    path = Path(path)
    raw = path.read_bytes()
    if expected_sha256 is not None:
        if not DIGEST.fullmatch(expected_sha256) or digest_bytes(raw) != expected_sha256:
            raise SourceMismatch("source manifest file digest differs from the pinned digest")
    try:
        document = json.loads(raw)
    except (ValueError, UnicodeDecodeError) as exc:
        raise SourceMismatch("source manifest is not valid JSON") from exc
    if (not isinstance(document, dict)
            or set(document) != {"schema", "pin", "root_mode", "entries", "identity_sha256"}
            or document["schema"] != SCHEMA
            or not isinstance(document["pin"], str) or not COMMIT.fullmatch(document["pin"])
            or not valid_mode(document["root_mode"])
            or not isinstance(document["entries"], list)
            or not isinstance(document["identity_sha256"], str)):
        raise SourceMismatch("source manifest has an invalid shape")
    if identity(document) != document["identity_sha256"]:
        raise SourceMismatch("source manifest identity digest is inconsistent")
    seen = set()
    for entry in document["entries"]:
        if (not isinstance(entry, dict) or not isinstance(entry.get("path"), str)
                or entry.get("type") not in ("file", "directory", "symlink")
                or entry["path"] in seen or entry["path"] == ".git"
                or entry["path"].startswith(".git/") or entry["path"].startswith("/")
                or ".." in entry["path"].split("/")):
            raise SourceMismatch("source manifest has an invalid entry")
        seen.add(entry["path"])
        if entry["type"] == "file":
            if (set(entry) != {"path", "type", "mode", "size", "sha256"}
                    or not isinstance(entry["size"], int) or entry["size"] < 0
                    or not valid_mode(entry["mode"])
                    or not DIGEST.fullmatch(str(entry["sha256"]))):
                raise SourceMismatch("source manifest has an invalid file entry")
        elif entry["type"] == "symlink":
            if set(entry) != {"path", "type", "target"} or not isinstance(entry["target"], str):
                raise SourceMismatch("source manifest has an invalid symlink entry")
        elif set(entry) != {"path", "type", "mode"} or not valid_mode(entry["mode"]):
            raise SourceMismatch("source manifest has an invalid directory entry")
    return document, digest_bytes(raw)


def verify(source, manifest, expected_sha256=None):
    source = checked_source(source)
    document, manifest_sha256 = load_manifest(manifest, expected_sha256)
    head, git_state = git_head(source)
    if head is not None and head != document["pin"]:
        raise SourceMismatch("checkout HEAD differs from the pinned source")
    if source.stat().st_mode & 0o7777 != document["root_mode"]:
        raise SourceMismatch("source root mode differs from the pinned source")
    expected = {entry["path"]: entry for entry in document["entries"]}
    actual = {entry["path"]: entry for entry in entries(source)}
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    changed = sorted(path for path in set(expected) & set(actual)
                     if expected[path] != actual[path])
    if missing or extra or changed:
        detail = []
        for label, values in (("missing", missing), ("extra", extra),
                              ("changed", changed)):
            if values:
                detail.append(label + "=" + ",".join(values[:5])
                              + ("..." if len(values) > 5 else ""))
        raise SourceMismatch("source content differs: " + " ".join(detail))
    return {"pin": document["pin"], "identity_sha256": document["identity_sha256"],
            "manifest_sha256": manifest_sha256, "git_state": git_state,
            "entries": len(actual)}


def write_status(path, document):
    path = Path(path).absolute()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".source-status-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(canonical(document) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def status_document(source, state, *, pin=None, manifest_sha256=None,
                    identity_sha256=None, git_state=None, entries=None,
                    error=None):
    return {"schema": STATUS_SCHEMA, "state": state,
            "source": str(Path(source).absolute()), "pin": pin,
            "manifest_sha256": manifest_sha256,
            "identity_sha256": identity_sha256, "git_state": git_state,
            "entries": entries, "checked_at": utc_now(), "error": error}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="action", required=True)
    capture_parser = sub.add_parser("capture", help="record a pinned checkout")
    capture_parser.add_argument("--source", type=Path, required=True)
    capture_parser.add_argument("--out", type=Path, required=True)
    capture_parser.add_argument("--pin")
    verify_parser = sub.add_parser("verify", help="verify a checkout exactly")
    verify_parser.add_argument("--source", type=Path, required=True)
    verify_parser.add_argument("--manifest", type=Path, required=True)
    verify_parser.add_argument("--manifest-sha256")
    verify_parser.add_argument("--status", type=Path)
    options = parser.parse_args(argv)
    status = getattr(options, "status", None)
    status_allowed = False
    try:
        source = checked_source(options.source)
        if status is not None:
            outside(status, source, "status document")
            status_allowed = True
        if options.action == "capture":
            outside(options.out, source, "source manifest")
            document = capture(source, options.pin)
            options.out.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            fd, name = tempfile.mkstemp(prefix=".source-manifest-", dir=options.out.parent)
            temporary = Path(name)
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(canonical(document) + b"\n")
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, options.out)
                descriptor = os.open(options.out.parent, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(descriptor)
                finally:
                    os.close(descriptor)
            finally:
                temporary.unlink(missing_ok=True)
            print("SERVICE_SOURCE_CAPTURED", document["pin"],
                  document["identity_sha256"], len(document["entries"]))
            return 0
        report = verify(source, options.manifest, options.manifest_sha256)
        if status is not None:
            write_status(status, status_document(source, "verified", **report))
        print("SERVICE_SOURCE_OK", report["pin"], report["identity_sha256"],
              report["git_state"], report["entries"])
        return 0
    except (SourceMismatch, OSError, ValueError) as exc:
        reason = str(exc) or type(exc).__name__
        if status_allowed:
            try:
                write_status(status, status_document(options.source, "failed",
                                                     error=reason))
            except OSError as status_exc:
                reason += "; status write failed: " + str(status_exc)
        print("SERVICE_SOURCE_FAILED", reason, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
