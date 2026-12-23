"""Run a measured Ivanka campaign so that it survives restarts and disk pressure.

A campaign runs every row of its lane lists once on one already-built image
through ``scripts/core_parallel_campaign.py``, exactly as the earlier lane
scripts did, with these differences:

* Every path it keeps is under the configured storage root, shown at
  /workspace by ``storage_ns.sh``; nothing it keeps sits on the host's
  /workspace, so the disk janitor cannot erase it.
* Each attempt measures on the fast disk when there is room above the
  janitor's limit: a store holding just the campaign's image and the
  attempt's own folder are mounted from the host's /workspace for that one
  run, and the finished folder is copied to the storage root before anything
  reads it.  The fast copies are cheap to lose: if the janitor takes one, it
  is rebuilt and the attempt is retried on the same terms (intent 025: a
  harness fault, not a measurement).  Each attempt's disk is in campaign.log.
* Low space never stops it.  Without room on the fast disk it measures on
  the storage root; when the storage root is short, it waits.  A restart resumes from the folders on the
  storage root: a row with a ``.done`` marker is never run again.

Usage: python3 -m benchmarks.durable.campaign SPEC.json

SPEC (paths are logical, i.e. as seen at /workspace inside the namespace,
except ``host_root``)::

  {"name": "bf1ad4f",
   "root": "ivanka-campaigns/bf1ad4f",
   "commit": "<40 hex>", "image": "<64 hex>",
   "receipt": "/workspace/.../retained-image.json", "retained_image": true,
   "harness": "/workspace/.../repo", "python": "/workspace/.../bin/python",
   "lanes": {"syn-a": "syn-a.txt", "repl": "repl-rows.tsv"},
   "plans": {"<plan sha256>": "/workspace/...plan.json"},
   "store": "ivanka-exploratory-podman-20261121",
   "host_root": "/workspace", "storage_root": "/mnt/slow-drive/workspace",
   "min_free_gb": 5}

``"fast_store": false`` measures every row on the storage root's store (for
an image whose store copy cannot be made).

A lane file holds one case per line; a line ``case<TAB>plan_sha256`` runs a
replacement-input (calibration) row.  ``done.tsv`` in the campaign root lists
``lane<TAB>case`` rows measured elsewhere that must not be run again.
"""

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
NS = HERE / "storage_ns.sh"
MAX_TRIES = 60          # not-launched and deferred tries never count as attempts
WAIT = 120              # seconds between capacity retries, as before
FAST_MARK = ".ivanka-fast-copy-complete"
LOG_LOCK = threading.Lock()


def log(spec, text):
    line = "%s %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), text)
    with LOG_LOCK:
        with open(real(spec, spec["root"]) / "campaign.log", "a") as f:
            f.write(line)
    sys.stdout.write(line)
    sys.stdout.flush()


def real(spec, rel):
    """Host path of a path under the storage root."""
    return Path(spec["storage_root"]) / rel


def fast(spec, rel):
    return Path(spec["host_root"]) / rel


def logical(rel):
    return "/workspace/" + rel


def free_gb(path):
    path = Path(path)
    while not path.exists():
        path = path.parent
    st = os.statvfs(path)
    return st.f_bavail * st.f_frsize / 1e9


def wait_for_space(spec, path, need_gb, why):
    said = False
    while free_gb(path) < need_gb:
        if stop_requested(spec):
            raise SystemExit(0)
        if not said:
            log(spec, "waiting for %.0f GB free on %s for %s (now %.1f GB)"
                % (need_gb, path, why, free_gb(path)))
            said = True
        time.sleep(WAIT)


def stop_requested(spec):
    return (real(spec, spec["root"]) / "STOP").exists()


def ns(spec, argv, fast_paths=(), **kw):
    env = dict(os.environ)
    env.pop("IVANKA_STORAGE_NS", None)
    env["IVANKA_STORAGE_FAST"] = ":".join(fast_paths)
    return subprocess.run([str(NS), *argv], env=env, **kw)


# ---- the fast copy of the image store --------------------------------------

STORE_LOCK = threading.Lock()
# When making the fast store fails (for example a layer file is missing from
# the shared store, so "podman save" cannot export the image), every lane
# measures on the storage root's store; trying again before this many seconds
# would only repeat a long failing copy before each attempt.
STORE_RETRY_SECONDS = 6 * 3600
STORE_FAILED = {}


def store_ready(spec):
    return (fast(spec, spec["store"]) / FAST_MARK).is_file()


def fast_room_gb(spec, need_gb):
    """Space left on the fast disk above the janitor's own limit after using need_gb."""
    return free_gb(spec["host_root"]) - need_gb - spec.get("janitor_limit_gb", 70)


