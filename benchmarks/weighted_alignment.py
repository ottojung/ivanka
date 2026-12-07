"""Shared-unmapped alignment score: S(A,S)=C(A,S)/UM(S)^2.

The unmapped-to-covered fraction is an estimate based on remap read-end
counts and deduplicated Q15 depth, not a count of exact read identities.
UM is the minimum observed rival estimate; zero or unavailable UM is
fail-closed (no score) pending an explicit founder policy.
"""
import csv
import hashlib
import math
import re
from pathlib import Path

from benchmarks.compressed_tables import open_table, TableError

METHOD = "covered_alignment_shared_min_unmapped_square_v1"
ESTIMATOR = "remap_unmapped_plus_q15_depth_below_100_v1"
ROSTER = ("ivanka", "iva", "abyss", "haploflow", "megahit", "spades", "velvet")
WEIGHT_TOOLS = tuple(t for t in ROSTER if t != "ivanka")
EVIDENCE = "unmapped_to_covered_evidence"
UNMAPPED = "unmapped_to_covered_fraction"
MINIMUM = "minimum_unmapped_to_covered_fraction"
WEIGHTED = "weighted_covered_alignment_score"
SHA = re.compile(r"[0-9a-f]{64}")


def valid_alignment(score):
    if type(score) not in (float, int) or not math.isfinite(score) or score < 0:
        raise ValueError("invalid covered alignment score")
    return score


def fraction(proof):
    """Derive the exact specified estimator from integer sufficient statistics."""
    if not isinstance(proof, dict) or proof.get("method") != ESTIMATOR:
        raise ValueError("unknown unmapped-to-covered evidence")
    raw, unmapped, total, low = (proof.get(k) for k in (
        "raw_reads", "unmapped_reads", "total_q15_depth", "low_q15_depth"))
    if (any(type(v) is not int for v in (raw, unmapped, total, low))
            or raw <= 0 or not 0 <= unmapped <= raw or not 0 <= low <= total):
        raise ValueError("invalid unmapped-to-covered counts")
    u = unmapped / raw
    return u + (1 - u) * (low / total if total else 1.0)


def validate_evidence(proof, *, image=None, input_sha256=None, final_sha256=None):
    value = fraction(proof)
    for key in ("image_sha256", "input_sha256", "conseq_sha256", "nuc_sha256", "remap_counts_sha256"):
        if not isinstance(proof.get(key), str) or not SHA.fullmatch(proof[key]):
            raise ValueError("missing unmapped evidence binding: " + key)
    for key, expected in (("image_sha256", image), ("input_sha256", input_sha256),
                          ("conseq_sha256", final_sha256)):
        if expected is not None and proof[key] != expected:
            raise ValueError("unmapped evidence source differs: " + key)
    return value


def _rows(path, required):
    """Stream logical CSV bytes with compression proof and a digest."""
    digest = hashlib.sha256()
    with open_table(path) as stream:
        def lines():
            for line in stream:
                digest.update(line.encode("utf-8"))
                yield line
        reader = csv.DictReader(lines())
        if not required <= set(reader.fieldnames or ()):
            raise ValueError("invalid coverage CSV header")
        rows = list(reader)
    if any(None in r or any(v is None for v in r.values()) for r in rows):
        raise ValueError("malformed coverage CSV")
    if len({r.get("sample", "") for r in rows}) > 1:
        raise ValueError("multiple samples in one arm")
    return rows, digest.hexdigest()


def read_evidence(folder, *, image, input_sha256, final_sha256, expected=None):
    """Read only existing artifacts, never execute mapping or assembly.

    The caller must authenticate the same arm/input/consensus first. Physical
    receipts also pin the original nucleotide and remap CSV digests; synthetic
    historical arms bind the retained sibling tables by arm and logical hashes.
    Overlapping region reports are deduplicated by seed and query coordinate.
    """
    folder = Path(folder)
    nuc, nuc_sha = _rows(folder / "nuc.csv", {"seed", "q-cutoff", "query.nuc.pos", "coverage"})
    remap, remap_sha = _rows(folder / "remap_counts.csv", {"type", "count"})
    if expected is not None:
        for name, digest in (("nuc.csv", nuc_sha), ("remap_counts.csv", remap_sha)):
            if expected.get(name) != digest:
                raise ValueError("unmapped evidence original receipt differs: " + name)
    counts = {}
    for row in remap:
        if row["type"] in ("raw", "unmapped"):
            if row["type"] in counts:
                raise ValueError("duplicate remap count")
            counts[row["type"]] = int(row["count"])
    if set(counts) != {"raw", "unmapped"}:
        raise ValueError("missing raw/unmapped remap counts")
    depth = {}
    for row in nuc:
        if row["q-cutoff"] != "15" or not row["seed"] or not row["query.nuc.pos"]:
            continue
        pos = int(row["query.nuc.pos"])
        value = int(row["coverage"] or 0)
        if value < 0:
            raise ValueError("negative nucleotide depth")
        key = (row["seed"], pos)
        depth[key] = max(depth.get(key, 0), value)
    proof = {"method": ESTIMATOR, "raw_reads": counts["raw"],
             "unmapped_reads": counts["unmapped"], "total_q15_depth": sum(depth.values()),
             "low_q15_depth": sum(v for v in depth.values() if v < 100),
             "image_sha256": image, "input_sha256": input_sha256,
             "conseq_sha256": final_sha256, "nuc_sha256": nuc_sha,
             "remap_counts_sha256": remap_sha}
    validate_evidence(proof)
    return proof


