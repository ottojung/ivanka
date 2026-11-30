"""Observe running MiCall images without inventing execution from missing data."""
import json
import os
from pathlib import Path
import subprocess

SCHEMA="ivanka.assembler-bench.live-worker-activity.v1"
COHORTS=("real","synthetic")


def selected(root):
    source=Path(root)/"run_manifest.json"
    if not source.is_file():
        return set()
    value=json.loads(source.read_text())
    images=value.get("images")
    if not isinstance(images,dict):
        raise ValueError("invalid source-attested runner images")
    return set(images)


def _command(argv, env):
    return subprocess.run(argv,check=True,capture_output=True,text=True,
                          timeout=20,**({"env":env} if env else {}))


def _px_cohort(name, env, roots):
    """Classify a PX arm by its read-only mount, never by a tool-specific name."""
    try:
        mounts=json.loads(_command(["podman","inspect","--format",
            "{{json .Mounts}}",name],env).stdout)
    except (OSError,subprocess.SubprocessError,ValueError):
        return None
    source=next((item.get("Source") for item in mounts
                 if item.get("Destination")=="/reads"),None)
    if not source:
        return None
    for cohort,root in (roots or {}).items():
        if root and source.startswith(str(root)):
            return cohort
    return None


def running(images, storage_conf=None, cohort_roots=None, px=False):
    env=({**os.environ,"CONTAINERS_STORAGE_CONF":str(storage_conf)}
         if storage_conf else None)
    try:
        result=_command(["podman","ps","--format",
            "{{.Names}}\t{{.ImageID}}"],env)
    except (OSError,subprocess.SubprocessError):
        return None
    found={cohort:set() for cohort in COHORTS}
    for line in result.stdout.splitlines():
        parts=line.split("\t")
        if len(parts)!=2:
            raise ValueError("unrecognized running Podman container record")
        name,image=parts
        if px:
            if not name.startswith("px-"):
                continue
        elif not name.startswith("ivanka-bench-"):
            continue
        prefix=image.removeprefix("sha256:")
        matches=[key for key,value in images.items()
                 if value.startswith(prefix) and len(prefix)>=12]
        if len(matches)!=1:
            raise ValueError("running benchmark image differs from source images")
        if px:
            cohort=_px_cohort(name,env,cohort_roots)
            if cohort is None:
                continue  # never claim an unverified cohort for a live arm
        elif name.startswith("ivanka-bench-synth-"):
            cohort="synthetic"
        elif (name.startswith("ivanka-bench-iva-")
                or name.startswith("ivanka-bench-ivanka-")):
            cohort="real"
        else:
            raise ValueError("unknown benchmark container execution cohort")
        found[cohort].add(matches[0])
    return {cohort:sorted(names) for cohort,names in found.items()}


def snapshot(synthetic,physical,images,order=COHORTS,storage_conf=None,
             cohort_roots=None,px_images=None):
    """Observe the frozen and pinned PX stores independently.

    An unobservable store never becomes a publisher crash: the whole record
    degrades to unavailable instead of claiming a partial running set.
    """
    if set(order)!=set(COHORTS) or len(order)!=len(COHORTS):
        raise ValueError("unknown cohort execution priority")
    frozen_planned=selected(synthetic)|selected(physical)
    if frozen_planned-set(images):
        raise ValueError("running workload and frozen sources differ")
    px_images=px_images or {}
    empty={cohort:[] for cohort in COHORTS}
    try:
        frozen=running(images,cohort_roots=cohort_roots)
        pinned=(running(px_images,storage_conf=storage_conf,
                        cohort_roots=cohort_roots,px=True)
                if storage_conf else empty)
    except (ValueError,OSError,subprocess.SubprocessError):
        frozen=pinned=None
    activity=None
    if frozen is not None and pinned is not None:
        activity={cohort:sorted(set(frozen[cohort])|set(pinned[cohort]))
                  for cohort in COHORTS}
    planned=frozen_planned|set(px_images)
    return {"schema":SCHEMA,"status":"observed" if activity is not None
            else "unavailable","order":list(order),
            "running":activity if activity is not None else empty,
            "deferred":sorted((set(images)|set(px_images))-planned)}


def validate(record,report):
    if record is None:
        return
    expected={"schema","status","order","running","deferred"}
    tools=set(report["runs"][0]["tools"])
    if (set(record)!=expected or record["schema"]!=SCHEMA
            or record["status"] not in ("observed","unavailable")
            or set(record["order"])!=set(COHORTS)
            or len(record["order"])!=len(COHORTS)
            or set(record["running"])!=set(COHORTS)
            or not isinstance(record["deferred"],list)
            or len(set(record["deferred"]))!=len(record["deferred"])
            or set(record["deferred"])-tools):
        raise ValueError("invalid current MiCall worker activity")
    for cohort in COHORTS:
        names=record["running"][cohort]
        if (not isinstance(names,list) or len(set(names))!=len(names)
                or set(names)-tools or set(names)&set(record["deferred"])):
            raise ValueError("unknown or deferred assembler shown running")
    if record["status"]=="unavailable" and any(
            record["running"][cohort] for cohort in COHORTS):
        raise ValueError("cannot claim running tools without observation")
