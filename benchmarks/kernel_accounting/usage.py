"""Kernel-maintained counters with their original units and device identities."""
FILES = (
    "memory.peak", "memory.current", "memory.swap.peak", "memory.stat",
    "memory.events", "cpu.stat", "io.stat", "cpu.pressure", "memory.pressure",
    "io.pressure", "pids.peak", "cgroup.events",
)


def snapshot(group):
    result = {}
    for key in FILES:
        try:
            result[key] = (group / key).read_text().strip()
        except OSError:
            result[key] = None
    return result


def pairs(text):
    result = {}
    for line in (text or "").splitlines():
        fields = line.split()
        if len(fields) == 2 and fields[1].isdecimal():
            result[fields[0]] = int(fields[1])
    return result


def pressure(text, mode):
    for line in (text or "").splitlines():
        fields = line.split()
        if fields and fields[0] == mode:
            for field in fields[1:]:
                if field.startswith("total=") and field[6:].isdecimal():
                    return int(field[6:])
    return None


def number(text):
    return int(text) if isinstance(text, str) and text.isdecimal() else None
