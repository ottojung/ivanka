"""Set up and run the benchmark on another host: the hidden (blind) samples.

On the host that holds the hidden FASTQ files, from a clone of the ivanka
repository:

    python3 -m benchmarks.durable.host setup /path/to/hidden-samples

That one command checks the host, lays out the same storage root that
marceline-dev shows at /workspace, pulls the same images from GitHub
Packages (benchmarks/durable/images.py), names the samples B001, B002, ...
in a random order known only to this host, writes one campaign per arm (the
Ivanka candidate and the six frozen rivals) and starts the services, exactly
as marceline-dev runs them:

* the independent watchdog (scripts/px_watchdog_s6_service.sh),
* the campaigns (benchmarks/durable/campaign.py, one arm after another),
* the collector (benchmarks.assembler_bench.version_publication collect),
* the publisher (benchmarks.assembler_bench.branch_data publish-hidden),
  which pushes the signed numbers to the public ``benchmark-hidden`` branch.

Nothing else is different from the open benchmark: the same runner, guard,
limits, retries (intent 025) and scoring functions run every arm. Only the
numbers leave the host: B### names, scores, memory, run times and digests
keyed by a secret that stays here (docs/bench/blind-test.md).

Running ``setup`` again is safe: every step that is done is checked and
kept. ``status`` says where the runs stand; ``serve`` is the services'
supervisor, which ``setup`` starts.
"""
import argparse
import errno
import hashlib
import json
import os
import platform
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
NS = HERE / "storage_ns.sh"

# The logical layout, as marceline-dev shows it at /workspace.
PX = "ivanka-exploratory-ten-20261121"
STORE = "ivanka-exploratory-podman-20261121"
STORAGE_CONF = (b'[storage]\ndriver = "overlay"\n'
                b'graphroot = "/workspace/ivanka-exploratory-podman-20261121/store"\n'
                b'runroot = "/workspace/ivanka-exploratory-podman-20261121/run"\n')
STORAGE_CONF_SHA256 = "fdf5ce294ebcd8a950d1ae2016032a2620e9b16cabf33c772dc43ab425ecec21"
# Not "hidden": the assemblers' argv must never carry that word (px_execution.REFERENCE_TOKENS).
HIDDEN = "ivanka-blind"
REGISTRY = "ivanka-hidden-publication-registry"
# Small pinned inputs every run checks, published with the images; each is
# checked again by its own pin where it is read.
INPUTS = {
    "ivanka-synthetic-abundance15-464-20261117/cohort.json":
        "90990f6109553347d37f7754cde63398a4dce57c388f90c2ce4b648530bfdfe4",
    "micall-frozen-seven-20261117/phase-synthetic464/results.jsonl":
        "7e1e81ce253fec2e4052db4843bfc580491c89bbc320a21374058f4297482203",
    "micall-frozen-seven-20261117/minimal-images-attestation-v2.json":
        "7a996476751594d2878e31412c8590d0c27193fd543f2de687b36cda9163a8a5",
    "micall-frozen-seven-20261117/minimal-images.json":
        "9db6e1b569b17aed8b7e96abea495b09374e609478834371e2943b16df36884f",
    "micall-px-skesa-zero-20261123/micall/projects.json":
        "f5a5cfeb99c1b8f5b497cd7f416846b49141640de2a6b4b12293a3307c1790cd",
}
TIMER = "micall-frozen-seven-20261117/ivanka-physical-source/benchmarks/inside_container_timing.py"
ARM_THREADS = 10            # the open benchmark's per-arm CPU profile
ARM_MEMORY = 4_000_000_000  # and its memory cap
OVERHEAD = 7 * 1024 ** 3
GB = 1 << 30
DEFAULT_ROOT = Path.home() / "ivanka-bench"
DEFAULT_FAST = Path.home() / ".local" / "share" / "ivanka-bench-fast"
REMOTE = "git@github.com:ottojung/ivanka.git"
CLONE = "https://github.com/ottojung/ivanka.git"
SIGNING_KEYS = "https://github.com/ottojung.gpg"  # the benchmark-data signer
DEPLOY_KEY_PAGE = "https://github.com/ottojung/ivanka/settings/keys/new"


def say(text=""):
    print(text, flush=True)


class Problem(Exception):
    """Something the host lacks; ``fix`` says what makes it right."""

    def __init__(self, text, fix=None, root=None):
        super().__init__(text)
        self.fix, self.root = fix, root or []


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def run(argv, **kw):
    kw.setdefault("check", True)
    return subprocess.run(argv, **kw)


# ---- the host -----------------------------------------------------------------

