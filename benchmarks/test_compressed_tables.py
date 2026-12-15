"""``_ProofRaw.readinto`` must digest exactly the bytes it fills.

One ``readinto`` call may span several decompressed zstd blocks: the loop
copies block after block into consecutive slices of the target view. The
proof digest therefore has to cover ``view[filled:filled + take]`` for each
block, not ``view[:take]``, or a valid multi-block read fails closed with
``InvalidProof`` at EOF even though every byte was delivered correctly.
"""
import hashlib
import tempfile
import unittest
from pathlib import Path

from benchmarks import compressed_tables as codec
from benchmarks import retained_artifacts as retention

BLOCK = 1 << 16


def _content(size):
    """Deterministic non-repeating bytes, so equal-length blocks differ."""
    chunks, total, counter = [], 0, 0
    while total < size:
        chunk = hashlib.sha256(counter.to_bytes(8, "big")).digest()
        chunks.append(chunk)
        total += len(chunk)
        counter += 1
    return b"".join(chunks)[:size]


def _proof(content):
    return {"original_sha256": hashlib.sha256(content).hexdigest(),
            "original_size": len(content)}


def _read_all(raw, target):
    out = bytearray()
    while True:
        buffer = bytearray(target)
        filled = raw.readinto(buffer)
        if not filled:
            return bytes(out)
        out += buffer[:filled]


class ProofRawReadintoTests(unittest.TestCase):
    def make_raw(self, blocks, *, proven=None):
        content = b"".join(blocks)
        raw = codec._ProofRaw(Path("in-memory"),
                              _proof(content if proven is None else proven))
        raw._blocks = (block for block in blocks)
        return raw, content

    def test_single_block_control_stays_green(self):
        blocks = [b"a" * 8192, b"b" * 8192]
        raw, content = self.make_raw(blocks)
        try:
            self.assertEqual(_read_all(raw, 8192), content)
        finally:
            raw.close()

    def test_multiblock_targets_digest_filled_slice(self):
        # A short block forces the next target fill to span two blocks.
        blocks = [_content(BLOCK), b"x" * (BLOCK - 1), _content(BLOCK), b"y"]
        for target in (BLOCK, BLOCK + 1, 2 * BLOCK, 1 << 20):
            with self.subTest(target=target):
                raw, content = self.make_raw(blocks)
                try:
                    self.assertEqual(_read_all(raw, target), content)
                finally:
                    raw.close()

    def test_short_read_then_eof(self):
        raw, content = self.make_raw([b"short"])
        try:
            buffer = bytearray(1 << 20)
            self.assertEqual(raw.readinto(buffer), len(content))
            self.assertEqual(bytes(buffer[:len(content)]), content)
            self.assertEqual(raw.readinto(buffer), 0)
            self.assertEqual(raw.readinto(buffer), 0)
        finally:
            raw.close()

    def test_changed_block_fails_closed_at_eof(self):
        content = _content(3 * BLOCK)
        blocks = [content[index:index + BLOCK]
                  for index in range(0, len(content), BLOCK)]
        changed = list(blocks)
        changed[1] = b"z" + changed[1][1:]
        raw = codec._ProofRaw(Path("in-memory"), _proof(content))
        raw._blocks = (block for block in changed)
        with self.assertRaises(codec.InvalidProof):
            _read_all(raw, BLOCK + 1)
        raw.close()

    def test_early_close_drains_and_verifies(self):
        content = _content(BLOCK + 7)
        blocks = [content[:BLOCK], content[BLOCK:]]
        raw, _ = self.make_raw(blocks)
        raw.readinto(bytearray(10))
        raw.close()

        raw = codec._ProofRaw(Path("in-memory"), _proof(content))
        raw._blocks = (block for block in [blocks[0], b"q" + blocks[1][1:]])
        raw.readinto(bytearray(10))
        with self.assertRaises(codec.InvalidProof):
            raw.close()


class CompressedTableReadTests(unittest.TestCase):
    def test_compressed_table_multiblock_reads(self):
        content = _content(1 << 20)
        with tempfile.TemporaryDirectory() as td:
            table = Path(td) / "genome_coverage.csv"
            table.write_bytes(content)
            codec.compress_table(table)
            proof = codec.load_meta(
                table.with_name(table.name + codec.META_SUFFIX))
            compressed = table.with_name(table.name + codec.ZST_SUFFIX)
            for target in (BLOCK + 1, 1 << 20):
                with self.subTest(target=target):
                    raw = codec._ProofRaw(compressed, proof)
                    try:
                        self.assertEqual(_read_all(raw, target), content)
                    finally:
                        raw.close()

    def test_open_table_reads_text_across_blocks(self):
        text = "".join("chr1,%d\n" % (index * 7919)
                       for index in range(200000)).encode()
        with tempfile.TemporaryDirectory() as td:
            table = Path(td) / "genome_coverage.csv"
            table.write_bytes(text)
            codec.compress_table(table)
            with codec.open_table(table) as stream:
                self.assertEqual(stream.read(), text.decode())


class RetentionContentHashTests(unittest.TestCase):
    def test_compressed_table_hashes_through_shared_codec(self):
        """Retention sees logical bytes without its own zstd decoder."""
        content = _content(BLOCK + 333)
        with tempfile.TemporaryDirectory() as td:
            table = Path(td) / "genome_coverage.csv"
            table.write_bytes(content)
            codec.compress_table(table)
            compressed = table.with_name(table.name + codec.ZST_SUFFIX)
            expected = hashlib.sha256(content).hexdigest()
            self.assertEqual(retention._shared_zstd_sha256(compressed),
                             expected)
            self.assertEqual(retention.content_sha256(compressed), expected)

    def test_changed_compressed_table_is_refused_by_retention(self):
        content = _content(BLOCK)
        with tempfile.TemporaryDirectory() as td:
            table = Path(td) / "nuc.csv"
            table.write_bytes(content)
            codec.compress_table(table)
            compressed = table.with_name(table.name + codec.ZST_SUFFIX)
            compressed.write_bytes(compressed.read_bytes() + b"trailing")
            with self.assertRaises(retention.RetentionGateError):
                retention.content_sha256(compressed)

    def test_proofless_zstd_table_hashes_through_shared_frame_reader(self):
        """A frame without a sidecar still hashes via the shared codec."""
        content = _content(BLOCK + 17)
        with tempfile.TemporaryDirectory() as td:
            table = Path(td) / "genome_coverage.csv"
            table.write_bytes(content)
            codec.compress_table(table)
            compressed = table.with_name(table.name + codec.ZST_SUFFIX)
            compressed.with_name(
                compressed.name + ".meta.json").unlink()
            expected = hashlib.sha256(content).hexdigest()
            self.assertEqual(retention._shared_zstd_sha256(compressed),
                             expected)
            self.assertEqual(retention.content_sha256(compressed), expected)

    def test_truncated_proofless_zstd_frame_is_refused_by_retention(self):
        content = _content(BLOCK)
        with tempfile.TemporaryDirectory() as td:
            table = Path(td) / "nuc.csv"
            table.write_bytes(content)
            codec.compress_table(table)
            compressed = table.with_name(table.name + codec.ZST_SUFFIX)
            compressed.with_name(
                compressed.name + ".meta.json").unlink()
            compressed.write_bytes(compressed.read_bytes()[:-4])
            with self.assertRaises(retention.RetentionGateError):
                retention.content_sha256(compressed)


if __name__ == "__main__":
    unittest.main()
