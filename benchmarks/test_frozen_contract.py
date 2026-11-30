"""Hermetic frozen source rejection assertion."""
import unittest
from unittest.mock import patch

from assembler_bench.frozen_contract import verify_source


class FrozenSourceTests(unittest.TestCase):
    def test_changed_common_source_is_rejected(self):
        with (
            patch("assembler_bench.frozen_contract.subprocess.check_output",
                  return_value="0" * 40),
            self.assertRaisesRegex(ValueError, "tree differs"),
        ):
            verify_source("/tmp/untrusted")


if __name__ == "__main__":
    unittest.main()
