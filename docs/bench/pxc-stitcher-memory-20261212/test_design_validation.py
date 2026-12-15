#!/usr/bin/env python3
"""Pin every status in DESIGN_VALIDATION.md to the machine records.

The ledger is prose, so it can drift.  These tests parse its two status
tables and require them to agree exactly with

* ``analyze_design.analyze`` for the ten canonical design checks,
* ``evidence/design-checks.json`` for the corrected-rule arithmetic,
* ``evidence/exact-input-checks.json`` for the exact-input arithmetic,
* ``evidence/check-dispositions.json`` for the waiver categories, and
* ``make_dispositions.WAIVER_MAP`` for the registry's exact waiver names.

A check may be HOLD, REPAIRED or FAIL, never silently dropped or promoted.
"""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DOC = (HERE / "DESIGN_VALIDATION.md").read_text()
CURVE = json.loads((HERE / "inputs" / "stitcher-scaling.json").read_text())

import analyze_design as ad
import make_dispositions


def section(text: str, heading: str) -> str:
    """Return the text between one ``## `` heading and the next."""
    start = text.index(heading) + len(heading)
    match = re.search(r"^## ", text[start:], re.MULTILINE)
    return text[start:start + match.start()] if match else text[start:]


def table_rows(section_text: str) -> list[list[str]]:
    """Parse GitHub-style table rows, dropping the header and rule."""
    rows = []
    for line in section_text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if all(re.fullmatch(r":?-+:?", cell) for cell in cells):
            continue
        rows.append(cells)
    return rows[1:]


def unquote(cell: str) -> str:
    return cell.strip().strip("`")


def defined_tests() -> set[str]:
    names: set[str] = set()
    for path in HERE.glob("test_*.py"):
        names.update(re.findall(r"def (test_[A-Za-z0-9_]+)\(", path.read_text()))
    return names


class CanonicalDesignChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.result = ad.analyze(CURVE)
        cls.orig = {c["check"]: c["holds"] for c in cls.result["checks"]}
        cls.revised = {c["check"]: c for c in cls.result["revised_checks"]}
        cls.rows = {unquote(r[1]): r for r in table_rows(
            section(DOC, "## 2. Canonical design checks, one at a time"))}

    def test_every_canonical_check_appears_exactly_once(self):
        self.assertEqual(len(self.rows), 10)
        self.assertEqual(set(self.rows), set(self.orig))

    def test_status_and_class_match_the_machine_evaluation(self):
        classes = {"intrinsic lower bound": "INTRINSIC_LOWER_BOUND",
                   "data property": "DATA_PROPERTY"}
        for name, row in self.rows.items():
            with self.subTest(check=name):
                status, klass = row[4], row[5]
                orig_holds = self.orig[name]
                revised = self.revised[name]
                if orig_holds and revised["holds"] is True:
                    self.assertEqual(status, "HOLD")
                elif not orig_holds and revised["holds"] is True:
                    self.assertEqual(status, "REPAIRED")
                elif not orig_holds and revised["holds"] is None:
                    self.assertEqual(status, "FAIL")
                else:
                    self.fail(f"{name}: no status covers orig={orig_holds} "
                              f"revised={revised['holds']}")
                self.assertEqual(klass, classes.get(revised["class"], "-"))

    def test_summary_counts_are_two_hold_five_repaired_three_fail(self):
        statuses = [row[4] for row in self.rows.values()]
        self.assertEqual(statuses.count("HOLD"), 2)
        self.assertEqual(statuses.count("REPAIRED"), 5)
        self.assertEqual(statuses.count("FAIL"), 3)

    def test_repaired_names_are_the_verdict_fixed_set(self):
        fixed = set(self.result["verdict"]["revised_rule"]["fixed"])
        repaired = {n for n, r in self.rows.items() if r[4] == "REPAIRED"}
        self.assertEqual(repaired, fixed)
        self.assertEqual(self.result["verdict"]["revised_rule"]["still_failing"], [])

    def test_every_repair_cites_a_test_that_exists(self):
        tests = defined_tests()
        for name, row in self.rows.items():
            if row[4] != "REPAIRED":
                continue
            cited = set(re.findall(r"`(test_[A-Za-z0-9_]+)`", row[6]))
            with self.subTest(check=name):
                self.assertTrue(cited, "repair has no test citation")
                self.assertLessEqual(cited, tests, f"unknown test(s) {cited - tests}")

    def test_every_fail_row_states_a_reason(self):
        for name, row in self.rows.items():
            if row[4] == "FAIL":
                with self.subTest(check=name):
                    self.assertGreater(len(row[6]), 40)


