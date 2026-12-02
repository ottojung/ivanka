"""Lossless optional gzip storage of the committed benchmark snapshot.

The public Pages artifact always contains the original plain runs.json bytes.
A checkout may carry exactly one representation; mixed or symlinked assets
fail closed. Writers preserve the checkout's representation and compare
logical bytes/JSON rather than compressed frame bytes.
"""
import gzip
import json
import os
from pathlib import Path
import tempfile

PLAIN = "runs.json"
COMPRESSED = PLAIN+".gz"


def path(site, *, missing_ok=False):
    data = Path(site)/"data"
    plain,compressed = data/PLAIN,data/COMPRESSED
    for p in (plain,compressed):
        if p.is_symlink() or (p.exists() and not p.is_file()):
            raise ValueError("unsafe run snapshot representation")
    if plain.is_file() and compressed.is_file():
        raise ValueError("ambiguous run snapshot representations")
    if compressed.is_file():
        return compressed
    if plain.is_file() or missing_ok:
        return plain
    raise ValueError("missing run snapshot")


def read_bytes(site):
    p=path(site)
    raw=p.read_bytes()
    return gzip.decompress(raw) if p.name==COMPRESSED else raw


def read(site):
    return json.loads(read_bytes(site))


def encode(payload,target):
    if not isinstance(payload,bytes):
        raise TypeError("logical run snapshot bytes required")
    return gzip.compress(payload,compresslevel=4,mtime=0) if Path(target).name==COMPRESSED else payload


def atomic_write(target,payload):
    if target.is_symlink():
        raise ValueError("unsafe run snapshot destination")
    fd,tmp=tempfile.mkstemp(prefix="."+target.name+".",suffix=".pending",dir=target.parent)
    temp=Path(tmp)
    try:
        with os.fdopen(fd,"wb") as stream:
            os.fchmod(stream.fileno(),0o644)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)


def write_bytes(site,payload):
    target=path(site,missing_ok=True)
    if target.is_file() and read_bytes(site)==payload:
        return False
    atomic_write(target,encode(payload,target))
    return True


def replace_json(source,destination):
    """Preserve formatting/bytes when canonical JSON has not changed."""
    def canonical(site):
        return json.dumps(read(site),sort_keys=True,separators=(",",":"))
    if canonical(source)==canonical(destination):
        return False
    return write_bytes(destination,read_bytes(source))


def migrate(site):
    """Explicit source-only conversion in a caller-owned idle checkout."""
    plain=path(site)
    if plain.name!=PLAIN:
        return False
    raw=read_bytes(site)
    json.loads(raw)
    compressed=plain.with_name(COMPRESSED)
    frame=encode(raw,compressed)
    if gzip.decompress(frame)!=raw:
        raise ValueError("gzip logical snapshot differs")
    atomic_write(compressed,frame)
    if plain.read_bytes()!=raw or gzip.decompress(compressed.read_bytes())!=raw:
        compressed.unlink()
        raise ValueError("source snapshot changed during migration")
    plain.unlink()
    return True


def materialize(site):
    """Only in the disposable Pages build destination, preserve public URL."""
    compressed=path(site)
    if compressed.name==PLAIN:
        return False
    raw=read_bytes(site)
    plain=compressed.with_name(PLAIN)
    atomic_write(plain,raw)
    if plain.read_bytes()!=raw:
        raise ValueError("materialized snapshot differs")
    compressed.unlink()
    return True
