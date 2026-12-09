"""Nonqualifying frozen-MiCall development pilot with one read-only ELF mount.

No image build, tag, import, frozen code edit, alternate watchdog or qualifying
result schema. An explicit operator grant binds the full plan, base image,
candidate source, artifact, canonical case and evidence directory. The existing
shared guard owns actual admission, CID lifetime, RSS and teardown.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
from types import SimpleNamespace

from benchmarks.fail_closed_guard import binding
from benchmarks.fail_closed_guard.errors import GuardExceeded
from benchmarks.kernel_accounting import finish_spawn
from . import p1_bounded_pilot_runner as r
from . import calibration_rival as frozen
from .p1_full464_controller import FORBIDDEN_MOUNT_TOKENS

SCHEMA = "ivanka.p1.development-overlay-plan.v1"
RESULT = "ivanka.p1.development-overlay-diagnostic.v1"
TARGET = "/usr/local/bin/ivanka"
SHA = re.compile(r"[0-9a-f]{64}")
COMMIT = re.compile(r"[0-9a-f]{40}")
FIELDS = {"schema", "base_image", "source_commit", "artifact_path",
          "artifact_sha256", "case", "owner", "evidence_root"}


CALIBRATION_FIELDS = {"calibration_plan_path", "calibration_plan_sha256"}


def valid_fields(doc):
    return set(doc) in (FIELDS, FIELDS | CALIBRATION_FIELDS)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def regular_path(path):
    p = Path(path)
    require(p.is_absolute() and p.resolve() == p and not p.is_symlink()
            and p.is_file(), "noncanonical or missing regular file")
    return p


def check_artifact(path, digest):
    p = regular_path(path)
    require(p.name == "ivanka" and ":" not in str(p)
            and not any(x in str(p).lower() for x in FORBIDDEN_MOUNT_TOKENS),
            "unexpected development artifact path")
    require(stat.S_IMODE(p.stat().st_mode) == 0o555
            and stat.S_IMODE(p.parent.stat().st_mode) == 0o500
            and list(p.parent.iterdir()) == [p],
            "development artifact must be in a sealed single-file directory")
    require(isinstance(digest, str) and SHA.fullmatch(digest) and r.sha256(p) == digest,
            "development binary digest differs")
    elf = r.inspect_elf_portability(p)
    require(elf["interp"] == r.PORTABLE_INTERP and not elf["runpath"]
            and elf["needed"] == list(r.PORTABLE_NEEDED)
            and max(elf["glibc_minor_versions"], default=0) <= r.PORTABLE_MAX_GLIBC_MINOR,
            "development ELF not portable in frozen image")
    return p


def load_plan(path, digest):
    p = regular_path(path)
    require(isinstance(digest, str) and SHA.fullmatch(digest) and r.sha256(p) == digest,
            "development plan digest differs")
    doc = json.loads(p.read_bytes())
    require(valid_fields(doc) and doc["schema"] == SCHEMA
            and doc["base_image"] == r.PARENT_IMAGE
            and COMMIT.fullmatch(doc["source_commit"])
            and re.fullmatch(r"[a-zA-Z0-9_-]+", doc["case"])
            and re.fullmatch(r"[a-zA-Z0-9_-]+", doc["owner"]),
            "invalid development plan")
    out = Path(doc["evidence_root"])
    require(out.is_absolute() and out.resolve() == out and not out.exists(),
            "development evidence root must be a fresh canonical path")
    check_artifact(doc["artifact_path"], doc["artifact_sha256"])
    if CALIBRATION_FIELDS <= set(doc):
        require(SHA.fullmatch(doc["calibration_plan_sha256"])
                and r.sha256(regular_path(doc["calibration_plan_path"]))
                == doc["calibration_plan_sha256"], "calibration plan digest differs")
    return doc


def command(doc, case_dir, output, timer, name, cidfile, threads):
    base = r.build_command(case_dir, output, doc["base_image"], timer, name,
                           cidfile, threads=threads)
    r.assert_reference_blind(base)
    p = check_artifact(doc["artifact_path"], doc["artifact_sha256"])
    mount = str(p) + ":" + TARGET + ":ro"
    i = base.index("--entrypoint")
    return base[:i] + ["-v", mount] + base[i:]


PREFLIGHT_NAME = "ivanka-dev-preflight"
PREFLIGHT_CIDFILE = "/tmp/ivanka-dev-preflight.cid"


def preflight_command(doc, case_dir, timer, contract):
    """Validate the exact spawn-time argv before any slot, lease or spawn.

    Mirrors the shape run() will execute: the results mount derives from the
    plan's evidence root, so a forbidden token there must fail here, while no
    grant, STOP, heartbeat or container exists yet. Uses the real command()
    with inert placeholder identity and the actual parallel contract threads.
    """
    return command(doc, case_dir, Path(doc["evidence_root"]) / "outputs",
                   timer, PREFLIGHT_NAME, PREFLIGHT_CIDFILE,
                   contract["profile"]["threads"])


def verify_mounts(info, *, cid, image, argv, artifact, digest, pid):
    require(info["Id"] == cid and info["Image"].removeprefix("sha256:") == image
            and info["State"]["Pid"] == pid, "live diagnostic container identity differs")
    expected = {}
    for i, arg in enumerate(argv):
        if arg == "-v":
            source, dest, mode = argv[i+1].split(":")
            expected[dest] = (source, mode == "rw")
    observed = {m["Destination"]: (m["Source"], m["RW"]) for m in info["Mounts"]
                if m["Type"] == "bind"}
    require(len(info["Mounts"]) == len(expected) == 4 and observed == expected,
            "actual diagnostic bind mounts differ")
    p = check_artifact(artifact, digest)
    # Read the actual mounted bytes through the already-bound live init
    # namespace. No extra process runs inside the measurement container.
    mounted = Path(f"/proc/{pid}/root") / TARGET.lstrip("/")
    require(mounted.is_file() and r.sha256(mounted) == digest
            and mounted.stat().st_ino == p.stat().st_ino
            and mounted.stat().st_dev == p.stat().st_dev,
            "actual mounted ELF differs")
    return {"cid": cid, "pid": pid, "base_image": image,
            "artifact_sha256": digest, "mounts": observed}


def case_binding(doc, data, ledger):
    """Return exact input identity; replacement reads never reuse parent scores."""
    if CALIBRATION_FIELDS <= set(doc):
        from .calibration_execution import load_plan
        calibration = load_plan(regular_path(doc["calibration_plan_path"]),
                                doc["calibration_plan_sha256"], data, [doc["case"]])
        row = calibration["cases"][doc["case"]]
        case_dir = Path(calibration["candidate_root"]) / doc["case"]
        hashes = row["candidate_sha256"]
        manifest_sha = row["candidate_manifest_sha256"]
        require(r.sha256(regular_path(case_dir/"manifest.json")) == manifest_sha,
                "calibration manifest differs")
        verify_reads(case_dir, hashes)
        return case_dir, hashes, manifest_sha, calibration
    known = {x["id"]: x["sha256"] for x in json.loads((data/"cohort.json").read_text())["cases"]}
    require(len(known) == 464 and doc["case"] in known, "noncanonical case")
    case_dir = data/doc["case"]
    hashes = known[doc["case"]]
    mpath = regular_path(case_dir/"manifest.json")
    manifest_sha = r.sha256(mpath)
    m = json.loads(mpath.read_bytes())
    require(m["sha256"] == hashes and m["hidden_truth_file"] == "hidden-truth/haplotypes.fasta"
            and m["score_model_revision"] == 2 and m["truth_is_evaluation_only"] is True,
            "canonical manifest differs")
    # Rebind the truth scoring roster to independently frozen original rows.
    original, _ = r.load_frozen(ledger, r.PINS["phase-synthetic464/results.jsonl"], known)
    row = original[doc["case"]]
    from .score import read_fasta
    truths = read_fasta(case_dir/"hidden-truth/haplotypes.fasta")
    require(len(truths) == len(m["nominal_fractions"]) == m["haplotype_count"]
            and row["family"] == m["family"], "truth roster differs")
    for arm in row["results"].values():
        for name, truth in arm.get("per_truth", {}).items():
            index = int(name.removeprefix("truth_"))
            require(truth["nominal_abundance"] == m["nominal_fractions"][index]
                    and truth["length"] == len(truths[index])
                    and truth["truth_sha256"] == hashlib.sha256(truths[index].encode()).hexdigest(),
                    "frozen scored truth differs")
    verify_reads(case_dir, hashes)
    return case_dir, hashes, manifest_sha, None


def verify_reads(case_dir, hashes):
    r.verify_case_hashes(case_dir, hashes)
    require(set((case_dir/"reads").iterdir()) == {case_dir/"reads/R1.fastq.gz",
                                                case_dir/"reads/R2.fastq.gz"}
            and all(not p.is_symlink() for p in (case_dir/"reads").iterdir()),
            "unexpected read mount contents")


def prepare(doc, plan_sha):
    data, ledger, timer = map(Path, (r.DEFAULT_DATA, r.DEFAULT_FROZEN, r.DEFAULT_TIMER))
    r.verify_pins(data, ledger, timer)
    case_dir, hashes, manifest_sha, calibration = case_binding(doc, data, ledger)
    pins = r.verify_guard_source_pins(parallel=True)
    b = r.SHARED_PX_BOUNDARY
    storage = r.verify_px_store_binding(b["storage_conf"], expected_graphroot=b["graphroot"])
    boundary = r.verify_shared_px_boundary(lock=b["global_lock"], lease_root=b["lease_root"],
        watchdog_path=b["watchdog_alive"], storage_conf=b["storage_conf"], graphroot=storage["graphroot"])
    env = r.pinned_podman_env(b["storage_conf"])
    roster = frozen.pinned(frozen.IMAGES, r.FROZEN_MANIFEST_SHA256)
    require(roster["ivanka"] == doc["base_image"], "frozen parent manifest differs")
    rc, image = r._default_inspect(doc["base_image"], "{{.Id}}", env=env)
    require(rc == 0 and image.removeprefix("sha256:") == doc["base_image"],
            "frozen parent absent")
    contract = r.parallel_contract(SimpleNamespace(parallel_priority=1, lease_root=b["lease_root"]))
    preflight_command(doc, case_dir, timer, contract)
    cases_sha = hashlib.sha256(json.dumps([doc["case"]], sort_keys=True).encode()).hexdigest()
    grants = {"source_commit": doc["source_commit"], "image": doc["base_image"],
              "cases_sha256": cases_sha, "owner": doc["owner"],
              "evidence_root": doc["evidence_root"], "parallel_contract": contract}
    prepared = {"schema": RESULT, "qualification_claim": False, "development_only": True,
            "plan_sha256": plan_sha, "plan": doc, "case_hashes": hashes,
            "input_sha256": r.input_fingerprint(hashes), "manifest_sha256": manifest_sha, "guard_pins": pins,
            "shared_px_boundary": boundary, "operator_bindings": grants}
    if calibration is not None:
        prepared["calibration"] = calibration
    return prepared, env, case_dir, timer


def run(doc, plan_sha, slot):
    prepared, env, case_dir, timer = prepare(doc, plan_sha)
    grants = prepared["operator_bindings"]
    grant_path = r.parallel_slot_path(slot)
    grant = r.verify_operator_slot(slot, path=grant_path, **grants)
    require(grant.get("development_plan_sha256") == plan_sha,
            "operator grant does not bind development plan")
    out = Path(doc["evidence_root"])
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    r.claim_slot(out, slot, owner=doc["owner"], cases_sha256=grants["cases_sha256"],
                 evidence_root=grants["evidence_root"])
    r.atomic_json(out/"prepared.json", prepared)
    results = r._prepare_case_dir(out/"outputs")
    name = "ivanka-dev-" + hashlib.sha256(str(out).encode()).hexdigest()[:18]
    execution = r.CaseExecution([], env, results/"podman.log")
    b = r.SHARED_PX_BOUNDARY
    manifest = {"candidate_source_commit": doc["source_commit"],
                "candidate_image": doc["base_image"] + ":" + doc["artifact_sha256"]}
    request = r.core_request(grants["parallel_contract"], manifest, doc["case"])
    proof = {}
    record = {"schema": RESULT, "development_only": True, "qualification_claim": False,
              "plan_sha256": plan_sha, "prepared_sha256": r.sha256(out/"prepared.json"),
              "base_image": doc["base_image"], "source_commit": doc["source_commit"],
              "artifact_sha256": doc["artifact_sha256"], "case": doc["case"],
              "status": "failed", "score": None, "truth_used_at_assembly_time": False}

    def spawn(cidfile, spawn_env, *, resource_profile):
        execution.command = command(doc, case_dir, results, timer, name, cidfile,
                                    resource_profile.threads)
        r.atomic_json(out/"argv.json", execution.command)
        execution.env = dict(spawn_env)
        return execution.spawn(cidfile, spawn_env, resource_profile=resource_profile)

    def bind(cid, bind_env, snapshot=None):
        bound = binding.bind_container(cid, bind_env, snapshot=snapshot)
        info = json.loads(binding.command(["podman", "inspect", cid], bind_env))
        require(len(info) == 1, "ambiguous live container inspection")
        proof.update(verify_mounts(info[0], cid=cid, image=doc["base_image"],
            argv=execution.command, artifact=doc["artifact_path"],
            digest=doc["artifact_sha256"], pid=bound["pid"]))
        r.atomic_json(out/"mount-proof.json", proof)
        return bound

    try:
        guard = r.p1_harness.run_prospective(owner=doc["owner"], lease_root=b["lease_root"],
            stop_path=r.DEFAULT_STOP, disk_path="/workspace", spawn=spawn, env=env,
            lock_path=b["global_lock"], watchdog_path=b["watchdog_alive"],
            watchdog_graphroot=b["graphroot"], running=execution.running, measure=execution.measure,
            bind_container=bind, parallel_request=request)
        record["guard"] = guard
        require(guard["status"] == "completed" and proof and execution.process.returncode == 0,
                "diagnostic guard or execution did not complete")
        check_artifact(doc["artifact_path"], doc["artifact_sha256"])
        r.verify_case_hashes(case_dir, prepared["case_hashes"])
        require(r.sha256(case_dir/"manifest.json") == prepared["manifest_sha256"],
                "canonical manifest changed during diagnostic")
        scored = {}
        r.score_case(case_dir, results, scored, doc["base_image"])
        # Never emit the ordinary candidate image or case/qualification schema.
        scored.pop("sha256", None)
        record.update(scored)
        record["mount_proof_sha256"] = r.sha256(out/"mount-proof.json")
        record["output_sha256"] = {name:r.sha256(results/name) for name in
                                  ("conseq.csv","conseq_all.csv","timing.json","podman.log","nuc.csv","insertions.csv")}
        from benchmarks.retention_policy import UNSTITCHED_SCORING, RAW_ASSEMBLY_FILES
        for name in sorted(UNSTITCHED_SCORING | RAW_ASSEMBLY_FILES):
            if (results/name).is_file():
                record["output_sha256"][name]=r.sha256(results/name)
    except GuardExceeded as exc:
        record.update(error=exc.reason, guard_error=exc.reason,
                      guard_result=exc.guard_result, teardown=exc.teardown)
    except Exception as exc:
        record.update(status="failed", score=None, error=f"{type(exc).__name__}: {exc}")
    finally:
        execution.close()
        accounting = finish_spawn(execution.process)
        if accounting is not None:
            record["kernel_accounting"] = accounting
        record["returncode"] = execution.process.returncode if execution.process is not None else None
        r.atomic_json(out/"diagnostic.json", record)
    return record


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--plan-sha256", required=True)
    modes = p.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check", action="store_true")
    modes.add_argument("--armed", action="store_true")
    p.add_argument("--slot")
    a = p.parse_args(argv)
    try:
        doc = load_plan(a.plan, a.plan_sha256)
        if a.check:
            prepared, *_ = prepare(doc, a.plan_sha256)
            print(json.dumps(prepared, sort_keys=True))
            return 0
        require(a.slot, "explicit operator grant required")
        result = run(doc, a.plan_sha256, a.slot)
        print(result["status"], result.get("score"), result.get("error"), flush=True)
        return 0 if result["status"] == "success" else 1
    except (ValueError, OSError, KeyError, TypeError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
