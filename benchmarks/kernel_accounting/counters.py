"""Record raw counts and exact coverage, never extrapolate."""
import os
import struct

from .events import EVENTS, collect, enable, open_counter
from .topology import eligible, mapping


def start(group, cpus):
    entries, errors = [], []
    fd_group = os.open(group, os.O_RDONLY | os.O_DIRECTORY)
    try:
        topology = list(mapping(cpus))
        for pmu, kind, cpu in topology:
            for event, (config, exclude) in EVENTS.items():
                fd = None
                try:
                    fd = open_counter(fd_group, cpu, kind, config, exclude,
                                      pinned=event == "instructions_user")
                    enable(fd)
                    entries.append((event, pmu, cpu, fd))
                except OSError as exc:
                    if fd is not None:
                        os.close(fd)
                    errors.append({"event": event, "cpu": cpu, "errno": exc.errno})
    finally:
        os.close(fd_group)
    return entries, errors


def finish(entries, errors, group, cpus):
    rows = []
    for event, pmu, cpu, fd in entries:
        try:
            count, enabled, running = collect(fd)
            rows.append(dict(event=event, pmu=pmu, cpu=cpu, count=count,
                             enabled_ns=enabled, running_ns=running))
        except (OSError, struct.error) as exc:
            errors.append({"event": event, "cpu": cpu, "errno": getattr(exc, "errno", None)})
    final = eligible(group)
    from .summary import totals
    return {"raw": rows, "errors": errors, "cpus": sorted(cpus), "final_cpus": sorted(final),
            "totals": totals(rows, errors, cpus, final)}


def close(entries):
    for _, _, _, fd in entries:
        os.close(fd)
    entries.clear()
