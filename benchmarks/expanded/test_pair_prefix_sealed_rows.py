"""The sealed-row conformance vector must stay a mechanical v28 extraction."""
import unittest

from .pair_prefix_sealed_rows import (
    TABLE,
    VERDICT,
    extract,
    load_verified,
    sha256,
)


class SealedRows(unittest.TestCase):
    def test_committed_table_equals_the_sealed_verdict(self):
        expected = extract(load_verified())
        self.assertEqual(TABLE.read_text(), expected)

    def test_table_covers_every_sealed_row_once(self):
        rows = [line for line in TABLE.read_text().splitlines()
                if line and not line.startswith("#")]
        self.assertEqual(len(rows), 17)
        self.assertEqual(len({line.split("\t")[1] for line in rows}), 10)

    def test_pinned_source_digest_is_recorded_in_the_table(self):
        header = TABLE.read_text().splitlines()[1]
        self.assertIn(sha256(VERDICT), header)


if __name__ == "__main__":
    unittest.main()
