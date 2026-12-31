"""Neutral ingestion of immutable PX cohort case receipts into /bench/.

Only terminal, source-bound receipts are admitted. Genuine scores, diagnostic
metrics, failures and observed peak RAM are merged into the cohort-owned
evidence; original seven measurements are never rewritten. Launcher wall time
is never presented as the in-container runtime metric.
"""
import argparse
import copy
import errno
import hashlib
import json
import logging
import math
import os
import re
import tempfile
import shutil
from pathlib import Path
from datetime import datetime, timezone

from .current_inputs import PANEL, PHYSICAL_MANIFEST
from .current_validation_v2 import V6_COHORT_SHA
from .public_metrics import CATALOG
from benchmarks.kernel_accounting.public import values as kernel_values
from . import px_cohort_scheduler as sched
from . import px_timing_semantics as timing
from .public_view import (EVIDENCE_SCHEMA, PHYSICAL_SCORE, SYNTHETIC_SCORE,
                          assert_clean_object, merge_evidence, scrub)
from .px_ram_semantics import (COMPARABLE_KEY, RAW_BYTES_KEY, classify,
                               normalize_case, observed_mib,
                               validate_publication)

CASE_SCHEMA = "ivanka.px.case.receipt.v1"
INDEX_SCHEMA = "ivanka.px.case.receipt-index.v1"
RESULT_SCHEMA = "ivanka.exploratory.per-sample.v1"
RESOURCE_SCHEMA = "ivanka.px.arm-resource.v1"
DIAGNOSTIC_SCHEMA = "ivanka.px.diagnostics.v3"
SCORE_METHOD = "best_final_max_contig_local_alignment_over_reference_panel"
ALIAS = re.compile(r"^PX-([RH])([0-9]{3})$")
SHA64 = re.compile(r"^[0-9a-f]{64}$")


def _load(path):
    return json.loads(Path(path).read_bytes())


def _digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _arm_of(receipt):
    """Recover the canonical arm identity from an indexed receipt."""
    return {key: receipt[key] for key in (
        "tool_id", "cohort", "alias", "input_sha256", "source_commit",
        "adapter_commit", "image_sha256")}


def _read_index(root):
    index = _load(root / "receipts" / "index.json")
    if (index.get("schema") != INDEX_SCHEMA
            or not isinstance(index.get("entries"), dict)
            or not index["entries"]):
        raise ValueError("invalid PX case receipt index")
    for name, digest in index["entries"].items():
        if not SHA64.fullmatch(digest):
            raise ValueError("invalid PX receipt digest")
        path = root / "receipts" / (name + ".json")
        if not path.is_file() or _digest(path) != digest:
            raise ValueError("PX case receipt differs from index: " + name)
    return index


def _publication_receipts(root):
    """Snapshot indexed receipts; defer unfinished retry chains.

    The canonical index and identity checks remain strict. A blocked arm
    contributes no new evidence, including timing/RAM normalization. Its
    previously validated public observation is not rewritten.
    """
    with sched.receipt_transaction(root):
        index = _read_index(root)
        receipts, blocked = {}, {}
        for name in sorted(index["entries"]):
            receipt = _load(root / "receipts" / (name + ".json"))
            arm = _arm_of(receipt)
            if sched.receipt_id(arm) != name:
                raise ValueError("PX receipt name differs from identity")
            # A retryable first failure is not a public terminal measurement.
            # Exclude it while holding the snapshot lock: the worker may
            # advance the canonical receipt as soon as the lock is released.
            if (receipt.get("outcome") == "failure"
                    and receipt.get("failure_reason") in sched.INFRASTRUCTURE_FAILURE_REASONS
                    and receipt.get("attempt", 1) < sched.MAX_INFRA_ATTEMPTS):
                sched._verify_receipt_data(receipt, arm)
                blocked[name] = receipt
                continue
            if receipt.get("attempt", 1) > 1:
                try:
                    verified = sched._verify_receipt(root, arm)
                except sched.MissingRetryHistory as exc:
                    blocked[name] = receipt
                    logging.warning("PX publication blocked arm %s: missing attempt %s",
                                    name, exc.attempt)
                    continue
                if verified != receipt:
                    raise ValueError("PX retry receipt changed")
            receipts[name] = receipt
    return receipts, blocked


def _file_identity(stat):
    return (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns,
            stat.st_ctime_ns)


# Persistent digests of the original physical mates, so a publication cycle
# does not reread every FASTQ (about 2.4 GB) when nothing changed. A digest is
# reused only while the file's whole identity (device, inode, size, mtime and
# ctime) is the one recorded when its bytes were hashed: any write, rename,
# link or attribute change moves ctime and forces a fresh hash. Each entry is
# rehashed at least once a day anyway. Set by main(); None disables it.
DIGEST_CACHE = None
DIGEST_RECHECK_SECONDS = 24 * 3600
DIGEST_SPREAD_SECONDS = 6 * 3600


def default_digest_cache():
    configured = os.environ.get("IVANKA_PX_DIGEST_CACHE")
    if configured:
        return Path(configured)
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "ivanka" / "px-input-digests.json"


class _DigestCache:
    def __init__(self, path):
        self.path = Path(path)
        try:
            data = json.loads(self.path.read_bytes())
            entries = data["entries"] if data.get("schema") == self.SCHEMA else {}
        except (OSError, ValueError, KeyError, TypeError):
            entries = {}
        self.entries = entries if isinstance(entries, dict) else {}

    SCHEMA = "ivanka.px.input-digest-cache.v1"

    @staticmethod
    def _spread(path):
        return int(hashlib.sha256(str(path).encode()).hexdigest()[:8], 16) % DIGEST_SPREAD_SECONDS

    def get(self, path, identity, now):
        entry = self.entries.get(str(path))
        if not isinstance(entry, dict) or entry.get("identity") != list(identity):
            return None
        digest, hashed_at = entry.get("sha256"), entry.get("hashed_at")
        if not isinstance(digest, str) or not SHA64.fullmatch(digest):
            return None
        if not isinstance(hashed_at, (int, float)):
            return None
        if not 0 <= now - hashed_at < DIGEST_RECHECK_SECONDS + self._spread(path):
            return None
        return digest

    def put(self, path, identity, digest, now):
        self.entries[str(path)] = {"identity": list(identity), "sha256": digest,
                                   "hashed_at": now}
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            blob = json.dumps({"schema": self.SCHEMA, "entries": self.entries},
                              sort_keys=True).encode()
            with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False,
                                             prefix=self.path.name + ".") as tmp:
                tmp.write(blob)
            os.replace(tmp.name, self.path)
        except OSError as exc:
            # The cache only saves work; failing to keep it never blocks.
            logging.warning("PX input digest cache not saved: %s", exc)


