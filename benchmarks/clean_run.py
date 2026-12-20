"""Clean existing terminal run arms using the shared opt-in retention policy.

Accept a single run or a directory of runs. Dry-run by default. Never infer
permission to delete from a directory name, an exit code alone, or scratch's
presence. Unknown/unsealed runs are reported rather than guessed.
"""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import time
import subprocess
from collections import Counter

from benchmarks import retained_artifacts as r
from benchmarks.retention_policy import POLICY, input_boundary
from benchmarks.reviewed_cleanup_plan import check_arm
from benchmarks.assembler_bench import px_cohort_scheduler as sched
from benchmarks.assembler_bench import px_retention as px
from benchmarks.assembler_bench import px_attempt_retention as attempts
from benchmarks.assembler_bench.exploratory_runtime import pilot
from benchmarks.fail_closed_guard import resource_pool, lease
from benchmarks.fail_closed_guard.teardown import valid_proof
from benchmarks.expanded.micall_lock import exclusive_lock
from benchmarks.migrate_scratch_archives import _active_fds

CID = re.compile(r"[0-9a-f]{64}")
ATTEMPT_ARCHIVE = re.compile(
    r"([a-z0-9-]+)-(PX-[RH][0-9]{3})\.attempt-([0-9]{3})\Z")


def load(path):
    if path.resolve() != path or not path.is_file():
        raise ValueError("unsafe evidence path")
    return json.loads(path.read_bytes())


class SharedStore:
    """Snapshot the exact shared graph root; refresh during long sweeps."""
    def __init__(self, root):
        self.root = Path(root)
        self.checked = 0
        self.ids = set()
        self.lease_pin = None
        self.latest = {}
        self.reports = None
        self.lease_rows = {}

    def _fresh_listing(self):
        """One uncached exact container inventory of the pinned store."""
        if self.root != pilot.ROOT:
            raise ValueError("unknown shared container store")
        env = {k:v for k,v in os.environ.items() if not k.startswith("CONTAINERS_")}
        env["CONTAINERS_STORAGE_CONF"] = str(self.root/"storage.conf")
        if pilot.command(["podman","info","--format","{{.Store.GraphRoot}}"],env) != pilot.STORE:
            raise ValueError("shared graph root differs")
        ids = pilot.command(["podman","ps","-a","--no-trunc","--format","{{.ID}}"],env).splitlines()
        if any(not CID.fullmatch(x) for x in ids):
            raise ValueError("invalid container inventory")
        return set(ids)

    def dead(self, cid):
        if not isinstance(cid, str) or not CID.fullmatch(cid):
            return False
        if time.monotonic() - self.checked > 30 or not self.checked:
            self.ids = self._fresh_listing()
            self.checked = time.monotonic()
        return cid not in self.ids

    def fresh_absent(self, cid):
        """Two independent uncached listings both lack the exact CID.

        Used only by the explicit fresh-absence retention path, never as a
        substitute for ordinary terminal evidence. Any probe error is a
        refusal, not absence.
        """
        if not isinstance(cid, str) or not CID.fullmatch(cid):
            return False
        try:
            return cid not in self._fresh_listing() and cid not in self._fresh_listing()
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            return False

    def lease_active(self,cid):
        path=self.root/".worker-lease.jsonl"
        st=path.stat()
        pin=(st.st_ino,st.st_size,st.st_mtime_ns)
        if pin!=self.lease_pin:
            self.latest=lease.latest(lease.events(self.root))
            self.lease_rows=attempts._leases(self.root)
            self.lease_pin=pin
        return any(x.get("cid")==cid and x.get("state") not in ("released","reconciled")
                   for x in self.latest.values())

    def launcher_proof(self,receipt,*,allow_watchdog_terminal=False,
                       fresh_absence=None,success_absence=None):
        self.lease_active("")
        if self.reports is None:
            self.reports=attempts._reports(self.root)
        return attempts._bound_report(self.root,receipt,self.reports,self.lease_rows,
                                      allow_rss_stop=True,allow_success=True,
                                      allow_watchdog_terminal=allow_watchdog_terminal,
                                      retry_absence=fresh_absence,
                                      success_absence=success_absence)


@contextmanager
def arm_lock(root, key):
    locks = root/"state/parallel-arm-locks"
    if locks.resolve() != locks or not locks.is_dir():
        raise ValueError("missing canonical arm lock directory")
    lock = locks/(hashlib.sha256(key.encode()).hexdigest()+".lock")
    with resource_pool.locked(lock,blocking=False):
        with resource_pool.locked(root/".global-worker.lock",shared=True,blocking=False):
            claim = resource_pool._path(root,key)
            if claim.exists() or claim.is_symlink():
                raise ValueError("active resource claim")
            yield


def verify_local_sources(folder, sources):
    for name, digest in sources.items():
        path = folder/name
        if path.is_relative_to(folder) and path.exists():
            if path.resolve()!=path or not path.is_file() or r._hash(path)!=digest:
                raise ValueError("local source digest differs: "+name)


def _retry_marker(root, ident, attempt):
    return (Path(root)/"state"/"parallel-retry-preservation"
            /(hashlib.sha256(("px:"+ident).encode()).hexdigest()
              +f".attempt-{attempt:03d}.json"))


def terminal_seals(folder):
    """Every immutable terminal seal in one arm, canonical first."""
    folder = Path(folder)
    paths = []
    canonical = folder / "terminal_evidence.json"
    if canonical.exists() or canonical.is_symlink():
        paths.append(canonical)
    for path in sorted(folder.iterdir()):
        if r.ATTEMPT_SEAL.fullmatch(path.name):
            paths.append(path)
    return paths


def _bound_seal(folder, receipt_path, launcher_log):
    """Exactly one seal that binds this indexed receipt and launcher log."""
    receipt_sha = sched.sha256_file(receipt_path)
    matches, reasons = [], []
    for path in terminal_seals(folder):
        try:
            document = r.sealed_document(path)
        except (OSError, ValueError, TypeError, RuntimeError) as exc:
            reasons.append(f"{path.name}: {exc}")
            continue
        source = document.get("source_hashes") or {}
        if (source.get("receipt") == receipt_sha
                and source.get("launcher_log") == launcher_log):
            matches.append((path, document))
    if not matches:
        detail = f" ({'; '.join(reasons)})" if reasons else ""
        raise ValueError("PX terminal seal differs from indexed receipt" + detail)
    if len(matches) != 1:
        raise ValueError("PX terminal seal is ambiguous for indexed receipt")
    return matches[0]


