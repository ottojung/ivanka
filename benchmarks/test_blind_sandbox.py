import gzip
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

from benchmarks.blind import bundle, hidden_export, launcher, sandbox


def _targz(path, files, links=()):
    with tarfile.open(path, "w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), 0o755
            tar.addfile(info, io.BytesIO(data))
        for name, target in links:
            info = tarfile.TarInfo(name)
            info.type, info.linkname = tarfile.SYMTYPE, target
            tar.addfile(info)
    return path


PYTHON_STUB = b"#!/bin/sh\nprintf '%s\\n' \"$@\" > \"$IVANKA_TEST_MARKER\"\n"


def _bundle(root, images=b"layers"):
    """A small bundle whose 'Python' is a shell stub that records its arguments."""
    root = Path(root)
    files = [("source.tar.gz", _targz(root / "s.tar.gz", {"benchmarks/x.py": b"x = 1\n"})),
             ("python.tar.gz", _targz(root / "p.tar.gz", {"python/bin/python3.13": PYTHON_STUB},
                                      links=[("python/bin/python3", "python3.13")])),
             ("minimap2", root / "mm2")]
    (root / "mm2").write_bytes(b"aligner")
    command = [sys.executable, "-c", f"import sys; sys.stdout.buffer.write({images!r})"]
    return bundle.write_bundle(root / "b.pyz", files, (command, dict(os.environ)), {
        "schema": launcher.SCHEMA, "commit": "c" * 40, "arms": {}, "aligner": {}})


class BundleTest(unittest.TestCase):
    def test_members_round_trip_with_their_digests(self):
        with tempfile.TemporaryDirectory() as root:
            written = _bundle(root)
            target = Path(root) / "b.pyz"
            manifest = launcher.read_manifest(target)
            self.assertEqual(manifest["members"], written["members"])
            self.assertEqual([m["name"] for m in manifest["members"]],
                             ["source.tar.gz", "python.tar.gz", "minimap2", "images.tar.gz"])
            images = launcher.copy_out(target, launcher.member(manifest, "images.tar.gz"),
                                       Path(root) / "i.tar.gz")
            self.assertEqual(gzip.decompress(images.read_bytes()), b"layers")
            self.assertTrue(os.access(target, os.X_OK))

    def test_the_images_of_an_earlier_bundle_are_reused_byte_for_byte(self):
        with tempfile.TemporaryDirectory() as root:
            old = _bundle(root)
            earlier = Path(root) / "old.pyz"
            (Path(root) / "b.pyz").rename(earlier)
            entry = bundle.images_member(earlier, {})
            files = [(m["name"], Path(root) / "mm2") for m in old["members"][2:3]]
            written = bundle.write_bundle(Path(root) / "new.pyz", files, ("bundle", earlier, entry),
                                          {"schema": launcher.SCHEMA, "commit": "d" * 40, "arms": {}})
            copied = launcher.member(written, "images.tar.gz")
            self.assertEqual((copied["size"], copied["sha256"]), (entry["size"], entry["sha256"]))
            images = launcher.copy_out(Path(root) / "new.pyz", copied, Path(root) / "i.tar.gz")
            self.assertEqual(gzip.decompress(images.read_bytes()), b"layers")
            with self.assertRaises(SystemExit):
                bundle.images_member(earlier, {"ivanka": "other"})

    def test_a_damaged_member_is_refused(self):
        with tempfile.TemporaryDirectory() as root:
            _bundle(root)
            target = Path(root) / "b.pyz"
            entry = launcher.member(launcher.read_manifest(target), "minimap2")
            data = bytearray(target.read_bytes())
            data[entry["offset"]] ^= 1
            target.write_bytes(bytes(data))
            with self.assertRaises(SystemExit):
                launcher.copy_out(target, entry, Path(root) / "out")
            self.assertFalse((Path(root) / "out").exists())

    def test_the_bundle_runs_with_the_hosts_python_and_hands_over(self):
        with tempfile.TemporaryDirectory() as root:
            _bundle(root)
            work, marker = Path(root) / "work", Path(root) / "marker"
            env = {**os.environ, "IVANKA_TEST_MARKER": str(marker)}
            for _ in range(2):  # the second run reuses what the first unpacked
                subprocess.run([sys.executable, str(Path(root) / "b.pyz"), "SAMPLES", "--work", str(work)],
                               env=env, check=True, cwd=root, capture_output=True)
            args = marker.read_text().split("\n")
            self.assertEqual(args[:4], ["-P", "-m", "benchmarks.blind.sandbox", "--bundle"])
            self.assertIn("SAMPLES", args)
            self.assertEqual((work / "bundle" / "minimap2").read_bytes(), b"aligner")
            self.assertTrue((work / "bundle" / "source" / "benchmarks" / "x.py").is_file())
            self.assertFalse((work / "bundle" / "images.tar.gz").exists())

    def test_archives_cannot_write_outside_their_folder(self):
        with tempfile.TemporaryDirectory() as root:
            for files, links in (({"../escape": b"x"}, ()), ({}, [("bin/link", "/etc/passwd")]),
                                 ({}, [("bin/link", "../../outside")])):
                archive = _targz(Path(root) / "bad.tar.gz", files, links)
                dest = Path(root) / "dest"
                dest.mkdir(exist_ok=True)
                with self.assertRaises(SystemExit):
                    launcher.safe_extract(archive, dest)


def _cgroup(path, procs="", controllers="cpu cpuset io memory pids", enabled=""):
    path.mkdir(parents=True, exist_ok=True)
    for name, text in (("cgroup.procs", procs), ("cgroup.controllers", controllers),
                       ("cgroup.subtree_control", enabled)):
        (path / name).write_text(text)
    return path


def _docker_archive(layer=b"layer-bytes", tamper=False):
    import hashlib
    diff = hashlib.sha256(layer).hexdigest()
    config = json.dumps({"rootfs": {"type": "layers", "diff_ids": ["sha256:" + diff]}}).encode()
    image = hashlib.sha256(config).hexdigest()
    files = {f"{diff}.tar": layer + (b"!" if tamper else b""), f"{image}.json": config,
             "manifest.json": json.dumps([{"Config": f"{image}.json", "RepoTags": None,
                                           "Layers": [f"{diff}.tar"]}]).encode()}
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return image, gzip.compress(raw.getvalue())


class ImageArchiveTest(unittest.TestCase):
    def test_every_image_and_layer_is_checked_by_digest(self):
        image, archive = _docker_archive()
        self.assertEqual(bundle.verify_image_archive(io.BytesIO(archive), [image]), [image])
        with self.assertRaises(SystemExit):
            bundle.verify_image_archive(io.BytesIO(archive), [image, "0" * 64])
        _, tampered = _docker_archive(tamper=True)
        with self.assertRaises(SystemExit):
            bundle.verify_image_archive(io.BytesIO(tampered), [image])

    def test_a_window_reads_only_its_member(self):
        handle = io.BytesIO(b"aaXYZbb")
        handle.seek(2)
        self.assertEqual(io.BufferedReader(bundle._Window(handle, 3)).read(), b"XYZ")


def _store(root, files):
    """A one-image overlay store with a tar-split record, as containers-storage keeps it."""
    import base64
    import hashlib
    root = Path(root)
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.GNU_FORMAT) as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    layer_tar = raw.getvalue()
    records, pos = [], 0
    with tarfile.open(fileobj=io.BytesIO(layer_tar)) as tar:
        for member in tar.getmembers():
            records.append({"type": 2, "payload": base64.b64encode(layer_tar[pos:member.offset_data]).decode()})
            data = files[member.name]
            records.append({"type": 1, "name": member.name, "size": len(data),
                            "payload": base64.b64encode(bundle.crc64(data)).decode()})
            pos = member.offset_data + len(data)
    records.append({"type": 2, "payload": base64.b64encode(layer_tar[pos:]).decode()})
    diff = "sha256:" + hashlib.sha256(layer_tar).hexdigest()
    config = json.dumps({"rootfs": {"type": "layers", "diff_ids": [diff]}}).encode()
    image = hashlib.sha256(config).hexdigest()
    (root / "overlay" / "L1" / "diff").mkdir(parents=True)
    for name, data in files.items():
        target = root / "overlay" / "L1" / "diff" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    (root / "overlay-layers").mkdir()
    with gzip.open(root / "overlay-layers" / "L1.tar-split.gz", "wt") as out:
        out.write("".join(json.dumps(r) + "\n" for r in records))
    (root / "overlay-layers" / "layers.json").write_text(json.dumps(
        [{"id": "L1", "diff-digest": diff, "diff-size": len(layer_tar)}]))
    (root / "overlay-images" / image).mkdir(parents=True)
    key = "=" + base64.b64encode(f"sha256:{image}".encode()).decode()
    (root / "overlay-images" / image / key).write_bytes(config)
    (root / "overlay-images" / "images.json").write_text(json.dumps(
        [{"id": image, "layer": "L1", "names": ["localhost/x:y"]}]))
    return image


