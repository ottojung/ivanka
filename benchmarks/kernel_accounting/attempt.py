"""Allocate a dedicated parent before Podman starts; preserve it until exit."""
import os
import subprocess
import tempfile
from pathlib import Path

from . import counters
from .topology import eligible

ROOT = Path("/sys/fs/cgroup")
SCHEMA = "ivanka.kernel-accounting.v1"


class Attempt:
    def __init__(self, argv):
        self.argv = list(argv)
        self.group = None
        self.entries, self.errors = [], []
        self.error = self.pmu_error = None
        self.result = None
        try:
            self.prepare()
        except (OSError, ValueError, RuntimeError) as exc:
            self.error = type(exc).__name__
            self.close()

    def prepare(self):
        if self.argv[:2] != ["podman", "run"]:
            raise ValueError("expected foreground Podman run")
        if any(a == key or a.startswith(key + "=") for a in self.argv[2:]
               for key in ("--cgroup-parent", "--cgroups")):
            raise ValueError("existing cgroup configuration")
        if (os.geteuid() == 0 or ROOT.stat().st_uid != os.geteuid()
                or not (ROOT / "ordinary").is_dir()):
            raise OSError("private cgroup delegation unavailable")
        self.group = Path(tempfile.mkdtemp(prefix="ivanka-account-", dir=ROOT))
        offset = 3 if self.argv[2:3] == ["--rm"] else 2
        self.argv[offset:offset] = ["--cgroups=no-conmon",
                                   "--cgroup-parent=/" + self.group.name]
        # PMU support is independent of the kernel memory and I/O controllers.
        try:
            self.cpus = eligible(self.group)
            self.entries, self.errors = counters.start(self.group, self.cpus)
        except (OSError, ValueError, RuntimeError) as exc:
            self.pmu_error = type(exc).__name__

    def finish(self):
        if self.result is not None:
            return self.result
        from .receipt import result
        try:
            self.result = result(self)
        except (OSError, ValueError, RuntimeError) as exc:
            self.result = {"schema": SCHEMA, "scope": "podman_container_descendants",
                           "status": "unavailable", "reason": type(exc).__name__}
        finally:
            self.close()
        return self.result

    def close(self):
        counters.close(self.entries)
        if self.group is not None:
            try:
                self.group.rmdir()  # Never remove a live or foreign group.
            except OSError:
                pass


def measured_spawn(argv, **kwargs):
    attempt = Attempt(argv)
    try:
        child = subprocess.Popen(attempt.argv, **kwargs)
    except BaseException:
        attempt.finish()
        raise
    child._ivanka_kernel_attempt = attempt
    return child


def finish_spawn(child):
    attempt = getattr(child, "_ivanka_kernel_attempt", None)
    return attempt.finish() if isinstance(attempt, Attempt) else None
