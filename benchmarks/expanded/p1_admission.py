"""Independent synthetic admission, not the Ivanka dominance score.

Truth-global / consensus-semiglobal affine alignment, exact called-base
length and identity on a single consensus in either orientation.
"""
import hashlib
import json
import re
from pathlib import Path

from benchmarks.expanded.score import read_fasta, reverse_complement
from benchmarks.uncovered_consensus import read_final

METHOD = "truth_global_covered_max_called_length_identity_v1"
SCHEMA = "ivanka.p1.admission_registry.v1"
ROSTER = frozenset((
    "ivanka", "iva", "abyss", "haploflow", "megahit", "spades", "velvet",
    "skesa", "idba-ud", "minia", "ray", "unicycler", "tadpole",
    "soapdenovo2", "fermi-lite", "penguin", "savage-denovo",
))
# Intent 024: a case is reconstructable only when an assembler other than the
# Ivanka candidate witnesses it. Ivanka rows stay in signed registries as
# history but never establish admission. Remap never witnesses.
CANDIDATE = "ivanka"
WITNESS_ROSTER = ROSTER - {CANDIDATE}
SHA = re.compile(r"[0-9a-f]{64}")
BASES = frozenset("ACGT")
MIN_LENGTH_NUMERATOR = 9
MIN_LENGTH_DENOMINATOR = 10
MIN_LENGTH_FRACTION = MIN_LENGTH_NUMERATOR / MIN_LENGTH_DENOMINATOR


def meets_length(length, called):
    return MIN_LENGTH_DENOMINATOR * called >= MIN_LENGTH_NUMERATOR * length


def digest(data):
    return hashlib.sha256(data).hexdigest()


def meets(length, called, matches, columns):
    """Exact integer bounds; gaps and unresolved symbols never count as calls."""
    return (all(type(x) is int for x in (length, called, matches, columns))
            and 0 < length and 0 <= matches <= called <= length
            and columns >= length and meets_length(length, called)
            and 2 * matches >= columns)


def aligned_counts(truth, query, reference):
    """Count one monotone alignment, ignoring only consensus terminal overhang."""
    if len(query) != len(reference) or reference.replace("-", "") != truth:
        raise ValueError("traceback did not cover the complete truth")
    start = next(i for i, c in enumerate(reference) if c != "-")
    end = len(reference) - next(i for i, c in enumerate(reversed(reference)) if c != "-")
    q, r = query[start:end], reference[start:end]
    if any(a == b == "-" for a,b in zip(q,r)):
        raise ValueError("invalid double gap")
    return {"length": len(truth),
            "called": sum(a in BASES and b != "-" for a,b in zip(q,r)),
            "matches": sum(a in BASES and a == b for a,b in zip(q,r)),
            "columns": len(r)}


def best_witness(truth, sequences):
    try:
        import parasail
    except ImportError:
        parasail = None
    # X never matches an ACGT truth. Do not let unresolved bases match.
    matrix = parasail.matrix_create("ACGTNX", 1, -1) if parasail else None
    if not truth or set(truth) - BASES:
        raise ValueError("admission requires unambiguous generating truth")
    for index, seq in enumerate(sequences):
        if not meets_length(len(truth), sum(c in BASES for c in seq)):
            continue
        seq = "".join(c if c in BASES else "X" for c in seq)
        for orientation, q in (("forward",seq),("reverse",reverse_complement(seq))):
            if parasail:
                result = parasail.sg_qx_trace_striped_16(q, truth, 2, 1, matrix)
                if result.saturated:
                    result = parasail.sg_qx_trace_striped_32(q, truth, 2, 1, matrix)
                if result.saturated:
                    raise ValueError("saturated admission traceback")
                query, reference = result.traceback.query, result.traceback.ref
            else:
                from Bio.Align import PairwiseAligner
                aligner = PairwiseAligner(mode="global", match_score=1, mismatch_score=-1,
                                          open_gap_score=-2, extend_gap_score=-1)
                aligner.open_left_insertion_score = 0
                aligner.extend_left_insertion_score = 0
                aligner.open_right_insertion_score = 0
                aligner.extend_right_insertion_score = 0
                alignment = aligner.align(truth, q)[0]
                reference, query = str(alignment[0]), str(alignment[1])
            if query.replace("-", "") != q:
                raise ValueError("traceback differs from covered consensus")
            counts = aligned_counts(truth, query, reference)
            if meets(**counts):
                return {**counts, "consensus_index": index, "orientation": orientation,
                        "truth_sha256": digest(truth.encode()),
                        "alignment_backend": "parasail_1.3.4" if parasail else "biopython",
                        "consensus_sha256": digest(sequences[index].encode()),
                        "trace_sha256": digest((query+"\n"+reference).encode())}
    return None