class _PhysicalBindings:
    """One ingest snapshot: hash each original mate once, verify every receipt.

    No persistent cache or trust in receipt claims. The manifest and all
    hashed source files are rechecked for identity drift before publication.
    """

    def __init__(self, real_data):
        self.root = Path(real_data)
        self.manifest = self.root / "manifest.tsv"
        self.manifest_id = None
        self.aliases = None
        self.files = {}
        self.pairs = {}
        self.cache = _DigestCache(DIGEST_CACHE) if DIGEST_CACHE else None

    @staticmethod
    def _stable_content_identity(identity):
        # Hard-link creation/removal changes ctime, not the inode, size or
        # mtime. Never accept ctime drift by metadata alone: rehash the bytes.
        return identity[:-1]

    def _hash(self, path, *, expected=None, original=None):
        import os
        import time
        if self.cache is not None and expected is None and original is None:
            if path.is_symlink():
                raise ValueError("PX original input is a symlink")
            current = _file_identity(path.stat())
            digest = self.cache.get(path, current, time.time())
            if digest is not None:
                self.files[path] = (current, digest)
                return digest
        for _ in range(3):
            if path.is_symlink():
                raise ValueError("PX original input is a symlink")
            with path.open("rb") as stream:
                before = _file_identity(os.fstat(stream.fileno()))
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
                after = _file_identity(os.fstat(stream.fileno()))
            current = _file_identity(path.stat())
            stable = self._stable_content_identity
            if (stable(before) != stable(after) or stable(before) != stable(current)
                    or (original is not None and stable(before) != stable(original))
                    or (expected is not None and digest != expected)
                    or path.is_symlink()):
                raise ValueError("PX original input changed while hashing")
            if before == after == current:
                self.files[path] = (current, digest)
                if self.cache is not None:
                    self.cache.put(path, current, digest, time.time())
                return digest
            # A ctime-only change during the hash is not a valid observation.
            # Retry a fresh hash, bounded; no scientific digest can be reused.
        raise ValueError("PX original input did not stabilize while hashing")

    def bind(self, receipt, match):
        if match.group(1) != "R":
            raise ValueError("PX physical alias must name a real cohort case")
        alias = match.group(1) + match.group(2)
        if self.aliases is None:
            from .real_public import sample_aliases
            self.manifest_id = _file_identity(self.manifest.stat())
            self.aliases = {public: name for name, public in
                            sample_aliases(self.root).items()}
            if self.manifest_id != _file_identity(self.manifest.stat()):
                raise ValueError("PX physical manifest changed while reading")
        sample = self.aliases.get(alias)
        if sample is None:
            raise ValueError("PX alias is not a canonical cohort case")
        if alias not in self.pairs:
            folder = self.root / "samples" / sample
            paths = {mate: next(folder.glob("*_" + mate + "_001.fastq.gz"), None)
                     for mate in ("R1", "R2")}
            if any(path is None for path in paths.values()):
                raise ValueError("PX input hash differs from original source pair")
            self.pairs[alias] = {mate: self._hash(path)
                                 for mate, path in paths.items()}
        inputs = receipt.get("input_sha256", {})
        for mate, digest in self.pairs[alias].items():
            if not SHA64.fullmatch(inputs.get(mate, "")) or digest != inputs[mate]:
                raise ValueError("PX input hash differs from original source pair")
        return ("real", alias)

    def verify_unchanged(self):
        if self.aliases is None:
            return
        try:
            for _ in range(3):
                if self.manifest_id != _file_identity(self.manifest.stat()):
                    break
                changed = []
                for path, (identity, digest) in self.files.items():
                    current = _file_identity(path.stat())
                    if path.is_symlink():
                        raise ValueError("PX original input is a symlink")
                    if current == identity:
                        continue
                    if self._stable_content_identity(current) != self._stable_content_identity(identity):
                        raise ValueError("PX original input content identity changed")
                    changed.append((path, identity, digest))
                if not changed:
                    return
                for path, identity, digest in changed:
                    # Only metadata-only drift with an independently repeated
                    # identical digest can be reconciled. Recheck the entire
                    # snapshot after revalidation, not just the changed file.
                    self._hash(path, expected=digest, original=identity)
        except (OSError, ValueError) as exc:
            raise ValueError("PX original input identity changed during ingest") from exc
        raise ValueError("PX original input identity changed during ingest")


def _physical_alias(receipt, real_data, match, bindings=None):
    """Bind a physical alias to the original read-pair bytes of a cohort case."""
    if bindings is not None:
        return bindings.bind(receipt, match)
    binding = _PhysicalBindings(real_data)
    result = binding.bind(receipt, match)
    binding.verify_unchanged()
    return result


class _SyntheticBindings:
    """Bind each claim to a single verified snapshot of the frozen manifest."""

    def __init__(self):
        self.manifest = Path(sched.SYNTHETIC_COHORT)
        self.identity = None
        self.digests = None

    def _load(self):
        import os
        with self.manifest.open("rb") as stream:
            before = _file_identity(os.fstat(stream.fileno()))
            blob = stream.read()
            after = _file_identity(os.fstat(stream.fileno()))
        if (before != after or before != _file_identity(self.manifest.stat())
                or hashlib.sha256(blob).hexdigest() != sched.SYNTHETIC_COHORT_SHA256):
            raise ValueError("frozen synthetic cohort manifest changed")
        cases = json.loads(blob)["cases"]
        if (len(cases) != sched.SYNTHETIC_COUNT
                or len({case["id"] for case in cases}) != sched.SYNTHETIC_COUNT):
            raise ValueError("frozen synthetic cohort is not the 464-case cohort")
        aliases = sched.canonical_aliases((case["id"] for case in cases),
                                          "synthetic")
        self.digests = {aliases[case["id"]]: case["sha256"] for case in cases}
        self.identity = before

    def bind(self, receipt, match):
        if match.group(1) != "H":
            raise ValueError("PX synthetic alias must name a synthetic cohort case")
        if self.digests is None:
            self._load()
        digests = self.digests.get(receipt.get("alias"))
        if digests is None:
            raise ValueError("PX alias is not a canonical synthetic cohort case")
        expected = {mate: digests["reads/" + mate + ".fastq.gz"]
                    for mate in ("R1", "R2")}
        truth = digests.get("hidden-truth/haplotypes.fasta")
        if not SHA64.fullmatch(truth or ""):
            raise ValueError("frozen synthetic cohort lacks a truth hash")
        inputs = receipt.get("input_sha256")
        if (not isinstance(inputs, dict) or set(inputs) != set(expected)
                or any(not SHA64.fullmatch(inputs.get(mate, ""))
                       or inputs[mate] != expected[mate] for mate in expected)):
            raise ValueError("PX input hash differs from frozen synthetic cohort")
        return truth

    def verify_unchanged(self):
        if self.identity is None:
            return
        try:
            same = self.identity == _file_identity(self.manifest.stat())
        except OSError as exc:
            raise ValueError("frozen synthetic cohort manifest changed") from exc
        if not same:
            raise ValueError("frozen synthetic cohort manifest changed")