def read_if_available(folder, **kwargs):
    # Missing artifacts are unavailable; corrupt or contradictory evidence
    # is an error, never silently accepted or replaced by a guessed value.
    try:
        return read_evidence(folder, **kwargs)
    except FileNotFoundError:
        return None
    except TableError:
        raise


def shared_minimum(covered, unmapped):
    """One minimum from all observed successful fixed rivals.

    Missing U for a successful covered rival makes the minimum unknown.
    Failed/missing covered rivals remain outside the observed comparison.
    A genuine zero is valid evidence but fail-closed for S=C/UM^2 until
    the founder resolves the zero-UM policy.
    """
    rivals = [t for t in WEIGHT_TOOLS if covered.get(t) is not None]
    if not rivals or any(unmapped.get(t) is None for t in rivals):
        return None
    values = [unmapped[t] for t in rivals]
    if any(type(x) not in (float, int) or not math.isfinite(x) or not 0 <= x <= 1 for x in values):
        raise ValueError("invalid unmapped fraction")
    m = min(values)
    if m == 0:
        return None  # fail-closed: zero UM would divide by zero
    return m


def sample_scale(covered):
    """Legacy helper retained for compatibility; S=C/UM^2 has no scale floor."""
    return max(100, max((valid_alignment(v) for v in covered.values()
                        if v is not None), default=0))


def weighted_scores(covered, minimum):
    if minimum is None or minimum == 0:
        return {}
    denom = minimum * minimum
    return {t: (valid_alignment(v) / denom)
            for t, v in covered.items() if v is not None}


def weighted_difference(first, second, minimum, scale=None):
    """Subtract raw scores first, preserving the exact shared UM denominator."""
    if minimum is None or minimum == 0:
        raise ValueError("weighted difference requires a nonzero minimum")
    return (valid_alignment(first) - valid_alignment(second)) / (minimum * minimum)


def covered_scores(values):
    return {t: a["score"] for t, a in values.items()
            if a.get("status") == "success" and a.get("score") is not None}


def row_weight(values, input_sha256):
    """Private gate inputs carry source-bound sufficient statistics."""
    covered = covered_scores(values)
    unmapped = {}
    for tool in WEIGHT_TOOLS:
        arm = values.get(tool, {})
        if tool not in covered or arm.get(EVIDENCE) is None:
            continue
        final = (arm.get("final_dominant") or {}).get("conseq_csv_sha256")
        final = final or (arm.get("output_sha256") or {}).get("conseq.csv")
        final = final or (arm.get("final_alignment_rescore") or {}).get("covered", {}).get("output_sha256")
        unmapped[tool] = validate_evidence(arm[EVIDENCE], image=arm.get("sha256"),
                                          input_sha256=input_sha256, final_sha256=final)
    minimum = shared_minimum(covered, unmapped)
    return minimum, weighted_scores(covered, minimum)


def summarize_candidate(per_case):
    values = [r[WEIGHTED]["ivanka"] for r in per_case if "ivanka" in r.get(WEIGHTED, {})]
    return {"revision": METHOD, "observed": len(values), "cases": len(per_case),
            "mean": math.fsum(values) / len(values) if values else None}