class StoreExportTest(unittest.TestCase):
    FILES = {"a/keep.txt": b"kept" * 300, "a/gone.fastq": b"@r\nACGT\n+\nIIII\n"}

    def _export(self, store, image, missing=None):
        out = io.BytesIO()
        bundle.export_images(store, [image], out.write, missing)
        return gzip.compress(out.getvalue())

    def test_a_missing_file_is_taken_from_a_faithful_copy(self):
        with tempfile.TemporaryDirectory() as root:
            image = _store(Path(root) / "store", self.FILES)
            archive = self._export(Path(root) / "store", image)
            self.assertEqual(bundle.verify_image_archive(io.BytesIO(archive), [image]), [image])
            (Path(root) / "store" / "overlay" / "L1" / "diff" / "a" / "gone.fastq").unlink()
            with self.assertRaises(SystemExit):
                self._export(Path(root) / "store", image)
            copy = Path(root) / "missing" / "a" / "gone.fastq"
            copy.parent.mkdir(parents=True)
            copy.write_bytes(b"@r\nACGT\n+\nIIII!")  # same size, other bytes
            with self.assertRaises(SystemExit):
                self._export(Path(root) / "store", image, Path(root) / "missing")
            copy.write_bytes(self.FILES["a/gone.fastq"])
            again = self._export(Path(root) / "store", image, Path(root) / "missing")
            self.assertEqual(bundle.verify_image_archive(io.BytesIO(again), [image]), [image])

    def test_a_layer_is_read_from_an_alternate_store_that_holds_it(self):
        with tempfile.TemporaryDirectory() as root:
            image = _store(Path(root) / "store", self.FILES)
            _store(Path(root) / "backup", self.FILES)
            # The primary store lost a file; the alternate still has the layer whole.
            (Path(root) / "store" / "overlay" / "L1" / "diff" / "a" / "gone.fastq").unlink()
            out = io.BytesIO()
            bundle.export_images(Path(root) / "store", [image], out.write,
                                 alternates=[Path(root) / "backup", Path(root) / "absent"])
            archive = gzip.compress(out.getvalue())
            self.assertEqual(bundle.verify_image_archive(io.BytesIO(archive), [image]), [image])
            # A changed file in the alternate still fails the layer's digest.
            (Path(root) / "backup" / "overlay" / "L1" / "diff" / "a" / "keep.txt").write_bytes(b"x" * 1200)
            with self.assertRaises(SystemExit):
                bundle.export_images(Path(root) / "store", [image], io.BytesIO().write,
                                     alternates=[Path(root) / "backup"])

    def test_crc64_matches_go_iso(self):
        # Go: crc64.Checksum([]byte("123456789"), crc64.MakeTable(crc64.ISO))
        self.assertEqual(bundle.crc64(b"123456789").hex(), "b90956c775a41001")


