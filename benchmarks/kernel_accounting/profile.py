"""Explicit kernel-enforced resource profiles for concurrent benchmarks.

A profile is an admission promise, not a best-effort measurement. Callers
must reserve memory for it in the global balancer before launching. It is
intentionally independent of assembler identity.
"""
from dataclasses import dataclass
import os


@dataclass(frozen=True)
class ResourceProfile:
    threads: int
    memory_bytes: int
    background: bool = False

    def __post_init__(self):
        if (type(self.threads) is not int or self.threads <= 0
                or type(self.memory_bytes) is not int or self.memory_bytes <= 0
                or type(self.background) is not bool):
            raise ValueError("invalid benchmark resource profile")

    def apply(self, group):
        """Set and verify controls before ANY container enters the group."""
        if (group / "cgroup.events").read_text().splitlines().count("populated 0") != 1:
            raise ValueError("resource profile requires an empty cgroup")
        # The memory controller stores whole kernel pages. Reserve the
        # requested byte budget but program the exact lower page-aligned
        # ceiling, so the effective limit cannot exceed the promise.
        page = os.sysconf("SC_PAGE_SIZE")
        memory_max = self.memory_bytes // page * page
        if memory_max < page:
            raise ValueError("resource memory ceiling is smaller than one page")
        controls = {
            "cpu.max": f"{self.threads * 100000} 100000",
            "memory.max": str(memory_max),
            "cpu.idle": str(int(self.background)),
            "io.weight": "default 10" if self.background else "default 100",
        }
        for key, value in controls.items():
            target = group / key
            target.write_text(value)
            if target.read_text().strip() != value:
                raise OSError("resource control readback mismatch: " + key)
        return {"schema": "ivanka.benchmark.resource-profile.v1",
                "threads": self.threads, "memory_bytes": self.memory_bytes,
                "background": self.background, "controls": controls}

    def validate_argv(self, argv):
        """Refuse mismatch with a separately bound Podman CPU quota.

        The parent controls actual usage, but a lower container CPU quota
        would silently invalidate the promised thread profile. Do not edit
        pinned executable arguments or proof reconstruction here.
        """
        quotas = []
        for i, arg in enumerate(argv):
            if arg.startswith("--cpus="):
                quotas.append(arg.split("=", 1)[1])
            elif arg == "--cpus":
                if i + 1 == len(argv):
                    raise ValueError("missing container CPU quota")
                quotas.append(argv[i + 1])
        if len(quotas) != 1 or quotas[0] != str(self.threads):
            raise ValueError("container CPU quota differs from resource profile")
