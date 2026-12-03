"""Bind posthoc coverage to already verified current benchmark arms.

The registry is an independently read-back, digest-pinned diagnostic snapshot.
It is not an execution receipt and never supplies scores, timing or outcomes.
The private registry contains source digests. Only validated numeric metrics
and the existing digest-bound profile schema are exported publicly.
"""
import csv
import hashlib
import json
from pathlib import Path
import re
from collections import Counter

from benchmarks.compressed_tables import logical_digest, open_table, TableError
from benchmarks.produce_exact_coverage import longest_max_conseq, summarize
from .exact_cache import SOURCE_SHA256, sidecar
from .metric_catalog_exact import values

SCHEMA = "ivanka.current-exact-coverage-readback.v1"
METHOD = "micall-longest-final-MAX-exact-v2"
MODULE_COMMIT = "9e51bc1e5622b4a199fd388c4947f82126710c49"
TRACKS = ("exact_coverage", "exact_coverage_overlapped")
SHA64 = re.compile(r"[0-9a-f]{64}")
TOOLS = frozenset(("ivanka", "iva", "abyss", "haploflow", "megahit", "spades", "velvet"))


def sha(path):
    return logical_digest(path)[0]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def key(cohort, case, tool):
    require(cohort in ("real", "synthetic") and tool in TOOLS,
            "unknown coverage source")
    return cohort + ":" + hashlib.sha256(case.encode()).hexdigest() + ":" + tool


def binding(image, reads, expected):
    require(all(isinstance(x, str) and SHA64.fullmatch(x)
                for x in (image, expected, *reads)) and len(reads) == 2,
            "invalid exact coverage source identity")
    return {"image_sha256": image, "read_sha256": list(reads),
            "conseq_sha256": expected}


def verify_table(table, name, length):
    depths = {track: [] for track in TRACKS}
    digest = hashlib.sha256()
    with open_table(table) as stream:
        def hashed_lines():
            for line in stream:
                digest.update(line.encode("utf-8"))
                yield line
        reader = csv.DictReader(hashed_lines())
        fields = reader.fieldnames or []
        require(len(fields) == 4 and set(fields) == {"contig", "position", *TRACKS},
                "invalid coverage table columns")
        for index, row in enumerate(reader, 1):
            require(None not in row and index <= length and row["contig"] == name
                    and int(row["position"]) == index,
                    "invalid coverage position")
            a, b = (int(row[track]) for track in TRACKS)
            require(0 <= b <= a, "invalid coverage depth")
            for track, value in zip(TRACKS, (a, b), strict=True):
                depths[track].append(value)
    require(all(len(a) == length for a in depths.values()),
            "invalid coverage table length")
    return digest.hexdigest(), {track: summarize(depths[track]) for track in TRACKS}


def verify(folder, final, source):
    report_path = folder / "provenance.json"
    report = json.loads(report_path.read_text())
    require(report.get("method") == METHOD
            and report.get("overlap_size") == 70
            and report.get("micall_fork_source_commit") == MODULE_COMMIT
            and report.get("micall_exact_coverage_module_sha256") == SOURCE_SHA256
            and report.get("source_image_sha256") == source["image_sha256"]
            and report.get("source_fastq_sha256") == source["read_sha256"]
            and report.get("source_conseq_sha256") == source["conseq_sha256"],
            "exact sidecar source differs")
    require(sha(final) == source["conseq_sha256"], "final digest differs")
    name, sequence = longest_max_conseq(final)
    selected = hashlib.sha256(sequence.encode()).hexdigest()
    require(report.get("contig") == name and report.get("bases") == len(sequence)
            and report.get("selected_sequence_sha256") == selected,
            "exact sidecar selection differs")
    table = folder / "exact_coverage.csv"
    digest, tracks = verify_table(table, name, len(sequence))
    require(digest == report.get("exact_coverage_sha256"), "coverage table digest differs")
    require(report.get("tracks") == tracks
            and report.get("uncovered") == tracks[TRACKS[0]]["zero_count"],
            "exact sidecar summary differs")
    profile = {
        "implementation_sha256": SOURCE_SHA256,
        "selected_sequence_sha256": selected,
        "selected_length": len(sequence),
        "full_span": tracks[TRACKS[0]]["depth_profile"],
        "inner_70": tracks[TRACKS[1]]["depth_profile"],
        "coverage_csv_sha256": digest,
    }
    return {"source": source, "provenance_sha256": sha(report_path),
            "metrics": values({"tracks": tracks}), "profile": profile}


class Readback:
    """Explicit one-time full verification; all evidence is read-only."""

    def __init__(self, real, synthetic):
        self.roots = {"real": Path(real), "synthetic": Path(synthetic)}
        self.entries = {}
        self.seen = set()
        self.counts = Counter()

    def attach(self, cohort, case, tool, image, reads, final, expected, *, weight_pins=None):
        token = key(cohort, case, tool)
        require(token not in self.seen, "duplicate exact coverage case")
        self.seen.add(token)
        source = binding(image, reads, expected)
        folder = sidecar(self.roots[cohort], cohort, case, tool,
                         candidate=tool if cohort == "real" else None)
        if not (folder / "provenance.json").is_file():
            self.counts[cohort + ":missing"] += 1
            return {}, None
        try:
            entry = verify(folder, final, source)
        except (OSError, TableError, ValueError, TypeError, KeyError, csv.Error):
            # Never import a stale or invalid diagnostic; record the number
            # of rejected sidecars, without disclosing the private source.
            self.counts[cohort + ":rejected"] += 1
            return {}, None
        self.entries[token] = entry
        self.counts[cohort + ":verified"] += 1
        return entry["metrics"], entry["profile"]

    def write(self, path):
        report = {"schema": SCHEMA, "method": METHOD, "module_commit": MODULE_COMMIT,
                  "module_sha256": SOURCE_SHA256, "entries": self.entries,
                  "counts": dict(self.counts)}
        with Path(path).open("x") as f:
            json.dump(report, f, sort_keys=True, separators=(",", ":"))
            f.write("\n")
        return sha(path)


class Registry:
    """Use only the exact, explicitly approved readback artifact."""

    def __init__(self, path, expected):
        raw = Path(path).read_bytes()
        require(isinstance(expected, str) and SHA64.fullmatch(expected)
                and hashlib.sha256(raw).hexdigest() == expected,
                "exact readback registry digest differs")
        report = json.loads(raw)
        require(report.get("schema") == SCHEMA and report.get("method") == METHOD
                and report.get("module_commit") == MODULE_COMMIT
                and report.get("module_sha256") == SOURCE_SHA256
                and isinstance(report.get("entries"), dict),
                "unsupported exact readback registry")
        self.entries = report["entries"]
        self.used = set()

    def attach(self, cohort, case, tool, image, reads, final, expected, *, weight_pins=None):
        token = key(cohort, case, tool)
        entry = self.entries.get(token)
        if entry is None:
            return {}, None
        require(token not in self.used, "duplicate exact coverage attachment")
        require(entry["source"] == binding(image, reads, expected)
                and sha(final) == expected, "exact readback source differs")
        self.used.add(token)
        return entry["metrics"], entry["profile"]

    def finish(self):
        require(self.used == set(self.entries),
                "exact readback registry contains unmatched case measurements")
