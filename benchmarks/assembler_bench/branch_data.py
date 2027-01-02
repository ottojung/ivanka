"""Lossless atomic benchmark snapshot on the dedicated benchmark-data branch.

Only this module writes that branch. Source commits and benchmark worktrees
remain independent. Each update is a signed root commit with a single gzip
bundle; an exact-ref lease protects competing writers.

Transport staging: the v1 frame stores every asset literally. The v2 frame
keeps the same logical assets but may store the combined run's sample list as
references to the physical/synthetic source rows, which remain the sole
stored copies. A combined row is exactly its source row with the cohort
prefix (R-/S-) on the alias and the family defaulted to physical. Readers
expand references back to the canonical bytes and verify the logical digest;
old readers reject the unknown schema and a newer stage fails closed.
An unknown schema, stage or encoding raises UnsupportedSnapshot (a
ValueError) so a long-running consumer can distinguish retryable version
skew from corruption without weakening the fail-closed default.

Transport bounds are explicit and fail closed: a compressed frame is at most
MAX_COMPRESSED, a decoded frame at most MAX_DECODED, one transported sample row
at most MAX_SAMPLE, the logical runs.json that a v2 reader rebuilds from its
references at most MAX_LOGICAL (every other asset is stored literally, so it
stays within MAX_DECODED), and the shared scanner retains at most one string
(branch_stream.MAX_STRING) or one decoded value (branch_stream.MAX_VALUE).
Each bound applies to one frame or value, never to the whole document.
"""
import argparse
import contextlib
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from . import branch_stream, run_storage

REF = "refs/heads/benchmark-data"
REMOTE = "git@github.com:ottojung/ivanka.git"
FILENAME = "snapshot.gz"
SCHEMA = "ivanka.assembler-bench.branch-snapshot.v1"
SCHEMA_V2 = "ivanka.assembler-bench.branch-snapshot.v2"
TRANSPORT_STAGE = 1
COMBINED_ENCODING = "combined-samples-reference-v1"
SIGNER = "08AF2726387BD4A4C87DF1821BEDDF96D7B1BA2B"
MAX_COMPRESSED = 90 * 1024 * 1024
MAX_DECODED = 512 * 1024 * 1024
# The v2 combined run repeats every physical and synthetic row, so the logical
# runs.json is about twice its transported size. It is rebuilt and checked
# against its signed length and digest, never read from the frame as one
# literal value, so it has its own bound.
MAX_LOGICAL = 1024 * 1024 * 1024
# One transported sample row is a few hundred kilobytes; this only bounds a
# single decoded row, never the whole document.
MAX_SAMPLE = 16 * 1024 * 1024
ASSETS = (
    "runs.json", "history.json", "mapping-diagnostics.json",
    "assembler-evidence.json", "container-image-ids.json",
    "live-fork-attestation.json", "resource-policy.json",
)


def _logical_limit(name):
    """Largest logical size a v2 frame may declare for one asset."""
    return MAX_LOGICAL if name == "runs.json" else MAX_DECODED


class UnsupportedSnapshot(ValueError):
    """A valid frame that needs a newer transport reader than this checkout.

    Long-running consumers treat this as retryable version skew, not as
    corruption: the publisher may legitimately be ahead of them. It remains
    a ``ValueError`` so old callers still fail closed.
    """


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def canonical(document):
    """The exact compact encoding of the public run report."""
    return (json.dumps(document, sort_keys=True, separators=(",", ":"))
            + "\n").encode()


def _canonical_chunks(document, depth=4):
    """Exact compact JSON fragments, splitting the usual run/sample structure.

    Only a parsed JSON object is passed by the transport encoder. Retain the
    original encoder for subtrees and unusual dictionary keys; this is not a
    different canonicalization or a bound on an individual subtree.
    """
    if depth and isinstance(document, dict) and all(isinstance(k, str) for k in document):
        yield b"{"
        for i, key in enumerate(sorted(document)):
            if i:
                yield b","
            yield json.dumps(key, ensure_ascii=True).encode()
            yield b":"
            yield from _canonical_chunks(document[key], depth-1)
        yield b"}"
    elif depth and isinstance(document, (list, tuple)):
        yield b"["
        for i, item in enumerate(document):
            if i:
                yield b","
            yield from _canonical_chunks(item, depth-1)
        yield b"]"
    else:
        yield json.dumps(document, sort_keys=True, separators=(",", ":")).encode()


def _canonical_matches(value, document):
    """Prove byte-for-byte inverse equality without a second full report."""
    offset = 0
    original = memoryview(value)
    for chunk in _canonical_chunks(document):
        end = offset + len(chunk)
        if original[offset:end] != chunk:
            return False
        offset = end
    return offset + 1 == len(value) and original[offset:] == b"\n"


def source_rows(runs, *, fail):
    """Map prefixed aliases to the one literal physical/synthetic source row."""
    source = {}
    for run in runs:
        if not isinstance(run, dict):
            raise fail("invalid transported run")
        cohort = run.get("cohort")
        if cohort not in ("real", "synthetic"):
            continue
        prefix = "R-" if cohort == "real" else "S-"
        samples = run.get("samples")
        if not isinstance(samples, list):
            raise fail("invalid transported source samples")
        for sample in samples:
            if not isinstance(sample, dict) or not isinstance(sample.get("alias"), str):
                raise fail("invalid transported source sample")
            alias = prefix + sample["alias"]
            if alias in source:
                raise fail("duplicate transported source alias")
            source[alias] = sample
    return source


def expand_runs(document):
    """Rebuild combined sample rows from their source rows in place."""
    def fail(message):
        return ValueError(message)

    if not isinstance(document, dict) or not isinstance(document.get("runs"), list):
        raise fail("invalid transported runs")
    runs = document["runs"]
    source = source_rows(runs, fail=fail)
    for run in runs:
        if not isinstance(run, dict) or run.get("cohort") != "combined":
            continue
        samples = run.get("samples")
        if not isinstance(samples, list):
            raise fail("invalid transported combined samples")
        expanded = []
        for item in samples:
            if isinstance(item, str):
                origin = source.get(item)
                if origin is None:
                    raise fail("unknown combined sample reference")
                expanded.append({**origin, "alias": item,
                                 "family": origin.get("family", "physical")})
            elif isinstance(item, dict):
                # A literal row is retained when it is not exactly derivable.
                expanded.append(item)
            else:
                raise fail("invalid combined sample entry")
        run["samples"] = expanded
    return document


