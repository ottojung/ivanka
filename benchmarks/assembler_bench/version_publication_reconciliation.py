"""Read-only reconciliation of registered, ready and signed version evidence.

Ready files are collector outputs, not independent terminal readbacks.
An empty or missing ready file proves neither failure nor nonexecution.
This audit writes no source archive, ready record or public snapshot.
"""
import argparse
from collections import Counter
import json
import os
import re
import stat
from pathlib import Path
import tempfile

from . import branch_data
from . import version_publication as v
from . import version_source_dependencies as dependencies

SCHEMAS = {"selected":"ivanka.p1.selected-readback.v1",
           "overlay":"ivanka.p1.development-campaign.v1",
           "physical-pair":"ivanka.p0.paired-guarded-diagnostic.v1",
           "frozen-calibration":v.CALIBRATION,
           "core-campaign":v.CORE_CAMPAIGN,
           "core-calibration":v.CORE_CALIBRATION}


def safe_directory(path):
    path=Path(path)
    v.require(path.is_absolute() and path.resolve()==path and path.is_dir()
              and not path.is_symlink(), "unsafe publication directory")
    return path


def source_document(registry, req):
    """Check the original and any archive; never create a missing archive."""
    path=v._source_path(req["path"],req["sha256"])
    archive=v._archive_path(registry,req["sha256"])
    archived=None
    if archive.exists() or archive.is_symlink():
        archived=v._pinned_bytes(archive,req["sha256"])
    if path.exists() or path.is_symlink():
        raw=v._pinned_bytes(path,req["sha256"])
        v.require(archived is None or archived==raw,"archived source differs")
        origin="original_and_archive" if archived is not None else "original_only"
    else:
        v.require(archived is not None,"registered source unavailable")
        raw=archived;origin="archive_only"
    doc=json.loads(raw)
    v.require(isinstance(doc,dict) and doc.get("schema")==SCHEMAS[req["kind"]],
              "registered source schema differs")
    return doc,origin


def rows_by_identity(versions):
    """Identify a receipt independent of its primary/additional placement."""
    v.validate(versions)
    rows={}
    for version in versions:
        for row in version["cases"]+version.get("other_attempts",[]):
            key=(version["tool"],version["identity"],row["evidence_sha256"])
            v.require(key not in rows,"duplicate version receipt identity")
            rows[key]={**row,"source_commit":v.measurement_source(version,row)}
    return rows


def versions_by_identity(versions):
    return {(row["tool"],row["identity"]):row for row in versions}


def metadata_matches(known, incoming):
    """Exact version metadata equality, ignoring only receipt placement."""
    def metadata(row):
        return {k:value for k,value in row.items() if k not in ("cases","other_attempts")}
    return all(key in known and metadata(known[key])==metadata(row)
               for key,row in incoming.items())


def reconcile_ready(public, ready):
    """Use the same conflict rules as the publisher, count immutable receipts."""
    report,_ = _reconcile_ready(public,ready,rows_by_identity(public),
                                versions_by_identity(public))
    return report


def _reconcile_ready(public, ready, signed, signed_versions):
    available=rows_by_identity(ready)
    found=set(signed)&set(available)
    same_receipts=all(signed[k]==available[k] for k in found)
    ready_versions=versions_by_identity(ready)
    contained=(len(found)==len(available) and same_receipts
               and metadata_matches(signed_versions,ready_versions))
    # A validated exact subset adds no receipt or metadata and cannot
    # introduce a cross-version input conflict. All other cases use the
    # publisher's ordinary merge, including changes to preference/source.
    if not contained:
        v.merge(public,ready)
    v.require(same_receipts,"signed receipt differs")
    missing_versions=set(ready_versions)-set(signed_versions)
    preferred_pending=sum(
        r["preferred"] and not signed_versions.get(k,{}).get("preferred",False)
        for k,r in ready_versions.items())
    return {"ready_receipts":len(available),"signed_receipts":len(found),
            "pending_receipts":len(available)-len(found),
            "ready_outcomes":dict(Counter(row["outcome"] for row in available.values())),
            "signed_outcomes":dict(Counter(available[k]["outcome"] for k in found)),
            "pending_versions":len(missing_versions),
            "pending_preferred_flags":preferred_pending},contained


