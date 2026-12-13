"""Lossless optional gzip storage of the committed benchmark snapshot.

The public Pages artifact always contains the original plain runs.json bytes.
A checkout may carry exactly one representation; mixed or symlinked assets
fail closed. Writers preserve the checkout's representation and compare
logical bytes/JSON rather than compressed frame bytes.
"""
from contextlib import contextmanager
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import tempfile

PLAIN = "runs.json"
COMPRESSED = PLAIN+".gz"
CHUNK = 1024 * 1024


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


def _copy(source,destination):
    while True:
        chunk=source.read(CHUNK)
        if not chunk:
            return
        destination.write(chunk)


def _digest(stream):
    value=hashlib.sha256()
    while True:
        chunk=stream.read(CHUNK)
        if not chunk:
            return value.hexdigest()
        value.update(chunk)


@contextmanager
def _logical_stream(target):
    """Yield the logical snapshot bytes without materializing them."""
    with target.open("rb") as raw:
        if target.name==COMPRESSED:
            with gzip.GzipFile(fileobj=raw,mode="rb") as stream:
                yield stream
        else:
            yield raw


def logical_stream(target):
    """Yield one snapshot file's logical bytes without materializing them."""
    return _logical_stream(Path(target))


def _same_logical(target,source):
    """Compare on disk and candidate snapshots in bounded chunks."""
    with _logical_stream(target) as old, source.open("rb") as new:
        return _digest(old)==_digest(new)


def _gzip_file(source,target):
    """Encode one file exactly like encode(), but as a bounded stream."""
    fd,name=tempfile.mkstemp(prefix="."+target.name+".",suffix=".pending",
                            dir=target.parent)
    pending=Path(name)
    try:
        with os.fdopen(fd,"wb") as raw:
            os.fchmod(raw.fileno(),0o644)
            with gzip.GzipFile(fileobj=raw,mode="wb",compresslevel=4,
                               mtime=0,filename="") as stream:
                with source.open("rb") as input:
                    _copy(input,stream)
            raw.flush()
            os.fsync(raw.fileno())
        return pending
    except BaseException:
        pending.unlink(missing_ok=True)
        raise


def write_json(site,document):
    """Write one canonical JSON snapshot without materializing its bytes.

    The logical payload is exactly
    ``(json.dumps(document,sort_keys=True,separators=(",",":"))+"\\n").encode()``.
    The candidate is streamed to a private file, compared with the checkout
    representation in bounded chunks, and only then atomically installed.
    """
    target=path(site,missing_ok=True)
    pending=_document(target,document)
    try:
        if target.is_file() and _same_logical(target,pending):
            return False
        if target.name==COMPRESSED:
            encoded=_gzip_file(pending,target)
            try:
                encoded.replace(target)
            finally:
                encoded.unlink(missing_ok=True)
        else:
            pending.replace(target)
            pending=None
        return True
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)


def _document(target,document,*,indent=None):
    """Stream one JSON document to a private sibling file and return it."""
    fd,name=tempfile.mkstemp(prefix="."+target.name+".",suffix=".pending",
                            dir=target.parent)
    pending=Path(name)
    try:
        with os.fdopen(fd,"w",encoding="utf-8",newline="\n") as stream:
            os.fchmod(stream.fileno(),0o644)
            json.dump(document,stream,sort_keys=True,indent=indent,
                      separators=(",",":") if indent is None else None)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        return pending
    except BaseException:
        pending.unlink(missing_ok=True)
        raise


def write_json_file(target,document,*,indent=None):
    """Write one canonical JSON document to an ordinary file target.

    The payload is exactly ``json.dumps(document,sort_keys=True,
    separators=(",",":"))+"\\n"`` (or the default ``indent`` form), encoded
    incrementally from the live document rather than materialized as one
    string and one byte copy beside it.
    """
    target=Path(target)
    if target.is_symlink():
        raise ValueError("unsafe JSON destination")
    pending=_document(target,document,indent=indent)
    try:
        pending.replace(target)
    finally:
        pending.unlink(missing_ok=True)


def canonical_sha256(document):
    """Digest the canonical JSON encoding without materializing it.

    Equal digests mean two in-memory documents would serialize to the same
    bytes, which is the identity replace_json compares on disk.
    """
    digest=hashlib.sha256()
    encoder=json.JSONEncoder(sort_keys=True,separators=(",",":"))
    for chunk in encoder.iterencode(document):
        digest.update(chunk.encode("utf-8"))
    return digest.hexdigest()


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


_SPOOL_LIMIT = 64 * 1024 * 1024