def check_platform(uid=None):
    uid = os.geteuid() if uid is None else uid
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise Problem("the benchmark runs only on Linux on x86_64 (the counters and images need it)")
    if uid == 0:
        raise Problem("this is running as root",
                      fix="run it as an ordinary user: the open counters refuse root, as on marceline-dev")
    if (os.cpu_count() or 0) < ARM_THREADS:
        raise Problem("this host has %d CPUs; every arm runs with %d, as on marceline-dev"
                      % (os.cpu_count() or 0, ARM_THREADS))
    for tool in ("podman", "git", "gpg", "ssh-keygen", "unshare", "flock"):
        if shutil.which(tool) is None:
            raise Problem(tool + " is not installed")


def check_podman():
    out = subprocess.run(["podman", "info", "--format", "{{.Host.CgroupsVersion}} {{.Version.Version}}"],
                         capture_output=True, text=True, timeout=300)
    if out.returncode != 0:
        raise Problem("podman does not start: " + (out.stderr.strip().splitlines() or ["?"])[-1],
                      fix="make `podman info` work for this user (subuid/subgid entries, a runtime)")
    cgroups, version = (out.stdout.split() + ["", ""])[:2]
    if cgroups != "v2":
        raise Problem("the host uses cgroup v1",
                      fix="boot with the unified cgroup v2 hierarchy (systemd.unified_cgroup_hierarchy=1)")
    try:
        if tuple(int(x) for x in version.split(".")[:2]) < (4, 4):
            raise Problem("podman %s is too old" % version, fix="install podman 4.4 or newer")
    except ValueError:
        raise Problem("podman gives no version") from None


def check_perf_setting(path="/proc/sys/kernel/perf_event_paranoid"):
    try:
        level = int(Path(path).read_text().strip())
    except (OSError, ValueError):
        raise Problem("this kernel has no perf events") from None
    if level > 0:
        raise Problem("perf_event_paranoid is %d; the instruction counters need 0" % level,
                      fix="allow perf events for ordinary users",
                      root=["sysctl -w kernel.perf_event_paranoid=0",
                            "echo kernel.perf_event_paranoid=0 > /etc/sysctl.d/90-ivanka-bench.conf"])


def check_workspace(uid=None):
    """storage_ns.sh shows the storage root at /workspace: that folder must exist and be ours."""
    uid = os.geteuid() if uid is None else uid
    path = Path("/workspace")
    user = os.environ.get("USER") or str(uid)
    if not path.is_dir():
        raise Problem("/workspace does not exist",
                      fix="the storage root is shown there, in a private namespace; the folder itself "
                          "holds the fast-disk copies of running arms",
                      root=["mkdir -p /workspace", "chown %s /workspace" % user])
    if path.stat().st_uid != uid and not os.access(path, os.W_OK):
        raise Problem("/workspace is not writable by this user",
                      root=["chown %s /workspace" % user])


CGROUP = Path("/sys/fs/cgroup")
CONTROLLERS = ("cpu", "cpuset", "io", "memory", "pids")


def own_cgroup(proc="/proc/self/cgroup"):
    for line in Path(proc).read_text().splitlines():
        if line.startswith("0::"):
            return line[3:]
    raise Problem("no cgroup v2 membership for this process")


def _names(path):
    return {name.lstrip("+") for name in Path(path).read_text().split()}


def _ours(path, uid):
    try:
        return (path.stat().st_uid == uid and os.access(path, os.W_OK)
                and os.access(path / "cgroup.procs", os.W_OK)
                and os.access(path / "cgroup.subtree_control", os.W_OK))
    except OSError:
        return False


def _enable(root):
    want = [c for c in CONTROLLERS if c not in _names(root / "cgroup.subtree_control")]
    if want:
        lacking = [c for c in want if c not in _names(root / "cgroup.controllers")]
        if lacking:
            raise Problem("the cgroup lacks the %s controller(s)" % ", ".join(lacking))
        (root / "cgroup.subtree_control").write_text(" ".join("+" + c for c in want))


def _move_all(source, ordinary):
    for pid in (source / "cgroup.procs").read_text().split():
        try:
            (ordinary / "cgroup.procs").write_text(pid)
        except OSError as exc:
            if exc.errno != errno.ESRCH:
                raise Problem("a process of another user shares this cgroup") from None


def delegated_root(mount=CGROUP, uid=None, own=None):
    """marceline-dev's cgroup layout, or None when this process is not in it.

    The instruction counters (kernel_accounting, a pinned guard source) expect
    a private cgroup namespace whose root belongs to the benchmark user, with
    the user's processes in an "ordinary" leaf and the controllers enabled
    below the root. A namespace root of ours still holding its processes is
    brought into that shape here.
    """
    uid = os.geteuid() if uid is None else uid
    own = (own_cgroup() if own is None else own).strip("/")
    if own not in ("", "ordinary") or not _ours(mount, uid):
        return None
    ordinary = mount / "ordinary"
    if own == "":
        ordinary.mkdir(exist_ok=True)
        _move_all(mount, ordinary)
    _enable(mount)
    return mount


def _mount(source, target, kind, flags):
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.mount(source, target, kind, ctypes.c_ulong(flags), None) != 0:
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err), target.decode())


