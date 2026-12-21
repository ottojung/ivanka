"""Preserve untracked debris so the neutral publisher checkout can proceed.

The publisher executes recovery and publication code only from a checkout
whose tracked source is exactly the merged branch tip, so it refuses tracked
modifications. Untracked paths are not source at all, yet the preflight
refuses them before the service can reset the checkout: one stray build
artifact wedges publication forever. Move those paths, never delete them,
into an immutable quarantine with a content manifest. Tracked changes and
anything that is not a regular file or symlink still fail closed.

The quarantine destination must be outside the repository. Every moved path
keeps its relative name, and the manifest records the repository HEAD, the
original mode, size, mtime and content digest (or symlink target) so the
debris can be audited or restored exactly.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys
from datetime import datetime, timezone

SCHEMA = "ivanka.publisher-checkout-quarantine.v1"
# Generated publication assets are legitimate untracked files. Keep this
# equal to publisher_transaction.ASSETS; a test enforces the equality.
GENERATED_ASSETS = frozenset("site/bench/data/" + name for name in (
    "runs.json", "runs.json.gz", "assembler-evidence.json",
    "mapping-diagnostics.json", "live-fork-attestation.json",
    "resource-policy.json", "container-image-ids.json"))


class TrackedChanges(Exception):
    """The checkout carries source modifications, which are never moved."""


class Unsafe(Exception):
    """The checkout or destination cannot be handled without a guess."""


def _git(repo, *args):
    return subprocess.check_output(
        ["git", "-C", str(repo), *args], stderr=subprocess.STDOUT,
        env={**os.environ, "LC_ALL": "C"})


def _entries(repo):
    """Yield ``(code, path)`` from porcelain v1 NUL output.

    Rename and copy records carry a second NUL field (the original path).
    It is consumed here so a name beginning with ``??`` can never be
    mistaken for an untracked record.
    """
    raw = _git(repo, "status", "--porcelain=v1", "-z",
               "--untracked-files=all")
    fields = raw.split(b"\0")
    index = 0
    while index < len(fields):
        item = fields[index]
        index += 1
        if not item:
            continue
        if len(item) < 4 or item[2:3] != b" ":
            raise Unsafe("ambiguous git status record")
        code, path = item[:2], item[3:]
        if code[:1] in (b"R", b"C") or code[1:2] in (b"R", b"C"):
            if index >= len(fields):
                raise Unsafe("truncated rename record")
            index += 1
        yield code, os.fsdecode(path)


def classify(repo):
    """Return ``(tracked, untracked)`` path records for one checkout.

    ``tracked`` excludes the generated publication assets that the publisher
    already owns through its transaction journal; every other tracked change
    is source drift. ``untracked`` likewise omits those exact assets, which
    are legitimate untracked publication files.
    """
    tracked, untracked = [], []
    for code, path in _entries(repo):
        if code == b"??":
            if path not in GENERATED_ASSETS:
                untracked.append(path)
        elif path in GENERATED_ASSETS and code in (b" M", b"M ", b"MM"):
            continue
        else:
            tracked.append((code.decode(), path))
    return tracked, untracked


def _real_directory(path):
    return (not path.is_symlink() and path.is_dir())


def _checked_repo(repo):
    repo = Path(repo)
    if not repo.is_absolute() or repo.is_symlink() or not _real_directory(repo):
        raise Unsafe("repository must be an absolute real directory")
    if repo.resolve() != repo:
        raise Unsafe("repository path is not canonical")
    return repo


def _checked_destination(repo, destination):
    destination = Path(destination)
    if not destination.is_absolute():
        raise Unsafe("quarantine destination must be absolute")
    if destination.is_symlink():
        raise Unsafe("quarantine destination is a symlink")
    # Compare the fully resolved location, not the lexical path: a component
    # such as ``missing/..`` normalizes back into the repository.
    resolved = destination.resolve()
    if resolved == repo or repo in resolved.parents:
        raise Unsafe("quarantine destination is inside the repository")
    probe = destination
    while not probe.exists() and not probe.is_symlink():
        if probe.parent == probe:
            raise Unsafe("quarantine destination has no real ancestor")
        probe = probe.parent
    if probe.is_symlink() or not _real_directory(probe):
        raise Unsafe("quarantine destination ancestor is not a directory")
    if probe.resolve() != probe:
        raise Unsafe("quarantine destination ancestor is not canonical")
    if destination.exists():
        raise Unsafe("quarantine destination already exists")
    return destination


def _entry(repo, path):
    """Describe one untracked path after proving its parent chain is real."""
    relative = PurePosixPath(path)
    if (relative.is_absolute() or not relative.parts
            or any(part in ("", ".", "..") for part in relative.parts)):
        raise Unsafe("untracked path is not a normalized relative path")
    parent = repo
    for part in relative.parts[:-1]:
        parent = parent / part
        if parent.is_symlink() or not _real_directory(parent):
            raise Unsafe("untracked path has a non-directory parent")
    source = repo.joinpath(*relative.parts)
    info = source.lstat()
    record = {"path": path, "mode": stat.S_IMODE(info.st_mode),
              "size": info.st_size, "mtime_ns": info.st_mtime_ns}
    if stat.S_ISREG(info.st_mode):
        record["kind"] = "file"
        record["sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    elif stat.S_ISLNK(info.st_mode):
        record["kind"] = "symlink"
        record["link_target"] = os.readlink(source)
    else:
        raise Unsafe("untracked path is not a regular file or symlink")
    record["identity"] = [info.st_dev, info.st_ino]
    return source, record


def _write_manifest(destination, document):
    blob = (json.dumps(document, indent=2, sort_keys=True) + "\n").encode()
    temporary = destination / (".manifest." + os.urandom(8).hex())
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(blob)
            stream.flush()
            os.fsync(stream.fileno())
        os.rename(temporary, destination / "manifest.json")
        directory = os.open(destination, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if temporary.exists():
            temporary.unlink()
    return destination / "manifest.json"


def quarantine(repo, destination, *, now=None):
    """Move untracked checkout debris into ``destination``.

    Returns the manifest path, or ``None`` when there is nothing to move.
    Raises :class:`TrackedChanges` without any mutation when tracked source
    is modified, and :class:`Unsafe` when the paths cannot be handled
    exactly. A move is a rename: the destination must be on the same
    filesystem, and a failure leaves the source in place.
    """
    repo = _checked_repo(repo)
    destination = _checked_destination(repo, destination)
    tracked, untracked = classify(repo)
    if tracked:
        raise TrackedChanges(tracked)
    if not untracked:
        return None
    head = _git(repo, "rev-parse", "HEAD").decode().strip()
    described = [_entry(repo, path) for path in sorted(untracked)]
    destination.mkdir(mode=0o700, parents=True)
    entries = []
    for source, record in described:
        identity = record.pop("identity")
        target = destination.joinpath(*PurePosixPath(record["path"]).parts)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if target.exists() or target.is_symlink():
            raise Unsafe("quarantine target already exists")
        os.rename(source, target)
        moved = target.lstat()
        if [moved.st_dev, moved.st_ino] != identity:
            raise Unsafe("quarantined path identity changed")
        entries.append(record)
    at_utc = (now or (lambda: datetime.now(timezone.utc)))()
    document = {"schema": SCHEMA,
                "at_utc": at_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "repository": str(repo), "head": head,
                "destination": str(destination), "entries": entries}
    return _write_manifest(destination, document)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    move = commands.add_parser("quarantine")
    move.add_argument("--repo", type=Path, required=True)
    move.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        manifest = quarantine(args.repo, args.destination)
    except TrackedChanges as exc:
        print(json.dumps({"schema": SCHEMA, "tracked_changes":
                          [list(item) for item in exc.args[0]]}, sort_keys=True))
        return 3
    except (OSError, Unsafe, ValueError) as exc:
        print(json.dumps({"schema": SCHEMA, "error": str(exc)},
                         sort_keys=True))
        return 4
    print(json.dumps({"schema": SCHEMA,
                      "manifest": None if manifest is None else str(manifest),
                      "quarantined": (0 if manifest is None else
                                      len(json.loads(
                                          manifest.read_bytes())["entries"]))},
                     sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
