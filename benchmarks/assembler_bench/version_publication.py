"""Register exact benchmark sources and publish their verified image versions.

The live registry is private and append-only. The public projection exports
only neutral numeric values, anonymous cohort aliases, exact identities and
receipt digests. It never changes the canonical archive or invents scores.
"""
import argparse
from contextlib import contextmanager, nullcontext
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile

from benchmarks.harness_fault import external_kill
from . import collect_memo, run_storage
from .public_metrics import CATALOG
from .public_case_metrics import synthetic
from .public_view import assert_clean_object
from .public_vocabulary import contains_private_identifier

DEFAULT = Path("/workspace/ivanka-version-publication-registry")
HEX = re.compile(r"[0-9a-f]{64}\Z")
COMMIT = re.compile(r"[0-9a-f]{40}\Z")
TOOL = re.compile(r"[a-z0-9_-]+\Z")
ALIAS = re.compile(r"(?:R[0-9]{3}|H[0-9]{3}|B[0-9]{3})(?:-[0-9a-f]{16})?\Z")
# Cohort of a public case and the prefix its alias carries. "hidden" is the
# blind physical set of docs/bench/blind-test.md, published on its own branch.
COHORT_PREFIX = {"real": "R", "synthetic": "H", "hidden": "B"}
DESCRIBE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._+-]{0,119}\Z")
SCHEMA = "ivanka.assembler-bench.image-version.v1"
REQUEST = "ivanka.assembler-bench.version-source.v1"
COLLECTION_STATUS = "ivanka.assembler-bench.version-collection-status.v1"
# Keep the durable failure view small even when many stale requests persist.
MAX_COLLECTION_ERRORS = 200
# Fixed stage vocabulary: unlike exception messages, it cannot grow with
# private paths, input identities or the number of registered requests.
COLLECTION_STAGES = ("request", "source_manifest", "adapter", "validation",
                     "ready_read", "merge", "ready_write")
CALIBRATION = "ivanka.assembler-bench.frozen-calibration-source.v1"
CORE_CAMPAIGN = "ivanka.assembler-bench.core-campaign-source.v1"
HIDDEN_CAMPAIGN = "ivanka.assembler-bench.hidden-campaign-source.v1"
CORE_CALIBRATION = "ivanka.assembler-bench.core-calibration-source.v1"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(value):
    return hashlib.sha256(value).hexdigest()