class DelegationTest(unittest.TestCase):
    def test_the_benchmark_host_layout_is_used_as_it_is(self):
        with tempfile.TemporaryDirectory() as mount:
            mount = _cgroup(Path(mount), enabled=" ".join(sandbox.CONTROLLERS))
            _cgroup(mount / "ordinary", procs="1\n")
            self.assertEqual(sandbox.delegated_root(mount, uid=os.geteuid(), own="/ordinary"), mount)

    def test_a_fresh_namespace_root_gets_an_ordinary_leaf_and_controllers(self):
        with tempfile.TemporaryDirectory() as mount:
            mount = _cgroup(Path(mount), procs="4242\n")
            self.assertEqual(sandbox.delegated_root(mount, uid=os.geteuid(), own="/"), mount)
            self.assertEqual((mount / "ordinary" / "cgroup.procs").read_text(), "4242")
            self.assertEqual(sandbox._names(mount / "cgroup.subtree_control"), set(sandbox.CONTROLLERS))

    def test_missing_controllers_are_named(self):
        with tempfile.TemporaryDirectory() as mount:
            mount = _cgroup(Path(mount), controllers="cpu memory pids")
            with self.assertRaises(sandbox.Problem) as caught:
                sandbox.delegated_root(mount, uid=os.geteuid(), own="/")
            self.assertIn("cpuset, io", str(caught.exception))

    def test_any_other_cgroup_needs_a_namespace_of_its_own(self):
        with tempfile.TemporaryDirectory() as mount:
            mount = _cgroup(Path(mount))
            _cgroup(mount / "user.slice" / "session.scope")
            # The counters are pinned to /sys/fs/cgroup as the namespace root.
            self.assertIsNone(sandbox.delegated_root(mount, uid=os.geteuid(), own="/user.slice/session.scope"))
            self.assertIsNone(sandbox.delegated_root(mount, uid=os.geteuid() + 1, own="/"))

    def test_the_sudo_rerun_keeps_the_bundled_python_and_arguments(self):
        command = sandbox.namespace_command(["S", "--work", "W"], 1000)
        self.assertEqual(command[:2], ["sudo", "env"])
        self.assertEqual(command[-6:], ["benchmarks.blind.sandbox", "--as-user", "1000", "S", "--work", "W"])

    def test_the_perf_setting_is_named_with_its_root_fix(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / "p").write_text("2\n")
            with self.assertRaises(sandbox.Problem) as caught:
                sandbox.check_perf_setting(Path(root) / "p")
            self.assertIn("sysctl -w kernel.perf_event_paranoid=0", caught.exception.root)
            (Path(root) / "p").write_text("0\n")
            sandbox.check_perf_setting(Path(root) / "p")