def superseded_terminal_seal(folder, root, arm, receipt):
    """True only for an exact earlier-attempt seal on a current success.

    This proves the canonical seal is stale historical failure evidence; it
    never treats it as current and never authorizes rewriting it.
    """
    seal = Path(folder) / "terminal_evidence.json"
    attempt = receipt.get("attempt")
    if (not seal.is_file() or seal.is_symlink()
            or receipt.get("outcome") != "success"
            or type(attempt) is not int or attempt < 2):
        return False
    try:
        document = r.sealed_document(seal)
    except (OSError, ValueError, TypeError, RuntimeError):
        return False
    sealed = (document.get("source_hashes") or {}).get("receipt")
    if sealed == sched.sha256_file(sched.receipt_path(root, arm)):
        return False
    return px.superseded_seal_attempt(root, arm, attempt, document) is not None


def attempt_archive_binding(folder, store, evidence, source):
    """Bind one preserved PX attempt archive to its own attempt proof.

    The seal must name the exact attempt receipt, that receipt must be part
    of the canonical retry history, and the launcher report plus released
    worker lease must prove the same exact CID. An archive preserved for a
    retry is never retired.
    """
    root = store.root
    match = ATTEMPT_ARCHIVE.fullmatch(folder.name)
    if not match or folder.resolve() != folder or not folder.is_dir():
        raise ValueError("not an exact PX attempt archive")
    tool, alias, attempt = match.groups()
    attempt = int(attempt)
    if not 1 <= attempt <= sched.MAX_ATTEMPT:
        raise ValueError("PX attempt archive is not a bounded attempt")
    cohort = "physical" if alias.startswith("PX-R") else "synthetic"
    ident = f"{tool}-{cohort}-{alias}"
    marker = _retry_marker(root, ident, attempt)
    if marker.exists() or marker.is_symlink():
        raise ValueError("PX attempt archive is preserved for retry")
    receipt_path = (root/"receipts"/"attempts"
                    /f"{ident}.attempt-{attempt:03d}.json")
    receipt = load(receipt_path)
    try:
        arm = {key: receipt[key] for key in (
            "tool_id", "cohort", "alias", "input_sha256", "source_commit",
            "adapter_commit", "image_sha256")}
    except KeyError as exc:
        raise ValueError("PX attempt receipt identity is incomplete") from exc
    if (sched.receipt_id(arm) != ident
            or receipt.get("attempt") != attempt
            or receipt.get("terminal") is not True
            or receipt.get("outcome") != "failure"
            or receipt.get("failure_reason")
            not in sched.INFRASTRUCTURE_FAILURE_REASONS):
        raise ValueError(
            "PX attempt archive is not a preserved infrastructure failure")
    if attempt >= sched.MAX_INFRA_ATTEMPTS:
        from benchmarks.assembler_bench import px_retry_authorization as authz
        if authz.pinned_by_chain(root, arm, attempt):
            raise ValueError("PX attempt archive is pinned by a later retry grant")
    sealed = [source[key] for key in ("attempt_receipt", "receipt")
              if key in source]
    if len(sealed) != 1 or sealed[0] != r._hash(receipt_path):
        raise ValueError("PX attempt seal differs from its attempt receipt")
    if evidence.get("failure") != receipt:
        raise ValueError(
            "PX attempt seal payload differs from its attempt receipt")
    runner = receipt.get("runner_receipt_sha256")
    named = [source[key] for key in ("runner_receipt", "launcher_log")
             if key in source]
    if not named or any(value != runner for value in named):
        raise ValueError("PX attempt seal differs from its launcher log")
    inputs = receipt.get("input_sha256") or {}
    for name, expected in (("image", receipt.get("image_sha256")),
                           ("source_commit", receipt.get("source_commit")),
                           ("input_R1", inputs.get("R1")),
                           ("input_R2", inputs.get("R2"))):
        if name in source and source[name] != expected:
            raise ValueError("PX attempt seal source differs: " + name)
    current = sched.verify_receipt(root, arm)
    if current is None or current.get("attempt", 1) <= attempt:
        raise ValueError("PX attempt archive is not superseded")
    cid, _ = store.launcher_proof(receipt)
    if not isinstance(cid, str) or not CID.fullmatch(cid):
        raise ValueError("PX attempt archive lacks an exact launcher CID")
    for name in ("launcher_container_id", "bound_cid"):
        if name in source and source[name] != cid:
            raise ValueError("PX attempt seal CID differs from launcher proof")
    return evidence, source, cid, "px:" + ident


