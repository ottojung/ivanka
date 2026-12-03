"""Publish a checked Assembler Bench snapshot using an existing Skrynia grant.

The deployed legacy per-object-capability service cannot authorize arbitrary
new keys using an existing credential. Fail closed before any mutation unless
the authenticated grant-list API and public browser GET contract are present.
Never issue new grants/capabilities, use public-write, or transmit credentials
to the browser.
"""
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import skrynia_snapshot as snapshot

ORIGIN = "https://ottojung.github.io"
MAX_RESPONSE = snapshot.CHUNK_BYTES + 1


class PublicationError(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Store:
    def __init__(self, base, token, *, origin=ORIGIN):
        parts = urlsplit(base)
        if (parts.scheme != "https" or parts.netloc != "vau.place" or parts.username
                or parts.password or parts.query or parts.fragment
                or parts.path.rstrip("/") not in ("/_skrynia", "/a/_skrynia")
                or not token or any(c in token for c in "\r\n")):
            raise PublicationError("invalid existing Skrynia configuration")
        self.base = base.rstrip("/")
        self.token = token
        self.origin = origin
        self.opener = build_opener(NoRedirect())

    def request(self, method, path, *, payload=None, authenticated=False, expected_sha=None):
        headers = {"Accept-Encoding": "identity"}
        if authenticated:
            headers["Authorization"] = "Bearer " + self.token
        else:
            headers["Origin"] = self.origin
            headers["Cache-Control"] = "no-cache"
        if payload is not None:
            headers["Content-Type"] = "application/octet-stream"
        if expected_sha is not None:
            headers["X-Skrynia-If-SHA256"] = expected_sha
        request = Request(self.base + path, data=payload, headers=headers, method=method)
        try:
            response = self.opener.open(request, timeout=60)
        except HTTPError as exc:
            response = exc
        except OSError:
            raise PublicationError("Skrynia request failed") from None
        with response:
            status = response.code
            # Never include response bodies, credentials, or URL in errors.
            body = response.read(MAX_RESPONSE + 1)
            if len(body) > MAX_RESPONSE:
                raise PublicationError("unexpected oversized Skrynia response")
            return status, response.headers, body

    def get(self, key):
        status, headers, body = self.request("GET", "/store/" + quote(key, safe=""))
        if status in (200, 404) and headers.get("Access-Control-Allow-Origin") not in ("*", self.origin):
            raise PublicationError("public store GET lacks Pages CORS permission")
        if status not in (200, 404):
            raise PublicationError(f"public store GET HTTP {status}")
        return None if status == 404 else body

    def preflight(self, prefix):
        if not snapshot.PREFIX.fullmatch(prefix):
            raise PublicationError("invalid publication key")
        # Read-only API discrimination: legacy server cannot pass this grant-list check.
        query = urlencode({"locations": prefix+"*", "limit": 1})
        status, _, body = self.request("GET", "/store?" + query, authenticated=True)
        if status != 200:
            raise PublicationError(f"existing grant-list preflight HTTP {status}; no writes attempted")
        try:
            listing = json.loads(body)
            keys = listing["keys"]
            if not isinstance(keys, list) or any(not isinstance(k, str) or not k.startswith(prefix) for k in keys):
                raise ValueError("invalid keys")
        except (ValueError, TypeError, KeyError):
            raise PublicationError("grant-list protocol mismatch; no writes attempted") from None
        return self.get(prefix)

    def create(self, key, payload):
        status, _, _ = self.request("POST", "/store/" + quote(key, safe=""),
                                    payload=payload, authenticated=True)
        if status not in (201, 409):
            raise PublicationError(f"authenticated object creation HTTP {status}")
        return status

    def replace(self, key, previous, payload):
        status, _, _ = self.request("PUT", "/store/" + quote(key, safe=""),
                                    payload=payload, authenticated=True,
                                    expected_sha=hashlib.sha256(previous).hexdigest())
        if status != 200:
            raise PublicationError(f"conditional manifest replacement HTTP {status}")


def manifest_assets(manifest_bytes, prefix):
    if not snapshot.PREFIX.fullmatch(prefix):
        raise PublicationError("invalid publication key")
    try:
        manifest = json.loads(manifest_bytes)
        assets = manifest["assets"]
        if manifest.get("schema") != snapshot.SCHEMA or set(assets) != set(snapshot.ASSETS):
            raise ValueError("schema")
        for asset in assets.values():
            sha, size, chunks = asset["sha256"], asset["bytes"], asset["chunks"]
            if (asset.get("encoding") != "gzip" or not valid_sha(sha)
                    or type(size) is not int or not 0 < size <= snapshot.MAX_DECODED_BYTES
                    or not isinstance(chunks, list) or not 0 < len(chunks) <= 256):
                raise ValueError("asset")
            for part in chunks:
                digest, count = part["sha256"], part["bytes"]
                if (not valid_sha(digest) or part["key"] != prefix+"."+digest
                        or type(count) is not int or not 0 < count <= snapshot.CHUNK_BYTES):
                    raise ValueError("chunk")
        return assets
    except (KeyError, ValueError, TypeError, AttributeError):
        raise PublicationError("invalid benchmark store manifest") from None


def valid_sha(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def restore_snapshot(store, manifest_bytes, prefix, site):
    """Restore the precise previous public generation into an owned staging site."""
    assets = manifest_assets(manifest_bytes, prefix)
    data = Path(site) / "data"
    data.mkdir(exist_ok=False)
    for name, asset in assets.items():
        compressed = io.BytesIO()
        for part in asset["chunks"]:
            chunk = store.get(part["key"])
            if chunk is None or len(chunk) != part["bytes"] or snapshot.digest(chunk) != part["sha256"]:
                raise PublicationError("remote chunk integrity mismatch")
            compressed.write(chunk)
        compressed.seek(0)
        try:
            with gzip.GzipFile(fileobj=compressed) as stream:
                payload = stream.read(asset["bytes"]+1)
        except (OSError, EOFError):
            raise PublicationError("invalid compressed remote asset") from None
        if len(payload) != asset["bytes"] or snapshot.digest(payload) != asset["sha256"]:
            raise PublicationError("remote asset integrity mismatch")
        json.loads(payload.decode("utf-8"))
        if name == "runs.json":
            (data / "runs.json.gz").write_bytes(compressed.getvalue())
        else:
            (data / name).write_bytes(payload)


def stage(store, source, destination, prefix, prior_file):
    """Stage current code and the last committed data, never edit Git data."""
    from .site_build import validate_public_site
    source, destination, prior_file = Path(source), Path(destination), Path(prior_file)
    prior = store.preflight(prefix)
    if prior_file.exists() or destination.exists():
        raise PublicationError("refusing to reuse a staging generation")
    shutil.copytree(source, destination, ignore=shutil.ignore_patterns("data"))
    if prior is None:
        if not (source / "data").is_dir():
            raise PublicationError("remote manifest absent and no bootstrap snapshot")
        shutil.copytree(source / "data", destination / "data")
    else:
        restore_snapshot(store, prior, prefix, destination)
    validate_public_site(destination)
    prior_file.write_bytes(prior if prior is not None else b"")
    return prior


def publish_package(store, directory, prefix, *, prior):
    """Objects first, manifest last. Never delete previously committed data."""
    directory = Path(directory)
    manifest_bytes = (directory / "manifest.json").read_bytes()
    assets = manifest_assets(manifest_bytes, prefix)
    expected = {}
    for asset in assets.values():
        for part in asset["chunks"]:
            sha = part["sha256"]
            key = part["key"]
            if (len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha)
                    or key != prefix+"."+sha or not 0 < part["bytes"] <= snapshot.CHUNK_BYTES):
                raise PublicationError("invalid prepared chunk")
            if key in expected and expected[key] != part["bytes"]:
                raise PublicationError("inconsistent prepared chunk")
            expected[key] = part["bytes"]
    # Validate the whole local package before touching remote objects.
    for key, size in expected.items():
        path = directory / "objects" / key
        if path.is_symlink() or not path.is_file():
            raise PublicationError("invalid prepared object path")
        payload = path.read_bytes()
        if len(payload) != size or snapshot.digest(payload) != key.rsplit(".",1)[1]:
            raise PublicationError("prepared chunk integrity mismatch")
    for key in sorted(expected):
        payload = (directory / "objects" / key).read_bytes()
        actual = store.get(key)
        if actual is None:
            store.create(key, payload)
            actual = store.get(key)
        if actual != payload:
            raise PublicationError("public chunk readback mismatch; manifest not updated")
    if prior != manifest_bytes:
        if prior is None:
            if store.create(prefix, manifest_bytes) != 201:
                # A concurrent writer may have committed another generation.
                raise PublicationError("manifest already exists; retry from a fresh preflight")
        else:
            store.replace(prefix, prior, manifest_bytes)
    if store.get(prefix) != manifest_bytes:
        raise PublicationError("manifest readback mismatch")
    return snapshot.digest(manifest_bytes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("publish", "stage"), nargs="?", default="publish")
    parser.add_argument("--site", required=True, type=Path)
    parser.add_argument("--output", type=Path, help="new staging site for stage")
    parser.add_argument("--prior-file", type=Path, help="expected prior manifest receipt")
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--prefix", required=True)
    parser.add_argument("--token-env", default="SKRYNIA_WRITE_TOKEN",
                        help="name of environment variable holding existing grant token")
    args = parser.parse_args()
    try:
        store = Store(args.base_url, os.environ.get(args.token_env))
        if args.action == "stage":
            if args.output is None or args.prior_file is None:
                raise PublicationError("stage requires output and prior-file")
            stage(store, args.site, args.output, args.prefix, args.prior_file)
            print("VERIFIED_SKRYNIA_STAGING")
            return
        prior = store.preflight(args.prefix)
        if args.prior_file is not None:
            expected = args.prior_file.read_bytes() or None
            if prior != expected:
                raise PublicationError("remote generation advanced; restage before publishing")
        with tempfile.TemporaryDirectory(prefix="bench-store-") as tmp:
            output = Path(tmp) / "snapshot"
            snapshot.prepare(args.site, output, args.prefix)
            sha = publish_package(store, output, args.prefix, prior=prior)
    except PublicationError as exc:
        parser.exit(1, "Publication refused: "+str(exc)+"\n")
    print("VERIFIED_SKRYNIA_PUBLICATION", sha)


if __name__ == "__main__":
    main()
