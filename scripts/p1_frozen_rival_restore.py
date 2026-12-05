"""Bounded exclusive restoration of exact archived original comparator images.

No rebuild or source changes, no pull from a registry, no container runs.
Keep the source store unchanged, compare complete config ID, labels and layers,
and release the exact maintenance claim on exit. A completed receipt is not a
qualification result. Never repair an ambiguous stale claim automatically.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE/"benchmarks")]
from scripts import p1_copy_build_handoff as handoff  # noqa: E402
from benchmarks.expanded import calibration_rival as rivals  # noqa: E402
from benchmarks.fail_closed_guard import copy_overlay, resource_pool, store  # noqa: E402

ARCHIVE_CONF = Path("/workspace/ivanka-podman-overlay-20261103/storage.conf")
ARCHIVE_ROOT = Path("/workspace/ivanka-podman-overlay-20261103/store")
ROOT = Path(copy_overlay.PX_ROOT)
LIVE_CONF = ROOT/"storage.conf"
LIVE_ROOT = Path("/workspace/ivanka-exploratory-podman-20261121/store")
SCHEMA = "ivanka.p1.frozen-rival-restore.v1"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def plan(tools, method="oci-dir"):
    require(tools and len(set(tools)) == len(tools)
            and set(tools) <= set(rivals.ORIGINAL_RIVALS), "invalid frozen rival roster")
    require(method in ("oci-dir","local-store","named-local-store"),"unknown transfer method")
    doc = rivals.pinned(rivals.ATTESTATION, rivals.ATTESTATION_SHA256)
    return {"schema": SCHEMA, "attestation_sha256": rivals.ATTESTATION_SHA256,
            "source_conf_sha256": sha(ARCHIVE_CONF), "target_conf_sha256": sha(LIVE_CONF),
            "images": [{"tool": t, "source_commit": doc["images"][t]["source_commit"],
                        "image": doc["images"][t]["image_sha256"],
                        **({"source_name": "localhost/micall:" + doc["images"][t]["source_branch"].removeprefix("bench/")}
                           if method == "named-local-store" else {})} for t in tools],
            "qualification_claim": False, **({"method": method} if method != "oci-dir" else {})}


def environment(conf, directory):
    env = {k: v for k, v in os.environ.items() if not k.startswith("CONTAINERS_")}
    return {**env, "CONTAINERS_STORAGE_CONF": str(conf),
            "TMPDIR": str(directory/"tmp"),
            "CONTAINERS_CONF_OVERRIDE": str(directory/"override.conf")}


def inspect(env, image, fmt):
    p = subprocess.run(["podman", "image", "inspect", "--format", fmt, image],
                       env=env, capture_output=True, text=True, timeout=60)
    return p.returncode, p.stdout.strip()


def identity(env, row):
    def check(image, fmt):
        return inspect(env, image, fmt)
    rivals.verify_rival(row["tool"], row["image"], row["source_commit"],
                        attestation=rivals.ATTESTATION, digest=rivals.ATTESTATION_SHA256,
                        inspect=check)
    rc, raw = inspect(env, row["image"], "{{json .RootFS.Layers}}")
    require(rc == 0, "image layers unavailable")
    rc, labels = inspect(env, row["image"], "{{json .Config.Labels}}")
    require(rc == 0, "image labels unavailable")
    return {"id": row["image"], "layers": json.loads(raw), "labels": json.loads(labels)}


def named_reference(row, source, target, *, require_target=False):
    """A local name must resolve to the attested immutable image, not just a tag."""
    name = row["source_name"]
    expected = "localhost/micall:minimal-" + rivals.BASELINE[:8] + "-" + row["tool"] + "-20261117"
    require(name == expected, "unexpected archived image name")
    rc, raw = inspect(source,name,"{{.Id}}")
    require(rc == 0 and raw.removeprefix("sha256:") == row["image"],
            "archived image name identity differs")
    p = subprocess.run(["podman","image","exists",name],env=target,timeout=60)
    require(p.returncode in (0,1), "cannot establish destination name identity")
    require(not require_target or p.returncode == 0, "restored destination name absent")
    if p.returncode == 0:
        rc, raw = inspect(target,name,"{{.Id}}")
        require(rc == 0 and raw.removeprefix("sha256:") == row["image"],
                "destination image name conflict")
    return ("containers-storage:[overlay@" + str(ARCHIVE_ROOT)
            + "+" + str(ARCHIVE_ROOT.parent/"run") + "]" + name)


def transfer(row, source, target, directory, out, *, timeout=300, method="oci-dir"):
    """One local OCI copy; preserve source and evidence on any ambiguity."""
    original = identity(source,row)
    rc, raw = inspect(target,row["image"],"{{.Id}}")
    present = rc == 0
    if present:
        require(raw.removeprefix("sha256:") == row["image"],"unexpected image identity")
    else:
        # An inspect error alone is not proof of absence.
        p = subprocess.run(["podman","image","exists",row["image"]],env=target,timeout=60)
        require(p.returncode == 1, "cannot establish image absence")
        if method in ("local-store","named-local-store"):
            # The containers/image local-storage transport can reuse existing
            # destination layers. Unlike an OCI directory export this does not
            # require reading every shared archived layer into a new blob.
            ref = ("containers-storage:[overlay@" + str(ARCHIVE_ROOT)
                   + "+" + str(ARCHIVE_ROOT.parent/"run") + "]" + row["image"])
            if method == "named-local-store":
                ref = named_reference(row,source,target)
            with (out/(row["tool"]+".direct.log")).open("x") as f:
                subprocess.run(["podman","pull","--retry","0",ref],env=target,
                               stdout=f,stderr=subprocess.STDOUT,check=True,timeout=timeout)
        else:
            archive = directory/"image.oci"
            with (out/(row["tool"]+".save.log")).open("x") as f:
                subprocess.run(["podman","save","--format","oci-dir","--output",str(archive),row["image"]],
                               env=source,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=timeout)
            with (out/(row["tool"]+".load.log")).open("x") as f:
                subprocess.run(["podman","pull","oci:"+str(archive)],
                               env=target,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=timeout)
    if method == "named-local-store" and not present:
        # Rebind both names after transfer; never trust the mutable tag alone.
        named_reference(row,source,target,require_target=True)
    after = identity(target,row)
    require(after == original == identity(source,row),"image identity changed")
    result = {**row,"identity":after,"already_present":present,"verified":True,
              "qualification_claim":False}
    resource_pool._create(out/(row["tool"]+".json"),result)
    print("FROZEN_RIVAL_RESTORED",row["tool"],row["image"],flush=True)


def run(doc, out, *, wait_seconds):
    method=doc.get("method","oci-dir")
    require(doc == plan([r["tool"] for r in doc["images"]],method),"restore plan drift")
    pin = copy_overlay.plan_digest(doc)
    copy_overlay.require_px_root(ROOT)
    with tempfile.TemporaryDirectory(dir=out,prefix="transfer-") as name:
        d=Path(name)
        (d/"tmp").mkdir();(d/"image-copy").mkdir()
        (d/"override.conf").write_text('[engine]\nimage_copy_tmp_dir='+json.dumps(str(d/"image-copy"))+'\n')
        source=environment(ARCHIVE_CONF,d);target=environment(LIVE_CONF,d)
        store.verify_namespace(source,str(ARCHIVE_ROOT));store.verify_namespace(target,str(LIVE_ROOT))
        for row in doc["images"]:
            identity(source,row)
            if method == "named-local-store":
                named_reference(row,source,target)
        # For the named path, reserve time inside the same bounded claim for
        # actual transfers instead of beginning a copy at the drain deadline.
        reserve = min(150, wait_seconds//2) if method == "named-local-store" else 0
        expiry=time.time()+wait_seconds
        proof=handoff.claim(ROOT,pin,expiry)
        try:
            require(handoff.drain(ROOT,proof,expiry-reserve),"exclusive maintenance drain expired")
            # Keep admission blocked and hold the real exclusive lock for the
            # entire transfer; no container start or guard admission here.
            with resource_pool.locked(ROOT/".global-worker.lock",blocking=False):
                require(handoff.claims.read_claim(ROOT)==proof and not handoff.present(ROOT/"STOP"),
                        "maintenance ownership changed")
                require(doc==plan([r["tool"] for r in doc["images"]],method),"storage or attestation drift")
                # Every copy is local and bounded. Preserve all completed
                # receipts; do not retry failed or ambiguous transfer here.
                for row in doc["images"]:
                    timeout = 300
                    if reserve:
                        remaining = expiry-time.time()
                        require(remaining > 15, "maintenance transfer deadline exhausted")
                        timeout = min(timeout, remaining-10)
                    transfer(row,source,target,d,out,method=method,timeout=timeout)
                    if (d/"image.oci").exists():
                        shutil.rmtree(d/"image.oci")
                require(not reserve or time.time() < expiry, "maintenance transfer deadline exhausted")
                require(doc==plan([r["tool"] for r in doc["images"]],method),"configuration drift after copy")
                resource_pool._create(out/"complete.json",{"schema":SCHEMA,"plan_sha256":pin,
                    "verified":True,"qualification_claim":False,"images":doc["images"]})
        finally:
            handoff.remove_claim(ROOT,proof)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tools",required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--plan-sha256")
    p.add_argument("--wait-seconds",type=int,default=1200)
    p.add_argument("--method",choices=("oci-dir","local-store","named-local-store"),default="oci-dir")
    p.add_argument("--armed",action="store_true")
    a=p.parse_args()
    doc=plan(a.tools.split(","),a.method)
    pin=copy_overlay.plan_digest(doc)
    require(1<=a.wait_seconds<=handoff.claims.MAX_DRAIN,"invalid drain deadline")
    if not a.armed:
        print(json.dumps(doc,indent=2,sort_keys=True));print("PLAN_SHA256",pin);return
    require(a.plan_sha256==pin,"exact restore plan pin required")
    a.out.mkdir(mode=0o700)
    resource_pool._create(a.out/"plan.json",doc)
    def interrupted(_sig,_frame):
        raise InterruptedError("operator or service signal")
    signal.signal(signal.SIGTERM,interrupted)
    signal.signal(signal.SIGINT,interrupted)
    run(doc,a.out,wait_seconds=a.wait_seconds)


if __name__=="__main__":
    main()
