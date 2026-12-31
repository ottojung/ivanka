"""Put back the files that benchmark services need when Janise has taken them.

Janise (the disk janitor on marceline-dev) moves files to its bin when the
shared disk is short of space and purges the bin in an emergency.  Every
path listed in ``needs.tsv`` can be rebuilt from a source that Janise never
touches: the read-only backup disk or a commit on GitHub.  This tool checks
each listed path and, when it is missing or holds only Janise's notice,
rebuilds it in a staging directory next to it, moves it into place and
registers it with Janise as cheap to lose (``NONE``) with the measured
rebuild time, which is the honest valuation for a rebuildable copy.

It never deletes or overwrites anything that someone else made: a present
path is left alone (and only reported if it fails its checks), a notice-only
directory is moved aside, and only its own staging directories are removed.

Usage: python -m benchmarks.durable.restore [--dry] [--only SUBSTRING] [needs.tsv]
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

from benchmarks.durable.wasm import valuation_module

HERE = os.path.dirname(os.path.abspath(__file__))
BACKUP = "/workspace-old/mount-backup"
REMOTE = "https://github.com/ottojung/ivanka.git"
STATE = os.environ.get("IVANKA_DURABLE_STATE", os.path.expanduser("~/.local/state/ivanka-durable"))
NOTICE = "JANISE_NOTISE.md"
KINDS = ("backup", "git", "git-main")


class Need:
    def __init__(self, path, kind, source, options):
        self.path, self.kind, self.source, self.options = path, kind, source, options

    @property
    def pins(self):
        out = []
        for item in self.options.get("pin", "").split(","):
            if item:
                rel, sha = item.split(":")
                out.append((rel, sha))
        return out

    @property
    def min_free(self):
        return float(self.options.get("min_free_gb", 0)) * 1e9


def parse_needs(text):
    needs = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.split("\t")
        path, kind = fields[0], fields[1]
        source = fields[2] if len(fields) > 2 else "-"
        options = dict(o.split("=", 1) for o in fields[3:] if "=" in o)
        if kind not in KINDS:
            raise ValueError("unknown kind %r for %s" % (kind, path))
        if not path.startswith("/"):
            raise ValueError("path must be absolute: %s" % path)
        needs.append(Need(path, kind, source, options))
    return needs


def backup_path(need):
    if need.kind == "backup" and need.source not in ("", "-"):
        return need.source
    return BACKUP + need.path


def notice_only(path):
    if not os.path.isdir(path) or os.path.islink(path):
        return False
    entries = os.listdir(path)
    return bool(entries) and all(e == NOTICE for e in entries)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def pin_failures(root, need):
    bad = []
    for rel, sha in need.pins:
        p = os.path.join(root, rel) if rel != "." else root
        if not os.path.isfile(p) or sha256(p) != sha:
            bad.append(rel)
    return bad


def git(*args, cwd=None):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def git_state(path):
    try:
        head = git("rev-parse", "HEAD", cwd=path)
        dirty = bool(git("status", "--porcelain", cwd=path))
    except (subprocess.CalledProcessError, OSError):
        return None, None
    return head, dirty


def check(need):
    """Return (state, detail): ok, missing, notice, or broken (left alone)."""
    p = need.path
    if notice_only(p):
        return "notice", "only Janise's notice"
    if not os.path.lexists(p):
        return "missing", "absent"
    if need.kind == "git":
        head, dirty = git_state(p)
        if head is None:
            return "broken", "not a readable git checkout"
        if not head.startswith(need.source) or dirty:
            return "broken", "checkout at %s%s, want %s" % (head[:12], " (dirty)" if dirty else "", need.source)
    bad = pin_failures(p, need)
    if bad:
        return "broken", "sha256 pin fails: " + ",".join(bad)
    return "ok", ""


def build(need, stage):
    """Rebuild need into the empty staging path ``stage``."""
    if need.kind == "backup":
        src = backup_path(need)
        if os.path.isdir(src):
            shutil.copytree(src, stage, symlinks=True)
        else:
            shutil.copy2(src, stage)
        return "backup " + src
    os.makedirs(stage)
    git("init", "-q", cwd=stage)
    git("remote", "add", "origin", REMOTE, cwd=stage)
    if need.kind == "git-main":
        git("fetch", "-q", "--depth", "50", "origin", "main", cwd=stage)
        git("checkout", "-q", "--detach", "origin/main", cwd=stage)
        return "git origin/main"
    git("fetch", "-q", "--depth", "1", "origin", need.source, cwd=stage)
    git("checkout", "-q", "--detach", "FETCH_HEAD", cwd=stage)
    return "git " + need.source


def free_bytes(path):
    while not os.path.exists(path):
        path = os.path.dirname(path)
    st = os.statvfs(path)
    return st.f_bavail * st.f_frsize


def register(need, seconds, how):
    recovery = int(seconds * 2 + 600)
    text = ("Rebuildable copy for the Ivanka benchmark services, made by benchmarks/durable/restore.py from "
            "%s. The restorer runs every cycle of the ivanka-maxloop service and rebuilds this path within "
            "about %d s if it is moved; services that use it wait or retry meanwhile. Nothing here is unique."
            % (how, recovery))
    os.makedirs(os.path.join(STATE, "valuations"), exist_ok=True)
    name = hashlib.sha256(need.path.encode()).hexdigest()[:16] + ".wasm"
    module = os.path.join(STATE, "valuations", name)
    with open(module, "wb") as f:
        f.write(valuation_module("NONE", recovery, text))
    r = subprocess.run(["janise", "register", "--path", need.path, "--valuation", module],
                       capture_output=True, text=True)
    return r.returncode == 0, (r.stdout + r.stderr).strip()[-300:]


def restore(need, dry=False, log=print):
    state, detail = check(need)
    if state in ("ok", "broken"):
        return state, detail
    if free_bytes(need.path) < need.min_free:
        return "waiting", "less than %.0f GB free" % (need.min_free / 1e9)
    if dry:
        return "would-restore", "%s (%s)" % (detail, need.kind)
    parent = os.path.dirname(need.path)
    os.makedirs(parent, exist_ok=True)
    if state == "notice":
        os.rename(need.path, "%s.janise-notice-%s" % (need.path, time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())))
    stage = tempfile.mkdtemp(prefix=os.path.basename(need.path) + ".restoring-", dir=parent)
    os.rmdir(stage)
    start = time.time()
    try:
        how = build(need, stage)
        bad = pin_failures(stage, need)
        if bad:
            raise RuntimeError("sha256 pin fails after restore: " + ",".join(bad))
        if os.path.lexists(need.path):
            raise RuntimeError("path reappeared while restoring")
        os.rename(stage, need.path)
    except Exception as e:  # leave nothing half-built behind
        if os.path.isdir(stage) and not os.path.islink(stage):
            shutil.rmtree(stage, ignore_errors=True)
        elif os.path.lexists(stage):
            os.unlink(stage)
        return "failed", str(e)[-300:]
    ok, out = register(need, time.time() - start, how)
    return "restored", "%s in %.0f s; janise register %s" % (how, time.time() - start, "ok" if ok else "FAILED " + out)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("needs", nargs="?", default=os.path.join(HERE, "needs.tsv"))
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only")
    a = ap.parse_args(argv)
    with open(a.needs) as f:
        needs = parse_needs(f.read())
    os.makedirs(STATE, exist_ok=True)
    counts = {}
    with open(os.path.join(STATE, "restore.log"), "a") as logf:
        for need in needs:
            if a.only and a.only not in need.path:
                continue
            state, detail = restore(need, dry=a.dry)
            counts[state] = counts.get(state, 0) + 1
            if state != "ok":
                line = {"at": time.strftime("%FT%TZ", time.gmtime()), "path": need.path, "state": state, "detail": detail}
                print(json.dumps(line), flush=True)
                if not a.dry:
                    logf.write(json.dumps(line) + "\n")
    print("RESTORE_SUMMARY " + " ".join("%s=%d" % kv for kv in sorted(counts.items())), flush=True)
    return 1 if counts.get("failed") else 0


if __name__ == "__main__":
    sys.exit(main())