def ensure_store(spec):
    """Make a fast-disk store holding just the campaign's image, if there is room.

    Returns True when the fast store is ready. The copy holds one image, loaded
    from the store on the storage root, so its image and layer identities are
    the same. When the fast disk has no room above the janitor's limit, the
    campaign measures on the storage root's store instead of stopping.
    """
    with STORE_LOCK:
        if store_ready(spec):
            return True
        if spec.get("fast_store") is False:
            return False
        failed = STORE_FAILED.get(spec["image"])
        if failed is not None and time.time() - failed < spec.get("store_retry_seconds", STORE_RETRY_SECONDS):
            return False
        size = spec.get("image_gb", 4)
        if fast_room_gb(spec, size + spec.get("attempt_gb", 1)) < spec.get("margin_gb", 2):
            return False
        dst = fast(spec, spec["store"])
        if dst.exists():
            set_aside_or_remove(spec, dst)
        start = time.time()
        log(spec, "loading image %s into a fast-disk store" % spec["image"][:12])
        (dst / "store").mkdir(parents=True)
        (dst / "run").mkdir()
        # The marker is written last, so a half-made store is never used.
        # Inside the namespace /workspace is the storage root; the host's own
        # /workspace is at $IVANKA_STORAGE_HOST.
        load = ('d="$IVANKA_STORAGE_HOST/$2"; '
                'podman save "$1" | podman --root "$d/store" --runroot "$d/run" load -q && '
                'podman --root "$d/store" --runroot "$d/run" image inspect --format "{{.Id}}" "$1"')
        r = ns(spec, ["sh", "-c", 'export CONTAINERS_STORAGE_CONF="$3"; ' + load, "-",
                      spec["image"], spec["store"],
                      logical(spec.get("store_conf", "ivanka-exploratory-ten-20261121/storage.conf"))],
               capture_output=True, text=True)
        if r.returncode != 0 or r.stdout.strip().splitlines()[-1:] != [spec["image"]]:
            log(spec, "fast store not made: %s" % (r.stderr or r.stdout).strip()[-300:])
            ns_rm(spec, dst)
            STORE_FAILED[spec["image"]] = time.time()
            return False
        (dst / FAST_MARK).write_text(json.dumps({"image": spec["image"], "copied_utc": time.time()}) + "\n")
        register_fast(spec, dst, time.time() - start, "the image %s on the storage root" % spec["image"])
        log(spec, "fast store ready in %.0f s" % (time.time() - start))
        return True


def ns_rm(spec, path):
    """Remove one of this tool's own fast-disk copies (files may belong to sub-uids)."""
    path = Path(path)
    host = Path(spec["host_root"]).resolve()
    if host not in path.resolve().parents:
        raise ValueError("refusing to remove outside the fast disk: %s" % path)
    subprocess.run(["podman", "unshare", "rm", "-rf", "--one-file-system", str(path)], check=True)


def set_aside_or_remove(spec, path):
    """Janise's notice is left where it can be read; an unfinished copy of ours goes."""
    path = Path(path)
    if (path / "JANISE_NOTISE.md").exists():
        os.rename(path, "%s.janise-notice-%s" % (path, time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())))
    else:
        ns_rm(spec, path)


def register_fast(spec, path, seconds, what):
    """Tell Janise the fast copy is cheap to lose, with its honest rebuild time."""
    import hashlib
    from benchmarks.durable.wasm import valuation_module
    recovery = int(seconds * 2 + 600)
    text = ("Fast-disk copy for the Ivanka measurement campaign %s, made by "
            "benchmarks/durable/campaign.py from %s. Nothing here is unique: if it is moved, the "
            "campaign copies it again within about %d s and retries the interrupted measurement."
            % (spec["name"], what, recovery))
    state = real(spec, "ivanka-durable-state/valuations")
    state.mkdir(parents=True, exist_ok=True)
    module = state / (hashlib.sha256(str(path).encode()).hexdigest()[:16] + ".wasm")
    module.write_bytes(valuation_module("NONE", recovery, text))
    r = subprocess.run(["janise", "register", "--path", str(path), "--valuation", str(module)],
                       capture_output=True, text=True)
    log(spec, "janise register %s: %s" % (path, "ok" if r.returncode == 0
                                          else "FAILED " + (r.stdout + r.stderr).strip()[-200:]))


def taken(path):
    """Whether the janitor moved this fast copy away during the run."""
    path = Path(path)
    return not path.is_dir() or (path / "JANISE_NOTISE.md").exists()


# ---- one attempt ------------------------------------------------------------