class _LimitedSink:
    """Collect one spooled value while enforcing the per-value bound."""

    def __init__(self):
        self.buffer = io.BytesIO()

    def write(self, data):
        self.buffer.write(data)
        if self.buffer.tell() > _SPOOL_LIMIT:
            raise ValueError("spooled snapshot value exceeds bound")

    def getvalue(self):
        return self.buffer.getvalue()


class SpooledRun:
    """One run's metadata plus its samples spooled as canonical JSON files."""

    def __init__(self, meta, sample_paths):
        self.meta = meta
        self.sample_paths = list(sample_paths)

    def iter_samples(self):
        for sample_path in self.sample_paths:
            yield json.loads(sample_path.read_bytes())


class SpooledReport:
    """A runs document split for bounded validation.

    ``top`` holds scalar top-level values; container values are spooled to
    files in ``top_paths`` and loaded one at a time with :meth:`load_top`.
    Sample files hold canonical JSON, so concatenating them in sorted-key
    order reproduces the canonical encoding of the corresponding run.
    """

    def __init__(self, top, top_paths, runs):
        self.top = top
        self.top_paths = top_paths
        self.runs = runs

    def load_top(self, key):
        return json.loads(self.top_paths[key].read_bytes())

    def iter_runs(self):
        """Yield ``(meta, samples_factory)`` pairs with fresh iterators."""
        for run in self.runs:
            yield run.meta, run.iter_samples


@contextmanager
def spooled_runs(site, directory):
    """Spool the runs document under ``directory`` one sample at a time.

    Only one sample (or run metadata object) is resident while spooling.
    The spool directory is removed on exit, including on validation errors.
    """
    from .branch_stream import JSONStream

    directory = Path(directory)
    spool = Path(tempfile.mkdtemp(prefix="runs-", dir=directory))
    try:
        top, top_paths, runs = {}, {}, []
        counter = [0]

        def next_path(prefix):
            counter[0] += 1
            return spool / ("%s-%06d.json" % (prefix, counter[0]))

        def spool_value(stream, prefix):
            target = next_path(prefix)
            sink = _LimitedSink()
            stream.copy_value(sink)
            value = json.loads(sink.getvalue())
            canonical = json.dumps(
                value, sort_keys=True, separators=(",", ":"),
                allow_nan=False).encode("utf-8")
            target.write_bytes(canonical)
            return target

        def spool_sample(stream):
            sink = _LimitedSink()
            stream.copy_value(sink)
            value = json.loads(sink.getvalue())
            canonical = json.dumps(
                value, sort_keys=True, separators=(",", ":"),
                allow_nan=False).encode("utf-8")
            target = next_path("sample")
            target.write_bytes(canonical)
            return target

        with logical_stream(path(site)) as source:
            stream = JSONStream(source)
            stream.expect("{")
            seen_runs = False
            while True:
                char = stream.peek()
                if char == "}":
                    stream.expect("}")
                    break
                if char == ",":
                    stream.expect(",")
                    continue
                key = stream.read_string()
                stream.expect(":")
                if key != "runs":
                    if stream.peek() in '"-0123456789tfn':
                        top[key] = stream.read_value(limit=1 << 20)
                    else:
                        top_paths[key] = spool_value(stream, "top")
                    continue
                seen_runs = True
                stream.expect("[")
                while True:
                    char = stream.peek()
                    if char == "]":
                        stream.expect("]")
                        break
                    if char == ",":
                        stream.expect(",")
                        continue
                    stream.expect("{")
                    meta_buffer = _LimitedSink()
                    meta_buffer.write(b"{")
                    first_meta = True
                    sample_paths = []
                    while True:
                        char = stream.peek()
                        if char == "}":
                            stream.expect("}")
                            break
                        if char == ",":
                            stream.expect(",")
                            continue
                        run_key = stream.read_string()
                        stream.expect(":")
                        if run_key == "samples":
                            stream.expect("[")
                            while True:
                                char = stream.peek()
                                if char == "]":
                                    stream.expect("]")
                                    break
                                if char == ",":
                                    stream.expect(",")
                                    continue
                                sample_paths.append(spool_sample(stream))
                        else:
                            if not first_meta:
                                meta_buffer.write(b",")
                            first_meta = False
                            meta_buffer.write(json.dumps(run_key).encode("utf-8"))
                            meta_buffer.write(b":")
                            stream.copy_value(meta_buffer)
                    meta_buffer.write(b"}")
                    meta = json.loads(meta_buffer.getvalue())
                    runs.append(SpooledRun(meta, sample_paths))
            stream.finish()
        if not seen_runs:
            raise ValueError("unsupported public result schema")
        yield SpooledReport(top, top_paths, runs)
    finally:
        shutil.rmtree(spool, ignore_errors=True)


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
