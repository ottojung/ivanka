"""Release certificate and evidence-adapter check (Intent 026).

  python -m benchmarks.release_certificate adapter [--evidence-root R] [--snapshot-repository D]
  python -m benchmarks.release_certificate build --tag vX.Y.Z[-alpha.N] [--evidence-root R] ...
  python -m benchmarks.release_certificate verify CERTIFICATE [--evidence-root R] ...

Each command prints one JSON report and writes no Git state. It fails closed:
any unmet condition raises instead of printing a report.
"""
import argparse
import hashlib
import json
import os
import urllib.request
from pathlib import Path

SCHEMA = "ivanka.release-certificate.v1"
VERIFICATION = "ivanka.release-certificate-verification.v1"
ADAPTER = "ivanka.evidence-adapter-check.v1"
RELEASE_FACT = "current_full_certificate_verified"
CANDIDATE = "ivanka"
CHECKS = "https://api.github.com/repos/ottojung/ivanka/commits/{sha}/check-runs?per_page=100"
PASSING = ("success", "skipped", "neutral")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(doc):
    raw = json.dumps(doc, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def _root(root):
    from benchmarks.work_evidence import DEFAULT_ROOT
    return Path(root or os.environ.get("IVANKA_WORK_EVIDENCE", DEFAULT_ROOT))


def _records(root):
    doc = json.loads((_root(root) / "current.json").read_bytes())
    require(isinstance(doc.get("records"), list), "expected evidence records")
    return doc["records"]


def bundle_digest(root):
    """Digest of the bundle's records without the release fact, which certifies them."""
    return digest([r for r in _records(root)
                   if not (r.get("kind") == "fact" and r.get("name") == RELEASE_FACT)])


def _query(root, identity, tag, repository):
    from benchmarks.work_evidence import live_context
    from benchmarks.workplan import GRAPH
    context, provenance = live_context(root=_root(root), identity=identity, tag=tag,
                                       repository=repository)
    return provenance, GRAPH.query(context)


def stable(results):
    """The result the certificate binds: every node but Beta Release itself."""
    from benchmarks.workplan import BETA_RELEASE
    return {**results, "nodes": {k: v for k, v in results["nodes"].items() if k != BETA_RELEASE}}


def prerequisites(results):
    from benchmarks.workplan import BETA_RELEASE
    return sorted(results["nodes"][BETA_RELEASE]["ancestors"])


def check_runs(sha, *, fetch=None):
    """Conclusions of the GitHub check runs on one commit (public API, read only)."""
    if fetch is None:
        def fetch(url):
            with urllib.request.urlopen(url, timeout=60) as response:
                return json.loads(response.read())
    runs = fetch(CHECKS.format(sha=sha)).get("check_runs") or []
    rows = [(r.get("name"), r.get("status"), r.get("conclusion")) for r in runs]
    return sorted(rows, key=lambda row: tuple(str(x) for x in row))


def adapter(root=None, repository=None, *, query=_query):
    provenance, first = query(root, None, None, repository)
    _, second = query(root, None, None, repository)
    require(digest(first) == digest(second), "work query is not deterministic")
    records = _records(root)
    refs = [r["evidence"] for r in records
            if r.get("kind") != "fact" or str(r.get("evidence", "")).startswith("/")]
    missing = sorted({e for e in refs if not (Path(e).is_absolute() and Path(e).exists())})
    require(not missing, "evidence files missing: " + ", ".join(missing[:5]))
    pending = [p for p in first["nodes"]["EvidenceCollection"]["check"].get("pending", [])
               if p.get("tool") == CANDIDATE]
    require(not pending, "candidate evidence obligations pending: %d" % len(pending))
    return {"schema": ADAPTER, "verified": True, "snapshot": provenance["snapshot"],
            "main_head": provenance["main_head"], "source": provenance["source"],
            "identity": provenance["identity"], "records": len(records),
            "evidence_files": len(set(refs)), "results_sha256": digest(first)}


def build(tag, root=None, repository=None, *, binding=None, query=_query, checks=check_runs):
    if binding is None:
        from benchmarks.work_evidence import _tag_binding as binding
    bound = binding(tag)
    require(bound.get("identity"), "the signed tag must name its measured source and image")
    provenance, results = query(root, bound["identity"], tag, repository)
    require(provenance["source"] == bound["source"] and provenance["identity"] == bound["identity"],
            "work query is not about the tagged source and image")
    needed = prerequisites(results)
    open_nodes = [n for n in needed if not results["nodes"][n]["done"]]
    require(not open_nodes, "release prerequisites not done: " + ", ".join(open_nodes))
    runs = checks(bound["target"])
    require(runs and all(s == "completed" and c in PASSING for _, s, c in runs),
            "check runs on the tag target are missing, running or failed")
    return {"schema": SCHEMA, "tag": tag, "tag_target": bound["target"],
            "source": bound["source"], "identity": bound["identity"],
            "snapshot": provenance["snapshot"], "main_head": provenance["main_head"],
            "evidence_sha256": bundle_digest(root), "results_sha256": digest(stable(results)),
            "prerequisites": needed, "check_runs": [list(r) for r in runs]}


def verify(certificate, root=None, repository=None, **kw):
    require(certificate.get("schema") == SCHEMA, "not a release certificate")
    fresh = build(certificate["tag"], root, repository, **kw)
    differ = sorted(k for k in set(fresh) | set(certificate) if fresh.get(k) != certificate.get(k))
    require(not differ, "release certificate differs: " + ", ".join(differ))
    return {"schema": VERIFICATION, "verified": True, "certificate_sha256": digest(certificate),
            "tag": fresh["tag"], "source": fresh["source"], "identity": fresh["identity"],
            "snapshot": fresh["snapshot"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("adapter", "build", "verify"))
    parser.add_argument("certificate", nargs="?", type=Path)
    parser.add_argument("--tag")
    parser.add_argument("--evidence-root", type=Path)
    parser.add_argument("--snapshot-repository", type=Path)
    args = parser.parse_args(argv)
    if args.command == "adapter":
        report = adapter(args.evidence_root, args.snapshot_repository)
    elif args.command == "build":
        if not args.tag:
            parser.error("build needs --tag")
        report = build(args.tag, args.evidence_root, args.snapshot_repository)
    else:
        if args.certificate is None:
            parser.error("verify needs a certificate file")
        report = verify(json.loads(args.certificate.read_bytes()),
                        args.evidence_root, args.snapshot_repository)
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
