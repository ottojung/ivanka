"""Lossless cold storage of old immutable alignment registry snapshots.

Keep the live pointer, configured direct paths and recent versions in the
original JSON representation. A cold version retains the exact original
SHA-256 and is readable by Versions; never alter a scientific proof.
Run with the publisher lock held so that a refresh cannot race retirement.
"""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import time

NAME = re.compile(r"registry-([0-9a-f]{64})\.json\Z")
PIN = re.compile(r"[0-9a-f]{64}\Z")


def compact(directory, *, keep=(), min_age=86400, apply=False, now=None):
    directory = Path(directory).absolute()
    if directory.resolve() != directory or not directory.is_dir():
        raise ValueError("unsafe registry directory")
    if min_age < 0:
        raise ValueError("negative age")
    now = time.time() if now is None else now
    keep = set(keep)
    if any(not PIN.fullmatch(pin) for pin in keep):
        raise ValueError("invalid retained digest")
    pointer = directory / "latest"
    if pointer.resolve() != pointer or not pointer.is_file():
        raise ValueError("missing or unsafe latest pointer")
    pointer_bytes = pointer.read_bytes()
    pin, path = pointer_bytes.decode().split()
    if not PIN.fullmatch(pin) or Path(path) != directory / ("registry-" + pin + ".json"):
        raise ValueError("latest pointer differs")
    current = Path(path)
    if current.resolve() != current or not current.is_file() or hashlib.sha256(current.read_bytes()).hexdigest() != pin:
        raise ValueError("latest registry differs")
    keep.add(pin)
    for path in sorted(directory.iterdir()):
        match = NAME.fullmatch(path.name)
        if not match:
            continue
        pin = match.group(1)
        if pin in keep:
            continue
        if path.is_symlink() or not path.is_file():
            raise ValueError("unsafe registry source: " + str(path))
        st = path.stat()
        if now - st.st_mtime < min_age:
            continue
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != pin:
            raise ValueError("registry digest differs: " + str(path))
        archived = path.with_suffix(".json.gz")
        if archived.is_symlink():
            raise ValueError("unsafe archive destination")
        compressed = gzip.compress(raw, compresslevel=6, mtime=0)
        if len(compressed) >= len(raw):
            continue
        if archived.exists():
            if not archived.is_file() or gzip.decompress(archived.read_bytes()) != raw:
                raise ValueError("existing archive differs: " + str(archived))
        elif apply:
            fd, temp = tempfile.mkstemp(prefix=".registry-compact-", dir=directory)
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(compressed)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.chmod(temp, st.st_mode & 0o777)
                os.link(temp, archived)
            finally:
                os.unlink(temp)
        if apply:
            if gzip.decompress(archived.read_bytes()) != raw:
                raise ValueError("archived registry differs")
            fd = os.open(directory, os.O_RDONLY)
            try:
                os.fsync(fd)
                current_st = path.lstat()
                if (pointer.read_bytes() != pointer_bytes or path.is_symlink() or
                    (current_st.st_dev,current_st.st_ino,current_st.st_size,current_st.st_mtime_ns) !=
                    (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns) or path.read_bytes() != raw):
                    raise ValueError("registry or pointer changed")
                path.unlink()
                os.fsync(fd)
            finally:
                os.close(fd)
        yield {"pin":pin,"status":"compacted" if apply else "planned",
               "original_bytes":len(raw),"archive_bytes":archived.stat().st_size if archived.exists() else len(compressed)}


def retire_pending(directory, *, apply=False, now=None):
    """Under the publisher lock, retire only abandoned reserved staging names.

    A pending filename is not a published registry identity. Keep a grace
    period even under the lock, never follow a symlink, and leave all other
    names untouched. The caller must first verify the current registry.
    """
    directory = Path(directory).absolute()
    if directory.resolve() != directory or not directory.is_dir():
        raise ValueError("unsafe registry directory")
    now = time.time() if now is None else now
    count = saved = 0
    for path in sorted(directory.iterdir()):
        if not re.fullmatch(r"pending-[0-9]{8}T[0-9]{6}Z-[0-9]+\.json(?:\.jsonl)?", path.name):
            continue
        st = path.lstat()
        if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1
                or st.st_uid != os.getuid() or now - st.st_mtime < 3600):
            continue
        if apply:
            current = path.lstat()
            if (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns) != (
                    current.st_dev, current.st_ino, current.st_size,
                    current.st_mtime_ns, current.st_ctime_ns):
                raise ValueError("pending registry changed")
            path.unlink()
        count += 1
        saved += st.st_size
    return {"pending_files": count, "pending_bytes": saved}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path)
    p.add_argument("--keep",action="append",default=[])
    p.add_argument("--keep-file",type=Path)
    p.add_argument("--min-age",type=int,default=86400)
    p.add_argument("--apply",action="store_true")
    args=p.parse_args()
    keep=set(args.keep)
    if args.keep_file:
        keep.update(args.keep_file.read_text().split())
    count=saved=0
    for row in compact(args.directory,keep=keep,min_age=args.min_age,apply=args.apply):
        count+=1
        saved+=row["original_bytes"]-row["archive_bytes"]
        print(json.dumps(row,sort_keys=True),flush=True)
    print(json.dumps({"versions":count,"bytes_saved":saved,
                      **retire_pending(args.directory,apply=args.apply)}),flush=True)


if __name__=="__main__":
    main()