def _synthetic_alias(receipt, match, bindings=None):
    """Verify read and truth hashes from the frozen 464-case cohort."""
    if bindings is not None:
        return bindings.bind(receipt, match)
    binding = _SyntheticBindings()
    truth = binding.bind(receipt, match)
    binding.verify_unchanged()
    return truth


def _canonical_alias(receipt, real_data, bindings=None, synthetic_bindings=None):
    """Bind a public alias to the original read-pair bytes of a cohort case."""
    match = ALIAS.fullmatch(receipt.get("alias", ""))
    if not match:
        return None
    cohort = receipt.get("cohort")
    if cohort == "physical":
        return _physical_alias(receipt, real_data, match, bindings)
    if cohort == "synthetic":
        _synthetic_alias(receipt, match, synthetic_bindings)
        return ("synthetic", match.group(1) + match.group(2))
    return None


def _cohort_fields(cohort):
    """Return the manifest, score unit, method and panel of a public cohort."""
    if cohort == "real":
        return PHYSICAL_MANIFEST, PHYSICAL_SCORE, SCORE_METHOD, PANEL
    if cohort == "synthetic":
        return V6_COHORT_SHA, SYNTHETIC_SCORE, SYNTHETIC_SCORE, None
    raise ValueError("unknown PX publication cohort")


def _metrics(diagnostics):
    values = scrub(diagnostics.get("metrics", {}).get(
        "canonical_micall", {}).get("values", {}))
    result = {}
    for key, value in values.items():
        name = "nuc_soft_clips_count" if key == "soft_clips_count" else key
        if name in CATALOG and type(value) in (int, float) and math.isfinite(
                value) and value >= 0:
            result[name] = value
    return result


def _failed_case(root, name, receipt, provenance, cohort, alias):
    """Publish an accepted terminal failure without fabricating measurements."""
    arm = {key: receipt[key] for key in (
        "tool_id", "cohort", "alias", "source_commit", "adapter_commit",
        "image_sha256", "input_sha256")}
    if sched.receipt_id(arm) != name:
        raise ValueError("PX failure receipt name differs from identity")
    verified = sched.verify_receipt(root, arm)
    if verified != receipt:
        raise ValueError("PX failure receipt is not verified")
    if (receipt["failure_reason"] in sched.INFRASTRUCTURE_FAILURE_REASONS
            and receipt.get("attempt", 1) < sched.MAX_INFRA_ATTEMPTS):
        return None  # pending retry, not a completed failed measurement
    resource_path = root / "results" / (name + "-resource.json")
    if not resource_path.is_file():
        return None
    resource = _load(resource_path)
    raw = receipt.get(RAW_BYTES_KEY)
    if (resource.get("schema") != RESOURCE_SCHEMA
            or resource.get("tool_id") != receipt["tool_id"]
            or resource.get("alias") != receipt["alias"]
            or resource.get("cohort") != receipt["cohort"]
            or resource.get("outcome") != "failure"
            or resource.get("attempt", 1) != receipt.get("attempt", 1)
            or resource.get(RAW_BYTES_KEY) != raw
            or resource.get("kernel_accounting") != receipt.get("kernel_accounting")):
        raise ValueError("PX failure resource evidence differs from receipt")
    if raw is not None and observed_mib(raw) is None:
        raise ValueError("PX failure has invalid RAM observation")
    fields, diagnostics = classify(raw, receipt)
    from .px_ram_semantics import stop_observation
    stop = stop_observation(receipt)
    if stop != stop_observation(dict(receipt, resource_stop_observation=resource.get("resource_stop_observation"))):
        raise ValueError("PX resource stop differs from receipt")
    fields.update(stop)
    diagnostics.update(stop)
    manifest, origin, method, panel = _cohort_fields(cohort)
    fields.update({
        "cohort": cohort, "canonical_alias": alias,
        "outcome": "failure", "failure_reason": receipt["failure_reason"],
        "score": None, "canonical_manifest_sha256": manifest,
        "score_origin": origin,
        "reference_panel_sha256": panel, "method": method,
        "launcher_seconds": None, timing.RUNTIME_KEY: None,
        "input_sha256": receipt["input_sha256"],
        "output_sha256": None, "diagnostics": diagnostics,
        "source_commit": provenance.get("source_commit"),
        "adapter_commit": provenance.get("adapter_commit"),
        "image_sha256": provenance.get("image_sha256"),
        "attempt": receipt.get("attempt", 1),
        "binding_receipts": 3,
    })
    from . import px_failed_accounting as failed
    observation = failed.observation(receipt)
    if observation is not None:
        fields[failed.KEY] = observation
    return fields


PROVENANCE_KEYS = ("source_commit", "adapter_commit", "image_sha256")


def provenance_matches(receipt, assembler):
    """Whether a receipt was measured under the assembler's published binding."""
    provenance = assembler.get("provenance", assembler)
    return all(receipt.get(key) == provenance.get(key) for key in PROVENANCE_KEYS)


def _hold_unbound(receipts, assemblers, *, quiet=False):
    """Names of receipts measured under a binding that is not published yet.

    A new image or adapter becomes publishable only through a verified
    registry activation. Until then its receipts are held back: they are not
    published, and they do not stop the publication of everything else. They
    are joined on a later cycle once their activation verifies.
    """
    held = set()
    for name, receipt in receipts.items():
        item = assemblers.get(receipt.get("tool_id"))
        if item is not None and not provenance_matches(receipt, item):
            held.add(name)
            if not quiet:
                logging.warning("PX receipt held until its binding is activated: %s", name)
    return held


