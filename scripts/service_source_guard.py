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

SCHEMA = "ivanka.service-source-manifest.v1"
STATUS_SCHEMA = "ivanka.service-source-status.v1"
COMMIT = re.compile(r"[a-f0-9]{40}")
DIGEST = re.compile(r"[a-f0-9]{64}")
CHUNK = 1024 * 1024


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
                                   "entries": document["entries"]}))


def checked_source(source):
    source = Path(source)
    if not source.is_absolute() or source.is_symlink() or not source.is_dir():
        raise SourceMismatch("source must be an absolute real directory")
    if source.resolve() != source:
        raise SourceMismatch("source path is not canonical")
    return source


def outside(path, source, what):
    path = Path(path).absolute()
    resolved = path.resolve()
    if resolved == source or source in resolved.parents:
        raise SourceMismatch(what + " must be outside the guarded source")
    return path


def git_head(source):
    """Return the checkout HEAD, or a stable unavailable reason."""
    try:
        result = subprocess.run(
            ["git", "-C", str(source), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=60,
            env={**os.environ, "LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0"})
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, "unavailable: " + type(exc).__name__
    if result.returncode != 0:
        lines = (result.stderr or result.stdout).strip().splitlines()
        return None, "unavailable: " + (lines[0][:160] if lines else "git failed")
    head = result.stdout.strip()
    if not COMMIT.fullmatch(head):
        return None, "unavailable: malformed git HEAD"
    return head, "head_verified"


def entries(source):
    """Yield every source entry except the root git metadata, path-sorted."""
    source = checked_source(source)
    found = []
    for current, directories, files in os.walk(source, topdown=True, followlinks=False):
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
            yield {"path": relative, "type": "directory", "mode": info.st_mode & 0o777}
        elif kind == "symlink":
            yield {"path": relative, "type": "symlink", "target": target}
        else:
            before = (info.st_size, info.st_mtime_ns, info.st_ino)
            value = digest_file(path)
            after = path.lstat()
            if before != (after.st_size, after.st_mtime_ns, after.st_ino):
                raise SourceMismatch("source changed while hashing: " + relative)
            yield {"path": relative, "type": "file", "mode": info.st_mode & 0o777,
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
    document = {"schema": SCHEMA, "pin": pin, "entries": list(entries(source))}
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
            or set(document) != {"schema", "pin", "entries", "identity_sha256"}
            or document["schema"] != SCHEMA
            or not isinstance(document["pin"], str) or not COMMIT.fullmatch(document["pin"])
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
                    or not isinstance(entry["mode"], int)
                    or not DIGEST.fullmatch(str(entry["sha256"]))):
                raise SourceMismatch("source manifest has an invalid file entry")
        elif entry["type"] == "symlink":
            if set(entry) != {"path", "type", "target"} or not isinstance(entry["target"], str):
                raise SourceMismatch("source manifest has an invalid symlink entry")
        elif set(entry) != {"path", "type", "mode"} or not isinstance(entry["mode"], int):
            raise SourceMismatch("source manifest has an invalid directory entry")
    return document, digest_bytes(raw)


def verify(source, manifest, expected_sha256=None):
    source = checked_source(source)
    document, manifest_sha256 = load_manifest(manifest, expected_sha256)
    head, git_state = git_head(source)
    if head is not None and head != document["pin"]:
        raise SourceMismatch("checkout HEAD differs from the pinned source")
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
    try:
        source = checked_source(options.source)
        if status is not None:
            outside(status, source, "status document")
        if options.action == "capture":
            outside(options.out, source, "source manifest")
            document = capture(source, options.pin)
            temporary = options.out.with_name(options.out.name + ".new")
            temporary.write_bytes(canonical(document) + b"\n")
            os.replace(temporary, options.out)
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
        if status is not None:
            try:
                write_status(status, status_document(options.source, "failed",
                                                     error=reason))
            except OSError as status_exc:
                reason += "; status write failed: " + str(status_exc)
        print("SERVICE_SOURCE_FAILED", reason, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
