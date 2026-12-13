"""Canonical derived alignment views and observed all-r certificates.

The original run document remains an immutable MAX receipt projection. This
separate signed view provides the active numerical evaluation to backend and
browser consumers. Pair certificates are bound to the exact multiset of
binary64 differences; selection-dependent weighted scores cannot accidentally
reuse a certificate from a different sample scale.
"""
import copy
from collections import Counter
from functools import lru_cache
import hashlib
import json
import math

from benchmarks.mixture_alignment import RELATED, REVISION
from benchmarks.weighted_alignment import MINIMUM, WEIGHTED, sample_scale
from .mixture_publication import base_key, require
from .version_publication import encode, digest
from .exact_psi import exact_grouped

SCHEMA = "ivanka.assembler-bench.canonical-mixture-view.v1"
COVERED = "covered_alignment_score"
METRICS = ("alignment", "diagnostic:"+COVERED+":higher",
           "diagnostic:"+WEIGHTED+":higher")


def numeric(v):
    return type(v) in (int, float) and math.isfinite(v)


def base_measurement(row, tool, registry):
    ev=row.get("unmapped_to_covered_evidence",{}).get(tool) or row.get("measurement_evidence",{}).get(tool)
    if not ev:
        return None
    image=ev.get("image_sha256")
    output=ev.get("conseq_sha256") or ev.get("output_sha256")
    if not image or not output:
        return None
    alias=row["alias"].removeprefix("S-")
    item=registry["base"].get(base_key(alias,tool,image,output))
    if item is not None:
        require(item["alias"]==alias and item["tool"]==tool
                and item["image_sha256"]==image and item["covered_sha256"]==output,
                "canonical baseline binding differs")
        pin=ev.get("input_sha256")
        if isinstance(pin,str) and "conseq_sha256" in ev:
            require(item["input_sha256"]==pin,"canonical baseline input differs")
    return item


def stage(item, name):
    value=(item or {}).get(name)
    return value["score"] if value is not None else None


def row_values_from(run, samples, registry, *, raw_mode=False):
    from benchmarks.raw_multitruth_alignment import FAMILIES
    families=FAMILIES if raw_mode else RELATED
    rows={}
    for s in samples:
        values={}
        ds=s.get("diagnostics",{})
        related=s.get("family") in families and (run["cohort"]=="synthetic" or s["alias"].startswith("S-"))
        for tool in run["tools"]:
            if tool in s.get("failures",[]):
                continue
            if related:
                item=base_measurement(s,tool,registry)
                if raw_mode:
                    uncovered=covered=(item or {}).get("score")
                else:
                    uncovered,covered=stage(item,"uncovered"),stage(item,"covered")
            else:
                uncovered=s.get("score",{}).get(tool)
                covered=ds.get(tool,{}).get(COVERED)
            if numeric(uncovered) or numeric(covered):
                values[tool]=[uncovered,covered]
        # Preserve the existing fixed-rival weight evidence. This is a
        # separate coverage estimator, not a score derived from MAX.
        minimum=next((d[MINIMUM] for d in ds.values() if numeric(d.get(MINIMUM))),None)
        rows[s["alias"]]={"family":s.get("family"),"values":values,"minimum":minimum}
    return rows


def row_values(run, registry, *, raw_mode=False):
    return row_values_from(run, run["samples"], registry, raw_mode=raw_mode)


def catalog(run,evidence,identities):
    """Mirror exact-image coalescing; different input variants never alias."""
    items={x["id"]:x for x in evidence["assemblers"]}
    roster={x["id"]:x for x in run.get("roster",[])}
    entries={}
    def actual(receipt):
        return identities.get(receipt,{}).get("container_image_id")
    def push(k,tool,image,cases,*,legacy=False,preferred=False,epoch=0,overlay=False):
        entries.setdefault(k,{"tool":tool,"identity":image,"actual":actual(image),
            "cases":list(cases),"legacy":legacy,"preferred":preferred,"epoch":epoch,"overlay":overlay})
    def belongs(c):
        return run["cohort"]=="combined" or c["cohort"]==run["cohort"]
    for tool in run["tools"]:
        item=items.get(tool,{})
        p={**roster.get(tool,{}).get("provenance",{}),
           **run.get("micall_fork_provenance",{}).get("images",{}).get(tool,{})}
        image=p.get("image_sha256") or run.get("images",{}).get(tool) or item.get("image_sha256")
        push(tool,tool,image,[])
        for v in item.get("previous_versions",[]):
            cases=[c for c in v.get("cases",[]) if belongs(c)]
            pilots=[p["case"] for p in v.get("pilot_only_cases",[]) if belongs(p["case"])]
            if cases or pilots:
                push(tool+"--"+v["image_sha256"],tool,v["image_sha256"],cases,legacy=True)
    for v in evidence.get("image_versions",[]):
        if v["tool"] not in run["tools"]:
            continue
        cases=[c for c in v["cases"] if belongs(c)]
        if not cases:
            continue
        existing=next((x for x in entries.values() if x["tool"]==v["tool"] and not x["overlay"]
                       and (x["identity"]==v["identity"] or x["actual"]==v["container_image_id"])),None)
        if existing is not None and v["kind"]=="image":
            existing["cases"].extend(c for c in cases if c.get("input_variant") and not any(
                x["cohort"]==c["cohort"] and x["canonical_alias"]==c["canonical_alias"]
                for x in existing["cases"]))
            continue
        k=v["tool"]+"--"+v["identity"]
        push(k,v["tool"],v["identity"],cases,preferred=v.get("preferred") is True,
             epoch=v.get("source_epoch",0),overlay=v["kind"]=="overlay")
        entries[k]["actual"]=v["container_image_id"]
    return entries