def _case(root, name, receipt, assembler, real_data, bindings=None,
          synthetic_bindings=None):
    """Validate one receipt and its post-hoc result/resource/diagnostic files."""
    tool = receipt.get("tool_id")
    if tool != assembler["id"]:
        raise ValueError("PX case receipt tool mismatch")
    provenance = assembler.get("provenance", assembler)
    if not provenance_matches(receipt, assembler):
        raise ValueError("PX case provenance differs from registry")
    if receipt.get("schema") != CASE_SCHEMA or receipt.get("terminal") is not True:
        raise ValueError("PX case is not a terminal receipt")
    if timing.has_proof_keys(receipt) and not timing.attested(receipt):
        raise ValueError("PX timing proof is incomplete or unpinned")
    bound = _canonical_alias(receipt, real_data, bindings, synthetic_bindings)
    if bound is None:
        return None
    cohort, alias = bound
    manifest, origin, method, panel = _cohort_fields(cohort)
    if receipt.get("outcome") == "failure":
        return _failed_case(root, name, receipt, provenance, cohort, alias)
    if receipt.get("outcome") != "success":
        raise ValueError("unknown PX terminal outcome")
    stem = name
    files = (root / "results" / (stem + "-results.json"),
             root / "results" / (stem + "-resource.json"),
             root / "diagnostics" / (stem + ".json"))
    if not all(path.is_file() for path in files):
        return None  # no receipt-bound post-hoc evidence to publish
    result, resource, diagnostics = (_load(path) for path in files)
    if (result.get("schema") != RESULT_SCHEMA
            or result.get("tool_id") != tool
            or result.get("cohort") != receipt["cohort"]
            or resource.get("schema") != RESOURCE_SCHEMA
            or resource.get("tool_id") != tool
            or diagnostics.get("schema") != DIAGNOSTIC_SCHEMA
            or diagnostics.get("tool_id") != tool):
        raise ValueError("PX post-hoc files do not match terminal receipt")
    if (diagnostics.get("output_sha256") != receipt.get("output_sha256")
            or diagnostics.get("runner_receipt_sha256") != receipt[
                "runner_receipt_sha256"]):
        raise ValueError("PX diagnostic evidence is not receipt-bound")
    samples = result.get("samples")
    if not isinstance(samples, list) or len(samples) != 1:
        raise ValueError("PX result must carry exactly one receipt-bound sample")
    row = samples[0]
    if row.get("method") != method and cohort == "synthetic":
        raise ValueError(
            "PX synthetic score method is incompatible with the public "
            "synthetic metric; correct the prospective posthoc to emit " +
            SYNTHETIC_SCORE)
    if (row.get("alias") != receipt["alias"] or row.get("outcome") != receipt["outcome"]
            or row.get("method") != method):
        raise ValueError("PX score method or alias mismatched")
    if panel is not None:
        if row.get("reference_panel_sha256") != panel:
            raise ValueError("PX physical score differs from the reference panel")
    elif row.get("reference_panel_sha256") is not None:
        raise ValueError("PX synthetic score must not carry a physical reference panel")
    if cohort == "synthetic":
        from . import px_posthoc
        for key in ("source_commit", "adapter_commit", "image_sha256"):
            if result.get(key) != receipt.get(key):
                raise ValueError("PX result provenance differs from receipt")
        for key in ("output_sha256", "runner_receipt_sha256"):
            if row.get(key) != receipt.get(key):
                raise ValueError("PX result " + key + " differs from receipt")
        # The frozen truth digest is opened only by the pinned scorer. Bind
        # that exact source identity before admitting a synthetic score.
        if result.get("scorer_source_sha256") != px_posthoc.source_sha256():
            raise ValueError(
                "PX synthetic scorer does not verify the frozen truth hash")
        truth_claim = row.get("truth_sha256") or result.get("truth_sha256")
        truth = _synthetic_alias(receipt, ALIAS.fullmatch(receipt["alias"]),
                                 synthetic_bindings)
        if not SHA64.fullmatch(truth_claim or "") or truth_claim != truth:
            raise ValueError(
                "PX synthetic truth hash differs from the frozen cohort")
        if result.get("expected_sample_count") != sched.SYNTHETIC_COUNT:
            raise ValueError(
                "PX synthetic result is not bound to the frozen 464-case cohort")
    failure = receipt.get("failure_reason")
    if receipt["outcome"] == "success":
        score = row.get("score")
        if type(score) not in (int, float) or not math.isfinite(score) or score < 0:
            raise ValueError("PX success has no genuine score")
    else:
        score = None
    raw = receipt.get(RAW_BYTES_KEY)
    if (raw is not None and (isinstance(raw, bool)
            or not isinstance(raw, (int, float)) or not math.isfinite(raw)
            or raw < 0) or resource.get(RAW_BYTES_KEY) != raw):
        raise ValueError("PX observed peak RAM is not reconciled")
    # Only the index-bound receipt can attest comparable scope. Resource and
    # result side files are post-hoc and never promote a legacy reading.
    fields, ram_diagnostics = classify(raw, receipt)
    for record in (resource, row):
        if (record.get(COMPARABLE_KEY) is not None
                and record[COMPARABLE_KEY] != observed_mib(raw)):
            raise ValueError("attested peak RAM differs from the raw receipt")
    coverage = diagnostics["metrics"].get("exact_coverage", {})
    metrics = _metrics(diagnostics)
    metrics.update(ram_diagnostics)
    if resource.get("kernel_accounting") != receipt.get("kernel_accounting"):
        raise ValueError("PX kernel accounting differs from immutable receipt")
    if receipt["outcome"] == "success":
        metrics.update(kernel_values(receipt.get("kernel_accounting")))
    # A comparable runtime exists only when the index-bound receipt carries
    # the complete, pinned timer proof. Legacy seconds stay unlabeled and are
    # never published as a measured runtime.
    proof = timing.timing_fields(receipt)
    runtime = timing.comparable_seconds(receipt) if proof else None
    if proof and runtime is None:
        raise ValueError("attested PX receipt has no valid runtime")
    fields.update({
        "cohort": cohort, "canonical_alias": alias,
        "outcome": receipt["outcome"],
        "canonical_manifest_sha256": manifest,
        "failure_reason": failure, "score": score,
        "score_origin": origin,
        "reference_panel_sha256": panel, "method": method,
        "scorer_source_sha256": result.get("scorer_source_sha256"),
        timing.LAUNCHER_KEY: None if proof else receipt.get("seconds"),
        timing.RUNTIME_KEY: runtime,
        timing.ORIGIN_KEY: proof[timing.ORIGIN_KEY] if proof
        else timing.LEGACY_ORIGIN,
        "input_sha256": receipt["input_sha256"],
        "output_sha256": receipt["output_sha256"],
        "source_commit": provenance.get("source_commit"),
        "adapter_commit": provenance.get("adapter_commit"),
        "image_sha256": provenance.get("image_sha256"),
        "diagnostics": metrics,
        "exact_coverage": {
            "status": coverage.get("status", "unavailable"),
            "unavailable_reason": coverage.get("unavailable_reason"),
        },
        "binding_receipts": 5,
    })
    if proof:
        fields.update(proof)
    # A success beyond the fixed two-attempt budget is admitted only when its
    # one-shot authorization was consumed before dispatch. Public evidence
    # carries that digest so supersession can be re-checked without live state.
    fields["attempt"] = receipt.get("attempt", 1)
    if fields["attempt"] > sched.MAX_INFRA_ATTEMPTS:
        from . import px_retry_authorization as authz
        record = authz.verify_spent_for_receipt(root, _arm_of(receipt), receipt)
        if record is None:
            raise ValueError("PX retry success has no consumed authorization")
        fields["retry_authorization_sha256"] = record["authorization_sha256"]
    return fields


