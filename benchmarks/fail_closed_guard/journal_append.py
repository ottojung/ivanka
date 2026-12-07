"""Reserve exactly one journal append before writing; never rewrite evidence.

Linux KEEP_SIZE reserves blocks without exposing trailing NUL bytes to
readers. Unsupported filesystems retain the old locked append semantics.
This is ENOSPC mitigation, not a guarantee against crashes or I/O errors.
"""
import ctypes
import errno
import fcntl
import os
import resource
import stat
import sys

from .errors import GuardExceeded

KEEP_SIZE = 1
UNSUPPORTED = {errno.ENOSYS, errno.EOPNOTSUPP}
try:
    _fallocate = ctypes.CDLL(None, use_errno=True).fallocate64 if sys.platform == "linux" else None
except AttributeError:
    _fallocate = None
if _fallocate is not None:
    _fallocate.argtypes = (ctypes.c_int, ctypes.c_int, ctypes.c_int64, ctypes.c_int64)
    _fallocate.restype = ctypes.c_int


def reserve(fd, offset, length):
    if _fallocate is None:
        return
    while _fallocate(fd, KEEP_SIZE, offset, length) != 0:
        code = ctypes.get_errno()
        if code == errno.EINTR:
            continue
        if code in UNSUPPORTED:
            return
        raise OSError(code, os.strerror(code))


def append(path, payload):
    """Serialize a newline-terminated append with the existing inode lock."""
    if not payload or not payload.endswith(b"\n") or b"\n" in payload[:-1]:
        raise ValueError("expected one complete journal line")
    fd = os.open(path, os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW |
                 os.O_NONBLOCK, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise GuardExceeded("journal_unavailable")
        size = info.st_size
        if size and os.pread(fd, 1, size - 1) != b"\n":
            raise GuardExceeded("journal_unreadable")
        limit, _ = resource.getrlimit(resource.RLIMIT_FSIZE)
        if limit != resource.RLIM_INFINITY and size + len(payload) > limit:
            raise OSError(errno.EFBIG, os.strerror(errno.EFBIG))
        reserve(fd, size, len(payload))
        remaining = memoryview(payload)
        while remaining:
            written = os.write(fd, remaining)
            if written <= 0:
                raise OSError("short journal write")
            remaining = remaining[written:]
        os.fsync(fd)
    finally:
        os.close(fd)
