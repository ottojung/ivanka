"""Linux lifetime binding for pools operating under an exclusive cache lock.

A forked process inherits the controller's flock file description. Retain it
through calculation and immutable cache publication; never unlock the shared
description in a child. On controller death the kernel terminates the worker
even if it is blocked in the executor's idle pipe read. This is diagnostic
backfill only, not benchmark/container authority or a live orphan reaper.
"""
import ctypes
import multiprocessing
import os
import signal
import sys
import threading

from . import exact_likelihood as exact

PR_SET_PDEATHSIG = 1
PR_GET_PDEATHSIG = 2


def _prctl(option, argument):
    libc = ctypes.CDLL(None, use_errno=True)
    call = libc.prctl
    call.argtypes = [ctypes.c_int] + [ctypes.c_ulong] * 4
    call.restype = ctypes.c_int
    if call(option, argument, 0, 0, 0) != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))


def bind_parent(parent_pid):
    """Arm before any source initialization, then close the pre-arm race.

    Linux clears the setting in a forked child; a new worker must set its
    own. SIGKILL cannot be intercepted by an inherited SIGTERM handler or
    an idle executor. A reparented child must not begin any diagnostic work.
    """
    exact.require(sys.platform.startswith("linux"), "diagnostic pool requires Linux")
    exact.require(type(parent_pid) is int and parent_pid > 1,
                  "invalid diagnostic controller PID")
    if os.getppid() != parent_pid:
        os._exit(1)
    _prctl(PR_SET_PDEATHSIG, int(signal.SIGKILL))
    observed = ctypes.c_int()
    _prctl(PR_GET_PDEATHSIG, ctypes.addressof(observed))
    exact.require(observed.value == signal.SIGKILL,
                  "diagnostic parent-death signal unavailable")
    # Parent may have died after the first check, before prctl armed.
    if os.getppid() != parent_pid:
        os._exit(1)


def initialize(parent_pid, lock_fd, lock_identity, initializer, initargs):
    bind_parent(parent_pid)
    info = os.fstat(lock_fd)
    exact.require((info.st_dev, info.st_ino) == lock_identity,
                  "diagnostic worker did not inherit the controller lock")
    initializer(*initargs)


def kwargs(controller, initializer, initargs):
    """Supply explicit fork and the exact owning lock to a process pool.

    No forkserver/spawn default may silently change the kernel parent or
    lock inheritance. The executor is nested inside controller_lock, so
    normal shutdown joins workers before the controller closes its fd.
    """
    exact.require(sys.platform.startswith("linux"), "diagnostic pool requires Linux")
    exact.require(callable(initializer), "diagnostic worker initializer required")
    exact.require(multiprocessing.current_process().name == "MainProcess"
                  and threading.current_thread() is threading.main_thread(),
                  "diagnostic controller must run in its main process/thread")
    exact.require(controller.pid > 1, "invalid diagnostic controller PID")
    exact.require_controller_lock(controller.root, controller)
    info = os.fstat(controller.fd)
    return {"mp_context": multiprocessing.get_context("fork"),
            "initializer": initialize,
            "initargs": (controller.pid, controller.fd, (info.st_dev, info.st_ino),
                         initializer, tuple(initargs))}
