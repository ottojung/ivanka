"""Read-only audit of original-seven and receipt-indexed PX admission witnesses."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from .p1_admission import METHOD, SCHEMA, ROSTER, assess, digest
from .p1_full464_controller import PINS, input_fingerprint
from benchmarks.expanded.score import read_fasta
from benchmarks.assembler_bench import px_cohort_ingest as ingest

TRUTH = "hidden-truth/haplotypes.fasta"


def load(path):
    return json.loads(path.read_bytes())


def sha(path):
    if path.is_symlink():
        raise ValueError("symlinked evidence")
    return digest(path.read_bytes())


def score_case(job):
    case, entry, truth, arms = job
    panel = [{"length": len(t), "truth_sha256": digest(t.encode())}
             for t in read_fasta(truth)]
    if sha(truth) != entry[TRUTH]:
        raise ValueError("truth digest differs")
    witnesses, rejected, tested = {}, {}, []
    # One witnessed assembler is sufficient. Prefer original tools; do not
    # require every PX attempt to finish before testing current evidence.
    for tool, folder, image, output, receipt, receipt_sha in arms:
        try:
            if sha(receipt) != receipt_sha:
                raise ValueError("receipt changed")
            result = assess(folder, truth, expected_output=output,
                            expected_truth=entry[TRUTH])
            if result["truth_panel"] != panel:
                raise ValueError("truth panel differs")
            tested.append(tool)
            if result["pass"]:
                witnesses[tool] = {"image_sha256": image, "output_sha256": output,
                                   "receipt_sha256": receipt_sha, "truths":result["truths"]}
                break
        except (ValueError, OSError, KeyError, TypeError) as exc:
            rejected[tool] = type(exc).__name__ + ":" + str(exc)[:150]
    return case, {"input_sha256":input_fingerprint(entry),
                  "truth_file_sha256":entry[TRUTH], "truth_panel":panel,
                  "witnesses":witnesses, "tested":tested, "unavailable":rejected}


def jobs(data, frozen, px, evidence):
    cohort = data / "cohort.json"
    if sha(cohort) != PINS["cohort.json"] or sha(frozen) != PINS["phase-synthetic464/results.jsonl"]:
        raise ValueError("original cohort or result ledger differs from pins")
    cases = sorted(load(cohort)["cases"],key=lambda row:row["id"])
    matrix = {r["id"]:r for line in frozen.read_text().splitlines() if line.strip()
              for r in (json.loads(line),)}
    if len(cases) != 464 or set(matrix) != {r["id"] for r in cases}:
        raise ValueError("original synthetic roster differs")
    px_by_case = {}
    if px:
        assemblers = {r["id"]:r for r in load(evidence)["assemblers"]}
        bindings = ingest._SyntheticBindings()
        index = ingest._read_index(px)
        for name, receipt_sha in index["entries"].items():
            receipt = px / "receipts" / (name + ".json")
            r = load(receipt)
            tool = r["tool_id"]
            if r["cohort"] != "synthetic" or tool not in ROSTER or r["outcome"] != "success":
                continue
            if sha(receipt) != receipt_sha or tool not in assemblers:
                continue
            try:
                attested = ingest._case(px,name,r,assemblers[tool],None,
                                        synthetic_bindings=bindings)
                if attested is None:
                    continue
                alias = attested["canonical_alias"]
                folder = px / "outputs" / (tool + "-" + r["alias"])
                if folder.resolve() != folder:
                    raise ValueError("PX output path differs")
                px_by_case.setdefault(alias,[]).append((tool,folder,r["image_sha256"],
                                                        r["output_sha256"],receipt,receipt_sha))
            except (ValueError, OSError, KeyError, TypeError):
                # Incompatible or changing receipts cannot witness admission.
                continue
        bindings.verify_unchanged()
    for i, case in enumerate(cases,1):
        name, hashes = case["id"],case["sha256"]
        row = matrix[name]
        manifest = load(data / name / "manifest.json")
        if (row["input_sha256"] != input_fingerprint(hashes) or
                row["truth_validation"]["cohort_sha256"] != PINS["cohort.json"] or
                manifest["sha256"] != hashes or manifest["hidden_truth_file"] != TRUTH):
            raise ValueError("original case identity differs")
        arms = []
        for tool, a in sorted(row["results"].items(), key=lambda item: -item[1].get("score",0)
                             if isinstance(item[1].get("score"),(float,int)) else 1):
            if a["status"] != "success" or tool not in ROSTER:
                continue
            folder = frozen.parent / name / tool
            receipt = folder / "execution.json"
            try:
                raw = load(receipt)
                if any(raw.get(k) != a.get(k) for k in
                       ("status","sha256","score","score_origin","final_dominant","per_truth")):
                    raise ValueError("execution receipt differs from pinned ledger")
                output = a["final_dominant"]["conseq_csv_sha256"]
                arms.append((tool,folder,a["sha256"],output,receipt,sha(receipt)))
            except (ValueError, OSError, KeyError, TypeError):
                continue
        arms.extend(px_by_case.get(f"H{i:03d}",[]))
        yield name, hashes, data / name / TRUTH, arms


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data",type=Path,required=True)
    p.add_argument("--frozen",type=Path,required=True)
    p.add_argument("--px",type=Path)
    p.add_argument("--evidence",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--workers",type=int,default=1)
    a=p.parse_args()
    if bool(a.px)!=bool(a.evidence) or not 1<=a.workers<=4:
        p.error("provide paired PX paths and 1-4 workers")
    tasks=list(jobs(a.data,a.frozen,a.px,a.evidence))
    cases={}
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for case, result in pool.map(score_case,tasks):
            cases[case]=result
            if len(cases)%25==0:
                print("audited",len(cases),"witnessed",
                      sum(bool(r["witnesses"]) for r in cases.values()),flush=True)
    doc={"schema":SCHEMA,"method":METHOD,"cohort_sha256":PINS["cohort.json"],
         "original_matrix_sha256":PINS["phase-synthetic464/results.jsonl"],"cases":cases}
    with a.out.open("x") as f:
        json.dump(doc,f,sort_keys=True,indent=2)
        f.write("\n")
    print("audited",len(cases),"witnessed",sum(bool(r["witnesses"]) for r in cases.values()),flush=True)


if __name__=="__main__":
    main()
