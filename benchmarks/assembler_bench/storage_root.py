"""Locate benchmark storage through one configured root instead of a fixed /workspace.

Records and pins name evidence by its path in the logical namespace /workspace/...
(the place benchmark storage lived when the record was written).  The physical
location of that namespace is configuration: IVANKA_STORAGE_ROOT, or the first
line of ~/.config/ivanka/storage-root, defaulting to /workspace itself.  When the
storage moves (Dec 23 2026: to /mnt/slow-drive/workspace), only the
configuration changes; every record stays valid and every safety check still
runs on real, link-free paths.  No symbolic links are needed or followed.
"""
import os
from pathlib import Path

LOGICAL = Path("/workspace")
ENV = "IVANKA_STORAGE_ROOT"
CONFIG = "~/.config/ivanka/storage-root"


def root():
    value = os.environ.get(ENV, "").strip()
    if not value:
        try:
            with open(os.path.expanduser(CONFIG)) as f:
                value = f.readline().strip()
        except OSError:
            value = ""
    path = Path(value or LOGICAL)
    if not path.is_absolute() or Path(os.path.realpath(path)) != path:
        raise ValueError("storage root must be an absolute path without links: %s" % path)
    return path


def locate(path):
    """Physical path for a logical (or already physical) path."""
    path = Path(path)
    if path == LOGICAL or LOGICAL in path.parents:
        return root() / path.relative_to(LOGICAL)
    return path


def logical(path):
    """Logical path for a physical path under the root (others are returned as they are)."""
    path = Path(path)
    base = root()
    if path == base or base in path.parents:
        return LOGICAL / path.relative_to(base)
    return path