def _authorized_supersession(root, receipt, existing, case):
    """Allow only a hash-authorized retry to replace an infrastructure failure.

    Historical failures remain in evidence as ``superseded`` rows with every
    original metric. Genuine scientific failures, terminal successes and
    un-authorized extra attempts are never replaced.
    """
    if not (existing.get("outcome") == "failure"
            and existing.get("failure_reason")
            in sched.INFRASTRUCTURE_FAILURE_REASONS
            and case.get("outcome") == "success"
            and case.get("attempt", 1) > sched.MAX_INFRA_ATTEMPTS):
        return False
    from . import px_retry_authorization as authz
    record = authz.verify_spent_for_receipt(root, _arm_of(receipt), receipt)
    if (record is None
            or case.get("retry_authorization_sha256")
            != record["authorization_sha256"]):
        return False
    # Original metrics belong to the same canonical arm; never repoint them.
    for key in ("source_commit", "adapter_commit", "image_sha256",
                "input_sha256"):
        if existing.get(key) is not None and existing.get(key) != case.get(key):
            return False
    return True


def reconcile_case(cases, case, root, receipt, *, assembler=None):
    """Append a case, or narrowly supersede a preserved infrastructure failure.

    Return True only when evidence actually changed. The superseded row is kept
    verbatim so its failure reason, RAM observation and diagnostics survive.
    """
    for index, existing in enumerate(cases):
        if (existing.get("cohort") != case["cohort"]
                or existing.get("canonical_alias") != case["canonical_alias"]):
            continue
        if not _authorized_supersession(root, receipt, existing, case):
            from . import px_failed_accounting as failed
            from . import px_distinct_pilot_failure as distinct
            if distinct.verify_existing(root, assembler, existing, case, receipt):
                return False
            if case.get("outcome") == "failure" and failed.KEY in case:
                migrated = distinct.preserve(root, assembler, existing, case, receipt)
                if migrated is not None:
                    cases[index] = migrated
                    return True
            return failed.extend(existing, case)
        superseding = dict(case)
        # Deep-copy the preserved row instead of serializing and reparsing it;
        # the row is already JSON-shaped, so the logical value is identical.
        superseding["superseded"] = [copy.deepcopy(existing)]
        cases[index] = superseding
        return True
    cases.append(case)
    return True


def assert_no_stale_scores(report, evidence, incoming=None):
    """Never replace provenance under a score that disagrees with a receipt.

    Aliases repeat across tools and cohorts, so the guard is keyed by tool and
    cohort as well as alias. Incoming receipts are checked before any
    provenance is adopted, not only the already published evidence rows.
    """
    published = {}
    for run in report.get("runs", []):
        cohort = run.get("cohort")
        for sample in run.get("samples", []):
            alias = sample["alias"]
            source = cohort
            if cohort == "combined":
                source = ("real" if alias.startswith("R-") else
                          "synthetic" if alias.startswith("S-") else None)
            alias = alias.split("-", 1)[-1]
            sources = [source] if source else ["real", "synthetic"]
            for tool, score in sample.get("score", {}).items():
                # PX receipts still attest the historical covered score.
                # Compare within that revision, even when the primary score
                # is unavailable or has changed due to the new metric.
                if run.get("alignment_revision") == "uncovered_whole_seed_max_v1":
                    score = sample.get("diagnostics", {}).get(tool, {}).get(
                        "covered_alignment_score")
                    correction = sample.get("measurement_evidence", {}).get(tool, {}).get("legacy_covered_truth_correction")
                    if correction is not None:
                        from .uncovered_legacy_pilots import check_correction
                        score = check_correction(source, alias, tool, correction, score)
                if score is not None:
                    for name in sources:
                        published[(tool, name, alias)] = score
    items = list(evidence.get("assemblers", [])) + list(incoming or [])
    for item in items:
        for case in item.get("cases", []):
            alias = case.get("canonical_alias")
            cohort = case.get("cohort")
            keys = [(item["id"], cohort, alias)] if cohort else [
                (item["id"], name, alias) for name in ("real", "synthetic")]
            for key in keys:
                if (key in published and case.get("score") is not None
                        and published[key] != case["score"]):
                    raise ValueError("preexisting sample score disagrees with evidence")


def refresh_registry_provenance(evidence, registry_path, handoff_dir, *,
                                version_root=None, report=None):
    """Adopt every verified supervisor handoff in a registry activation.

    All activated tools are treated equally: a handoff is accepted only when
    its image/pilot receipt digests, adapter pin and image identity match the
    active registry entry and its source-bound receipts. Scored cases without
    case-level pins inherit the assembler's published binding.

    Returns the adopted tools and the report to keep publishing. The report is
    returned unchanged unless a measured image transition has to retire rows;
    only then is it copied, so ordinary publication never serializes or
    duplicates the whole snapshot.
    """
    from . import exploratory_policy
    from .adapter_branch_refs import adapter_provenance
    registry = _load(registry_path)
    if registry.get("schema") != "ivanka.exploratory.assemblers.v1":
        raise ValueError("unsupported PX registry activation schema")
    branches = registry.get("adapter_branch_commits", {})
    candidates = {item["id"]: item for item in registry["candidates"]}
    assemblers = {item["id"]: item for item in evidence["assemblers"]}
    adopted = []
    copied = False
    for path in sorted(Path(handoff_dir).glob("*.json")):
        handoff = _load(path)
        if handoff.get("schema") != "ivanka.px.supervisor.handoff.v1":
            continue
        tool = handoff.get("tool_id")
        item = candidates.get(tool)
        target = assemblers.get(tool)
        if item is None or target is None:
            continue
        # Provenance publication is cohort admission, not just receipt
        # validity. A pinned but non-cohort-admitted candidate is refused
        # even when its handoff, receipts and adapter chain verify.
        try:
            admitted = exploratory_policy.cohort_eligible(registry, tool)
        except (KeyError, TypeError, StopIteration):
            admitted = False
        if not admitted:
            continue
        adapter = branches.get(tool)
        image_evidence = item.get("image_evidence") or {}
        pilot_evidence = item.get("pilot_evidence") or {}
        # An activated handoff without pilot evidence is not publishable; the
        # generic reader skips it instead of inventing provenance or crashing.
        if (not image_evidence.get("path") or not pilot_evidence.get("path")
                or not Path(image_evidence["path"]).is_file()
                or not Path(pilot_evidence["path"]).is_file()):
            continue
        pilot = _load(pilot_evidence["path"])
        # Handoff digests must be the digests carried by the registry itself.
        if (not all(SHA64.fullmatch(handoff.get(key, "")) for key in (
                "image_receipt_sha256", "pilot_receipt_sha256"))
                or image_evidence.get("sha256") != handoff["image_receipt_sha256"]
                or pilot_evidence.get("sha256") != handoff["pilot_receipt_sha256"]
                or _digest(image_evidence["path"]) != handoff[
                    "image_receipt_sha256"]
                or _digest(pilot_evidence["path"]) != handoff[
                    "pilot_receipt_sha256"]):
            raise ValueError("handoff receipt digests do not bind registry evidence")
        if (not adapter or adapter != pilot.get("adapter_commit")
                or item.get("image_sha256") != handoff.get("image_sha256")
                or item.get("image_sha256") != pilot.get("image_sha256")
                or pilot.get("source_commit") != item.get("source_commit")):
            raise ValueError("handoff adapter/image/source pins disagree")
        # The registry's exact adapter pin is authoritative. Every activated
        # tool is treated alike: no hardcoded per-tool exception, and no
        # provenance unless that exact commit has an independently observed
        # fork branch.
        try:
            neutral_pins = adapter_provenance(tool, adapter)
        except ValueError:
            continue
        item = dict(item, adapter_commit=adapter)
        if (not exploratory_policy.verified_receipt(
                item, image_evidence, "image")
                or not exploratory_policy.verified_receipt(
                    item, pilot_evidence, "pilot")):
            raise ValueError("activated tool lacks source-bound receipts")
        outcomes = {}
        for cohort in ("physical", "synthetic"):
            arm = pilot.get(cohort)
            outcomes[cohort] = arm.get("status") if isinstance(arm, dict) else None
        # Publication follows terminal-outcome policy, not qualification: a
        # verified policy-admitted pair with one physical success and one
        # honest synthetic failure is genuine measured evidence and its actual
        # outcomes are published verbatim. Partial, malformed or non-terminal
        # pilots are refused; no score, proxy zero or admission is invented.
        if any(status not in sched.TERMINAL_OUTCOMES
               for status in outcomes.values()):
            continue
        old_image = target.get("image_sha256")
        if old_image and old_image != handoff["image_sha256"]:
            from .px_version_archive import archive_path
            transitioned = (version_root is not None and
                            (archive_path(version_root, tool, old_image) /
                             "transition.json").is_file())
            if transitioned or target.get("cases"):
                if version_root is None or report is None:
                    raise ValueError("replacement of measured cases needs version archive")
                if not copied:
                    # Archiving retires rows in place. Isolate that rare
                    # transition instead of round-tripping the whole snapshot
                    # on every ordinary publication.
                    report = copy.deepcopy(report)
                    copied = True
                from .px_public_versions import archive_failed_cases
                archive_failed_cases(version_root, report, target, handoff["image_sha256"])
        for case in target.get("cases", []):
            if case.get("score") is None:
                continue
            # Cases measured before case-level pinning inherit the assembler's
            # published binding. A handoff must never repoint a published
            # score to a different adapter or image.
            bound_adapter = (case.get("adapter_commit")
                             or target.get("adapter_commit"))
            bound_image = case.get("image_sha256") or target.get("image_sha256")
            if ((bound_adapter and bound_adapter != adapter)
                    or (bound_image
                        and bound_image != handoff["image_sha256"])):
                raise ValueError("handoff would rewrite measured case provenance")
        profile = dict(target)
        profile["adapter_commit"] = adapter
        profile["image_sha256"] = item["image_sha256"]
        profile.update(neutral_pins)
        profile["pilot"] = {
            "image_receipt_sha256": handoff["image_receipt_sha256"],
            "pilot_receipt_sha256": handoff["pilot_receipt_sha256"],
            "outcomes": outcomes,
        }
        if profile == target:
            continue  # already published: no artificial addition
        target.clear()
        target.update(profile)
        adopted.append(tool)
    return adopted, report