def _encode_runs_to(value, document, sink):
    """Write a deduplicated runs payload to ``sink``; return (bytes, sha256).

    None means the frame must stay literal (v1): the original bytes are not
    canonical, a combined row is not exactly derivable, or the order is not
    the documented lexicographic one. The transport is emitted in bounded
    canonical fragments so it never has to be one resident byte string.
    """
    if not isinstance(document, dict) or not isinstance(document.get("runs"), list):
        return None
    runs = document["runs"]
    try:
        source = source_rows(runs, fail=ValueError)
    except ValueError:
        return None
    changed = False
    for run in runs:
        if run.get("cohort") != "combined":
            continue
        samples = run.get("samples")
        if not isinstance(samples, list):
            return None
        aliases = [sample.get("alias") if isinstance(sample, dict) else None
                   for sample in samples]
        if (any(not isinstance(alias, str) for alias in aliases)
                or aliases != sorted(aliases) or len(set(aliases)) != len(aliases)):
            continue
        refs = []
        for sample, alias in zip(samples, aliases):
            origin = source.get(alias)
            if origin is None or {**origin, "alias": alias,
                                  "family": origin.get("family", "physical")} != sample:
                break
            refs.append(alias)
        else:
            run["samples"] = refs
            changed = True
    if not changed:
        return None
    hasher = hashlib.sha256()
    length = 0
    for chunk in _canonical_chunks(document):
        sink.write(chunk)
        hasher.update(chunk)
        length += len(chunk)
    sink.write(b"\n")
    hasher.update(b"\n")
    length += 1
    # Expanding the same document in place proves the exact inverse: the
    # final canonical bytes must equal the original payload.
    if not _canonical_matches(value, expand_runs(document)):
        return None
    return length, hasher.hexdigest()


def encode_runs(value, document):
    """Return a deduplicated runs payload with byte-identical expansion."""
    output = io.BytesIO()
    result = _encode_runs_to(value, document, output)
    return None if result is None else output.getvalue()


def _validate_assets(files):
    if set(files) != set(ASSETS):
        raise ValueError("incomplete public assets")
    entries = {}
    for name in ASSETS:
        value = files[name]
        if not isinstance(value, bytes) or not value:
            raise ValueError("invalid asset bytes: " + name)
        if name == "runs.json":
            try:
                branch_stream.validate(io.BytesIO(value))
            except branch_stream.StreamError:
                # An unusual but valid value may exceed a per-value scanner
                # bound; the materializing parser preserves the old outcome.
                json.loads(value.decode("utf-8"))
        else:
            json.loads(value.decode("utf-8"))
        entries[name] = {"bytes": len(value), "sha256": digest(value)}
    return entries


def pack(files, *, stage=0):
    """Build one deterministic gzip frame.

    stage 0 is the literal v1 transport. stage 1 stores combined samples as
    references when exact expansion is proven; otherwise it safely falls back
    to the literal v1 form.
    """
    if stage not in (0, TRANSPORT_STAGE):
        raise ValueError("unsupported transport stage")
    entries = _validate_assets(files)
    transport = None
    spool = tempfile.TemporaryFile() if stage == TRANSPORT_STAGE else None
    try:
        if stage == TRANSPORT_STAGE:
            runs = files["runs.json"]
            result = _encode_runs_stream(
                lambda: contextlib.nullcontext(io.BytesIO(runs)), spool)
            if result is _MATERIALIZE:
                spool.seek(0)
                spool.truncate()
                document = json.loads(runs.decode("utf-8"))
                materialized = _encode_runs_to(runs, document, spool)
                del document
                result = (len(runs), digest(runs), materialized)
            logical, logical_sha, materialized = result
            if (entries["runs.json"]["bytes"] != logical
                    or entries["runs.json"]["sha256"] != logical_sha):
                raise ValueError("run snapshot changed during transport")
            if materialized is not None:
                if any(entry["bytes"] > _logical_limit(name)
                       for name, entry in entries.items()):
                    raise ValueError("benchmark snapshot exceeds logical asset limit")
                entries["runs.json"].update(
                    {"transport_bytes": materialized[0],
                     "transport_sha256": materialized[1],
                     "encoding": COMBINED_ENCODING})
                transport = materialized
        header_document = ({"schema": SCHEMA, "assets": entries} if transport is None else
                           {"schema": SCHEMA_V2, "stage": TRANSPORT_STAGE,
                            "assets": entries})
        header = json.dumps(header_document, separators=(",", ":")).encode() + b"\n"
        stored = sum(transport[0] if name == "runs.json" and transport is not None
                     else entries[name]["bytes"] for name in ASSETS)
        if len(header) + stored > MAX_DECODED:
            raise ValueError("benchmark snapshot exceeds decoded limit")

        def payloads(name):
            if name == "runs.json" and transport is not None:
                spool.seek(0)
                while True:
                    chunk = spool.read(1 << 20)
                    if not chunk:
                        return
                    yield chunk
            else:
                yield files[name]

        return _frame(header, payloads)
    finally:
        if spool is not None:
            spool.close()


def _read(stream, count, remaining, name):
    if type(count) is not int or count <= 0:
        raise ValueError("invalid asset length: " + name)
    if count > remaining:
        raise ValueError("invalid decoded snapshot size")
    value = stream.read(count)
    if len(value) != count:
        raise ValueError("invalid asset length: " + name)
    return value


def _finish(stream, remaining):
    if stream.read(1):
        if not remaining:
            raise ValueError("invalid decoded snapshot size")
        raise ValueError("unexpected trailing snapshot bytes")


def _unpack_v1(stream, document, header_bytes, inspect_runs, retain_assets):
    entries = document["assets"]
    if document.get("schema") != SCHEMA or set(entries) != set(ASSETS):
        raise ValueError("invalid snapshot schema or assets")
    result = {}
    remaining = MAX_DECODED - header_bytes
    for name in ASSETS:
        entry = entries[name]
        count = entry["bytes"]
        value = _read(stream, count, remaining, name)
        if digest(value) != entry["sha256"]:
            raise ValueError("asset digest mismatch: " + name)
        parsed = json.loads(value.decode("utf-8"))
        if name == "runs.json" and inspect_runs is not None:
            inspect_runs(parsed)
        del parsed
        if retain_assets:
            result[name] = value
        del value
        remaining -= count
    _finish(stream, remaining)
    return result