def assess(directory, truth_path, *, expected_output, expected_truth):
    """Recompute directly from retained covered output and exact hidden truth."""
    truth_path = Path(truth_path)
    if truth_path.is_symlink() or digest(truth_path.read_bytes()) != expected_truth:
        raise ValueError("truth identity differs")
    covered = read_final(directory, uncovered=False)
    if covered["sha256"] != expected_output:
        raise ValueError("covered output identity differs")
    truths = read_fasta(truth_path)
    if not truths:
        raise ValueError("no generating truths")
    panel = [{"length":len(t), "truth_sha256":digest(t.encode())} for t in truths]
    witnesses = [best_witness(t, covered["sequences"]) for t in truths]
    return {"method": METHOD, "truth_file_sha256": expected_truth,
            "output_sha256": expected_output, "truth_panel":panel,
            "truths":witnesses, "pass":all(w is not None for w in witnesses)}


class AdmissionRegistry:
    """Explicit digest-pinned independent audit; never trust row-supplied booleans."""
    def __init__(self, path, sha256):
        path = Path(path)
        if path.is_symlink() or not path.is_file():
            raise ValueError("missing regular admission registry")
        data = path.read_bytes()
        if digest(data) != sha256:
            raise ValueError("admission registry digest differs")
        doc = json.loads(data)
        if doc.get("schema") != SCHEMA or doc.get("method") != METHOD:
            raise ValueError("unknown admission registry revision")
        self.cohort = doc["cohort_sha256"]
        if not SHA.fullmatch(self.cohort):
            raise ValueError("invalid admission cohort identity")
        self.cases = {}
        for case, entry in doc["cases"].items():
            panel = entry["truth_panel"]
            if (not SHA.fullmatch(entry["input_sha256"]) or
                    not SHA.fullmatch(entry["truth_file_sha256"]) or not panel
                    or any(type(t["length"]) is not int or t["length"] <= 0
                           or not SHA.fullmatch(t["truth_sha256"]) for t in panel)):
                raise ValueError("invalid admission case identity")
            for tool, witness in entry["witnesses"].items():
                if (tool not in ROSTER or not SHA.fullmatch(witness["image_sha256"])
                        or not SHA.fullmatch(witness["output_sha256"])
                        or not SHA.fullmatch(witness["receipt_sha256"])
                        or len(witness["truths"]) != len(panel)):
                    raise ValueError("invalid admission witness provenance")
                for p,t in zip(panel,witness["truths"],strict=True):
                    if (t["length"] != p["length"] or t["truth_sha256"] != p["truth_sha256"] or
                            not meets(t["length"],t["called"],t["matches"],t["columns"])
                            or not SHA.fullmatch(t["consensus_sha256"])
                            or not SHA.fullmatch(t["trace_sha256"])):
                        raise ValueError("invalid per-truth admission witness")
            self.cases[case] = entry

    @classmethod
    def optional(cls, path, sha):
        if bool(path) != bool(sha):
            raise ValueError("provide both admission registry and digest")
        return cls(path, sha) if path else None

    def witness(self, row):
        entry = self.cases.get(row["id"])
        if entry is None:
            return []
        if (row["input_sha256"] != entry["input_sha256"] or
                row["truth_validation"]["cohort_sha256"] != self.cohort):
            raise ValueError("admission sample/cohort identity differs")
        # The independently attested admission panel must contain all truth
        # identities used by the qualifying score, with matching indices.
        for arm in row.get("results", {}).values():
            if arm.get("status") != "success":
                continue
            for key, truth in arm.get("per_truth", {}).items():
                if not re.fullmatch(r"truth_[0-9]+", key):
                    raise ValueError("invalid score truth identity")
                index = int(key.split("_")[1])
                if (index >= len(entry["truth_panel"]) or
                        any(truth[k] != entry["truth_panel"][index][k]
                            for k in ("length", "truth_sha256"))):
                    raise ValueError("admission and scored truth panels differ")
        return sorted(t for t in entry["witnesses"] if t in WITNESS_ROSTER)
