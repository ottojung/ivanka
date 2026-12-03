"""Authenticated store publication must fail before mutation on legacy APIs."""
import json
from pathlib import Path
import tempfile
import unittest

from assembler_bench import skrynia_publish as publish
from assembler_bench import skrynia_snapshot as snapshot

PREFIX = "ivanka_bench_" + "1"*32


class FakeStore(publish.Store):
    def __init__(self):
        self.origin = publish.ORIGIN
        self.objects = {}
        self.calls = []
        self.legacy = False
        self.cors = True
        self.reject_cas = False
        self.corrupt = None

    def request(self, method, path, *, payload=None, authenticated=False, expected_sha=None):
        self.calls.append((method, path, authenticated, expected_sha))
        if path.startswith("/store?"):
            return (404 if self.legacy else 200), {}, b'{"keys":[]}'
        key = path.removeprefix("/store/")
        headers = {"Access-Control-Allow-Origin":self.origin} if self.cors else {}
        if method == "GET":
            body = self.objects.get(key)
            if body is None:
                return 404, headers, b""
            return 200, headers, b"bad" if key == self.corrupt else body
        assert authenticated, "mutation without credential"
        if method == "POST":
            if key in self.objects:
                return 409, {}, b""
            self.objects[key] = payload
            return 201, {}, b""
        if method == "PUT":
            if self.reject_cas or snapshot.digest(self.objects[key]) != expected_sha:
                return 412, {}, b""
            self.objects[key] = payload
            return 200, {}, b""
        raise AssertionError(method)


class PublisherTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = FakeStore()

    def package(self, name, generation=1):
        path = self.root / name
        files = {asset: json.dumps({"asset":asset,"generation":generation}).encode()
                 for asset in snapshot.ASSETS}
        snapshot.pack_files(files, path, PREFIX, chunk_bytes=32)
        return path

    def test_first_commit_and_noop(self):
        package = self.package("first")
        prior = self.store.preflight(PREFIX)
        self.assertIsNone(prior)
        expected = (package/"manifest.json").read_bytes()
        self.assertEqual(publish.publish_package(self.store, package, PREFIX, prior=prior),
                         snapshot.digest(expected))
        self.assertEqual(self.store.objects[PREFIX], expected)
        mutations = [c for c in self.store.calls if c[0] in ("POST","PUT")]
        self.assertEqual(mutations[-1][1], "/store/"+PREFIX)
        self.store.calls.clear()
        publish.publish_package(self.store, package, PREFIX, prior=self.store.preflight(PREFIX))
        self.assertTrue(all(c[0]=="GET" for c in self.store.calls))

    def test_legacy_and_cors_fail_before_writes(self):
        self.store.legacy = True
        with self.assertRaisesRegex(publish.PublicationError, "grant-list"):
            self.store.preflight(PREFIX)
        self.store.legacy = False
        self.store.cors = False
        with self.assertRaisesRegex(publish.PublicationError, "CORS"):
            self.store.preflight(PREFIX)
        self.assertTrue(all(c[0]=="GET" for c in self.store.calls))

    def test_cas_failure_preserves_committed_manifest(self):
        a = self.package("a")
        b = self.package("b",2)
        publish.publish_package(self.store,a,PREFIX,prior=self.store.preflight(PREFIX))
        old = self.store.objects[PREFIX]
        self.store.reject_cas = True
        with self.assertRaisesRegex(publish.PublicationError,"412"):
            publish.publish_package(self.store,b,PREFIX,prior=self.store.preflight(PREFIX))
        self.assertEqual(self.store.objects[PREFIX],old)
        self.store.reject_cas = False
        publish.publish_package(self.store,b,PREFIX,prior=self.store.preflight(PREFIX))
        self.assertNotEqual(self.store.objects[PREFIX],old)
        manifest = json.loads(old)
        for asset in manifest["assets"].values():
            for part in asset["chunks"]:
                self.assertIn(part["key"],self.store.objects)

    def test_bad_chunk_never_commits_manifest(self):
        package = self.package("bad")
        key = next((package/"objects").iterdir()).name
        self.store.corrupt = key
        with self.assertRaisesRegex(publish.PublicationError,"readback mismatch"):
            publish.publish_package(self.store,package,PREFIX,prior=self.store.preflight(PREFIX))
        self.assertNotIn(PREFIX,self.store.objects)

    def test_corrupt_package_refused_without_mutation(self):
        package = self.package("bad")
        next((package/"objects").iterdir()).write_bytes(b"bad")
        prior = self.store.preflight(PREFIX)
        with self.assertRaisesRegex(publish.PublicationError,"integrity mismatch"):
            publish.publish_package(self.store,package,PREFIX,prior=prior)
        self.assertTrue(all(c[0]=="GET" for c in self.store.calls))