def sealed_binding_with_seal(folder, store):
    """Canonical binding plus the exact seal path it was proven from."""
    root = store.root
    receipt = ident = arm = None
    if folder.parent == root/"outputs":
        tool, alias = folder.name.rsplit("-PX-",1)
        alias = "PX-"+alias
        ident = f"{tool}-{'physical' if alias.startswith('PX-R') else 'synthetic'}-{alias}"
        arm = sched.arm_from_receipt(root,ident)
        if arm is None or px.arm_output_dir(root,arm)!=folder:
            raise ValueError("no canonical indexed arm")
        receipt = sched.verify_receipt(root,arm)
        seal, doc = _bound_seal(folder, sched.receipt_path(root,arm),
                                receipt.get("runner_receipt_sha256"))
    else:
        seal = folder/"terminal_evidence.json"
        doc = load(seal)
    source = doc["source_hashes"]
    evidence = r._load_sealed_evidence(seal,source)
    verify_local_sources(folder,source)
    r.verify_policy_evidence(evidence,seal,folder)
    if folder.parent == root/"outputs":
        if receipt["outcome"]=="success":
            final=folder/"conseq.csv"
            if not final.is_file() or r._hash(final)!=receipt["output_sha256"]:
                raise ValueError("PX final is not independently collated")
            for path in (root/"results"/(ident+"-results.json"),
                         root/"diagnostics"/(ident+".json")):
                record=px._verified_json(path)
                if record is None or source.get(path.name)!=r._hash(path):
                    raise ValueError("PX publication evidence differs")
                if path.parent.name=="diagnostics" and (
                        not px.diagnostics_complete(record)
                        or record.get("output_sha256")!=receipt["output_sha256"]):
                    raise ValueError("PX diagnostic evidence incomplete")
        cid = source.get("launcher_container_id")
        return evidence,source,cid,"px:"+ident,seal
    if folder.parent == root/"outputs"/"attempts":
        evidence,source,cid,key = attempt_archive_binding(
            folder,store,evidence,source)
        return evidence,source,cid,key,seal
    if folder.parent == root/"remap/attempts":
        receipt = load(folder/"receipt.json")
        guard = receipt.get("guard_receipt") or {}
        cid = source.get("container")
        if (source.get("receipt")!=r._hash(folder/"receipt.json")
                or not valid_proof(guard.get("teardown"),cid)
                or guard.get("bound_cid")!=cid):
            raise ValueError("remap terminal proof differs")
        from benchmarks.assembler_bench import remap_runner
        from benchmarks.assembler_bench.remap_pilot_controller import RETENTION_SCHEMA
        payload=dict(receipt)
        if payload.pop("receipt_sha256",None)!=remap_runner.digest(payload):
            raise ValueError("remap receipt digest differs")
        manifest=load(folder/"retention.json")
        if (source.get("retention")!=r._hash(folder/"retention.json")
                or manifest.get("schema")!=RETENTION_SCHEMA
                or manifest.get("receipt_sha256")!=source["receipt"]
                or manifest.get("attempt_dir")!=str(folder)
                or manifest.get("retained") is not True
                or manifest.get("missing_logs")!={}
                or manifest.get("log_integrity_failure")!={}):
            raise ValueError("remap retention manifest differs")
        if source.get("posthoc_score") is not None and source["posthoc_score"]!=r._hash(folder/"posthoc-score.json"):
            raise ValueError("remap score binding differs")
        for name,digest in manifest.get("logs",{}).items():
            p=folder/"logs"/name
            if p.resolve()!=p or r._hash(p)!=digest:
                raise ValueError("remap log binding differs")
        alias=receipt["alias"]
        ident=f"micall-remap-{'physical' if alias.startswith('R') else 'synthetic'}-{alias}"
        return evidence,source,cid,"px:"+ident,seal
    # Ordinary guarded case: require the immutable local case row and its
    # exact terminal guard, not an arbitrary self-asserted CID in a receipt.
    row=load(folder/"case.json")
    proof=(row.get("guard") or {}).get("teardown") or {}
    cid=proof.get("cid")
    if (not isinstance(cid,str) or not CID.fullmatch(cid)
            or not valid_proof(proof,cid)
            or evidence.get("candidate")!=row.get("result")
            or evidence.get("guard")!=row.get("guard")
            or row["result"].get("source_hashes")!=source
            or ("case_sha256" in evidence and evidence["case_sha256"]!=r._hash(folder/"case.json"))):
        raise ValueError("guarded case receipt differs")
    for name in ("argv.json","podman.log","timing.json","bad_cycles.csv"):
        if name in source and not (folder/name).is_file():
            raise ValueError("missing guarded source: "+name)
    ledger=folder.parent/"results.jsonl"
    if ledger.is_file():
        rows=[json.loads(line) for line in ledger.read_text().splitlines() if line.strip()]
        if sum(x==row for x in rows)!=1:
            raise ValueError("case row not in completed ledger")
    return evidence,source,cid,None,seal


def sealed_binding(folder, store):
    """Backward-compatible canonical binding without the seal path."""
    evidence, source, cid, key, _ = sealed_binding_with_seal(folder, store)
    return evidence, source, cid, key


def bound_seal(folder, source):
    """The unique on-disk seal carrying this already-verified source binding."""
    matches = []
    for path in terminal_seals(folder):
        try:
            document = r.sealed_document(path)
        except (OSError, ValueError, TypeError, RuntimeError):
            continue
        if document.get("source_hashes") == source:
            matches.append(path)
    if len(matches) != 1:
        raise ValueError("terminal seal binding is ambiguous")
    return matches[0]


def clean_sealed(folder,store,apply=False,*,reviewed=None):
    if folder.resolve()!=folder:
        raise ValueError("noncanonical run directory")
    # Immutable legacy correction requires raw trimmed reads. Do not migrate
    # that special pilot through a generic filter.
    if (folder/"scratch-archive-attestation.json").exists():
        raise ValueError("historical archive attestation needs its own migration")
    if "unicycler" in str(folder) and "H192" in str(folder):
        raise ValueError("legacy H192 input-correction witness")
    evidence,source,cid,key=sealed_binding(folder,store)
    @contextmanager
    def locked():
        if key:
            with arm_lock(store.root,key):
                yield
        else:
            with resource_pool.locked(store.root/".global-worker.lock",shared=True,blocking=False):
                yield
    with locked():
        if sealed_binding(folder,store)!=(evidence,source,cid,key):
            raise ValueError("terminal binding changed")
        seal=bound_seal(folder,source)
        if not store.dead(cid) or _active_fds(folder,os.getpid()) is not None:
            raise ValueError("container or writer not proven absent")
        # No currently active lease for the exact CID may survive.
        if store.lease_active(cid):
            raise ValueError("container lease still active")
        if not (folder/"scratch").exists() and "metrics" in evidence:
            r._verify_metrics(evidence["metrics"],folder)
        files,_=r.deletion_plan(folder)
        plan={"path":str(folder),"policy":POLICY,"planned_files":len(files),
              "planned_bytes":sum(p.lstat().st_blocks*512 for p in files if p.lstat().st_nlink==1)}
        check_arm(plan,reviewed)
        if not apply:
            return {**plan,"status":"planned"}
        # Old retries can leave a third collated/scratch variant that would
        # collide during promotion. Never overwrite either retained variant.
        # When the current success is already fully sealed outside scratch,
        # the intermediate third copy is not necessary scientific evidence.
        collated=False
        if (folder/"scratch").is_dir() and "metrics" in evidence:
            try:
                r._promotion_plan(folder)
            except ValueError as exc:
                if not str(exc).startswith("conflicting final artifact:"):
                    raise
                if folder.parent != store.root/"outputs":
                    raise
                arm=sched.arm_from_receipt(store.root,px_arm_identity(folder))
                receipt=sched.verify_receipt(store.root,arm) if arm else None
                if not receipt or receipt.get("outcome")!="success":
                    raise
                r._verify_metrics(evidence["metrics"],folder)
                r.verify_native_artifacts(folder,evidence)
                for other in terminal_seals(folder):
                    if other==seal:continue
                    historical=r.sealed_document(other)
                    if (historical.get("metrics") or historical.get("native_outputs")
                            or not superseded_terminal_seal(folder,store.root,arm,receipt)):
                        raise ValueError("historical seal has independent evidence")
                    verify_local_sources(folder,historical["source_hashes"])
                    r.verify_policy_evidence(historical,other,folder)
                # Every allowlisted scientific scratch output already has a
                # corresponding collated copy; keep the existing root copies.
                for item in (folder/"scratch").iterdir():
                    if item.is_file() and r._retained(item.name):
                        if not any(q.is_file() and not q.is_symlink() for q in
                                   (folder/item.name,folder/("scratch_"+item.name))):
                            raise ValueError("scientific scratch output not collated")
                # The ordinary path promotes native assembly outputs out of
                # scratch; here scratch is only pruned. Never discard a unique
                # native file: require the identical root copy first.
                for directory in sorted((folder/"scratch").glob("assembly_*")):
                    if (directory.is_symlink() or not directory.is_dir()
                            or not re.fullmatch(r"assembly_[A-Za-z0-9_.-]+",
                                                directory.name)):
                        continue
                    for name in sorted(r.NATIVE_FILES):
                        item = directory/name
                        if not item.is_file() or item.is_symlink():
                            continue
                        root = folder/directory.name/name
                        if not (root.is_file() and not root.is_symlink()
                                and r._hash(root) == r._hash(item)):
                            raise ValueError("native scratch output not collated")
                collated=True
        if collated:
            result=r.prune_unlisted(folder,container_dead=lambda:store.dead(cid))
            r._verify_metrics(evidence["metrics"],folder)
            r.verify_native_artifacts(folder,evidence)
        else:
            result=r.terminal_retire(folder,evidence_path=seal,
                                     source_hashes=source,container_dead=lambda:store.dead(cid),
                                     compress_tables=False)
        return {**plan,**result,"status":"cleaned"}