def covered_arm(arm, cohort):
    """Extract only explicitly identified covered scores, not raw aliases."""
    from benchmarks.uncovered_consensus import (
        COVERED_PHYSICAL_ORIGIN, COVERED_SYNTHETIC_ORIGIN,
        PHYSICAL_ORIGIN, SYNTHETIC_ORIGIN,
    )
    expected = COVERED_PHYSICAL_ORIGIN if cohort == "real" else COVERED_SYNTHETIC_ORIGIN
    uncovered = PHYSICAL_ORIGIN if cohort == "real" else SYNTHETIC_ORIGIN
    if not isinstance(arm, dict):
        return arm
    if arm.get("status") not in ("success", "alignment_unavailable"):
        return dict(arm)
    if cohort=="synthetic" and arm.get("score_origin")=="raw_multitruth_exclusive_alignment_v1":
        from benchmarks.raw_multitruth_alignment import REVISION, validate_result
        if arm["status"]=="alignment_unavailable" and arm.get("execution_status")=="success" and arm.get("score") is None:
            return dict(arm)
        proof=arm.get("raw_alignment",{})
        validate_result(proof)
        if (proof["revision"]!=REVISION or proof["score"]!=arm.get("score") or
                proof.get("covered_sha256")!=arm.get("final_dominant",{}).get("conseq_csv_sha256")):
            raise ValueError("invalid raw alignment binding")
        return dict(arm)
    if cohort=="synthetic" and arm.get("score_origin")=="hxb2_count_mixture_jaccard_v1":
        from benchmarks.mixture_alignment import REVISION, HXB2_SHA
        if arm["status"]=="alignment_unavailable" and arm.get("execution_status")=="success" and arm.get("score") is None:
            return dict(arm)
        proof=arm.get("mixture_alignment",{})
        if (proof.get("revision")!=REVISION or proof.get("coordinate_sha256")!=HXB2_SHA
                or proof.get("covered",{}).get("score")!=arm.get("score")
                or proof.get("covered",{}).get("output_sha256")!=arm.get("final_dominant",{}).get("conseq_csv_sha256")):
            raise ValueError("invalid mixture alignment evidence")
        valid_alignment(arm["score"])
        if arm["score"]>10000:
            raise ValueError("mixture alignment exceeds truth profile")
        return dict(arm)
    if arm.get("score_origin") == expected and arm.get("status") == "success":
        valid_alignment(arm["score"])
        return dict(arm)
    if arm.get("score_origin") not in (expected, uncovered):
        raise ValueError("unknown covered or uncovered score origin")
    if arm.get("score_origin") == uncovered:
        pair = arm.get("final_alignment_rescore")
        old = arm.get("verified_covered_arm")
        if isinstance(old, dict) and arm.get("status") == "alignment_unavailable":
            digest = old.get("final_dominant", {}).get("conseq_csv_sha256")
            if (old.get("score_origin") != expected or old.get("score") != arm.get("covered_alignment_score")
                    or not isinstance(digest, str) or len(digest) != 64
                    or any(x not in "0123456789abcdef" for x in digest)):
                raise ValueError("verified covered original receipt differs")
            valid_alignment(old["score"])
            return {**arm, **old, "status": "success"}
        if isinstance(pair, dict):
            c = pair.get("covered", {})
            if (c.get("score_origin") != expected
                    or c.get("score") != arm.get("covered_alignment_score")
                    or not isinstance(c.get("output_sha256"), str)
                    or len(c["output_sha256"]) != 64
                    or any(x not in "0123456789abcdef" for x in c["output_sha256"])):
                raise ValueError("covered rescore provenance differs")
            valid_alignment(c["score"])
            result = {**arm, "status": "success", "score": c["score"], "score_origin": expected}
            if "per_truth" in c:
                result["per_truth"] = c["per_truth"]
            return result
    # No covered evidence available. Do not treat an uncovered result as
    # covered or infer a zero from an absent report.
    return {**arm, "status": "alignment_unavailable", "execution_status": "success",
            "score": None, "score_origin": expected,
            "alignment_unavailable": "missing_verified_covered_score"}


class WeightRegistry:
    """Pinned immutable readback; bind each value to exact input, image and output.

    A private matrix does not need filesystem paths, but does need the source
    identities. The registry is generated from authenticated sibling tables.
    """

    def __init__(self, path, digest):
        import json
        path = Path(path)
        if path.is_symlink() or not path.is_file():
            raise ValueError("missing regular weight registry")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("weight registry digest differs")
        report = json.loads(data)
        if report.get("schema") != "ivanka.weight-evidence.v1":
            raise ValueError("unknown weight registry schema")
        self.digest = digest
        self.source_registry_sha256 = report["source_registry_sha256"]
        self.entries = report["entries"]
        self.by_arm = {}
        for token, proof in self.entries.items():
            parts = token.split(":")
            if (len(parts) != 3 or parts[0] not in ("real", "synthetic")
                    or not SHA.fullmatch(parts[1]) or parts[2] not in ROSTER):
                raise ValueError("invalid weight registry arm token")
            validate_evidence(proof)
            identity = (parts[0], parts[2], proof["input_sha256"], proof["image_sha256"])
            if identity in self.by_arm:
                raise ValueError("duplicate weight evidence arm identity")
            self.by_arm[identity] = proof

    @classmethod
    def optional(cls, path, digest):
        if bool(path) != bool(digest):
            raise ValueError("provide both weight registry and SHA-256")
        return cls(path, digest) if path else None

    def lookup(self, cohort, tool, input_sha256, image, final=None):
        proof = self.by_arm.get((cohort, tool, input_sha256, image))
        if proof is not None:
            validate_evidence(proof, image=image, input_sha256=input_sha256, final_sha256=final)
        return proof

    def attach_rows(self, rows):
        result = []
        for row in rows:
            arms = {}
            for tool, arm in row["results"].items():
                if tool in WEIGHT_TOOLS and arm.get("status") in ("success", "alignment_unavailable"):
                    final = (arm.get("final_dominant") or {}).get("conseq_csv_sha256")
                    final = final or (arm.get("output_sha256") or {}).get("conseq.csv")
                    final = final or (arm.get("final_alignment_rescore") or {}).get("covered", {}).get("output_sha256")
                    proof = self.lookup(row["cohort"], tool, row["input_sha256"], arm.get("sha256"), final)
                    if proof is not None:
                        if arm.get(EVIDENCE) is not None and arm[EVIDENCE] != proof:
                            raise ValueError("conflicting weight evidence")
                        arm = {**arm, EVIDENCE: proof}
                arms[tool] = arm
            result.append({**row, "results": arms})
        return result
