"""Run a measured Ivanka campaign so that it survives restarts and disk pressure.

A campaign runs every row of its lane lists once on one already-built image
through ``scripts/core_parallel_campaign.py``, exactly as the earlier lane
scripts did, with these differences:

* Every path it keeps is under the configured storage root, shown at
  /workspace by ``storage_ns.sh``; nothing it keeps sits on the host's
  /workspace, so the disk janitor cannot erase it.
* Podman never runs on the storage root's disk.  The image store sits in
  ``store_source`` on the fast disk and is shown at /workspace/<store> to
  every service by an ``rw=`` line in storage.conf (see "the image store on
  the fast disk" below); without it, or when the watchdog sees another store,
  rows wait.  A store rebuilt from the storage root's copy (exact layer
  bytes) is cheap to lose, and the attempt is retried on the same terms
  (intent 025: a harness fault, not a measurement).  A store kept because it
  already holds a freshly built candidate is registered as the only copy.
* An attempt's own folder is on the fast disk when there is room above the
  reserve (``fast_reserve_gb``, else the janitor's limit) for every lane's
  attempt at once; it is registered with Janise while the run lasts, and is
  copied to the storage root under a temporary name, checked and renamed into
  place before anything reads it; otherwise it is on the storage root.  The
  storage root is a USB hard disk: four lanes running MiCall there at once
  kept it busy all the time and pushed runs to the wall-time limit
  (December 31, 2026), so runs work on the fast disk whenever it has room.
* Low space never stops it: when the storage root is short, it waits.  A
  restart resumes from the folders on the storage root: a row with a
  ``.done`` marker is never run again.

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
   "store_source": "/home/me/.local/share/ivanka-podman-fast/ivanka-exploratory-podman-20261121",
   "missing_layer_files": "/mnt/slow-drive/workspace/ivanka-durable-state/missing-layer-files",
   "host_root": "/workspace", "storage_root": "/mnt/slow-drive/workspace",
   "min_free_gb": 5}

Images come from GitHub Packages (benchmarks/durable/images.py): an empty or
moved fast-disk store is filled by pulling each image and checking its ID, on
every host.  A kept store whose image is not published yet (a fresh candidate)
is published from the store first (benchmarks/durable/publish_images.py, with
``missing_layer_files``).  ``physical_cohort`` (optional, ``{"path": logical path, "sha256": ...}``) runs
the hidden physical samples of docs/bench/blind-test.md: a spec in the open
physical spec's format whose cases are ``physical-canary-B###``, kept only on
the host that holds the reads.  ``rival`` (optional, a frozen rival's tool
name) runs that rival's image on those cases instead of a candidate; then
``receipt`` is the rival's attestation and ``commit`` its source.

``watchdog_service`` (optional) is the watchdog's s6 service folder; when the
janitor moves the fast-disk store and the campaign builds it again, the
campaign restarts that service while no run holds a reservation, so the
watchdog sees the new store.  ``store_images`` (optional) are more images the runs inspect in the store,
such as the frozen parent image whose layers the candidate extends; the store
holds the campaign's image and these.  ``missing_layer_files`` (optional, a host path) holds
recovered copies of files gone from a layer's folder, by path inside the layer;
publishing a kept store's image takes a missing file from there only when it
matches its tar-split record, and every layer must hash to its digest.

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
TURN_POLL = 10          # seconds between cheap checks while a lane waits its turn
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


# ---- the image store on the fast disk --------------------------------------
#
# Podman never runs on the storage root's disk: the storage root (a USB hard
# disk on marceline-dev) holds benchmark data only. The campaign's image store
# lives in ``store_source``, a real directory on the fast disk outside
# /workspace, and ``storage_ns.sh`` shows it at /workspace/<store> to every
# service through an ``rw=<store>:<store_source>`` line in storage.conf, so the
# controller, the watchdog and the collector all see one store at the logical
# path their records pin. It holds just the campaign's images. When it already
# holds them all (a guarded COPY build writes the candidate straight into it),
# it is kept as it is; otherwise it is rebuilt from the copy on the storage
# root with the exact layer bytes (each layer must hash to its digest), so
# image and layer identities are the same. The runner checks the image's id,
# labels and layers again before every attempt.

STORE_LOCK = threading.Lock()
# A failed rebuild is not repeated before this many seconds.
STORE_RETRY_SECONDS = 1800
STORE_FAILED = {}

def fast_room_gb(spec, need_gb):
    """Space left on the fast disk above the reserve after using need_gb.

    The reserve is ``fast_reserve_gb`` when the spec gives it (never under the
    benchmarks' own ``min_free_gb``), else the janitor's limit
    (``janitor_limit_gb``, 70 GB). A live attempt folder is registered with
    Janise, so a reserve under the janitor's limit does not leave it to be moved."""
    reserve = spec.get("fast_reserve_gb")
    if reserve is None:
        reserve = spec.get("janitor_limit_gb", 70)
    reserve = max(reserve, spec.get("min_free_gb", 5))
    return free_gb(spec["host_root"]) - need_gb - reserve


def store_conf_path():
    return Path(os.environ.get("IVANKA_STORAGE_CONF")
                or Path.home() / ".config" / "ivanka" / "storage.conf")


def store_source(spec):
    if "store_source" not in spec:
        raise SystemExit("spec lacks store_source: podman never runs on the storage root's disk")
    return Path(spec["store_source"])


def store_refusal(spec):
    """Why the fast-disk store cannot be used, or None when it can."""
    src = store_source(spec)
    if not src.is_absolute() or src.resolve() != src or not src.is_dir():
        return "store_source %s is not a real directory" % src
    if os.stat(src).st_dev == os.stat(spec["storage_root"]).st_dev and not spec.get("one_disk"):
        # ``one_disk``: a host with a single disk (benchmarks/durable/host.py).
        return "store_source %s is on the storage root's disk" % src
    line = "rw=%s:%s" % (spec["store"], src)
    try:
        lines = store_conf_path().read_text().splitlines()
    except OSError:
        lines = []
    if line not in lines:
        return "%s does not show %s at /workspace/%s (needs the line %s)" % (
            store_conf_path(), src, spec["store"], line)
    return None


def store_images(spec):
    """The images the fast-disk store must hold: the campaign's image first."""
    images = [spec["image"]]
    for image in spec.get("store_images", []):
        if image not in images:
            images.append(image)
    return images


def store_ready(spec):
    if store_refusal(spec) is not None:
        return False
    try:
        mark = json.loads((store_source(spec) / FAST_MARK).read_text())
    except (OSError, ValueError):
        return False
    held = mark.get("images") or [mark.get("image")]
    return all(image in held for image in store_images(spec))


def lease_root_rel(spec):
    return str(Path(spec.get("store_conf", "ivanka-exploratory-ten-20261121/storage.conf")).parent)


STALE_STORE = "sees another image store"
# The watchdog is restarted at most once in this many seconds.
WATCHDOG_RESTART_SECONDS = 600
WATCHDOG_RESTARTED = [0.0]


def watchdog_refusal(spec):
    """None when the running watchdog sees this same fast-disk store."""
    try:
        alive = json.loads((real(spec, lease_root_rel(spec)) / ".watchdog-alive.json").read_text())
    except (OSError, ValueError):
        return None  # no live watchdog: the runner's own preflight refuses
    pid = alive.get("pid")
    if type(pid) is not int or pid <= 0:
        return None
    try:
        seen = os.stat("/proc/%d/root/workspace/%s/store" % (pid, spec["store"]))
        ours = os.stat(store_source(spec) / "store")
    except OSError as exc:
        return "cannot compare the watchdog's image store with ours: %s" % exc
    if (seen.st_dev, seen.st_ino) != (ours.st_dev, ours.st_ino):
        return "the watchdog (pid %d) %s" % (pid, STALE_STORE)
    return None


def live_claims(spec):
    """Run reservations in the lease root (dead runs' ones are swept before each run)."""
    folder = real(spec, lease_root_rel(spec)) / "state" / "parallel-claims"
    try:
        return sorted(entry.name for entry in folder.iterdir())
    except OSError:
        return []


# The dead-claim sweep below runs at most once in this many seconds.
DEAD_CLAIM_SWEEP_SECONDS = 300
DEAD_CLAIM_SWEPT = [0.0]
SWEEP_CODE = ("import sys\nsys.path.insert(0, 'scripts')\n"
              "import core_parallel_campaign as c\n"
              "c.recover_dead_claims(sys.argv[1], sys.stdout)\n")


def sweep_dead_claims(spec):
    """Run the runner's own dead-claim sweep while the watchdog refuses.

    When the host or its container restarts during a campaign, the runs it
    killed leave their reservations behind. The watchdog then keeps failing
    closed on those leases and never advertises readiness, so no attempt is
    launched, and the sweep that each launched runner does before its
    preflight never runs either. The campaign therefore runs that same
    reviewed sweep (scripts/core_parallel_campaign.recover_dead_claims, which
    retires only claims whose controller is proven gone and leaves anything
    ambiguous in place) itself, at most once every few minutes, and only
    while reservations exist. True when the sweep ran.
    """
    with STORE_LOCK:
        if not live_claims(spec):
            return False
        if time.time() - DEAD_CLAIM_SWEPT[0] < spec.get(
                "dead_claim_sweep_seconds", DEAD_CLAIM_SWEEP_SECONDS):
            return False
        DEAD_CLAIM_SWEPT[0] = time.time()
    r = ns(spec, ["sh", "-c", 'cd "$1" && shift && PYTHONDONTWRITEBYTECODE=1 '
                  'PYTHONPATH="$PWD:$PWD/benchmarks" exec "$@"', "-",
                  spec["harness"], spec["python"], "-c", SWEEP_CODE, logical(lease_root_rel(spec))],
           capture_output=True, text=True)
    text = (r.stdout or "") + (r.stderr or "")
    log(spec, "swept dead run reservations while the watchdog refuses: %s"
        % ((text.strip()[-400:] or "nothing to retire") if r.returncode == 0
           else "sweep failed: %s" % text.strip()[-300:]))
    return r.returncode == 0


def restart_stale_watchdog(spec):
    """Restart the watchdog when it still sees a store the janitor moved away.

    The janitor may move the fast-disk store to its bin; the campaign then
    builds it again, but the running watchdog keeps showing the moved folder
    and would refuse every run. It is restarted only when no run holds a
    reservation, so no measurement loses its watchdog.  True when restarted.
    """
    service = spec.get("watchdog_service")
    if not service:
        return False
    with STORE_LOCK:
        if time.time() - WATCHDOG_RESTARTED[0] < spec.get(
                "watchdog_restart_seconds", WATCHDOG_RESTART_SECONDS):
            return False
        claims = live_claims(spec)
        if claims:
            log(spec, "the watchdog sees a moved image store; restarting it once %d "
                "run reservations end" % len(claims))
            return False
        WATCHDOG_RESTARTED[0] = time.time()
        r = subprocess.run([spec.get("s6_svc", "/package/admin/s6/command/s6-svc"), "-r", service],
                           capture_output=True, text=True)
        log(spec, "restarted the watchdog %s so it sees the rebuilt image store: %s"
            % (service, "ok" if r.returncode == 0 else (r.stderr or r.stdout).strip()[-200:]))
        return r.returncode == 0


# Seconds to rebuild a kept store, for Janise: a guarded COPY build plus a load.
STORE_REBUILD_ESTIMATE = 1800


def store_holds(spec, images):
    """True when the fast-disk store holds every image, False when podman says
    one is missing, None when the check itself did not give an answer."""
    probe = ('export CONTAINERS_STORAGE_CONF="$1"; '
             'for image in $(echo "$2" | tr , " "); do '
             'podman image exists "$image"; rc=$?; '
             '[ $rc -eq 0 ] || { echo "missing $image $rc"; exit $rc; }; done; echo held')
    r = ns(spec, ["sh", "-c", probe, "-",
                  logical(spec.get("store_conf", "ivanka-exploratory-ten-20261121/storage.conf")),
                  ",".join(images)], capture_output=True, text=True)
    last = (r.stdout.strip().splitlines() or [""])[-1]
    if r.returncode == 0 and last == "held":
        return True
    # podman image exists: 1 means no such image; anything else is an error.
    if r.returncode == 1 and last.startswith("missing ") and last.endswith(" 1"):
        return False
    return None


def publish_kept(spec, store, images):
    """Publish a kept store's images that GitHub Packages lacks (a fresh candidate).

    Then a later rebuild, on this host or another, pulls it like every other
    image. A failure is logged and the measurement goes on from the kept store.
    """
    from benchmarks.durable import images as published_images
    try:
        absent = [image for image in images if not published_images.published(image)]
    except OSError as error:
        log(spec, "GitHub Packages check failed: %s" % error)
        return
    if not absent:
        return
    log(spec, "publishing %s to GitHub Packages" % ", ".join(i[:12] for i in absent))
    argv = [sys.executable, "-m", "benchmarks.durable.publish_images", str(store), *absent]
    if spec.get("missing_layer_files"):
        argv += ["--missing-files", spec["missing_layer_files"]]
    env = dict(os.environ, PYTHONPATH="%s:%s/benchmarks" % (HERE.parents[1], HERE.parents[1]))
    r = subprocess.run(argv, cwd=str(HERE.parents[1]), env=env, capture_output=True, text=True)
    log(spec, "publishing %s: %s" % (", ".join(i[:12] for i in absent),
                                     "done" if r.returncode == 0
                                     else "FAILED " + (r.stderr or r.stdout).strip()[-300:]))


def ensure_store(spec):
    """Make the fast-disk store hold the campaign's image; True when it is ready."""
    with STORE_LOCK:
        if store_ready(spec):
            return True
        reason = store_refusal(spec)
        if reason is not None:
            log(spec, "image store not usable: %s" % reason)
            return False
        images = store_images(spec)
        failed = STORE_FAILED.get(tuple(images))
        if failed is not None and time.time() - failed < spec.get("store_retry_seconds", STORE_RETRY_SECONDS):
            return False
        src = store_source(spec)
        # A guarded COPY build writes the candidate straight into this store
        # (the shared PX boundary's graphroot is shown from here), and the
        # storage root's copy never holds it. So a store that already holds
        # every image is kept as it is, never emptied and made again.
        if (src / "store").is_dir():
            held = store_holds(spec, images)
            if held is None:
                # Never empty a store on a check that gave no answer: it may
                # hold the only copy of a freshly built candidate.
                log(spec, "fast-disk store check gave no answer; store left as it is")
                STORE_FAILED[tuple(images)] = time.time()
                return False
            if held:
                (src / FAST_MARK).write_text(json.dumps({"images": images, "kept_utc": time.time()}) + "\n")
                register_fast(spec, src, STORE_REBUILD_ESTIMATE,
                              "a guarded COPY build of %s" % spec["commit"], unique=images[0])
                log(spec, "fast-disk store already holds %s; kept" % ", ".join(i[:12] for i in images))
                publish_kept(spec, src / "store", images)
                return True
        # The mark goes first: an emptied or half-loaded store must never
        # claim the images it held before.
        (src / FAST_MARK).unlink(missing_ok=True)
        for name in ("store", "run"):
            if (src / name).exists():
                subprocess.run(["podman", "unshare", "rm", "-rf", "--one-file-system", str(src / name)],
                               check=True)
            (src / name).mkdir()
        start = time.time()
        log(spec, "loading images %s into the fast-disk store %s"
            % (", ".join(image[:12] for image in images), src))
        conf = logical(spec.get("store_conf", "ivanka-exploratory-ten-20261121/storage.conf"))
        # Every host takes every image from the one public repository and
        # checks its ID (benchmarks/durable/images.py).
        from benchmarks.durable import images as published_images
        absent = [image for image in images if not published_images.published(image)]
        if absent:
            log(spec, "fast-disk store not made: %s not on GitHub Packages yet (publish with "
                "benchmarks/durable/publish_images.py)" % ", ".join(i[:12] for i in absent))
            STORE_FAILED[tuple(images)] = time.time()
            return False
        load = ('export CONTAINERS_STORAGE_CONF="$1"; shift; ids=$1; shift; '
                'for ref in "$@"; do podman pull -q "$ref" >/dev/null || exit 1; done; '
                'for image in $(echo "$ids" | tr , " "); do '
                'podman image inspect --format "{{.Id}}" "$image" || exit 1; done')
        argv = ["sh", "-c", load, "-", conf, ",".join(images),
                *[published_images.reference(image) for image in images]]
        r = ns(spec, argv, capture_output=True, text=True)
        held = [line.removeprefix("sha256:") for line in r.stdout.strip().splitlines()[-len(images):]]
        if r.returncode != 0 or held != images:
            log(spec, "fast-disk store not made: %s" % (r.stderr or r.stdout).strip()[-300:])
            STORE_FAILED[tuple(images)] = time.time()
            return False
        (src / FAST_MARK).write_text(json.dumps({"images": images, "copied_utc": time.time()}) + "\n")
        register_fast(spec, src, time.time() - start, "the images %s on the storage root" % ", ".join(images))
        log(spec, "fast-disk store ready in %.0f s" % (time.time() - start))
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


def janise_register(path, module):
    """Register with Janise where the host has it; None on a host without Janise."""
    import shutil
    if shutil.which("janise") is None:
        return None
    return subprocess.run(["janise", "register", "--path", str(path), "--valuation", str(module)],
                          capture_output=True, text=True)


def register_fast(spec, path, seconds, what, unique=None):
    """Tell Janise what losing the fast copy costs, with its honest rebuild time.

    A store made from the storage root's copy is cheap to lose (NONE). A kept
    store whose image ``unique`` exists nowhere else is not: losing it means a
    guarded rebuild by hand, so it is registered MAJOR and says so."""
    import hashlib
    from benchmarks.durable.wasm import valuation_module
    recovery = int(seconds * 2 + 600)
    if unique:
        tier = "MAJOR"
        text = ("Fast-disk image store for the Ivanka measurement campaign %s. It holds the only "
                "copy of the candidate image %s, made by %s; the storage root's copy lacks it. "
                "If it is moved, the campaign cannot copy it back: an operator must run the guarded "
                "COPY build again (about %d s) before the measurements go on."
                % (spec["name"], unique, what, recovery))
    else:
        tier = "NONE"
        text = ("Fast-disk copy for the Ivanka measurement campaign %s, made by "
                "benchmarks/durable/campaign.py from %s. Nothing here is unique: if it is moved, the "
                "campaign copies it again within about %d s and retries the interrupted measurement."
                % (spec["name"], what, recovery))
    state = real(spec, "ivanka-durable-state/valuations")
    state.mkdir(parents=True, exist_ok=True)
    module = state / (hashlib.sha256(str(path).encode()).hexdigest()[:16] + ".wasm")
    module.write_bytes(valuation_module(tier, recovery, text))
    r = janise_register(path, module)
    if r is None:
        return
    log(spec, "janise register %s: %s" % (path, "ok" if r.returncode == 0
                                          else "FAILED " + (r.stdout + r.stderr).strip()[-200:]))


def taken(path):
    """Whether the janitor moved this fast copy away during the run."""
    path = Path(path)
    return not path.is_dir() or (path / "JANISE_NOTISE.md").exists()


def sizes(root):
    """Every entry under ``root`` (relative path, type, size of a regular file).

    Listed inside ``podman unshare``, since a run's files may belong to sub-uids."""
    r = subprocess.run(["podman", "unshare", "find", str(root), "-mindepth", "1",
                        "-printf", "%P\t%y\t%s\n"], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("could not list %s: %s" % (root, r.stderr[-300:]))
    rows = [line.split("\t") for line in r.stdout.splitlines()]
    return sorted((name, kind, size if kind == "f" else "") for name, kind, size in rows)


def keep(spec, out_fast, out_real, rel):
    """Copy a finished attempt from the fast disk to the storage root.

    The copy goes to a temporary name beside the attempt folder, is checked
    file by file against the fast copy, and only then is each entry renamed
    into the attempt folder, ``run`` last; so a crash never leaves a ``run``
    folder that looks complete. A partial copy on restart is set aside by the
    next try, which runs afresh (intent 025 rule 3).
    """
    incoming = Path(str(out_real) + ".incoming")
    if incoming.exists():
        ns_rm_storage(incoming)
    incoming.mkdir()
    copy = subprocess.run(["podman", "unshare", "cp", "-a", str(out_fast) + "/.", str(incoming) + "/"],
                          capture_output=True, text=True)
    if copy.returncode != 0:
        raise RuntimeError("could not keep %s: %s" % (rel, copy.stderr[-300:]))
    if sizes(incoming) != sizes(out_fast):
        raise RuntimeError("the copy of %s on the storage root differs from the fast copy" % rel)
    names = sorted((p.name for p in incoming.iterdir()), key=lambda n: (n == "run", n))
    # Renamed inside ``podman unshare``: a folder owned by a sub-uid can only
    # be moved to another parent by its owner.
    move = subprocess.run(["podman", "unshare", "sh", "-c",
                           'from="$1"; to="$2"; shift 2; for n; do mv -T "$from/$n" "$to/$n" || exit 1; done',
                           "-", str(incoming), str(out_real), *names], capture_output=True, text=True)
    if move.returncode != 0:
        raise RuntimeError("could not move %s into place: %s" % (rel, move.stderr[-300:]))
    incoming.rmdir()


def clear_earlier_tries(spec, lane, case, n):
    """Remove what earlier tries of this row left behind: their fast folders
    and unfinished copies. A lane runs one try at a time, so none is live."""
    for k in range(1, n):
        rel = "%s/%s/%s-try%d" % (spec["root"], lane, case, k)
        leftover = fast(spec, rel)
        if leftover.exists():
            set_aside_or_remove(spec, leftover)
        incoming = Path(str(real(spec, rel)) + ".incoming")
        if incoming.exists():
            ns_rm_storage(incoming)


def ns_rm_storage(path):
    """Remove one of this tool's own unfinished copies on the storage root."""
    if not str(path).endswith(".incoming"):
        raise ValueError("refusing to remove %s" % path)
    subprocess.run(["podman", "unshare", "rm", "-rf", "--one-file-system", str(path)], check=True)


# Seconds a live attempt may run (the contract's wall-time limit) plus its teardown.
ATTEMPT_SECONDS = 2400 + 300


def register_live(spec, path, case):
    """Register a live attempt folder on the fast disk with Janise while it runs."""
    import hashlib
    from benchmarks.durable.wasm import valuation_module
    text = ("Live working folder of one measurement (%s) of the Ivanka campaign %s, made by "
            "benchmarks/durable/campaign.py. When the run ends the campaign copies it to the "
            "storage root and removes it. If it is moved during the run, that measurement counts "
            "for nothing and runs again (intent 025 rule 3), losing up to %d s of machine time."
            % (case, spec["name"], ATTEMPT_SECONDS))
    state = real(spec, "ivanka-durable-state/valuations")
    state.mkdir(parents=True, exist_ok=True)
    module = state / (hashlib.sha256(str(path).encode()).hexdigest()[:16] + ".wasm")
    module.write_bytes(valuation_module("NONE", ATTEMPT_SECONDS, text))
    r = janise_register(path, module)
    if r is None:
        return
    log(spec, "janise register %s: %s" % (path, "ok" if r.returncode == 0
                                          else "FAILED " + (r.stdout + r.stderr).strip()[-200:]))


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
    cohort = spec.get("physical_cohort")
    if cohort is not None:
        # Hidden physical samples: the same run, on the host that holds them.
        argv += ["--physical-cohort", cohort["path"],
                 "--physical-cohort-sha256", cohort["sha256"]]
    if spec.get("rival"):
        # A frozen rival image on the hidden cohort; --receipt is its attestation.
        argv += ["--calibration-rival", spec["rival"]]
        return argv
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


# version_publication.INFRASTRUCTURE_INTERRUPTIONS: guard teardowns the host's
# own safety system caused. The candidate neither exited nor hit a limit.
INTERRUPTIONS = frozenset({"watchdog_failed", "watchdog_unavailable", "global_stop",
                           "binding_unavailable", "identity_lost", "heartbeat_stale"})


def interrupted(spec, out, case):
    """Whether a calibration row's terminal attempt was a host interruption.

    Ordinary rows learn this from the collector (it publishes nothing for
    one); a calibration row's sealed terminal evidence says it directly: a
    guard teardown, or a container killed from outside with no out-of-memory
    kill in its own kernel accounting. Intent 025 reruns such an attempt on
    the same terms.
    """
    try:
        path = real_of_logical(spec, out) / case / "result" / case / "terminal_evidence.json"
        sealed = json.loads(path.read_text())
        candidate, guard = sealed.get("candidate") or {}, sealed.get("guard") or {}
    except (OSError, ValueError, AttributeError):
        return False
    from benchmarks.harness_fault import external_kill
    return ((candidate.get("error") in INTERRUPTIONS and candidate.get("exit_code") is None)
            or external_kill(candidate, guard))


def published(spec, out):
    """What the collector would publish from a terminal attempt (as pubcheck.py did)."""
    code = ("import json,sys\nfrom pathlib import Path\n"
            "from benchmarks.assembler_bench import version_publication as v\n"
            "spec=json.loads((Path(sys.argv[1])/'version-source.json').read_text())\n"
            "read=v.hidden_campaign_versions if spec.get('schema')==v.HIDDEN_CAMPAIGN else v.core_campaign_versions\n"
            "rows=[(c['canonical_alias'],c['outcome']) for x in read({'preferred':False},spec) for c in x['cases']]\n"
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
    if not ensure_store(spec):
        log(spec, "%s %s try%d waits: podman never runs on the storage root's disk, "
            "and the fast-disk store is not ready" % (lane, case, n))
        return "not_launched", None, ""
    reason = watchdog_refusal(spec)
    if reason is not None:
        log(spec, "%s %s try%d waits: %s" % (lane, case, n, reason))
        if STALE_STORE in reason:
            restart_stale_watchdog(spec)
        else:
            sweep_dead_claims(spec)
        return "not_launched", None, ""
    out_real.mkdir(parents=True)
    clear_earlier_tries(spec, lane, case, n)
    wait_for_space(spec, spec["storage_root"], spec.get("min_free_gb", 5), "a measurement")
    # Every lane may hold an attempt on the fast disk at once.
    on_fast = fast_room_gb(spec, spec.get("attempt_gb", 1) * len(spec["lanes"])) >= 0
    # The harness makes its own output folder and refuses an existing one,
    # while the attempt folder must exist to be mounted from the fast disk;
    # so the harness writes into "run" inside the attempt folder.
    argv = campaign_argv(spec, case, plan_sha, owner, logical(rel) + "/run")
    if on_fast:
        if out_fast.exists():
            set_aside_or_remove(spec, out_fast)
        out_fast.mkdir(parents=True)
        register_live(spec, out_fast, case)
    log(spec, "%s %s try%d measures with the fast-disk image store; its folder is on the %s disk"
        % (lane, case, n, "fast" if on_fast else "storage"))
    with open(str(out_real) + ".log", "w") as f:
        r = ns(spec, argv, fast_paths=(rel,) if on_fast else (),
               stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    if on_fast:
        if taken(out_fast):
            raise RuntimeError("the janitor moved a fast copy during the run")
        keep(spec, out_fast, out_real, rel)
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


GRANT_BOUND = 5  # intent 025 rule 5: at most five grants per arm


def harness_fault(base, case, n):
    """Record a launched grant that ended in a harness fault; True at the bound.

    The record (one try number per line) outlives restarts. At the fifth the
    row stops for review as infrastructure_unavailable: no later grant may
    count in its place.
    """
    record = base / (case + ".faults")
    with record.open("a") as handle:
        handle.write("%d\n" % n)
    faults = len(set(record.read_text().split()))
    if faults < GRANT_BOUND:
        return False
    (base / (case + ".review")).write_text(
        "infrastructure_unavailable: %d grants ended in harness faults (intent 025 rule 5)\n"
        % faults)
    return True


class Turns:
    """Lanes of one campaign take freed capacity in the order they began to wait.

    A lane whose row was refused for capacity waits in line. A lane that just
    finished a row joins the back of that line instead of taking the slot its
    own row freed, so no lane starves while the others keep every slot busy.
    The order is a counter, not a clock, so two lanes never tie.
    """

    def __init__(self):
        self.lock = threading.Lock()
        self.since = {}
        self.running = set()
        self.count = 0

    def _join(self, lane):
        if lane not in self.since:
            self.count += 1
            self.since[lane] = self.count

    def first(self, lane):
        """True when `lane` may try now; otherwise it is placed in line."""
        with self.lock:
            if lane not in self.since and not self.since:
                return True
            self._join(lane)
            # A lane that is running an attempt keeps its place but blocks nobody:
            # its attempt may take the whole row, and capacity may be free meanwhile.
            ready = [other for other in self.since if other not in self.running]
            return min(ready, key=self.since.get) == lane

    def begin(self, lane):
        with self.lock:
            self.running.add(lane)

    def end(self, lane):
        with self.lock:
            self.running.discard(lane)

    def wait(self, lane):
        with self.lock:
            self._join(lane)

    def leave(self, lane):
        with self.lock:
            self.since.pop(lane, None)


TURNS = Turns()


def wait_for_slot(spec):
    """After a capacity refusal, retry as soon as a reservation is released.

    Counting the reservation files is cheap and starts nothing, so a freed
    slot is taken within TURN_POLL seconds; the old WAIT stays the longest
    pause, for refusals that no released reservation explains.
    """
    held = len(live_claims(spec))
    waited = 0
    while waited < WAIT and len(live_claims(spec)) >= held:
        time.sleep(TURN_POLL)
        waited += TURN_POLL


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
                TURNS.leave(lane)
                return
            if not TURNS.first(lane):
                time.sleep(TURN_POLL)
                continue
            n += 1
            if (base / ("%s-try%d" % (case, n))).exists():
                continue
            tries += 1
            TURNS.begin(lane)
            try:
                state, rc, out = attempt(spec, lane, case, plan_sha, n)
            except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
                TURNS.end(lane)
                TURNS.leave(lane)
                log(spec, "%s %s try%d harness fault: %s" % (lane, case, n, exc))
                time.sleep(WAIT)
                continue
            TURNS.end(lane)
            if state not in ("not_launched", "deferred"):
                TURNS.leave(lane)
            if state == "terminal":
                if plan_sha and interrupted(spec, out, case):
                    if harness_fault(base, case, n):
                        break
                    log(spec, "%s %s interrupted try%d by the host, retrying" % (lane, case, n))
                    time.sleep(WAIT)
                    continue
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
                    if harness_fault(base, case, n):
                        break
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
                TURNS.wait(lane)
                log(spec, "%s %s %s try%d, waiting" % (lane, case, state.replace("_", " "), n))
                wait_for_slot(spec)
                continue
            (base / (case + ".review")).write_text("stopped; see %s.log\n" % out)
            log(spec, "%s %s stopped try%d (rc %s), needs review" % (lane, case, n, rc))
            break
        else:
            log(spec, "%s %s gave up after %d tries" % (lane, case, MAX_TRIES))
    TURNS.leave(lane)
    log(spec, "lane %s finished" % lane)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__.split("\n\n")[0], file=sys.stderr)
        return 2
    spec = json.loads(Path(argv[0]).read_text())
    for key in ("name", "root", "commit", "image", "receipt", "harness", "python", "lanes",
                "store", "store_source", "host_root", "storage_root"):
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
    if stop_requested(spec):
        # Lanes left between attempts with rows still to run. The keepalive
        # treats "all lanes finished" as done, so a stop must never say it.
        log(spec, "campaign %s: stopped by its STOP file" % spec["name"])
        return 0
    log(spec, "campaign %s: all lanes finished" % spec["name"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