def px_arm_identity(folder):
    tool,alias=folder.name.rsplit("-PX-",1)
    alias="PX-"+alias
    return f"{tool}-{'physical' if alias.startswith('PX-R') else 'synthetic'}-{alias}"


def _retry_preserved(root,arm,receipt):
    """True when a prior attempt is already preserved for an ordinary retry.

    Retiring that attempt's scratch would consume the retry's saved input.
    Unknown attempt identity fails closed.
    """
    attempt=receipt.get("attempt")
    if type(attempt) is not int:
        return True
    name=arm["tool_id"]+"-"+arm["alias"]
    archive=root/"outputs"/"attempts"/(name+f".attempt-{attempt:03d}")
    marker=_retry_marker(root,sched.receipt_id(arm),attempt)
    return (archive.exists() or archive.is_symlink()
            or marker.exists() or marker.is_symlink())


def fresh_absence_admission(receipt,retry_preserved,*,superseded=None):
    """Fail-closed shape check for the explicit fresh-absence retention path.

    The historical teardown proof is still preferred. For a failed arm this
    path exists when its launcher cleanup proof is missing. A successful arm
    is admitted only when its canonical seal provably belongs to an earlier
    attempt (``superseded``), so the current receipt has no seal of its own.
    In both cases the exact CID must be independently absent twice from the
    pinned store, its worker lease must be closed, and no retry may be
    preserved.
    """
    if receipt.get("terminal") is not True:
        raise ValueError("fresh absence requires a terminal receipt")
    outcome=receipt.get("outcome")
    attempt=receipt.get("attempt")
    if outcome=="failure":
        if type(attempt) is not int or not 1<=attempt<=sched.MAX_ATTEMPT:
            raise ValueError("fresh absence requires a bounded attempt")
    elif outcome=="success":
        if superseded is not True:
            raise ValueError("fresh absence for success requires a "
                             "superseded canonical seal")
        if (type(attempt) is not int
                or not 2<=attempt<=sched.MAX_ATTEMPT):
            raise ValueError("fresh absence requires a bounded attempt")
    else:
        raise ValueError("fresh absence requires a terminal outcome")
    if retry_preserved:
        raise ValueError("prior attempt is preserved for retry")