def campaign_argv(spec, case, plan_sha, owner, out):
    root = logical(spec["root"])
    py = spec["python"]
    receipt = spec["receipt"]
    argv = ["sh", "-c",
            'cd "$1" && shift && PYTHONPATH="$PWD:$PWD/benchmarks" PYTHONDONTWRITEBYTECODE=1 '
            'OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 exec "$@"', "-", spec["harness"],
            py, "scripts/core_parallel_campaign.py",
            "--runner", root + "/runner.py", "--runner-sha256", sha_logical(spec, "runner.py"),
            "--image", spec["image"], "--commit", spec["commit"],
            "--receipt", receipt, "--receipt-sha256", sha_of(real_of_logical(spec, receipt)),
            "--python", py, "--slots", "1", "--cases", case, "--owner", owner,
            "--out", out, "--priority", "1", "--armed"]
    if spec.get("retained_image"):
        argv.append("--retained-image")
    if plan_sha:
        # The candidate on a replacement (calibration) input, published as an
        # input variant of its parent alias. (--register-calibration-version is
        # for frozen original rivals only.)
        argv += ["--calibration-plan", spec["plans"][plan_sha],
                 "--calibration-plan-sha256", plan_sha]
    if not spec.get("retained_image"):
        # A retained image is registered by --retained-image itself.
        argv.append("--register-core-version")
    return argv


