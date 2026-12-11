"""Derived mixture scores, separate from immutable MAX receipts.

Only exact input/image/output-bound sources are admitted. The existing
signed report and independently verified uncovered registries authorize
the base readback; the version collector supplies verified version arms.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from benchmarks import mixture_alignment as m
from benchmarks.compressed_tables import TableError, logical_digest
from benchmarks.expanded.p1_full464_controller import DEFAULT_DATA, PINS, input_fingerprint
from . import run_storage
from .current_exact import key, TOOLS
from .version_publication import digest, encode, pinned

ROOT = Path("/workspace/micall-frozen-seven-20261117/phase-synthetic464")
PX = Path("/workspace/ivanka-exploratory-ten-20261121")
SCHEMA = "ivanka.assembler-bench.mixture-scores.v1"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def manifest_for(entry):
    data = Path(DEFAULT_DATA)/entry["id"]
    manifest = json.loads((data/"manifest.json").read_bytes())
    require(manifest["sha256"] == entry["sha256"], "manifest drift")
    return data, manifest


def base_key(alias, tool, image, covered):
    return ":".join((alias, tool, image, covered))


def sealed_pins(folder, receipt_digest, covered):
    p = folder/"terminal_evidence.json"
    if not p.is_file():
        return {}
    require(not p.is_symlink() and (folder/"terminal_evidence.json.sha256").read_text().strip()==digest(p.read_bytes()),
            "terminal seal differs")
    seal = json.loads(p.read_bytes())
    if seal.get("source_hashes",{}).get("receipt") != receipt_digest:
        return {}
    outputs = seal["metrics"]["outputs"]
    require(outputs["conseq.csv"]["sha256"]==covered,"terminal consensus differs")
    return outputs


def work(job):
    k, binding, folder, data, manifest, pins, *cached = job
    try:
        if cached:
            prev,=cached
            for name, field in (("nuc.csv","nuc_sha256"),("insertions.csv","insertions_sha256")):
                require(logical_digest(folder/name)[0]==prev[field],"cached mixture table drift: "+name)
            return k,prev,None
        truth = data/manifest["hidden_truth_file"]
        result = m.evaluate(folder, manifest, truth, **pins)
        return k, {**binding, **result}, None
    except (OSError, ValueError, KeyError, TypeError, TableError) as exc:
        return k, None, type(exc).__name__+": "+str(exc)[:160]


def legacy_raw_folder(site, source):
    """Use the exact archived pilot, not a same-alias replacement run."""
    from . import uncovered_legacy_pilots as legacy
    evidence=json.loads((Path(site)/"data/assembler-evidence.json").read_bytes())
    item, = [a for a in evidence["assemblers"] if a["id"] == source["tool"]]
    case, = [c for c in item["cases"] if c["canonical_alias"] == source["alias"]]
    archived, folder, _, _ = legacy.inspect(PX, item, case)
    require(archived == {k:v for k,v in source.items() if k != "reads"},
            "legacy raw source differs")
    return folder


def base_jobs(site, core, extended, *, families=None, raw=False):
    families=m.RELATED if families is None and not raw else families
    cohort = pinned(Path(DEFAULT_DATA)/"cohort.json", PINS["cohort.json"])
    roster = sorted(cohort["cases"],key=lambda c:c["id"])
    run = next(r for r in run_storage.read(site)["runs"] if r["cohort"]=="synthetic")
    for row in run["samples"]:
        if families is not None and row.get("family") not in families:
            continue
        alias=row["alias"]
        entry=roster[int(alias[1:])-1]
        data,manifest=manifest_for(entry)
        if raw:
            from benchmarks.expanded.score import reference_truths
            from benchmarks.raw_multitruth_alignment import FAMILIES
            expected=2 if manifest.get("family") in FAMILIES else 1
            require(len(reference_truths(manifest,data/manifest["hidden_truth_file"]))==expected,"raw roster differs")
        else:
            require(m.related(manifest,data/manifest["hidden_truth_file"]),"related roster differs")
        fp=input_fingerprint(entry["sha256"])
        reads={mate:entry["sha256"]["reads/"+mate+".fastq.gz"] for mate in ("R1","R2")}
        for tool in run["tools"]:
            if raw and tool=="micall-remap":
                continue
            ds=row.get("diagnostics",{}).get(tool,{})
            old=ds.get("covered_alignment_score")
            if old is None or tool in row.get("failures",[]):
                continue
            try:
                raw_binding={}
                if tool in TOOLS:
                    ev=row["unmapped_to_covered_evidence"][tool]
                    image,covered=ev["image_sha256"],ev["conseq_sha256"]
                    require(image==run["micall_fork_provenance"]["images"][tool]["image_sha256"] and ev["input_sha256"]==fp,"core source differs")
                    folder=ROOT/entry["id"]/tool
                    reg=core.get(key("synthetic",entry["id"],tool))
                    nuc_pin=ev["nuc_sha256"]; insertion_pin=None
                    if reg is not None:
                        require(reg["source"]=={"image_sha256":image,"read_sha256":[reads["R1"],reads["R2"]],"conseq_sha256":covered},"core registry source differs")
                else:
                    ev=row["measurement_evidence"][tool]
                    image,covered=ev["image_sha256"],ev["output_sha256"]
                    reg=extended.get("synthetic:"+alias+":"+tool)
                    if reg is None:
                        raise ValueError("no verified extended registry entry")
                    source=reg["source"]
                    require(source["image_sha256"]==image and source["covered_sha256"]==covered and source["reads"]==reads,"extended source differs")
                    if raw and "legacy_pilot" in source:
                        folder=legacy_raw_folder(site,source)
                    elif tool=="micall-remap":
                        receipt=PX/"remap/receipts"/(alias+".json")
                        r=pinned(receipt,source["receipt_file_sha256"])
                        folder=Path(r["outputs"]["final_max_path_retained"]).parent
                        require(folder.is_relative_to(PX/"remap/attempts") and folder.resolve()==folder,"remap path differs")
                    else:
                        receipt=PX/"receipts"/(tool+"-synthetic-PX-"+alias+".json")
                        pinned(receipt,source["receipt_file_sha256"])
                        folder=PX/"outputs"/(tool+"-PX-"+alias)
                    if raw and "legacy_pilot" in source:
                        # Historical pilots have no execution-pinned raw
                        # seal; the exact archived receipt binds the final.
                        raw_binding={}
                        outputs={}
                    else:
                        raw_binding={"receipt_sha256":source["receipt_file_sha256"]}
                        if tool != "micall-remap":
                            raw_binding["indexed_source"] = source
                        outputs=sealed_pins(folder,source["receipt_file_sha256"],covered)
                    nuc_pin=outputs.get("nuc.csv",{}).get("sha256")
                    insertion_pin=outputs.get("insertions.csv",{}).get("sha256")
                uncovered=None
                if reg:
                    require(reg["rescore"]["covered"]["score"]==old and reg["rescore"]["covered"]["output_sha256"]==covered,"covered score differs")
                    uncovered=reg["rescore"]["uncovered"]["output_sha256"]
                    require(reg["rescore"]["uncovered"]["score"]==row["score"][tool],"uncovered score differs")
                binding={"alias":alias,"tool":tool,"image_sha256":image,"input_sha256":fp,"covered_sha256":covered}
                pins=(raw_binding if raw else dict(covered_pin=covered,uncovered_pin=uncovered,nuc_pin=nuc_pin,insertion_pin=insertion_pin))
                yield base_key(alias,tool,image,covered), binding,folder,data,manifest,pins
            except (OSError,ValueError,KeyError,TypeError,TableError) as exc:
                print("MIXTURE_SOURCE_UNAVAILABLE",alias,tool,str(exc)[:140],flush=True)


def matches_archive_snapshot(snapshot, public_cases):
    """Public correction history is appended, never part of source receipts."""
    stripped=[{k:v for k,v in row.items() if k!="previous_publication"}
              for row in public_cases]
    return snapshot==stripped


def archive_jobs(site, *, families=None, raw=False):
    """Read old PX versions from exact immutable measured-case/index pins."""
    from benchmarks.uncovered_consensus import _table
    families=m.RELATED if families is None and not raw else families
    cohort=pinned(Path(DEFAULT_DATA)/"cohort.json",PINS["cohort.json"])
    roster=sorted(cohort["cases"],key=lambda c:c["id"])
    evidence=json.loads((Path(site)/"data/assembler-evidence.json").read_bytes())
    for assembler in evidence["assemblers"]:
        tool=assembler["id"]
        for version in assembler.get("previous_versions",[]):
            image=version["image_sha256"]
            archive=PX/"versions"/tool/image
            cases=[c for c in version.get("cases",[]) if c["cohort"]=="synthetic" and c["outcome"]=="success"
                   and (families is None or roster[int(c["canonical_alias"][1:])-1]["id"].rsplit("-s",1)[0] in families)]
            if not cases:
                continue
            try:
                snapshot=pinned(archive/"measured-cases.json",version["measured_cases_sha256"])
                require(matches_archive_snapshot(snapshot,version["cases"]) if raw else snapshot==version["cases"],
                        "historical case snapshot differs")
                index=pinned(archive/"receipts/index.json",version["archive_index_sha256"])["entries"]
            except (OSError,ValueError,KeyError,TypeError) as exc:
                print("MIXTURE_ARCHIVE_UNAVAILABLE",tool,image,str(exc)[:100],flush=True)
                continue
            for case in cases:
                alias=case["canonical_alias"]
                entry=roster[int(alias[1:])-1]
                data,manifest=manifest_for(entry)
                fp=input_fingerprint(entry["sha256"])
                reads={mate:entry["sha256"]["reads/"+mate+".fastq.gz"] for mate in ("R1","R2")}
                try:
                    covered=case["output_sha256"]
                    name=tool+"-synthetic-PX-"+alias
                    receipt=pinned(archive/"receipts"/(name+".json"),index[name])
                    require(receipt["image_sha256"]==image and receipt["input_sha256"]==reads==case["input_sha256"]
                            and receipt["output_sha256"]==covered and receipt["outcome"]=="success"
                            and receipt["tool_id"]==tool and receipt["source_commit"]==version["source_commit"],"historical receipt binding differs")
                    folder=archive/"outputs"/(tool+"-PX-"+alias)
                    outputs=sealed_pins(folder,index[name],covered)
                    _,uncovered,_=_table(folder,"conseq_all.csv")
                    require(outputs.get("conseq_all.csv",{}).get("sha256",uncovered)==uncovered,
                            "historical uncovered pin differs")
                    binding={"alias":alias,"tool":tool,"image_sha256":image,"input_sha256":fp,"covered_sha256":covered}
                    pins=({"receipt_sha256":index[name]} if raw else dict(
                        covered_pin=covered,uncovered_pin=uncovered,nuc_pin=outputs.get("nuc.csv",{}).get("sha256"),
                        insertion_pin=outputs.get("insertions.csv",{}).get("sha256")))
                    yield base_key(alias,tool,image,covered),binding,folder,data,manifest,pins
                except (OSError,ValueError,KeyError,TypeError,TableError) as exc:
                    print("MIXTURE_ARCHIVE_UNAVAILABLE",tool,alias,str(exc)[:100],flush=True)


def collect_base(site, core_path, core_pin, ext_path, ext_pin, out, workers):
    core=pinned(core_path,core_pin)["entries"]
    extended=pinned(ext_path,ext_pin)["entries"]
    jobs=[*base_jobs(site,core,extended),*archive_jobs(site)]
    print("MIXTURE_BASE_JOBS",len(jobs),flush=True)
    entries={}; failures={}
    prior=json.loads(out.read_bytes()) if out.is_file() else None
    if prior is not None:
        require(prior["schema"]==SCHEMA and prior["revision"]==m.REVISION,"prior mixture schema differs")
        todo=[]
        for job in jobs:
            k,binding,folder,data,manifest,pins=job
            prev=prior["base"].get(k)
            if (prev is not None and all(prev.get(a)==b for a,b in binding.items())
                    and prev["truth_sha256"]==manifest["sha256"][manifest["hidden_truth_file"]]
                    and (prev.get("uncovered") or {}).get("output_sha256")==pins["uncovered_pin"]
                    and (pins["nuc_pin"] is None or prev["nuc_sha256"]==pins["nuc_pin"])
                    and (pins["insertion_pin"] is None or prev["insertions_sha256"]==pins["insertion_pin"])):
                # Re-hash retained bytes, including unsealed historical siblings.
                # No cache can silently bless changed table content.
                todo.append((*job,prev))
            else:
                todo.append(job)
        jobs=todo
        print("MIXTURE_BASE_RECHECK",sum(len(j)==7 for j in jobs),flush=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for k,result,error in pool.map(work,jobs,chunksize=1):
            if error:
                failures[k]=error
            else:
                entries[k]=result
    run_storage.atomic_write(out,encode({"schema":SCHEMA,"revision":m.REVISION,"base":entries,"versions":{}}))
    print("MIXTURE_BASE_COMPLETE",len(entries),len(failures),Counter(failures.values()),flush=True)


def version_score(registry, v, case, folder, data, rescore, *, covered_pin=None, table_pins=None):
    if case.get("family") not in m.RELATED or case["outcome"]!="success":
        return
    k=case["evidence_sha256"]
    target=Path(registry)/"mixture"/(k+".json")
    target.parent.mkdir(exist_ok=True)
    binding={"tool":v["tool"],"identity":v["identity"],"alias":case["canonical_alias"],"input_sha256":case["input_sha256"],"evidence_sha256":k}
    manifest=json.loads((data/"manifest.json").read_bytes())
    try:
        covered_pin=(rescore["covered"]["output_sha256"] if rescore is not None else covered_pin)
        uncovered_pin=rescore["uncovered"]["output_sha256"] if rescore is not None else None
        require(covered_pin is not None,"covered source pin unavailable")
        table_pins=table_pins or {}
        prior=None
        if target.is_file():
            prior=json.loads(target.read_bytes())
            require(all(prior.get(a)==b for a,b in binding.items())
                    and prior["revision"]==m.REVISION
                    and prior["covered"]["output_sha256"]==covered_pin
                    and (prior["uncovered"] is None or uncovered_pin is None
                         or prior["uncovered"]["output_sha256"]==uncovered_pin)
                    and prior["truth_sha256"]==manifest["sha256"][manifest["hidden_truth_file"]],
                    "cached mixture binding differs")
            for name, field in (("nuc.csv","nuc_sha256"),("insertions.csv","insertions_sha256")):
                pin=table_pins.get(name)
                require(pin is None or pin==prior[field],"sealed mixture table binding differs")
                require(logical_digest(folder/name)[0]==prior[field],"cached mixture table drift: "+name)
            if prior["uncovered"] is not None or uncovered_pin is None:
                return
        result=m.evaluate(folder,manifest,data/manifest["hidden_truth_file"],
                          covered_pin=covered_pin,uncovered_pin=uncovered_pin,
                          nuc_pin=table_pins.get("nuc.csv"),insertion_pin=table_pins.get("insertions.csv"))
        value={**binding,**result}
        if prior is not None:
            # Do not retrospectively relabel old sibling snapshots as sealed.
            for field in ("nuc_provenance","insertion_provenance"):
                value[field]=prior[field]
            value=merge_measurement(prior,value)
        if target.exists():
            value=merge_measurement(json.loads(target.read_bytes()),value)
        run_storage.atomic_write(target,encode(value))
    except (OSError,ValueError,KeyError,TypeError,TableError) as exc:
        print("MIXTURE_VERSION_UNAVAILABLE",k,str(exc)[:120],flush=True)


def merge_measurement(before, after):
    # A previously unavailable uncovered stage may later be verified; no
    # existing numerical value or source bytes may change under a revision.
    if before is None or before==after:
        return after
    if before.get("uncovered") is None and after.get("uncovered") is not None:
        if {**after,"uncovered":None}==before:
            return after
    raise ValueError("immutable mixture evidence changed")


def apply(site, registry, base_path, *, canonical=True):
    path=Path(site)/"data/assembler-evidence.json"
    evidence=json.loads(path.read_bytes())
    prior=evidence.get("mixture_alignment",{"schema":SCHEMA,"revision":m.REVISION,"base":{},"versions":{}})
    require(prior["revision"]==m.REVISION,"mixture revision differs")
    if base_path.is_file():
        doc=json.loads(base_path.read_bytes())
        require(doc["schema"]==SCHEMA and doc["revision"]==m.REVISION,"invalid mixture registry")
        for k,value in doc["base"].items():
            prior["base"][k]=merge_measurement(prior["base"].get(k),value)
    for v in evidence.get("image_versions",[]):
        for c in v["cases"]:
            k=c["evidence_sha256"]
            p=Path(registry)/"mixture"/(k+".json")
            if p.is_file():
                value=json.loads(p.read_bytes())
                require(value["revision"]==m.REVISION and value["evidence_sha256"]==k and value["tool"]==v["tool"]
                        and value["identity"]==v["identity"] and value["input_sha256"]==c["input_sha256"]
                        and value["alias"]==c["canonical_alias"],"version mixture binding differs")
                prior["versions"][k]=merge_measurement(prior["versions"].get(k),value)
    # Derived views are regenerated from the final transaction's exact
    # receipt roster. Never preserve a stale certificate through a join.
    prior.pop("canonical",None)
    validate(prior)
    evidence["mixture_alignment"]=prior
    if canonical:
        from .mixture_canonical import build
        identities=json.loads((Path(site)/"data/container-image-ids.json").read_bytes())["identities"]
        prior["canonical"]=build(run_storage.read(site),evidence,identities)
    run_storage.atomic_write(path,encode(evidence))
    print("MIXTURE_REGISTRY_READY",len(prior["base"]),len(prior["versions"]),
          {name:len(v["rows"]) for name,v in prior.get("canonical",{}).get("views",{}).items()},flush=True)


def validate(doc):
    require(doc["schema"]==SCHEMA and doc["revision"]==m.REVISION,"unknown mixture schema")
    from .public_view import assert_clean_object
    from .public_vocabulary import contains_private_identifier
    assert_clean_object(doc)
    require(not contains_private_identifier(doc),"private data in mixture registry")
    from .version_publication import HEX, ALIAS, TOOL
    for k,value in doc["base"].items():
        require(ALIAS.fullmatch(value["alias"]) and TOOL.fullmatch(value["tool"])
                and HEX.fullmatch(value["image_sha256"]) and HEX.fullmatch(value["input_sha256"])
                and HEX.fullmatch(value["covered_sha256"])
                and k==base_key(value["alias"],value["tool"],value["image_sha256"],value["covered_sha256"])
                and value["covered"]["output_sha256"]==value["covered_sha256"],"invalid base mixture binding")
    for k,value in doc["versions"].items():
        require(HEX.fullmatch(k) and value["evidence_sha256"]==k and HEX.fullmatch(value["identity"])
                and HEX.fullmatch(value["input_sha256"]) and ALIAS.fullmatch(value["alias"])
                and TOOL.fullmatch(value["tool"]),"invalid version mixture binding")
    for value in [*doc["base"].values(),*doc["versions"].values()]:
        require(value["revision"]==m.REVISION and all(HEX.fullmatch(value[k])
                for k in ("truth_sha256","nuc_sha256","insertions_sha256"))
                and value["coordinate_sha256"]==m.HXB2_SHA,"wrong mixture result revision")
        for stage in ("covered","uncovered"):
            if value[stage] is not None:
                require(0<=value[stage]["score"]<=10000,"invalid mixture score")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--site",type=Path,required=True)
    p.add_argument("--core",type=Path,required=True)
    p.add_argument("--core-pin",required=True)
    p.add_argument("--extended",type=Path,required=True)
    p.add_argument("--extended-pin",required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--workers",type=int,default=3)
    a=p.parse_args()
    collect_base(a.site,a.core,a.core_pin,a.extended,a.extended_pin,a.out,a.workers)