# These are observed launcher labels, not authenticated scientific outcomes.
# Keep legacy names for previously published evidence directories.
CONTROLLER_STATUSES = frozenset({
    "controller_terminal", "controller_unsealed", "controller_error",
    "controller_storage_error", "controller_infrastructure_error",
    "pregrant_capacity_deferred", "not_launched_after_pregrant_deferral",
    "not_launched_after_infrastructure_error", "not_launched_after_failure",
    "not_launched_after_local_drain", "global_preflight_refused",
    "prior_calibration_grant", "admission_wait_expired", "prepared",
    "preflight_refused", "check_only", "check_refused",
    "controller_no_terminal_evidence",
})


def observed_file(path):
    """Observe a regular file, rejecting symlinks at every existing component."""
    path=Path(path)
    v.require(path.is_absolute() and path.resolve()==path,
              "unsafe observation path")
    try:
        info=path.lstat()
    except FileNotFoundError:
        return False
    v.require(stat.S_ISREG(info.st_mode),"unsafe observation file")
    return True


def observed_attempt(attempt, case):
    """Presence only; neither request nor seal bytes are read or trusted."""
    v.require(attempt.resolve()==attempt and not attempt.is_symlink(),
              "unsafe attempt path")
    if not attempt.exists():
        return False,False
    v.require(attempt.is_dir(),"unsafe attempt directory")
    return (observed_file(attempt/"request.json"),
            observed_file(attempt/"result"/case/"terminal_evidence.json.sha256"))


