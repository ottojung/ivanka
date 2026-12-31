"""The whole blind test in one command, on the sandbox host.

    python3 ivanka-blind-<commit>.pyz SECRET_SAMPLES

The bundle's launcher (`launcher.py`) unpacks the bundled Python, source and
aligner and starts this module with them. It then:

1. checks the host and says, in one list, everything that is missing and
   how to fix it (a fix that needs root can be applied here with sudo);
2. gives the run a delegated cgroup like the benchmark host's (the
   accounting groups live beside an "ordinary" leaf that holds this run's
   own processes), inside a systemd user scope when the host needs one;
3. loads the seven images into a private podman store and checks every
   image ID against the bundle (the six frozen rivals also against
   `frozen_contract.IMAGES`);
4. proves the measurement works with one short container under the open
   instruction counters;
5. runs `hidden_run` with every arm (it resumes when run again) and then
   `hidden_export`, with the bundled pinned aligner and the frozen MiCall
   exact-coverage source taken from the candidate image;
6. prints a short summary. Only the results folder (verdicts.json,
   panel.json, missing.json, provenance.json: numbers and digests) is meant
   to leave the host.

Running the same command again is safe: every step that is already done is
checked and skipped, and the hidden run resumes where it stopped.
"""
import argparse
import errno
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from benchmarks.blind import hidden_run, launcher

CGROUP = Path("/sys/fs/cgroup")
# What the open instruction counters read in each accounting group.
CONTROLLERS = ("cpu", "cpuset", "io", "memory", "pids")
GB = 1 << 30
FREE_FOR_IMAGES = 9 * GB  # the archive while it loads, plus the loaded store
FREE_PER_SAMPLE = 6 * GB  # seven MiCall folders, kept until the export
FREE_FLOOR = 10 * GB
EXACT_COVERAGE_IN_IMAGE = "/opt/micall/micall/utils/exact_coverage.py"
PROJECTS_IN_IMAGE = "/opt/micall/micall/projects.json"
# The frozen MiCall projects.json the open physical scorer reads; its panel
# digest (p1_physical_score.PANEL) is checked again when each arm is scored.
PROJECTS_SHA256 = "f5a5cfeb99c1b8f5b497cd7f416846b49141640de2a6b4b12293a3307c1790cd"
PERF_FIX = ["sysctl -w kernel.perf_event_paranoid=0",
            "echo kernel.perf_event_paranoid=0 > /etc/sysctl.d/90-ivanka-blind.conf"]


class Problem(Exception):
    """Something the host lacks. `fix` is what makes it right."""

    def __init__(self, text, fix=None, root=None):
        super().__init__(text)
        self.fix = fix          # plain words for the operator
        self.root = root or []  # shell commands that need root, if that is the fix


def say(text=""):
    print(text, flush=True)


# --- the host ---------------------------------------------------------------

def check_platform(uid=None):
    uid = os.geteuid() if uid is None else uid
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise Problem("the blind test runs only on Linux on x86_64 (the counters and images need it)")
    if uid == 0:
        raise Problem("this is running as root",
                      fix="run it as an ordinary user: the open counters refuse root, as on the benchmark host")


