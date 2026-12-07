#!/usr/bin/env python3
"""Read-only dependency inventory before benchmark-host storage retirement.

Literal service references and pinned metadata are lower bounds, not proof
of nonuse. Never execute shell text, mutate a checkout, or authorize deletion.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

SCHEMA = "ivanka.benchmark-dependency-audit.v1"
MAX_FILE = 8 * 1024 * 1024
MAX_FILES = 4096
MAX_DEPTH = 12


def overlaps(a, b):
    return a == b or a.is_relative_to(b) or b.is_relative_to(a)


def beneath(path, base):
    return path.is_absolute() and path.is_relative_to(base)


class Audit:
    def __init__(self, workspace):
        self.workspace = Path(workspace).resolve()
        self.references = {}
        self.errors = []
        self.error_keys = set()
        self.scanned = set()
        self.git_scanned = set()
        self.object_scanned = set()
        self.pattern = re.compile(r"(?<![A-Za-z0-9_./-])" +
            re.escape(str(self.workspace)) + r"(?:/[A-Za-z0-9_.+@=-]+)*(?![A-Za-z0-9_.+@=-])")

    def error(self, path, why):
        key=(str(path),why)
        if key not in self.error_keys:
            self.error_keys.add(key)
            self.errors.append({"path":key[0], "reason":why})

    def protect(self, path, origin):
        path = Path(path)
        if not path.is_absolute():
            self.error(path,"nonabsolute dependency")
            return
        try:
            resolved = path.resolve()
            row = self.references.setdefault(str(path),{
                "resolved":str(resolved),"exists":path.exists(),"origins":[]})
            if origin not in row["origins"]:
                row["origins"].append(origin)
        except (OSError,RuntimeError):
            self.error(path,"dependency resolution unavailable")

    def small_file(self, path):
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_FILE:
            raise ValueError("not a bounded regular metadata file")
        return path.read_bytes()

    def read_git_pointer(self, path, prefix=None):
        raw = self.small_file(path).decode("utf-8").strip()
        if prefix:
            if not raw.startswith(prefix):
                raise ValueError("invalid git metadata pointer")
            raw = raw[len(prefix):].strip()
        if not raw or "\n" in raw or "\x00" in raw:
            raise ValueError("invalid git metadata path")
        p = Path(raw)
        return (p if p.is_absolute() else path.parent/p).resolve()

    def object_store(self, objects, depth=0):
        objects = objects.resolve()
        if objects in self.object_scanned:
            return
        self.object_scanned.add(objects)
        self.protect(objects,"git object store")
        if depth >= MAX_DEPTH:
            self.error(objects,"alternate-store recursion limit")
            return
        alt = objects/"info/alternates"
        if not alt.exists() and not alt.is_symlink():
            return
        self.protect(alt,"git alternate metadata")
        try:
            for line in self.small_file(alt).decode("utf-8").splitlines():
                if not line:
                    continue
                p = Path(line)
                self.object_store(p if p.is_absolute() else objects/p,depth+1)
        except (OSError,ValueError,RuntimeError):
            self.error(alt,"unreadable alternate object store")

    def git_dependencies(self, path):
        p = path if path.is_dir() else path.parent
        while beneath(p,self.workspace):
            marker = p/".git"
            if marker.exists() or marker.is_symlink():
                if marker in self.git_scanned:
                    return
                self.git_scanned.add(marker)
                self.protect(p,"referenced checkout")
                self.protect(marker,"checkout git metadata")
                try:
                    if marker.is_dir():
                        gitdir = marker.resolve()
                    else:
                        gitdir = self.read_git_pointer(marker,"gitdir:")
                    self.protect(gitdir,"gitdir")
                    commonfile = gitdir/"commondir"
                    common = (self.read_git_pointer(commonfile)
                              if commonfile.exists() or commonfile.is_symlink() else gitdir)
                    self.protect(common,"git common directory")
                    self.object_store(common/"objects")
                except (OSError,ValueError,RuntimeError):
                    self.error(marker,"unreadable Git metadata")
                return
            if p == self.workspace:
                return
            p = p.parent

    def literal_paths(self, text):
        for match in self.pattern.finditer(text):
            path = Path(match.group(0))
            if beneath(path,self.workspace):
                yield path

    def follow(self, path, origin, depth=0):
        path = Path(path)
        self.protect(path,origin)
        # A literal workspace path may contain traversal or a symlink to
        # an outside file. Report its resolved dependency, but do not parse
        # arbitrary external contents as benchmark metadata.
        try:
            resolved=path.resolve()
        except (OSError,RuntimeError):
            self.error(path,"dependency resolution unavailable")
            return
        if not beneath(resolved,self.workspace):
            if path.suffix in (".json",".sh",".run"):
                self.error(path,"dependency resolves outside workspace")
            return
        self.git_dependencies(path)
        if path.suffix not in (".json",".sh",".run") or not path.is_file():
            return
        self.metadata(path,depth)

    def metadata(self, path, depth=0):
        path=Path(path)
        if path in self.scanned:
            return
        if depth>=MAX_DEPTH or len(self.scanned)>=MAX_FILES:
            self.error(path,"metadata traversal limit")
            return
        self.scanned.add(path)
        try:
            raw=self.small_file(path)
            if path.suffix==".json":
                # Only parse explicit service/registry metadata dependencies,
                # not arbitrary directories or biological result files.
                obj=json.loads(raw)
                def walk(v):
                    if isinstance(v,dict):
                        for k,x in v.items():
                            if isinstance(k,str) and beneath(Path(k),self.workspace):
                                yield Path(k)
                            yield from walk(x)
                    elif isinstance(v,list):
                        for x in v:
                            yield from walk(x)
                    elif isinstance(v,str) and beneath(Path(v),self.workspace):
                        yield Path(v)
                refs=set(walk(obj))
            else:
                refs=set(self.literal_paths(raw.decode("utf-8")))
            for ref in sorted(refs):
                self.follow(ref,str(path),depth+1)
        except (OSError,ValueError,RuntimeError,RecursionError):
            self.error(path,"unreadable or invalid dependency metadata")

    def services(self, root):
        root=Path(root)
        if not root.is_dir():
            self.error(root,"service root unavailable")
            return
        for unit in sorted(root.iterdir()):
            if not unit.name.startswith(("ivanka-","px-")) or not unit.is_dir():
                continue
            for script in (unit/"run",unit/"finish",unit/"log/run"):
                if not script.exists() and not script.is_symlink():
                    continue
                # The source is data, never a command.
                self.metadata(script)

    def registry(self, root):
        root=Path(root)
        self.protect(root,"publication registry")
        requests=root/"requests"
        if not requests.is_dir():
            self.error(requests,"publication requests unavailable")
            return
        for path in sorted(requests.glob("*.json")):
            self.metadata(path)
        self.protect(root/"ready","retained publication ready records")
        archives=root/"source-specs"
        if archives.exists() or archives.is_symlink():
            self.protect(archives,"retained publication source manifests")
            if archives.is_symlink() or not archives.is_dir():
                self.error(archives,"unsafe source archive")
                return
            for path in sorted(archives.glob("*.json")):
                try:
                    if hashlib.sha256(self.small_file(path)).hexdigest()!=path.stem:
                        raise ValueError("archive digest differs")
                    self.follow(path,"retained publication source manifest")
                except (OSError,ValueError):
                    self.error(path,"unreadable or invalid source archive")

    def report(self,candidates=()):
        rows=[]
        for p in candidates:
            path=Path(p)
            if not beneath(path,self.workspace):
                raise ValueError("candidate must be an absolute workspace path")
            resolved=path.resolve()
            conflicts=[]
            for key,row in self.references.items():
                if any(overlaps(a,b) for a in (path,resolved)
                       for b in (Path(key),Path(row["resolved"]))):
                    conflicts.append(key)
            rows.append({"path":str(path),"conflicts":sorted(conflicts),
                         "status":"referenced" if conflicts else "not_proven_unused",
                         "deletion_authorized":False})
        return {"schema":SCHEMA,"qualification_claim":False,
                "deletion_authorized":False,"references":self.references,
                "missing":[k for k,r in self.references.items() if not r["exists"]],
                "errors":self.errors,"metadata_files_scanned":len(self.scanned),
                "candidates":rows,
                "limitations":["literal shell paths only; dynamic references may be missed",
                               "not a live process, open-file, or scientific-retention proof",
                               "absence of a reference never authorizes deletion"]}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workspace",type=Path,default=Path("/workspace"))
    p.add_argument("--service-root",type=Path,action="append",default=[])
    p.add_argument("--registry",type=Path,action="append",default=[])
    p.add_argument("--protect",type=Path,action="append",default=[])
    p.add_argument("--candidate",type=Path,action="append",default=[])
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args(argv)
    audit=Audit(a.workspace)
    for root in a.service_root:
        audit.services(root)
    for root in a.registry:
        audit.registry(root)
    for path in a.protect:
        audit.follow(path,"explicit retained dependency")
    report=audit.report(a.candidate)
    with a.out.open("x") as stream:
        json.dump(report,stream,indent=2,sort_keys=True)
        stream.write("\n")
    print("DEPENDENCY_AUDIT",hashlib.sha256(a.out.read_bytes()).hexdigest(),
          len(report["references"]),len(report["missing"]),len(report["errors"]))


if __name__=="__main__":
    main()