def controller_summary(root,cases,result):
    summary=root/"controller-summary.json"
    result["controller_summary_observation"]="missing"
    if not observed_file(summary):
        return
    # Open a regular file only, bound metadata memory, and reject replacement
    # or mutation during the read. Its contents remain untrusted observations.
    fd=os.open(summary,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        before=os.fstat(stream.fileno())
        v.require(stat.S_ISREG(before.st_mode)
                  and before.st_size<=dependencies.MAX_METADATA_BYTES,
                  "unsafe controller summary size or type")
        raw=stream.read(dependencies.MAX_METADATA_BYTES+1)
        after=os.fstat(stream.fileno())
    v.require(len(raw)<=dependencies.MAX_METADATA_BYTES
              and dependencies.identity(before)==dependencies.identity(after)
              ==dependencies.identity(summary.lstat()),
              "controller summary changed during observation")
    doc=json.loads(raw)
    rows=doc["controllers"]
    v.require(isinstance(rows,list) and len(rows)==len(cases)
              and all(isinstance(r,dict) and isinstance(r.get("case"),str)
                      and isinstance(r.get("status"),str) for r in rows)
              and {r["case"] for r in rows}==set(cases),
              "controller summary roster differs")
    result["observed_controller_statuses"]=dict(Counter(
        r["status"] if r["status"] in CONTROLLER_STATUSES else "other" for r in rows))
    result["controller_summary_sha256"]=v.digest(raw)
    result["controller_summary_observation"]="present_unverified"


def calibration_summary(spec):
    """Inspect pinned source and metadata presence, not execution proof."""
    from benchmarks.expanded import calibration_readback as rb
    path=Path(spec["campaign_path"])
    v.require(path.name=="campaign.json","invalid calibration campaign path")
    campaign=v.pinned(path,spec["campaign_sha256"])
    cases=rb.campaign_identity(campaign,tool=campaign["calibration_rival"],
        source=campaign["candidate_source_commit"],image=campaign["candidate_image"],
        plan_sha=spec["plan_sha256"],receipt_sha=campaign["receipt_sha256"])
    v._pinned_bytes(spec["plan_path"],spec["plan_sha256"])
    return campaign_observations(path.parent, cases, campaign, campaign["calibration_rival"])


def core_campaign_summary(spec):
    """Observe ordinary campaign requests and seals without inferring outcomes."""
    v.require(set(spec)=={"schema","campaign_path","campaign_sha256"},
              "invalid core campaign source")
    path=Path(spec["campaign_path"])
    v.require(path.name=="campaign.json","invalid core campaign path")
    campaign=v.pinned(path,spec["campaign_sha256"])
    v.require(campaign.get("schema")=="ivanka.core.parallel-campaign.v1"
              and campaign.get("armed") is True
              and campaign.get("calibration_plan_sha256") is None
              and campaign.get("calibration_rival") is None,
              "not an armed ordinary campaign")
    v.require(v.COMMIT.fullmatch(campaign.get("candidate_source_commit",""))
              and v.HEX.fullmatch(campaign.get("candidate_image","")),
              "invalid candidate identity")
    cases=campaign["explicit_case_list"]
    v.require(isinstance(cases,list) and cases
              and all(isinstance(case,str) and re.fullmatch(r"[a-zA-Z0-9_-]+",case)
                      for case in cases)
              and len(set(cases))==len(cases),"invalid campaign roster")
    return campaign_observations(path.parent, cases, campaign, "ivanka")


def campaign_observations(root,cases,campaign,tool):
    result={"tool":tool,"source_commit":campaign["candidate_source_commit"],
            "image":campaign["candidate_image"],"requested_cases":len(cases),
            "observed_controller_statuses":None,
            "observed_armed_requests":0,"observed_seal_files":0,
            "observed_case_file_presence":{},
            "observed_attempt_file_presence":{},
            "observed_cases_with_same_attempt_request_and_seal":0,
            "terminal_readback_verified":False}
    case_counts=Counter()
    attempt_counts=Counter()
    for case in cases:
        v.require(isinstance(case,str) and re.fullmatch(r"[a-zA-Z0-9_-]+",case),
                  "unsafe campaign case")
        home=root/case
        v.require(home.resolve()==home and not home.is_symlink(),"unsafe campaign case path")
        v.require(not home.exists() or home.is_dir(),"unsafe campaign case directory")
        request_seen=seal_seen=paired_seen=False
        for attempt in (home,*sorted(home.glob("retry-*"))):
            request,seal=observed_attempt(attempt,case)
            result["observed_armed_requests"]+=int(request)
            result["observed_seal_files"]+=int(seal)
            request_seen|=request
            seal_seen|=seal
            paired_seen|=request and seal
            # Presence of a seal without a request is an observation, not
            # an independently attributable terminal or successful result.
            attempt_counts[presence_label(request,seal)]+=1
        case_counts[presence_label(request_seen,seal_seen)]+=1
        result["observed_cases_with_same_attempt_request_and_seal"]+=int(paired_seen)
    result["observed_case_file_presence"]=dict(case_counts)
    result["observed_attempt_file_presence"]=dict(attempt_counts)
    controller_summary(root,cases,result)
    return result


def presence_label(request,seal):
    if request:
        return "request_and_seal_present" if seal else "request_present_seal_missing"
    return "seal_present_request_missing" if seal else "neither_present"


def summarize(public, registry, *, include_requests=True):
    signed=rows_by_identity(public)
    signed_versions=versions_by_identity(public)
    registry=safe_directory(registry)
    requests=safe_directory(registry/"requests")
    ready=safe_directory(registry/"ready")
    report=[]
    projected=public
    projected_versions=signed_versions
    for path in sorted(requests.glob("*.json")):
        row={"request_sha256":path.stem}
        try:
            req=v.pinned(path,path.stem)
            v.require(req["schema"]==v.REQUEST and req["kind"] in SCHEMAS
                      and type(req["preferred"]) is bool
                      and (req["kind"] not in ("overlay","frozen-calibration","core-campaign","core-calibration")
                           or req["preferred"] is False),
                      "invalid publication request")
            row["kind"]=req["kind"]
            try:
                spec,origin=source_document(registry,req)
                row["source_origin"]=origin
                row["replay_dependencies"]=dependencies.summarize(req,spec)
                if req["kind"]=="frozen-calibration":
                    row["calibration"]=calibration_summary(spec)
                elif req["kind"]=="core-campaign":
                    row["core_campaign"]=core_campaign_summary(spec)
            except (OSError,ValueError,KeyError,TypeError,RuntimeError) as exc:
                row["source_error"]=("missing_source_document"
                    if isinstance(exc,ValueError) and str(exc)=="registered source unavailable"
                    else "source_validation_failed")
            target=ready/path.name
            if not target.exists() and not target.is_symlink():
                row["status"]="awaiting_collection"
            else:
                v.require(target.is_file() and not target.is_symlink(),"unsafe ready file")
                raw=target.read_bytes()
                row["ready_sha256"]=v.digest(raw)
                values=json.loads(raw)
                counts,contained=_reconcile_ready(public,values,signed,signed_versions)
                row.update(counts)
                # Follow the publisher's sorted ready-file order. A conflict
                # must not alter the projection for subsequent ready files.
                try:
                    if not contained or not metadata_matches(projected_versions,
                                                              versions_by_identity(values)):
                        projected=v.merge(projected,values)
                        projected_versions=versions_by_identity(projected)
                except (ValueError,KeyError,TypeError) as exc:
                    row.update(status="ready_registry_merge_conflict",reason=type(exc).__name__)
                    report.append(row)
                    continue
                row["status"]=("no_verified_ready_receipts" if not row["ready_receipts"]
                    else "awaiting_signed_publication"
                    if row["pending_receipts"] or row["pending_versions"] or row["pending_preferred_flags"]
                    else "ready_receipts_signed")
        except (OSError,ValueError,KeyError,TypeError,RuntimeError) as exc:
            row.update(status="unavailable_or_conflict",reason=type(exc).__name__)
        report.append(row)
    request_names={p.name for p in requests.glob("*.json")}
    orphaned=sorted(p.stem for p in ready.glob("*.json") if p.name not in request_names)
    projected_rows=rows_by_identity(projected)
    pending=set(projected_rows)-set(signed)
    backlog={
        "unique_receipts":len(pending),
        "outcomes":dict(Counter(projected_rows[k]["outcome"] for k in pending)),
        "unique_versions":len(set(projected_versions)-set(signed_versions)),
        "unique_preferred_flags":sum(
            row["preferred"] and not signed_versions.get(k,{}).get("preferred",False)
            for k,row in projected_versions.items()),
    }
    role_counts = {}
    for row in report:
        for role, statuses in row.get("replay_dependencies", {}).get("by_role", {}).items():
            role_counts.setdefault(role, Counter()).update(statuses)
    result = {"schema":"ivanka.version-publication-reconciliation.v1",
            "projected_publication_backlog":backlog,
            "qualification_claim":False,"signed_versions":len(public),
            "signed_receipts":len(signed),"request_statuses":dict(Counter(r["status"] for r in report)),
            "requests_with_source_errors":sum("source_error" in r for r in report),
            "source_errors":dict(Counter(r["source_error"] for r in report if "source_error" in r)),
            "requests_with_dependency_issues":sum(
                d["manifest_structure_error"] or any(
                    status not in ("verified","present_unverified") for status in d["statuses"])
                for r in report if (d:=r.get("replay_dependencies")) is not None),
            "dependency_reference_counts_by_role":{
                role:dict(counts) for role,counts in sorted(role_counts.items())},
            "orphaned_ready_requests":len(orphaned),
            "limitations":"read-only observed registry; ready bytes may advance during observation; no independent terminal readback or execution authority; receipt and dependency reference counts across requests can overlap"}
    if include_requests:
        result.update(orphaned_ready_request_sha256=orphaned, requests=report)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--registry",type=Path,default=v.DEFAULT)
    p.add_argument("--snapshot-repository",type=Path)
    p.add_argument("--snapshot")
    p.add_argument("--summary-only", action="store_true",
                   help="omit per-request rows and orphan request identities")
    a=p.parse_args()
    v.require((a.snapshot_repository is None)==(a.snapshot is None),
              "both local signed repository and exact snapshot are required")
    if a.snapshot_repository is None:
        with tempfile.TemporaryDirectory(prefix="version-reconciliation-") as tmp:
            br=branch_data.Branch(tmp);tip=br.tip();frame=br.read(tip)
    else:
        tip=a.snapshot;frame=branch_data.read_local_commit(a.snapshot_repository,tip)
    public=json.loads(branch_data.unpack(frame)["assembler-evidence.json"])["image_versions"]
    result=summarize(public,a.registry,include_requests=not a.summary_only)
    print(json.dumps({"snapshot_commit":tip,**result},sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
