"""Build the one-file blind-test bundle on the benchmark host.

    python -m benchmarks.blind.bundle OUT.pyz [--candidate IMAGE_ID] [--storage-conf CONF]

The bundle carries everything the sandbox host needs besides podman and the
secret samples: this source tree at the current commit, a relocatable
CPython with the benchmark requirements installed, the pinned soft-clip
aligner, and the seven images of a hidden run (the candidate's Ivanka image
and the six frozen rivals of `frozen_contract.IMAGES`) in one podman
archive, whose layers each image shares are stored once. Every member's
SHA-256 is in the bundle's manifest and is checked on the sandbox host.

The candidate defaults to the last measured build (`measured_builds.json`).
The source tree must be clean, so the bundle names exactly one commit.
Copy the bundle to the sandbox host and run it there:

    python3 OUT.pyz SECRET_SAMPLES
"""
import argparse
import hashlib
import io
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
import zipfile
import zlib
from datetime import datetime, timezone
from functools import partial
from pathlib import Path

from benchmarks.assembler_bench.frozen_contract import IMAGES
from benchmarks.blind import launcher

REPO = Path(__file__).resolve().parents[2]
SHEBANG = b"#!/usr/bin/env python3\n"
# Relocatable CPython (python-build-standalone), the CI's minor version.
PYTHON = {
    "url": "https://github.com/astral-sh/python-build-standalone/releases/download/20261215/"
           "cpython-3.13.18%2B20261215-x86_64-unknown-linux-gnu-install_only.tar.gz",
    "sha256": "f047c0214cc4e037b2189b0d48be9e499bb51d8342fe981d4584b2e1414f9740",
    "version": "3.13.18",
}
# The upstream release binary of the open benchmark's aligner version.
MINIMAP2 = {
    "url": "https://github.com/lh3/minimap2/releases/download/v2.28/minimap2-2.28_x64-linux.tar.bz2",
    "sha256": "51f2cf0e486d0f9f88ace1aa58fdc56571382a676ea0889ae607301c60693377",
    "member": "minimap2-2.28_x64-linux/minimap2",
    "binary_sha256": "56e910107685c2448c5b673e094098bfdf70472bfa46f0b38c617edb8438e0dd",
    "version": "2.28-r1209",
}
# hidden_run.ARMS, kept here so the builder runs without the benchmark
# requirements (hidden_run imports Biopython); a test keeps them equal.
ARMS = ("ivanka", "iva", "abyss", "haploflow", "megahit", "spades", "velvet")
REQUIREMENTS = ("benchmarks/requirements.txt", "benchmarks/requirements-acceleration.txt")
# Left out of the bundled Python: mappy 2.31 has no wheel for CPython 3.13,
# and only benchmarks/acceptance.py imports it, never the hidden run or export.
WITHOUT = ("mappy",)
BLOCK = 1 << 20


def git(*args):
    return subprocess.check_output(["git", "-C", str(REPO), *args], text=True).strip()


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(partial(handle.read, BLOCK), b""):
            digest.update(block)
    return digest.hexdigest()


def fetch(pin, cache):
    """Download a pinned file once into cache; refuse it unless its SHA-256 matches."""
    target = Path(cache) / pin["url"].rsplit("/", 1)[1].replace("%2B", "+")
    if not target.is_file() or sha256_file(target) != pin["sha256"]:
        partial = target.with_name(target.name + ".partial")
        with urllib.request.urlopen(pin["url"], timeout=120) as response, open(partial, "wb") as out:
            shutil.copyfileobj(response, out, BLOCK)
        if sha256_file(partial) != pin["sha256"]:
            partial.unlink()
            raise SystemExit(f"download differs from its pin: {pin['url']}")
        os.replace(partial, target)
    return target


def last_measured_build():
    doc = json.loads((REPO / "benchmarks" / "measured_builds.json").read_text())
    return doc["builds"][-1]["identity"]


def layers(env, image):
    out = subprocess.check_output(["podman", "image", "inspect", image], env=env)
    return json.loads(out)[0]["RootFS"]["Layers"]


def check_images(env, arms):
    for arm, image in arms.items():
        found = subprocess.run(["podman", "image", "inspect", "--format", "{{.Id}}", image], env=env,
                               capture_output=True, text=True).stdout.strip()
        if found != image:
            raise SystemExit(f"the {arm} image {image[:12]} is not in this podman store")
    base = layers(env, IMAGES["ivanka"])
    if layers(env, arms["ivanka"])[:len(base)] != base:
        raise SystemExit("the candidate image is not an overlay on the frozen Ivanka image")