def unsealed_px_identity(folder,store,*,watchdog_only=False,
                         allow_fresh_absence=False):
    """Exact indexed receipt and terminal ownership proof for one PX arm.

    Read-only.  A caller that uses this proof to authorize deletion must hold
    the arm lock; the audit path may use it without mutation.  With
    ``watchdog_only`` the function returns None unless the canonical receipt
    is the retryable watchdog-evidence failure.  ``allow_fresh_absence`` is an
    explicit opt-in for a failed arm whose launcher cleanup failed, or for a
    successful arm whose canonical seal is a proven earlier attempt: the exact
    bound CID must be absent in two fresh store listings, its lease must be
    closed, and no retry may be preserved. The receipt and canonical seal
    hashes must stay unchanged across that re-proof.
    """
    root=store.root
    ident=px_arm_identity(folder)
    arm=sched.arm_from_receipt(root,ident)
    if arm is None or px.arm_output_dir(root,arm)!=folder:
        raise ValueError("missing indexed terminal PX receipt")
    receipt=sched.verify_receipt(root,arm)
    if receipt is None:
        raise ValueError("missing indexed terminal PX receipt")
    watchdog=(receipt.get("outcome")=="failure"
              and receipt.get("failure_reason")=="watchdog_evidence_unreadable")
    if watchdog_only and not watchdog:
        return None
    if watchdog and _retry_preserved(root,arm,receipt):
        raise ValueError("prior attempt is preserved for retry")
    success=receipt.get("outcome")=="success"
    superseded=(superseded_terminal_seal(folder,root,arm,receipt)
                if allow_fresh_absence and not watchdog and success else None)
    if allow_fresh_absence and not watchdog:
        fresh_absence_admission(receipt,_retry_preserved(root,arm,receipt),
                                superseded=superseded)
    # Pin exactly the evidence this re-proof must not reinterpret: the
    # indexed receipt and the immutable canonical earlier-attempt seal. Both
    # are re-hashed after the two uncached pinned-store listings.
    pinned={}
    if allow_fresh_absence and not watchdog and success:
        seal=folder/"terminal_evidence.json"
        receipt_path=sched.receipt_path(root,arm)
        pinned={receipt_path:sched.sha256_file(receipt_path),
                seal:r._hash(seal)}
    # A watchdog arm keeps its own exact report/CID/teardown rule; fresh
    # absence never rescues it.
    fresh=(store.fresh_absent if allow_fresh_absence and not watchdog else None)
    proof_args={"allow_watchdog_terminal":watchdog}
    if fresh is not None:
        proof_args["success_absence" if success else "fresh_absence"]=fresh
    cid,proof=store.launcher_proof(receipt,**proof_args)
    if pinned:
        for path,digest in pinned.items():
            if sched.sha256_file(path)!=digest:
                raise ValueError("terminal evidence changed during "
                                 "fresh-absence re-proof")
        # The eventual attempt-qualified seal records which canonical seal it
        # superseded, so a later reader need not reconstruct that binding.
        proof=dict(proof,terminal_seal=pinned[folder/"terminal_evidence.json"])
    # The flag is exactly for a missing launcher proof field. If the
    # historical proof was complete, the ordinary path already applies and no
    # substituted absence may be recorded in the seal.
    if fresh is not None:
        flag="success_absence_check" if success else "retry_absence_check"
        if proof.get(flag) is not True:
            raise ValueError("launcher cleanup proof is present; "
                             "fresh absence is not applicable")
    if store.lease_active(cid) or not store.dead(cid) or _active_fds(folder,os.getpid()) is not None:
        raise ValueError("PX terminal ownership unresolved")
    if receipt["outcome"]=="success":
        # Both external result and diagnostics must already be attested.
        final=folder/"conseq.csv"
        if not final.is_file() or r._hash(final)!=receipt["output_sha256"]:
            raise ValueError("unsealed PX final differs")
        diag=px._verified_json(root/"diagnostics"/(ident+".json"))
        if (px._verified_json(root/"results"/(ident+"-results.json")) is None
                or not px.diagnostics_complete(diag)
                or diag["output_sha256"]!=receipt["output_sha256"]):
            raise ValueError("unsealed PX diagnostics incomplete")
    return ident,arm,receipt,cid,proof,watchdog


def clean_unsealed_px(folder,store,apply=False,*,reviewed=None,
                      allow_fresh_absence=False):
    root=store.root
    with arm_lock(root,"px:"+px_arm_identity(folder)):
        _,arm,receipt,cid,proof,_=unsealed_px_identity(
            folder,store,allow_fresh_absence=allow_fresh_absence)
        files,_=r.deletion_plan(folder)
        plan={"path":str(folder),"policy":POLICY,"planned_files":len(files),
              "planned_bytes":sum(p.lstat().st_blocks*512 for p in files if p.lstat().st_nlink==1)}
        check_arm(plan,reviewed)
        if not apply:
            return {**plan,"status":"planned"}
        # Last uncached probe under the exact arm lock, immediately before
        # the retention call; retire_finished_arm rechecks absence again.
        if allow_fresh_absence and not store.fresh_absent(cid):
            raise ValueError("exact-CID absence changed before retirement")
        if (proof.get("terminal_seal") is not None
                and r._hash(folder/"terminal_evidence.json")
                != proof["terminal_seal"]):
            raise ValueError("terminal seal changed before retirement")
        result=px.retire_finished_arm(root,arm,receipt,
                    {"retention_container_id":cid,"runner_receipt_sha256":receipt["runner_receipt_sha256"]},
                    parallel=True,launcher_binding=proof)
        if result is None or not result.get("policy_verified"):
            raise ValueError("unsealed PX retirement refused")
        return {**plan,**result,"status":"cleaned"}


def clean_unsealed_guarded(folder, store, apply):
    """Older completed guarded batches may predate terminal seals."""
    batch=folder.parent
    manifest_path=batch/"prepared_manifest.json"
    manifest=load(manifest_path)
    summary=load(batch/"summary.json")
    row=load(folder/"case.json")
    rows=[json.loads(line) for line in (batch/"results.jsonl").read_text().splitlines()
          if line.strip()]
    names=[x["case_id"] for x in rows]
    if (not names or len(set(names))!=len(names)
            or summary.get("cases_completed")!=names
            or summary.get("prepared_manifest_sha256")!=r._hash(manifest_path)
            or summary.get("spawned") is not True
            or names!=manifest["explicit_case_list"][:len(names)]
            or manifest["paths"]["evidence_root"]!=str(batch)
            or manifest["paths"]["lease_root"]!=str(store.root)
            or row["case_id"]!=folder.name or row not in rows):
        raise ValueError("historical guarded batch binding differs")
    guard=row["guard"]
    result=row["result"]
    proof=guard.get("teardown") or {}
    cid=proof.get("cid","")
    if not CID.fullmatch(cid) or not valid_proof(proof,cid):
        raise ValueError("historical guarded teardown absent")
    source=result["source_hashes"]
    verify_local_sources(folder,source)
    for name in ("argv.json","podman.log","timing.json","bad_cycles.csv"):
        if name in source and not (folder/name).is_file():
            raise ValueError("missing guarded source: "+name)
    if source.get("image_id")!=manifest.get("candidate_image"):
        raise ValueError("historical guarded image differs")
    if (folder/"scratch-archive-attestation.json").exists():
        raise ValueError("historical archive attestation needs its own migration")
    with resource_pool.locked(store.root/".global-worker.lock",shared=True,blocking=False):
        active=store.lease_active(cid)
        closed=store.latest.get(guard.get("lease"),{})
        if (active or closed.get("state") not in lease.CLOSED or closed.get("cid")!=cid
                or not store.dead(cid) or _active_fds(folder,os.getpid()) is not None):
            raise ValueError("historical guarded ownership unresolved")
        if result.get("status")=="success":
            if guard.get("status")!="completed" or result.get("container_dead") is not True:
                raise ValueError("historical success lacks terminal proof")
            if "output_sha256" in result:
                metrics={"outputs":{name:{"sha256":digest}
                                    for name,digest in result["output_sha256"].items()}}
            else:
                final=result["final_dominant"]
                if final.get("source_output","conseq.csv")!="conseq.csv":
                    raise ValueError("historical scored output pins scratch")
                metrics={"outputs":{"conseq.csv":{"sha256":final["conseq_csv_sha256"]}}}
            r._verify_metrics(metrics,folder)
        elif result.get("status")!="failed":
            raise ValueError("nonterminal guarded result")
        files,_=r.deletion_plan(folder)
        plan={"path":str(folder),"policy":POLICY,"planned_files":len(files),
              "planned_bytes":sum(p.lstat().st_blocks*512 for p in files if p.lstat().st_nlink==1)}
        if not apply:
            return {**plan,"status":"planned"}
        if "output_sha256" in result:
            from benchmarks.expanded.p0_physical_retention import retain_completed as retain
        else:
            from benchmarks.expanded.p1_synthetic_cohort import retain_terminal as retain
        report=retain(folder,row,{},inspect=lambda _env, ident: not store.dead(ident))
        return {**plan,**report,"status":"cleaned"}


