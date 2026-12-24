"""Private durable cache and queue for independently recomputed final metrics."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import tempfile

from . import run_storage

SCHEMA = "ivanka.final-consensus-read-metric-cache.v1"
QUEUE = "ivanka.final-consensus-read-metric-queue.v1"
TOKEN = re.compile(r"(real:R[0-9]{3}|synthetic:H[0-9]{3}):[a-z0-9-]+")
KINDS = ("archive", "px")


def encode(doc):
    return json.dumps(doc,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def digest(doc):
    return hashlib.sha256(encode(doc)).hexdigest()


def require(condition,message):
    if not condition:
        raise ValueError(message)


def token(source):
    value = source["cohort"]+":"+source["alias"]+":"+source["tool"]
    require(TOKEN.fullmatch(value),"invalid metric cache identity")
    return value


_PREFETCHED = {}


def read_entry(path):
    """Return the bytes of one cache entry file.

    Entries are append-only and named by the binding they prove, so a
    folder's entries are read together, once, in on-disk (inode) order the
    first time this process needs one of them. On a busy hard disk that is
    many times faster than reading them one at a time in the order a report
    asks for them. An entry written after that read is read directly.
    Callers check the file before trusting the bytes, as before.
    """
    path = Path(path)
    folder = _PREFETCHED.get(path.parent)
    if folder is None:
        folder = _PREFETCHED[path.parent] = _prefetch(path.parent)
    data = folder.get(path.name)
    return data if data is not None else path.read_bytes()


def _prefetch(folder):
    try:
        entries = [e for e in os.scandir(folder)
                   if e.name.endswith(".json") and e.is_file(follow_symlinks=False)]
    except OSError:
        return {}
    entries.sort(key=lambda e: e.inode())
    found = {}
    for entry in entries:
        try:
            fd = os.open(entry.path, os.O_RDONLY | os.O_NOFOLLOW)
        except OSError:
            continue
        with os.fdopen(fd, "rb") as stream:
            found[entry.name] = stream.read()
    return found


def private_directory(path, *, create=True, optional=False):
    path = Path(path).absolute()
    require(not (create and optional),"optional cache directory is inspection-only")
    if create:
        path.mkdir(mode=0o700,parents=True,exist_ok=True)
    if optional and not path.exists() and not path.is_symlink():
        # Only a direct child of an already validated private directory
        # may be absent. Do not create it during a read-only inspection.
        private_directory(path.parent,create=False)
        require(path.resolve()==path,"unsafe absent cache directory")
        return path
    info = path.lstat()
    require(path.resolve()==path and info.st_uid==os.getuid()
            and stat.S_ISDIR(info.st_mode) and not info.st_mode&0o077,
            "metric cache needs a private owner-only directory")
    return path


class Cache:
    def __init__(self,root):
        self.root=private_directory(root)
        for kind in (*KINDS, "archive-upgrades"):
            private_directory(self.root/kind)

    def path(self,kind,name):
        require(kind in KINDS and TOKEN.fullmatch(name),"invalid metric cache path")
        return self.root/kind/(name+".json")

    def _read(self,path,kind,name):
        if not path.exists() and not path.is_symlink():
            return None
        require(path.resolve()==path and path.is_file() and path.stat().st_uid==os.getuid()
                and not path.stat().st_mode&0o077,"unsafe metric cache file")
        raw=path.read_bytes()
        doc=json.loads(raw)
        require(set(doc)=={"schema","kind","token","proof","proof_sha256"}
                and doc["schema"]==SCHEMA and doc["kind"]==kind
                and doc["token"]==name and token(doc["proof"]["source"])==name
                and digest(doc["proof"])==doc["proof_sha256"],
                "invalid metric cache proof")
        return doc["proof"]

    def get(self,kind,name):
        base=self._read(self.path(kind,name),kind,name)
        if kind=="archive":
            upgrade=self._read(self.root/"archive-upgrades"/(name+".json"),kind,name)
            if upgrade is not None:
                from .read_metrics_archive_publication import is_uncovered_completion
                require(base is not None and is_uncovered_completion(base,upgrade),
                        "invalid archive cache upgrade")
                return upgrade
        return base

    def put(self,kind,proof):
        name=token(proof["source"])
        path=self.path(kind,name)
        previous=self.get(kind,name)
        if previous is not None:
            if previous==proof:
                return False
            from .read_metrics_archive_publication import is_uncovered_completion
            require(kind=="archive" and is_uncovered_completion(previous,proof),
                    "immutable metric cache proof differs")
            # Keep the historical partial proof, even after filling the missing stage.
            path=self.root/"archive-upgrades"/(name+".json")
        doc={"schema":SCHEMA,"kind":kind,"token":name,"proof":proof,"proof_sha256":digest(proof)}
        fd,tmp=tempfile.mkstemp(prefix=".verified-",dir=path.parent)
        temporary=Path(tmp)
        try:
            with os.fdopen(fd,"wb") as stream:
                stream.write(encode(doc)+b"\n")
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.link(temporary,path)
            except FileExistsError:
                require(self.get(kind,name)==proof,"immutable metric cache proof differs")
                return False
            dfd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
            return True
        finally:
            temporary.unlink(missing_ok=True)

    def exists(self,kind,name):
        p=self.path(kind,name)
        if p.is_symlink():
            raise ValueError("symlinked metric cache file")
        return p.is_file()

    def needs_measurement(self,job):
        kind,name=job["kind"],job["token"]
        if not self.exists(kind,name):
            return True
        if kind=="archive" and job["tool"]=="micall-remap":
            return self.get(kind,name)["stages"]["uncovered"]["status"]=="unavailable"
        return False

    def entries(self,kind):
        require(kind in KINDS,"invalid cache kind")
        return {p.stem:self.get(kind,p.stem) for p in sorted((self.root/kind).glob("*.json"))}

    def queue(self,jobs):
        require(len({j["token"] for j in jobs})==len(jobs),"duplicate metric job")
        run_storage.atomic_write(self.root/"queue.json",encode({"schema":QUEUE,"jobs":jobs})+b"\n")

    def queue_revision(self):
        """Cheap notification for a newly replaced durable queue; not a proof."""
        path=self.root/"queue.json"
        try:
            info=path.lstat()
        except FileNotFoundError:
            return None
        require(stat.S_ISREG(info.st_mode) and info.st_uid==os.getuid()
                and not info.st_mode&0o022,"unsafe metric queue")
        return (info.st_dev,info.st_ino,info.st_mtime_ns,info.st_size)

    def jobs(self):
        path=self.root/"queue.json"
        if not path.exists():
            return []
        require(path.resolve()==path,"unsafe metric queue")
        doc=json.loads(path.read_bytes())
        require(set(doc)=={"schema","jobs"} and doc["schema"]==QUEUE,"invalid metric queue")
        require(len({j["token"] for j in doc["jobs"]})==len(doc["jobs"]),"duplicate queued metric job")
        for j in doc["jobs"]:
            require(j["kind"] in KINDS and TOKEN.fullmatch(j["token"]),"invalid metric job identity")
            require(j["token"]==token(j),"metric job token differs")
        return doc["jobs"]


def successful(value):
    return type(value) in (float,int) and math.isfinite(value) and value>=0


def jobs_from_site(site, *, progress=None):
    """Schedule successful public arms and optionally count their proof stages."""
    from benchmarks.weighted_alignment import ROSTER
    from .read_metrics_archive_publication import KEY as ARCHIVE
    from .read_metrics_publication import KEY as PX
    from .metric_catalog_read import catalog
    from .read_metrics_sidecar import PUBLIC_VALUES
    from .remap_runner import TOOL_ID
    site=Path(site)
    report=run_storage.read(site)
    evidence=json.loads((site/"data/assembler-evidence.json").read_bytes())
    cases={(item["id"],c["cohort"],c["canonical_alias"]):c
           for item in evidence["assemblers"] for c in item.get("cases",[])}
    jobs=[]
    if progress is not None:
        progress.update({kind:dict(successful=0,covered_measured=0,
                                   uncovered_measured=0,unbound=0,
                                   defined_values=dict.fromkeys(catalog(),0))
                         for kind in KINDS})
    for run in report["runs"]:
        cohort=run["cohort"]
        if cohort not in ("real","synthetic"):
            continue
        for row in run["samples"]:
            alias=row["alias"]
            for tool in run["tools"]:
                diag=row.get("diagnostics",{}).get(tool,{})
                covered=diag.get("covered_alignment_score",row.get("score",{}).get(tool))
                if tool in row.get("failures",[]) or not successful(covered):
                    continue
                base={"cohort":cohort,"alias":alias,"tool":tool}
                base.update(token=token(base),covered_score=covered)
                is_archive=tool in (*ROSTER,TOOL_ID)
                kind="archive" if is_archive else "px"
                case=cases.get((tool,cohort,alias))
                proof=(row.get(ARCHIVE,{}).get(tool) if is_archive
                       else case.get(PX) if case else None)
                if progress is not None:
                    counts=progress[kind]
                    counts["successful"]+=1
                    for stage in ("covered","uncovered"):
                        record = proof.get("stages",{}).get(stage,{}) if proof else {}
                        if record.get("status") == "measured":
                            counts[stage+"_measured"]+=1
                            # A measured stage can have scientifically undefined
                            # values, e.g. empty k-mer denominators. Count only
                            # actual values, never a stage marker or null as zero.
                            values = record["values"]
                            require(set(values) == set(PUBLIC_VALUES),
                                    "incomplete measured-stage metric values")
                            for key, value in values.items():
                                if value is not None:
                                    require(successful(value), "invalid measured-stage metric value")
                                    counts["defined_values"][stage+"_"+key] += 1
                if is_archive:
                    if proof is not None and not (tool==TOOL_ID and
                            proof["stages"]["uncovered"]["status"]=="unavailable"):
                        continue
                    jobs.append({**base,"kind":"archive","image_sha256":run["images"][tool]})
                else:
                    pins=("source_commit","adapter_commit","image_sha256","input_sha256","output_sha256")
                    if not case or case.get("outcome")!="success" or any(k not in case for k in pins):
                        if progress is not None:
                            progress[kind]["unbound"]+=1
                        continue
                    if case.get(PX):
                        continue
                    jobs.append({**base,"kind":"px",**{k:case[k] for k in pins}})
    # Hash order does not select on a scientific metric or assembler quality.
    return sorted(jobs,key=lambda j:(hashlib.sha256((j["cohort"]+":"+j["alias"]).encode()).digest(),j["tool"]))
