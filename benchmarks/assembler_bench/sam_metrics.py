"""Count per-primary-read SAM CIGAR soft clips without publishing read identities."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

CIGAR = re.compile(rb"([1-9][0-9]*)([MIDNSHP=X])")
READ_CONSUME = b"MIS=X"
SCHEMA = "assembler-bench.sam-primary-cigar.v1"


def _cigar_parts(value):
    parts = [(int(match[1]), match[2]) for match in CIGAR.finditer(value)]
    if not parts or b"".join(
            str(length).encode() + op for length, op in parts) != value:
        raise ValueError("invalid SAM CIGAR")
    soft = [i for i, (_, op) in enumerate(parts) if op == b"S"]
    visible = [i for i, (_, op) in enumerate(parts) if op != b"H"]
    if soft and any(i not in (visible[0], visible[-1]) for i in soft):
        raise ValueError("nonterminal soft clip in SAM CIGAR")
    return parts


def _merged(intervals):
    """Sorted disjoint half-open intervals, merging overlap and adjacency."""
    merged = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged


def summarize_sam(path, *, clip_spans=False):
    """Metric denominator: mapped primary *alignment records*, not molecules.

    With ``clip_spans`` the result also carries merged half-open reference
    intervals adjacent to primary soft clips, keyed by reference name. Each
    reference seen in a primary alignment is present even when it has no
    clips, so empty spans mean measured absence, not missing evidence. The
    entry also carries the @SQ reference length (or None) so a caller can
    reject coordinates that do not match the sequence being classified.
    """
    path = Path(path)
    from benchmarks.compressed_tables import TableError, open_scratch_binary
    if not path.is_file() and not path.with_name(path.name + ".zst").is_file():
        return {"schema": SCHEMA, "status": "unavailable",
                "reason": "SAM artifact not retained", "values": {}}
    counts = {key: 0 for key in (
        "records", "primary_mapped", "primary_unmapped",
        "secondary", "supplementary", "duplicates", "mapq_zero",
        "mapq_unknown", "read_bases", "aligned_read_bases",
        "inserted_bases", "deleted_reference_bases", "soft_clipped_reads",
        "soft_clip_events", "soft_clipped_bases", "left_clip_events",
        "right_clip_events", "left_clipped_bases", "right_clipped_bases",
        "soft_clip_length_max")}
    clip_lengths = Counter()
    mapq_counts = Counter()
    spans = {}
    lengths = {}
    digest = hashlib.sha256()
    mapq_sum = 0
    mapped_with_mapq = 0
    try:
        with open_scratch_binary(path) as src:
            for line in src:
                digest.update(line)
                if line.startswith(b"@"):
                    if line.startswith(b"@SQ\t"):
                        tags = dict(field.split(b":", 1)
                                    for field in line.rstrip(b"\r\n").split(b"\t")[1:]
                                    if b":" in field)
                        if b"SN" in tags and tags.get(b"LN", b"").isdigit():
                            lengths[tags[b"SN"].decode(
                                "utf-8", "surrogateescape")] = int(tags[b"LN"])
                    continue
                fields = line.rstrip(b"\r\n").split(b"\t")
                if len(fields) < 11:
                    raise ValueError("invalid SAM record")
                try:
                    flag, mapq = int(fields[1]), int(fields[4])
                except ValueError as exc:
                    raise ValueError("invalid SAM flag or mapq") from exc
                if flag < 0 or not 0 <= mapq <= 255:
                    raise ValueError("out-of-range SAM flag or mapq")
                counts["records"] += 1
                if flag & 0x100:
                    counts["secondary"] += 1
                    continue
                if flag & 0x800:
                    counts["supplementary"] += 1
                    continue
                if flag & 0x4:
                    counts["primary_unmapped"] += 1
                    continue
                if fields[5] == b"*" or fields[9] == b"*":
                    raise ValueError("mapped primary lacks CIGAR or sequence")
                parts = _cigar_parts(fields[5])
                seq_length = len(fields[9])
                if sum(n for n, op in parts if op in READ_CONSUME) != seq_length:
                    raise ValueError("CIGAR and read sequence length disagree")
                counts["primary_mapped"] += 1
                counts["duplicates"] += bool(flag & 0x400)
                counts["mapq_zero"] += mapq == 0
                counts["mapq_unknown"] += mapq == 255
                mapq_counts[mapq] += 1
                if mapq != 255:
                    mapped_with_mapq += 1
                    mapq_sum += mapq
                counts["read_bases"] += seq_length
                counts["aligned_read_bases"] += sum(
                    n for n, op in parts if op in (b"M", b"=", b"X"))
                counts["inserted_bases"] += sum(
                    n for n, op in parts if op == b"I")
                counts["deleted_reference_bases"] += sum(
                    n for n, op in parts if op == b"D")
                visible = [(n, op) for n, op in parts if op != b"H"]
                left = visible[0][0] if visible and visible[0][1] == b"S" else 0
                right = (visible[-1][0] if len(visible) > 1
                         and visible[-1][1] == b"S" else 0)
                if clip_spans:
                    reference = fields[2].decode("utf-8", "surrogateescape")
                    position = int(fields[3])
                    if reference == "*" or position < 1:
                        raise ValueError("invalid mapped primary reference")
                    intervals = spans.setdefault(reference, [])
                    aligned = sum(n for n, op in parts if op in b"MDN=X")
                    if left:
                        intervals.append((max(0, position - 1 - left),
                                          position - 1))
                    if right:
                        intervals.append((position - 1 + aligned,
                                          position - 1 + aligned + right))
                clips = [n for n, op in parts if op == b"S"]
                if not clips:
                    continue
                counts["soft_clipped_reads"] += 1
                counts["soft_clip_events"] += len(clips)
                counts["soft_clipped_bases"] += sum(clips)
                clip_lengths.update(clips)
                counts["soft_clip_length_max"] = max(
                    counts["soft_clip_length_max"], *clips)
                if left:
                    counts["left_clip_events"] += 1
                    counts["left_clipped_bases"] += left
                if right:
                    counts["right_clip_events"] += 1
                    counts["right_clipped_bases"] += right
    except (OSError, ValueError, TableError) as exc:
        return {"schema": SCHEMA, "status": "invalid",
                "reason": str(exc), "values": {}, "source_sha256": None}
    mapped = counts["primary_mapped"]
    read_bases = counts["read_bases"]
    total_primary = mapped + counts["primary_unmapped"]
    counts.update({
        "clipped_read_fraction": counts["soft_clipped_reads"] / mapped
        if mapped else None,
        "soft_clipped_bases_per_1000_read_bases":
            1000 * counts["soft_clipped_bases"] / read_bases
            if read_bases else None,
        "soft_clip_events_per_1000_primary_mapped":
            1000 * counts["soft_clip_events"] / mapped if mapped else None,
        "primary_mapped_fraction": mapped / total_primary
        if total_primary else None,
        "mean_known_mapq": mapq_sum / mapped_with_mapq
        if mapped_with_mapq else None,
        "mean_soft_clip_event_length": (
            counts["soft_clipped_bases"] / counts["soft_clip_events"]
            if clip_lengths else None),
    })
    result = {"schema": SCHEMA, "status": "measured",
              "source_sha256": digest.hexdigest(),
              "mapping_stage": "MiCall scratch/temp.sam",
              "denominators": {"mapped_primary_records": mapped,
                               "mapped_primary_read_bases": read_bases,
                               "all_primary_records": total_primary,
                               "mapq_observed_primary": mapped_with_mapq},
              "values": counts,
              "distributions": {
                  "soft_clip_event_length": {str(k): v for k, v in sorted(clip_lengths.items())},
                  "primary_mapped_mapq": {str(k): v for k, v in sorted(mapq_counts.items())}}}
    if clip_spans:
        result["reference_soft_clip_spans"] = {
            name: {"length": lengths.get(name), "spans": _merged(intervals)}
            for name, intervals in sorted(spans.items())}
    return result


def soft_clip_provenance(path):
    """Soft-clip spans with explicit source status; never impute an absence.

    A missing SAM, an invalid one and a measured one are distinct
    observations. Only a measured SAM carries a digest or spans, so a caller
    cannot silently classify uncovered bases from unverified metadata.
    """
    mapping = summarize_sam(path, clip_spans=True)
    return {"source_sam_status": mapping["status"],
            "source_sam_sha256": mapping.get("source_sha256"),
            "source_sam_reason": mapping.get("reason"),
            "reference_soft_clip_spans": mapping.get("reference_soft_clip_spans")}


def mapping_provenance(folder):
    """Soft-clip provenance from one arm's retained scratch SAM, if present."""
    sam = Path(folder) / "scratch" / "temp.sam"
    if sam.is_file() or sam.with_name(sam.name + ".zst").is_file():
        return soft_clip_provenance(sam)
    return {"source_sam_status": "unavailable",
            "source_sam_sha256": None,
            "source_sam_reason": "SAM artifact not retained",
            "reference_soft_clip_spans": None}