def _unpack_v2(stream, document, header_bytes, inspect_runs, retain_assets):
    stage = document.get("stage")
    if type(stage) is not int:
        raise ValueError("invalid snapshot transport stage")
    if stage != TRANSPORT_STAGE:
        raise UnsupportedSnapshot("unsupported snapshot transport stage")
    entries = document.get("assets")
    if not isinstance(entries, dict) or set(entries) != set(ASSETS):
        raise ValueError("invalid snapshot schema or assets")
    # The decoded budget bounds the transported bytes, exactly as it bounds
    # the literal v1 frame. The reconstructed logical asset is bounded
    # separately by its own length and digest below.
    result = {}
    remaining = MAX_DECODED - header_bytes
    for name in ASSETS:
        entry = entries[name]
        if not isinstance(entry, dict):
            raise ValueError("invalid asset entry: " + name)
        logical = entry.get("bytes")
        if type(logical) is not int or logical <= 0 or logical > _logical_limit(name):
            raise ValueError("invalid asset length: " + name)
        if name == "runs.json":
            encoding = entry.get("encoding")
            if not isinstance(encoding, str):
                raise ValueError("invalid snapshot transport encoding")
            if encoding != COMBINED_ENCODING:
                raise UnsupportedSnapshot("unsupported snapshot transport encoding")
            stored = entry.get("transport_bytes")
            value = _read(stream, stored, remaining, name)
            if digest(value) != entry.get("transport_sha256"):
                raise ValueError("asset digest mismatch: " + name)
            parsed = expand_runs(json.loads(value.decode("utf-8")))
            if retain_assets:
                value = canonical(parsed)
                logical_size, logical_digest = len(value), digest(value)
            else:
                # Identity and report-only readers need no second full
                # expanded byte string beside the parsed snapshot.
                del value
                hasher = hashlib.sha256()
                logical_size = 0
                for chunk in _canonical_chunks(parsed):
                    logical_size += len(chunk)
                    if logical_size >= logical:
                        raise ValueError("asset digest mismatch: " + name)
                    hasher.update(chunk)
                hasher.update(b"\n")
                logical_size += 1
                logical_digest = hasher.hexdigest()
                value = None
            if logical_size != logical or logical_digest != entry.get("sha256"):
                raise ValueError("asset digest mismatch: " + name)
            if inspect_runs is not None:
                inspect_runs(parsed)
            del parsed
            remaining -= stored
        else:
            value = _read(stream, logical, remaining, name)
            if digest(value) != entry.get("sha256"):
                raise ValueError("asset digest mismatch: " + name)
            json.loads(value.decode("utf-8"))
            remaining -= logical
        if retain_assets:
            result[name] = value
        del value
    _finish(stream, remaining)
    return result


def _unpack(frame, *, inspect_runs, retain_assets):
    if not 0 < len(frame) <= MAX_COMPRESSED:
        raise ValueError("invalid compressed snapshot size")
    # Validate and retain one asset at a time, rather than copying the whole
    # decoded snapshot into a second body buffer before parsing its assets.
    with gzip.GzipFile(fileobj=io.BytesIO(frame)) as stream:
        line = stream.readline(min(16385, MAX_DECODED + 1))
        if len(line) > MAX_DECODED:
            raise ValueError("invalid decoded snapshot size")
        if not line.endswith(b"\n"):
            raise ValueError("invalid snapshot header")
        document = json.loads(line[:-1])
        if not isinstance(document, dict):
            raise ValueError("invalid snapshot header")
        schema = document.get("schema")
        if schema == SCHEMA:
            assets = _unpack_v1(stream, document, len(line), inspect_runs, retain_assets)
        elif schema == SCHEMA_V2:
            assets = _unpack_v2(stream, document, len(line), inspect_runs, retain_assets)
        elif not isinstance(schema, str):
            raise ValueError("invalid snapshot schema")
        else:
            raise UnsupportedSnapshot("unsupported snapshot schema")
        # These lengths and digests have been checked against every logical
        # asset, including expanded v2 runs and the end of the frame.
        identity = tuple((name, document["assets"][name]["bytes"],
                          document["assets"][name]["sha256"]) for name in ASSETS)
        return assets, identity


def unpack(frame, *, inspect_runs=None):
    """Validate assets and optionally inspect the already parsed run report.

    The callback is read-only; its observations are not a verified snapshot
    until the complete frame has been validated and read back.
    """
    return _unpack(frame, inspect_runs=inspect_runs, retain_assets=True)[0]


def verified_asset_identity(frame, *, inspect_runs=None):
    """Validate the complete frame without retaining its decoded assets."""
    return _unpack(frame, inspect_runs=inspect_runs, retain_assets=False)[1]


def unpack_report(frame):
    """Return the parsed run report after validating every asset in the frame.

    For read-only consumers: v2 combined rows can share nested values with
    their source rows. Do not mutate the report. Avoid retaining decoded asset
    bytes or parsing runs.json a second time. No result escapes a failed frame.
    """
    report = []
    _unpack(frame, inspect_runs=report.append, retain_assets=False)
    return report[0]


class _DigestingReader:
    """File-like view that records the logical length and SHA-256."""

    def __init__(self, source):
        self._source = source
        self.length = 0
        self._digest = hashlib.sha256()

    def read(self, count=-1):
        chunk = self._source.read(count)
        self.length += len(chunk)
        self._digest.update(chunk)
        return chunk

    def hexdigest(self):
        return self._digest.hexdigest()


def _asset_target(site, name):
    """The checkout representation of one public asset."""
    if name == "runs.json":
        return run_storage.path(site)
    path = Path(site) / "data" / name
    if path.is_symlink() or not path.is_file():
        raise ValueError("unsafe public asset path")
    return path


def _stream_asset_entries(site, *, skip=()):
    """Validate and measure assets without retaining their bytes.

    Each asset is decoded by the same bounded scanner the snapshot transport
    uses, so an invalid or oversized document fails before any frame is
    written while only one buffer chunk is resident.
    """
    entries = {}
    for name in ASSETS:
        if name in skip:
            continue
        with run_storage.logical_stream(_asset_target(site, name)) as source:
            reader = _DigestingReader(source)
            branch_stream.validate(reader)
        entries[name] = {"bytes": reader.length, "sha256": reader.hexdigest()}
    return entries


