"""Allocate a dedicated parent before Podman starts; preserve it until exit."""
import os
import subprocess
import tempfile
from pathlib import Path

from . import counters
from .topology import eligible

ROOT = Path("/sys/fs/cgroup")
SCHEMA = "ivanka.kernel-accounting.v1"


class ProfileUnavailable(RuntimeError):
    """Resource setup failed before subprocess.Popen was called."""


def _host_root(uid_map=Path("/proc/self/uid_map")):
    """Whether this process's effective uid is root on the host.

    Inside a user namespace (for example ``podman unshare``, which the
    benchmark storage runner uses) uid 0 maps to the ordinary user who owns
    the delegated cgroup; that is not host root and keeps delegation valid.
    Anything unreadable or ambiguous counts as host root (fail closed).
    """
    euid = os.geteuid()
    if euid != 0:
        return False
    try:
        rows = [line.split() for line in uid_map.read_text().splitlines() if line.strip()]
        for inside, outside, count in rows:
            inside, outside, count = int(inside), int(outside), int(count)
            if inside <= euid < inside + count:
                return outside + (euid - inside) == 0
    except (OSError, ValueError):
        return True
    return True


class Attempt:
    def __init__(self, argv, *, profile=None):
        self.argv = list(argv)
        self.group = None
        self.entries, self.errors = [], []
        self.error = self.pmu_error = None
        self.result = None
        self.profile, self.profile_attestation = profile, None
        try:
            self.prepare()
        except (OSError, ValueError, RuntimeError) as exc:
            self.error = type(exc).__name__
            self.close()
            # Metrics may be unavailable in the legacy path. Resource
            # promises are different: never spawn an unbounded substitute.
            if self.profile is not None:
                raise ProfileUnavailable("benchmark resource profile unavailable") from exc

    def prepare(self):
        if self.argv[:2] == ["podman", "run"]:
            start = 2
        elif (len(self.argv) >= 6 and self.argv[0] == "podman"
              and self.argv[1] == "--root" and self.argv[3] == "--runroot"
              and self.argv[5] == "run"
              and all(Path(self.argv[i]).is_absolute() for i in (2, 4))):
            start = 6
        else:
            raise ValueError("expected foreground Podman run")
        if any(a == key or a.startswith(key + "=") for a in self.argv[start:]
               for key in ("--cgroup-parent", "--cgroups")):
            raise ValueError("existing cgroup configuration")
        if (_host_root() or ROOT.stat().st_uid != os.geteuid()
                or not (ROOT / "ordinary").is_dir()):
            raise OSError("private cgroup delegation unavailable")
        if self.profile is not None:
            from .profile import ResourceProfile
            if not isinstance(self.profile, ResourceProfile):
                raise ValueError("invalid resource profile type")
            self.profile.validate_argv(self.argv)
        self.group = Path(tempfile.mkdtemp(prefix="ivanka-account-", dir=ROOT))
        if self.profile is not None:
            self.profile_attestation = self.profile.apply(self.group)
        offset = start + int(self.argv[start:start+1] == ["--rm"])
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


def measured_spawn(argv, *, resource_profile=None, **kwargs):
    attempt = Attempt(argv, profile=resource_profile)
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