def encode(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def _source_path(path, pin):
    path=Path(path)
    require(path.is_absolute() and path.resolve()==path
            and not path.is_symlink() and HEX.fullmatch(pin),"invalid evidence path or pin")
    return path


def _pinned_bytes(path, pin, *, max_bytes=None):
    path=_source_path(path,pin)

    def identity(info):
        return (info.st_dev, info.st_ino, info.st_size,
                info.st_mtime_ns, info.st_ctime_ns)

    # Open without following the final symlink or blocking on a FIFO.
    # Check the opened file and the path again after the read: the
    # cleanup process can move or retire source files concurrently.
    try:
        fd=os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError as exc:
        raise ValueError("invalid evidence path or pin") from exc
    try:
        before=os.fstat(fd)
        require(stat.S_ISREG(before.st_mode),"invalid evidence path or pin")
        require(max_bytes is None or before.st_size <= max_bytes,
                "metadata size exceeded")
        with os.fdopen(fd,"rb",closefd=False) as stream:
            raw=stream.read() if max_bytes is None else stream.read(max_bytes+1)
            require(max_bytes is None or len(raw) <= max_bytes,
                    "metadata size exceeded")
            after=os.fstat(fd)
    finally:
        os.close(fd)
    require(path.resolve()==path and
            identity(before)==identity(after)==identity(path.lstat()) and
            len(raw)==before.st_size,"version source changed during read")
    require(digest(raw)==pin,"version source digest differs")
    return raw


def pinned(path, pin):
    return json.loads(_pinned_bytes(path,pin))


def _sync_directory(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _archive_path(registry, pin, *, directory="source-specs"):
    require(HEX.fullmatch(pin),"invalid archive pin")
    require(directory in ("source-specs","metadata-dependencies"),"invalid archive directory")
    folder=Path(registry)/directory
    require(folder.resolve()==folder and not folder.is_symlink(),"unsafe source archive")
    if folder.exists():
        require(folder.is_dir() and folder.stat().st_mode & 0o077 == 0,
                "unsafe source archive")
    return folder/(pin+".json")


def _archive_source(registry, pin, raw, *, directory="source-specs"):
    """Retain exact private metadata bytes, never replace an existing digest."""
    require(digest(raw)==pin,"version source digest differs")
    target=_archive_path(registry,pin,directory=directory)
    target.parent.mkdir(mode=0o700,exist_ok=True)
    require(target.parent.is_dir() and not target.parent.is_symlink()
            and target.parent.stat().st_mode & 0o077 == 0,"unsafe source archive")
    if target.exists() or target.is_symlink():
        require(_pinned_bytes(target,pin)==raw,"archived source differs")
        _sync_directory(target.parent)
        _sync_directory(target.parent.parent)
        return
    fd,tmp=tempfile.mkstemp(prefix=".source-",suffix=".pending",dir=target.parent)
    pending=Path(tmp)
    try:
        with os.fdopen(fd,"wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(pending,target,follow_symlinks=False)
        except FileExistsError:
            require(_pinned_bytes(target,pin)==raw,"archived source differs")
        _sync_directory(target.parent)
        _sync_directory(target.parent.parent)
    finally:
        pending.unlink(missing_ok=True)


def _request_document(registry, req):
    """Use a pinned private copy only if the original manifest is absent."""
    path=_source_path(req["path"],req["sha256"])
    try:
        path.lstat()
    except FileNotFoundError:
        return pinned(_archive_path(registry,req["sha256"]),req["sha256"])
    raw=_pinned_bytes(path,req["sha256"])
    doc=json.loads(raw)
    _archive_source(registry,req["sha256"],raw)
    return doc


# Git metadata is immutable per commit, but the lookup runs in the caller's
# working directory, so results are cached per (cwd, source). Repeated
# publication of the same source otherwise spawns two git processes each time.
_DESCRIBE = {}
_EPOCH = {}


def _epoch(source):
    key = (os.getcwd(), source)
    cached = _EPOCH.get(key)
    if cached is not None:
        return cached
    epoch = 0
    try:
        epoch = int(subprocess.check_output(["git", "show", "-s", "--format=%ct", source],
                                            text=True, stderr=subprocess.DEVNULL))
    except (OSError, ValueError, subprocess.SubprocessError):
        epoch = 0
    _EPOCH[key] = epoch
    return epoch


def describe(source, tool):
    require(COMMIT.fullmatch(source), "invalid source commit")
    key = (os.getcwd(), tool, source)
    cached = _DESCRIBE.get(key)
    if cached is not None:
        return cached
    value = source[:12]
    if tool == "ivanka":
        try:
            found = subprocess.check_output(["git", "describe", "--tags", "--always", source],
                                            text=True, stderr=subprocess.DEVNULL).strip()
            if DESCRIBE.fullmatch(found):
                value = found
        except (OSError, subprocess.SubprocessError):
            pass
    _DESCRIBE[key] = value
    return value


def register(kind, path, pin, *, registry=DEFAULT, preferred=False, baseline=None,
             baseline_sha256=None):
    raw=_pinned_bytes(path,pin)
    doc=json.loads(raw)
    schemas={"selected":"ivanka.p1.selected-readback.v1",
             "overlay":"ivanka.p1.development-campaign.v1",
             "physical-pair":"ivanka.p0.paired-guarded-diagnostic.v1",
             "frozen-calibration":CALIBRATION,
             "core-campaign":CORE_CAMPAIGN,
             "core-calibration":CORE_CALIBRATION,
             "hidden-campaign":HIDDEN_CAMPAIGN}
    require(kind in schemas and doc.get("schema")==schemas[kind],"unsupported version source")
    require(type(preferred) is bool and (kind not in ("overlay","frozen-calibration","core-campaign",
                                                      "core-calibration","hidden-campaign") or not preferred),
            "experimental source cannot be automatic default")
    req={"schema":REQUEST,"kind":kind,"path":str(path),"sha256":pin,"preferred":preferred}
    if kind=="physical-pair":
        require(baseline is not None and HEX.fullmatch(baseline_sha256 or "")
                and doc["baseline_sha256"]==baseline_sha256,"physical baseline pin required")
        req.update(baseline=str(baseline),baseline_sha256=baseline_sha256)
    registry=Path(registry)
    require(registry.is_dir() and registry.resolve()==registry,"registry not installed")
    _archive_source(registry,pin,raw)
    folder=registry/"requests";folder.mkdir(exist_ok=True)
    data=encode(req); target=folder/(digest(data)+".json")
    if target.exists():
        require(target.read_bytes()==data,"registry identity drift")
    else:
        run_storage.atomic_write(target,data,sync_parent=True)
    _sync_directory(registry)
    print("VERSION_PUBLICATION_REGISTERED",target.stem,flush=True)
    return target.stem


def register_if_installed(kind, path, pin, **kwargs):
    if DEFAULT.is_dir():
        register(kind,path,pin,**kwargs)


def canonical():
    from benchmarks.expanded.p1_full464_controller import DEFAULT_DATA,PINS,input_fingerprint
    root=Path(DEFAULT_DATA)
    doc=pinned(root/"cohort.json",PINS["cohort.json"])
    return {r["id"]:(f"H{i:03d}",input_fingerprint(r["sha256"]),r["id"].rsplit("-s",1)[0])
            for i,r in enumerate(sorted(doc["cases"],key=lambda r:r["id"]),1)}


def metric(value):
    return type(value) in (int,float) and math.isfinite(value) and value>=0


def version(tool, source, image, *, preferred=False, artifact=None):
    epoch = _epoch(source) if tool == "ivanka" else 0
    identity=image if artifact is None else digest(encode([image,artifact]))
    return {"schema":SCHEMA,"tool":tool,"source_commit":source,
            "git_describe":describe(source,tool),"source_epoch":epoch,"identity":identity,
            "container_image_id":image,"kind":"image" if artifact is None else "overlay",
            **({"artifact_sha256":artifact} if artifact is not None else {}),
            "preferred":preferred,"cases":[]}


def case(alias, family, cohort, fingerprint, arm, evidence, *, variant=False, rescore=None):
    require(HEX.fullmatch(fingerprint) and HEX.fullmatch(evidence),"invalid case digest")
    status=arm["status"]
    require(status in ("success","failed"),"not a terminal observation")
    success=status=="success"
    row={"canonical_alias":alias+("-"+fingerprint[:16] if variant else ""),
         "cohort":cohort,"input_sha256":fingerprint,"evidence_sha256":evidence,
         "outcome":"success" if success else "failure",
         "covered_score":None,"uncovered_score":None,"runtime_seconds":None,
         "diagnostics":{}}
    if family:row["family"]=family
    if variant:row["input_variant"]=fingerprint
    if not success:return row
    require(metric(arm["score"]),"invalid covered score")
    row["covered_score"]=arm["score"]
    ds=synthetic(arm)
    ds["covered_alignment_score"]=arm["score"]
    if rescore is not None:
        require(rescore["covered"]["score"]==arm["score"],"covered rescore differs")
        row["uncovered_score"]=rescore["uncovered"]["score"]
        ds.update(rescore["low_coverage"])
    peak=arm.get("peak_sampled_rss_bytes")
    if arm.get("ram_origin")=="whole_container_sampled_rss_bytes" and metric(peak):
        ds["peak_ram_observed_mib"]=peak/1048576
    if (arm.get("timing_origin")=="micall_in_container_monotonic_v1"
            or arm.get("timing",{}).get("timing_origin")=="micall_in_container_monotonic_v1"):
        if metric(arm.get("seconds")):row["runtime_seconds"]=arm["seconds"]
    row["diagnostics"]={k:v for k,v in ds.items() if k in CATALOG and metric(v)}
    return row


def synthetic_rescore(arm, data):
    # The selected readback has already verified the exact command and
    # covered output. Recompute uncovered from the actual retained sibling.
    from benchmarks.uncovered_scoring import evaluate
    mounts=[x.removesuffix(":/results:rw") for x in arm.get("argv",[])
            if x.endswith(":/results:rw")]
    if len(mounts)!=1:return None
    folder=Path(mounts[0])
    if not (folder/"conseq_all.csv").is_file():return None
    doc=evaluate(folder,manifest=json.loads((data/"manifest.json").read_text()),
                 truth_path=data/"hidden-truth/haplotypes.fasta")
    require(doc==arm.get("uncovered_alignment"),"uncovered source readback differs")
    return doc


def mixture_table_pins(folder, covered, *, source_hashes=None, diagnostic_sha256=None):
    """Use table pins only from a verified terminal seal for this arm."""
    path=folder/"terminal_evidence.json"
    if not path.exists() and not path.is_symlink():
        return {}
    require(path.is_file() and not path.is_symlink()
            and (folder/"terminal_evidence.json.sha256").read_text().strip()==digest(path.read_bytes()),
            "mixture terminal seal differs")
    seal=json.loads(path.read_bytes())
    require(seal.get("sealed") is True and seal.get("schema")=="ivanka.retention.terminal.v1",
            "invalid mixture terminal seal")
    sources=seal["source_hashes"]
    if source_hashes is not None:
        require(sources==source_hashes,"mixture terminal source differs")
    elif diagnostic_sha256 is not None:
        require(sources.get("diagnostic_sha256")==diagnostic_sha256,
                "mixture diagnostic source differs")
    else:
        raise ValueError("missing mixture terminal binding")
    outputs=seal["metrics"]["outputs"]
    require(outputs["conseq.csv"]["sha256"]==covered,"mixture terminal consensus differs")
    return {name:outputs[name]["sha256"] for name in ("nuc.csv","insertions.csv")
            if outputs.get(name,{}).get("sha256") is not None}


def selected_versions(req, spec, *, mixture_registry=None):
    from benchmarks.expanded import p1_selected_readback as rb
    from benchmarks.expanded.p1_full464_controller import DEFAULT_DATA
    rows,_=rb.collect(spec,include_partial=True,report_missing_existing=True,historical_max=True)
    aliases=canonical()
    inv=pinned(spec["inventory_path"],spec["inventory_sha256"])
    replacements={r["parent"]:r for r in inv["replacement_candidate_cases"]}
    contracts=rb.selected.comparator_contracts()
    contracts["ivanka"]=rb.candidate_contract(spec)
    groups={}
    for row in rows:
        alias,original,family=aliases[row["id"]]
        variant=bool(row.get("selected_input"))
        if variant:
            choice=replacements[row["id"]]
            require(choice["input_sha256"]==row["input_sha256"]
                    and choice["case"]==row["selected_input"],"replacement fingerprint drift")
            data=Path(choice["candidate_root"])/choice["case"]
        else:
            require(row["input_sha256"]==original,"original input fingerprint drift")
            data=Path(DEFAULT_DATA)/row["id"]
        for tool,arm in row["results"].items():
            if not variant and tool!="ivanka":continue  # immutable original rival archive
            c=contracts[tool]
            require(arm.get("sha256")==c["image"],"terminal image differs")
            if tool not in groups:
                groups[tool]=version(tool,c["source"],c["image"],
                                     preferred=req["preferred"] and tool=="ivanka")
            v=groups[tool]
            proof=digest(encode(arm))
            rescore=synthetic_rescore(arm,data) if arm["status"]=="success" else None
            item=case(alias,family,"synthetic",row["input_sha256"],arm,
                      proof,variant=variant,rescore=rescore)
            v["cases"].append(item)
            if mixture_registry is not None and arm["status"]=="success":
                from .mixture_publication import version_score
                mounts=[x.removesuffix(":/results:rw") for x in arm.get("argv",[])
                        if x.endswith(":/results:rw")]
                if len(mounts)==1:
                    folder=Path(mounts[0])
                    covered=arm["final_dominant"]["conseq_csv_sha256"]
                    pins=mixture_table_pins(folder,covered,source_hashes=arm["source_hashes"])
                    version_score(mixture_registry,v,item,folder,data,rescore,
                                  covered_pin=covered,table_pins=pins)
                    from .raw_publication import version_score as raw_version_score
                    raw_version_score(mixture_registry,v,item,folder,data,covered=covered,
                                      source_hashes=arm["source_hashes"])
    return list(groups.values())



def register_frozen_calibration(root, plan, plan_sha, *, registry=DEFAULT):
    """Archive an exact armed campaign source before any grant is issued."""
    from benchmarks.expanded import calibration_readback as rb
    from benchmarks.expanded.calibration_rival import ORIGINAL_RIVALS
    from benchmarks.expanded.p1_full464_controller import DEFAULT_DATA
    root=Path(root).resolve()
    campaign_path=root/"campaign.json"
    pin=digest(campaign_path.read_bytes())
    campaign=pinned(campaign_path,pin)
    tool=campaign.get("calibration_rival")
    require(tool in ORIGINAL_RIVALS,"publication requires frozen original rival")
    selected=rb.campaign_identity(campaign,tool=tool,
        source=campaign["candidate_source_commit"],image=campaign["candidate_image"],
        plan_sha=plan_sha,receipt_sha=campaign["receipt_sha256"])
    plan=Path(plan).absolute()
    _pinned_bytes(plan,plan_sha)
    rb.execution.load_plan(plan,plan_sha,Path(DEFAULT_DATA),selected)
    spec={"schema":CALIBRATION,"campaign_path":str(campaign_path),
          "campaign_sha256":pin,"plan_path":str(plan),"plan_sha256":plan_sha}
    path=root/"version-source.json"
    run_storage.atomic_write(path,encode(spec))
    return register("frozen-calibration",path,digest(path.read_bytes()),registry=registry)


def frozen_calibration_versions(req, spec, *, mixture_registry=None):
    """Replay guarded terminal observations, never publish prelaunch refusals."""
    from benchmarks.expanded import calibration_readback as rb
    from benchmarks.expanded.calibration_rival import ORIGINAL_RIVALS
    from benchmarks.expanded.p1_full464_controller import DEFAULT_DATA,input_fingerprint
    require(set(spec)=={"schema","campaign_path","campaign_sha256","plan_path","plan_sha256"}
            and spec["schema"]==CALIBRATION and not req["preferred"],
            "invalid frozen calibration source")
    campaign_path=Path(spec["campaign_path"])
    require(campaign_path.name=="campaign.json","invalid calibration campaign path")
    campaign=pinned(campaign_path,spec["campaign_sha256"])
    tool=campaign["calibration_rival"]
    require(tool in ORIGINAL_RIVALS,"publication requires frozen original rival")
    source,image=campaign["candidate_source_commit"],campaign["candidate_image"]
    plan_path=Path(spec["plan_path"])
    plan_sha=spec["plan_sha256"]
    _pinned_bytes(plan_path,plan_sha)
    report=rb.collect(campaign_path.parent,campaign_sha=spec["campaign_sha256"],
        plan_path=plan_path,plan_sha=plan_sha,parent_root=Path(DEFAULT_DATA),
        tool=tool,source=source,image=image,receipt_sha=campaign["receipt_sha256"])
    if not report["records"]:
        return []
    aliases=canonical()
    v=version(tool,source,image)
    for record in report["records"]:
        require(record["tool"]==tool and record["source_commit"]==source
                and record["image"]==image and record["plan_sha256"]==plan_sha,
                "calibration readback identity differs")
        cid=record["case"]
        plan=rb.execution.load_plan(plan_path,plan_sha,Path(DEFAULT_DATA),[cid])
        entry=plan["cases"][cid]
        require(entry["parent_id"]==record["parent"]
                and entry["candidate_sha256"]==record["candidate_sha256"],
                "calibration candidate identity differs")
        data=Path(plan["candidate_root"])
        folder=Path(record["evidence_root"])
        row=pinned(folder/"case.json",record["case_sha256"])
        pinned(folder/"terminal_evidence.json",record["terminal_sha256"])
        arm=rb.historical.verify_row(folder.parent,row,source,image,data,entry["candidate_sha256"])
        require(record["status"]==("verified" if arm["status"]=="success" else "failed"),
                "calibration terminal outcome differs")
        alias,original,family=aliases[record["parent"]]
        fingerprint=input_fingerprint(entry["candidate_sha256"])
        require(fingerprint!=original,"calibration variant equals original input")
        rescore=synthetic_rescore(arm,data/cid) if arm["status"]=="success" else None
        item=case(alias,family,"synthetic",fingerprint,arm,digest(encode(arm)),
                  variant=True,rescore=rescore)
        v["cases"].append(item)
        if mixture_registry is not None and arm["status"]=="success":
            from .mixture_publication import version_score
            from .raw_publication import version_score as raw_version_score
            covered=arm["final_dominant"]["conseq_csv_sha256"]
            pins=mixture_table_pins(folder,covered,source_hashes=arm["source_hashes"])
            version_score(mixture_registry,v,item,folder,data/cid,rescore,
                          covered_pin=covered,table_pins=pins)
            raw_version_score(mixture_registry,v,item,folder,data/cid,covered=covered,
                              source_hashes=arm["source_hashes"])
    return [v]


def _published_ivanka_images(registry):
    """List exact Ivanka images that already have published measurements."""
    images = set()
    ready = Path(registry) / "ready"
    if not ready.is_dir() or ready.is_symlink():
        return images
    for path in sorted(ready.glob("*.json")):
        try:
            values = json.loads(path.read_bytes())
        except (OSError, ValueError):
            continue
        if not isinstance(values, list):
            continue
        for v in values:
            if not isinstance(v, dict) or v.get("tool") != "ivanka":
                continue
            image = v.get("container_image_id")
            if isinstance(image, str) and HEX.fullmatch(image):
                images.add(image)
    return images


READY_NAME = re.compile(r"[0-9a-f]{64}\.json\Z")


def _image_hints_path():
    """A cache, on the user's own disk, of which readback last held an image.

    It only says where to look first; the answer always comes from the
    readback itself, so a lost or stale cache costs one full scan.
    """
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "ivanka" / "published-ivanka-image-hints.json"


def _holds_ivanka_image(path, image):
    try:
        values = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return False
    return isinstance(values, list) and any(
        isinstance(v, dict) and v.get("tool") == "ivanka"
        and v.get("container_image_id") == image for v in values)


def _ivanka_image_published(registry, image):
    """True when a ready readback holds a published measurement of this exact image.

    Reading every readback takes many minutes on a busy storage disk, so the
    readback that last held the image is read first, and a full scan stops
    at the first readback that holds it.
    """
    ready = Path(registry) / "ready"
    if not ready.is_dir() or ready.is_symlink() or not HEX.fullmatch(image or ""):
        return False
    hints_path = _image_hints_path()
    try:
        hints = json.loads(hints_path.read_text())
    except (OSError, ValueError):
        hints = {}
    if not isinstance(hints, dict):
        hints = {}
    key = str(ready.absolute()) + "|" + image
    name = hints.get(key)
    if isinstance(name, str) and READY_NAME.fullmatch(name):
        path = ready / name
        if path.is_file() and not path.is_symlink() and _holds_ivanka_image(path, image):
            return True
    for path in sorted(ready.glob("*.json")):
        if _holds_ivanka_image(path, image):
            if READY_NAME.fullmatch(path.name):
                hints[key] = path.name
                try:
                    hints_path.parent.mkdir(parents=True, exist_ok=True)
                    run_storage.atomic_write(hints_path, json.dumps(hints, sort_keys=True).encode())
                except OSError:
                    pass
            return True
    return False


def register_core_campaign(root, *, registry=DEFAULT, portable_receipt=None):
    """Archive an exact armed ordinary campaign source before any grant is issued.

    A previously measured integrated image or a newly built image with
    its verified portable postbuild receipt may be registered. Only original
    canonical physical or synthetic inputs are accepted. The
    sealed terminal receipts are collected later; nothing here authorizes a
    launch, consumes a grant, or invents a score.
    """
    from benchmarks.expanded import p0_physical_evidence as physical
    from benchmarks.expanded.p1_full464_controller import DEFAULT_DATA, PINS
    root = Path(root).resolve()
    require(root.is_dir() and not root.is_symlink(), "campaign root must be canonical")
    campaign_path = root / "campaign.json"
    require(not campaign_path.is_symlink(), "campaign manifest is symlinked")
    pin = digest(campaign_path.read_bytes())
    campaign = pinned(campaign_path, pin)
    require(campaign.get("schema") == "ivanka.core.parallel-campaign.v1"
            and campaign.get("armed") is True
            and campaign.get("calibration_plan_sha256") is None
            and campaign.get("calibration_rival") is None,
            "publication requires an armed ordinary core campaign")
    source = campaign.get("candidate_source_commit")
    image = campaign.get("candidate_image")
    require(COMMIT.fullmatch(source or "") and HEX.fullmatch(image or ""),
            "invalid coherent candidate identity")
    selected = campaign.get("explicit_case_list")
    require(selected and len(set(selected)) == len(selected), "empty or duplicate campaign roster")
    cohort = pinned(Path(DEFAULT_DATA) / "cohort.json", PINS["cohort.json"])
    known = {row["id"] for row in cohort["cases"]}
    for case_id in selected:
        alias = case_id.removeprefix("physical-canary-")
        if case_id != alias:
            require(alias in physical.ROSTER, "noncanonical physical arm")
        else:
            require(case_id in known, "noncanonical synthetic arm")
    if portable_receipt is None:
        require(_ivanka_image_published(registry, image),
                "candidate image has no published measurement")
    else:
        from benchmarks.expanded.p1_bounded_pilot_runner import (
            require_portable_image_identity_verified,
        )
        require(campaign.get("retained_integrated_image") is not True,
                "retained campaign does not use a portable postbuild receipt")
        require_portable_image_identity_verified(
            source, image, postbuild_receipt=portable_receipt,
            postbuild_receipt_sha256=campaign["receipt_sha256"])
    spec = {"schema": CORE_CAMPAIGN, "campaign_path": str(campaign_path),
            "campaign_sha256": pin}
    path = root / "version-source.json"
    run_storage.atomic_write(path, encode(spec))
    return register("core-campaign", path, digest(path.read_bytes()), registry=registry)


HIDDEN_SALT = "hidden-salt"
# The hidden cohort's own registry: its rows never enter the open one, so the
# open collector and publisher never see them (and the hidden publisher sees
# nothing else).
HIDDEN_REGISTRY = Path("/workspace/ivanka-hidden-publication-registry")


def hidden_salt(registry):
    """The hidden host's own secret: published digests are keyed by it.

    An input fingerprint or an evidence digest could otherwise confirm a guess
    about which FASTQ files the hidden samples are. The salt is made once in
    the hidden registry and never leaves the host.
    """
    path = Path(registry) / HIDDEN_SALT
    if not path.exists():
        run_storage.atomic_write(path, os.urandom(32).hex().encode(), sync_parent=True)
    require(not path.is_symlink() and path.is_file(), "unsafe hidden salt")
    salt = path.read_bytes().strip()
    require(re.fullmatch(rb"[0-9a-f]{64}", salt) is not None, "invalid hidden salt")
    return salt


def keyed(salt, value):
    import hmac
    return hmac.new(salt, value.encode(), hashlib.sha256).hexdigest()


def _hidden_campaign(campaign_path, pin):
    campaign = pinned(campaign_path, pin)
    require(campaign.get("schema") == "ivanka.core.parallel-campaign.v1"
            and campaign.get("armed") is True
            and campaign.get("calibration_plan_sha256") is None
            and HEX.fullmatch(campaign.get("physical_cohort_sha256") or ""),
            "hidden publication requires an armed campaign on the hidden physical cohort")
    rival = campaign.get("calibration_rival")
    tool = "ivanka" if rival is None else rival
    require(TOOL.fullmatch(tool), "invalid hidden arm tool")
    source, image = campaign.get("candidate_source_commit"), campaign.get("candidate_image")
    require(COMMIT.fullmatch(source or "") and HEX.fullmatch(image or ""),
            "invalid hidden arm identity")
    selected = campaign.get("explicit_case_list")
    require(selected and len(set(selected)) == len(selected)
            and all(re.fullmatch(r"physical-canary-B[0-9]{3}", c) for c in selected),
            "hidden campaign roster must be B### physical cases")
    return campaign, tool, source, image, selected


def register_hidden_campaign(root, cohort_spec, *, registry=HIDDEN_REGISTRY):
    """Register an armed campaign on the hidden physical cohort (any of the seven tools).

    Its cases publish as the "hidden" cohort (B### aliases) and only to the
    hidden branch, so they never meet the open R001..R198 rows.
    """
    require(Path(registry).resolve() != DEFAULT.resolve(),
            "hidden campaigns never register with the open registry")
    Path(registry).mkdir(exist_ok=True)
    root = Path(root).resolve()
    require(root.is_dir() and not root.is_symlink(), "campaign root must be canonical")
    campaign_path = root / "campaign.json"
    require(not campaign_path.is_symlink(), "campaign manifest is symlinked")
    pin = digest(campaign_path.read_bytes())
    campaign, *_ = _hidden_campaign(campaign_path, pin)
    cohort_spec = Path(cohort_spec)
    require(digest(cohort_spec.read_bytes()) == campaign["physical_cohort_sha256"],
            "hidden cohort spec differs from the campaign's")
    spec = {"schema": HIDDEN_CAMPAIGN, "campaign_path": str(campaign_path),
            "campaign_sha256": pin, "cohort_path": str(cohort_spec),
            "cohort_sha256": campaign["physical_cohort_sha256"]}
    path = root / "version-source.json"
    run_storage.atomic_write(path, encode(spec))
    return register("hidden-campaign", path, digest(path.read_bytes()), registry=registry)


def hidden_campaign_versions(req, spec, *, registry=HIDDEN_REGISTRY):
    """Replay a hidden campaign's sealed physical arms, exactly as the open ones.

    Aliases are the B### case names; the input fingerprint and the evidence
    digest are keyed by the host's salt, so the rows hold numbers only.
    """
    from benchmarks.expanded.p1_full464_controller import input_fingerprint
    require(set(spec) == {"schema", "campaign_path", "campaign_sha256", "cohort_path",
                          "cohort_sha256"}
            and spec["schema"] == HIDDEN_CAMPAIGN and not req["preferred"],
            "invalid hidden campaign source")
    campaign_path = Path(spec["campaign_path"])
    require(campaign_path.name == "campaign.json", "invalid hidden campaign path")
    campaign, tool, source, image, selected = _hidden_campaign(campaign_path,
                                                               spec["campaign_sha256"])
    require(campaign["physical_cohort_sha256"] == spec["cohort_sha256"], "hidden cohort differs")
    cohort = pinned(Path(spec["cohort_path"]), spec["cohort_sha256"])
    cases = cohort.get("cases")
    require(isinstance(cases, dict) and set(selected) <= set(cases), "hidden roster differs")
    roster = {cid.removeprefix("physical-canary-") for cid in cases}
    salt = hidden_salt(registry)
    root = campaign_path.parent.resolve()
    v = None
    for case_id in selected:
        alias = case_id.removeprefix("physical-canary-")
        home = root / case_id
        require(not home.is_symlink(), "campaign batch is symlinked")
        batch = home / "result"
        if batch.is_symlink() or not (batch / "summary.json").is_file():
            continue
        item = cases[case_id]
        hashes = {"reads/R1.fastq.gz": item["r1_sha256"], "reads/R2.fastq.gz": item["r2_sha256"]}
        read = physical_arm_readback(batch, case_id, alias, source, image, hashes,
                                     input_fingerprint(hashes), roster=roster)
        if read is None:
            continue
        fingerprint, arm, rescore = read
        if v is None:
            v = version(tool, source, image)
        v["cases"].append(case(alias, None, "hidden", keyed(salt, fingerprint), arm,
                               keyed(salt, digest(encode(arm))), rescore=rescore))
    return [] if v is None else merge([], [v])


RETRY = re.compile(r"retry-[0-9]{4}\Z")

# Guard teardowns of a started arm that the host's own safety system caused:
# the watchdog withdrew readiness, a global STOP, a lost binding or container
# identity, or the guard's own heartbeat went stale. The candidate neither
# exited nor hit one of its limits, so this is interrupted infrastructure,
# not a scientific assembler failure (as for watchdog_failed since a3d3ca1,
# and the PX infrastructure reasons). Candidate limits such as wall_limit,
# rss or oom_kill, and every exit of the assembler itself, stay failures.
INFRASTRUCTURE_INTERRUPTIONS = frozenset({
    "watchdog_failed", "watchdog_unavailable", "global_stop",
    "binding_unavailable", "identity_lost", "heartbeat_stale",
})


def infrastructure_interruption(arm, guard):
    """A run the host, not the candidate, ended; never published.

    Either a sealed guard teardown, or a container killed from outside
    (SIGKILL with no out-of-memory kill in its own kernel accounting).
    """
    if external_kill(arm, guard):
        return True
    return (arm.get("status") == "failed"
            and arm.get("error") in INFRASTRUCTURE_INTERRUPTIONS
            and (guard or {}).get("status") == "fail_closed"
            and arm.get("exit_code") is None
            and arm.get("score") is None)


def sealed_retry(home, case_id, source, image, data, case_hashes):
    """Return the one sealed retry batch after a verified prelaunch refusal.

    The base attempt consumed no measurement when its single ledger row is a
    verified pre-spawn refusal (capacity, STOP, watchdog or binding). A later
    sealed attempt is then the first actual execution and must not stay
    unpublished merely because the base directory has no summary. Ambiguous
    multiple sealed retries require explicit reconciliation.
    """
    from benchmarks.expanded import p1_synthetic_readback as p1rb
    home = Path(home)
    base = home / "result"
    if base.is_symlink() or not base.is_dir():
        return None
    ledger = base / "results.jsonl"
    if ledger.is_symlink() or not ledger.is_file():
        return None
    rows = [json.loads(line) for line in ledger.read_text().splitlines()
            if line.strip()]
    if not (len(rows) == 1 and rows[0].get("case_id") == case_id
            and p1rb.prelaunch_refusal(base, rows[0], source, image, data,
                                      case_hashes) is not None):
        return None
    sealed = []
    for folder in sorted(home.iterdir(), key=lambda path: path.name):
        if (folder.is_symlink() or not folder.is_dir()
                or RETRY.fullmatch(folder.name) is None):
            continue
        result = folder / "result"
        if result.is_symlink() or not (result / "summary.json").is_file():
            continue
        sealed.append(result)
    require(len(sealed) <= 1, "multiple sealed retries require reconciliation")
    return sealed[0] if sealed else None


def physical_arm_readback(batch, case_id, alias, source, image, hashes, fingerprint,
                          *, roster=None):
    """Replay one sealed physical arm: (input fingerprint, arm, rescore), or None.

    None means a prelaunch refusal or an infrastructure interruption: pending,
    never published. The open and the hidden physical cohorts share this.
    """
    from benchmarks.expanded import p0_physical_evidence as physical
    from benchmarks.expanded import p0_release_readback as p0rb
    from benchmarks.expanded import p1_synthetic_readback as p1rb
    from benchmarks.expanded.p1_full464_controller import input_fingerprint
    roster = physical.ROSTER if roster is None else roster
    rows = physical.read_rows(batch / "results.jsonl")
    require(len(rows) == 1 and rows[0]["case_id"] == case_id,
            "batch ledger differs from singleton case")
    row = rows[0]
    reason = p1rb.prelaunch_refusal_reason(row)
    if reason is not None:
        folder = batch / case_id
        require(not folder.is_symlink() and folder.is_dir()
                and (folder / "case.json").is_file()
                and not (folder / "case.json").is_symlink(),
                "physical refusal case differs")
        case_row = json.loads((folder / "case.json").read_bytes())
        require(case_row == row
                and row.get("candidate_source_commit") == source
                and row.get("candidate_image") == image
                and (row.get("result") or {}).get("sha256") == image
                and row.get("case_hashes") == hashes
                and row.get("input_sha256") == fingerprint
                and row.get("input_sha256") == input_fingerprint(hashes),
                "physical candidate input differs")
        source_hashes = (row.get("result") or {}).get("source_hashes") or {}
        require(source_hashes.get("image_id") == image
                and all(source_hashes.get(k) == v for k, v in hashes.items()),
                "physical refusal source binding differs")
        p1rb.verify_prelaunch_refusal_evidence(folder, row, source_hashes, hashes, reason)
        # A refusal is not a measurement and must not block unrelated
        # sealed arms in the same campaign.
        return None
    verified = list(physical.batch_rows(batch, image, source, roster=roster))
    require(len(verified) == 1 and verified[0][0] == alias
            and verified[0][2] == row["result"],
            "batch receipt differs from verified physical arm")
    require(verified[0][1] == fingerprint and row["case_hashes"] == hashes,
            "physical candidate input differs")
    p0rb.verify_seal(batch, row, hashes, image)
    arm = verified[0][2]
    if ((arm["status"] == "failed" and arm.get("error") == "watchdog_failed")
            or infrastructure_interruption(arm, row.get("guard"))):
        # Sealed post-spawn infrastructure interruption with exact
        # teardown proof, not a scientific assembler failure. Leave
        # pending; never publish or invent a score.
        return None
    rescore = None
    if arm["status"] == "success" and arm.get("uncovered_alignment") is not None:
        from benchmarks.uncovered_scoring import evaluate, physical_panel
        from benchmarks.expanded.p1_physical_score import PANEL, PROJECTS, HXB2
        folder = batch / case_id
        rescore = evaluate(folder, panel=physical_panel(PROJECTS, HXB2, PANEL))
        require(rescore == arm["uncovered_alignment"],
                "physical uncovered readback differs")
        outputs = arm.get("output_sha256") or {}
        require({"conseq.csv", "conseq_all.csv"} <= set(outputs)
                and rescore["covered"]["output_sha256"] == outputs["conseq.csv"]
                and rescore["uncovered"]["output_sha256"] == outputs["conseq_all.csv"],
                "physical sealed output digests differ")
    return verified[0][1], arm, rescore


def core_campaign_versions(req, spec, *, mixture_registry=None):
    """Replay ordinary guarded terminal observations, never invent a score.

    Physical arms publish the actual sealed score output; synthetic arms reuse
    the existing sealed readback plus rescore/raw/mixture. Failures are
    preserved as failure rows and covered/uncovered scores stay distinct.
    Incomplete cases stay pending and prelaunch refusals are never published.
    """
    from benchmarks.expanded import p0_physical_evidence as physical
    from benchmarks.expanded import p0_release_readback as p0rb
    from benchmarks.expanded import p1_synthetic_readback as p1rb
    from benchmarks.expanded.p1_full464_controller import (
        DEFAULT_DATA, DEFAULT_FROZEN, PINS, assemble_row, load_frozen,
    )
    require(set(spec) == {"schema", "campaign_path", "campaign_sha256"}
            and spec["schema"] == CORE_CAMPAIGN and not req["preferred"],
            "invalid core campaign source")
    campaign_path = Path(spec["campaign_path"])
    require(campaign_path.name == "campaign.json", "invalid core campaign path")
    campaign = pinned(campaign_path, spec["campaign_sha256"])
    require(campaign.get("schema") == "ivanka.core.parallel-campaign.v1"
            and campaign.get("armed") is True
            and campaign.get("calibration_plan_sha256") is None
            and campaign.get("calibration_rival") is None,
            "publication requires an armed ordinary core campaign")
    source, image = campaign["candidate_source_commit"], campaign["candidate_image"]
    require(COMMIT.fullmatch(source) and HEX.fullmatch(image),
            "invalid coherent candidate identity")
    selected = campaign["explicit_case_list"]
    require(selected and len(set(selected)) == len(selected), "empty or duplicate campaign roster")
    root = campaign_path.parent.resolve()
    data = Path(DEFAULT_DATA)
    cohort = pinned(data / "cohort.json", PINS["cohort.json"])
    known = {row["id"]: row["sha256"] for row in cohort["cases"]}
    require(len(known) == 464, "464 canonical cases required")
    original, frozen_hash = load_frozen(
        DEFAULT_FROZEN, PINS["phase-synthetic464/results.jsonl"], known)
    _original_physical, pairs, _weights = p0rb.canonical_inputs()
    fingerprint_of = {alias: row["input_sha256"] for alias, row in _original_physical.items()}
    aliases = canonical()
    v = None
    for case_id in selected:
        alias = case_id.removeprefix("physical-canary-")
        physical_arm = case_id != alias
        if physical_arm:
            require(alias in physical.ROSTER, "noncanonical physical arm")
        else:
            require(case_id in known, "noncanonical synthetic arm")
        home = root / case_id
        require(not home.is_symlink(), "campaign batch is symlinked")
        batch = home / "result"
        if batch.is_symlink():
            continue
        if not (batch / "summary.json").is_file():
            batch = (None if physical_arm else
                     sealed_retry(home, case_id, source, image, data, known[case_id]))
            if batch is None:
                continue
        if v is None:
            v = version("ivanka", source, image)
        if physical_arm:
            read = physical_arm_readback(batch, case_id, alias, source, image, pairs[alias],
                                         fingerprint_of[alias])
            if read is None:
                continue
            fingerprint, arm, rescore = read
            v["cases"].append(case(alias, None, "real", fingerprint, arm,
                                   digest(encode(arm)), rescore=rescore))
            continue
        ledger = batch / "results.jsonl"
        require(not ledger.is_symlink() and ledger.is_file(), "missing batch ledger")
        raw_rows = [json.loads(line) for line in ledger.read_text().splitlines()
                    if line.strip()]
        if (len(raw_rows) == 1 and raw_rows[0].get("case_id") == case_id
                and p1rb.prelaunch_refusal(batch, raw_rows[0], source, image, data,
                                          known[case_id]) is not None):
            # A refusal is not a measurement and must not block unrelated
            # sealed arms in the same campaign.
            continue
        rows = p1rb.validate_batch(batch, source, image, known, frozen_hash,
                                   require_sealed=True)
        require(len(rows) == 1 and rows[0]["case_id"] == case_id,
                "batch ledger differs from singleton case")
        row = rows[0]
        candidate = p1rb.verify_row(batch, row, source, image, data,
                                    known[case_id], require_sealed=True)
        if infrastructure_interruption(row.get("result") or {}, row.get("guard")):
            continue  # sealed infrastructure interruption: pending, not a failure
        control = original[case_id]
        matrix = assemble_row(case_id, candidate, control, frozen_hash,
                              known[case_id], control["truth_validation"],
                              control["family"], source, image)
        arm = matrix["results"]["ivanka"]
        halias, original_fp, family = aliases[case_id]
        require(matrix["input_sha256"] == original_fp, "original input fingerprint drift")
        proof = digest(encode(arm))
        rescore = (synthetic_rescore(arm, data / case_id)
                   if arm["status"] == "success" else None)
        item = case(halias, family, "synthetic", matrix["input_sha256"], arm,
                    proof, rescore=rescore)
        v["cases"].append(item)
        if mixture_registry is not None and arm["status"] == "success":
            from .mixture_publication import version_score
            mounts = [x.removesuffix(":/results:rw") for x in arm.get("argv", [])
                      if x.endswith(":/results:rw")]
            if len(mounts) == 1:
                folder = Path(mounts[0])
                covered = arm["final_dominant"]["conseq_csv_sha256"]
                pins = mixture_table_pins(folder, covered,
                                           source_hashes=arm["source_hashes"])
                version_score(mixture_registry, v, item, folder, data / case_id,
                              rescore, covered_pin=covered, table_pins=pins)
                from .raw_publication import version_score as raw_version_score
                raw_version_score(mixture_registry, v, item, folder, data / case_id,
                                  covered=covered, source_hashes=arm["source_hashes"])
    return [] if v is None or not v["cases"] else [v]


def _core_calibration_campaign(campaign_path, pin, plan_sha):
    campaign = pinned(campaign_path, pin)
    require(campaign.get("schema") == "ivanka.core.parallel-campaign.v1"
            and campaign.get("armed") is True
            and campaign.get("calibration_rival") is None
            and campaign.get("calibration_plan_sha256") == plan_sha
            and HEX.fullmatch(plan_sha or ""),
            "publication requires an armed candidate calibration campaign")
    source, image = campaign.get("candidate_source_commit"), campaign.get("candidate_image")
    require(COMMIT.fullmatch(source or "") and HEX.fullmatch(image or ""),
            "invalid coherent candidate identity")
    selected = campaign.get("explicit_case_list")
    require(selected and len(set(selected)) == len(selected), "empty or duplicate campaign roster")
    return campaign, source, image, selected


def register_core_calibration(root, plan, plan_sha, *, registry=DEFAULT, portable_receipt=None):
    """Archive an armed candidate run on calibrated (replacement) synthetic inputs.

    The same image as an ordinary core campaign, but every case is a
    pinned calibration-plan input, published as an input variant of its
    parent alias. Nothing here authorizes a launch or invents a score.
    """
    from benchmarks.expanded import calibration_execution as execution
    from benchmarks.expanded.p1_full464_controller import DEFAULT_DATA
    root = Path(root).resolve()
    require(root.is_dir() and not root.is_symlink(), "campaign root must be canonical")
    campaign_path = root / "campaign.json"
    require(not campaign_path.is_symlink(), "campaign manifest is symlinked")
    pin = digest(campaign_path.read_bytes())
    campaign, source, image, selected = _core_calibration_campaign(campaign_path, pin, plan_sha)
    from benchmarks.expanded import calibration_readback as rb
    rb.campaign_identity(campaign, tool="ivanka", source=source, image=image,
                         plan_sha=plan_sha, receipt_sha=campaign.get("receipt_sha256"))
    plan = Path(plan).absolute()
    _pinned_bytes(plan, plan_sha)
    execution.load_plan(plan, plan_sha, Path(DEFAULT_DATA), selected)
    if portable_receipt is None:
        require(_ivanka_image_published(registry, image),
                "candidate image has no published measurement")
    else:
        from benchmarks.expanded.p1_bounded_pilot_runner import (
            require_portable_image_identity_verified,
        )
        require_portable_image_identity_verified(
            source, image, postbuild_receipt=portable_receipt,
            postbuild_receipt_sha256=campaign["receipt_sha256"])
    spec = {"schema": CORE_CALIBRATION, "campaign_path": str(campaign_path),
            "campaign_sha256": pin, "plan_path": str(plan), "plan_sha256": plan_sha}
    path = root / "version-source.json"
    run_storage.atomic_write(path, encode(spec))
    return register("core-calibration", path, digest(path.read_bytes()), registry=registry)


def core_calibration_versions(req, spec, *, mixture_registry=None):
    """Replay sealed candidate terminals on calibrated inputs as input variants.

    Mirrors the frozen-rival calibration replay with the candidate as tool,
    so the guarded calibration readback decides what is terminal.
    """
    from benchmarks.expanded import calibration_readback as rb
    from benchmarks.expanded.p1_full464_controller import DEFAULT_DATA, input_fingerprint
    require(set(spec) == {"schema", "campaign_path", "campaign_sha256", "plan_path", "plan_sha256"}
            and spec["schema"] == CORE_CALIBRATION and not req["preferred"],
            "invalid core calibration source")
    campaign_path = Path(spec["campaign_path"])
    require(campaign_path.name == "campaign.json", "invalid core calibration campaign path")
    campaign, source, image, _selected = _core_calibration_campaign(
        campaign_path, spec["campaign_sha256"], spec["plan_sha256"])
    plan_path = Path(spec["plan_path"])
    plan_sha = spec["plan_sha256"]
    _pinned_bytes(plan_path, plan_sha)
    report = rb.collect(campaign_path.parent, campaign_sha=spec["campaign_sha256"],
                        plan_path=plan_path, plan_sha=plan_sha, parent_root=Path(DEFAULT_DATA),
                        tool="ivanka", source=source, image=image,
                        receipt_sha=campaign["receipt_sha256"])
    if not report["records"]:
        return []
    aliases = canonical()
    v = version("ivanka", source, image)
    for record in report["records"]:
        require(record["tool"] == "ivanka" and record["source_commit"] == source
                and record["image"] == image and record["plan_sha256"] == plan_sha,
                "calibration readback identity differs")
        cid = record["case"]
        plan = rb.execution.load_plan(plan_path, plan_sha, Path(DEFAULT_DATA), [cid])
        entry = plan["cases"][cid]
        require(entry["parent_id"] == record["parent"]
                and entry["candidate_sha256"] == record["candidate_sha256"],
                "calibration candidate identity differs")
        data = Path(plan["candidate_root"])
        folder = Path(record["evidence_root"])
        row = pinned(folder / "case.json", record["case_sha256"])
        pinned(folder / "terminal_evidence.json", record["terminal_sha256"])
        arm = rb.historical.verify_row(folder.parent, row, source, image, data,
                                       entry["candidate_sha256"])
        require(record["status"] == ("verified" if arm["status"] == "success" else "failed"),
                "calibration terminal outcome differs")
        if ((arm["status"] == "failed" and arm.get("error") == "watchdog_failed")
                or infrastructure_interruption(arm, row.get("guard"))):
            # As for ordinary core rows: a sealed guard teardown the host caused
            # is interrupted infrastructure, not an assembler failure. Leave the
            # variant pending for its rerun (intent 025); never publish it.
            continue
        alias, original, family = aliases[record["parent"]]
        fingerprint = input_fingerprint(entry["candidate_sha256"])
        require(fingerprint != original, "calibration variant equals original input")
        rescore = synthetic_rescore(arm, data / cid) if arm["status"] == "success" else None
        item = case(alias, family, "synthetic", fingerprint, arm, digest(encode(arm)),
                    variant=True, rescore=rescore)
        v["cases"].append(item)
        if mixture_registry is not None and arm["status"] == "success":
            from .mixture_publication import version_score
            from .raw_publication import version_score as raw_version_score
            covered = arm["final_dominant"]["conseq_csv_sha256"]
            pins = mixture_table_pins(folder, covered, source_hashes=arm["source_hashes"])
            version_score(mixture_registry, v, item, folder, data / cid, rescore,
                          covered_pin=covered, table_pins=pins)
            raw_version_score(mixture_registry, v, item, folder, data / cid, covered=covered,
                              source_hashes=arm["source_hashes"])
    return [v] if v["cases"] else []


def physical_pair_versions(req, doc):
    # This is the previously independently reviewed paired report, pinned
    # by the source registration and its exact physical baseline matrix.
    # No runtime or uncovered reading is present in that report.
    path=Path(req["baseline"])
    require(path.resolve()==path and digest(path.read_bytes())==req["baseline_sha256"]
            ==doc["baseline_sha256"],"physical baseline differs")
    baseline={r["id"]:r["input_sha256"] for r in map(json.loads,path.read_text().splitlines())}
    require(set(baseline)=={f"R{i:03d}" for i in range(1,199)},"physical roster differs")
    result=[]
    for role in ("incumbent","experiment"):
        v=version("ivanka",doc[role+"_commit"],doc[role+"_image"],
                  preferred=req["preferred"] and role=="experiment")
        for row in doc["rows"]:
            if row["status"]!="paired":continue
            arm={"status":"success","score":row[role+"_covered"]}
            v["cases"].append(case(row["id"],None,"real",baseline[row["id"]],arm,
                                     digest(encode([req["sha256"],role,row]))))
        result.append(v)
    return result


def overlay_versions(req, doc, *, mixture_registry=None):
    from benchmarks.expanded import p1_development_readback as rb
    from benchmarks.expanded.p1_full464_controller import DEFAULT_DATA
    from benchmarks.expanded import p1_development_overlay as d
    aliases=canonical();groups={}
    for item in doc["plans"]:
        plan=pinned(item["path"],item["sha256"])
        root=Path(plan["evidence_root"])
        if not (root/"diagnostic.json").is_file():continue
        result=rb.read(root/"diagnostic.json")
        if result.get("status")!="success":continue # prelaunch refusals are not measurements
        proof=rb.verify(item["path"],item["sha256"])
        prepared=rb.read(root/"prepared.json")
        calibration=prepared.get("calibration")
        # The immutable calibration binding includes the canonical parent.
        parent=plan["case"]
        if calibration is not None:
            parent=next((name for name in aliases if plan["case"].startswith(name+"-")),None)
        require(parent in aliases,"unrecognized diagnostic input")
        alias,original,family=aliases[parent]
        fingerprint=prepared["input_sha256"]
        variant=calibration is not None
        require(variant or fingerprint==original,"diagnostic original reads differ")
        data,_,_,_=d.case_binding(plan,Path(DEFAULT_DATA),Path(d.r.DEFAULT_FROZEN))
        from benchmarks.uncovered_scoring import evaluate
        rescore=evaluate(root/"outputs",manifest=json.loads((data/"manifest.json").read_text()),
                         truth_path=data/"hidden-truth/haplotypes.fasta")
        require(rescore==result["uncovered_alignment"],"diagnostic uncovered evidence differs")
        guard=result["guard"]["result"]
        arm={**result,"status":"success","seconds":result["timing"]["seconds"],
             "peak_sampled_rss_bytes":guard.get("peak_rss"),
             "ram_origin":"whole_container_sampled_rss_bytes" if guard.get("rss_sample_scope")
                 =="whole_container_process_tree" else None}
        key=(plan["source_commit"],plan["base_image"],plan["artifact_sha256"])
        if key not in groups:
            groups[key]=version("ivanka",key[0],key[1],artifact=key[2])
        v=groups[key]
        item=case(alias,family,"synthetic",fingerprint,arm,
                  proof["diagnostic_sha256"],variant=variant,rescore=rescore)
        v["cases"].append(item)
        if mixture_registry is not None:
            from .mixture_publication import version_score
            folder=root/"outputs"
            pins=mixture_table_pins(folder,rescore["covered"]["output_sha256"],
                                   diagnostic_sha256=proof["diagnostic_sha256"])
            for name in ("nuc.csv","insertions.csv"):
                pin=proof["output_sha256"].get(name)
                if pin is not None:
                    require(pins.get(name,pin)==pin,"diagnostic mixture table pin differs")
                    pins[name]=pin
            version_score(mixture_registry,v,item,folder,data,rescore,table_pins=pins)
            from .raw_publication import version_score as raw_version_score
            raw_version_score(mixture_registry,v,item,folder,data,covered=rescore["covered"]["output_sha256"],
                              diagnostic_sha256=proof["diagnostic_sha256"])
    return merge([],list(groups.values()))


def measurement_source(version, row):
    """The actual execution source, including alternate commits of one binary."""
    return row.get("source_commit",version["source_commit"])


def validate(versions):
    require(isinstance(versions,list),"invalid image version inventory")
    seen=set(); inputs={}
    for v in versions:
        require(set(v)<={"schema","tool","source_commit","git_describe","source_epoch",
                         "identity","container_image_id","kind","artifact_sha256","preferred",
                         "cases","other_attempts"} and
                v["schema"]==SCHEMA and TOOL.fullmatch(v["tool"]) and
                COMMIT.fullmatch(v["source_commit"]) and HEX.fullmatch(v["identity"]) and
                HEX.fullmatch(v["container_image_id"]) and DESCRIBE.fullmatch(v["git_describe"])
                and type(v["preferred"]) is bool
                and type(v.get("source_epoch",0)) is int and v.get("source_epoch",0)>=0,
                "invalid public version identity")
        key=(v["tool"],v["identity"])
        require(key not in seen,"duplicate public version");seen.add(key)
        kind=v["kind"]
        require((kind=="image" and v["identity"]==v["container_image_id"]) or
                (kind=="overlay" and not v["preferred"] and HEX.fullmatch(v["artifact_sha256"])
                 and v["identity"]==digest(encode([v["container_image_id"],v["artifact_sha256"]]))),
                "invalid executable identity")
        aliases=set()
        for i,c in enumerate(v["cases"]+v.get("other_attempts",[])):
            require(set(c)<={"canonical_alias","cohort","input_sha256","input_variant",
                            "evidence_sha256","outcome","covered_score","uncovered_score",
                            "runtime_seconds","diagnostics","family","source_commit"},"unexpected public case field")
            if "source_commit" in c:
                require(kind=="overlay" and COMMIT.fullmatch(c["source_commit"])
                        and c["source_commit"]!=v["source_commit"],"invalid alternate overlay source")
            alias=c["canonical_alias"]; fp=c["input_sha256"]; cohort=c["cohort"]
            require(ALIAS.fullmatch(alias) and HEX.fullmatch(fp) and HEX.fullmatch(c["evidence_sha256"])
                    and cohort in COHORT_PREFIX and alias.startswith(COHORT_PREFIX[cohort]),
                    "invalid public measurement binding")
            require((c.get("input_variant")==fp and alias.endswith("-"+fp[:16]))
                    if "-" in alias else "input_variant" not in c,"invalid input variant")
            key=(cohort,alias)
            require(inputs.get(key,fp)==fp,"mismatched public input")
            if i<len(v["cases"]):
                require(key not in aliases,"duplicate primary measurement")
                aliases.add(key)
            else:require(key in aliases,"additional attempt lacks primary measurement")
            inputs[key]=fp
            require(c["outcome"] in ("success","failure"),"invalid outcome")
            metrics=[c[k] for k in ("covered_score","uncovered_score","runtime_seconds")]
            require(all(x is None or metric(x) for x in metrics),"invalid numeric measurement")
            ds=c["diagnostics"]
            require(set(ds)<=set(CATALOG) and all(metric(x) for x in ds.values()),"invalid diagnostic")
            if c["outcome"]=="failure":
                require(all(x is None for x in metrics) and not ds,"failed arm carries values")
            else:require(metric(c["covered_score"]) and ds.get("covered_alignment_score")==c["covered_score"],
                         "missing covered measurement")
    assert_clean_object(versions)
    require(not contains_private_identifier(versions),"private data in image versions")


def merge(before, after):
    """Append exact versions and measurements, never silently replace an arm."""
    # Validate the persisted inventory before any dictionary projection:
    # an invalid duplicate must not disappear behind the last occurrence.
    validate(before)
    return _merge(before,after,validated_before=True)


def _merge(before,after,*,validated_before=False):
    entries={(v["tool"],v["identity"]):v for v in before}
    for v in after:
        key=v["tool"],v["identity"]
        if key not in entries:
            entries[key]=v
            continue
        old=entries[key]
        for k in ("container_image_id","kind","artifact_sha256"):
            require(old.get(k)==v.get(k),"version metadata conflict")
        same_source=old["source_commit"]==v["source_commit"]
        require(same_source or old["kind"]=="overlay","version metadata conflict")
        cases={(c["cohort"],c["canonical_alias"]):c for c in old["cases"]}
        attempts={c["evidence_sha256"]:c for c in old.get("other_attempts",[])}
        all_evidence={c["evidence_sha256"]:c for c in old["cases"]}|attempts
        for incoming in v["cases"]+v.get("other_attempts",[]):
            # The identity describes executable bytes, not a Git commit.
            # Keep the first source as the default and preserve the actual
            # source of every additional receipt from an identical overlay.
            c=dict(incoming)
            source=measurement_source(v,c)
            if source!=old["source_commit"]:
                require(old["kind"]=="overlay","version metadata conflict")
                c["source_commit"]=source
            else:
                c.pop("source_commit",None)
            ck=c["cohort"],c["canonical_alias"]
            evidence=c["evidence_sha256"]
            if evidence in all_evidence:
                require(all_evidence[evidence]==c,"immutable receipt measurement changed")
            elif ck in cases:
                require(cases[ck]["input_sha256"]==c["input_sha256"],"attempt input differs")
                attempts[evidence]=c
            else:cases[ck]=c
            all_evidence[evidence]=c
        entries[key]={**old,"preferred":old["preferred"] or v["preferred"],
                      "source_epoch":(v.get("source_epoch",old.get("source_epoch",0))
                                      if same_source else old.get("source_epoch",0)),
                      "cases":list(cases.values()),"other_attempts":list(attempts.values())}
    result=list(entries.values())
    if not validated_before or result!=before:
        validate(result)
    return result


@contextmanager
def _ready_transaction(registry):
    """Serialize cooperating ready-record writers, not source verification.

    A targeted manual collector can overlap the supervised full sweep.
    Both must read the current ready record under the same stable lock,
    or a later atomic replacement can discard the other's observations.
    """
    path = Path(registry) / ".ready-merge.lock"
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        require(stat.S_ISREG(os.fstat(fd).st_mode), "invalid ready merge lock")
        fcntl.flock(fd, fcntl.LOCK_EX)
        require(os.path.samestat(os.fstat(fd), path.lstat()), "ready merge lock replaced")
        yield
    finally:
        os.close(fd)


def _collection_status(registry,outcomes):
    """Persist the newest cycle so permanent request failures stay visible."""
    status={"schema":COLLECTION_STATUS,"requests":outcomes["requests"],
            "verified":outcomes["verified"],"error_total":outcomes["error_total"],
            "blocked":outcomes["blocked"],"errors":outcomes["errors"],
            "error_stages":outcomes["error_stages"],
            "blocked_errors":outcomes["blocked_errors"]}
    try:
        run_storage.atomic_write(registry/"collection-status.json",encode(status),sync_parent=True)
    except (OSError,ValueError) as exc:
        print("VERSION_COLLECTION_STATUS_ERROR",type(exc).__name__,str(exc)[:200],flush=True)
        return
    print("VERSION_COLLECTION_STATUS",outcomes["verified"],outcomes["error_total"],flush=True)


def _collect(registry, *, request=None, reuse=False):
    registry=Path(registry);ready=registry/"ready";ready.mkdir(exist_ok=True)
    # A full sweep reuses an established result whose every input is exactly
    # as its last verification recorded (collect_memo); a targeted run always
    # verifies in full.
    memo=collect_memo.Memo(registry) if reuse and request is None else None
    _sync_directory(registry)
    paths=sorted((registry/"requests").glob("*.json"))
    # First publication must not wait behind repeated scans of established
    # versions. Within each group retain cheap-before-expensive ordering.
    # Older ready files go first, so each established request gets revisited.
    def order(path):
        target=ready/path.name
        try:
            age=target.stat().st_mtime_ns
        except FileNotFoundError:
            age=-1
        try:
            large=json.loads(path.read_bytes()).get("kind")=="selected"
        except (ValueError,OSError):
            large=True
        return (age!=-1,large,age,path.name)
    paths.sort(key=order)
    outcomes={"requests":0,"verified":0,"error_total":0,"blocked":0,"errors":{},
              "blocked_errors":{},
              "error_stages":{name:{"blocked":0,"retained_ready":0}
                              for name in COLLECTION_STAGES}}
    for path in paths:
        if request is not None and path.stem!=request:continue
        outcomes["requests"]+=1
        stage="request"
        target=ready/path.name
        if memo is not None:
            count=memo.fresh(path,target)
            if count is not None:
                outcomes["verified"]+=1
                print("VERSION_SOURCE_VERIFIED",path.stem,count,"unchanged",flush=True)
                continue
        try:
            with (collect_memo.recording() if memo is not None else nullcontext()) as rec:
                req=pinned(path,path.stem)
                require(req["schema"]==REQUEST,"unknown version request")
                stage="source_manifest"
                doc=_request_document(registry,req)
                stage="adapter"
                adapter={"selected":selected_versions,"physical-pair":physical_pair_versions,
                         "overlay":overlay_versions,"frozen-calibration":frozen_calibration_versions,
                         "core-campaign":core_campaign_versions,
                         "core-calibration":core_calibration_versions,
                         "hidden-campaign":hidden_campaign_versions}[req["kind"]]
                values=(adapter(req,doc,mixture_registry=registry)
                        if req["kind"] in ("selected","overlay","frozen-calibration","core-campaign",
                                           "core-calibration") else
                        adapter(req,doc,registry=registry) if req["kind"]=="hidden-campaign"
                        else adapter(req,doc))
                stage="validation"
                validate(values)
                stage="ready_read"
                with _ready_transaction(registry):
                    require(not target.is_symlink(), "unsafe ready file")
                    prior=json.loads(target.read_bytes()) if target.exists() else []
                    stage="merge"
                    result=merge(prior,values)
                    stage="ready_write"
                    stable=target.exists() and result==prior
                    if stable:
                        # Unchanged: a durable rewrite of every established ready
                        # file each sweep kept the slow storage disk waiting on its
                        # journal all day. Only the age that orders the next sweep
                        # moves, without a sync.
                        os.utime(target)
                    else:
                        run_storage.atomic_write(target,encode(result),sync_parent=True)
            outcomes["verified"]+=1
            count=sum(len(v["cases"]) for v in result)
            if memo is not None:
                # Only a replay that left the ready file exactly as it was
                # proves the file is what this replay produces.
                if stable:
                    memo.save(path,target,rec,count)
                else:
                    memo.forget(path)
            print("VERSION_SOURCE_VERIFIED",path.stem,count,flush=True)
        except Exception as exc:
            if memo is not None:
                memo.forget(path)
            published=(ready/path.name).is_file()
            outcomes["error_total"]+=1
            outcomes["blocked"]+=not published
            outcomes["error_stages"][stage]["retained_ready" if published else "blocked"]+=1
            error={"type":type(exc).__name__,"reason":str(exc)[:500],
                   "ready":published,"stage":stage}
            if len(outcomes["errors"])<MAX_COLLECTION_ERRORS:
                outcomes["errors"][path.stem]=error
            # Reserve a separate sample for blocked requests. A large
            # historical error population must not hide current blockers.
            if not published and len(outcomes["blocked_errors"])<MAX_COLLECTION_ERRORS:
                outcomes["blocked_errors"][path.stem]=error
            print("VERSION_SOURCE_ERROR",path.stem,type(exc).__name__,str(exc)[:500],flush=True)
    if request is None:
        _collection_status(registry,outcomes)


def collect(registry, *, request=None, reuse=False):
    from .alignment_replay import exact_alignment_replay_cache
    with exact_alignment_replay_cache() as cache_info:
        _collect(registry,request=request,reuse=reuse)
        print("VERSION_ALIGNMENT_REPLAY_CACHE",cache_info(),flush=True)


def hidden_only(versions, hidden):
    """The open inventory never holds a hidden row; the hidden one holds nothing else."""
    require(all((c["cohort"]=="hidden")==hidden for v in versions
                for c in v["cases"]+v.get("other_attempts",[])),
            "hidden and open measurements cannot mix")


def apply(site, registry, *, hidden=False):
    path=Path(site)/"data/assembler-evidence.json"
    evidence=json.loads(path.read_bytes())
    versions=evidence.get("image_versions",[])
    validate(versions); hidden_only(versions,hidden)
    for ready in sorted((Path(registry)/"ready").glob("*.json")):
        try:
            request=pinned(Path(registry)/"requests"/ready.name,ready.stem)
            require(request["schema"]==REQUEST,"unknown ready request")
            require(ready.is_file() and not ready.is_symlink(),"unsafe ready file")
            values=json.loads(ready.read_bytes());validate(values);hidden_only(values,hidden)
            # Both the initial and each changed merged inventory are
            # validated. An exact unchanged merge needs no further check.
            versions=_merge(versions,values,validated_before=True)
        except (ValueError,KeyError,TypeError,OSError) as exc:
            print("VERSION_PUBLICATION_CONFLICT",ready.stem,str(exc)[:400],flush=True)
    evidence["image_versions"]=versions
    validate(versions); hidden_only(versions,hidden)
    run_storage.atomic_write(path,encode(evidence))
    print("VERSION_PUBLICATION_READY",len(versions),sum(len(v["cases"]) for v in versions),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--registry",type=Path,default=DEFAULT)
    sub=p.add_subparsers(dest="command",required=True)
    r=sub.add_parser("register");r.add_argument("kind");r.add_argument("path",type=Path)
    r.add_argument("sha256");r.add_argument("--preferred",action="store_true")
    r.add_argument("--baseline",type=Path);r.add_argument("--baseline-sha256")
    sub.add_parser("collect").add_argument("--request")
    c = sub.add_parser("register-core-campaign")
    c.add_argument("--campaign", type=Path, required=True,
                   help="armed ordinary core_parallel_campaign output root holding campaign.json")
    c.add_argument("--registry", type=Path, default=DEFAULT)
    c.add_argument("--portable-receipt", type=Path,
                   help="verified postbuild receipt for a newly built image")
    h = sub.add_parser("register-hidden-campaign")
    h.add_argument("--campaign", type=Path, required=True)
    h.add_argument("--cohort", type=Path, required=True, help="the hidden physical spec")
    h.add_argument("--registry", type=Path, default=HIDDEN_REGISTRY)
    k = sub.add_parser("register-core-calibration")
    k.add_argument("--campaign", type=Path, required=True,
                   help="armed candidate core_parallel_campaign root on a calibration plan")
    k.add_argument("--plan", type=Path, required=True)
    k.add_argument("--plan-sha256", required=True)
    k.add_argument("--registry", type=Path, default=DEFAULT)
    k.add_argument("--portable-receipt", type=Path)
    a=sub.add_parser("apply");a.add_argument("--site",type=Path,required=True)
    args=p.parse_args()
    if args.command=="register-core-campaign":
        register_core_campaign(args.campaign,registry=args.registry,
                               portable_receipt=args.portable_receipt)
    elif args.command=="register-hidden-campaign":
        register_hidden_campaign(args.campaign,args.cohort,registry=args.registry)
    elif args.command=="register-core-calibration":
        register_core_calibration(args.campaign,args.plan,args.plan_sha256,registry=args.registry,
                                  portable_receipt=args.portable_receipt)
    elif args.command=="register":
        register(args.kind,args.path,args.sha256,registry=args.registry,preferred=args.preferred,
                 baseline=args.baseline,baseline_sha256=args.baseline_sha256)
    elif args.command=="collect":
        collect(args.registry,request=args.request,reuse=args.request is None)
    else:apply(args.site,args.registry)


if __name__=="__main__":main()