def build_python(cache, scratch):
    """The relocatable CPython with the benchmark requirements, as one tar.gz."""
    root = Path(scratch) / "python-root"
    root.mkdir()
    launcher.safe_extract(fetch(PYTHON, cache), root)
    python = root / "python" / "bin" / "python3"
    wanted = Path(scratch) / "requirements.txt"
    wanted.write_text("".join(line for requirement in REQUIREMENTS
                              for line in (REPO / requirement).read_text().splitlines(keepends=True)
                              if line.split("==")[0].strip() not in WITHOUT))
    command = [str(python), "-m", "pip", "install", "--no-cache-dir", "--disable-pip-version-check",
               "--no-warn-script-location", "--quiet", "--only-binary=:all:", "-r", str(wanted)]
    subprocess.run(command, check=True, env={**os.environ, "PYTHONNOUSERSITE": "1"})
    check = "import Bio, numpy, parasail, scipy; print(Bio.__version__, numpy.__version__)"
    subprocess.run([str(python), "-I", "-c", check], check=True, stdout=subprocess.DEVNULL)
    archive = Path(scratch) / "python.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(root / "python", arcname="python")
    return archive


def build_minimap2(cache, scratch):
    with tarfile.open(fetch(MINIMAP2, cache), "r:bz2") as tar:
        data = tar.extractfile(MINIMAP2["member"]).read()
    if hashlib.sha256(data).hexdigest() != MINIMAP2["binary_sha256"]:
        raise SystemExit("the aligner binary differs from its pin")
    target = Path(scratch) / "minimap2"
    target.write_bytes(data)
    target.chmod(0o755)
    version = subprocess.check_output([str(target), "--version"], text=True).strip()
    if version != MINIMAP2["version"]:
        raise SystemExit("the aligner reports another version: " + version)
    return target


def build_source(commit, scratch):
    archive = Path(scratch) / "source.tar.gz"
    with open(archive, "wb") as out:
        subprocess.run(["git", "-C", str(REPO), "archive", "--format=tar.gz", commit], stdout=out,
                       check=True)
    return archive


def append_file(out, name, path):
    """Copy a file into the bundle; return its manifest entry."""
    offset, digest, size = out.tell(), hashlib.sha256(), 0
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(BLOCK), b""):
            out.write(block)
            digest.update(block)
            size += len(block)
    return {"name": name, "offset": offset, "size": size, "sha256": digest.hexdigest()}


def append_stream(out, name, command, env, level=6):
    """Gzip a command's standard output into the bundle as it is produced."""
    offset, digest, size = out.tell(), hashlib.sha256(), 0
    packer = zlib.compressobj(level, zlib.DEFLATED, 31)  # gzip framing
    with subprocess.Popen(command, env=env, stdout=subprocess.PIPE) as child:
        for block in iter(lambda: child.stdout.read(BLOCK), b""):
            packed = packer.compress(block)
            out.write(packed)
            digest.update(packed)
            size += len(packed)
    if child.returncode != 0:
        raise SystemExit(f"{command[0]} {command[1]} failed (exit {child.returncode})")
    packed = packer.flush()
    out.write(packed)
    digest.update(packed)
    size += len(packed)
    return {"name": name, "offset": offset, "size": size, "sha256": digest.hexdigest()}


def verify_image_archive(stream, expected):
    """Check a gzipped docker-archive without storing it: every image and every layer.

    Each image's config must hash to an expected image ID, and each of its
    layer files to the config's diff_id at that position, so the archive
    loads back to exactly these images.
    """
    digests, small = {}, {}
    with tarfile.open(fileobj=stream, mode="r|gz") as tar:
        for info in tar:
            if not info.isfile():
                continue
            digest, handle = hashlib.sha256(), tar.extractfile(info)
            keep = info.size <= 1 << 22
            data = []
            for block in iter(partial(handle.read, BLOCK), b""):
                digest.update(block)
                if keep:
                    data.append(block)
            digests[info.name] = digest.hexdigest()
            if keep:
                small[info.name] = b"".join(data)
    found = set()
    for entry in json.loads(small["manifest.json"]):
        image = digests[entry["Config"]]
        diff_ids = json.loads(small[entry["Config"]])["rootfs"]["diff_ids"]
        layers = ["sha256:" + digests[name] for name in entry["Layers"]]
        if layers != diff_ids:
            raise SystemExit(f"image {image[:12]}: a layer in the archive differs from its config")
        found.add(image)
    if found != set(expected):
        raise SystemExit("the image archive does not hold exactly the seven images")
    return sorted(found)


