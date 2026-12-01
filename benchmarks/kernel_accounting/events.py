"""Linux x86_64 perf_event_open, cgroup-filtered, with no scaling."""
import ctypes
import fcntl
import os
import platform
import struct

EVENTS = {
    "instructions_user": (1, 1 << 5),
    "instructions_kernel": (1, 1 << 4),
    "cycles": (0, 0),
    "cache_misses": (3, 0),
    "branch_misses": (5, 0),
}


def open_counter(group_fd, cpu, kind, config, exclude, pinned):
    if platform.machine() != "x86_64":
        raise OSError("unsupported PMU architecture")
    attr = ctypes.create_string_buffer(128)
    struct.pack_into("IIQ", attr, 0, 0, len(attr), (kind << 32) | config)
    # read_format: total enabled/running; disabled, exclude hypervisor, pinned.
    struct.pack_into("QQ", attr, 32, 3, 1 | exclude | (1 << 6) | (int(pinned) << 2))
    libc = ctypes.CDLL(None, use_errno=True)
    fd = libc.syscall(298, ctypes.byref(attr), group_fd, cpu, -1, 4 | 8)
    if fd < 0:
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err))
    return fd


def enable(fd):
    fcntl.ioctl(fd, 0x2403)
    fcntl.ioctl(fd, 0x2400)


def collect(fd):
    fcntl.ioctl(fd, 0x2401)
    return struct.unpack("QQQ", os.read(fd, 24))