def version_measurement(entry,c,registry):
    value=registry["versions"].get(c.get("evidence_sha256"))
    if value is not None:
        # For a coalesced base receipt identity, compare against the actual
        # container image recorded by the exact image-ID registry.
        require(value["identity"] in (entry["identity"],entry["actual"])
                and value["tool"]==entry["tool"] and value["alias"]==c["canonical_alias"]
                and value["input_sha256"]==c["input_sha256"],"canonical version binding differs")
    if entry["legacy"] and c.get("output_sha256"):
        value=registry["base"].get(base_key(c["canonical_alias"],entry["tool"],
                                            entry["identity"],c["output_sha256"]))
    return value


def all_values_from(run,samples,evidence,registry,identities,*,raw_mode=False):
    from benchmarks.raw_multitruth_alignment import FAMILIES
    families=FAMILIES if raw_mode else RELATED
    rows=row_values_from(run,samples,registry,raw_mode=raw_mode)
    entries=catalog(run,evidence,identities)
    base_scale={alias:sample_scale({t:v[1] for t,v in r["values"].items()}) for alias,r in rows.items()}
    for key,entry in entries.items():
        for c in entry["cases"]:
            alias=(("S-" if c["cohort"]=="synthetic" else "R-") if run["cohort"]=="combined" else "")+c["canonical_alias"]
            if alias not in rows:
                if not c.get("input_variant"):
                    continue
                rows[alias]={"family":c.get("family"),"values":{},"minimum":None}
            r=rows[alias]
            if c["outcome"]!="success":
                r["values"].pop(key,None)
                continue
            if c["cohort"]=="synthetic" and (r["family"] or c.get("family")) in families:
                value=version_measurement(entry,c,registry)
                if raw_mode:u=v=(value or {}).get("score")
                else:u,v=stage(value,"uncovered"),stage(value,"covered")
            else:
                historical=entry["legacy"] and "covered_score" not in c
                u=None if historical else c.get("uncovered_score")
                v=c.get("score") if historical else c.get("diagnostics",{}).get(COVERED)
            if numeric(u) or numeric(v):
                r["values"][key]=[u,v]
            else:
                r["values"].pop(key,None)
    cohorts=("real","synthetic") if run["cohort"]=="combined" else (run["cohort"],)
    default=[]
    for tool in run["tools"]:
        for cohort in cohorts:
            choices=[(k,v) for k,v in entries.items() if v["tool"]==tool and v["preferred"] and not v["overlay"]
                     and any(c["cohort"]==cohort and c["outcome"]=="success" for c in v["cases"])]
            newest=max(choices,key=lambda x:(x[1]["epoch"],x[0]),default=None)
            key=newest[0] if newest else tool
            if key not in default:default.append(key)
    for alias,r in rows.items():
        r["base_scale"]=base_scale.get(alias,100)
    return rows,entries,default


def all_values(run,evidence,registry,identities,*,raw_mode=False):
    return all_values_from(run,run["samples"],evidence,registry,identities,
                           raw_mode=raw_mode)


def deltas(rows, a,b,metric, *, scale_tools=None):
    values=[]
    for row in rows.values():
        av,bv=row["values"].get(a),row["values"].get(b)
        if av is None or bv is None:continue
        i=0 if metric=="alignment" else 1
        x,y=av[i],bv[i]
        if not numeric(x) or not numeric(y):continue
        delta=x-y
        if metric==METRICS[2]:
            minimum=row["minimum"]
            if minimum is None:continue
            scale=max(row["base_scale"],sample_scale({t:v[1] for t,v in row["values"].items()
                                                       if t in scale_tools}))
            delta=(1-minimum)*(delta/scale)
        values.append(delta)
    return values


def vector(values):
    return tuple(sorted(Counter(values).items()))


