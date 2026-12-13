"""Fail-closed delegated cgroup scope for one bounded host measurement.

The host runner can enforce only ``RLIMIT_AS`` and a sampled RSS soft guard;
the pilot's hard memory bound is a kernel cgroup limit.  This module creates
one fresh child cgroup in a delegated hierarchy, applies the exact
``memory.max``, moves only the measurement child into it, and reports the
kernel high-water mark and OOM counters.

It never adopts an existing cgroup, never moves any process but the caller's
own child, and removes only the empty scope it created.  It is a host
diagnostic: it starts no container and writes no PX state.
"""
from __future__ import annotations

import os
from pathlib import Path

MEMORY_FILES = ("memory.max", "memory.peak", "memory.events", "cgroup.procs")
# One measurement may not consume memory that other agents on the shared host
# still need.  Inactive file cache is reclaimable, so it counts as headroom;
# anonymous and kernel memory does not.  This is a safety margin for a shared
# cgroup, not a benchmark admission gate.
HEADROOM_RESERVE_BYTES = 1024 ** 3


class CgroupError(RuntimeError):
    """The scope is unsafe, unavailable or not empty."""


def _read(path: Path) -> str:
    try:
        return path.read_text().strip()
    except OSError as exc:
        raise CgroupError(f"cannot read {path}: {exc}") from exc


def _write(path: Path, value: str) -> None:
    try:
        path.write_text(value + "\n")
    except OSError as exc:
        raise CgroupError(f"cannot write {value!r} to {path}: {exc}") from exc


def _memory_events(path: Path) -> dict[str, int]:
    events: dict[str, int] = {}
    for line in _read(path / "memory.events").splitlines():
        key, _, value = line.partition(" ")
        if key:
            events[key] = int(value)
    return events


def _parent_accounting(path: Path) -> dict[str, int]:
    parent = path.parent
    stat: dict[str, int] = {}
    for line in _read(parent / "memory.stat").splitlines():
        key, _, value = line.partition(" ")
        if key in ("anon", "file", "kernel", "inactive_file"):
            stat[key] = int(value)
    return {
        "limit": int(_read(parent / "memory.max")),
        "current": int(_read(parent / "memory.current")),
        **stat,
    }


def parent_headroom(path: Path) -> int:
    """Memory the shared parent cgroup can still grant, counting reclaim."""
    accounting = _parent_accounting(path)
    if accounting["limit"] <= 0:
        raise CgroupError("parent cgroup has no finite memory.max")
    return (accounting["limit"] - accounting["current"]
            + accounting.get("inactive_file", 0))


class CgroupScope:
    """One fresh, empty, memory-limited child cgroup."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.created = False
        self.memory_max: int | None = None
        self.memory_swap_max: int | None = None
        self.parent: dict[str, int] | None = None

    def _make(self) -> None:
        """Create the cgroup directory; the kernel creates its control files.

        A test double overrides this single step to populate a fake hierarchy
        without pretending that the real kernel interface was exercised.
        """
        self.path.mkdir()

    def create(self, memory_max: int) -> "CgroupScope":
        if memory_max <= 0:
            raise CgroupError("memory.max must be positive")
        if self.path.exists() or self.path.is_symlink():
            raise CgroupError(f"scope already exists: {self.path}")
        try:
            self._make()
        except OSError as exc:
            raise CgroupError(f"cannot create {self.path}: {exc}") from exc
        self.created = True
        try:
            for name in MEMORY_FILES:
                if not (self.path / name).exists():
                    raise CgroupError(f"delegated cgroup lacks {name}: {self.path}")
            controllers = _read(self.path / "cgroup.controllers").split()
            if "memory" not in controllers:
                raise CgroupError(
                    f"memory controller is not delegated to {self.path}")
            headroom = parent_headroom(self.path)
            if headroom < memory_max + HEADROOM_RESERVE_BYTES:
                raise CgroupError(
                    "shared parent cgroup has insufficient headroom: "
                    f"{headroom} B available, {memory_max} B requested plus "
                    f"{HEADROOM_RESERVE_BYTES} B reserve")
            self.parent = _parent_accounting(self.path)
            _write(self.path / "memory.max", str(memory_max))
            self.memory_max = int(_read(self.path / "memory.max"))
            swap = self.path / "memory.swap.max"
            if swap.exists():
                _write(swap, "0")
                self.memory_swap_max = int(_read(swap))
            return self
        except BaseException:
            self.close(force_empty=False)
            raise

    def attach(self, pid: int) -> None:
        """Move exactly one caller-owned child into the empty scope."""
        if not self.created:
            raise CgroupError("scope was not created")
        if pid <= 0:
            raise CgroupError("invalid pid")
        if _read(self.path / "cgroup.procs"):
            raise CgroupError(f"scope is not empty: {self.path}")
        _write(self.path / "cgroup.procs", str(pid))

    def peak(self) -> int:
        return int(_read(self.path / "memory.peak"))

    def current(self) -> int:
        return int(_read(self.path / "memory.current"))

    def events(self) -> dict[str, int]:
        return _memory_events(self.path)

    def procs(self) -> list[int]:
        return [int(x) for x in _read(self.path / "cgroup.procs").split()]

    def _rmdir(self) -> None:
        """Remove the cgroup directory; control files are kernel-owned."""
        self.path.rmdir()

    def close(self, *, force_empty: bool = True) -> None:
        """Remove the scope; refuse while any process is still charged to it."""
        if not self.created:
            return
        try:
            remaining = self.procs()
        except CgroupError:
            remaining = []
        if remaining and not force_empty:
            raise CgroupError(
                f"refusing to remove populated scope {self.path}: {remaining}")
        try:
            self._rmdir()
        except OSError as exc:
            raise CgroupError(
                f"cannot remove scope {self.path} (still populated or busy): "
                f"{exc}") from exc
        self.created = False

    def as_dict(self) -> dict:
        data: dict[str, object] = {
            "path": str(self.path),
            "memory_max": self.memory_max,
            "memory_swap_max": self.memory_swap_max,
            "parent_at_start": self.parent,
        }
        if self.created:
            data.update(memory_peak_bytes=self.peak(),
                        memory_events=self.events())
        return data
