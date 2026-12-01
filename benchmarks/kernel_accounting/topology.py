"""Match each eligible logical CPU to its actual hardware PMU."""
from pathlib import Path

PMUS = Path("/sys/bus/event_source/devices")


def cpu_list(text):
    result = set()
    for item in text.strip().split(","):
        if item:
            low, _, high = item.partition("-")
            result.update(range(int(low), int(high or low) + 1))
    return result


def mapping(cpus):
    seen = set()
    for name in ("cpu_core", "cpu_atom", "cpu"):
        base = PMUS / name
        if not base.is_dir():
            continue
        kind = int((base / "type").read_text()) if name != "cpu" else 0
        supported = (cpu_list((base / "cpus").read_text())
                     if (base / "cpus").exists() else cpus)
        for cpu in sorted((supported & cpus) - seen):
            yield name, kind, cpu
            seen.add(cpu)
    if seen != cpus:
        raise ValueError("eligible CPUs lack a known PMU")


def eligible(group):
    return cpu_list((group / "cpuset.cpus.effective").read_text())