def clean_one(folder,store,apply,*,reviewed=None,allow_fresh_absence=False):
    if folder.resolve()!=folder or not folder.is_dir():
        raise ValueError("unsafe run path")
    if "unicycler" in str(folder) and "H192" in str(folder):
        raise ValueError("legacy H192 input-correction witness")
    if folder.parent == store.root/"outputs/quarantine":
        if reviewed is not None:
            raise ValueError("quarantine requires its own retirement plan")
        from benchmarks.assembler_bench.px_quarantine_gc import retire
        return retire(folder,store,apply=apply)
    # An archived attempt without a seal is still discoverable and may be
    # retired using its own indexed failure and exact closed ownership.
    if (folder.parent == store.root/"outputs/attempts"
            and ATTEMPT_ARCHIVE.fullmatch(folder.name)
            and not terminal_seals(folder)):
        from benchmarks.assembler_bench.px_closed_failure_gc import retire_failure
        if reviewed is not None:
            raise ValueError("archived failure requires an independent retirement plan")
        return retire_failure(folder, store, apply=apply)
    if terminal_seals(folder):
        if folder.parent == store.root/"outputs":
            receipt = None
            try:
                arm = sched.arm_from_receipt(store.root, px_arm_identity(folder))
                receipt = (sched.verify_receipt(store.root, arm)
                           if arm is not None else None)
            except ValueError:
                # clean_sealed reports the exact integrity refusal verbatim.
                receipt = None
            if (receipt is not None
                    and superseded_terminal_seal(folder, store.root, arm,
                                                 receipt)
                    and not any(r.ATTEMPT_SEAL.fullmatch(path.name)
                                for path in terminal_seals(folder))):
                # The canonical seal is provably an earlier attempt. Prove the
                # current attempt independently; on apply the sealing path
                # writes its own attempt-qualified seal and never rewrites the
                # historical one.
                return clean_unsealed_px(folder, store, apply, reviewed=reviewed,
                                         allow_fresh_absence=allow_fresh_absence)
        # Legacy failures kept unscored scientific tables outside scratch.
        # Use their own receipt/ownership proof without modifying a seal.
        if reviewed is None and folder.parent == store.root/"outputs" and not (folder/"scratch").exists():
            from benchmarks.assembler_bench.px_unscored_table_gc import retire
            try:
                table_plan = retire(folder,store,apply=False)
            except (ValueError,OSError,RuntimeError,KeyError,TypeError):
                table_plan = None
            if table_plan and table_plan["status"] == "planned":
                return retire(folder,store,apply=True) if apply else table_plan
        return clean_sealed(folder,store,apply,reviewed=reviewed)
    files,_=r.deletion_plan(folder)
    if not files:
        if reviewed is not None:
            raise ValueError("reviewed target no longer has disposable files")
        # A directory already conforming requires no authority to delete
        # anything, but is NOT being certified as terminal.
        return {"path":str(folder),"status":"conformant_unverified","planned_files":0}
    if (folder.parent==store.root/"remap/attempts" and reviewed is None
            and (folder/"scratch").is_dir()):
        from benchmarks.assembler_bench.px_closed_remap_gc import retire
        return retire(folder,store,apply=apply)
    if folder.parent==store.root/"outputs":
        if reviewed is None and (folder/"scratch").is_dir():
            from benchmarks.assembler_bench.px_closed_failure_gc import retire_failure
            try:
                ident = px_arm_identity(folder)
                arm = sched.arm_from_receipt(store.root, ident)
                receipt = sched.verify_receipt(store.root, arm) if arm else None
            except (ValueError, OSError, RuntimeError, KeyError, TypeError):
                # Original proof path can still retire an otherwise sealed or
                # independently attested arm; do not weaken its admission.
                receipt = None
            if receipt and receipt.get("outcome") == "failure":
                return retire_failure(folder, store, apply=apply)
        return clean_unsealed_px(folder,store,apply,reviewed=reviewed,
                                 allow_fresh_absence=allow_fresh_absence)
    if reviewed is not None:
        raise ValueError("reviewed target has no supported terminal binding")
    if (folder/"case.json").is_file() and (folder.parent/"prepared_manifest.json").is_file():
        return clean_unsealed_guarded(folder,store,apply)
    raise ValueError("unlisted artifacts but no independently bound terminal seal")


FROZEN = Path("/workspace/micall-frozen-seven-20261117")
LEGACY_CONF = Path("/workspace/ivanka-podman-overlay-20261103/storage.conf")


def frozen_store_absent(phase):
    """Require an exact historical store inventory with no mount of this phase."""
    env={k:v for k,v in os.environ.items() if not k.startswith("CONTAINERS_")}
    env["CONTAINERS_STORAGE_CONF"]=str(LEGACY_CONF)
    if not LEGACY_CONF.is_file():
        return False
    graph=subprocess.check_output(["podman","info","--format","{{.Store.GraphRoot}}"],
                                  env=env,text=True,timeout=60).strip()
    if not Path(graph).is_relative_to(LEGACY_CONF.parent):
        raise ValueError("original-seven graph root differs")
    ids=subprocess.check_output(["podman","ps","-a","--no-trunc","-q"],
                                env=env,text=True,timeout=60).splitlines()
    if any(not CID.fullmatch(cid) for cid in ids):
        raise ValueError("invalid original-seven container inventory")
    for cid in ids:
        rows=json.loads(subprocess.check_output(["podman","inspect",cid],
                                                env=env,text=True,timeout=60))
        if len(rows)!=1 or rows[0].get("Id")!=cid or not isinstance(rows[0].get("Mounts"),list):
            raise ValueError("invalid original-seven container mounts")
        for mount in rows[0]["Mounts"]:
            source=mount.get("Source")
            if not isinstance(source,str) or not source.startswith("/"):
                raise ValueError("unknown original-seven mount")
            source=Path(source).resolve()
            if source.is_relative_to(phase) or phase.is_relative_to(source):
                return False
    return True