def _frame(header, payloads):
    """Compress a header and the ordered asset payloads into one frame.

    The compressor writes to a private file, so growing the frame does not
    retain a second resizable copy beside the returned bytes. ``filename=""``
    keeps the gzip header free of the temporary file's name.
    """
    with tempfile.TemporaryFile() as output:
        with gzip.GzipFile(filename="", fileobj=output, mode="wb",
                           compresslevel=4, mtime=0) as stream:
            stream.write(header)
            for name in ASSETS:
                for chunk in payloads(name):
                    stream.write(chunk)
        length = output.tell()
        if length > MAX_COMPRESSED:
            raise ValueError("snapshot exceeds GitHub raw file size budget")
        output.seek(0)
        return output.read()


def prepare(site, *, stage=0):
    """Pack a validated public site without retaining all assets at once."""
    from .site_build import validate_public_site
    from .public_vocabulary import scan_tree
    site = Path(site)
    validate_public_site(site)
    if scan_tree(site):
        raise ValueError("public vocabulary validation failed")
    if stage not in (0, TRANSPORT_STAGE):
        raise ValueError("unsupported transport stage")
    entries = {}
    transport = None
    spool = tempfile.TemporaryFile() if stage == TRANSPORT_STAGE else None
    try:
        if stage == TRANSPORT_STAGE:
            def open_runs():
                return run_storage.logical_stream(_asset_target(site, "runs.json"))

            result = _encode_runs_stream(open_runs, spool)
            if result is _MATERIALIZE:
                spool.seek(0)
                spool.truncate()
                runs = run_storage.read_bytes(site)
                document = json.loads(runs)
                materialized = _encode_runs_to(runs, document, spool)
                del document
                result = (len(runs), digest(runs), materialized)
                del runs
            logical, logical_sha, materialized = result
            entries["runs.json"] = {"bytes": logical, "sha256": logical_sha}
            if materialized is not None:
                if any(entry["bytes"] > _logical_limit(name)
                       for name, entry in entries.items()):
                    raise ValueError("benchmark snapshot exceeds logical asset limit")
                entries["runs.json"].update(
                    {"transport_bytes": materialized[0],
                     "transport_sha256": materialized[1],
                     "encoding": COMBINED_ENCODING})
                transport = materialized
        entries.update(_stream_asset_entries(
            site, skip=("runs.json",) if stage == TRANSPORT_STAGE else ()))
        header_document = ({"schema": SCHEMA, "assets": entries} if transport is None else
                           {"schema": SCHEMA_V2, "stage": TRANSPORT_STAGE,
                            "assets": entries})
        header = json.dumps(header_document, separators=(",", ":")).encode() + b"\n"
        stored = sum(transport[0] if name == "runs.json" and transport is not None
                     else entries[name]["bytes"] for name in ASSETS)
        if len(header) + stored > MAX_DECODED:
            raise ValueError("benchmark snapshot exceeds decoded limit")

        def payloads(name):
            if name == "runs.json" and transport is not None:
                spool.seek(0)
                while True:
                    chunk = spool.read(1 << 20)
                    if not chunk:
                        return
                    yield chunk
                return
            with run_storage.logical_stream(_asset_target(site, name)) as source:
                while True:
                    chunk = source.read(1 << 20)
                    if not chunk:
                        return
                    yield chunk

        return _frame(header, payloads)
    finally:
        if spool is not None:
            spool.close()


class _Fallback(Exception):
    """The transported text is not canonical enough for a single-pass scan."""


class _SampleSpool:
    """Source rows staged on disk so expansion never retains the document.

    Every row is canonical JSON at a known offset; one row is decoded at a
    time. This is the same per-row representation ``expand_runs`` derives,
    just not all resident at once.
    """

    def __init__(self, path):
        self.path = Path(path)
        self.index = {}
        self._writer = open(self.path, "wb")
        self._reader = None

    def __contains__(self, alias):
        return alias in self.index

    def put(self, alias, sample):
        payload = json.dumps(sample, sort_keys=True, separators=(",", ":")).encode()
        offset = self._writer.tell()
        self._writer.write(struct.pack(">Q", len(payload)))
        self._writer.write(payload)
        self.index[alias] = offset

    def get(self, alias):
        if self._reader is None:
            self._writer.flush()
            self._reader = open(self.path, "rb")
        self._reader.seek(self.index[alias])
        size = struct.unpack(">Q", self._reader.read(8))[0]
        return json.loads(self._reader.read(size))

    def close(self):
        self._writer.close()
        if self._reader is not None:
            self._reader.close()


def _walk_object(stream, sink, visit):
    stream.expect("{")
    sink.write(b"{")
    first = True
    while stream.peek() != "}":
        if not first:
            stream.expect(",")
            sink.write(b",")
        first = False
        key = stream.read_string()
        sink.write(json.dumps(key).encode())
        stream.expect(":")
        sink.write(b":")
        visit(key, stream, sink)
    stream.expect("}")
    sink.write(b"}")


def _walk_array(stream, sink, visit):
    stream.expect("[")
    sink.write(b"[")
    first = True
    while stream.peek() != "]":
        if not first:
            stream.expect(",")
            sink.write(b",")
        first = False
        visit(stream, sink)
    stream.expect("]")
    sink.write(b"]")


def _spool_sources(stream, spool):
    """Collect source rows from a transported runs document, one row at a time.

    Source rows are the sole stored copy of a sample, so they must be indexed
    before a combined row can be expanded. Only canonical key order (cohort
    before samples) can be scanned in one pass; anything else falls back.
    """
    null = branch_stream.NullSink()

    def visit(key, stream, sink):
        if key != "runs":
            stream.copy_value(sink)
            return

        def run(stream, sink):
            cohort = [None]

            def run_key(key, stream, sink):
                if key == "cohort":
                    cohort[0] = stream.read_value(1024)
                    sink.write(json.dumps(cohort[0]).encode())
                elif key == "samples" and cohort[0] in ("real", "synthetic"):
                    prefix = "R-" if cohort[0] == "real" else "S-"

                    def sample(stream, sink):
                        value = stream.read_value(MAX_SAMPLE)
                        if (not isinstance(value, dict)
                                or not isinstance(value.get("alias"), str)):
                            raise ValueError("invalid transported source sample")
                        alias = prefix + value["alias"]
                        if alias in spool:
                            raise ValueError("duplicate transported source alias")
                        spool.put(alias, value)

                    _walk_array(stream, sink, sample)
                elif key == "samples" and cohort[0] is None:
                    raise _Fallback()
                else:
                    stream.copy_value(sink)

            _walk_object(stream, sink, run_key)

        _walk_array(stream, null, run)

    _walk_object(stream, null, visit)
    stream.finish()


