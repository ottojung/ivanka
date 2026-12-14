"""Focused tests for the predeclared check-disposition acceptance rule."""
import unittest

from make_dispositions import dispose


def entry(name, holds):
    return {"check": name, "holds": holds}


class DisposeTest(unittest.TestCase):
    def test_holding_check_is_pass(self):
        rows, used = dispose([("src", entry("a", True))], {})
        self.assertEqual(rows[0]["disposition"], "PASS")
        self.assertEqual(used, set())

    def test_exact_waiver_is_applied_and_not_a_pass(self):
        rows, used = dispose([("src", entry("a", False))], {"a": "DATA_PROPERTY"})
        self.assertEqual(rows[0]["disposition"], "WAIVED")
        self.assertEqual(rows[0]["category"], "DATA_PROPERTY")
        self.assertFalse(rows[0]["holds"])
        self.assertEqual(used, {"a"})

    def test_unexplained_failure_is_fatal(self):
        with self.assertRaisesRegex(ValueError, "unexplained"):
            dispose([("src", entry("a", False))], {})

    def test_unused_waiver_is_fatal(self):
        with self.assertRaisesRegex(ValueError, "unused waiver"):
            dispose([("src", entry("a", True))], {"b": "DATA_PROPERTY"})

    def test_waiver_names_are_exact_not_prefixes(self):
        # A prefix does not match, so the waiver is reported as unused.
        with self.assertRaisesRegex(ValueError, "unused waiver"):
            dispose([("src", entry("a.suffix", False))], {"a": "DATA_PROPERTY"})


if __name__ == "__main__":
    unittest.main()