def enter_namespace(uid):
    """As root (the system service): give the services marceline-dev's cgroup layout, then become uid."""
    import pwd
    user = pwd.getpwuid(uid)
    own = CGROUP / own_cgroup().strip("/")
    if own == CGROUP:
        own = CGROUP / ("ivanka-bench-%d" % os.getpid())
        own.mkdir()
        (own / "cgroup.procs").write_text(str(os.getpid()))
    os.unshare(os.CLONE_NEWCGROUP | os.CLONE_NEWNS)
    _mount(b"none", b"/", None, (1 << 14) | (1 << 18))  # MS_REC | MS_PRIVATE
    _mount(b"cgroup2", str(CGROUP).encode(), b"cgroup2", 0)
    ordinary = CGROUP / "ordinary"
    ordinary.mkdir(exist_ok=True)
    _move_all(CGROUP, ordinary)
    _enable(CGROUP)
    for path in (CGROUP, ordinary):
        os.chown(path, uid, user.pw_gid)
        for name in ("cgroup.procs", "cgroup.subtree_control", "cgroup.threads"):
            if (path / name).exists():
                os.chown(path / name, uid, user.pw_gid)
    os.initgroups(user.pw_name, user.pw_gid)
    os.setgid(user.pw_gid)
    os.setuid(uid)
    runtime = Path(tempfile.mkdtemp(prefix="ivanka-bench-runtime-%d-" % uid))
    os.environ.update(HOME=user.pw_dir, USER=user.pw_name, LOGNAME=user.pw_name,
                      XDG_RUNTIME_DIR=str(runtime))


def check_counters():
    from benchmarks.kernel_accounting.events import open_counter
    from benchmarks.kernel_accounting.topology import eligible, mapping
    group = Path(tempfile.mkdtemp(prefix="ivanka-probe-", dir=CGROUP))
    try:
        fd = os.open(group, os.O_RDONLY | os.O_DIRECTORY)
        try:
            pmu, kind, cpu = next(iter(mapping(eligible(group))))
            os.close(open_counter(fd, cpu, kind, 1, 1 << 5, pinned=True))
        except OSError as exc:
            raise Problem("the hardware performance counters cannot be opened ("
                          + os.strerror(exc.errno or 0) + ")",
                          fix="use a physical host, or a virtual machine with the PMU passed through") from None
        except (ValueError, StopIteration):
            raise Problem("no known hardware counter covers this host's CPUs") from None
        finally:
            os.close(fd)
    finally:
        group.rmdir()


def ask_root(commands, assume_yes):
    say("These need root, once:")
    for command in commands:
        say("    " + command)
    if not assume_yes and not (sys.stdin.isatty()
                               and input("Run them now with sudo? [y/N] ").strip().lower() in ("y", "yes")):
        return False
    for command in commands:
        run(["sudo", "sh", "-c", command])
    return True


def host_checks(assume_yes):
    problems = []
    for check in (check_platform, check_podman, check_perf_setting, check_workspace):
        try:
            check()
        except Problem as problem:
            problems.append(problem)
    fixable = [p for p in problems if p.root]
    if fixable and len(fixable) == len(problems):
        if ask_root([c for p in fixable for c in p.root], assume_yes):
            return host_checks(assume_yes)
    if problems:
        say("This host is not ready:")
        for p in problems:
            say("  - " + str(p) + (": " + p.fix if p.fix else ""))
        raise SystemExit(1)


# ---- the layout -----------------------------------------------------------------

class Layout:
    """Where everything goes: real paths and the logical paths the runs see."""

    def __init__(self, root, fast, conf):
        self.root, self.fast, self.conf = Path(root), Path(fast), Path(conf)

    def real(self, rel):
        return self.root / rel

    @staticmethod
    def logical(rel):
        return "/workspace/" + rel

    @property
    def hidden(self):
        return self.root / HIDDEN

    @property
    def code(self):
        return self.hidden / "code"

    @property
    def python(self):
        return self.logical(HIDDEN + "/venv/bin/python")

    @property
    def registry(self):
        return self.root / REGISTRY

    @property
    def gnupg(self):
        return self.hidden / "gnupg"

    @property
    def deploy_key(self):
        return self.hidden / "ssh" / "id_ed25519"


def write_storage_conf(layout, samples, venv=None):
    """~/.config/ivanka/storage.conf (or $IVANKA_STORAGE_CONF) for storage_ns.sh."""
    lines = ["root=%s" % layout.root,
             "rw=%s:%s" % (STORE, layout.fast),
             "ro=%s/reads:%s" % (HIDDEN, samples)]
    if venv is not None:
        lines.append("ro=%s/venv:%s" % (HIDDEN, venv))
    text = "\n".join(lines) + "\n"
    if layout.conf.exists() and layout.conf.read_text() != text:
        raise SystemExit("%s already exists with other settings; set IVANKA_STORAGE_CONF to "
                         "another file, or remove it" % layout.conf)
    layout.conf.parent.mkdir(parents=True, exist_ok=True)
    layout.conf.write_text(text)