class CorrectedRuleResiduals(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dispositions = json.loads(
            (HERE / "evidence" / "check-dispositions.json").read_text())
        cls.design = json.loads(
            (HERE / "evidence" / "design-checks.json").read_text())
        cls.exact = json.loads(
            (HERE / "evidence" / "exact-input-checks.json").read_text())
        cls.rows = {(r[0], unquote(r[1])): r for r in table_rows(
            section(DOC, "## 3. Corrected-rule residual failures"))}

    def test_design_record_is_43_checks_36_hold_7_fail(self):
        summary = self.design["summary"]["corrected_rule_checks"]
        self.assertEqual(summary, {"hold": 36, "fail": 7, "total": 43})
        canonical = self.design["summary"]["canonical_design_checks_as_written"]
        self.assertEqual(canonical, {"hold": 2, "fail": 8})

    def test_exact_input_record_is_16_checks_8_hold_8_fail(self):
        checks = self.exact["checks"]
        self.assertEqual(len(checks), 16)
        self.assertEqual(sum(c["holds"] for c in checks), 8)
        self.assertEqual(sum(not c["holds"] for c in checks), 8)

    def test_residual_table_is_exactly_the_waived_set(self):
        waived = {(r["source"], r["check"]) for r in
                  self.dispositions["dispositions"]
                  if r["disposition"] == "WAIVED"}
        self.assertEqual(set(self.rows), waived)
        self.assertEqual(len(self.rows), 15)

    def test_each_residual_keeps_its_failing_arithmetic_and_category(self):
        by_key = {(r["source"], r["check"]): r
                  for r in self.dispositions["dispositions"]}
        for key, row in self.rows.items():
            with self.subTest(check=key):
                record = by_key[key]
                self.assertFalse(record["holds"])
                self.assertEqual(row[2], "FAIL")
                self.assertEqual(row[3], record["category"])
                self.assertEqual(row[4], record["owner"])
                self.assertGreater(len(row[5]), 40)

    def test_disposition_summary_has_no_unexplained_check(self):
        summary = self.dispositions["summary"]
        self.assertEqual(summary["total"], 59)
        self.assertEqual(summary["pass"], 44)
        self.assertEqual(summary["waived"], 15)
        self.assertEqual(summary["unexplained"], 0)

    def test_every_failing_corrected_row_is_in_the_table(self):
        rows = (self.design["curve"]["corrected_rule_rows"]
                + self.design["exact_input"]["corrected_rule_rows"])
        failing = {("design_checks", r["check"]) for r in rows if not r["holds"]}
        self.assertEqual(failing, {k for k in self.rows if k[0] == "design_checks"})
        failing_exact = {("exact_input_checks", c["check"])
                         for c in self.exact["checks"] if not c["holds"]}
        self.assertEqual(failing_exact,
                         {k for k in self.rows if k[0] == "exact_input_checks"})


class RegistryMatchesCode(unittest.TestCase):
    def test_exact_waiver_map_in_registry_equals_the_code(self):
        registry = (HERE / "CHECK_REGISTRY.md").read_text()
        block = registry[registry.index("## Exact waiver map"):
                         registry.index("## Canonical design checks")]
        pairs = re.findall(r"^\| `([^`]+)` \| `([A-Z_]+)` \|$", block,
                           re.MULTILINE)
        self.assertEqual(dict(pairs), make_dispositions.WAIVER_MAP)


class RssCeilingAdjudication(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ceiling = json.loads(
            (HERE / "evidence" / "parameter-derivation.json").read_text()
        )["bounds"]["RSS_ceiling"]
        cls.text = section(DOC, "## 6. Watchdog RSS ceiling")

    def test_every_recorded_bound_appears_in_the_ledger(self):
        clamp = self.ceiling["watchdog_clamp"]
        for value in (
            clamp,
            self.ceiling["necessary_min_exclusive"],
            self.ceiling["necessary_min_exclusive"] - clamp,
            self.ceiling["rule_H"],
            self.ceiling["rule_H"] - clamp,
            self.ceiling["rule_W"],
            self.ceiling["rule_W"] - clamp,
            self.ceiling["policy_cap"],
            self.ceiling["policy_cap"] - clamp,
        ):
            with self.subTest(value=value):
                self.assertIn(f"{value:,}", self.text)

    def test_ceiling_is_below_the_necessary_lower_bound(self):
        self.assertTrue(self.ceiling["infeasible"])
        self.assertGreater(self.ceiling["necessary_min_exclusive"],
                           self.ceiling["watchdog_clamp"])
        self.assertEqual(self.ceiling["deficit_bytes"],
                         self.ceiling["necessary_min_exclusive"]
                         - self.ceiling["watchdog_clamp"])


class DocumentPins(unittest.TestCase):
    def test_recorded_file_pins_match_the_recorded_policy_base(self):
        import hashlib
        import subprocess

        base = re.search(r"Policy base: origin/main `([0-9a-f]{7,40})`", DOC)
        self.assertIsNotNone(base, "DESIGN_VALIDATION.md records no policy base")
        base_commit = base.group(1)

        def recorded_bytes(relative: str) -> bytes | None:
            # Verify against the recorded policy base, never the moving tip:
            # AGENTS.md and Intent 021 legitimately advance after the ledger is
            # written.  A checkout can read the base commit from git; the
            # sealed evidence bundle has no repository and carries exact
            # policy copies instead.
            if (REPO / ".git").exists():
                shown = subprocess.run(
                    ["git", "-C", str(REPO), "show",
                     f"{base_commit}:{relative}"],
                    capture_output=True)
                if shown.returncode == 0:
                    return shown.stdout
            for candidate in (HERE / "policy" / relative, HERE / relative):
                if candidate.is_file():
                    return candidate.read_bytes()
            return None

        for relative, prefix in (
            ("AGENTS.md", "75d6965d"),
            ("docs/intents/021-alignment-ram-qualification.md", "9205af50"),
            ("inputs/stitcher-scaling.json", "09706d46"),
        ):
            with self.subTest(path=relative):
                data = recorded_bytes(relative)
                self.assertIsNotNone(
                    data, f"cannot locate {relative} at policy base {base_commit}")
                digest = hashlib.sha256(data).hexdigest()
                self.assertTrue(digest.startswith(prefix), digest)
                self.assertIn(prefix, DOC)


if __name__ == "__main__":
    unittest.main(verbosity=2)