def _corrected_pilot_collision(report, item, case):
    """A canonical rerun must not relabel an already-corrected pilot execution."""
    from .uncovered_legacy_pilots import CORRECTION, check_correction
    key = (case.get("cohort"), case.get("canonical_alias"), item.get("id"))
    if key != ("synthetic", "H192", "unicycler"):
        return False
    old = [c for c in item.get("cases", []) if
           (c.get("cohort"), c.get("canonical_alias")) == key[:2]]
    if len(old) != 1:
        return False
    old = old[0]
    proof = CORRECTION
    if (old.get("score") != proof["historical_covered_score"]
            or old.get("input_sha256") != proof["historical_input_sha256"]
            or old.get("truth_sha256") != proof["historical_truth_sha256"]
            or old.get("output_sha256") != proof["historical_scratch_output_sha256"]
            or case.get("score") != proof["corrected_covered_score"]
            or case.get("input_sha256") != proof["canonical_input_sha256"]
            or case.get("output_sha256") != proof["covered_output_sha256"]
            or any(case.get(k) != item.get(k) for k in
                   ("source_commit", "adapter_commit", "image_sha256"))):
        return False
    matches = []
    for run in report.get("runs", []):
        if run.get("cohort") != "synthetic":
            continue
        for sample in run.get("samples", []):
            if sample.get("alias") != "H192":
                continue
            published = sample.get("measurement_evidence", {}).get("unicycler", {})
            covered = sample.get("diagnostics", {}).get("unicycler", {}).get("covered_alignment_score")
            matches.append(run.get("alignment_revision") == "uncovered_whole_seed_max_v1"
                           and check_correction(*key, published.get("legacy_covered_truth_correction"), covered)
                           == old["score"])
    return bool(matches) and all(matches)