def public_diagnostics(folder):
    """Extract neutral MiCall evidence; no file path or read identity escapes."""
    from benchmarks.diagnostic_metrics import extract
    root = Path(folder)
    sam = summarize_sam(root / "scratch" / "temp.sam")
    if sam["status"] == "unavailable":
        # Terminal evidence already carries the scientific/source pins. The
        # compact mapping record is sealed against that same identity.
        from benchmarks.retained_artifacts import _load_sealed_evidence
        compact = root / "mapping_diagnostics.json"
        terminal = root / "terminal_evidence.json"
        if compact.is_file() and terminal.is_file():
            sources = json.loads(terminal.read_bytes())["source_hashes"]
            _load_sealed_evidence(terminal, sources)
            sam = _load_sealed_evidence(compact, sources)["mapping"]
        elif terminal.is_file():
            doc = json.loads(terminal.read_bytes())
            sealed = _load_sealed_evidence(terminal, doc["source_hashes"])
            candidates = (sealed.get("public_diagnostics"),
                          (sealed.get("candidate") or {}).get("diagnostics"))
            for diagnostic in candidates:
                if isinstance(diagnostic, dict) and isinstance(diagnostic.get("mapping"), dict):
                    sam = diagnostic["mapping"]
                    break
    nuc = extract(root)
    return {"schema": "assembler-bench.micall-diagnostics.v1",
            "mapping": sam,
            "micall_csv": {
                "values": nuc["values"],
                "context": {key: value for key, value in nuc["context"].items()
                            if key != "exact_coverage_selected_contig"},
                "unavailable": nuc["unavailable"], "errors": [
                    "MiCall diagnostic source invalid" for _ in nuc["errors"]]},
            "qualification_effect": "none"}
