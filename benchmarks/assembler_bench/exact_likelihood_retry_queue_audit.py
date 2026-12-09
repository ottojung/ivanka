"""Read-only exact retry queue reconciliation.

Compare immutable registration records, recorded completions, destination
proof-file bytes and validated signed exact-retry evidence. Do not open the
isolated source cache, create directories, acquire locks, import or compute
anything. A file digest is not an independent scientific recalculation.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import tempfile

from . import branch_data
from . import exact_likelihood as exact
from . import exact_likelihood_retry_queue as queue
from . import read_metrics_cache as cache

SCHEMA = "ivanka.exact-likelihood-retry-queue-audit.v1"
MAX_RECORDS = 4096
MAX_PROOF_REFERENCES = 65536
ERRORS = (OSError, ValueError, KeyError, TypeError, RuntimeError)


def file_exists(path):
    return path.exists() or path.is_symlink()


def inspect_directories(destination):
    """Validate the existing owner-only directory chain; never mkdir."""
    parent=destination.root
    for name in ("scheduler","retry-imports"):
        child=cache.private_directory(parent/name,create=False,optional=True)
        if not file_exists(child):
            return None,None,"not_present"
        parent=child
    requests=cache.private_directory(parent/"requests",create=False,optional=True)
    completed=cache.private_directory(parent/"completed",create=False,optional=True)
    state="present" if file_exists(requests) and file_exists(completed) else "incomplete"
    return requests,completed,state


def records(folder):
    """Bound directory inspection; unexpected files are never opened."""
    if folder is None or not file_exists(folder):
        return {},0
    entries={}
    unexpected=0
    for index,path in enumerate(folder.iterdir()):
        exact.require(index<MAX_RECORDS,"retry audit record budget exceeded")
        if path.suffix==".json" and queue.HEX.fullmatch(path.stem):
            entries[path.stem]=path
        else:
            unexpected+=1
    return entries,unexpected


def envelope_pin(proof):
    raw=cache.encode({"proof":proof,"proof_sha256":exact.digest(proof)})+b"\n"
    return hashlib.sha256(raw).hexdigest()


def signed_pins(report):
    """Use only validated canonical signed retry rows, not numeric scores."""
    exact.validate_report(report)
    pins={}
    for run in report["runs"]:
        if run["cohort"] not in ("real","synthetic") or run.get("archive"):
            continue
        for row in run["samples"]:
            for stages in row.get(exact.KEY,{}).values():
                for proof in stages.values():
                    if proof["schema"]!=exact.RETRY_SCHEMA:
                        continue
                    binding=proof["binding_sha256"]
                    digest=envelope_pin(proof)
                    exact.require(binding not in pins or pins[binding]==digest,
                                  "conflicting signed retry identity")
                    pins[binding]=digest
    return pins


def pin_status(expected, actual):
    if actual is None:
        return "missing"
    return "matches" if actual==expected else "differs"


def destination_pin(destination,binding):
    path=destination.path(binding,retry=True)
    if not file_exists(path):
        return None
    # Only the exact cache envelope is observed. Its contents are not exposed
    # or used to infer a measurement. The registration pin must match bytes.
    return hashlib.sha256(queue.read_private(path)).hexdigest()


def summarize(destination, report):
    exact.require(destination.readonly,"retry audit requires read-only destination")
    signed=signed_pins(report)
    requests,completed,queue_state=inspect_directories(destination)
    reqs,req_unexpected=records(requests)
    done,done_unexpected=records(completed)
    result=[]
    observed={}
    proof_references=0
    for pin,path in sorted(reqs.items()):
        row={"request_sha256":pin,"request_status":"invalid",
             "completion_status":"not_checked"}
        try:
            doc=json.loads(queue.read_private(path))
            queue.validate_request(doc,destination,pin)
        except ERRORS:
            result.append(row)
            continue
        proof_references+=len(doc["proof_pins"])
        exact.require(proof_references<=MAX_PROOF_REFERENCES,"retry audit proof-reference budget exceeded")
        row.update(request_status="verified_record_identity",
                   registered_proofs=len(doc["proof_pins"]),
                   registration_snapshot=doc["registration_snapshot"],
                   completion_status="missing")
        if pin in done:
            try:
                completion=json.loads(queue.read_private(done[pin]))
                queue.validate_completion(completion,doc,pin)
                row.update(completion_status="recorded",
                           completion_snapshot=completion["snapshot"],
                           recorded_verified=completion["verified"],
                           recorded_imported=completion["imported"])
            except ERRORS:
                row["completion_status"]="invalid"
        local_counts=Counter()
        signed_counts=Counter()
        for binding,expected in doc["proof_pins"].items():
            if binding not in observed:
                try:
                    observed[binding]=(True,destination_pin(destination,binding))
                except ERRORS:
                    observed[binding]=(False,None)
            ok,actual=observed[binding]
            local_counts[pin_status(expected,actual) if ok else "unavailable"]+=1
            signed_counts[pin_status(expected,signed.get(binding))]+=1
        row.update(destination_proof_bytes=dict(local_counts),
                   signed_retry_bytes=dict(signed_counts),
                   recorded_completion_byte_mismatch=(
                       row["completion_status"]=="recorded"
                       and local_counts["matches"]!=row["registered_proofs"]))
        result.append(row)
    return {"schema":SCHEMA,"qualification_claim":False,
            "source_cache_inspected":False,"scientific_recomputation":False,
            "queue_observation":queue_state,
            "request_statuses":dict(Counter(r["request_status"] for r in result)),
            "completion_statuses":dict(Counter(r["completion_status"] for r in result)),
            "unexpected_request_entries":req_unexpected,
            "unexpected_completion_entries":done_unexpected,
            "orphan_completion_records":len(set(done)-set(reqs)),
            "observed_proof_references":proof_references,
            "requests":result,
            "limitations":"non-atomic read-only observation; matching bytes do not authorize import or prove independent recalculation; completion counts are recorded claims; request proof sets may overlap"}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--destination",type=Path,required=True)
    p.add_argument("--snapshot-repository",type=Path)
    p.add_argument("--snapshot")
    a=p.parse_args()
    exact.require((a.snapshot_repository is None)==(a.snapshot is None),
                  "both local signed repository and exact snapshot required")
    if a.snapshot_repository is None:
        with tempfile.TemporaryDirectory(prefix="retry-queue-audit-") as tmp:
            branch=branch_data.Branch(tmp)
            tip=branch.tip()
            frame=branch.read(tip)
    else:
        tip=a.snapshot
        frame=branch_data.read_local_commit(a.snapshot_repository,tip)
    report=json.loads(branch_data.unpack(frame)["runs.json"])
    print(json.dumps({"snapshot_commit":tip,**summarize(exact.Cache(a.destination,readonly=True),report)},
                     sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
