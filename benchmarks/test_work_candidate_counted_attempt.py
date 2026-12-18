"""Diagnostics bind an original input's counted later attempt, as the panel counts it."""
import unittest

from benchmarks.work_candidate_synthetic_diagnostics import published_case
from benchmarks.work_evidence import COUNTED_ATTEMPTS

KEY = ("5dd0d562e66863b35f5ab3580ee5e44ee265e845f58f743504b37211906e1daa", "synthetic", "H404")
PINS = COUNTED_ATTEMPTS[KEY]


def case(sha, outcome="success"):
    return {"cohort": "synthetic", "canonical_alias": "H404", "outcome": outcome,
            "evidence_sha256": sha, "input_sha256": PINS["input_sha256"]}


def version(cases, others, identity=KEY[0]):
    return {"identity": identity, "cases": cases, "other_attempts": others}


class CountedAttemptTest(unittest.TestCase):
    def test_counted_later_attempt_replaces_preferred(self):
        primary = case(PINS["replaced_evidence_sha256"])
        later = case(PINS["counted_evidence_sha256"])
        got = published_case(version([primary], [later]), "H404")
        self.assertIs(got, later)

    def test_other_versions_keep_their_preferred_case(self):
        primary = case(PINS["replaced_evidence_sha256"])
        later = case(PINS["counted_evidence_sha256"])
        got = published_case(version([primary], [later], identity="f" * 64), "H404")
        self.assertIs(got, primary)

    def test_changed_preferred_case_fails_closed(self):
        primary = case("e" * 64)
        later = case(PINS["counted_evidence_sha256"])
        with self.assertRaisesRegex(ValueError, "preferred case changed"):
            published_case(version([primary], [later]), "H404")

    def test_missing_later_attempt_fails_closed(self):
        primary = case(PINS["replaced_evidence_sha256"])
        with self.assertRaisesRegex(ValueError, "later attempt missing"):
            published_case(version([primary], []), "H404")

    def test_replacement_variant_is_not_an_original_case(self):
        primary = case(PINS["replaced_evidence_sha256"])
        later = case(PINS["counted_evidence_sha256"])
        variant = dict(primary, canonical_alias="H404", input_variant="a" * 64)
        with self.assertRaisesRegex(ValueError, "no unique successful"):
            published_case(version([variant], [later], identity="f" * 64), "H404")


if __name__ == "__main__":
    unittest.main()
