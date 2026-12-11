"""Generic current-run reports: one data model for counters, charts and Ψ."""
import hashlib
import json
from pathlib import Path

from benchmarks.expanded.adapters import ASSEMBLERS
from benchmarks.expanded.micall_dominant import (
    SCORE_ORIGIN, MULTITRUTH_SCORE_ORIGIN)
from .hxb2_preview import COHORT_SHA, sha
from .current_inputs import PROGRESS_SCHEMA, physical, synthetic
from .public_dominance import enrich
from .current_mapping import catalog, missing_arm
from .public_metrics import SCHEMA as METRIC_SCHEMA
from .resource_peak import load as load_resources

SCHEMA="ivanka.assembler-bench.public.v1"


def fork_provenance(attestation,images):
    proof=json.loads(Path(attestation).read_text())
    source=proof.get("images",{})
    if (proof.get("schema")!="ivanka.assembler-bench.minimal-fork-images.v1"
            or set(source)!=set(images)
            or any(entry.get("image_sha256")!=images[name]
                   for name,entry in source.items())):
        raise ValueError("seven source images differ from frozen attestation")
    return {"status":"verified",
            "message":"Exact commits and immutable MiCall images; unmeasured results are never inferred.",
            "attestation_sha256":sha(attestation),
            "attestation_schema":proof["schema"],
            "baseline_commit":proof["baseline_commit"],
            "images":{name:{k:entry[k] for k in
                       ("source_branch","source_commit","source_url","image_sha256")}
                      for name,entry in source.items()}}


def observed(sample,tool):
    return sample["score"][tool] is not None or tool in sample["failures"]


def progress(rows,tools,expected):
    return {tool:{"expected":expected,
                  "finished":sum(observed(row,tool) for row in rows),
                  "failed":sum(tool in row["failures"] for row in rows)}
            for tool in tools}


def status(row,tools):
    if row["failures"]:
        row["outcome"]="failure"
        return
    if all(row["score"][tool] is not None for tool in tools):
        row["outcome"]="success"
        row["floor_ok"]=row["score"]["ivanka"]>=.9*max(
            row["score"][tool] for tool in tools if tool!="ivanka")
    else:
        row["outcome"]="incomplete"


def make_run(cohort,rows,expected,images,provenance,source_sha,when,
             *, multitruth=False):
    ordered=sorted(rows,key=lambda item:item["alias"])
    tools=list(ASSEMBLERS)
    for row in ordered:
        status(row,tools)
    counts=progress(ordered,tools,expected)
    return {"schema":SCHEMA,
            "progress_schema":PROGRESS_SCHEMA,
            "id":f"current-{cohort}-micall-{when}",
            "title":{"real":"Current · physical MiCall",
                     "synthetic":("Current · abundant-virus MiCall"
                                  if multitruth else "Current · HXB2 synthetic MiCall"),
                     "combined":"Current · combined MiCall"}[cohort],
            "cohort":cohort,"date":when,"status":"incomplete",
            "expanded_status":"incomplete","eligible_for_expanded":False,
            "hxb2_truth_verified":cohort=="synthetic",
            "expected_sample_count":expected,"sample_count":len(ordered),
            "tools":tools,"images":images,"samples":ordered,
            "source_manifest_sha256":source_sha,
            "micall_fork_provenance":provenance,
            "source_commit":provenance["images"]["iva"]["source_commit"],
            "tool_progress":counts,"psi":{},
            "resource_policy":{
                "original_timeout_seconds":1800,
                "recovery_timeout_seconds":3000,
                "recovered_arms":sum(len(row.get("recovery",{}))
                                     for row in ordered),
                "ram_metric":"sampled process-tree RSS, not exact peak"},
            "score_origin":(MULTITRUTH_SCORE_ORIGIN if
                            multitruth and cohort=="synthetic" else
                            "mixed_alignment_score_units_diagnostic_v1" if
                            multitruth and cohort=="combined" else SCORE_ORIGIN),
            "status_reason":("Combined physical and synthetic quality scores "
                "use different units; compare quality within each cohort."
                if multitruth and cohort=="combined" else
                "Independent source-verified MiCall final MAX local-alignment "
                "and in-container runtime measurements."),
            **({"cohort_manifest_sha256":(
                "90990f6109553347d37f7754cde63398a4dce57c388f90c2ce4b648530bfdfe4"
                if multitruth else COHORT_SHA)}
               if cohort=="synthetic" else {})}