def historical_rows(phase):
    summary=load(phase/"attempt_summary.json")
    if phase.name=="phase-synthetic464":
        ledger=phase/"results.jsonl"
        if (summary.get("cases_attempted")!=summary.get("expected_cases")
                or summary.get("result_sha256")!=r._hash(ledger)):
            raise ValueError("synthetic completed ledger differs")
        for line in ledger.read_text().splitlines():
            row=json.loads(line)
            case=phase/row["id"]
            if not case.is_relative_to(phase) or case.resolve()!=case or load(case/"matrix.json")!=row:
                raise ValueError("synthetic case ledger differs")
            for tool,record in row["results"].items():
                folder=case/tool
                yield folder,record,{"ledger_sha256":summary["result_sha256"],
                    "matrix_sha256":r._hash(case/"matrix.json")},True
    else:
        if not (summary.get("finished") is True or summary.get("ivanka_deferred") is True):
            raise ValueError("physical completion receipt absent")
        for ledger in sorted(phase.glob("*/results.jsonl")):
            digest=r._hash(ledger)
            for line in ledger.read_text().splitlines():
                row=json.loads(line)
                record=row.get("arm") or {}
                if not record.get("artifact_dir"):
                    continue
                folder=Path(record["artifact_dir"])
                if not folder.is_relative_to(phase/"artifacts") or folder.resolve()!=folder:
                    continue
                yield folder,record,{"ledger_sha256":digest},False


def clean_frozen(phase,apply):
    """Completed, locked original-seven phases without overlapping mounts.

    Earlier runners did not record CIDs. The immutable completion summary,
    exact ledger/arm receipt, held campaign lock, and absent phase mounts
    jointly establish inactivity. Never infer that from an exit code alone.
    """
    with exclusive_lock(phase):
        if not frozen_store_absent(phase):
            raise ValueError("original-seven phase is mounted by a container")
        seen=set()
        checked=time.monotonic()
        for folder,record,source,synthetic in historical_rows(phase):
            if folder in seen:
                continue
            seen.add(folder)
            try:
                if folder.resolve()!=folder or not folder.is_dir():
                    raise ValueError("unsafe historical arm")
                if (folder/"scratch-archive-attestation.json").exists():
                    raise ValueError("historical archive attestation needs its own migration")
                if synthetic:
                    if (record.get("podman_stage")!="complete"
                            or load(folder/"execution.json")!=record):
                        raise ValueError("synthetic detached terminal receipt differs")
                    if record.get("status")=="success":
                        final=record["final_dominant"]
                        if final["source_output"]!="conseq.csv":
                            raise ValueError("legacy receipt pins scratch path")
                        metrics={"outputs":{"conseq.csv":{"sha256":final["conseq_csv_sha256"]}}}
                    else:
                        metrics=None
                else:
                    if not (record.get("artifact_retention",{}).get("removed") is True
                            or record.get("terminal_retention",{}).get("retired") is True):
                        raise ValueError("physical terminal retirement not recorded")
                    if (folder/"scratch").exists():
                        raise ValueError("old physical scratch still present")
                    metrics=record.get("metrics")
                if metrics is not None:
                    r._verify_metrics(metrics,folder)
                if _active_fds(folder,os.getpid()) is not None:
                    raise ValueError("historical arm still in use")
                if time.monotonic()-checked>30:
                    if not frozen_store_absent(phase):
                        raise ValueError("original-seven phase became mounted")
                    checked=time.monotonic()
                if (folder/"scratch").exists():
                    if not synthetic:
                        raise ValueError("unexpected scratch")
                    # Preserve scientific finals before filtering, exactly as
                    # with newly finished guarded arms.
                    if apply:
                        r.promote_finals(folder)
                        r.preserve_mapping_diagnostics(folder,source)
                files,_=r.deletion_plan(folder)
                plan={"path":str(folder),"policy":POLICY,"planned_files":len(files),
                    "planned_bytes":sum(p.lstat().st_blocks*512 for p in files if p.lstat().st_nlink==1),
                    **source}
                if apply:
                    result=r.prune_unlisted(folder,container_dead=lambda:True)
                    if metrics is not None:r._verify_metrics(metrics,folder)
                    yield {**plan,**result,"status":"cleaned"}
                else:
                    yield {**plan,"status":"planned"}
            except Exception as exc:
                yield {"path":str(folder),"status":"refused","reason":str(exc)}


