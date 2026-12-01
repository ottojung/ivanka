"""Preserve per-device I/O and identify topmost reported block-device layers."""
import re
from pathlib import Path

DEVICES = Path("/sys/dev/block")


def dependencies(device, visited):
    if device in visited:
        return set()
    visited.add(device)
    path = (DEVICES / device).resolve(strict=True)
    children = {(p / "dev").read_text().strip() for p in (path / "slaves").iterdir()} \
        if (path / "slaves").is_dir() else set()
    if (path / "partition").is_file():
        children.add((path.parent / "dev").read_text().strip())
    return children | {d for child in children for d in dependencies(child, visited)}


def summary(text):
    if not isinstance(text, str):
        return None
    devices = {}
    for line in text.splitlines():
        device, *fields = line.split()
        if not re.fullmatch(r"[0-9]+:[0-9]+", device) or device in devices:
            return None
        devices[device] = {k: int(v) for k, _, v in (f.partition("=") for f in fields)
                           if v.isdecimal()}
    try:
        lower = {dep for device in devices for dep in dependencies(device, set())}
    except (OSError, ValueError, RuntimeError):
        return None
    top = sorted(set(devices) - lower)
    if devices and not top:
        return None
    result = {"top_devices": top}
    for key in ("rbytes", "wbytes", "rios", "wios", "dbytes", "dios"):
        result[key] = (sum(devices[d][key] for d in top)
                       if all(key in devices[d] for d in top) else None)
    return result