def ns(layout, argv, **kw):
    env = dict(os.environ, IVANKA_STORAGE_CONF=str(layout.conf))
    return run([str(NS), *argv], env=env, **kw)


def make_tree(layout):
    for path in (layout.root, layout.fast / "store", layout.fast / "run", layout.hidden,
                 layout.real(PX) / "cidfiles", layout.registry):
        path.mkdir(parents=True, exist_ok=True)
    conf = layout.real(PX) / "storage.conf"
    if not conf.exists():
        conf.write_bytes(STORAGE_CONF)
    if sha256(conf) != STORAGE_CONF_SHA256:
        raise SystemExit("%s differs from the pinned storage settings" % conf)
    for name in (".global-worker.lock", ".worker-lease.jsonl"):
        (layout.real(PX) / name).touch()
    timer = layout.real(TIMER)
    timer.parent.mkdir(parents=True, exist_ok=True)
    if not timer.exists():
        shutil.copyfile(REPO / "benchmarks" / "inside_container_timing.py", timer)


def write_budget(layout):
    """The shared slot budget: every arm gets the open benchmark's 10 CPUs and 4 GB."""
    from benchmarks.fail_closed_guard import resource_pool
    from benchmarks.fail_closed_guard.resource_budget import Budget
    root = layout.real(PX)
    if resource_pool.budget_path(root).exists():
        return
    memory = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    cpus = os.cpu_count()
    slots = max(1, min(3, cpus // ARM_THREADS, (memory - OVERHEAD) // ARM_MEMORY))
    resource_pool.initialize(root, Budget(logical_cpus=cpus, memory_bytes=memory,
                                          overhead_bytes=OVERHEAD, core_slots=slots,
                                          threads=ARM_THREADS, arm_memory_bytes=ARM_MEMORY))


def fetch_code(layout, commit):
    if not (layout.code / ".git").is_dir():
        run(["git", "clone", "-q", CLONE, str(layout.code)])
    run(["git", "-C", str(layout.code), "fetch", "-q", "origin", commit])
    run(["git", "-C", str(layout.code), "checkout", "-q", "--detach", commit])


def make_venv(layout):
    venv = layout.hidden / "venv"
    if not (venv / "bin" / "python").exists():
        run([sys.executable, "-m", "venv", str(venv)])
    pip = [str(venv / "bin" / "python"), "-m", "pip", "install", "-q", "--disable-pip-version-check"]
    for name in ("requirements.txt", "requirements-acceleration.txt"):
        requirements = layout.code / "benchmarks" / name
        if requirements.exists():
            run(pip + ["-r", str(requirements)])


# ---- the hidden samples ---------------------------------------------------------

def find_samples(folder):
    """Pairs of MiSeq reads: *_R1_*.fastq.gz with its *_R2_* partner, anywhere below."""
    folder = Path(folder)
    pairs = []
    for r1 in sorted(folder.rglob("*.fastq.gz")):
        if "_R1" not in r1.name or r1.is_symlink():
            continue
        r2 = r1.with_name(r1.name.replace("_R1", "_R2", 1))
        if not r2.is_file():
            raise Problem("%s has no R2 partner" % r1.relative_to(folder))
        pairs.append((r1, r2))
    if not pairs:
        raise Problem("no *_R1*.fastq.gz files with R2 partners in %s" % folder)
    return pairs


def hidden_spec(layout, folder):
    """The hidden physical spec (the open spec's format) and the private name list.

    Made once: the B### names are drawn in a random order, so they say
    nothing about the real names, and are kept as they are afterwards.
    """
    spec_path, names = layout.hidden / "spec.json", layout.hidden / "names.tsv"
    if spec_path.exists():
        return spec_path
    pairs = find_samples(folder)
    if len(pairs) > 999:
        raise Problem("more than 999 samples")
    order = list(range(len(pairs)))
    random.SystemRandom().shuffle(order)
    cases, rows = {}, []
    for alias_index, pair_index in enumerate(order, 1):
        r1, r2 = pairs[pair_index]
        case = "physical-canary-B%03d" % alias_index
        rel = r1.parent.relative_to(Path(folder))
        cases[case] = {"reads_dir": layout.logical("%s/reads/%s" % (HIDDEN, rel)).rstrip("/.")
                       if str(rel) != "." else layout.logical(HIDDEN + "/reads"),
                       "r1": r1.name, "r2": r2.name,
                       "r1_sha256": sha256(r1), "r2_sha256": sha256(r2)}
        rows.append("B%03d\t%s\t%s\n" % (alias_index, r1.relative_to(folder), r2.relative_to(folder)))
    if len({(c["r1_sha256"], c["r2_sha256"]) for c in cases.values()}) != len(cases):
        raise Problem("two samples have the very same reads")
    fd = os.open(names, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        stream.write("".join(rows))
    spec_path.write_text(json.dumps({"cases": cases}, sort_keys=True, indent=1) + "\n")
    return spec_path


# ---- images and pinned inputs ---------------------------------------------------

def fetch_inputs(layout, source=None):
    """The small pinned inputs, from the inputs image on GitHub Packages.

    ``source`` (a storage root that already holds them, such as
    marceline-dev's) is for trying the setup out; the host itself never needs it.
    """
    from benchmarks.durable import images
    missing = [rel for rel in INPUTS if not layout.real(rel).exists()]
    if missing and source is not None:
        for rel in missing:
            layout.real(rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(Path(source) / rel, layout.real(rel))
    elif missing:
        conf = layout.logical(PX + "/storage.conf")
        ref = images.reference(images.INPUTS)
        ns(layout, ["sh", "-c", 'CONTAINERS_STORAGE_CONF="$1" podman pull -q "$2" >/dev/null',
                    "-", conf, ref])
        # The image holds the files at their places under the storage root.
        ns(layout, ["sh", "-c", 'cid=$(CONTAINERS_STORAGE_CONF="$1" podman create "$2" none) && '
                    'CONTAINERS_STORAGE_CONF="$1" podman export "$cid" | tar -x -C /workspace "$@"; '
                    'r=$?; CONTAINERS_STORAGE_CONF="$1" podman rm -f "$cid" >/dev/null; exit $r',
                    "-", conf, images.INPUTS, *missing])
    for rel, pin in INPUTS.items():
        if sha256(layout.real(rel)) != pin:
            raise SystemExit("%s differs from its pin" % rel)


# ---- keys -----------------------------------------------------------------------

def gpg(layout, *args, **kw):
    env = dict(os.environ, GNUPGHOME=str(layout.gnupg))
    return run(["gpg", "--batch", "--quiet", *args], env=env, **kw)


def keys(layout):
    """A signing key and a deploy key of this host's own; returns (fingerprint, public ssh key)."""
    layout.gnupg.mkdir(mode=0o700, exist_ok=True)
    listed = gpg(layout, "--with-colons", "--list-secret-keys", capture_output=True, text=True,
                 check=False).stdout
    if "fpr:" not in listed:
        host = platform.node() or "host"
        gpg(layout, "--passphrase", "", "--quick-gen-key",
            "Ivanka hidden benchmarks <ivanka-hidden@%s>" % host, "ed25519", "sign", "never")
        listed = gpg(layout, "--with-colons", "--list-secret-keys", capture_output=True,
                     text=True).stdout
    fingerprint = next(line.split(":")[9] for line in listed.splitlines() if line.startswith("fpr:"))
    # The benchmark-data branch's signer, to check the candidate's measurements.
    import urllib.request
    with urllib.request.urlopen(SIGNING_KEYS, timeout=60) as answer:
        gpg(layout, "--import", input=answer.read(), capture_output=True)
    key = layout.deploy_key
    if not key.exists():
        key.parent.mkdir(mode=0o700, exist_ok=True)
        run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "ivanka-hidden-publisher",
             "-f", str(key)])
    return fingerprint, key.with_suffix(".pub").read_text().strip()


def git_ssh(layout):
    return "ssh -i %s -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new" % layout.deploy_key


def can_push(layout):
    env = dict(os.environ, GIT_SSH_COMMAND=git_ssh(layout))
    remote = os.environ.get("IVANKA_BENCH_REMOTE") or REMOTE
    probe = subprocess.run(["git", "push", "--dry-run", remote, "HEAD:refs/heads/benchmark-hidden-probe"],
                           cwd=str(layout.code), env=env, capture_output=True, text=True)
    return probe.returncode == 0


# ---- the candidate ----------------------------------------------------------------

def candidate():
    """The newest build measured on the open samples: (source commit, image)."""
    builds = json.loads((REPO / "benchmarks" / "measured_builds.json").read_text())["builds"]
    return builds[-1]["source"], builds[-1]["identity"]


def retained_record(layout, commit, image):
    """The candidate's record: its measurement on the open samples, read from the signed results.

    The same record marceline-dev uses for a build it measured before
    (benchmarks/expanded/retained_integrated_image.py); it needs the image in
    the store and a copy of the signed ``benchmark-data`` branch.
    """
    record = layout.hidden / ("retained-%s.json" % image[:12])
    if record.exists():
        return record
    repo = layout.hidden / "benchmark-data.git"
    if not repo.is_dir():
        run(["git", "init", "-q", "--bare", str(repo)])
    run(["git", "-C", str(repo), "fetch", "-q", "--depth=1", CLONE,
         "+refs/heads/benchmark-data:refs/heads/benchmark-data"])
    tip = run(["git", "-C", str(repo), "rev-parse", "benchmark-data"],
              capture_output=True, text=True).stdout.strip()
    code = layout.logical(HIDDEN + "/code")
    ns(layout, ["env", "GNUPGHOME=" + layout.logical(HIDDEN + "/gnupg"),
                "PYTHONPATH=%s:%s/benchmarks" % (code, code), layout.python, "-m",
                "benchmarks.expanded.retained_integrated_image",
                "--snapshot-repository", layout.logical(HIDDEN + "/benchmark-data.git"),
                "--snapshot", tip, "--source", commit, "--image", image,
                "--out", layout.logical(HIDDEN + "/" + record.name)],
       cwd=str(layout.code), stdout=subprocess.DEVNULL)
    return record


# ---- campaigns and services -------------------------------------------------------

def campaign_specs(layout, spec_path, commit, image):
    from benchmarks.assembler_bench.frozen_contract import IMAGES
    from benchmarks.expanded.calibration_rival import ORIGINAL_RIVALS
    attestation_rel = "micall-frozen-seven-20261117/minimal-images-attestation-v2.json"
    attestation = json.loads(layout.real(attestation_rel).read_text())
    cases = sorted(json.loads(spec_path.read_text())["cases"])
    record = layout.hidden / ("retained-%s.json" % image[:12])
    arms_ = [("ivanka", commit, image, layout.logical(str(record.relative_to(layout.root))), None)]
    for tool in ORIGINAL_RIVALS:
        arms_.append((tool, attestation["images"][tool]["source_commit"], IMAGES[tool],
                      layout.logical(attestation_rel), tool))
    specs = []
    for tool, source, arm_image, receipt, rival in arms_:
        rel = "%s/campaigns/%s-%s" % (HIDDEN, tool, arm_image[:12])
        folder = layout.real(rel)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "blind.txt").write_text("".join(c + "\n" for c in cases))
        spec = {"name": "blind-%s-%s" % (tool, arm_image[:12]), "root": rel,
                "commit": source, "image": arm_image, "receipt": receipt,
                "retained_image": rival is None, "harness": layout.logical(HIDDEN + "/code"),
                "python": layout.python, "lanes": {"blind": "blind.txt"},
                "physical_cohort": {"path": layout.logical(HIDDEN + "/spec.json"),
                                    "sha256": sha256(spec_path)},
                "store": STORE, "store_source": str(layout.fast),
                "store_images": sorted(set(IMAGES.values()) | {image}),
                "one_disk": os.stat(layout.fast).st_dev == os.stat(layout.root).st_dev,
                "host_root": "/workspace", "storage_root": str(layout.root),
                "min_free_gb": 5, "attempt_gb": 2}
        if rival:
            spec["rival"] = rival
        (folder / "spec.json").write_text(json.dumps(spec, sort_keys=True, indent=2) + "\n")
        specs.append(folder / "spec.json")
    (layout.hidden / "queue.txt").write_text("".join(str(s) + "\n" for s in specs))
    return specs


SERVICE = "ivanka-bench.service"


def service_environment(layout, fingerprint):
    env = {"IVANKA_STORAGE_CONF": str(layout.conf), "IVANKA_BENCH_ROOT": str(layout.root),
           "IVANKA_BENCH_FAST": str(layout.fast), "IVANKA_BENCH_SIGNER": fingerprint}
    if os.environ.get("IVANKA_BENCH_REMOTE"):
        env["IVANKA_BENCH_REMOTE"] = os.environ["IVANKA_BENCH_REMOTE"]
    return env


def start_services(layout, fingerprint, assume_yes):
    """Start the supervisor: a user service where the cgroup layout allows it, else a system one."""
    env = service_environment(layout, fingerprint)
    command = [sys.executable, "-m", "benchmarks.durable.host", "serve"]
    if delegated_root() is not None:
        if serving(layout):
            return "already running"
        log = open(layout.hidden / "serve.log", "ab")
        subprocess.Popen(command, cwd=str(layout.code), stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                         env=dict(os.environ, PYTHONPATH="%s:%s/benchmarks" % (layout.code, layout.code),
                                  **env), start_new_session=True)
        return "started in the background (log: %s)" % (layout.hidden / "serve.log")
    unit = "\n".join([
        "[Unit]", "Description=Ivanka benchmark on the hidden samples", "After=network-online.target", "",
        "[Service]", "Type=simple", "Delegate=yes", "Restart=always", "RestartSec=60",
        "WorkingDirectory=%s" % layout.code,
        *["Environment=%s=%s" % item for item in sorted(env.items())],
        "Environment=PYTHONPATH=%s:%s/benchmarks" % (layout.code, layout.code),
        "ExecStart=%s -m benchmarks.durable.host serve --as-user %d" % (sys.executable, os.getuid()),
        "", "[Install]", "WantedBy=multi-user.target", ""])
    staged = layout.hidden / SERVICE
    staged.write_text(unit)
    commands = ["install -m 644 %s /etc/systemd/system/%s" % (staged, SERVICE),
                "systemctl daemon-reload", "systemctl enable --now %s" % SERVICE]
    if not ask_root(commands, assume_yes):
        raise SystemExit("the services are not started; run those commands, then `status`")
    return "a system service (%s), which gives the runs their own cgroup, as on marceline-dev" % SERVICE


def serving(layout):
    pid_file = layout.hidden / "serve.pid"
    try:
        os.kill(int(pid_file.read_text()), 0)
        return True
    except (OSError, ValueError):
        return False


def serve(args):
    """The supervisor: watchdog, campaigns, collector and publisher, restarted as they stop."""
    if args.as_user is not None:
        enter_namespace(args.as_user)
    if delegated_root() is None:
        raise SystemExit("not in a delegated cgroup; start it through `setup`")
    layout = layout_from_env()
    (layout.hidden / "serve.pid").write_text(str(os.getpid()))
    code = layout.logical(HIDDEN + "/code")
    python = layout.python
    registry = layout.logical(REGISTRY)
    loops = {
        "watchdog": [str(NS), "env", "PYTHONDONTWRITEBYTECODE=1",
                     "WATCHDOG_ROOT=/workspace/" + PX, "WATCHDOG_CODE=" + code,
                     "WATCHDOG_STORAGE_CONF=/workspace/%s/storage.conf" % PX,
                     "WATCHDOG_GRAPHROOT=/workspace/%s/store" % STORE,
                     "WATCHDOG_STOP=/workspace/%s/STOP" % PX, "WATCHDOG_ARMED=1",
                     "PATH=%s:%s" % (Path(python).parent, os.environ.get("PATH", "/usr/bin:/bin")),
                     "/bin/sh", code + "/scripts/px_watchdog_s6_service.sh"],
        "collector": [str(NS), "sh", "-c",
                      'cd "$1" && while :; do PYTHONPATH="$PWD:$PWD/benchmarks" nice -n 10 "$2" -m '
                      'benchmarks.assembler_bench.version_publication --registry "$3" collect '
                      '|| echo COLLECTOR_FAILED; sleep 180; done', "-", code, python, registry],
        "publisher": [sys.executable, "-m", "benchmarks.durable.host", "publish-loop"],
        "campaigns": [sys.executable, "-m", "benchmarks.durable.host", "campaign-loop"],
    }
    children = {}
    stopping = []
    signal.signal(signal.SIGTERM, lambda *_: stopping.append(1))
    while not stopping:
        for name, argv in loops.items():
            child = children.get(name)
            if child is None or child.poll() is not None:
                log = open(layout.hidden / (name + ".log"), "ab")
                children[name] = subprocess.Popen(argv, cwd=str(layout.code), stdout=log, stderr=log,
                                                  stdin=subprocess.DEVNULL, env=dict(
                                                      os.environ, PYTHONPATH="%s:%s/benchmarks"
                                                      % (layout.code, layout.code)))
        time.sleep(30)
    for child in children.values():
        child.terminate()


def layout_from_env():
    return Layout(os.environ["IVANKA_BENCH_ROOT"], os.environ["IVANKA_BENCH_FAST"],
                  os.environ["IVANKA_STORAGE_CONF"])


def publish_loop():
    """Every ten minutes, publish the hidden results when they changed (outside the namespace: ssh)."""
    from benchmarks.assembler_bench import branch_data
    layout = layout_from_env()
    remote = os.environ.get("IVANKA_BENCH_REMOTE") or REMOTE
    env = dict(os.environ, GNUPGHOME=str(layout.gnupg), GIT_SSH_COMMAND=git_ssh(layout))
    last = layout.hidden / "published.sha256"
    while True:
        try:
            frame = hashlib.sha256(branch_data.hidden_frame(layout.registry)).hexdigest()
        except (OSError, ValueError) as exc:
            say("PUBLISHER_FRAME_FAILED %s" % exc)
            frame = None
        if frame and (not last.exists() or last.read_text().strip() != frame):
            r = subprocess.run([sys.executable, "-m", "benchmarks.assembler_bench.branch_data",
                                "publish-hidden", "--registry", str(layout.registry), "--remote", remote,
                                "--signer", os.environ["IVANKA_BENCH_SIGNER"],
                                "--name", "Ivanka hidden benchmarks",
                                "--email", "ivanka-hidden-publisher@%s" % (platform.node() or "host")],
                               env=env, cwd=str(layout.code))
            if r.returncode == 0:
                last.write_text(frame + "\n")
            else:
                say("PUBLISHER_FAILED %d" % r.returncode)
        time.sleep(600)


def finished(folder):
    log = folder / "campaign.log"
    lines = log.read_text().strip().splitlines() if log.exists() else []
    return bool(lines) and lines[-1].endswith("all lanes finished")


def campaign_loop():
    """The arms, one campaign after another; a finished one is skipped, an unfinished one resumes."""
    layout = layout_from_env()
    while True:
        for spec in (layout.hidden / "queue.txt").read_text().split():
            folder = Path(spec).parent
            if finished(folder):
                continue
            if (folder / "STOP").exists():
                break
            with open(folder / "campaign.stdout", "ab") as out:
                subprocess.run([sys.executable, "-m", "benchmarks.durable.campaign", spec],
                               cwd=str(layout.code), stdout=out, stderr=out, stdin=subprocess.DEVNULL)
            break
        time.sleep(300)


# ---- status ---------------------------------------------------------------------

def status(layout):
    queue = layout.hidden / "queue.txt"
    if not queue.exists():
        say("not set up yet")
        return
    say("services: %s" % ("running" if serving(layout) else "not running"))
    for spec in queue.read_text().split():
        folder = Path(spec).parent
        log = folder / "campaign.log"
        last = log.read_text().strip().splitlines()[-1] if log.exists() else "waiting"
        say("  %-28s %s" % (folder.name, last[-100:]))


# ---- setup ----------------------------------------------------------------------

def setup(args):
    layout = Layout(args.root, args.fast, args.conf)
    os.environ["IVANKA_STORAGE_CONF"] = str(layout.conf)
    samples = Path(args.samples).resolve()
    say("Ivanka benchmark on the hidden samples in %s" % samples)
    host_checks(args.yes)
    say("1. storage root %s, fast disk %s" % (layout.root, layout.fast))
    if Path(layout.root).resolve() == Path("/workspace").resolve():
        raise SystemExit("the storage root must not be /workspace itself")
    venv = Path(args.python_venv).resolve() if args.python_venv else None
    write_storage_conf(layout, samples, venv)
    make_tree(layout)
    if delegated_root() is not None:
        check_counters()
    write_budget(layout)
    commit, image = (args.candidate_commit, args.candidate_image) if args.candidate_image else candidate()
    say("2. code and Python packages (candidate %s, image %s)" % (commit[:12], image[:12]))
    fetch_code(layout, args.code_commit or run(["git", "-C", str(REPO), "rev-parse", "HEAD"],
                                               capture_output=True, text=True).stdout.strip())
    if venv is None:
        make_venv(layout)
    say("3. pinned inputs from GitHub Packages")
    fetch_inputs(layout, args.inputs_from)
    say("4. the hidden samples get their B### names")
    spec_path = hidden_spec(layout, samples)
    count = len(json.loads(spec_path.read_text())["cases"])
    say("   %d samples; the names stay in %s" % (count, layout.hidden / "names.tsv"))
    say("5. keys")
    fingerprint, public = keys(layout)
    say("6. one campaign per arm, and the images from GitHub Packages")
    specs = campaign_specs(layout, spec_path, commit, image)
    from benchmarks.durable import campaign
    if not campaign.ensure_store(json.loads(specs[0].read_text())):
        raise SystemExit("the images could not be pulled; see %s" % (specs[0].parent / "campaign.log"))
    retained_record(layout, commit, image)
    if args.no_services:
        say("7. services not started (--no-services)")
        return
    say("7. services: " + start_services(layout, fingerprint, args.yes))
    if not can_push(layout):
        say()
        say("One step left, on GitHub: add this host's key to the repository, with write access,")
        say("at %s so the results can be published:" % DEPLOY_KEY_PAGE)
        say()
        say("    " + public)
        say()
        say("The runs start now anyway; their results go out once the key is there.")
    say("Progress: python3 -m benchmarks.durable.host status")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("setup")
    s.add_argument("samples")
    s.add_argument("--root", default=str(DEFAULT_ROOT))
    s.add_argument("--fast", default=str(DEFAULT_FAST))
    s.add_argument("--conf", default=os.environ.get("IVANKA_STORAGE_CONF")
                   or str(Path.home() / ".config" / "ivanka" / "storage.conf"))
    s.add_argument("--candidate-commit")
    s.add_argument("--candidate-image")
    s.add_argument("--code-commit")
    s.add_argument("--yes", action="store_true")
    # For trying the setup out on a host that already has these.
    s.add_argument("--python-venv", help=argparse.SUPPRESS)
    s.add_argument("--inputs-from", help=argparse.SUPPRESS)
    s.add_argument("--no-services", action="store_true", help=argparse.SUPPRESS)
    v = sub.add_parser("serve")
    v.add_argument("--as-user", type=int)
    t = sub.add_parser("status")
    t.add_argument("--root", default=str(DEFAULT_ROOT))
    t.add_argument("--fast", default=str(DEFAULT_FAST))
    t.add_argument("--conf", default=os.environ.get("IVANKA_STORAGE_CONF")
                   or str(Path.home() / ".config" / "ivanka" / "storage.conf"))
    sub.add_parser("publish-loop")
    sub.add_parser("campaign-loop")
    a = p.parse_args(argv)
    if a.command == "publish-loop":
        return publish_loop()
    if a.command == "campaign-loop":
        return campaign_loop()
    if a.command == "setup":
        return setup(a)
    if a.command == "serve":
        return serve(a)
    return status(Layout(a.root, a.fast, a.conf))


if __name__ == "__main__":
    sys.exit(main())