def _emit_expanded(stream, sink, spool):
    """Write the canonical expanded document while decoding one row at a time."""
    def visit(key, stream, sink):
        if key != "runs":
            stream.copy_value(sink)
            return

        def run(stream, sink):
            cohort = [None]

            def run_key(key, stream, sink):
                if key == "cohort":
                    cohort[0] = stream.read_value(1024)
                    sink.write(json.dumps(cohort[0]).encode())
                elif key == "samples" and cohort[0] == "combined":
                    def sample(stream, sink):
                        char = stream.peek()
                        if char == '"':
                            alias = stream.read_string()
                            try:
                                origin = spool.get(alias)
                            except KeyError:
                                raise ValueError(
                                    "unknown combined sample reference") from None
                            sink.write(json.dumps(
                                {**origin, "alias": alias,
                                 "family": origin.get("family", "physical")},
                                sort_keys=True, separators=(",", ":")).encode())
                        elif char == "{":
                            stream.copy_value(sink)
                        else:
                            raise ValueError("invalid combined sample entry")

                    _walk_array(stream, sink, sample)
                elif key == "samples":
                    if cohort[0] is None:
                        raise _Fallback()
                    stream.copy_value(sink)
                else:
                    stream.copy_value(sink)

            _walk_object(stream, sink, run_key)

        _walk_array(stream, sink, run)

    _walk_object(stream, sink, visit)
    sink.write(b"\n")
    stream.finish()


# The bounded transport decision could not be completed; the caller must use
# the exact materializing encoder to preserve the historical outcome.
_MATERIALIZE = object()


def _derivable_samples(stream, spool):
    """Whether one combined samples array is exactly the documented refs list."""
    stream.expect("[")
    derivable = True
    previous = None
    first = True
    while stream.peek() != "]":
        if not first:
            stream.expect(",")
        first = False
        sample = stream.read_value(MAX_SAMPLE)
        if not isinstance(sample, dict) or not isinstance(sample.get("alias"), str):
            derivable = False
            continue
        alias = sample["alias"]
        if previous is not None and alias <= previous:
            derivable = False
        previous = alias
        try:
            origin = spool.get(alias)
        except KeyError:
            derivable = False
            continue
        if {**origin, "alias": alias,
            "family": origin.get("family", "physical")} != sample:
            derivable = False
    stream.expect("]")
    return derivable


def _transport_decisions(stream, spool):
    """One convertibility flag per combined run, without retaining rows."""
    decisions = []

    def visit(key, stream, sink):
        if key != "runs":
            stream.copy_value(sink)
            return

        def run(stream, sink):
            cohort = [None]
            has_samples = [False]

            def run_key(key, stream, sink):
                if key == "cohort":
                    cohort[0] = stream.read_value(1024)
                    sink.write(json.dumps(cohort[0]).encode())
                elif key == "samples" and cohort[0] == "combined":
                    has_samples[0] = True
                    decisions.append(_derivable_samples(stream, spool))
                elif key == "samples":
                    if cohort[0] is None:
                        raise _Fallback()
                    has_samples[0] = True
                    stream.copy_value(sink)
                else:
                    stream.copy_value(sink)

            _walk_object(stream, sink, run_key)
            # The materialized encoder rejects a combined run without a
            # samples list, so the bounded decision must defer to it.
            if cohort[0] == "combined" and not has_samples[0]:
                raise _Fallback()

        _walk_array(stream, sink, run)

    _walk_object(stream, branch_stream.NullSink(), visit)
    stream.finish()
    return decisions


def _emit_transport(stream, sink, decisions):
    """Write the deduplicated document, replacing only proven combined lists."""
    flags = iter(decisions)

    def visit(key, stream, sink):
        if key != "runs":
            stream.copy_value(sink)
            return

        def run(stream, sink):
            cohort = [None]

            def run_key(key, stream, sink):
                if key == "cohort":
                    cohort[0] = stream.read_value(1024)
                    sink.write(json.dumps(cohort[0]).encode())
                elif key == "samples" and cohort[0] == "combined":
                    if next(flags):
                        stream.expect("[")
                        sink.write(b"[")
                        first = True
                        while stream.peek() != "]":
                            if not first:
                                stream.expect(",")
                                sink.write(b",")
                            first = False
                            sample = stream.read_value(MAX_SAMPLE)
                            sink.write(json.dumps(sample["alias"]).encode())
                        stream.expect("]")
                        sink.write(b"]")
                    else:
                        stream.copy_value(sink)
                elif key == "samples":
                    if cohort[0] is None:
                        raise _Fallback()
                    stream.copy_value(sink)
                else:
                    stream.copy_value(sink)

            _walk_object(stream, sink, run_key)

        _walk_array(stream, sink, run)

    _walk_object(stream, sink, visit)
    stream.finish()


class _HashSink:
    """Discard bytes while recording their exact length and SHA-256."""

    def __init__(self):
        self.length = 0
        self._digest = hashlib.sha256()

    def write(self, payload):
        self.length += len(payload)
        self._digest.update(payload)

    def hexdigest(self):
        return self._digest.hexdigest()


def _encode_runs_stream(open_source, sink):
    """Bounded equivalent of `_encode_runs_to` for a re-readable source.

    Returns (logical bytes, logical sha256, transport or None), where
    transport is (bytes, sha256); `_MATERIALIZE` asks the caller to run the
    exact materializing encoder. The fast path proves its result by expanding
    the emitted transport with the same scanner used for signed restores and
    comparing the logical length and digest with the original source.
    """
    with tempfile.TemporaryDirectory(prefix="ivanka-runs-") as directory:
        spool = _SampleSpool(Path(directory) / "samples")
        try:
            with open_source() as source:
                reader = _DigestingReader(source)
                try:
                    _spool_sources(branch_stream.JSONStream(reader), spool)
                except (ValueError, _Fallback):
                    return _MATERIALIZE
                logical, logical_sha = reader.length, reader.hexdigest()
            with open_source() as source:
                try:
                    decisions = _transport_decisions(
                        branch_stream.JSONStream(source), spool)
                except (ValueError, _Fallback):
                    return _MATERIALIZE
            transport = _DigestSink(sink)
            with open_source() as source:
                try:
                    _emit_transport(branch_stream.JSONStream(source),
                                    transport, decisions)
                except (ValueError, _Fallback):
                    return _MATERIALIZE
            transport.write(b"\n")
            if not any(decisions):
                # The materialized encoder returns the literal form before it
                # inspects the inverse, so do not reject anything it accepts.
                return logical, logical_sha, None
            expanded = _HashSink()
            sink.seek(0)
            try:
                _emit_expanded(branch_stream.JSONStream(sink), expanded, spool)
            except (ValueError, _Fallback):
                # The materializing path reproduces the exact historical
                # acceptance or error for this unusual document.
                return _MATERIALIZE
            if expanded.length != logical or expanded.hexdigest() != logical_sha:
                return _MATERIALIZE
            return logical, logical_sha, (transport.length, transport.hexdigest())
        finally:
            spool.close()