def ingest(report, evidence, root, real_data, registry_path=None,
           handoff_dir=None, read_metrics_manifest=None, read_metrics_cache=None,
           read_metrics_sibling=None):
    """Return updated evidence and report with genuine cohort receipts joined."""
    if evidence.get("schema") != EVIDENCE_SCHEMA:
        raise ValueError("unsupported assembler evidence schema")
    root = Path(root)
    receipts, blocked = _publication_receipts(root)
    # scrub() already returns an independent tree; a JSON round-trip here only
    # materialized a second full serialization of the evidence snapshot.
    result = scrub(evidence)
    added = []
    assemblers = {item["id"]: item for item in result["assemblers"]}
    if registry_path and handoff_dir:
        # Validate the separate canonical execution before excluding it from
        # publication. The corrected historical pilot stays the public arm.
        collision_name = "unicycler-synthetic-PX-H192"
        collision = receipts.get(collision_name)
        item = assemblers.get("unicycler")
        if collision and item and any(c.get("canonical_alias") == "H192" and
                c.get("cohort") == "synthetic" for c in item.get("cases", [])):
            physical = _PhysicalBindings(real_data)
            synthetic = _SyntheticBindings()
            candidate = _case(root, collision_name, collision, item, real_data,
                              physical, synthetic)
            physical.verify_unchanged()
            synthetic.verify_unchanged()
            if candidate and _corrected_pilot_collision(report, item, candidate):
                blocked[collision_name] = receipts.pop(collision_name)
                logging.warning("Preserving corrected historical pilot; separate canonical receipt retained: %s", collision_name)
        incoming = []
        incoming_names = []
        for name, receipt in receipts.items():
            if receipt.get("tool_id") not in assemblers:
                continue
            result_path = root / "results" / (name + "-results.json")
            if not result_path.is_file():
                continue
            row = _load(result_path).get("samples", [{}])[0]
            incoming_names.append(name)
            incoming.append({"id": receipt["tool_id"], "cases": [{
                "cohort": "real" if receipt.get("cohort") == "physical"
                else receipt.get("cohort"),
                "canonical_alias": (receipt.get("alias") or "").replace(
                    "PX-", "", 1), "score": row.get("score")}]})
        assert_no_stale_scores(report, evidence)
        # Validate and archive a measured predecessor BEFORE testing new
        # scores against the active comparison. Never compare two images
        # as if they were the same observation of an alias. The refreshed
        # report is the caller's document unless an archive actually ran.
        adopted, report = refresh_registry_provenance(
                result, registry_path, handoff_dir, version_root=root, report=report)
        for tool in adopted:
            added.append(("registry", tool, "activation"))
        held = _hold_unbound(receipts, assemblers, quiet=True)
        incoming = [entry for entry, name in zip(incoming, incoming_names)
                    if name not in held]
        assert_no_stale_scores(report, result, incoming)
    # Re-scope older evidence rows whose launcher-group reading was published
    # as a comparable peak. Only a hash-bound receipt may re-attest a case;
    # raw receipts are never rewritten.
    bound_receipts = {}
    held = _hold_unbound(receipts, assemblers)
    bindings = _PhysicalBindings(real_data)
    synthetic_bindings = _SyntheticBindings()
    blocked_keys = set()
    for receipt in blocked.values():
        tool = receipt.get("tool_id")
        if tool in assemblers:
            bound = _canonical_alias(receipt, real_data, bindings, synthetic_bindings)
            if bound is not None:
                blocked_keys.add((tool, *bound))
    for name, receipt in receipts.items():
        tool = receipt.get("tool_id")
        if tool not in assemblers or name in held:
            continue
        bound = _canonical_alias(receipt, real_data, bindings, synthetic_bindings)
        if bound is not None:
            cohort, alias = bound
            bound_receipts[(tool, cohort, alias)] = receipt
    for item in assemblers.values():
        # Reference-based remap is measured through its separately verified
        # receipt namespace. Ordinary PX index entries cannot attest or
        # invalidate its in-container clock and whole-container RSS.
        if item["id"] == "micall-remap":
            continue
        for case in item.get("cases", []):
            key = (item["id"], case.get("cohort"), case.get("canonical_alias"))
            if key in blocked_keys:
                continue  # Preserve previously validated published observation.
            from . import px_distinct_pilot_failure as distinct
            # Historical pilot RAM must not be re-attested by a different
            # execution of the same alias. Keep that snapshot verbatim.
            if distinct.is_pilot(case):
                continue
            bound = bound_receipts.get(key)
            if bound is None:
                # No local receipt for this arm: keep the observation exactly as
                # the signed prior snapshot published it. Publication reads its
                # evidence from that snapshot, so a receipt file missing from
                # this machine (moved by the disk janitor, or never copied to a
                # new disk) must neither withdraw nor re-attest it. Legacy rows
                # were already normalized by earlier publications, so leaving
                # them alone changes nothing.
                continue
            normalize_case(case, bound)
            timing.normalize_case(case, bound)
    for name, receipt in receipts.items():
        tool = receipt.get("tool_id")
        if tool not in assemblers or name in held:
            continue
        case = _case(root, name, receipt, assemblers[tool], real_data, bindings,
                     synthetic_bindings)
        if case is None:
            continue
        cases = assemblers[tool].setdefault("cases", [])
        changed = reconcile_case(cases, case, root, receipt, assembler=assemblers[tool])
        if read_metrics_cache is not None and case["outcome"]=="success":
            from .read_metrics_publication import attach_cached, KEY as READ_KEY
            token = case["cohort"]+":"+case["canonical_alias"]+":"+tool
            proof = read_metrics_cache.get("px",token)
            if proof is not None:
                matches = [c for c in cases if (c.get("cohort"),c.get("canonical_alias"))==
                           (case["cohort"],case["canonical_alias"])]
                if len(matches)!=1:
                    raise ValueError("cached read metrics need one attested public arm")
                target=matches[0]
                # A new cache refusal must not block unrelated publication.
                # A previously attached proof remains immutable; never erase it.
                try:
                    changed = attach_cached(target,tool,proof,root,name,receipt,
                                            read_metrics_sibling) or changed
                except (ValueError,OSError,KeyError,TypeError) as exc:
                    if READ_KEY in target:
                        raise
                    logging.warning("PX read metric cache refused %s: %s",name,type(exc).__name__)
        if changed:
            added.append((tool, case["cohort"], case["canonical_alias"]))
    if read_metrics_manifest is not None:
        from .read_metrics_publication import attach
        entries = _load(read_metrics_manifest)
        if not isinstance(entries,list):
            raise ValueError("read metrics manifest must be an array")
        seen = set()
        for entry in entries:
            if set(entry) != {"receipt_id","sidecar","reads1","reads2"}:
                raise ValueError("invalid read metrics manifest entry")
            name = entry["receipt_id"]
            if name in seen or name not in receipts:
                raise ValueError("duplicate or unknown read metric receipt")
            seen.add(name)
            receipt = receipts[name]
            tool = receipt["tool_id"]
            if tool not in assemblers:
                raise ValueError("read metrics tool absent from evidence")
            bound = _canonical_alias(receipt,real_data,bindings,synthetic_bindings)
            cases = [case for case in assemblers[tool].get("cases",[])
                     if (case.get("cohort"),case.get("canonical_alias")) == bound]
            if len(cases) != 1:
                raise ValueError("read metrics require one existing published case")
            if attach(cases[0],tool,_load(entry["sidecar"]),root,name,
                      entry["reads1"],entry["reads2"]):
                added.append((tool,*bound))
    bindings.verify_unchanged()
    synthetic_bindings.verify_unchanged()
    if read_metrics_sibling is not None:
        read_metrics_sibling.check()
    assert_clean_object(result)
    merged, joined = merge_evidence(report, result)
    return result, merged, added, joined


def measured_tools(evidence):
    """Tools with a terminal case, including failures without a score."""
    return {item["id"] for item in evidence["assemblers"]
            if any(case.get("score") is not None
                   or case.get("outcome") in ("success", "failure")
                   or case.get("failure_reason") or case.get("failures")
                   or case.get("terminal") is True
                   for case in item.get("cases", []))}


def stage_identity_asset(staged, *, registry_path, preflight_path, receipts_dir,
                         measured):
    """Import source-proven actual IDs into a staged site, without live access."""
    from .container_image_identity import refresh
    from . import run_storage
    source = Path(preflight_path)
    current = _load(staged / "data/container-image-ids.json")
    # One exact read: the parsed inventory and its digest must be the same
    # bytes, otherwise a concurrent replacement could bind a different ID.
    raw = source.read_bytes()
    updated = refresh(current,
                      preflight=json.loads(raw),
                      inventory_sha256=hashlib.sha256(raw).hexdigest(),
                      registry=_load(registry_path), receipts=Path(receipts_dir),
                      measured=measured)
    run_storage.write_json_file(
        staged / "data/container-image-ids.json", updated)
    return len(updated["identities"])


