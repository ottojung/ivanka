"""Score a realistic-cohort run made with the blind runner (all seven arms).

`benchmarks.blind.hidden_run` numbers the sample folders of a SAMPLES folder
in name order and keeps each arm's counted outcome in RUN/<index>/<arm>/
case.json, with that grant's MiCall outputs in RUN/<index>/<arm>/grant-<n>/.
This maps each index back to its realistic case (the folder names are the
case ids, and the truth stays in COHORT/<case>/hidden-truth), then scores the
counted grant's final MAX consensus against every truth the way
`benchmarks.realistic.score` does: a truth is reconstructed at fraction
>= 0.9 and identity >= 0.5, a case when every truth at frequency >= 0.15 is.

Where no arm's MiCall consensus reconstructs the case (frozen MiCall makes no
consensus for most cases at 30x or less, and at 100x and 300x its consensus
often covers too little for every arm alike), every arm is scored the same
way on its own output instead: the contigs MiCall's de novo step kept in
unstitched_contigs.csv. So a case is called too hard only when no rival
rebuilds it from its own contigs either. Each record says which it used in
"basis": "consensus", "contigs", or "not_measurable" when no arm has a
consensus or a contig (frozen MiCall's merge-mates step fails on 2x301
reads before any assembler runs); a not-measurable case is not too hard,
it is not measured.

A case counts for the comparison only when some rival reconstructs it
(Intent 024); a case no arm has finished yet is left out.

    python -m benchmarks.realistic.score_hidden COHORT SAMPLES RUN [SAMPLES RUN ...] > scores.jsonl
"""
import csv
import json
import sys
from pathlib import Path

from benchmarks.realistic.score import FRACTION, IDENTITY, MINIMUM_FREQUENCY, _aligner, consensus, match, truths

ARMS = ("ivanka", "iva", "abyss", "haploflow", "megahit", "spades", "velvet")


def cases(samples, run):
    """(case id, RUN/<index>) in hidden_run's numbering."""
    folders = sorted(p for p in Path(samples).iterdir() if p.is_dir())
    return [(folder.name, Path(run) / f"{index:04d}") for index, folder in enumerate(folders)]


def contigs(table):
    """The assembler's own contigs, as MiCall's de novo step kept them."""
    with open(table, newline="") as handle:
        return [r["contig"].upper() for r in csv.DictReader(handle) if r.get("contig")]


def outputs(arm_dir):
    """(outcome record, MAX consensus sequences, own contigs), or None if unfinished."""
    path = arm_dir / "case.json"
    if not path.is_file():
        return None
    outcome = json.loads(path.read_text())
    grant = outcome.get("counted_grant")
    folder = arm_dir / f"grant-{grant}" if grant else None
    table = folder / "conseq.csv" if folder else None
    own = folder / "unstitched_contigs.csv" if folder else None
    return (outcome,
            consensus(table) if table is not None and table.is_file() else [],
            contigs(own) if own is not None and own.is_file() else [])


def arm_record(aligner, case, outcome, seqs):
    record = {"outcome": outcome.get("outcome"), "score": outcome.get("score"),
              "grants": len(outcome.get("grants") or [])}
    per_truth = []
    for frequency, truth in truths(case):
        fraction, identity = max((match(aligner, truth, s) for s in seqs), default=(0.0, 0.0))
        per_truth.append({"frequency": frequency, "fraction": round(fraction, 4),
                          "identity": round(identity, 4)})
    record.update(truths=per_truth, sequence_count=len(seqs),
                  reconstructed=bool(seqs) and all(
                      t["fraction"] >= FRACTION and t["identity"] >= IDENTITY
                      for t in per_truth if t["frequency"] >= MINIMUM_FREQUENCY))
    return record


def score(cohort, pairs, aligner=None):
    aligner = aligner or _aligner()
    for samples, run in pairs:
        for name, sample_dir in cases(samples, run):
            case = Path(cohort) / name
            found = {arm: outputs(sample_dir / arm) for arm in ARMS}
            if any(f is None for f in found.values()):
                continue  # not finished by every arm yet
            arms = {arm: arm_record(aligner, case, f[0], f[1]) for arm, f in found.items()}
            basis = "consensus"
            if not any(record["reconstructed"] for record in arms.values()):
                if any(f[2] for f in found.values()):
                    basis = "contigs"
                    arms = {arm: arm_record(aligner, case, f[0], f[2]) for arm, f in found.items()}
                elif not any(f[1] for f in found.values()):
                    basis = "not_measurable"
            rivals = [arm for arm in ARMS if arm != "ivanka" and arms[arm]["reconstructed"]]
            yield {"case": name, "basis": basis, "counted": bool(rivals),
                   "rivals_reconstructing": rivals, "arms": arms}


def main(argv):
    if len(argv) < 4 or len(argv) % 2:
        raise SystemExit(__doc__)
    pairs = list(zip(argv[2::2], argv[3::2]))
    for record in score(argv[1], pairs):
        print(json.dumps(record, sort_keys=True), flush=True)


if __name__ == "__main__":
    main(sys.argv)