def combine(synthetic_run,real_run,images,provenance,when,
            *, multitruth=False):
    rows=[]
    for prefix,run in (("S",synthetic_run),("R",real_run)):
        for item in run["samples"]:
            row={**item,"alias":prefix+"-"+item["alias"],
                 "family":item.get("family","physical")}
            rows.append(row)
    source=hashlib.sha256(json.dumps(
        [synthetic_run["source_manifest_sha256"],
         real_run["source_manifest_sha256"]]).encode()).hexdigest()
    result=make_run("combined",rows,662 if multitruth else 598,
                    images,provenance,source,when,multitruth=multitruth)
    result["cohorts"]={"synthetic":synthetic_run["sample_count"],
                       "real":real_run["sample_count"]}
    result["source_runs"]=[synthetic_run["id"],real_run["id"]]
    return result


def current(synthetic_root,real_root,physical_data,runner,attestation,images,
            when,physical_witness,physical_attestation,resources=None,
            real_retries=None,*,synthetic_data=None,synthetic_runner=None,coverage=None):
    observed=load_resources(resources)
    multitruth = synthetic_data is not None
    if coverage is not None and not multitruth:
        raise ValueError("verified coverage registry requires current synthetic v6 cohort")
    if multitruth:
        from .current_inputs_v6 import synthetic as synthetic_v6
        if synthetic_runner is None:
            raise ValueError("source-pinned v6 runner required")
        sy,sproof=synthetic_v6(synthetic_root,synthetic_data,images,
                              attestation,synthetic_runner,observed,coverage=coverage)
    else:
        sy,sproof=synthetic(synthetic_root,images,attestation,runner,observed)
    re,rproof=physical(real_root,physical_data,images,attestation,runner,
                       physical_witness,physical_attestation,observed,real_retries,coverage=coverage)
    if coverage is not None and hasattr(coverage, "finish"):
        coverage.finish()
    proof=fork_provenance(attestation,images)
    syn=make_run("synthetic",list(sy.values()),
                 464 if multitruth else 400,images,proof,sproof,when,
                 multitruth=multitruth)
    real=make_run("real",list(re.values()),198,images,proof,rproof,when)
    combined=combine(syn,real,images,proof,when,multitruth=multitruth)
    public={"schema":SCHEMA,"title":"Ivanka Assembler Bench",
            "expanded_qualification":"incomplete",
            "runs":[syn,real,combined]}
    return enrich(public)


def blank_mapping(run):
    return {"schema":METRIC_SCHEMA,"run_id":run["id"],"sample_alias":None,
            "status":"INCOMPLETE","cases_measured":0,
            "expected_cases":run["expected_sample_count"],
            "cohort":"Source-attested MiCall benchmark",
            "note":"No complete seven-arm mapping sample; individual verified diagnostics are in the current runs.",
            "metric_catalog":catalog(),
            "tools":{name:missing_arm() for name in run["tools"]}}


def write(site,public,attestation):
    site=Path(site)
    data=site/"data"
    if isinstance(attestation,dict):
        # Neutralized by the publication boundary; never copy private framing.
        payload=(json.dumps(attestation,sort_keys=True,indent=2)+"\n").encode()
    else:
        payload=Path(attestation).read_bytes()
    (data/"live-fork-attestation.json").write_bytes(payload)
    mapping=blank_mapping(public["runs"][0])
    (data/"mapping-diagnostics.json").write_text(json.dumps(mapping,sort_keys=True,indent=2)+"\n")
    # The combined view repeats cohort metrics. Lossless compact encoding
    # leaves room for additional verified observations under GitHub's blob cap.
    # Stream the snapshot instead of materializing its complete string and
    # byte encodings beside the already-live report object.
    from . import run_storage
    run_storage.write_json(site,public)
    print("CURRENT_RUNS_UPDATED",[(r["cohort"],r["sample_count"],
          {k:v["finished"] for k,v in r["tool_progress"].items()})
          for r in public["runs"]],flush=True)
