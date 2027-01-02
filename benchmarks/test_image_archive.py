"""Exact docker-archives rebuilt from a podman store (benchmarks/durable/image_archive.py)."""
import gzip
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

from benchmarks.durable import image_archive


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
        self.assertEqual(image_archive.verify_image_archive(io.BytesIO(archive), [image]), [image])
        with self.assertRaises(SystemExit):
            image_archive.verify_image_archive(io.BytesIO(archive), [image, "0" * 64])
        _, tampered = _docker_archive(tamper=True)
        with self.assertRaises(SystemExit):
            image_archive.verify_image_archive(io.BytesIO(tampered), [image])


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
                            "payload": base64.b64encode(image_archive.crc64(data)).decode()})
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
        image_archive.export_images(store, [image], out.write, missing)
        return gzip.compress(out.getvalue())

    def test_a_missing_file_is_taken_from_a_faithful_copy(self):
        with tempfile.TemporaryDirectory() as root:
            image = _store(Path(root) / "store", self.FILES)
            archive = self._export(Path(root) / "store", image)
            self.assertEqual(image_archive.verify_image_archive(io.BytesIO(archive), [image]), [image])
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
            self.assertEqual(image_archive.verify_image_archive(io.BytesIO(again), [image]), [image])

    def test_a_layer_is_read_from_an_alternate_store_that_holds_it(self):
        with tempfile.TemporaryDirectory() as root:
            image = _store(Path(root) / "store", self.FILES)
            _store(Path(root) / "backup", self.FILES)
            # The primary store lost a file; the alternate still has the layer whole.
            (Path(root) / "store" / "overlay" / "L1" / "diff" / "a" / "gone.fastq").unlink()
            out = io.BytesIO()
            image_archive.export_images(Path(root) / "store", [image], out.write,
                                 alternates=[Path(root) / "backup", Path(root) / "absent"])
            archive = gzip.compress(out.getvalue())
            self.assertEqual(image_archive.verify_image_archive(io.BytesIO(archive), [image]), [image])
            # A changed file in the alternate still fails the layer's digest.
            (Path(root) / "backup" / "overlay" / "L1" / "diff" / "a" / "keep.txt").write_bytes(b"x" * 1200)
            with self.assertRaises(SystemExit):
                image_archive.export_images(Path(root) / "store", [image], io.BytesIO().write,
                                     alternates=[Path(root) / "backup"])

    def test_crc64_matches_go_iso(self):
        # Go: crc64.Checksum([]byte("123456789"), crc64.MakeTable(crc64.ISO))
        self.assertEqual(image_archive.crc64(b"123456789").hex(), "b90956c775a41001")


if __name__ == "__main__":
    unittest.main()