class _DigestSink:
    """Write bytes, and digest the exact logical bytes written."""

    def __init__(self, stream):
        self._stream = stream
        self._digest = hashlib.sha256()
        self.length = 0

    def write(self, payload):
        self._stream.write(payload)
        self._digest.update(payload)
        self.length += len(payload)

    def hexdigest(self):
        return self._digest.hexdigest()


def _copy_exact(stream, count, sink, name):
    digest = hashlib.sha256()
    left = count
    while left:
        chunk = stream.read(min(left, 1 << 20))
        if not chunk:
            raise ValueError("invalid asset length: " + name)
        digest.update(chunk)
        sink(chunk)
        left -= len(chunk)
    return digest.hexdigest()


def _validate_written(target, name):
    opener = gzip.open if name == "runs.json" else open
    with opener(target, "rb") as source:
        branch_stream.validate(source)


def _restore_literal(stream, target, count, sha, name):
    if name == "runs.json":
        with open(target, "wb") as raw:
            with gzip.GzipFile(filename="", fileobj=raw, mode="wb", compresslevel=4,
                              mtime=0) as out:
                actual = _copy_exact(stream, count, out.write, name)
    else:
        with open(target, "wb") as out:
            actual = _copy_exact(stream, count, out.write, name)
    if actual != sha:
        raise ValueError("asset digest mismatch: " + name)
    _validate_written(target, name)


def _expand_transport(transport, target, entry):
    """Stream ``canonical(expand_runs(document))`` into the runs gzip file."""
    with open(target, "wb") as raw:
        with gzip.GzipFile(filename="", fileobj=raw, mode="wb", compresslevel=4,
                          mtime=0) as out:
            sink = _DigestSink(out)
            spool = _SampleSpool(target.parent / "samples")
            try:
                with open(transport, "rb") as source:
                    _spool_sources(branch_stream.JSONStream(source), spool)
                with open(transport, "rb") as source:
                    _emit_expanded(branch_stream.JSONStream(source), sink, spool)
            finally:
                spool.close()
    if sink.length != entry["bytes"] or sink.hexdigest() != entry["sha256"]:
        raise ValueError("asset digest mismatch: runs.json")


def _expand_materialized(transport, target, entry):
    """The pre-streaming expansion, retained for non-canonical transported text."""
    document = json.loads(Path(transport).read_text())
    value = canonical(expand_runs(document))
    del document
    if len(value) != entry["bytes"] or digest(value) != entry["sha256"]:
        raise ValueError("asset digest mismatch: runs.json")
    Path(target).write_bytes(gzip.compress(value, compresslevel=4, mtime=0))


def _restore_transport(stream, target, entry, remaining, directory):
    stored = entry.get("transport_bytes")
    if type(stored) is not int or stored <= 0:
        raise ValueError("invalid asset length: runs.json")
    if stored > remaining:
        raise ValueError("invalid decoded snapshot size")
    transport = Path(directory) / "runs-transport.json"
    with open(transport, "wb") as out:
        actual = _copy_exact(stream, stored, out.write, "runs.json")
    if actual != entry.get("transport_sha256"):
        raise ValueError("asset digest mismatch: runs.json")
    temp = Path(directory) / "runs.json.gz"
    try:
        _expand_transport(transport, temp, entry)
    except _Fallback:
        _expand_materialized(transport, temp, entry)
    os.replace(temp, target)
    return stored


def restore(frame, site):
    """Restore a validated frame with bounded streaming memory.

    Each logical asset is verified against the signed header digest before
    installation. Gzip framing is not part of the logical asset identity.
    Noncanonical v2 transport may fall back to materialized expansion.
    """
    data = Path(site) / "data"
    if data.exists() or data.is_symlink():
        raise FileExistsError("snapshot data directory already exists")
    if not 0 < len(frame) <= MAX_COMPRESSED:
        raise ValueError("invalid compressed snapshot size")
    with tempfile.TemporaryDirectory(prefix=".ivanka-restore-",
                                     dir=Path(site)) as directory:
        work = Path(directory) / "data"
        work.mkdir()
        with gzip.GzipFile(fileobj=io.BytesIO(frame)) as stream:
            line = stream.readline(min(16385, MAX_DECODED + 1))
            if len(line) > MAX_DECODED:
                raise ValueError("invalid decoded snapshot size")
            if not line.endswith(b"\n"):
                raise ValueError("invalid snapshot header")
            document = json.loads(line[:-1])
            if not isinstance(document, dict):
                raise ValueError("invalid snapshot header")
            schema = document.get("schema")
            remaining = MAX_DECODED - len(line)
            if schema == SCHEMA:
                entries = document["assets"]
                if set(entries) != set(ASSETS):
                    raise ValueError("invalid snapshot schema or assets")
                for name in ASSETS:
                    entry = entries[name]
                    count = entry["bytes"]
                    if type(count) is not int or count <= 0:
                        raise ValueError("invalid asset length: " + name)
                    if count > remaining:
                        raise ValueError("invalid decoded snapshot size")
                    target = work / ("runs.json.gz" if name == "runs.json" else name)
                    _restore_literal(stream, target, count, entry["sha256"], name)
                    remaining -= count
            elif schema == SCHEMA_V2:
                if type(document.get("stage")) is not int:
                    raise ValueError("invalid snapshot transport stage")
                if document["stage"] != TRANSPORT_STAGE:
                    raise UnsupportedSnapshot("unsupported snapshot transport stage")
                entries = document.get("assets")
                if not isinstance(entries, dict) or set(entries) != set(ASSETS):
                    raise ValueError("invalid snapshot schema or assets")
                for name in ASSETS:
                    entry = entries[name]
                    if not isinstance(entry, dict):
                        raise ValueError("invalid asset entry: " + name)
                    logical = entry.get("bytes")
                    if (type(logical) is not int or logical <= 0
                            or logical > _logical_limit(name)):
                        raise ValueError("invalid asset length: " + name)
                    target = work / ("runs.json.gz" if name == "runs.json" else name)
                    if name == "runs.json":
                        if entry.get("encoding") != COMBINED_ENCODING:
                            if not isinstance(entry.get("encoding"), str):
                                raise ValueError("invalid snapshot transport encoding")
                            raise UnsupportedSnapshot(
                                "unsupported snapshot transport encoding")
                        remaining -= _restore_transport(
                            stream, target, entry, remaining, directory)
                    else:
                        if logical > remaining:
                            raise ValueError("invalid decoded snapshot size")
                        with open(target, "wb") as out:
                            actual = _copy_exact(stream, logical, out.write, name)
                        if actual != entry["sha256"]:
                            raise ValueError("asset digest mismatch: " + name)
                        _validate_written(target, name)
                        remaining -= logical
            elif not isinstance(schema, str):
                raise ValueError("invalid snapshot schema")
            else:
                raise UnsupportedSnapshot("unsupported snapshot schema")
            if stream.read(1):
                if not remaining:
                    raise ValueError("invalid decoded snapshot size")
                raise ValueError("unexpected trailing snapshot bytes")
        # The transport and sample spool live beside work, not in it. Install
        # the validated asset tree with one same-filesystem directory rename,
        # so interruption cannot expose an incomplete data directory.
        if data.exists() or data.is_symlink():
            raise FileExistsError("snapshot data directory already exists")
        os.replace(work, data)


