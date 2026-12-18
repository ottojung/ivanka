"""Immutable raw alignment registry from verified executions and retained outputs."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from benchmarks import raw_multitruth_alignment as raw
from benchmarks.compressed_tables import TableError
from . import run_storage, mixture_publication as old
from .version_publication import encode, pinned, HEX, ALIAS, TOOL

SCHEMA="ivanka.assembler-bench.raw-multitruth-scores.v1"
REVISION="hybrid_raw_multitruth_final_v1"
require=old.require


def store(path,value):
    if path.is_file():
        require(json.loads(path.read_bytes())==value,"immutable raw measurement changed")
    else:
        run_storage.atomic_write(path,encode(value))


def derive(folder,data,manifest,*,covered,source_hashes=None,diagnostic_sha256=None,receipt_sha256=None,
           panel=None,checkpoint_pins=None,diagnostic=False,prefix_image=None,indexed_source=None):
    from benchmarks.uncovered_consensus import _table
    require(_table(folder,"conseq.csv")[1]==covered,"raw arm final binding differs")
    if source_hashes is None and diagnostic_sha256 is None and receipt_sha256 is None:
        # Frozen original seven have their input/image/final binding verified
        # by the base-job reader. No unverified seal can supply stronger pins.
        pins={}
    else:
        pins=raw.terminal_pins(folder,covered=covered,source_hashes=source_hashes,
                               diagnostic_sha256=diagnostic_sha256,receipt_sha256=receipt_sha256,
                               indexed_source=indexed_source)
    for key,value in (checkpoint_pins or {}).items():
        require(pins.get(key,value)==value,"raw checkpoint/terminal pin differs")
        pins[key]=value
    if source_hashes:
        for name in raw.COUNT_LOGS:
            if name in source_hashes:
                pins[name]=source_hashes[name]
    result=(raw.evaluate_physical(folder,panel,pins=pins,prefix_image=prefix_image) if panel is not None else
            raw.evaluate(folder,manifest,data/manifest["hidden_truth_file"],pins=pins,
                         diagnostic=diagnostic,prefix_image=prefix_image))
    raw.validate_result(result)
    # The independent execution receipt retains the private acceptance
    # flag; this public numerical measurement does not expose it.
    result.pop("qualification_claim",None)
    return result


def work(job):
    key,binding,folder,data,manifest,pins=job
    try:
        value=derive(folder,data,manifest,covered=binding["covered_sha256"],diagnostic=True,
                     prefix_image=binding["image_sha256"],**pins)
        return key,{**binding,**value},None
    except (OSError,ValueError,TypeError,KeyError,TableError) as exc:
        return key,None,type(exc).__name__+": "+str(exc)[:120]


def collect_base(site,core_path,core_pin,ext_path,ext_pin,out,workers):
    core=pinned(core_path,core_pin)["entries"]
    extended=pinned(ext_path,ext_pin)["entries"]
    from .raw_physical_jobs import jobs as physical_jobs
    jobs=[*old.base_jobs(site,core,extended,raw=True),
          *old.archive_jobs(site,raw=True),
          *physical_jobs(site,core,extended)]
    prior=json.loads(out.read_bytes()) if out.is_file() else {"schema":SCHEMA,"revision":REVISION,"base":{},"versions":{}}
    validate(prior)
    jobs=[job for job in jobs if job[0] not in prior["base"]]
    failures=Counter();n=0
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for key,value,error in pool.map(work,jobs,chunksize=4):
            if error:
                failures[error]+=1
                # A missing file on disk must not invalidate an earlier
                # immutable signed observation; a conflicting one fails.
                if key in prior["base"] and not error.startswith("FileNotFoundError:"):
                    raise ValueError("raw source drift: "+key+": "+error)
                continue
            require(prior["base"].get(key,value)==value,"base raw measurement drift")
            prior["base"][key]=value;n+=1
    validate(prior)
    run_storage.atomic_write(out,encode(prior))
    print("RAW_BASE_READY",n,len(prior["base"]),dict(failures),flush=True)


def version_score(registry,v,case,folder,data,*,covered,source_hashes=None,diagnostic_sha256=None):
    if case.get("cohort")!="synthetic" or case["outcome"]!="success":
        return
    k=case["evidence_sha256"]
    target=Path(registry)/"raw-multitruth"/(k+".json")
    target.parent.mkdir(exist_ok=True)
    binding={"tool":v["tool"],"identity":v["identity"],"alias":case["canonical_alias"],
             "input_sha256":case["input_sha256"],"evidence_sha256":k,"covered_sha256":covered}
    if target.is_file():
        previous=json.loads(target.read_bytes())
        require(all(previous.get(k)==v for k,v in binding.items()),"existing raw version binding differs")
        raw.validate_result(previous)
        return
    try:
        manifest=json.loads((data/"manifest.json").read_bytes())
        value={**binding,**derive(folder,data,manifest,covered=covered,source_hashes=source_hashes,
                                  diagnostic_sha256=diagnostic_sha256,diagnostic=True,
                                  prefix_image=v.get("container_image_id"))}
        store(target,value)
    except (OSError,ValueError,TypeError,KeyError,TableError) as exc:
        print("RAW_VERSION_UNAVAILABLE",k,str(exc)[:120],flush=True)
        if target.exists() and not isinstance(exc,FileNotFoundError):
            raise


def validate(doc):
    from .public_view import assert_clean_object
    from .public_vocabulary import contains_private_identifier
    require(doc["schema"]==SCHEMA and doc["revision"]==REVISION,"invalid raw registry")
    assert_clean_object(doc)
    require(not contains_private_identifier(doc),"private raw registry content")
    for k,x in doc["base"].items():
        require(k==old.base_key(x["alias"],x["tool"],x["image_sha256"],x["covered_sha256"])
                and HEX.fullmatch(x["image_sha256"]),"raw base identity differs")
    for k,x in doc["versions"].items():
        require(HEX.fullmatch(k) and x["evidence_sha256"]==k and HEX.fullmatch(x["identity"]),"raw version identity differs")
    for x in [*doc["base"].values(),*doc["versions"].values()]:
        require(ALIAS.fullmatch(x["alias"]) and TOOL.fullmatch(x["tool"]) and
                HEX.fullmatch(x["input_sha256"]) and HEX.fullmatch(x["covered_sha256"]),"raw input binding differs")
        raw.validate_result(x)
        if "image_sha256" in x:
            for src in x["raw_sources"].values():
                if "prefix_contract" in src:
                    require(src["prefix_contract"]["image_sha256"]==x["image_sha256"],
                            "raw CSV prefix image differs")
        require(x["alias"].startswith("R")== (x["revision"]==raw.PHYSICAL_REVISION),
                "raw score revision does not match cohort")


def version_entries(evidence,registry):
    """Raw scores for every published attempt that has one.

    A counted later attempt (purged_reruns, counted_attempts) replaces its
    primary case in the work graph, so its raw score is published with the
    primary ones; each entry is bound to its own attempt's pins.
    """
    found={}
    for v in evidence.get("image_versions",[]):
        for c in list(v["cases"])+list(v.get("other_attempts",[])):
            k=c["evidence_sha256"];p=Path(registry)/"raw-multitruth"/(k+".json")
            if not p.is_file():continue
            x=json.loads(p.read_bytes())
            require(x["identity"]==v["identity"] and x["tool"]==v["tool"] and x["alias"]==c["canonical_alias"]
                    and x["input_sha256"]==c["input_sha256"] and x["evidence_sha256"]==k,
                    "raw version binding differs")
            for src in x["raw_sources"].values():
                if "prefix_contract" in src:
                    require(src["prefix_contract"]["image_sha256"]==v["container_image_id"],
                            "raw version CSV prefix image differs")
            require(found.get(k,x)==x,"raw version entry differs between attempts");found[k]=x
    return found


def apply(site,registry,base_path):
    from .mixture_canonical import build
    path=Path(site)/"data/assembler-evidence.json"
    evidence=json.loads(path.read_bytes())
    doc=evidence.get("raw_alignment",{"schema":SCHEMA,"revision":REVISION,"base":{},"versions":{}})
    doc.pop("canonical",None)
    if base_path.is_file():
        new=json.loads(base_path.read_bytes());validate(new)
        for k,x in new["base"].items():
            require(doc["base"].get(k,x)==x,"published raw base changed");doc["base"][k]=x
    for k,x in version_entries(evidence,registry).items():
        require(doc["versions"].get(k,x)==x,"published raw version changed");doc["versions"][k]=x
    validate(doc)
    evidence["raw_alignment"]=doc
    identities=json.loads((Path(site)/"data/container-image-ids.json").read_bytes())["identities"]
    doc["canonical"]=build(run_storage.read(site),evidence,identities,raw_mode=True)
    run_storage.atomic_write(path,encode(evidence))
    print("RAW_CANONICAL_READY",len(doc["base"]),len(doc["versions"]),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("site","core","extended","out"):p.add_argument("--"+n,type=Path,required=True)
    for n in ("core-pin","extended-pin"):p.add_argument("--"+n,required=True)
    p.add_argument("--workers",type=int,default=3)
    a=p.parse_args();collect_base(a.site,a.core,a.core_pin,a.extended,a.extended_pin,a.out,a.workers)
