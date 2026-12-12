"""Retire isolated hard-link read mounts, never original cohort inputs."""
import argparse
import json
import os
from pathlib import Path
import re
import stat

import subprocess
from .exploratory_runtime import pilot

def _absent(folder, name, store):
    # Compatibility backport: the pinned watchdog-matched source predates
    # SharedStore._fresh_listing. Use the same uncached exact store proof.
    if store.root != pilot.ROOT:
        raise ValueError("unknown shared container store")
    env = {k:v for k,v in os.environ.items() if not k.startswith("CONTAINERS_")}
    env["CONTAINERS_STORAGE_CONF"] = str(store.root/"storage.conf")
    if pilot.command(["podman","info","--format","{{.Store.GraphRoot}}"],env) != pilot.STORE:
        raise ValueError("shared graph root differs")
    ids=pilot.command(["podman","ps","-a","--no-trunc","--format","{{.ID}}"],env).splitlines()
    for cid in ids:
        if not re.fullmatch(r"[0-9a-f]{64}",cid):
            raise ValueError("invalid container inventory")
        info=json.loads(subprocess.check_output(["podman","inspect",cid],env=env,text=True))
        if len(info)!=1 or info[0].get("Id")!=cid:
            raise ValueError("ambiguous container inspection")
        item=info[0]
        if name is not None and item.get("Name","").lstrip("/")==name:return False
        mounts=item.get("Mounts")
        if not isinstance(mounts,list):raise ValueError("missing container mount inventory")
        for mount in mounts:
            source=mount.get("Source")
            if not isinstance(source,str) or not source.startswith("/"):
                raise ValueError("unknown container mount source")
            path=Path(source).resolve()
            if path.is_relative_to(folder) or folder.is_relative_to(path):return False
    return True


def key(path):
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode):
        raise ValueError("nonregular read")
    return st.st_dev, st.st_ino, path.name

def inventory(originals):
    result = {}
    for path in originals:
        path = Path(path)
        if path.resolve() != path:
            raise ValueError("unsafe original path")
        result[key(path)] = path
    return result

def retire_links(root, folder, sources, *, apply=False):
    root, folder = Path(root), Path(folder)
    parent = root / "remap" / "reads"
    if (parent.resolve() != parent or folder.parent != parent
            or folder.resolve() != folder or not folder.is_dir()
            or not re.fullmatch(r"remap-reads-[a-zA-Z0-9_]+", folder.name)):
        raise ValueError("unsafe isolated mount")
    files = []
    for p in folder.iterdir():
        identity = key(p)
        original = sources.get(identity)
        if (original is None or original.is_relative_to(parent)
                or key(original) != identity or p.stat().st_nlink < 2):
            raise ValueError("isolated entry lacks surviving original inode")
        files.append((p, original, identity))
    if len(files) > 2:
        raise ValueError("unexpected isolated read entries")
    if apply:
        for p, original, identity in files:
            if key(p) != identity or key(original) != identity or p.stat().st_nlink < 2:
                raise ValueError("original or isolated inode changed")
            p.unlink()
        folder.rmdir()
    return len(files)

def retire_owned_mount(root, folder, originals):
    """Caller owns the uniquely allocated mount; no other dispatch can use it."""
    from benchmarks.clean_run import SharedStore
    from benchmarks.migrate_scratch_archives import _active_fds
    if _active_fds(folder, os.getpid()) or not _absent(folder, None, SharedStore(root)):
        raise ValueError("isolated read mount remains in use")
    return retire_links(root, folder, inventory(originals), apply=True)

def sweep(root, *, apply=False):
    """Historical cleanup requires the exclusive global worker boundary."""
    from benchmarks.clean_run import SharedStore
    from benchmarks.migrate_scratch_archives import _active_fds
    from benchmarks.fail_closed_guard import resource_pool
    from .px_execution import load_physical, load_synthetic
    root = Path(root)
    parent = root / "remap" / "reads"
    sources = inventory(p for case in load_physical() + load_synthetic()
                        for p in (case.r1, case.r2))
    with resource_pool.locked(root / ".global-worker.lock", blocking=False):
        store = SharedStore(root)
        if _active_fds(parent, os.getpid()) or not _absent(parent, None, store):
            raise ValueError("isolated reads still in use")
        count = links = 0
        refused = []
        for folder in sorted(parent.iterdir()):
            try:
                links += retire_links(root, folder, sources, apply=apply)
                count += 1
            except (OSError, ValueError) as exc:
                refused.append({"path": str(folder), "reason": str(exc)})
        return {"status": "cleaned" if apply else "planned", "mounts": count,
                "hardlinks": links, "refused": refused,
                "data_bytes_reclaimed": 0}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    print(json.dumps(sweep(args.root, apply=args.apply), sort_keys=True))

if __name__ == "__main__":
    main()
