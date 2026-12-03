"""Read-only audit of original-seven and source-attested PX admission witnesses."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from .p1_admission import AdmissionRegistry, METHOD, SCHEMA, ROSTER, assess, digest
from .p1_full464_controller import PINS, input_fingerprint
from benchmarks.expanded.score import read_fasta
from benchmarks.assembler_bench import px_cohort_ingest as ingest
from benchmarks.assembler_bench import uncovered_legacy_pilots as legacy

TRUTH = "hidden-truth/haplotypes.fasta"


def load(path):
    return json.loads(path.read_bytes())


def sha(path):
    if path.is_symlink():
        raise ValueError("symlinked evidence")
    return digest(path.read_bytes())


def score_case(job):
    case, entry, truth, arms, unavailable = job
    panel = [{"length": len(t), "truth_sha256": digest(t.encode())}
             for t in read_fasta(truth)]
    if sha(truth) != entry[TRUTH]:
        raise ValueError("truth digest differs")
    witnesses, rejected, tested = {}, dict(unavailable), []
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


def legacy_arm(px, data, spec, item, case):
    """Recover only the fixed archive chain; rebind both actual input mates."""
    source, folder, receipt, arm = legacy.inspect(px, item, case)
    paths = [data / spec["id"] / "reads" / (mate+".fastq.gz") for mate in ("R1","R2")]
    expected = {mate:spec["sha256"]["reads/"+mate+".fastq.gz"] for mate in ("R1","R2")}
    source["reads"] = legacy.bind_reads(source, arm, paths, expected)
    tool, alias = item["id"], case["canonical_alias"]
    if (tool, alias) == ("unicycler","H192"):
        legacy.verify_trimmed_input(folder, paths, source)
    else:
        for field in ("read_sha256","input_sha256"):
            legacy.require(case.get(field) is None or case[field] == source["reads"],
                           "legacy public read pair differs")
    return (tool, folder, source["image_sha256"], source["covered_sha256"],
            receipt, source["receipt_file_sha256"])


def jobs(data, frozen, px, evidence):
    cohort = data / "cohort.json"
    if sha(cohort) != PINS["cohort.json"] or sha(frozen) != PINS["phase-synthetic464/results.jsonl"]:
        raise ValueError("original cohort or result ledger differs from pins")
    cases = sorted(load(cohort)["cases"],key=lambda row:row["id"])
    matrix = {r["id"]:r for line in frozen.read_text().splitlines() if line.strip()
              for r in (json.loads(line),)}
    if len(cases) != 464 or set(matrix) != {r["id"] for r in cases}:
        raise ValueError("original synthetic roster differs")
    px_by_case, unavailable_by_case = {}, {}
    spec_by_alias = {f"H{i:03d}": r for i,r in enumerate(cases,1)}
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
            alias = r["alias"].removeprefix("PX-")
            if alias not in spec_by_alias:
                continue
            try:
                if sha(receipt) != receipt_sha or tool not in assemblers:
                    raise ValueError("PX receipt or assembler identity differs")
                attested = ingest._case(px,name,r,assemblers[tool],None,
                                        synthetic_bindings=bindings)
                if attested is None:
                    raise ValueError("PX post-hoc evidence unavailable")
                alias = attested["canonical_alias"]
                folder = px / "outputs" / (tool + "-" + r["alias"])
                if folder.resolve() != folder:
                    raise ValueError("PX output path differs")
                px_by_case.setdefault(alias,[]).append((tool,folder,r["image_sha256"],
                                                        r["output_sha256"],receipt,receipt_sha))
            except (ValueError, OSError, KeyError, TypeError) as exc:
                unavailable_by_case.setdefault(alias,{})[tool] = type(exc).__name__ + ":" + str(exc)[:150]
        bindings.verify_unchanged()
        for (tool, alias), _ in legacy.PILOTS.items():
            if alias not in spec_by_alias or tool not in ROSTER:
                continue
            if any(a[0] == tool for a in px_by_case.get(alias, [])):
                continue
            try:
                item = assemblers[tool]
                matches = [r for r in item.get("cases",[]) if r.get("canonical_alias") == alias]
                if len(matches) != 1:
                    raise ValueError("legacy case absent or ambiguous")
                a = legacy_arm(px,data,spec_by_alias[alias],item,matches[0])
                px_by_case.setdefault(alias,[]).append(a)
                unavailable_by_case.get(alias,{}).pop(tool,None)
            except (ValueError,OSError,KeyError,TypeError) as exc:
                unavailable_by_case.setdefault(alias,{})[tool] = type(exc).__name__ + ":" + str(exc)[:150]
    for i, case in enumerate(cases,1):
        name, hashes = case["id"],case["sha256"]
        row = matrix[name]
        manifest = load(data / name / "manifest.json")
        if (row["input_sha256"] != input_fingerprint(hashes) or
                row["truth_validation"]["cohort_sha256"] != PINS["cohort.json"] or
                manifest["sha256"] != hashes or manifest["hidden_truth_file"] != TRUTH):
            raise ValueError("original case identity differs")
        arms = []
        unavailable = dict(unavailable_by_case.get(f"H{i:03d}",{}))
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
            except (ValueError, OSError, KeyError, TypeError) as exc:
                unavailable[tool] = type(exc).__name__ + ":" + str(exc)[:150]
        arms.extend(px_by_case.get(f"H{i:03d}",[]))
        yield name, hashes, data / name / TRUTH, arms, unavailable


REPLAY_SCHEMA = "ivanka.p1.admission-source-replay.v1"


def replay_case(job):
    """Rebind every claimed witness to a source-attested execution, not just counts."""
    task, entry = job
    case, hashes, truth, arms, unavailable = task
    if (entry["input_sha256"] != input_fingerprint(hashes)
            or entry["truth_file_sha256"] != hashes[TRUTH]
            or sha(truth) != hashes[TRUTH]):
        raise ValueError("registry input or generating truth differs")
    panel = [{"length":len(t),"truth_sha256":digest(t.encode())}
             for t in read_fasta(truth)]
    if entry["truth_panel"] != panel:
        raise ValueError("registry does not bind the complete generating truth panel")
    verified, rejected = [], {}
    for tool, witness in sorted(entry["witnesses"].items()):
        matches = [a for a in arms if (a[0],a[2],a[3],a[5]) ==
                   (tool,witness["image_sha256"],witness["output_sha256"],witness["receipt_sha256"])]
        if len(matches) != 1:
            rejected[tool] = unavailable.get(tool,"source missing or ambiguous")
            continue
        _, folder, image, output, receipt, pin = matches[0]
        try:
            if sha(receipt) != pin:
                raise ValueError("receipt changed")
            result = assess(folder,truth,expected_output=output,expected_truth=hashes[TRUTH])
            if (not result["pass"] or result["truth_panel"] != panel
                    or result["truths"] != witness["truths"] or sha(receipt) != pin):
                raise ValueError("independent alignment witness differs")
            verified.append({"tool":tool,"image_sha256":image,
                             "output_sha256":output,"receipt_sha256":pin})
        except (ValueError,OSError,KeyError,TypeError) as exc:
            rejected[tool] = type(exc).__name__ + ":" + str(exc)[:150]
    return case, {"verified":verified,"rejected":rejected}


def replay(tasks, registry_path, registry_sha, workers):
    registry = AdmissionRegistry(registry_path,registry_sha)
    if (registry.cohort != PINS["cohort.json"]
            or set(registry.cases) != {t[0] for t in tasks}
            or len(tasks) != len(registry.cases)):
        raise ValueError("replay registry cohort/roster differs")
    doc = load(registry_path)
    if sha(registry_path) != registry_sha or doc["original_matrix_sha256"] != PINS["phase-synthetic464/results.jsonl"]:
        raise ValueError("registry source matrix differs")
    results = {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for case, result in pool.map(replay_case,((t,registry.cases[t[0]]) for t in tasks)):
            results[case] = result
    if sha(registry_path) != registry_sha:
        raise ValueError("registry changed during replay")
    return {"schema":REPLAY_SCHEMA,"method":METHOD,"registry_sha256":registry_sha,
            "cohort_sha256":registry.cohort,"original_matrix_sha256":PINS["phase-synthetic464/results.jsonl"],
            "cases":results,"verified_witnesses":sum(len(r["verified"]) for r in results.values()),
            "rejected_witnesses":sum(len(r["rejected"]) for r in results.values()),
            "all_claimed_witnesses_verified":not any(r["rejected"] for r in results.values()),
            "cohort_adopted":False,"p1_pass":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data",type=Path,required=True)
    p.add_argument("--frozen",type=Path,required=True)
    p.add_argument("--px",type=Path)
    p.add_argument("--evidence",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--workers",type=int,default=1)
    p.add_argument("--replay-registry",nargs=2,metavar=("PATH","SHA256"))
    a=p.parse_args()
    if bool(a.px)!=bool(a.evidence) or not 1<=a.workers<=4:
        p.error("provide paired PX paths and 1-4 workers")
    tasks=list(jobs(a.data,a.frozen,a.px,a.evidence))
    if a.replay_registry:
        path,pin = a.replay_registry
        report = replay(tasks,Path(path),pin,a.workers)
        with a.out.open("x") as f:
            json.dump(report,f,sort_keys=True,indent=2)
            f.write("\n")
        print("P1_ADMISSION_SOURCE_REPLAY",report["verified_witnesses"],
              "rejected",report["rejected_witnesses"],flush=True)
        raise SystemExit(0 if report["all_claimed_witnesses_verified"] else 1)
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
