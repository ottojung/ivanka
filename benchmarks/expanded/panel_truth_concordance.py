"""Compare the frozen physical panel proxy with known synthetic truth.

Only a single abundant truth is permitted: a best-single-contig panel score
cannot be fairly compared with the multi-truth aggregate. This diagnostic is
not a new gate, and the panel is never made available to the assembler.
"""
import argparse
import csv
import json
from pathlib import Path

from benchmarks.reference_panel import panel_sha256
from benchmarks.uncovered_scoring import physical_alignment, physical_panel
from .paired_reconstruction_support import digest
from .score import reference_truths, score_sequences

SCHEMA = "ivanka.panel-truth-concordance.v1"


def sign(value):
    return (value > 0) - (value < 0)


def relation(truth_delta, panel_delta):
    a, b = sign(truth_delta), sign(panel_delta)
    if a == b:
        return "agreement" if a else "both_tie"
    if a*b < 0:
        return "inversion"
    return "panel_tie" if a else "truth_tie_panel_difference"


def compare(left, right, manifest, truth, panel, *, score_cache=None):
    if (manifest.get("score_model_revision") != 2
            or len(reference_truths(manifest, truth)) != 1):
        raise ValueError("one abundant v2 truth required")
    if score_cache is None:
        score_cache = {}
    results = {}
    panel_id = panel_sha256(panel)
    for name, sequences in (("left", left), ("right", right)):
        sequences = tuple(sorted(sequences))
        truth_score = score_sequences(manifest, truth, sequences)["score"]
        key = (panel_id, sequences)
        if key not in score_cache:
            score_cache[key] = physical_alignment(sequences, panel)["score"]
        results[name] = {"truth_score": truth_score, "panel_score": score_cache[key],
                         "contigs": len(sequences)}
    a,b = results["left"],results["right"]
    td = a["truth_score"]-b["truth_score"]
    pd = a["panel_score"]-b["panel_score"]
    return {"schema": SCHEMA, "panel_sha256": panel_id,
            "left": a, "right": b, "left_minus_right_truth_score": td,
            "left_minus_right_panel_score": pd, "relation": relation(td,pd),
            "interpretation": "Single-abundant-truth local alignment compared with best fixed-panel local alignment. Neither metric independently proves whole-genome phase."}


def read_max(path):
    # An authentic successful covered consensus may contain no called MAX
    # sequence (score zero). Missing/malformed schema is not that observation.
    with Path(path).open(newline="") as stream:
        rows = csv.DictReader(stream)
        if not rows.fieldnames or not {"sequence", "consensus-percent-cutoff"} <= set(rows.fieldnames):
            raise ValueError("invalid final consensus schema")
        return [r["sequence"].upper() for r in rows
                if r.get("consensus-percent-cutoff") == "MAX" and r.get("sequence")]


def authenticated(paths, expected, panel, *, expected_panel, score_cache=None):
    keys=("left_consensus","right_consensus","manifest","truth")
    if set(paths)!=set(keys) or set(expected)!=set(keys):
        raise ValueError("four exact input pins required")
    paths={key:Path(path) for key,path in paths.items()}
    def check():
        for key,path in paths.items():
            if path.is_symlink() or not path.is_file() or digest(path)!=expected[key]:
                raise ValueError("input hash differs: "+key)
    check()
    if panel_sha256(panel)!=expected_panel:
        raise ValueError("reference panel drift")
    manifest=json.loads(paths["manifest"].read_bytes())
    if (manifest.get("truth_is_evaluation_only") is not True
            or manifest.get("sha256",{}).get("hidden-truth/haplotypes.fasta")!=expected["truth"]):
        raise ValueError("manifest does not attest known truth")
    result=compare(read_max(paths["left_consensus"]),
                   read_max(paths["right_consensus"]),
                   manifest,paths["truth"],panel,score_cache=score_cache)
    check()
    return dict(result,input_sha256=expected)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    keys=("left_consensus","right_consensus","manifest","truth")
    for key in keys:
        parser.add_argument("--"+key.replace("_","-"),type=Path,required=True)
        parser.add_argument("--"+key.replace("_","-")+"-sha256",required=True)
    parser.add_argument("--projects",type=Path,required=True)
    parser.add_argument("--hxb2",type=Path,required=True)
    parser.add_argument("--panel-sha256",required=True)
    parser.add_argument("--out",type=Path,required=True)
    a=parser.parse_args()
    panel=physical_panel(a.projects,a.hxb2,a.panel_sha256)
    result=authenticated({k:getattr(a,k) for k in keys},
                         {k:getattr(a,k+"_sha256") for k in keys},
                         panel,expected_panel=a.panel_sha256)
    with a.out.open("x") as stream:
        json.dump(result,stream,indent=2,sort_keys=True)
        stream.write("\n")


if __name__=="__main__":
    main()