def verify_commit(directory, sha, git, *, signer=SIGNER):
    """Validate an exact signed parentless snapshot without changing refs."""
    p = subprocess.run(["git", "-C", str(directory), "verify-commit", "--raw", sha],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    if not any(line.split()[2:3] == [signer.encode()]
               for line in p.stderr.splitlines()
               if line.startswith(b"[GNUPG:] VALIDSIG ")):
        raise ValueError("unexpected benchmark data signer")
    if any(line.startswith(b"parent ") for line in git("cat-file", "commit", sha).split(b"\n\n",1)[0].splitlines()):
        raise ValueError("data branch must be a root commit")
    rows = git("ls-tree", "-z", sha).split(b"\0")
    if len(rows) != 2 or rows[1] or not rows[0].startswith(b"100644 blob ") or not rows[0].endswith(b"\t"+FILENAME.encode()):
        raise ValueError("unexpected data branch tree")


def read_local_commit(directory, sha):
    """Read a pinned signed commit from an existing local Git repository."""
    directory = Path(directory)
    if (not directory.is_absolute() or directory.resolve() != directory
            or not directory.is_dir() or len(sha) != 40
            or any(c not in "0123456789abcdef" for c in sha)):
        raise ValueError("invalid local snapshot repository or commit")

    def git(*args):
        return subprocess.run(["git", "-C", str(directory), *args],
                              stdout=subprocess.PIPE, check=True).stdout

    verify_commit(directory, sha, git)
    return git("show", sha + ":" + FILENAME)


class Branch:
    """A disposable bare repository, isolated from all source refs."""
    def __init__(self, directory, remote=REMOTE, *, ref=REF, signer=SIGNER,
                 committer=("Otto Jung", "otto.jung@vauplace.com"),
                 publisher="ivanka-bench-publisher@marceline-dev"):
        self.directory = Path(directory)
        self.remote = remote
        self.ref, self.signer = ref, signer
        self.committer, self.publisher = committer, publisher
        self.git("init", "--bare", "--quiet")

    def git(self, *args, data=None):
        return subprocess.run(["git", "-C", str(self.directory), *args],
                              input=data, stdout=subprocess.PIPE, check=True).stdout

    def tip(self):
        rows = self.git("ls-remote", "--refs", self.remote, self.ref).decode().splitlines()
        if not rows:
            return None
        if len(rows) != 1:
            raise ValueError("ambiguous data branch")
        sha, ref = rows[0].split("\t")
        if ref != self.ref or len(sha) != 40 or any(c not in "0123456789abcdef" for c in sha):
            raise ValueError("invalid data branch tip")
        return sha

    def verify(self, sha):
        verify_commit(self.directory, sha, self.git, signer=self.signer)

    def read(self, sha):
        if sha is None:
            return None
        self.git("fetch", "--quiet", "--depth=1", "--no-tags", self.remote, self.ref)
        actual = self.git("rev-parse", "FETCH_HEAD").decode().strip()
        if actual != sha:
            raise ValueError("data branch advanced; retry from fresh snapshot")
        self.verify(sha)
        return self.git("show", sha+":"+FILENAME)

    def publish(self, frame, expected, *, inspect_runs=None):
        if self.tip() != expected:
            raise ValueError("data branch advanced; refuse stale publication")
        old = self.read(expected)
        current = verified_asset_identity(frame, inspect_runs=inspect_runs)
        # A byte-identical frame needs no second decode. Otherwise compare
        # verified logical lengths and digests, not compressed framing or
        # unverified header claims. Do not hold decoded assets across frames.
        if old is not None and (old == frame or verified_asset_identity(old) == current):
            return expected
        del current, old
        blob = self.git("hash-object", "-w", "--stdin", data=frame).decode().strip()
        tree = self.git("mktree", data=f"100644 blob {blob}\t{FILENAME}\n".encode()).decode().strip()
        message = ("Publish validated Assembler Bench data snapshot\n\n"
                   "Co-authored-by: Ivanka Benchmark Publisher <" + self.publisher + ">\n")
        sha = self.git("-c", "user.name=" + self.committer[0], "-c", "user.email=" + self.committer[1],
                       "-c", "user.signingkey="+self.signer+"!", "commit-tree", "-S", tree,
                       data=message.encode()).decode().strip()
        self.verify(sha)
        self.git("push", "--force-with-lease="+self.ref+":"+(expected or ""), self.remote,
                 sha+":"+self.ref)
        if self.tip() != sha or self.read(sha) != frame:
            raise ValueError("data branch readback differs")
        return sha


def stage(branch, source, destination, prior):
    """Stage a signed snapshot as one transaction.

    The complete site is assembled in a private sibling directory and only
    installed after restore and validation succeed, so an interruption never
    leaves a half-staged destination for the caller to mistake for usable.
    """
    from .site_build import validate_public_site
    source, destination, prior = Path(source), Path(destination), Path(prior)
    if destination.exists() or prior.exists():
        raise ValueError("staging destination already exists")
    sha = branch.tip()
    frame = branch.read(sha)
    if frame is None:
        raise ValueError("data branch absent; explicit validated bootstrap required")
    pending = None
    try:
        with tempfile.TemporaryDirectory(prefix=".ivanka-stage-",
                                         dir=destination.parent) as directory:
            work = Path(directory) / "site"
            shutil.copytree(source, work, ignore=shutil.ignore_patterns("data"))
            restore(frame, work)
            del frame
            validate_public_site(work)
            # The restored signed view is valid for the prior snapshot only. A
            # disposable staging transaction regenerates it after all joins.
            evidence_path=work/"data/assembler-evidence.json"
            evidence=json.loads(evidence_path.read_bytes())
            if isinstance(evidence.get("mixture_alignment"),dict) and "canonical" in evidence["mixture_alignment"]:
                del evidence["mixture_alignment"]["canonical"]
                from .version_publication import encode
                run_storage.atomic_write(evidence_path,encode(evidence))
            if isinstance(evidence.get("raw_alignment"),dict) and "canonical" in evidence["raw_alignment"]:
                del evidence["raw_alignment"]["canonical"]
                from .version_publication import encode
                run_storage.atomic_write(evidence_path,encode(evidence))
            # The prior marker is committed with the staged tree, never before it.
            fd, name = tempfile.mkstemp(prefix="." + prior.name + ".",
                                       suffix=".pending", dir=prior.parent)
            pending = Path(name)
            with os.fdopen(fd, "w") as stream:
                stream.write((sha or "absent") + "\n")
            if destination.exists() or prior.exists():
                raise ValueError("staging destination already exists")
            os.replace(work, destination)
            try:
                os.replace(pending, prior)
            except BaseException:
                shutil.rmtree(destination, ignore_errors=True)
                raise
            pending = None
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)