def sha_of(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def real_of_logical(spec, path):
    if not path.startswith("/workspace/"):
        raise ValueError("logical path expected: %s" % path)
    return real(spec, path[len("/workspace/"):])


def sha_logical(spec, rel):
    return sha_of(real(spec, spec["root"]) / rel)


def classify(out_real, case, log_text, plan_sha):
    if "controller_terminal" in log_text:
        return "terminal"
    if not (out_real / case / "result" / case / "timing.json").exists():
        return "not_launched"
    controller = out_real / case / "controller.log"
    deferred = controller.exists() and "CORE_ADMISSION_DEFERRED" in controller.read_text(errors="replace")
    if not log_text.strip() or deferred or "not_launched_after_infrastructure_error" in log_text:
        return "deferred"
    return "stopped"


def published(spec, out):
    """What the collector would publish from a terminal attempt (as pubcheck.py did)."""
    code = ("import json,sys\nfrom pathlib import Path\n"
            "from benchmarks.assembler_bench import version_publication as v\n"
            "spec=json.loads((Path(sys.argv[1])/'version-source.json').read_text())\n"
            "rows=[(c['canonical_alias'],c['outcome']) for x in v.core_campaign_versions({'preferred':False},spec) for c in x['cases']]\n"
            "print('PUBLISHED' if rows else 'NOTHING', rows)\n")
    r = ns(spec, ["sh", "-c", 'cd "$1" && shift && PYTHONPATH="$PWD:$PWD/benchmarks" exec "$@"', "-",
                  spec["harness"], spec["python"], "-c", code, out], capture_output=True, text=True)
    last = (r.stdout.strip().splitlines() or [""])[-1]
    if r.returncode != 0:
        return "error", (r.stderr or r.stdout).strip()[-300:]
    return ("published" if last.startswith("PUBLISHED") else "nothing"), last[:300]


def attempt(spec, lane, case, plan_sha, n):
    rel = "%s/%s/%s-try%d" % (spec["root"], lane, case, n)
    out_real, out_fast = real(spec, rel), fast(spec, rel)
    owner = "durable-%s-%s-%s-t%d" % (spec["name"], lane, case, n)
    out_real.mkdir(parents=True)
    wait_for_space(spec, spec["storage_root"], spec.get("min_free_gb", 5), "a measurement")
    on_fast = ensure_store(spec) and fast_room_gb(spec, spec.get("attempt_gb", 1)) >= 0
    # The harness makes its own output folder and refuses an existing one,
    # while the attempt folder must exist to be mounted from the fast disk;
    # so the harness writes into "run" inside the attempt folder.
    argv = campaign_argv(spec, case, plan_sha, owner, logical(rel) + "/run")
    if on_fast:
        if out_fast.exists():
            set_aside_or_remove(spec, out_fast)
        out_fast.mkdir(parents=True)
    log(spec, "%s %s try%d measures on the %s disk" % (lane, case, n, "fast" if on_fast else "storage"))
    with open(str(out_real) + ".log", "w") as f:
        r = ns(spec, argv, fast_paths=(spec["store"], rel) if on_fast else (),
               stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    if on_fast:
        if taken(out_fast) or not store_ready(spec):
            raise RuntimeError("the janitor moved a fast copy during the run")
        # Keep the attempt on the storage root before anything else looks at it.
        copy = subprocess.run(["podman", "unshare", "cp", "-a", str(out_fast) + "/.", str(out_real) + "/"],
                              capture_output=True, text=True)
        if copy.returncode != 0:
            raise RuntimeError("could not keep %s: %s" % (rel, copy.stderr[-300:]))
        ns_rm(spec, out_fast)
    text = Path(str(out_real) + ".log").read_text(errors="replace")
    return classify(out_real / "run", case, text, plan_sha), r.returncode, logical(rel) + "/run"


# ---- lanes ------------------------------------------------------------------

def rows(spec, lane):
    for line in (real(spec, spec["root"]) / spec["lanes"][lane]).read_text().splitlines():
        if line.strip():
            parts = line.split("\t")
            yield parts[0], (parts[1] if len(parts) > 1 else None)


def done_elsewhere(spec):
    path = real(spec, spec["root"]) / "done.tsv"
    if not path.exists():
        return set()
    return {tuple(l.split("\t")[:2]) for l in path.read_text().splitlines() if l.strip()}


def run_lane(spec, lane, skip):
    base = real(spec, spec["root"]) / lane
    base.mkdir(parents=True, exist_ok=True)
    for case, plan_sha in rows(spec, lane):
        marker = base / (case + ".done")
        if marker.exists() or (lane, case) in skip:
            continue
        if (base / (case + ".review")).exists():
            continue
        if plan_sha and plan_sha not in spec.get("plans", {}):
            log(spec, "%s %s: unknown calibration plan %s" % (lane, case, plan_sha))
            (base / (case + ".review")).write_text("unknown calibration plan\n")
            continue
        n, tries = 0, 0
        while tries < MAX_TRIES:
            if stop_requested(spec):
                log(spec, "lane %s stops: STOP file" % lane)
                return
            n += 1
            if (base / ("%s-try%d" % (case, n))).exists():
                continue
            tries += 1
            try:
                state, rc, out = attempt(spec, lane, case, plan_sha, n)
            except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
                log(spec, "%s %s try%d harness fault: %s" % (lane, case, n, exc))
                time.sleep(WAIT)
                continue
            if state == "terminal":
                if plan_sha:
                    marker.write_text(out + "\n")
                    log(spec, "%s %s done try%d" % (lane, case, n))
                    break
                kind, detail = published(spec, out)
                if kind == "published":
                    marker.write_text(out + "\n")
                    log(spec, "%s %s done try%d: %s" % (lane, case, n, detail))
                    break
                if kind == "nothing":  # a guard teardown: an infrastructure interruption
                    log(spec, "%s %s interrupted try%d, retrying" % (lane, case, n))
                    time.sleep(WAIT)
                    continue
                (base / (case + ".review")).write_text(detail + "\n")
                log(spec, "%s %s publication check failed try%d, needs review: %s" % (lane, case, n, detail))
                break
            if state in ("not_launched", "deferred"):
                # Waiting for capacity or a ready watchdog is not an attempt:
                # a busy pool must never make a lane give up on a row.
                tries -= 1
                log(spec, "%s %s %s try%d, waiting" % (lane, case, state.replace("_", " "), n))
                time.sleep(WAIT)
                continue
            (base / (case + ".review")).write_text("stopped; see %s.log\n" % out)
            log(spec, "%s %s stopped try%d (rc %s), needs review" % (lane, case, n, rc))
            break
        else:
            log(spec, "%s %s gave up after %d tries" % (lane, case, MAX_TRIES))
    log(spec, "lane %s finished" % lane)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__.split("\n\n")[0], file=sys.stderr)
        return 2
    spec = json.loads(Path(argv[0]).read_text())
    for key in ("name", "root", "commit", "image", "receipt", "harness", "python", "lanes",
                "store", "host_root", "storage_root"):
        if key not in spec:
            raise SystemExit("spec lacks %s" % key)
    if Path(spec["host_root"]).resolve() == Path(spec["storage_root"]).resolve():
        raise SystemExit("the fast disk and the storage root must differ")
    real(spec, spec["root"]).mkdir(parents=True, exist_ok=True)
    runner = real(spec, spec["root"]) / "runner.py"
    if not runner.exists():
        runner.write_text("from benchmarks.expanded.p1_bounded_pilot_runner import main\n"
                          "raise SystemExit(main())\n")
    skip = done_elsewhere(spec)
    log(spec, "campaign %s starts: %d lanes, %d rows done elsewhere" % (spec["name"], len(spec["lanes"]), len(skip)))
    threads = [threading.Thread(target=run_lane, args=(spec, lane, skip), name=lane, daemon=True)
               for lane in spec["lanes"]]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    log(spec, "campaign %s: all lanes finished" % spec["name"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
