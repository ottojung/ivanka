"""Post-teardown physical final-MAX scoring and comparable RAM provenance."""
import hashlib
import json
import os
from pathlib import Path

from benchmarks.project_references import final_max_sequences
from benchmarks.reference_panel import (
    best_panel_alignment, build_reference_panel, panel_sha256,
)
from .gate_metrics import RAM_ORIGIN
from .score import read_fasta

PANEL = "018f6ab2e28a6abbbc2ba9dbaa522a42c8c45531276530a8956489f8e21cc4a8"
# The frozen MiCall projects.json; the panel digest below fails closed on any
# other content. IVANKA_MICALL_PROJECTS names a copy on a host without this path.
PROJECTS = Path(os.environ.get("IVANKA_MICALL_PROJECTS")
                or "/workspace/micall-px-skesa-zero-20261123/micall/projects.json")
HXB2 = Path(__file__).with_name("references") / "K03455.1.fasta"


def score_final_max(destination, *, projects=PROJECTS, hxb2=HXB2):
    path = Path(destination) / "conseq.csv"
    if not path.is_file() or path.is_symlink():
        raise ValueError("missing authentic final consensus")
    panel = build_reference_panel(json.loads(Path(projects).read_bytes()),
                                  read_fasta(Path(hxb2))[0])
    if panel_sha256(panel) != PANEL:
        raise ValueError("physical reference panel drift")
    sequences = final_max_sequences(destination)
    score = best_panel_alignment(sequences, panel)["score"] if sequences else 0.0
    return score, hashlib.sha256(path.read_bytes()).hexdigest()


def completed_ram_origin(guard):
    result = guard.get("result") or {}
    peak = result.get("peak_rss")
    if (guard.get("status") == "completed"
            and result.get("rss_sample_scope") == "whole_container_process_tree"
            and type(peak) is int and peak > 0):
        return RAM_ORIGIN
    return None