def publish_with_coverage(branch,frame,expected):
    """Log counts only after the exact signed frame has been read back."""
    from .likelihood_coverage import summarize
    from .read_support_coverage import summarize as summarize_support
    coverage, support = None, None

    def inspect(report):
        nonlocal coverage, support
        coverage = summarize(report)
        support = summarize_support(report)

    sha=branch.publish(frame,expected,inspect_runs=inspect)
    print("VERIFIED_BENCHMARK_DATA_BRANCH",sha,flush=True)
    print("VERIFIED_LIKELIHOOD_COVERAGE",json.dumps(
        {"snapshot_commit":sha,**coverage},sort_keys=True),flush=True)
    print("VERIFIED_READ_SUPPORT_COVERAGE",json.dumps(
        {"snapshot_commit":sha,**support},sort_keys=True),flush=True)
    return sha


HIDDEN_REF = "refs/heads/benchmark-hidden"


def hidden_frame(registry):
    """One snapshot of the hidden cohort's measurements, in the open frame format.

    assembler-evidence.json carries the image versions exactly as on the open
    branch, holding only "hidden" cohort rows (B### aliases, keyed digests,
    numbers); the other assets are empty documents.
    """
    from .version_publication import apply, encode
    with tempfile.TemporaryDirectory(prefix="ivanka-hidden-site-") as directory:
        data = Path(directory) / "data"
        data.mkdir()
        (data / "assembler-evidence.json").write_bytes(encode({"image_versions": []}))
        apply(directory, registry, hidden=True)
        from .public_vocabulary import scan_tree
        if scan_tree(Path(directory)):
            raise ValueError("public vocabulary validation failed")
        files = {name: b"{}\n" for name in ASSETS}
        files["assembler-evidence.json"] = (data / "assembler-evidence.json").read_bytes()
    return pack(files)


def publish_hidden(argv=None):
    parser = argparse.ArgumentParser(description="Publish the hidden cohort's signed snapshot.")
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--remote", default=REMOTE)
    parser.add_argument("--ref", default=HIDDEN_REF)
    parser.add_argument("--signer", required=True, help="OpenPGP fingerprint of the host's key")
    parser.add_argument("--name", required=True)
    parser.add_argument("--email", required=True)
    args = parser.parse_args(argv)
    if args.ref == REF:
        parser.error("the hidden cohort never publishes to the open branch")
    with tempfile.TemporaryDirectory(prefix="ivanka-benchmark-hidden-") as directory:
        branch = Branch(directory, args.remote, ref=args.ref, signer=args.signer,
                        committer=(args.name, args.email), publisher=args.email)
        sha = branch.publish(hidden_frame(args.registry), branch.tip())
        print("VERIFIED_HIDDEN_BENCHMARK_BRANCH", sha, flush=True)
        return sha


def main():
    import sys
    if sys.argv[1:2] == ["publish-hidden"]:
        return publish_hidden(sys.argv[2:])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("stage", "publish"))
    parser.add_argument("--site", type=Path, required=True)
    parser.add_argument("--stage", type=Path)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("--transport-stage", type=int, choices=(0, TRANSPORT_STAGE),
                        default=0, help="0 keeps the literal v1 transport")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="ivanka-benchmark-data-") as directory:
        branch = Branch(directory)
        if args.action == "stage":
            if args.stage is None:
                parser.error("stage requires --stage")
            stage(branch, args.site, args.stage, args.prior)
        else:
            expected = args.prior.read_text().strip()
            if expected == "absent":
                expected = None
            from .version_publication import DEFAULT, apply
            if DEFAULT.is_dir():
                apply(args.site, DEFAULT)
            evidence=json.loads((args.site/"data/assembler-evidence.json").read_bytes())
            if (DEFAULT/"mixture-base.json").is_file() or "mixture_alignment" in evidence:
                from .mixture_publication import apply as apply_mixtures
                apply_mixtures(args.site, DEFAULT, DEFAULT/"mixture-base.json",canonical=False)
            from .raw_publication import apply as apply_raw
            apply_raw(args.site, DEFAULT, DEFAULT/"raw-base.json")
            publish_with_coverage(branch,prepare(args.site,stage=args.transport_stage),expected)


if __name__ == "__main__":
    main()