def _replace_changed_json(source, destination):
    """Do not dirty the publisher checkout merely to reformat verified data."""
    from . import run_storage
    # Compare canonical serialized JSON, not Python equality (True == 1), and
    # stream each digest instead of materializing both serializations.
    def canonical(path):
        return run_storage.canonical_sha256(_load(path))

    if destination.is_file() and canonical(source) == canonical(destination):
        return False
    pending = destination.with_suffix(".json.pending")
    # Copy in bounded chunks instead of materializing the verified asset.
    shutil.copyfile(source, pending)
    pending.replace(destination)
    return True


def _stage_site(site, staged):
    """Copy the site tree, sharing unchanged file data where the filesystem allows.

    Publication rewrites only a handful of assets. A full byte copy of the
    live snapshot is therefore wasted work and disk. Hard links keep one
    physical copy; every writer in this module replaces its target atomically,
    so the source tree is never modified through the staged name. Filesystems
    without hard links fall back to an ordinary copy.
    """
    def share(source, destination):
        try:
            os.link(source, destination)
        except OSError as exc:
            if exc.errno not in (errno.EXDEV, errno.EPERM, errno.EMLINK,
                                errno.ENOTSUP, errno.EOPNOTSUPP):
                raise
            shutil.copy2(source, destination)
    shutil.copytree(site, staged, copy_function=share)


def publish(site, root, real_data, registry_path=None, handoff_dir=None,
            identity_evidence=None, read_metrics_manifest=None, read_metrics_cache=None,
            read_metrics_sibling=None):
    """Atomically update evidence and runs.json after full-site validation."""
    from .site_build import validate_public_site
    from . import run_storage
    site = Path(site)
    evidence = _load(site / "data/assembler-evidence.json")
    report = run_storage.read(site)
    # The canonical digest fixes the install decision to the snapshot as it
    # was read; ingest never mutates this document, it returns a merged copy.
    report_digest = run_storage.canonical_sha256(report)
    evidence_digest = run_storage.canonical_sha256(evidence)
    updated, merged, added, joined = ingest(
        report, evidence, root, real_data, registry_path, handoff_dir,
        read_metrics_manifest, read_metrics_cache, read_metrics_sibling)
    # Only the immutable digests of the prior documents are used from here
    # on. Release their full object trees before validation decodes the
    # staged report again.
    del report, evidence
    validate_publication(merged, updated)
    # Stream both comparisons instead of materializing a serialized copy of
    # each full snapshot; canonical content, not Python equality (True == 1),
    # is the identity the install already uses.
    merged_changed = run_storage.canonical_sha256(merged) != report_digest
    evidence_changed = run_storage.canonical_sha256(updated) != evidence_digest
    if merged_changed or evidence_changed:
        merged["published_at"] = datetime.now(timezone.utc).isoformat()
    with tempfile.TemporaryDirectory(prefix="px-ingest-") as scratch:
        staged = Path(scratch) / "bench"
        _stage_site(site, staged)
        # The catalog may have gained a scoped RAM diagnostic in the source
        # while the site still carries the previous generated snapshot.
        from .current_runs import blank_mapping
        mapping_path = staged / "data/mapping-diagnostics.json"
        run_storage.write_json_file(
            mapping_path, blank_mapping(merged["runs"][0]), indent=2)
        run_storage.write_json_file(
            staged / "data/assembler-evidence.json", updated)
        run_storage.write_json(staged, merged)
        assets = ["assembler-evidence.json", "mapping-diagnostics.json"]
        if identity_evidence:
            if not registry_path:
                raise ValueError("identity import needs the pinned registry")
            stage_identity_asset(staged, registry_path=registry_path,
                                 preflight_path=identity_evidence["preflight"],
                                 receipts_dir=identity_evidence["receipts"],
                                 measured=measured_tools(updated))
            assets.append("container-image-ids.json")
        validate_public_site(staged)
        for name in assets:
            _replace_changed_json(staged / "data" / name, site / "data" / name)
        _install_snapshot(site, merged, report_digest, staged=staged,
                          changed=merged_changed or evidence_changed)
    return updated, merged, added


def _install_snapshot(site, merged, report_digest, *, staged=None, changed=None):
    """Install the validated snapshot only when its canonical content changed.

    replace_json re-reads and re-serializes both full snapshots beside the
    live documents, which is the PX ingestion memory peak this avoids. A
    formatting-only difference stays untouched, exactly as replace_json
    preserved it.

    When the caller already knows the outcome and has the validated staged
    file, install those exact bytes instead of serializing the merged report
    a second time.
    """
    from . import run_storage
    if changed is None:
        changed = run_storage.canonical_sha256(merged) != report_digest
    if not changed:
        return False
    if staged is not None:
        return run_storage.install(site, run_storage.path(staged))
    return run_storage.write_json(site, merged)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--real-data", type=Path, required=True)
    parser.add_argument("--registry", type=Path)
    parser.add_argument("--handoff-dir", type=Path)
    parser.add_argument("--identity-preflight", type=Path)
    parser.add_argument("--identity-receipts", type=Path)
    parser.add_argument("--read-metrics-manifest", type=Path)
    parser.add_argument("--automatic-read-metrics-cache",type=Path)
    parser.add_argument("--read-metrics-sibling-registry",type=Path)
    parser.add_argument("--read-metrics-sibling-sha256")
    parser.add_argument("--digest-cache", type=Path, default=None,
                        help="persistent digests of the physical mates "
                             "(default: $IVANKA_PX_DIGEST_CACHE or ~/.cache/ivanka)")
    parser.add_argument("--no-digest-cache", action="store_true")
    args = parser.parse_args()
    global DIGEST_CACHE
    DIGEST_CACHE = None if args.no_digest_cache else (args.digest_cache or default_digest_cache())
    identity = None
    if args.identity_preflight or args.identity_receipts:
        if not (args.identity_preflight and args.identity_receipts
                and args.registry):
            parser.error("identity import needs --identity-preflight "
                         "--identity-receipts --registry")
        identity = {"preflight": args.identity_preflight,
                    "receipts": args.identity_receipts}
    cache=sibling=None
    if bool(args.read_metrics_sibling_registry)!=bool(args.read_metrics_sibling_sha256):
        parser.error("read metric sibling registry requires path and digest")
    if args.automatic_read_metrics_cache:
        from .read_metrics_cache import Cache
        from .read_metrics_sidecar import SiblingRegistry
        cache=Cache(args.automatic_read_metrics_cache)
        if args.read_metrics_sibling_registry:
            sibling=SiblingRegistry(args.read_metrics_sibling_registry,args.read_metrics_sibling_sha256)
    elif args.read_metrics_sibling_registry:
        parser.error("read metric sibling registry requires automatic cache")
    _, _, added = publish(args.site, args.root, args.real_data,
                          args.registry, args.handoff_dir, identity,
                          args.read_metrics_manifest,cache,sibling)
    print("PX_COHORT_INGESTED", len(added), added)


if __name__ == "__main__":
    main()
