"""Assembler-neutral capacity policy, independent of execution machinery.

CPU capacity is work-conserving: low-priority PX cgroups may borrow all
CPU while no foreground demand exists. Memory is deliberately different:
a suspended/idle CPU cgroup still retains its allocated memory.
"""
from dataclasses import dataclass

from benchmarks.kernel_accounting.profile import ResourceProfile

GIB = 1024**3
CORE = frozenset((0, 1, 2))
PX = 3


@dataclass(frozen=True)
class Request:
    """Opaque exact arm identity; priority is workstream, never assembler."""
    key: str
    priority: int
    profile: ResourceProfile

    def __post_init__(self):
        if (not isinstance(self.key, str) or not self.key
                or type(self.priority) is not int
                or self.priority not in CORE | {PX}
                or not isinstance(self.profile, ResourceProfile)
                or self.profile.background != (self.priority == PX)):
            raise ValueError("invalid benchmark request")


@dataclass(frozen=True)
class Budget:
    logical_cpus: int
    memory_bytes: int
    overhead_bytes: int
    core_slots: int
    threads: int
    arm_memory_bytes: int

    def __post_init__(self):
        values = (self.logical_cpus, self.memory_bytes, self.overhead_bytes,
                  self.core_slots, self.threads, self.arm_memory_bytes)
        if (any(type(x) is not int or x <= 0 for x in values)
                or self.threads > self.logical_cpus
                or self.core_slots * self.threads > self.logical_cpus
                or self.overhead_bytes + self.core_slots * self.arm_memory_bytes
                > self.memory_bytes):
            raise ValueError("resource budget cannot guarantee reserved core slots")

    @property
    def background_slots(self):
        """Use all available CPU capacity if possible, but protect core RAM."""
        available = (self.memory_bytes - self.overhead_bytes
                     - self.core_slots * self.arm_memory_bytes)
        return min(self.logical_cpus // self.threads,
                   available // self.arm_memory_bytes)

    def validate(self, request):
        if (request.profile.threads != self.threads
                or request.profile.memory_bytes != self.arm_memory_bytes):
            raise ValueError("request differs from admitted resource profile")

    def decide(self, active, pending):
        """Return admissible requests in strict foreground-priority order.

        The caller persists exact claims under a short admission transaction
        before spawning. Input order is the existing neutral catch-up order.
        Already-running work consumes its reservation even when CPU-idle.
        No free-disk-space query or assembler-specific logic appears here.
        """
        active, pending = list(active), list(pending)
        for r in active + pending:
            self.validate(r)
        identities = [r.key for r in active]
        if len(identities) != len(set(identities)):
            raise ValueError("duplicate active arm")
        seen = set(identities)
        core = sum(r.priority in CORE for r in active)
        px = len(active) - core
        if core > self.core_slots or px > self.background_slots:
            raise ValueError("active claims exceed resource budget")
        chosen = []
        for request in sorted(pending, key=lambda r: r.priority):
            if request.key in seen:
                continue
            if request.priority == PX:
                if px >= self.background_slots:
                    continue
                px += 1
            else:
                if core >= self.core_slots:
                    continue
                core += 1
            seen.add(request.key)
            chosen.append(request)
        assert ((core + px) * self.arm_memory_bytes + self.overhead_bytes
                <= self.memory_bytes)
        return chosen
