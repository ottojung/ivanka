"""Plan, but never enact, an exact shared-store additional-image transition."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tomllib

from . import podman_readonly_store as reuse

SCHEMA = "ivanka.readonly-frozen-rival-transition.v1"
ROSTER = frozenset(("ivanka","iva","abyss","haploflow","megahit","spades","velvet"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def plain(path):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True)==path and path.is_file(),
            "expected a regular absolute nonsymlink file")
    return path


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(path, expected):
    raw = plain(path).read_bytes()
    require(reuse.SHA.fullmatch(expected) and digest(raw)==expected,"source pin differs")
    return raw


def plan(conf, conf_pin, source, namespace, attestation, attestation_pin,
         *, run=subprocess.run):
    """Read-only on live and archived storage. No launch or deployment authority."""
    conf = plain(conf)
    source,namespace = reuse.absolute(source),reuse.absolute(namespace)
    original = pinned(conf,conf_pin)
    storage = tomllib.loads(original.decode())
    require(set(storage)=={"storage"} and
            set(storage["storage"])=={"driver","graphroot","runroot"} and
            storage["storage"]["driver"]=="overlay",
            "transition expects the exact simple overlay storage configuration")
    graph = reuse.absolute(storage["storage"]["graphroot"])
    runtime = reuse.absolute(storage["storage"]["runroot"])
    roots = (graph,runtime,source,namespace)
    require(all(a!=b and a not in b.parents and b not in a.parents
                for i,a in enumerate(roots) for b in roots[i+1:]),
            "storage roots overlap")
    info = reuse.command(conf,["info","--format","json"],run)["store"]
    require((info["graphRoot"],info["runRoot"],info["graphDriverName"])==
            (str(graph),str(runtime),"overlay"),"live store differs from pinned configuration")
    frozen = json.loads(pinned(attestation,attestation_pin))["images"]
    require(set(frozen)==ROSTER,"frozen assembler roster differs")
    metadata=plain(source/"overlay-images/images.json")
    before=metadata.read_bytes()
    rows=json.loads(before)
    archive={r["id"]:r for r in rows}
    require(len(rows)==len(archive),"duplicate archived image IDs")
    listed=reuse.command(conf,["images","-a","--no-trunc","--format","json"],run)
    active={r["Id"].removeprefix("sha256:") for r in listed}
    observed={}
    for tool,item in sorted(frozen.items()):
        image=item["image_sha256"]
        require(reuse.SHA.fullmatch(image),"invalid frozen image ID")
        if image in active:
            observed[tool]={"image_id":image,"status":"already_present"}
            continue
        require(image in archive,"frozen image missing from archived store")
        manifest=archive[image]["digest"].removeprefix("sha256:")
        receipt=reuse.verify(source,namespace,image,manifest,run)
        require(receipt["source_metadata_sha256"]==digest(before),
                "archived metadata changed during roster preflight")
        observed[tool]={"image_id":image,"status":"read_only_preflight","receipt":receipt}
    require(any(r["status"]=="read_only_preflight" for r in observed.values()),
            "no missing frozen images need additional store")
    require(metadata.read_bytes()==before and pinned(conf,conf_pin)==original and
            digest(pinned(attestation,attestation_pin))==attestation_pin,
            "transition source changed")
    proposed=original.rstrip()+b"\n[storage.options]\nadditionalimagestores = ["+json.dumps(str(source)).encode()+b"]\n"
    decoded=tomllib.loads(proposed.decode())
    require({k:v for k,v in decoded["storage"].items() if k!="options"}==storage["storage"]
            and decoded["storage"]["options"]=={"additionalimagestores":[str(source)]},
            "proposed configuration changes more than image lookup")
    return {"schema":SCHEMA,"current_conf_sha256":conf_pin,
            "proposed_conf_sha256":digest(proposed),"graphroot":str(graph),
            "runroot":str(runtime),"archived_store":str(source),
            "archived_metadata_sha256":digest(before),
            "frozen_attestation_sha256":attestation_pin,"images":observed,
            "requires_quiescence":True,"requires_repin_and_watchdog_review":True,
            "execution_authorized":False,"deployment_authorized":False},proposed


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("conf","source","namespace","attestation","out"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--conf-sha256",required=True)
    p.add_argument("--attestation-sha256",required=True)
    a=p.parse_args()
    out=a.out.resolve()
    require(not a.out.exists() and not a.out.is_symlink(),"output already exists")
    result,proposed=plan(a.conf,a.conf_sha256,a.source,a.namespace,a.attestation,a.attestation_sha256)
    for root in (Path(result["graphroot"]),Path(result["runroot"]),
                 Path(result["archived_store"]),a.namespace.resolve()):
        require(out!=root and not out.is_relative_to(root),"output must be outside storage roots")
    out.mkdir(mode=0o700)
    (out/"proposed-storage.conf").write_bytes(proposed)
    (out/"plan.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print("READONLY_TRANSITION_PLAN",result["proposed_conf_sha256"],len(result["images"]))


if __name__=="__main__":
    main()
