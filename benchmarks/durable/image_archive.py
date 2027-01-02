"""Exact docker-archives of benchmark images, rebuilt from a podman store.

``podman save`` refuses a layer whose folder lost files that its tar-split
record names (the frozen images lost 63 test files that way). These helpers
rebuild each layer's exact tar from its tar-split record, taking a missing
file from a recovered copy only when it matches the record's size and CRC64,
and check every layer against its digest, so the archive loads back to
exactly the same image IDs on any host.

Used by benchmarks/durable/campaign.py to fill the fast-disk store, and to
make the archive that another host (the hidden-sample host) loads.
"""
import hashlib
import io
import json
import tarfile
from functools import partial
from pathlib import Path

BLOCK = 1 << 20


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
        raise SystemExit("the image archive does not hold exactly the expected images")
    return sorted(found)


def main(argv=None):
    """Write a gzipped docker-archive of IMAGES from STORE to OUT and check it."""
    import argparse
    import gzip
    import os
    p = argparse.ArgumentParser(description=main.__doc__)
    p.add_argument("store")
    p.add_argument("out")
    p.add_argument("images", nargs="+")
    p.add_argument("--missing-files", default=None)
    p.add_argument("--alternate", action="append", default=[])
    a = p.parse_args(argv)
    partial_out = a.out + ".partial"
    with open(partial_out, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as sink:
        export_images(a.store, a.images, sink.write, a.missing_files, a.alternate)
    with open(partial_out, "rb") as stream:
        held = verify_image_archive(stream, a.images)
    os.rename(partial_out, a.out)
    print(json.dumps({"archive": a.out, "images": held}))


if __name__ == "__main__":
    main()