def check_podman(env):
    if shutil.which("podman") is None:
        raise Problem("podman is not installed", fix="install podman 4.4 or newer (rootless)")
    try:
        out = subprocess.run(["podman", "version", "--format", "{{.Client.Version}}"], env=env,
                             capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        raise Problem("podman does not answer") from None
    version = out.stdout.strip()
    try:
        major, minor = (int(x) for x in version.split(".")[:2])
    except ValueError:
        raise Problem("podman does not start: " + (out.stderr.strip().splitlines() or ["?"])[-1],
                      fix="make `podman info` work for this user (subuid/subgid entries, a runtime)") from None
    if (major, minor) < (4, 4):
        raise Problem(f"podman {version} is too old", fix="install podman 4.4 or newer")
    info = subprocess.run(["podman", "info", "--format", "{{.Host.CgroupsVersion}} {{.Host.CgroupManager}}"],
                          env=env, capture_output=True, text=True, timeout=300)
    if info.returncode != 0:
        raise Problem("podman does not start: " + (info.stderr.strip().splitlines() or ["?"])[-1],
                      fix="make `podman info` work for this user (subuid/subgid entries, a runtime)")
    cgroups, manager = (info.stdout.split() + ["", ""])[:2]
    if cgroups != "v2":
        raise Problem("the host uses cgroup v1",
                      fix="boot with the unified cgroup v2 hierarchy (systemd.unified_cgroup_hierarchy=1)")
    return manager


def _read(path):
    return Path(path).read_text().strip()


def _names(path):
    return {name.lstrip("+") for name in _read(path).split()}


def own_cgroup(proc="/proc/self/cgroup"):
    for line in Path(proc).read_text().splitlines():
        if line.startswith("0::"):
            return line[3:]
    raise Problem("no cgroup v2 membership for this process")


def _ours(path, uid):
    try:
        return (path.stat().st_uid == uid and os.access(path, os.W_OK)
                and os.access(path / "cgroup.procs", os.W_OK)
                and os.access(path / "cgroup.subtree_control", os.W_OK))
    except OSError:
        return False


def _enable(root):
    """Turn on the counters' controllers for the groups below root."""
    enabled = _names(root / "cgroup.subtree_control")
    want = [c for c in CONTROLLERS if c not in enabled]
    if want:
        available = _names(root / "cgroup.controllers")
        lacking = [c for c in want if c not in available]
        if lacking:
            raise Problem("this run's cgroup lacks the " + ", ".join(lacking) + " controller"
                          + ("s" if len(lacking) > 1 else ""),
                          fix="give the container (or session) all of cpu, cpuset, io, memory and pids")
        (root / "cgroup.subtree_control").write_text(" ".join("+" + c for c in want))
        enabled = _names(root / "cgroup.subtree_control")
        if not set(CONTROLLERS) <= enabled:
            raise Problem("the cgroup controllers could not be enabled for this run")


def _move_all(source, ordinary):
    for pid in _read(source / "cgroup.procs").split():
        try:
            (ordinary / "cgroup.procs").write_text(pid)
        except OSError as exc:
            if exc.errno != errno.ESRCH:  # a process that has just exited needs no move
                raise Problem("a process of another user shares this run's cgroup") from None


def delegated_root(mount=CGROUP, uid=None, own=None):
    """The benchmark host's cgroup layout, or None when this process is not in it.

    The open instruction counters (`kernel_accounting`, a pinned guard
    source) expect what the benchmark host has: a private cgroup namespace
    whose root, /sys/fs/cgroup, belongs to the benchmark user, with that
    user's processes in the "ordinary" leaf and the controllers enabled
    below the root. A namespace root of ours with its processes still in it
    (a fresh container) is brought into that shape here.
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


NAMESPACE_FLAG = "IVANKA_BLIND_NAMESPACE"


def namespace_command(argv, uid):
    """The sudo command that re-runs this command in its own cgroup namespace."""
    keep = [f"{key}={os.environ[key]}" for key in ("PYTHONPATH", "PYTHONNOUSERSITE",
                                                    "PYTHONDONTWRITEBYTECODE") if key in os.environ]
    return ["sudo", "env", *keep, sys.executable, "-P", "-m", "benchmarks.blind.sandbox",
            "--as-user", str(uid), *argv]


def _mount(source, target, kind, flags, data=None):
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.mount(source, target, kind, ctypes.c_ulong(flags), data) != 0:
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err), target.decode())


def enter_namespace(uid, argv):
    """As root: give this run the benchmark host's cgroup layout, then become uid.

    A systemd scope (or, without systemd, a plain cgroup) is delegated to the
    user; this process unshares the cgroup and mount namespaces inside it,
    mounts cgroup2 so /sys/fs/cgroup is that cgroup, moves itself into its
    "ordinary" leaf and drops to the user. Nothing else on the host changes.
    """
    import pwd
    user = pwd.getpwuid(uid)
    if os.environ.get(NAMESPACE_FLAG) != "1" and shutil.which("systemd-run"):
        # Re-enter inside a delegated transient scope, so systemd leaves it alone.
        os.execvpe("systemd-run", ["systemd-run", "--scope", "--quiet", "-p", "Delegate=yes",
                                   "--unit", f"ivanka-blind-{os.getpid()}", "--", sys.executable,
                                   "-P", "-m", "benchmarks.blind.sandbox", *argv],
                   {**os.environ, NAMESPACE_FLAG: "1"})
    own = CGROUP / own_cgroup().strip("/")
    if own == CGROUP:  # no systemd: a plain cgroup of our own under the root
        own = CGROUP / f"ivanka-blind-{os.getpid()}"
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
    # A runtime folder of its own: rootless podman then starts its pause
    # process inside these namespaces instead of joining one from outside.
    runtime = Path(tempfile.mkdtemp(prefix=f"ivanka-blind-runtime-{uid}-"))
    os.chown(runtime, uid, user.pw_gid)
    os.environ.update(HOME=user.pw_dir, USER=user.pw_name, LOGNAME=user.pw_name,
                      XDG_RUNTIME_DIR=str(runtime))
    for key in ("SUDO_COMMAND", "SUDO_USER", "SUDO_UID", "SUDO_GID", "MAIL"):
        os.environ.pop(key, None)


def probe_counters(root):
    """Open the counter the open benchmark depends on, for a fresh empty group."""
    from benchmarks.kernel_accounting.events import open_counter
    from benchmarks.kernel_accounting.topology import eligible, mapping
    group = Path(tempfile.mkdtemp(prefix="ivanka-probe-", dir=root))
    try:
        fd = os.open(group, os.O_RDONLY | os.O_DIRECTORY)
        try:
            pmu, kind, cpu = next(iter(mapping(eligible(group))))
            counter = open_counter(fd, cpu, kind, 1, 1 << 5, pinned=True)
            os.close(counter)
        except OSError as exc:
            if exc.errno in (errno.EACCES, errno.EPERM):
                raise Problem("hardware performance counters are not readable for this user",
                              fix="allow perf events for ordinary users", root=PERF_FIX) from None
            raise Problem("this machine exposes no hardware performance counters ("
                          + os.strerror(exc.errno or 0) + ")",
                          fix="use a physical host, or a virtual machine with the PMU passed through") from None
        except (ValueError, StopIteration):
            raise Problem("no known hardware counter covers this run's CPUs") from None
        finally:
            os.close(fd)
    finally:
        group.rmdir()


def check_disk(work, samples, images_loaded):
    need = FREE_FLOOR + FREE_PER_SAMPLE * samples + (0 if images_loaded else FREE_FOR_IMAGES)
    free = shutil.disk_usage(work).free
    if free < need:
        raise Problem(f"{free / GB:.0f} GB free where the work folder is; this run needs about "
                      f"{need / GB:.0f} GB", fix="free space there, or pass --work on a larger disk")


def check_samples(path):
    if not Path(path).is_dir():
        raise Problem(f"the samples folder does not exist: {path}")
    try:
        found = hidden_run.samples(path)
    except ValueError as exc:
        raise Problem(str(exc), fix="give each sample its own folder with one *R1*.fastq.gz and one "
                                    "*R2*.fastq.gz") from None
    if not found:
        raise Problem("the samples folder holds no sample folders",
                      fix="give each sample its own folder with one *R1*.fastq.gz and one *R2*.fastq.gz")
    return len(found)


def ask(question, assume_yes):
    say(question)
    if assume_yes:
        return True
    if not sys.stdin.isatty():
        return False
    return input("Go ahead? [y/N] ").strip().lower() in ("y", "yes")


def check_perf_setting(path="/proc/sys/kernel/perf_event_paranoid"):
    """Counting a cgroup on every CPU needs perf_event_paranoid at 0 or below."""
    try:
        level = int(_read(path))
    except (OSError, ValueError):
        raise Problem("this kernel has no perf events") from None
    if level > 0:
        raise Problem(f"perf_event_paranoid is {level}; the counters need 0",
                      fix="allow perf events for ordinary users", root=PERF_FIX)


def apply_root_fixes(commands, assume_yes):
    say("These need root, once:")
    for command in commands:
        say("    " + command)
    if not assume_yes:
        if not sys.stdin.isatty():
            return False
        if input("Run them now with sudo? [y/N] ").strip().lower() not in ("y", "yes"):
            return False
    for command in commands:
        if subprocess.run(["sudo", "sh", "-c", command]).returncode != 0:
            raise SystemExit("a root fix failed: " + command)
    return True


# --- the store and the images -----------------------------------------------

def podman_env(work, commit, manager):
    """A private store for the seven images; the cgroupfs manager for our groups."""
    folder = Path(work) / "podman"
    folder.mkdir(parents=True, exist_ok=True)
    runroot = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / f"ivanka-blind-{os.geteuid()}-{commit[:8]}"
    conf = folder / "storage.conf"
    text = (f'[storage]\ndriver = "overlay"\ngraphroot = "{folder / "store"}"\n'
            f'runroot = "{runroot}"\n')
    if not conf.is_file() or conf.read_text() != text:
        conf.write_text(text)
    env = {k: v for k, v in os.environ.items() if not k.startswith("CONTAINERS_")}
    env["CONTAINERS_STORAGE_CONF"] = str(conf)
    engine = None
    if manager != "cgroupfs":
        # The counters' groups are plain directories in our delegated tree.
        engine = folder / "engine.conf"
        engine.write_text('[engine]\ncgroup_manager = "cgroupfs"\n')
        env["CONTAINERS_CONF_OVERRIDE"] = str(engine)
    return env, conf, engine


def image_id(env, image):
    out = subprocess.run(["podman", "image", "inspect", "--format", "{{.Id}}", image], env=env,
                         capture_output=True, text=True)
    return out.stdout.strip() if out.returncode == 0 else None


def check_arms(manifest):
    from benchmarks.assembler_bench.frozen_contract import IMAGES
    arms = manifest["arms"]
    if set(arms) != set(hidden_run.ARMS):
        raise Problem("the bundle does not name the seven arms")
    for arm, image in arms.items():
        if arm != "ivanka" and IMAGES.get(arm) != image:
            raise Problem(f"the bundle's {arm} image is not the frozen benchmark image")
    return arms


def ensure_images(bundle, manifest, env, work):
    arms = check_arms(manifest)
    missing = [arm for arm, image in arms.items() if image_id(env, image) != image]
    if missing:
        say(f"loading {len(missing)} of 7 images into the private store (once) ...")
        entry = launcher.member(manifest, "images.tar.gz")
        archive = launcher.copy_out(bundle, entry, Path(work) / "images.tar.gz")
        try:
            subprocess.run(["podman", "load", "--quiet", "-i", str(archive)], env=env, check=True,
                           stdout=subprocess.DEVNULL)
        except subprocess.CalledProcessError:
            raise Problem("podman could not load the image archive") from None
        finally:
            archive.unlink()
    for arm, image in arms.items():
        if image_id(env, image) != image:
            raise Problem(f"the {arm} image did not load with its exact ID")
    return arms


def pinned_file(env, image, inside, target, digest, what):
    """A frozen MiCall file read from the candidate image, checked against its pin."""
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.is_file() or hidden_run.sha256(target) != digest:
        out = subprocess.run(["podman", "run", "--rm", "--pull=never", "--network=none",
                              "--entrypoint", "cat", image, inside], env=env, capture_output=True)
        if out.returncode != 0:
            raise Problem(f"could not read the {what} from the candidate image: "
                          + (out.stderr.decode(errors="replace").strip().splitlines() or ["?"])[-1])
        target.write_bytes(out.stdout)
        if hidden_run.sha256(target) != digest:
            raise Problem(f"the candidate image's {what} differs from its pin")
    return target


def exact_coverage_source(env, image, work):
    """The frozen MiCall exact-coverage module, from the candidate image."""
    from benchmarks.assembler_bench.exact_cache import SOURCE_SHA256
    return pinned_file(env, image, EXACT_COVERAGE_IN_IMAGE, Path(work) / "pins" / "exact_coverage.py",
                       SOURCE_SHA256, "exact-coverage source")


def projects_file(env, image, work):
    """The frozen MiCall projects.json, which builds the open physical reference panel."""
    return pinned_file(env, image, PROJECTS_IN_IMAGE, Path(work) / "pins" / "projects.json",
                       PROJECTS_SHA256, "projects.json")


def smoke_test(env, image):
    """One short container under the open counters, as each arm will run."""
    from benchmarks.kernel_accounting import finish_spawn, measured_spawn
    from benchmarks.kernel_accounting.public import values
    from benchmarks.expanded.p1_bounded_pilot_runner import MEMORY_BYTES
    argv = ["podman", "run", "--rm", "--pull=never", "--network=none", "--userns=host", "--cpus=2",
            f"--memory={MEMORY_BYTES}", "--entrypoint", "/bin/true", image]
    child = measured_spawn(argv, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    _, err = child.communicate(timeout=600)
    record = finish_spawn(child) or {}
    if child.returncode != 0:
        raise Problem("a test container failed: " + (err.decode(errors="replace").strip().splitlines()
                                                     or ["?"])[-1])
    if not values(record).get("kernel_instructions_user"):
        reason = record.get("pmu_error") or record.get("reason") or record.get("status")
        raise Problem(f"the instruction counters did not measure a test container ({reason})")


# --- the run ----------------------------------------------------------------

def run_hidden(args, arms, env, conf, engine, run_dir, total):
    command = [sys.executable, "-P", "-m", "benchmarks.blind.hidden_run", str(args.samples),
               str(run_dir), "--timer", str(Path(hidden_run.__file__).parents[1] / "inside_container_timing.py"),
               "--storage-conf", str(conf), *[f"--arm={arm}={image}" for arm, image in arms.items()]]
    if engine is not None:
        command += ["--engine-conf", str(engine)]
    started = time.monotonic()
    with subprocess.Popen(command, env=env, stdout=subprocess.PIPE, text=True) as child:
        for line in child.stdout:
            try:
                doc = json.loads(line)
            except ValueError:
                say(line.rstrip())
                continue
            if "sample" in doc:
                score = "" if doc.get("score") is None else f", score {doc['score']}"
                say(f"  sample {doc['sample'] + 1} of {total}, {doc['arm']}: {doc['outcome']}{score}"
                    f"  ({(time.monotonic() - started) / 60:.0f} min)")
            elif "stopped" in doc:
                say("The run stopped on a harness fault: " + doc["stopped"])
    if child.returncode == 3:
        say("Nothing was lost. Fix the cause above, then run the same command again: it resumes.")
        raise SystemExit(3)
    if child.returncode != 0:
        raise SystemExit(f"the hidden run failed (exit {child.returncode}); run the same command "
                         "again to resume")


def export(manifest, bundle_root, run_dir, results, exact, env):
    results.mkdir(parents=True, exist_ok=True)
    aligner = manifest["aligner"]
    command = [sys.executable, "-P", "-m", "benchmarks.blind.hidden_export", str(run_dir), str(results),
               "--aligner", str(Path(bundle_root) / "minimap2"), "--aligner-sha256", aligner["sha256"],
               "--aligner-version", aligner["version"], "--source-commit", manifest["commit"]]
    out = subprocess.run(command, env={**env, "PX_EXACT_COVERAGE_MODULE": str(exact)},
                         stdout=subprocess.PIPE, text=True)
    if out.returncode != 0:
        raise SystemExit("the export failed; run the same command again (the hidden run is kept)")
    return json.loads(out.stdout.strip().splitlines()[-1])


def report(summary, total, results):
    say()
    say(f"Done: {total} hidden sample{'s' if total != 1 else ''}, seven arms each.")
    gates = summary.get("gates", {})
    say("Gates: " + ", ".join(f"{name} {'pass' if ok else 'not met'}" for name, ok in gates.items()))
    for name, q in summary.get("qualifications", {}).items():
        status = q.get("status") if isinstance(q, dict) else q
        incomplete = isinstance(q, dict) and q.get("complete") is False
        say(f"  {name}: {status}{' (incomplete evidence)' if incomplete else ''}")
    say(f"Metrics that could not be computed: {summary.get('missing_metrics', 0)} (listed in missing.json)")
    say()
    say(f"Results: {results}")
    say("Send back only that folder: verdicts.json, panel.json, missing.json and provenance.json "
        "hold numbers and digests only.")


def main(argv=None):
    raw = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(prog="ivanka-blind", description=__doc__.split("\n")[0])
    parser.add_argument("samples", type=Path, help="one folder per secret sample, each with one "
                        "*R1*.fastq.gz and one *R2*.fastq.gz")
    parser.add_argument("--results", type=Path, help="where the numbers go "
                        "(default: ./ivanka-blind-results-<commit>)")
    parser.add_argument("--work", type=Path, required=True, help="work folder (default: ./ivanka-blind-<commit>)")
    parser.add_argument("--yes", action="store_true", help="apply fixes that need root without asking")
    parser.add_argument("--check", action="store_true", help="check the host and the images, run nothing")
    parser.add_argument("--storage-conf", type=Path,
                        help="use an existing podman store that already holds the seven images")
    parser.add_argument("--as-user", type=int, help=argparse.SUPPRESS)
    parser.add_argument("--bundle", type=Path, required=True, help=argparse.SUPPRESS)
    parser.add_argument("--bundle-root", type=Path, required=True, help=argparse.SUPPRESS)
    args = parser.parse_args(raw)
    args.samples, args.work = args.samples.resolve(), args.work.resolve()
    manifest = launcher.read_manifest(args.bundle)
    commit = manifest["commit"]
    results = (args.results or Path.cwd() / f"ivanka-blind-results-{commit[:12]}").resolve()
    say(f"Ivanka blind test, source {commit[:12]}, candidate image {manifest['arms']['ivanka'][:12]}")

    problems, root_fixes = [], []

    def check(step, *a):
        try:
            return step(*a)
        except Problem as problem:
            problems.append(problem)
            root_fixes.extend(c for c in problem.root if c not in root_fixes)
            return None

    if args.as_user is not None:  # the sudo re-run: set up the namespace, then go on as the user
        if os.geteuid() != 0:
            raise SystemExit("--as-user is only for the sudo re-run")
        enter_namespace(args.as_user, raw)
    check(check_platform)
    total = check(check_samples, args.samples)
    manager = check(check_podman, os.environ) if not problems else None
    check(check_perf_setting)
    root = None
    if not problems:
        root = check(delegated_root)
        if root is None and not problems:
            if args.as_user is not None:
                problems.append(Problem("the cgroup namespace did not take the benchmark host's layout"))
            elif not ask("This run needs its own cgroup namespace, as on the benchmark host. "
                         "Setting one up needs sudo (only for this run; nothing on the host changes).",
                         args.yes):
                problems.append(Problem("this run has no cgroup namespace of its own",
                                        fix="answer yes, or pass --yes, so it can set one up with sudo; "
                                            "or run it in a container like the benchmark host"))
            else:
                os.execvp("sudo", namespace_command(raw, os.geteuid()))
    if root is not None:
        check(probe_counters, root)
    env = conf = engine = None
    if not problems:
        if args.storage_conf is not None:
            env = {k: v for k, v in os.environ.items() if not k.startswith("CONTAINERS_")}
            env["CONTAINERS_STORAGE_CONF"] = str(args.storage_conf.resolve())
            conf, engine = args.storage_conf.resolve(), None
            if manager != "cgroupfs":
                _, _, engine = podman_env(args.work, commit, manager)
                env["CONTAINERS_CONF_OVERRIDE"] = str(engine)
        else:
            env, conf, engine = podman_env(args.work, commit, manager)
        arms = check(check_arms, manifest)
        loaded = arms is not None and all(image_id(env, i) == i for i in arms.values())
        check(check_disk, args.work, total or 0, loaded)
    if problems:
        say()
        say("The host is not ready yet:")
        for problem in problems:
            say(f"  - {problem}" + (f": {problem.fix}" if problem.fix else ""))
        if root_fixes and apply_root_fixes(root_fixes, args.yes):
            say("Applied. Run the same command again.")
        raise SystemExit(2)

    try:
        arms = ensure_images(args.bundle, manifest, env, args.work)
        exact = exact_coverage_source(env, arms["ivanka"], args.work)
        env["IVANKA_MICALL_PROJECTS"] = str(projects_file(env, arms["ivanka"], args.work))
        smoke_test(env, arms["ivanka"])
    except Problem as problem:
        raise SystemExit(f"Not ready: {problem}" + (f": {problem.fix}" if problem.fix else ""))
    say("Host ready: podman, delegated cgroup, counters, seven images, pinned aligner and timer.")
    if args.check:
        return
    say(f"Running {total} sample{'s' if total != 1 else ''} x 7 arms, one arm at a time. "
        "Stopping (Ctrl-C) is safe: run the same command again to resume.")
    run_dir = args.work / "run"
    run_hidden(args, arms, env, conf, engine, run_dir, total)
    say("Scoring with the open benchmark's functions ...")
    summary = export(manifest, args.bundle_root, run_dir, results, exact, env)
    report(summary, total, results)


if __name__ == "__main__":
    main()
