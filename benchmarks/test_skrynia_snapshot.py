"""Lossless, chunked Skrynia transport, with browser-side integrity checks."""
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from assembler_bench import skrynia_snapshot as store

SITE = Path(__file__).resolve().parents[1] / "site" / "bench"
PREFIX = "ivanka_bench_" + "0" * 32


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.files = {
            name: (json.dumps({"asset": name, "values": list(range(60))})+"\n").encode()
            for name in store.ASSETS
        }

    def test_exact_roundtrip_and_determinism(self):
        first = self.root / "first"
        second = self.root / "second"
        manifest = store.pack_files(self.files, first, PREFIX, chunk_bytes=32)
        store.pack_files(self.files, second, PREFIX, chunk_bytes=32)
        self.assertEqual((first / "manifest.json").read_bytes(),
                         (second / "manifest.json").read_bytes())
        for name, asset in manifest["assets"].items():
            encoded = b""
            self.assertGreater(len(asset["chunks"]), 1)
            for part in asset["chunks"]:
                chunk = (first / "objects" / part["key"]).read_bytes()
                self.assertEqual(len(chunk), part["bytes"])
                self.assertLessEqual(len(chunk), 32)
                self.assertEqual(hashlib.sha256(chunk).hexdigest(), part["sha256"])
                encoded += chunk
            self.assertEqual(gzip.decompress(encoded), self.files[name])
            self.assertEqual(hashlib.sha256(self.files[name]).hexdigest(), asset["sha256"])

    def test_invalid_inputs(self):
        for files, prefix, size in [
            ({}, PREFIX, 32),
            (self.files, "../x", 32),
            (self.files, PREFIX, store.CHUNK_BYTES+1),
        ]:
            with self.assertRaises(ValueError):
                store.pack_files(files, self.root / "bad", prefix, chunk_bytes=size)

    @unittest.skipUnless(shutil.which("node"), "Node.js not installed")
    def test_browser_roundtrip_and_corruption(self):
        output = self.root / "package"
        store.pack_files(self.files, output, PREFIX, chunk_bytes=32)
        script = r"""
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const [modulePath,root,prefix] = process.argv.slice(1);
const loader = require(modulePath);
const address = "https://vau.place/_skrynia/store/antonina/" + prefix;
const manifest = JSON.parse(fs.readFileSync(path.join(root,"manifest.json")));
let corrupt = false;
let invalid = false;
let urls = [];
async function request(url, options) {
  urls.push(url);
  assert.equal(options.credentials,"omit");
  assert.equal(options.redirect,"error");
  const key = new URL(url).pathname.split("/").pop();
  if (key === prefix) {
    const m = structuredClone(manifest);
    if (invalid) m.assets["runs.json"].chunks[0].key = "../private";
    return new Response(JSON.stringify(m));
  }
  const bytes = fs.readFileSync(path.join(root,"objects",key));
  if (corrupt) bytes[0] ^= 1;
  return new Response(bytes);
}
(async()=>{
  const snapshot = await loader.open(address,request);
  for(const name of Object.keys(manifest.assets)){
    const response = await snapshot.response(name);
    assert.deepEqual(await response.json(),{asset:name,values:Array.from({length:60},(_,i)=>i)});
  }
  assert.equal(urls.filter(u=>u===address).length,1);
  corrupt = true;
  await assert.rejects(snapshot.response("runs.json"), /integrity/);
  invalid = true;
  await assert.rejects(loader.open(address,request), /Invalid benchmark store chunk/);
  await assert.rejects(loader.open(address+"?token=example",request), /Invalid benchmark store URL/);
})().catch(e=>{console.error(e);process.exitCode=1});
"""
        result = subprocess.run(
            ["node", "-e", script, str(SITE / "store_data.js"), str(output), PREFIX],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
