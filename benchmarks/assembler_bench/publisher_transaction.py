"""Crash recovery for the dedicated neutral publisher checkout.

The caller holds the existing exclusive publisher lock. A durable marker
is created only on a clean checkout, after fetching main and before writing
generated assets. Never guess ownership of an unmarked dirty checkout.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile

SCHEMA = "ivanka.neutral-publisher-transaction.v1"
ASSETS = frozenset("site/bench/data/" + name for name in (
    "runs.json", "runs.json.gz", "assembler-evidence.json",
    "mapping-diagnostics.json", "live-fork-attestation.json",
    "resource-policy.json", "container-image-ids.json"))
SHA = re.compile(r"[0-9a-f]{40}\Z")


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def sync(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())
    sync(path.parent)


def head(repo):
    return git(repo, "rev-parse", "HEAD").decode().strip()


def changes(repo):
    raw = git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    if not raw:
        return []
    items = []
    for item in raw.rstrip(b"\0").split(b"\0"):
        if len(item)<4 or item[2:3]!=b" ":
            raise ValueError("ambiguous checkout changes")
        code,path = item[:2],item[3:].decode()
        if code not in (b" M",b"M ",b"MM") or path not in ASSETS:
            raise ValueError("checkout contains unowned changes")
        file = repo/path
        if file.is_symlink() or not file.is_file() or file.resolve()!=file:
            raise ValueError("unsafe generated asset")
        items.append(path)
    return items


def no_git_operation(repo):
    for name in ("rebase-merge","rebase-apply","MERGE_HEAD","CHERRY_PICK_HEAD",
                 "REVERT_HEAD","sequencer","index.lock"):
        path = Path(git(repo,"rev-parse","--git-path",name).decode().strip())
        if not path.is_absolute():
            path=repo/path
        if path.exists() or path.is_symlink():
            raise ValueError("unfinished Git operation requires operator review")


def read_marker(repo, marker):
    if marker.is_symlink() or not marker.is_file():
        raise ValueError("unsafe publisher transaction marker")
    row=json.loads(marker.read_bytes())
    if (set(row)!={"schema","repo","head","id"}
            or row["schema"]!=SCHEMA or row["repo"]!=str(repo)
            or not SHA.fullmatch(row["head"])
            or not re.fullmatch(r"[0-9a-f]{32}",row["id"])):
        raise ValueError("publisher transaction identity mismatch")
    return row


def begin(repo, marker):
    repo,marker=Path(repo).resolve(),Path(marker)
    no_git_operation(repo)
    if changes(repo) or marker.exists() or marker.is_symlink():
        raise ValueError("publisher checkout not clean or transaction already open")
    row={"schema":SCHEMA,"repo":str(repo),"head":head(repo),"id":secrets.token_hex(16)}
    pending = marker.with_name("." + marker.name + "." + row["id"])
    try:
        write(pending,(json.dumps(row,sort_keys=True)+"\n").encode())
        # Publish an already-fsynced marker without replacing an existing one.
        os.link(pending,marker,follow_symlinks=False)
        sync(marker.parent)
    finally:
        pending.unlink(missing_ok=True)


def recover(repo, marker):
    repo,marker=Path(repo).resolve(),Path(marker)
    no_git_operation(repo)
    dirty=changes(repo)
    if not marker.exists() and not marker.is_symlink():
        if dirty:
            raise ValueError("unmarked dirty publisher checkout")
        return None
    row=read_marker(repo,marker)
    current=head(repo)
    if dirty and current!=row["head"]:
        raise ValueError("dirty publisher base changed; operator review required")
    # Persist an independent recovery record and both index/worktree patches
    # before changing any owned asset. A changed clean HEAD is preserved by ref.
    base=marker.parent/"publisher-crash-recovery"
    if base.is_symlink():
        raise ValueError("unsafe publisher recovery directory")
    base.mkdir(mode=0o700,exist_ok=True)
    archive=Path(tempfile.mkdtemp(prefix=row["id"]+"-",dir=base))
    sync(base)
    sync(base.parent)
    write(archive/"transaction.json",marker.read_bytes())
    write(archive/"observed-head",(current+"\n").encode())
    if current!=row["head"]:
        git(repo,"update-ref","refs/ivanka-publisher/recovery/"+archive.name,current)
    if dirty:
        patches = {name:git(repo,*args) for name,args in
                   (("worktree.patch",("diff","--binary")),
                    ("index.patch",("diff","--cached","--binary")))}
        for name,data in patches.items():
            write(archive/name,data)
        hashes = {}
        for i,path in enumerate(dirty):
            data=(repo/path).read_bytes()
            hashes[path]=hashlib.sha256(data).hexdigest()
            write(archive/("asset-"+str(i)),data)
        write(archive/"asset-paths.json",(json.dumps(dirty)+"\n").encode())
        sync(archive)
        if (head(repo)!=current or changes(repo)!=dirty or read_marker(repo,marker)!=row
                or any(hashlib.sha256((repo/path).read_bytes()).hexdigest()!=sha
                       for path,sha in hashes.items())
                or git(repo,"diff","--cached","--binary")!=patches["index.patch"]):
            raise ValueError("publisher state changed during recovery")
        git(repo,"restore","--source=HEAD","--staged","--worktree","--",*dirty)
    if changes(repo):
        raise ValueError("publisher recovery did not restore a clean checkout")
    marker.unlink()
    sync(marker.parent)
    return archive


def finish(repo, marker):
    repo,marker=Path(repo).resolve(),Path(marker)
    no_git_operation(repo)
    read_marker(repo,marker)
    if changes(repo):
        raise ValueError("publisher transaction still dirty")
    marker.unlink()
    sync(marker.parent)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("begin","recover","finish"))
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--marker",type=Path,required=True)
    args=p.parse_args()
    result={"begin":begin,"recover":recover,"finish":finish}[args.action](args.repo,args.marker)
    if result is not None:
        print("NEUTRAL_PUBLISHER_RECOVERED",result,flush=True)


if __name__=="__main__":
    main()