def append_member(out, name, bundle, entry):
    """Copy an earlier bundle's member byte for byte, checking its SHA-256."""
    offset = out.tell()
    launcher.stream(bundle, entry, out.write)
    return {"name": name, "offset": offset, "size": entry["size"], "sha256": entry["sha256"]}


def images_member(bundle, arms):
    """The images member of an earlier bundle that holds exactly these seven images."""
    manifest = launcher.read_manifest(bundle)
    if manifest.get("arms") != arms:
        raise SystemExit(f"{bundle} holds other images than this bundle needs: {manifest.get('arms')}")
    return launcher.member(manifest, "images.tar.gz")


def write_bundle(target, files, images, manifest):
    """files: [(name, path)]; images: (command, env), a callable, ("bundle", path, entry)
    or None. Writes target atomically."""
    target = Path(target)
    partial = target.with_name(target.name + ".partial")
    with open(partial, "wb") as out:
        out.write(SHEBANG)
        members = [append_file(out, name, path) for name, path in files]
        if callable(images):
            members.append(append_gzip(out, "images.tar.gz", images))
        elif isinstance(images, tuple) and images[0] == "bundle":
            members.append(append_member(out, "images.tar.gz", images[1], images[2]))
        elif images is not None:
            members.append(append_stream(out, "images.tar.gz", *images))
        manifest = {**manifest, "members": members}
        zipped = io.BytesIO()
        with zipfile.ZipFile(zipped, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("__main__.py", Path(launcher.__file__).read_text())
            archive.writestr("manifest.json", json.dumps(manifest, indent=1, sort_keys=True) + "\n")
        out.write(zipped.getvalue())
    partial.chmod(0o755)
    os.replace(partial, target)
    return manifest


# --- images straight from a containers-storage overlay store ---------------
#
# `podman save` refuses a layer when a file its tar-split record names is
# gone from the layer's folder. The exporter below rebuilds each layer's
# exact tar from that record, taking any missing file from a folder of
# recovered copies (each checked against the record's size and CRC64), and
# refuses any layer whose SHA-256 is not its diff_id.

def _crc64_table():
    table = []
    for i in range(256):
        crc = i
        for _ in range(8):
            crc = (crc >> 1) ^ 0xD800000000000000 if crc & 1 else crc >> 1
        table.append(crc)
    return table


CRC64_ISO = _crc64_table()


def crc64(data):
    """Go's hash/crc64 with the ISO table, as tar-split records it."""
    crc = 0xFFFFFFFFFFFFFFFF
    for byte in data:
        crc = CRC64_ISO[(crc ^ byte) & 0xFF] ^ (crc >> 8)
    return (crc ^ 0xFFFFFFFFFFFFFFFF).to_bytes(8, "big")


def layer_chunks(store, layer, missing=None):
    """The exact uncompressed tar of one layer, in pieces."""
    import base64
    import gzip
    root = Path(store) / "overlay" / layer["id"] / "diff"
    with gzip.open(Path(store) / "overlay-layers" / f"{layer['id']}.tar-split.gz", "rt") as records:
        for line in records:
            entry = json.loads(line)
            if entry["type"] == 2:
                yield base64.b64decode(entry["payload"])
                continue
            size = entry.get("size") or 0
            if size == 0:
                continue
            name = base64.b64decode(entry["name_raw"]).decode("utf-8", "surrogateescape") \
                if entry.get("name_raw") else entry["name"]
            path = root / os.path.normpath(name)
            if not path.is_file():
                if missing is None:
                    raise SystemExit(f"layer {layer['id'][:12]}: {name} is gone from the store; "
                                     "pass a recovered copy with --missing-files")
                path = Path(missing) / os.path.normpath(name)
                data = path.read_bytes() if path.is_file() else b""
                if len(data) != size or base64.b64encode(crc64(data)).decode() != entry["payload"]:
                    raise SystemExit(f"layer {layer['id'][:12]}: no faithful copy of {name}")
                yield data
                continue
            with open(path, "rb") as handle:
                left = size
                while left:
                    block = handle.read(min(BLOCK, left))
                    if not block:
                        raise SystemExit(f"layer {layer['id'][:12]}: {name} is shorter than its record")
                    left -= len(block)
                    yield block


def image_records(store, image_id):
    """(config bytes, names, layers from the bottom) of one image in the store."""
    import base64
    store = Path(store)
    image = next(i for i in json.loads((store / "overlay-images" / "images.json").read_text())
                 if i["id"] == image_id)
    key = "=" + base64.b64encode(f"sha256:{image_id}".encode()).decode()
    config = (store / "overlay-images" / image_id / key).read_bytes()
    if hashlib.sha256(config).hexdigest() != image_id:
        raise SystemExit(f"image {image_id[:12]}: its config does not hash to its ID")
    layers = {l["id"]: l for l in json.loads((store / "overlay-layers" / "layers.json").read_text())}
    chain, top = [], image["layer"]
    while top:
        chain.append(layers[top])
        top = layers[top].get("parent")
    return config, image.get("names") or [], chain[::-1]


class _Chunks(io.RawIOBase):
    """A file-like reader over an iterator of byte chunks, hashing as it goes."""

    def __init__(self, chunks):
        self.chunks, self.rest = iter(chunks), b""
        self.digest, self.length = hashlib.sha256(), 0

    def readable(self):
        return True

    def readinto(self, buffer):
        while not self.rest:
            try:
                self.rest = next(self.chunks)
            except StopIteration:
                return 0
        n = min(len(buffer), len(self.rest))
        buffer[:n], self.rest = self.rest[:n], self.rest[n:]
        self.digest.update(buffer[:n])
        self.length += n
        return n


def _alternate_stores(alternates):
    """(store, {layer id: record}) for each readable alternate store."""
    found = []
    for alt in alternates or ():
        alt = Path(alt)
        try:
            rows = json.loads((alt / "overlay-layers" / "layers.json").read_text())
        except (OSError, ValueError):
            continue
        found.append((alt, {row["id"]: row for row in rows}))
    return found


def _layer_source(store, layer, alternates):
    """The store to read this layer from: an alternate holding the same layer
    (same ID and digest, with its tar-split record and folder), else store.
    Whichever is read, the rebuilt layer must still hash to its digest."""
    for alt, rows in alternates:
        row = rows.get(layer["id"])
        if (row is not None and row.get("diff-digest") == layer["diff-digest"]
                and row.get("diff-size") == layer["diff-size"]
                and (alt / "overlay-layers" / f"{layer['id']}.tar-split.gz").is_file()
                and (alt / "overlay" / layer["id"] / "diff").is_dir()):
            return alt
    return store


def export_images(store, image_ids, sink, missing=None, alternates=None):
    """Write a docker-archive of the images to sink(bytes), each layer once.

    alternates: other stores (for example a read-only backup on a faster
    disk) to read a layer from when they hold the very same layer."""
    alternates = _alternate_stores(alternates)
    class Writer:
        def write(self, data):
            sink(bytes(data))
            return len(data)

    manifest, written = [], set()
    with tarfile.open(fileobj=Writer(), mode="w|", format=tarfile.GNU_FORMAT) as tar:
        for image_id in image_ids:
            config, names, chain = image_records(store, image_id)
            diff_ids = json.loads(config)["rootfs"]["diff_ids"]
            if [l["diff-digest"] for l in chain] != diff_ids:
                raise SystemExit(f"image {image_id[:12]}: its layers differ from its config")
            for layer in chain:
                name = layer["diff-digest"].split(":")[1] + ".tar"
                if name in written:
                    continue
                info = tarfile.TarInfo(name)
                info.size = layer["diff-size"]
                reader = _Chunks(layer_chunks(_layer_source(store, layer, alternates), layer, missing))
                tar.addfile(info, io.BufferedReader(reader, BLOCK))
                if reader.rest or next(reader.chunks, None) is not None or reader.length != info.size \
                        or "sha256:" + reader.digest.hexdigest() != layer["diff-digest"]:
                    raise SystemExit(f"layer {layer['id'][:12]} does not rebuild to its digest")
                written.add(name)
            info = tarfile.TarInfo(image_id + ".json")
            info.size = len(config)
            tar.addfile(info, io.BytesIO(config))
            manifest.append({"Config": image_id + ".json", "RepoTags": names,
                             "Layers": [l["diff-digest"].split(":")[1] + ".tar" for l in chain]})
        data = json.dumps(manifest).encode()
        info = tarfile.TarInfo("manifest.json")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))