def clean_full464(root,apply):
    """The completed, pre-CID full464 controller uses its original lock/store."""
    from benchmarks.expanded.p1_full464_controller import DEFAULT_LOCK, load_committed
    with resource_pool.locked(Path(DEFAULT_LOCK),blocking=False):
        if not frozen_store_absent(root):
            raise ValueError("original-seven phase is mounted by a container")
        manifest=load(root/"run_manifest.json")
        summary=load(root/"attempt_summary.json")
        ledger=root/"results.jsonl"
        rows=[json.loads(line) for line in ledger.read_text().splitlines() if line.strip()]
        names=[row["id"] for row in rows]
        if (manifest["schema"]!="ivanka.p1.full464.candidate-controller.v1"
                or summary["schema"]!=manifest["schema"]
                or summary["result_sha256"]!=r._hash(ledger)
                or summary["cases_attempted"]!=len(rows)
                or len(set(names))!=len(names)
                or names!=manifest["selected_cases"]):
            raise ValueError("full464 completion ledger differs")
        image=manifest["candidate_image"]
        checked=time.monotonic()
        for row in rows:
            folder=root/row["id"]
            try:
                if folder.parent!=root or folder.resolve()!=folder:
                    raise ValueError("unsafe full464 arm")
                receipt=load(folder/"receipt.json")
                if load_committed(folder,receipt["case_hashes"],image)!=row:
                    raise ValueError("full464 committed row differs")
                candidate=row["results"]["ivanka"]
                if (candidate.get("container_dead") is not True
                        or _active_fds(folder,os.getpid()) is not None):
                    raise ValueError("full464 terminal ownership unresolved")
                failed_scratch=(folder/"scratch").exists()
                if failed_scratch and (candidate.get("status")!="failed"
                        or candidate.get("final_dominant") or candidate.get("per_truth")):
                    raise ValueError("full464 scratch may contain scored evidence")
                seal=folder/"terminal_evidence.json"
                source=load(seal)["source_hashes"]
                evidence=r._load_sealed_evidence(seal,source)
                verify_local_sources(folder,source)
                r.verify_policy_evidence(evidence,seal,folder)
                if failed_scratch:
                    failure=evidence.get("failure",{})
                    if ("metrics" in evidence or evidence.get("native_outputs")
                            or failure.get("exit_code")!=candidate.get("exit_code")
                            or failure.get("error")!=candidate.get("error")
                            or failure.get("container_wall_seconds")!=candidate.get("wall_seconds")
                            or source.get("image_id")!=image
                            or any(source.get(k)!=v for k,v in receipt["case_hashes"].items())):
                        raise ValueError("full464 failed scratch seal differs")
                if time.monotonic()-checked>30:
                    if not frozen_store_absent(root):
                        raise ValueError("original-seven phase became mounted")
                    checked=time.monotonic()
                files,_=r.deletion_plan(folder)
                plan={"path":str(folder),"policy":POLICY,"planned_files":len(files),
                      "planned_bytes":sum(p.lstat().st_blocks*512 for p in files if p.lstat().st_nlink==1)}
                if apply:
                    if failed_scratch:
                        result=r.prune_unlisted(folder,container_dead=lambda:frozen_store_absent(root))
                    else:
                        result=r.terminal_retire(folder,evidence_path=seal,source_hashes=source,
                                                 container_dead=True,compress_tables=False)
                    yield {**plan,**result,"status":"cleaned"}
                else:
                    yield {**plan,"status":"planned"}
            except Exception as exc:
                yield {"path":str(folder),"status":"refused","reason":str(exc)}


def discover(root,shared_root=pilot.ROOT):
    """Never descend into git, inputs, images, or an already identified arm."""
    for parent,dirs,files in os.walk(root,followlinks=False):
        path=Path(parent)
        if input_boundary(path, set(dirs) | set(files)):
            dirs[:]=[]
            continue
        if path == shared_root:
            # Receipt/index/ledger namespaces are outside the output policy.
            dirs[:]=[n for n in dirs if n in ("outputs","remap")]
        if (path.parent == shared_root/"outputs" and "-PX-" in path.name
                or (path.parent == shared_root/"outputs/attempts"
                    and ATTEMPT_ARCHIVE.fullmatch(path.name))
                or path.parent == shared_root/"outputs/quarantine"
                or path.parent == shared_root/"remap/attempts"):
            dirs[:]=[]
            yield path
            continue
        if ("terminal_evidence.json" in files
                or any(r.ATTEMPT_SEAL.fullmatch(name) for name in files)):
            dirs[:]=[]
            yield path
            continue
        if ("case.json" in files and "podman.log" in files
                or "receipt.json" in files and "retention.json" in files
                or "micall_internal_timing.json" in files
                or "execution.json" in files and ("timing.json" in files or "stderr.log" in files)):
            dirs[:]=[]
            yield path
            continue
        dirs[:]=[n for n in dirs if n not in {".git","target","node_modules","__pycache__",
                "scratch","reads","hidden-truth","physical-inputs","venv",".venv","overlay",
                "site","docs","fixtures","tests","src","store","graphroot","build","dist",
                "overlay-images","overlay-layers","overlay-containers","bench-ci-venv"}
                 and not (path/n).is_symlink()]


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run",type=Path)
    parser.add_argument("--apply",action="store_true")
    parser.add_argument("--shared-root",type=Path,default=pilot.ROOT)
    parser.add_argument("--reviewed-plan",type=Path,help="exact prior PX dry-run log")
    parser.add_argument("--plan-sha256",help="SHA-256 of complete reviewed plan")
    parser.add_argument("--fresh-absence",action="store_true",
        help="for one PX arm: allow two fresh exact-CID absence probes to "
             "stand in for a missing launcher cleanup or teardown field, "
             "with a closed lease; a successful arm also needs a proven "
             "superseded canonical seal")
    args=parser.parse_args(argv)
    if bool(args.reviewed_plan) != bool(args.plan_sha256):
        parser.error("--reviewed-plan and --plan-sha256 are required together")
    if args.fresh_absence and args.reviewed_plan:
        parser.error("--fresh-absence cannot be combined with a reviewed plan")
    root=args.run
    if not root.is_absolute():root=Path.cwd()/root
    if root.resolve()!=root or not root.is_dir():
        parser.error("run path must be a canonical directory")
    store=SharedStore(args.shared_root.resolve())
    if (args.fresh_absence and root.parent != store.root/"outputs"):
        parser.error("--fresh-absence is limited to one PX output arm")
    totals=Counter()
    def rows():
        if args.reviewed_plan:
            from benchmarks.reviewed_cleanup_plan import execute
            yield from execute(root,args.reviewed_plan,args.plan_sha256,store,
                               clean_one,apply=args.apply)
            return
        if (root.parent==FROZEN and root.name in ("phase-real198",
                "phase-real198-memory-retries","phase-synthetic464")):
            yield from clean_frozen(root,args.apply)
            return
        if root==Path("/workspace/ivanka-p1-full464-12d8c72-20261124"):
            yield from clean_full464(root,args.apply)
            return
        for folder in discover(root,store.root):
            try:
                yield clean_one(folder,store,args.apply,
                                allow_fresh_absence=args.fresh_absence)
            except Exception as exc:
                yield {"path":str(folder),"status":"refused","reason":str(exc)}
    for row in rows():
        totals[row["status"]]+=1
        totals["planned_bytes"]+=row.get("planned_bytes",0)
        totals["removed_unlisted_allocated_bytes"]+=row.get("removed_unlisted_allocated_bytes",0)
        print(json.dumps(row,sort_keys=True),flush=True)
    print(json.dumps({"summary":dict(totals),"policy":POLICY,"root":str(root)},sort_keys=True),flush=True)
    return 1 if totals["refused"] else 0


if __name__=="__main__":
    raise SystemExit(main())
