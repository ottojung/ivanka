"""Retire unbound recreated-output quarantine payloads, preserving manifests.

A quarantine is not a measured attempt. Its manifest must bind the complete
scratch-only payload, and no canonical receipt may depend on those bytes.
Recheck the arm lock, active resource claims, mounts and process references
before deleting the payload; retain the original manifest and retirement pin.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil

from . import px_cohort_scheduler as sched
from .px_closed_remap_gc import _absent
from .px_closed_failure_gc import NAME

SCHEMA = "ivanka.px.recreated-output-quarantine.v1"
REASON = "canonical output was recreated after its attempt was archived and no receipt binds these bytes"


def retire(folder, store, *, apply=False):
    from benchmarks import clean_run as c
    from benchmarks.fail_closed_guard import resource_pool
    from benchmarks.migrate_scratch_archives import _active_fds

    root = store.root
    parent = root/"outputs/quarantine"
    if folder.parent != parent or folder.resolve() != folder:
        raise ValueError("unsafe quarantine location")
    manifest = folder.with_name(folder.name+".json")
    doc = c.load(manifest)
    match = re.fullmatch(r"(.+\.attempt-[0-9]{3})\.recreated-([0-9a-f]{16})-[0-9]+",folder.name)
    if not match:
        raise ValueError("unknown quarantine name")
    arm_name, short_pin = match.groups()
    identity = NAME.fullmatch(arm_name)
    if not identity:
        raise ValueError("invalid quarantine arm")
    tool, alias, number = identity.groups()
    cohort = "physical" if alias.startswith("PX-R") else "synthetic"
    ident = f"{tool}-{cohort}-{alias}"
    digest = hashlib.sha256(json.dumps(doc["entries"],sort_keys=True,separators=(",",":")).encode()).hexdigest()
    if (doc.get("schema")!=SCHEMA or doc.get("reason")!=REASON
            or doc.get("tool_id")!=tool or doc.get("alias")!=alias or doc.get("cohort")!=cohort
            or doc.get("attempt")!=int(number) or doc.get("manifest_sha256")!=digest
            or short_pin!=digest[:16] or doc.get("archive")!=str(Path("outputs/attempts")/arm_name)
            or doc.get("quarantine")!=str(folder.relative_to(root))
            or doc.get("recreated_output")!=str(Path("outputs")/(tool+"-"+alias))):
        raise ValueError("quarantine manifest identity differs")
    expected = {}
    for item in doc["entries"]:
        p = Path(item["path"])
        if (p.is_absolute() or ".." in p.parts or not p.parts or p.parts[0]!="scratch"
                or str(p)!=item["path"] or str(p) in expected
                or p.name.endswith((".json",".sha256"))):
            raise ValueError("unsafe or independently pinned quarantine entry")
        if item["kind"]=="file":
            if not sched.SHA256.fullmatch(item.get("sha256","")) or type(item.get("size")) is not int or item["size"]<0:
                raise ValueError("invalid quarantine file pin")
        elif item["kind"]!="dir":
            raise ValueError("unknown quarantine entry kind")
        expected[str(p)] = item
    with c.arm_lock(root,"px:"+ident):
        arm=sched.arm_from_receipt(root,ident)
        receipt=sched.verify_receipt(root,arm) if arm else None
        if receipt is None or receipt.get("attempt",1)<int(number):
            raise ValueError("quarantine lacks canonical receipt")
        if receipt["outcome"]=="success":
            final=root/"outputs"/(tool+"-"+alias)/sched.MAX_ARTIFACT
            if final.resolve()!=final or not final.is_file() or sched.sha256_file(final)!=receipt["output_sha256"]:
                raise ValueError("current measured final differs")
        if not (root/doc["archive"]).is_dir():
            raise ValueError("original attempt archive is missing")
        def idle():
            store.lease_active("")
            return (not _active_fds(folder,os.getpid()) and _absent(folder,None,store)
                    and not any(str(folder) in json.dumps(row)
                        and row.get("state") not in ("released","reconciled")
                        for row in store.latest.values()))
        if not idle():
            raise ValueError("quarantine still owned")
        def inventory():
            actual={}; size=0
            if not folder.is_dir() or folder.is_symlink():
                raise ValueError("unsafe quarantine payload")
            for p in sorted(folder.rglob("*")):
                rel=str(p.relative_to(folder)); st=p.lstat()
                if p.is_symlink() or st.st_dev!=folder.stat().st_dev:
                    raise ValueError("unsafe quarantine payload")
                if p.is_dir():actual[rel]={"kind":"dir","path":rel}
                elif p.is_file():
                    actual[rel]={"kind":"file","path":rel,"sha256":sched.sha256_file(p),"size":st.st_size}
                    if st.st_nlink==1:size+=st.st_blocks*512
                else:raise ValueError("special quarantine file")
            return actual,size
        actual,size=inventory()
        pin=sched.sha256_file(manifest)
        ledger=root/"state/quarantine-payload-retirements"
        marker=ledger/(folder.name+".json")
        prior=c.load(marker) if marker.exists() or marker.is_symlink() else None
        record={"schema":"ivanka.px.quarantine-payload-retirement.v1",
                "quarantine":doc["quarantine"],"manifest_file_sha256":pin,
                "canonical_receipt_sha256":sched.sha256_file(sched.receipt_path(root,arm)),
                "allocated_bytes":size}
        if prior:
            if any(prior.get(k)!=record[k] for k in record if k!="allocated_bytes"):
                raise ValueError("quarantine retirement record differs")
            if any(expected.get(rel)!=item for rel,item in actual.items()):
                raise ValueError("quarantine payload differs from verified manifest")
        elif actual!=expected:
            raise ValueError("quarantine payload differs from manifest")
        row={"path":str(folder),"status":"planned","planned_bytes":size,
             "planned_files":sum(item["kind"]=="file" for item in actual.values())}
        if not apply:return row
        if not idle() or inventory()[0]!=actual or sched.verify_receipt(root,arm)!=receipt or sched.sha256_file(manifest)!=pin:
            raise ValueError("quarantine changed")
        ledger.mkdir(exist_ok=True)
        if ledger.resolve()!=ledger:raise ValueError("unsafe quarantine ledger")
        if not prior:resource_pool._create(marker,record)
        shutil.rmtree(folder)
        return {**row,"status":"cleaned","removed_unlisted_allocated_bytes":size}