def append_gzip(out, name, produce, level=6):
    """Gzip what produce(sink) emits into the bundle as it is produced."""
    offset, digest, size = out.tell(), hashlib.sha256(), 0
    packer = zlib.compressobj(level, zlib.DEFLATED, 31)

    def put(packed):
        nonlocal size
        out.write(packed)
        digest.update(packed)
        size += len(packed)

    produce(lambda block: put(packer.compress(block)))
    put(packer.flush())
    return {"name": name, "offset": offset, "size": size, "sha256": digest.hexdigest()}


class _Window(io.RawIOBase):
    """A read-only view of `size` bytes from a file's current position."""

    def __init__(self, handle, size):
        self.handle, self.left = handle, size

    def readable(self):
        return True

    def readinto(self, buffer):
        data = self.handle.read(min(len(buffer), self.left))
        buffer[:len(data)] = data
        self.left -= len(data)
        return len(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("out", type=Path, help="the bundle file to write, e.g. ivanka-blind.pyz")
    parser.add_argument("--candidate", help="the candidate's Ivanka image ID (default: the last measured build)")
    parser.add_argument("--storage-conf", type=Path, help="podman storage.conf holding the seven images")
    parser.add_argument("--store", type=Path,
                        help="read the images straight from this containers-storage overlay store "
                             "instead of podman save (exact layers rebuilt from their tar-split records)")
    parser.add_argument("--missing-files", type=Path,
                        help="with --store: recovered copies of files gone from a layer's folder, by path "
                             "inside the layer; each must match its record's size and CRC64")
    parser.add_argument("--images-from", type=Path,
                        help="copy the image archive from an earlier bundle that holds exactly the same "
                             "seven images (its digest is checked, and the archive is verified again)")
    parser.add_argument("--without-images", action="store_true",
                        help="leave the images out (a test bundle for a host whose store has them)")
    parser.add_argument("--cache", type=Path, default=Path.home() / ".cache" / "ivanka-blind",
                        help="where the pinned downloads are kept")
    args = parser.parse_args()
    if git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("the source tree has uncommitted changes; the bundle must name one commit")
    commit = git("rev-parse", "HEAD")
    candidate = args.candidate or last_measured_build()
    arms = {"ivanka": candidate, **{arm: IMAGES[arm] for arm in ARMS if arm != "ivanka"}}
    env = {k: v for k, v in os.environ.items() if not k.startswith("CONTAINERS_")}
    if args.storage_conf is not None:
        env["CONTAINERS_STORAGE_CONF"] = str(args.storage_conf.resolve())
    if args.images_from is not None:
        if args.store is not None or args.without_images:
            parser.error("--images-from takes the images from the earlier bundle alone")
        earlier = images_member(args.images_from.resolve(), arms)
    else:
        check_images(env, arms)
    args.cache.mkdir(parents=True, exist_ok=True)
    out = args.out.resolve()
    with tempfile.TemporaryDirectory(prefix=".ivanka-bundle-", dir=out.parent) as scratch:
        print("source, Python and aligner ...", flush=True)
        files = [("source.tar.gz", build_source(commit, scratch)),
                 ("python.tar.gz", build_python(args.cache, scratch)),
                 ("minimap2", build_minimap2(args.cache, scratch))]
        print("saving the seven images (shared layers once) ...", flush=True)
        save = ["podman", "save", "--multi-image-archive", "--format", "docker-archive",
                *arms.values()]
        if args.without_images:
            images = None
        elif args.images_from is not None:
            images = ("bundle", args.images_from.resolve(), earlier)
        elif args.store is not None:
            def images(sink):
                export_images(args.store, list(arms.values()), sink, args.missing_files)
        else:
            images = (save, env)
        manifest = write_bundle(out, files, images, {
            "schema": launcher.SCHEMA, "commit": commit, "arms": arms,
            "aligner": {"sha256": MINIMAP2["binary_sha256"], "version": MINIMAP2["version"],
                        "source": MINIMAP2["url"]},
            "python": {"version": PYTHON["version"], "source": PYTHON["url"], "sha256": PYTHON["sha256"]},
            "created": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    if not args.without_images:
        print("checking the image archive in the bundle ...", flush=True)
        entry = launcher.member(manifest, "images.tar.gz")
        with open(out, "rb") as handle:
            handle.seek(entry["offset"])
            verify_image_archive(_Window(handle, entry["size"]), arms.values())
    size = out.stat().st_size
    print(json.dumps({"bundle": str(out), "bytes": size, "sha256": sha256_file(out), "commit": commit,
                      "candidate": candidate, "members": [m["name"] for m in manifest["members"]]}))
    print(f"On the sandbox host: python3 {out.name} SECRET_SAMPLES")


if __name__ == "__main__":
    main()
