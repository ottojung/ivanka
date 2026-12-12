"""Resolve immutable verified sibling registry versions for metric readback.

The alignment publisher maintains a content-addressed history and advances
its latest pointer only after successful signed publication. Never change
the pins of an existing proof merely because that pointer has advanced.
"""
from copy import copy
import gzip
import fcntl
import hashlib
import os
import tempfile
from pathlib import Path
import re
import shutil
import stat

from .read_metrics_sidecar import SiblingRegistry

SHA = re.compile(r"[0-9a-f]{64}")


def _raw_version(directory, pin):
    """Read either immutable representation, tolerating atomic cold cutover."""
    raw = directory / ("registry-" + pin + ".json")
    cold = raw.with_suffix(".json.gz")
    for path in (raw, cold):
        if path.is_symlink():
            raise ValueError("unsafe registry version")
        try:
            with path.open("rb") as stream:
                blob = stream.read()
                # The digest proves the returned bytes even when the source
                # was unlinked after open. Use the post-read identity for
                # future change detection.
                st = os.fstat(stream.fileno())
        except FileNotFoundError:
            continue
        data = gzip.decompress(blob) if path == cold else blob
        if hashlib.sha256(data).hexdigest() != pin:
            raise ValueError("registry digest differs")
        return data, path, _identity(st)
    raise ValueError("verified registry version unavailable")


def _identity(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


OWNED_PREFIX = "ivanka-registry-owned-"


def sweep_owned(parent):
    """Remove only crashed owners' private readbacks, never legacy directories."""
    parent = Path(parent).resolve(strict=True)
    removed = 0
    for directory in parent.glob(OWNED_PREFIX + "*"):
        try:
            st = directory.lstat()
            if (not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid()
                    or stat.S_IMODE(st.st_mode) != 0o700):
                continue
            lock = directory / "owner.lock"
            fd = os.open(lock, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            try:
                locked = os.fstat(fd)
                if (not stat.S_ISREG(locked.st_mode) or locked.st_uid != os.getuid()
                        or locked.st_nlink != 1):
                    continue
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    continue
                if (not os.path.samestat(st, directory.lstat())
                        or not os.path.samestat(locked, lock.lstat())):
                    continue
                # The only allowed payload is a private verified-registry
                # readback (including an interrupted write of it).
                entries = list(directory.iterdir())
                if any(not stat.S_ISREG(q.lstat().st_mode)
                       or q.lstat().st_uid != os.getuid()
                       or q.lstat().st_nlink != 1
                       or (q != lock and not re.fullmatch(
                           r"registry-[0-9a-f]{64}\.json", q.name))
                       for q in entries):
                    continue
                shutil.rmtree(directory)
                removed += 1
            finally:
                os.close(fd)
        except OSError:
            # A disappearing directory is a normal concurrent finalizer.
            continue
    return removed


class OwnedReadback:
    """Lock is published only after acquisition and held for the readback life."""
    def __init__(self, parent=None):
        self.name = tempfile.mkdtemp(prefix=OWNED_PREFIX, dir=parent)
        self.fd = None
        directory = Path(self.name)
        try:
            pending = directory / ".owner.pending"
            self.fd = os.open(pending, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600)
            fcntl.flock(self.fd, fcntl.LOCK_EX)
            pending.rename(directory / "owner.lock")
        except BaseException:
            self.cleanup()
            raise

    def cleanup(self):
        if self.fd is not None:
            try:
                shutil.rmtree(self.name, ignore_errors=True)
            finally:
                os.close(self.fd)
                self.fd = None

    def __del__(self):
        self.cleanup()


class StableSibling(SiblingRegistry):
    """A verified private readback remains valid during raw-to-cold cutover."""
    def __init__(self, directory, pin):
        raw, self.source, self.identity = _raw_version(directory, pin)
        self.directory = directory
        self._temporary_registry = OwnedReadback()
        try:
            restored = Path(self._temporary_registry.name) / ("registry-" + pin + ".json")
            restored.write_bytes(raw)
            super().__init__(restored, pin)
        except BaseException:
            self._temporary_registry.cleanup()
            raise

    def check(self):
        # A cutover may remove the original pathname. Revalidate the exact
        # version whenever its storage identity changes, rather than treating
        # a lossless relocation as a scientific source failure.
        try:
            if self.source.is_symlink():
                raise ValueError("unsafe registry version")
            unchanged = _identity(self.source.stat()) == self.identity
        except FileNotFoundError:
            unchanged = False
        if not unchanged:
            _, self.source, self.identity = _raw_version(self.directory, self.digest)
        super().check()

    def __del__(self):
        temporary = getattr(self, "_temporary_registry", None)
        if temporary is not None:
            temporary.cleanup()


class Versions:
    def __init__(self, directory):
        self.directory = Path(directory).absolute()
        if self.directory.resolve() != self.directory or not self.directory.is_dir():
            raise ValueError("invalid verified registry history directory")
        self.siblings = {}
        sweep_owned(tempfile.gettempdir())

    def path(self, pin):
        if not isinstance(pin, str) or not SHA.fullmatch(pin):
            raise ValueError("invalid verified registry version digest")
        path = self.directory / ("registry-" + pin + ".json")
        if path.is_symlink():
            raise ValueError("unsafe verified registry version")
        if path.is_file():
            return path
        archived = path.with_suffix(".json.gz")
        if archived.resolve() != archived or not archived.is_file():
            raise ValueError("verified registry version unavailable")
        return archived

    def latest(self):
        pointer = self.directory / "latest"
        if not pointer.exists():
            return None
        if pointer.resolve() != pointer or not pointer.is_file():
            raise ValueError("unsafe verified registry pointer")
        fields = pointer.read_text().split()
        if len(fields) != 2:
            raise ValueError("invalid verified registry pointer")
        pin, path = fields
        if self.path(pin) != Path(path) or not path.endswith(".json"):
            raise ValueError("verified registry pointer differs from digest")
        return pin

    def sibling(self, pin):
        if pin not in self.siblings:
            # Bound memory even when old proofs span many snapshots.
            if len(self.siblings) >= 2:
                self.siblings.pop(next(iter(self.siblings)))
            # Always use a stable readback: even a currently hot version may
            # become cold while a long-running worker holds its source object.
            self.path(pin)
            self.siblings[pin] = StableSibling(self.directory, pin)
        result = self.siblings[pin]
        result.check()
        return result

    def archive(self, original, pin):
        if pin == original.extended_sha:
            return original
        sibling = self.sibling(pin)
        archive = copy(original)
        archive.extended_path = sibling.path
        # A shallow archive copy can outlive eviction from the two-version
        # cache. Retain the owner of its temporary readback until it dies.
        archive._registry_version_owner = sibling
        archive.extended_sha = pin
        archive.extended = sibling.entries
        pins = archive._global_pins()
        expected = {**original.global_pins, "extended_registry": pin}
        if pins != expected:
            raise ValueError("archive version differs outside extended registry")
        archive.global_pins = pins
        return archive

    def check(self):
        for sibling in self.siblings.values():
            sibling.check()