class ChecksTest(unittest.TestCase):
    def test_sample_folders_are_checked_before_anything_runs(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(sandbox.Problem):
                sandbox.check_samples(Path(root))
            (Path(root) / "a").mkdir()
            (Path(root) / "a" / "x_R1_001.fastq.gz").write_bytes(b"1")
            with self.assertRaises(sandbox.Problem):
                sandbox.check_samples(Path(root))
            (Path(root) / "a" / "x_R2_001.fastq.gz").write_bytes(b"2")
            self.assertEqual(sandbox.check_samples(Path(root)), 1)

    def test_only_the_frozen_rival_images_are_accepted(self):
        from benchmarks.assembler_bench.frozen_contract import IMAGES
        arms = {"ivanka": "f" * 64, **{a: IMAGES[a] for a in ("iva", "abyss", "haploflow",
                                                              "megahit", "spades", "velvet")}}
        self.assertEqual(sandbox.check_arms({"arms": arms}), arms)
        with self.assertRaises(sandbox.Problem):
            sandbox.check_arms({"arms": {**arms, "iva": "0" * 64}})
        with self.assertRaises(sandbox.Problem):
            sandbox.check_arms({"arms": {k: v for k, v in arms.items() if k != "velvet"}})

    def test_the_export_names_the_bundles_commit_without_git(self):
        with tempfile.TemporaryDirectory() as run:
            doc = hidden_export.provenance(run, Namespace(source_commit="a" * 40, aligner_sha256="s",
                                                          aligner_version="v"))
        self.assertEqual(doc["source_commit"], "a" * 40)
        json.dumps(doc)

    def test_the_builder_names_the_hidden_runs_arms(self):
        from benchmarks.blind import hidden_run
        self.assertEqual(bundle.ARMS, hidden_run.ARMS)

    def test_the_launcher_uses_only_the_standard_library(self):
        import ast
        tree = ast.parse(Path(launcher.__file__).read_text())
        names = {alias.name.split(".")[0] for node in ast.walk(tree)
                 if isinstance(node, ast.Import) for alias in node.names}
        names |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
        self.assertLessEqual(names, set(sys.stdlib_module_names))


if __name__ == "__main__":
    unittest.main()
