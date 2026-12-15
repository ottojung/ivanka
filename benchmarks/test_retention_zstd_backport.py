"""Deployment regression for the reviewed main-branch shared-codec fix."""
import hashlib
from pathlib import Path
import tempfile
import unittest

from benchmarks import compressed_tables as codec
from benchmarks import retained_artifacts as retention


class RetentionZstdBackportTests(unittest.TestCase):
    def test_proven_zstd_table_hash_and_corruption_refusal(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nuc.csv"
            content = b"position,count\n1,20\n" * 1000
            path.write_bytes(content)
            codec.compress_table(path)
            compressed = path.with_name(path.name + codec.ZST_SUFFIX)
            self.assertEqual(retention.content_sha256(compressed),
                             hashlib.sha256(content).hexdigest())
            compressed.write_bytes(compressed.read_bytes() + b"trailing")
            with self.assertRaises(retention.RetentionGateError):
                retention.content_sha256(compressed)
