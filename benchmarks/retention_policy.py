"""The only opt-in list of files permitted in a terminal benchmark arm.

Changes require an explicit scientific or provenance justification. Paths are
relative to the arm, not to the campaign or its immutable input dataset.
"""
from pathlib import Path, PurePosixPath
import json
import re

POLICY = "ivanka.benchmark.retained-files.v1"

# score_outputs and diagnostic_metrics: immutable output hashes, coverage,
# contig burden, depth, clips, concordance and exact coverage. Alignment and
# P0 weighting use conseq*, nuc and remap_counts. remap_conseq is also consumed
# by the shared-unphased observation tools.
# Minimum pre-stitch evidence for the multi-truth evaluation. Do not
# retain read-level SAM/aligned files, FASTQs, graphs or indices.
UNSTITCHED_SCORING = frozenset((
    "unstitched_conseq.csv", "unstitched_conseq_all.csv",
    "unstitched_nuc.csv", "unstitched_nuc_details.csv",
    "unstitched_insertions.csv", "unstitched_remap_conseq.csv",
    "unstitched_remap_counts.csv",
))
TABLES = UNSTITCHED_SCORING | frozenset("""
conseq.csv conseq_all.csv contigs.csv unstitched_contigs.csv stitched_contigs.csv
genome_coverage.csv genome_concordance.csv remap_counts.csv coverage_summary.csv
concordance.csv nuc.csv amino.csv insertions.csv coverage_scores.csv
multimap_depth.csv unique_aligned_fragments.csv exact_coverage.csv clipping.csv
remap_conseq.csv
""".split())
# MiCall may emit distinct collated and scratch versions. Do not overwrite
# either scientific version. This expansion is bounded by TABLES.
# MiCall copies the assembler FASTA here before appending merged reads.
# Retain it independently from the combined unstitched contig CSV.
RAW_ASSEMBLY_FILES = frozenset(("unstitched_contigs.fasta",))
SCIENTIFIC = TABLES | RAW_ASSEMBLY_FILES | frozenset("scratch_" + n for n in TABLES | RAW_ASSEMBLY_FILES)

# Exact names produced/consumed by benchmark controllers and historical
# receipt readers; no arbitrary JSON/log suffixes or complete directories.
RECORDS = frozenset("""
bad_cycles.csv argv.json case.json execution.json receipt.json retention.json
terminal_evidence.json terminal_evidence.json.sha256 timing.json timer.json
micall_internal_timing.json exact_coverage.json outcome.json
mapping_diagnostics.json mapping_diagnostics.json.sha256
authorization.json watchdog-checker.json plan.json preflight.json
guarded-execution.json posthoc-score.json pilot-result.json pilot-retention.json
podman.log podman.stdout.log podman.stderr.log launcher.log stdout.log stderr.log
launcher.stdout.log launcher.stderr.log container.log
scratch-archive-attestation.json scratch-retention-receipt.json
historical_scratch_archive.json historical_scratch_archive.json.sha256
historical_scratch_deletion.json historical_scratch_deletion.json.sha256
founder-disposable-scratch-deletion.json founder-disposable-scratch-deletion.json.sha256
interrupted-sam-archive.json interrupted-sam-archive.json.sha256
canonical_infrastructure_scratch_archive.json canonical_infrastructure_scratch_archive.json.sha256
""".split())
NATIVE_FILES = frozenset({"contigs.fasta", "seeds.fasta", "assembler.log"})
LOG_NAMES = frozenset({"launcher.stdout.log", "launcher.stderr.log",
                       "container.log", "timing.json", "stdout.log", "stderr.log"})
CODECS = (".zst", ".gz", ".bz2", ".xz", ".zst.meta.json")
# Immutable per-attempt terminal seals. A later attempt in the same output
# directory must never overwrite the canonical seal, so it gets an exact
# attempt-qualified sibling (and its raw digest sidecar). This is deliberately
# narrower than any terminal_evidence.* wildcard.
ATTEMPT_SEAL = re.compile(
    r"terminal_evidence\.attempt-[0-9]{3}\.json(?:\.sha256)?\Z")
# Further distinct copies promoted out of scratch when both the plain and
# ``scratch_`` names are already taken. The digest prefix keeps the name
# deterministic and collision-refusing without opening the allowlist to
# arbitrary prefixed files.
SCRATCH_VARIANT = re.compile(r"scratch_[0-9a-f]{16}_")


def _codec_name(name):
    return any(name.endswith(s) and name[:-len(s)] in SCIENTIFIC
               for s in CODECS)


def allowed(path):
    p = PurePosixPath(path)
    if p.is_absolute() or ".." in p.parts:
        return False
    parts = p.parts
    if len(parts) == 1:
        name = parts[0]
        variant = SCRATCH_VARIANT.match(name)
        if variant is not None:
            remainder = name[variant.end():]
            return remainder in SCIENTIFIC or _codec_name(remainder)
        return (name in RECORDS or name in SCIENTIFIC
                or ATTEMPT_SEAL.fullmatch(name) is not None
                or _codec_name(name))
    if len(parts) == 2:
        parent, name = parts
        return ((re.fullmatch(r"assembly_[A-Za-z0-9_.-]+", parent) is not None
                 and name in NATIVE_FILES)
                or (parent == "logs" and name in LOG_NAMES))
    return False


# These are input/campaign metadata, never an individual run's outputs.
CAMPAIGN_MARKERS = frozenset(("cohort.json", "manifest.tsv", "campaign.json",
    "prepared_manifest.json", "run_manifest.json", "results.jsonl",
    "controller-summary.json", "attempt_summary.json"))
DATA_PARTS = frozenset(("reads", "hidden-truth", "physical-inputs", "receipts"))


def input_boundary(directory, names=None):
    """Recognize source datasets and receipt namespaces, even if reads are absent."""
    directory = Path(directory)
    if directory.name in DATA_PARTS:
        return True
    if names is None:
        names = {p.name for p in directory.iterdir()}
    else:
        names = set(names)
    if {"reads", "hidden-truth"} <= names or names & {"cohort.json", "manifest.tsv"}:
        return True
    for name in ("manifest.json", "plan.json"):
        if name not in names:
            continue
        path = directory / name
        if path.is_symlink():
            return True
        try:
            with path.open() as f:
                doc = json.load(f)
        except (OSError, ValueError, UnicodeError):
            # An ambiguous manifest alongside source folders must not be
            # interpreted as an execution directory.
            if names & DATA_PARTS:
                return True
            continue
        if isinstance(doc, dict):
            schema = doc.get("schema", "")
            if (isinstance(schema, str) and schema.startswith((
                    "ivanka.expanded.synthetic.", "ivanka.expanded.cohort.",
                    "ivanka.synthetic.calibration."))
                    or ("read_files" in doc and "hidden_truth_file" in doc)):
                return True
    return False