@lru_cache(maxsize=8192)
def proof_for(grouped):
    """All-r sufficient certificates and exact refutations, never guess.

    Hard cases remain explicitly unresolved. A separate exhaustive audit can
    resolve them without stalling live publication.
    """
    if not grouped:return None
    try:
        proof=exact_grouped(grouped)
    except (ValueError,ArithmeticError,OverflowError):
        return {"status":"unresolved","proof":None}
    return {"status":"unresolved" if proof.get("proof_incomplete") else
            "dominates" if proof["positive_all_nonnegative"] else "does-not-dominate",
            "proof":proof}


def certificate(values):
    groups=vector(values)
    proof=proof_for(groups)
    if proof is None:return None
    return {"vector":[list(x) for x in groups],**copy.deepcopy(proof)}


def _build_view(run,samples,evidence,registry,identities,raw_mode,source_sha256):
    rows,entries,default=all_values_from(run,samples,evidence,registry,identities,raw_mode=raw_mode)
    metrics={m:{} for m in METRICS}
    for a in entries:
        for b in entries:
            if a==b:continue
            for m in METRICS[:2]:
                c=certificate(deltas(rows,a,b,m))
                if c is not None:metrics[m].setdefault(a,{})[b]=[c]
    # Weighted scale changes with the selected version set. Certify base,
    # default, and all-version scales, and use only exact vector matches.
    for tools in (set(run["tools"]),set(default),set(entries)):
        for a in sorted(tools):
            for b in sorted(tools):
                if a==b:continue
                c=certificate(deltas(rows,a,b,METRICS[2],scale_tools=tools))
                if c is not None:
                    bucket=metrics[METRICS[2]].setdefault(a,{}).setdefault(b,[])
                    if c not in bucket:bucket.append(c)
    return {"rows":rows,"default_tools":default,"tools":list(entries),
            "metrics":metrics,"source_sha256":source_sha256}


def build(report,evidence,identities,*,raw_mode=False):
    from .raw_publication import REVISION as RAW_REVISION
    registry=evidence["raw_alignment" if raw_mode else "mixture_alignment"]
    views={}
    for run in report["runs"]:
        if run["cohort"] not in ("synthetic","combined") or run.get("archive"):continue
        views[run["id"]]=_build_view(run,run["samples"],evidence,registry,identities,raw_mode,digest(encode(run)))
    return {"schema":SCHEMA,"revision":RAW_REVISION if raw_mode else REVISION,"views":views}


def _spooled_source_sha256(meta,sample_paths):
    """Canonical run digest from spooled metadata and canonical samples.

    Reconstructs ``digest(encode(run))`` in sorted-key order without
    parsing the run: metadata values are small and sample files already
    hold each sample's canonical encoding.
    """
    hasher=hashlib.sha256()
    keys=sorted(set(meta)|{"samples"})
    hasher.update(b"{")
    for position,key in enumerate(keys):
        if position:
            hasher.update(b",")
        hasher.update(json.dumps(key,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8"))
        hasher.update(b":")
        if key=="samples":
            hasher.update(b"[")
            for number,sample_path in enumerate(sample_paths):
                if number:
                    hasher.update(b",")
                hasher.update(sample_path.read_bytes())
            hasher.update(b"]")
        else:
            hasher.update(json.dumps(meta[key],sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8"))
    hasher.update(b"}\n")
    return hasher.hexdigest()


def validate_runs_streaming(spooled,evidence,identities,*,raw_mode=False):
    """Streaming equivalent of :func:`validate` over spooled runs.

    Each run view is built and compared one run at a time; derived rows
    are discarded before the next run instead of retaining every view.
    """
    from .raw_publication import REVISION as RAW_REVISION
    got=evidence["raw_alignment" if raw_mode else "mixture_alignment"].get("canonical")
    if got is None:
        return
    require(isinstance(got,dict) and got.get("schema")==SCHEMA
            and got.get("revision")==(RAW_REVISION if raw_mode else REVISION)
            and isinstance(got.get("views"),dict),
            "canonical mixture/raw view or certificate differs")
    registry=evidence["raw_alignment" if raw_mode else "mixture_alignment"]
    seen=set()
    for run in spooled:
        meta=run.meta
        if meta["cohort"] not in ("synthetic","combined") or meta.get("archive"):continue
        expected=_build_view(meta,run.iter_samples(),evidence,registry,identities,raw_mode,_spooled_source_sha256(meta,run.sample_paths))
        require(got["views"].get(meta["id"])==expected,"canonical mixture/raw view or certificate differs")
        seen.add(meta["id"])
    require(seen==set(got["views"]),"canonical mixture/raw view or certificate differs")


def validate(report,evidence,identities,*,raw_mode=False):
    got=evidence["raw_alignment" if raw_mode else "mixture_alignment"].get("canonical")
    if got is not None:
        require(got==build(report,evidence,identities,raw_mode=raw_mode),"canonical mixture/raw view or certificate differs")
