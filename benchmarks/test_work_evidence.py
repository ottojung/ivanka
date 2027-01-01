"""Shared work records and scientific provenance."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import branch_data
from benchmarks.test_workplan import good_panel, good_arms
from benchmarks.test_qualification_dsl import panel, row
from benchmarks.work_evidence import (
    SCHEMA, latest_tag, load_bundle, manifest, read_campaign,
    panel_from_snapshot, ram_repeat_spans, repeat_spans, integrated_versions,
    qualification_selection, profile,
    baseline_from_snapshot, baseline_with_common_rivals, synthetic_reliability_audit,
)

MAIN, SNAPSHOT, SOURCE, IMAGE = "1" * 40, "2" * 40, "3" * 40, "4" * 64
REFS = {"refs/heads/main": MAIN, branch_data.REF: SNAPSHOT}
VERSION = {"tool": "ivanka", "kind": "image", "identity": IMAGE,
           "container_image_id": IMAGE, "source_commit": SOURCE,
           "preferred": True, "source_epoch": 1}
BINDING = dict(snapshot=SNAPSHOT, source=SOURCE, identity=IMAGE)


class WorkEvidence(unittest.TestCase):
    def test_matched_candidate_comparison_large_exact_mean(self):
        from fractions import Fraction
        from benchmarks.qualification_dsl import Panel, Row, Synthetic, exact_fraction_from_text
        from benchmarks.work_evidence import matched_candidate_comparison
        values = [Fraction(1, (1 << (1 << n)) + 1) for n in range(15)]
        def make_panel(scores):
            return Panel(tuple(Row(str(i), Synthetic, {"ivanka": {
                "status": "success", "metrics": {"hybrid_alignment": score}}})
                for i, score in enumerate(scores)))
        result = matched_candidate_comparison(make_panel(values),
                                              make_panel([Fraction(0)] * len(values)))
        axis = result["synthetic_alignment"]
        self.assertEqual(axis["pairs"], len(values))
        self.assertEqual(exact_fraction_from_text(axis["mean_advantage_exact"]),
                         sum(values, Fraction()) / len(values))

    def make_bundle(self, root, artifacts):
        doc = {"schema": SCHEMA, **BINDING, "records": [
            {"evidence": "/fixture/receipt.json", **a} for a in artifacts]}
        (root / "current.json").write_text(json.dumps(doc))

    def test_reliability_audit_distinguishes_missing_from_low(self):
        data = {"physical": [], "synthetic": ["above", "tie", "low", "unknown", "failed"],
                "rows": []}
        for name, value in (("above", "0.01"), ("tie", "0.1"), ("low", "0.25"),
                            ("unknown", None)):
            data["rows"].append({"id": name, "arms": {
                "iva": {"status": "success", "metrics": {
                    "unmapped_to_covered_fraction": value}},
                "abyss": {"status": "failed"},
                "ivanka": {"status": "success", "metrics": {
                    "unmapped_to_covered_fraction": 0}},
            }})
        data["rows"].append({"id": "failed", "arms": {
            "iva": {"status": "failed"}, "ivanka": {"status": "success"}}})
        from benchmarks.qualification_dsl import Panel
        audit = synthetic_reliability_audit(Panel.parse(data), {
            name: "family" for name in data["synthetic"]})
        self.assertEqual((audit["expected"], audit["measured"], audit["above_0_9"]), (5, 3, 1))
        self.assertEqual(audit["below_or_equal_0_9"], ["tie", "low"])
        self.assertEqual(audit["unknown"], ["unknown", "failed"])
        self.assertEqual(audit["by_family"]["family"], {
            "above_threshold": 1, "below_or_equal_threshold": 2,
            "missing_rival_weight": 1, "no_successful_rival": 1})
        self.assertEqual(audit["records"][1]["weight_exact"], "9/10")
        self.assertEqual(audit["records"][3]["missing_rival_weights"], ["iva"])
        self.assertIsNone(audit["records"][4]["weight_exact"])
        self.assertFalse(audit["all_weights_measured"])
        self.assertFalse(audit["admission_changed"])

    def test_reliability_reports_exact_components_for_all_minimizing_rivals(self):
        from benchmarks.qualification_dsl import Panel
        from benchmarks.test_weighted_alignment import evidence
        data = {"physical": [], "synthetic": ["s", "unknown", "missing", "zero-depth"],
                "rows": []}
        def arm(value):
            return {"status": "success", "metrics": {"unmapped_to_covered_fraction": value}}
        data["rows"] = [
            {"id": "s", "arms": {"iva": arm("0.28"), "spades": arm("0.28"),
                                    "abyss": arm("0.5"), "ivanka": arm(0)}},
            {"id": "unknown", "arms": {"iva": arm(None), "spades": arm("0.28")}},
            {"id": "missing", "arms": {"iva": arm("0.28")}},
            {"id": "zero-depth", "arms": {"iva": arm(1)}},
        ]
        # Two distinct decompositions can yield the same minimum; retain both.
        # The float estimator 0.1 + 0.9*0.2 is exactly represented by its
        # published decimal 0.28 for these fixture counts.
        signed = {"images": {"iva": "a"*64, "spades": "a"*64},
                  "samples": [
                      {"alias": "s", "unmapped_to_covered_evidence": {
                          "iva": evidence(100, 200), "spades": evidence(280)}},
                      {"alias": "zero-depth", "unmapped_to_covered_evidence": {
                          "iva": evidence(100, 0, 0)}},
                  ]}
        p = Panel.parse(data)
        before = synthetic_reliability_audit(p, {})
        after = synthetic_reliability_audit(p, {}, signed_run=signed)
        self.assertEqual([{k:v for k,v in r.items() if k!="minimum_witnesses"}
                          for r in after["records"]], before["records"])
        by_sample = {r["sample"]: r for r in after["records"]}
        ws = {w["tool"]: w for w in by_sample["s"]["minimum_witnesses"]}
        self.assertEqual(set(ws), {"iva", "spades"})
        self.assertEqual(ws["iva"], {"tool": "iva", "status": "measured",
            "raw_unmapped_exact": "1/10", "low_depth_fraction_exact": "1/5",
            "additional_low_depth_loss_exact": "9/50", "total_loss_exact": "7/25"})
        self.assertEqual(ws["spades"]["raw_unmapped_exact"], "7/25")
        self.assertEqual(ws["spades"]["additional_low_depth_loss_exact"], "0")
        self.assertEqual(by_sample["unknown"]["minimum_witnesses"], [])
        self.assertEqual(by_sample["missing"]["minimum_witnesses"],
                         [{"tool": "iva", "status": "unavailable"}])
        zero, = by_sample["zero-depth"]["minimum_witnesses"]
        self.assertEqual(zero["total_loss_exact"], "1")
        self.assertEqual(zero["low_depth_fraction_exact"], "1")
        signed["images"]["iva"] = "b"*64
        invalid = synthetic_reliability_audit(p, {}, signed_run=signed)
        self.assertEqual(invalid["records"][0]["minimum_witnesses"][0]["status"], "unavailable")
        self.assertEqual(invalid["records"][0]["weight_exact"], "18/25")

    def test_profile_distinguishes_dominance_from_floor(self):
        p = panel(synthetic=("s", "t"),
                  rows=(row("s", good_arms(hybrid_alignment=800)),
                        row("t", good_arms(hybrid_alignment=1500))))
        report = profile(VERSION, p)
        y = report["scopes"]["synthetic"]
        self.assertTrue(y["candidate_obligations_satisfied"])
        self.assertTrue(y["alignment_empirical_pass"])
        self.assertEqual(y["alignment_dominance"]["status"], "pass")
        self.assertTrue(y["alignment_dominance"]["empirical_pass"])
        self.assertEqual(y["alignment_floor"]["status"], "fail")
        self.assertFalse(y["alignment_floor"]["empirical_pass"])
        self.assertEqual(y["alignment_floor"]["violations"],
                         [{"sample": "s", "actual": "800", "required": "950"}])
        self.assertFalse(report["synthetic_qualified"])
        self.assertNotIn("alignment_floor", report["scopes"]["physical"])

    def test_floor_triage_binds_exact_threshold_and_keeps_alternates_separate(self):
        from benchmarks.work_evidence import synthetic_floor_triage
        def make_panel(score, *, status="success", rival_change=False):
            arms = good_arms(hybrid_alignment=800)
            if status != "success":
                arms["ivanka"] = {"status": status}
            elif score is None:
                del arms["ivanka"]["metrics"]["hybrid_alignment"]
            else:
                arms["ivanka"]["metrics"]["hybrid_alignment"] = score
            if rival_change:
                arms["iva"]["metrics"]["hybrid_alignment"] = 999
            return panel(synthetic=("s",), rows=(row("s", arms),))

        selected_panel = make_panel(800)
        chosen = profile(VERSION, selected_panel)
        def alternate(c, p):
            return ({**VERSION, "identity": c * 64, "source_commit": c * 40}, p)
        entries = [(VERSION, selected_panel),
                   alternate("5", make_panel(950)),
                   alternate("6", make_panel(949)),
                   alternate("7", make_panel(None)),
                   alternate("8", make_panel(None, status="missing")),
                   alternate("9", make_panel(None, status="failed")),
                   alternate("a", make_panel(1500, rival_change=True))]
        report = synthetic_floor_triage(entries, chosen, selected_panel)
        self.assertFalse(report["qualification_claim"])
        self.assertEqual(report["cases_with_alternate_meeting_floor"], 1)
        case, = report["cases"]
        self.assertEqual((case["actual"], case["required"], case["shortfall"]),
                         ("800", "950", "150"))
        self.assertEqual(case["alternate_count"], 6)
        self.assertEqual(case["alternate_meets_floor_count"], 1)
        self.assertEqual([(m["identity"], m["score"], m["meets_selected_floor"])
                          for m in case["alternate_measurements"]],
                         [("5" * 64, "950", True), ("6" * 64, "949", False)])
        self.assertEqual(case["alternate_unavailable"], {
            "failed_attempt": 1, "incompatible_rivals": 1,
            "missing_alignment": 1, "missing_attempt": 1})
        self.assertFalse(chosen["synthetic_qualified"])

    def test_live_selection_reports_current_qa0_deficits_without_reselecting(self):
        selected_panel = panel(synthetic=("s",), rows=(
            row("s", good_arms(hybrid_alignment=800)),))
        alternative_panel = panel(synthetic=("s",), rows=(
            row("s", good_arms(hybrid_alignment=1100)),))
        other = {**VERSION, "identity": "6" * 64, "container_image_id": "6" * 64}
        evidence = {"image_versions": [VERSION, other]}
        with patch("benchmarks.work_evidence.panel_from_snapshot",
                   side_effect=lambda r, e, v: selected_panel if v == VERSION
                   else alternative_panel):
            version, _, result = qualification_selection(
                {}, evidence, campaign={"identity": IMAGE})
        self.assertEqual(version, VERSION)
        self.assertFalse(result["selected"]["synthetic_qualified"])
        triage = result["synthetic_floor_triage"]
        self.assertEqual(triage["selected_identity"], IMAGE)
        self.assertEqual(triage["cases_with_alternate_meeting_floor"], 1)

    def test_profile_explicit_alignment_status_without_observations(self):
        p = panel(synthetic=("s",), rows=(row("s", {}),))
        report = profile(VERSION, p)
        y = report["scopes"]["synthetic"]
        for check in ("alignment_dominance", "alignment_floor"):
            self.assertEqual(y[check]["status"], "pass")
            self.assertTrue(y[check]["vacuous"])
            self.assertFalse(y[check]["empirical_pass"])
            self.assertFalse(y[check]["evidence_complete"])
        self.assertFalse(report["synthetic_qualified"])

    def test_plain_fact_and_resolution_binding(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.make_bundle(root, [
                {"kind": "fact", "name": "synthetic_admitted", "verified": True},
                {"kind": "resolution", "sample": "p", "tool": "iva",
                 "metric": "retired_instructions", "reason": "historical_unrecoverable"},
                {"kind": "repeat_noise", "axis": "ram", "sample": "p", "span": 8192},
                {"kind": "tag_baseline", "tag": "v0.1.0-alpha.8"},
            ])
            facts, resolved, noise, panel, tag = load_bundle(
                root, REFS, VERSION, good_panel())
            self.assertEqual(facts, {"synthetic_admitted"})
            self.assertEqual(resolved["p", "iva", "retired_instructions"],
                             "historical_unrecoverable")
            self.assertEqual(noise["ram"]["p"], 8192)
            self.assertEqual(panel, good_panel())
            self.assertEqual(tag, "v0.1.0-alpha.8")
            with self.assertRaisesRegex(ValueError, "stale"):
                load_bundle(root, {**REFS, branch_data.REF: "9" * 40},
                            VERSION, good_panel())

    def test_malformed_bundle_envelope_is_a_handled_value_error(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "current.json"
            for body in (None, [], "not an object"):
                with self.subTest(body=body):
                    path.write_text(json.dumps(body))
                    with self.assertRaisesRegex(ValueError, "must be a JSON object"):
                        load_bundle(folder, REFS, VERSION, None)
            path.write_text(json.dumps({"schema": "unsupported", **BINDING}))
            with self.assertRaisesRegex(ValueError, "incompatible work evidence schema"):
                load_bundle(folder, REFS, VERSION, None)

    def test_stale_bundle_reports_every_mismatched_pin_before_records(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "current.json"
            for keys in (("snapshot",), ("source",), ("identity",), tuple(BINDING)):
                with self.subTest(keys=keys):
                    path.write_text(json.dumps({
                        "schema": SCHEMA, **BINDING, **dict.fromkeys(keys, "wrong"),
                        "records": "must not be examined",
                    }))
                    expected = "stale work evidence binding: " + ", ".join(keys)
                    with self.assertRaisesRegex(ValueError, expected + "$"):
                        load_bundle(folder, REFS, VERSION, None)

    def test_missing_provenance_and_conflicting_metric_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.make_bundle(root, [
                {"kind": "fact", "name": "synthetic_admitted", "verified": True,
                 "evidence": ""}])
            with self.assertRaisesRegex(ValueError, "missing evidence reference"):
                load_bundle(root, REFS, VERSION, good_panel())
            self.make_bundle(root, [
                {"kind": "metric", "sample": "p", "tool": "ivanka",
                 "metric": "covered_alignment", "value": 99999}])
            with self.assertRaisesRegex(ValueError, "conflicts"):
                load_bundle(root, REFS, VERSION, good_panel())

    def test_replayable_evidence_requires_checkout_independent_path(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for record in (
                {"kind": "metric", "sample": "p", "tool": "ivanka",
                 "metric": "likelihood", "value": 10},
                {"kind": "resolution", "sample": "p", "tool": "iva",
                 "metric": "retired_instructions", "reason": "historical_unrecoverable"},
                {"kind": "resolution_batch", "metric": "retired_instructions",
                 "reason": "historical_unrecoverable", "members": [{"sample": "p", "tool": "iva"}]},
            ):
                with self.subTest(kind=record["kind"]):
                    self.make_bundle(root, [{**record, "evidence": "diagnostics/report.json"}])
                    with self.assertRaisesRegex(ValueError, "report path must be absolute"):
                        load_bundle(root, REFS, VERSION, good_panel())

    def test_batch_resolution_only_exact_current_missing_metrics(self):
        p_arms, s_arms = good_arms(), good_arms()
        del p_arms["iva"]["metrics"]["retired_instructions"]
        del s_arms["iva"]["metrics"]["retired_instructions"]
        p = panel(physical=("p",), synthetic=("s",),
                  rows=(row("p", p_arms), row("s", s_arms)))
        artifact = {"kind": "resolution_batch", "metric": "retired_instructions",
                    "reason": "historical_unrecoverable",
                    "members": [{"sample": "p", "tool": "iva"}, {"sample": "s", "tool": "iva"}]}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.make_bundle(root, [artifact])
            _, resolved, _, _, _ = load_bundle(root, REFS, VERSION, p)
            self.assertEqual(len(resolved), 2)
            with self.assertRaisesRegex(ValueError, "not an unresolved missing metric"):
                load_bundle(root, REFS, VERSION, good_panel())

    def test_shared_campaign_is_plain_json_and_bound_to_cohort(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            evidence = {"image_versions": [VERSION]}
            self.assertIsNone(read_campaign(root, {}, evidence))
            pin = {"source": SOURCE, "identity": IMAGE,
                   "manifest": {"real": "a" * 64, "synthetic": "b" * 64}}
            (root / "campaign.json").write_text(json.dumps(pin))
            with patch("benchmarks.work_evidence.campaign_manifest",
                       return_value=pin["manifest"]):
                self.assertEqual(read_campaign(root, {}, evidence), pin)
                with self.assertRaisesRegex(ValueError, "source/image unavailable"):
                    read_campaign(root, {}, {"image_versions": []})
            with patch("benchmarks.work_evidence.campaign_manifest", return_value={}):
                with self.assertRaisesRegex(ValueError, "manifest changed"):
                    read_campaign(root, {}, evidence)

    def test_tag_binding_uses_exact_measured_image_not_tag_commit(self):
        evidence = {"image_versions": [VERSION]}
        binding = {"source": SOURCE, "target": MAIN, "identity": IMAGE}
        with patch("benchmarks.work_evidence.panel_from_snapshot", return_value=good_panel()):
            baseline = baseline_from_snapshot({}, evidence, "v0.1.0-alpha.8",
                                              binding=binding)
            self.assertEqual(baseline.source, SOURCE)
            self.assertEqual(baseline.identity, IMAGE)
            with self.assertRaises(ValueError):
                baseline_from_snapshot({}, evidence, "v0.1.0-alpha.8",
                                       binding={**binding, "identity": "9" * 64})

    def test_tag_uses_common_rivals_without_copying_candidate(self):
        from benchmarks.performance_tag import TaggedVersion, check_performance_tag
        old = good_arms()
        current = good_arms()
        del old["iva"]["metrics"]["retired_instructions"]
        current["ivanka"]["metrics"]["retired_instructions"] *= 2
        old_panel = panel(physical=("p",), synthetic=(), rows=(row("p", old),))
        new_panel = panel(physical=("p",), synthetic=(), rows=(row("p", current),))
        baseline = TaggedVersion("v0.1.0-alpha.8", SOURCE, old_panel, IMAGE)
        self.assertEqual(check_performance_tag(new_panel, MAIN, baseline)["reason"],
                         "matched_rival_evidence_required")
        enriched = baseline_with_common_rivals(baseline, new_panel)
        self.assertEqual(enriched.panel.rows[0].arms["iva"], new_panel.rows[0].arms["iva"])
        self.assertEqual(enriched.panel.rows[0].arms["ivanka"], old_panel.rows[0].arms["ivanka"])
        self.assertIsNone(old_panel.rows[0].value("retired_instructions", "iva"))
        self.assertNotEqual(check_performance_tag(new_panel, MAIN, enriched)["reason"],
                            "matched_rival_evidence_required")
        self.assertEqual((enriched.tag, enriched.source, enriched.identity),
                         (baseline.tag, baseline.source, baseline.identity))

    def test_tag_common_rivals_rejects_changed_signed_observation(self):
        from benchmarks.performance_tag import TaggedVersion
        old = good_arms()
        baseline = TaggedVersion("v0.1.0-alpha.8", SOURCE,
                                 panel(physical=("p",), synthetic=(), rows=(row("p", old),)), IMAGE)
        for change in ("metric", "status", "missing", "manifest"):
            current = good_arms()
            name = "p"
            if change == "metric":
                current["iva"]["metrics"]["retired_instructions"] *= 2
            elif change == "status":
                current["iva"] = {"status": "failed"}
            elif change == "missing":
                del current["iva"]
            else:
                name = "q"
            candidate = panel(physical=(name,), synthetic=(), rows=(row(name, current),))
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "tag "):
                baseline_with_common_rivals(baseline, candidate)

    def test_new_preferred_pilot_does_not_reset_qualified_anchor(self):
        p = good_arms()
        s = good_arms()
        del s["ivanka"]
        anchor = panel(physical=("p",), synthetic=("s",), rows=(row("p", p), row("s", s)))
        p = good_arms()
        del p["ivanka"]
        pilot = panel(physical=("p",), synthetic=("s",),
                      rows=(row("p", p), row("s", good_arms())))
        other = {**VERSION, "identity": "6" * 64, "container_image_id": "6" * 64,
                 "source_epoch": 99}
        evidence = {"image_versions": [VERSION, other]}
        def projection(report, evidence, version):
            return anchor if version["identity"] == IMAGE else pilot
        with patch("benchmarks.work_evidence.panel_from_snapshot", side_effect=projection):
            selected, _, report = qualification_selection({}, evidence, anchor_identity=IMAGE)
            self.assertEqual(selected, VERSION)
            self.assertTrue(report["target_provisional"])
            self.assertEqual(report["joint_evaluated_candidates"], 0)
            self.assertEqual(report["scope_leaders"]["physical"]["qualified"], [IMAGE])
            selected, _, report = qualification_selection({}, evidence, identity=other["identity"])
            self.assertEqual(selected, other)
            self.assertTrue(report["target_provisional"])
            self.assertTrue(report["inspection_only"])
            campaign = {"source": other["source_commit"], "identity": other["identity"]}
            selected, _, report = qualification_selection({}, evidence, campaign=campaign)
            self.assertEqual(selected, other)
            self.assertFalse(report["target_provisional"])
            self.assertFalse(report["bridge_plan"]["needed"])
            selected, _, report = qualification_selection({}, evidence, campaign=campaign,
                                                           identity=IMAGE)
            self.assertEqual(selected, VERSION)
            self.assertTrue(report["target_provisional"])
        with patch("benchmarks.work_evidence.panel_from_snapshot",
                   side_effect=lambda r, e, v: anchor if v["identity"] == IMAGE else good_panel()):
            selected, _, report = qualification_selection({}, evidence, anchor_identity=IMAGE)
            self.assertEqual(selected, other)
            self.assertEqual(report["joint_evaluated_candidates"], 1)

    def test_cross_cohort_bridge_and_campaign_costs(self):
        missing = good_arms()
        del missing["ivanka"]
        anchor = panel(physical=("p",), synthetic=("s",),
                       rows=(row("p", good_arms()), row("s", missing)))
        pilot = panel(physical=("p",), synthetic=("s",),
                      rows=(row("p", missing), row("s", good_arms())))
        other = {**VERSION, "identity": "6" * 64, "container_image_id": "6" * 64,
                 "source_epoch": 99}
        third = {**other, "identity": "7" * 64, "container_image_id": "7" * 64}
        evidence = {"image_versions": [VERSION, other, third]}
        with patch("benchmarks.work_evidence.panel_from_snapshot",
                   side_effect=lambda r, e, v: anchor if v["identity"] == IMAGE else pilot):
            _, _, result = qualification_selection({}, evidence, anchor_identity=IMAGE)
            self.assertEqual(len(result["matched_comparisons"]), 3)
            self.assertTrue(all(r["additional_first_attempts"] == 1 for r in result["candidates"]))
            bridge = result["bridge_plan"]
            self.assertEqual(bridge["physical_reference"], IMAGE)
            self.assertEqual(bridge["new_attempts"], 3)
            self.assertEqual(bridge["kind"], "development_bridge_not_holdout")
            self.assertEqual([e["first_attempts"] for e in bridge["experiments"]],
                             [["p"], ["p"], ["s"]])
            self.assertEqual(qualification_selection({}, evidence, anchor_identity=IMAGE)[2],
                             result)

    def test_failed_attempts_separate_from_first_attempt_cost(self):
        failed = good_arms()
        failed["ivanka"] = {"status": "failed"}
        p = panel(physical=("p",), synthetic=("s",),
                  rows=(row("p", good_arms()), row("s", failed)))
        with patch("benchmarks.work_evidence.panel_from_snapshot", return_value=p):
            _, _, result = qualification_selection({}, {"image_versions": [VERSION]},
                                                   anchor_identity=IMAGE)
            self.assertEqual(result["selected"]["additional_first_attempts"], 0)
            self.assertEqual(result["selected"]["failed_comparable_attempts"], 1)
            self.assertFalse(result["selected"]["joint_alignment_obligations_satisfied"])

    def test_equal_joint_progress_does_not_reward_newness(self):
        newer = {**VERSION, "identity": "6" * 64, "container_image_id": "6" * 64,
                 "source_epoch": 99}
        with patch("benchmarks.work_evidence.panel_from_snapshot", return_value=good_panel()):
            _, _, report = qualification_selection({}, {"image_versions": [newer, VERSION]},
                                                   anchor_identity=IMAGE)
            self.assertEqual(report["selected"]["identity"], IMAGE)
            self.assertIn("stable_tie_break", report["reason"])
            _, _, report = qualification_selection({}, {"image_versions": [newer, VERSION]})
            self.assertEqual(report["selected"]["identity"], IMAGE)
            self.assertFalse(report["bridge_plan"]["needed"])

    def test_version_inventory_never_includes_overlay_images(self):
        overlay = {**VERSION, "kind": "overlay", "identity": "5" * 64,
                   "source_epoch": 999}
        evidence = {"image_versions": [VERSION, overlay]}
        self.assertEqual(integrated_versions(evidence), [VERSION])
        with patch("benchmarks.work_evidence.panel_from_snapshot", return_value=good_panel()):
            with self.assertRaises(ValueError):
                qualification_selection({}, evidence, identity=overlay["identity"])

    def test_canonical_manifest_and_partial_snapshot(self):
        def run(cohort, prefix, count):
            return {"cohort": cohort, "expected_sample_count": count,
                    "source_manifest_sha256": "1" * 64,
                    "alignment_revision": "uncovered_whole_seed_max_v1",
                    "tools": ["ivanka", "iva", "abyss", "haploflow", "megahit",
                              "spades", "velvet"],
                    "samples": [{"alias": f"{prefix}{i:03d}",
                                 "failures": ["abyss"],
                                 "score": {"iva": 999},
                                 "diagnostics": {"iva": {
                                     "covered_alignment_score": 900,
                                     "peak_ram_observed_mib": 1,
                                     "uncovered_exact_mean_pair_nll": 20,
                                     "exact_coverage_breadth_ge_1": 1,
                                     "kernel_instructions_user": 1234}}}
                                for i in range(1, count + 1)]}
        report = {"runs": [run("real", "R", 198), run("synthetic", "H", 464)]}
        self.assertEqual(len(manifest(report)), 2)
        version = {**VERSION, "cases": [
            {"cohort": "real", "canonical_alias": "R001", "outcome": "success",
             "covered_score": 950, "input_sha256": "8" * 64,
             "evidence_sha256": "9" * 64, "diagnostics": {}},
            {"cohort": "synthetic", "canonical_alias": "H001-1111111111111111",
             "input_variant": "1" * 64, "outcome": "success", "covered_score": 9999},
        ]}
        panel = panel_from_snapshot(report, {}, version)
        self.assertEqual(len(panel.rows), 662)
        r = next(r for r in panel.rows if r.id == "R001")
        self.assertEqual(r.value("covered_alignment", "ivanka"), 950)
        self.assertEqual(r.value("covered_alignment", "iva"), 900)
        self.assertEqual(r.value("peak_ram", "iva"), 1048576)
        self.assertEqual(r.value("likelihood", "iva"), 20)
        self.assertIsNone(r.value("exact_coverage", "iva"))
        self.assertIsNone(r.value("retired_instructions", "iva"))
        self.assertIsNone(r.value("covered_alignment", "abyss"))
        h = next(r for r in panel.rows if r.id == "H001")
        self.assertFalse(h.success("ivanka"))
        report["runs"][0]["samples"].pop()
        with self.assertRaises(ValueError):
            manifest(report)

    def test_repeat_ranges_require_distinct_successful_receipts(self):
        case = {"canonical_alias": "R001", "input_sha256": "8" * 64,
                "outcome": "success", "evidence_sha256": "9" * 64,
                "diagnostics": {"peak_ram_observed_mib": 10}}
        other = {**case, "evidence_sha256": "a" * 64,
                 "diagnostics": {"peak_ram_observed_mib": 12}}
        self.assertEqual(ram_repeat_spans({"cases": [case], "other_attempts": [case]}), {})
        self.assertEqual(ram_repeat_spans({"cases": [case], "other_attempts": [other]}),
                         {"R001": 2 * 1048576})
        counted = {**case, "diagnostics": {"kernel_instructions_user": 100}}
        recounted = {**other, "diagnostics": {"kernel_instructions_user": 140}}
        self.assertEqual(repeat_spans({"cases": [counted], "other_attempts": [recounted]}),
                         {"instructions": {"R001": 40}})
        changed = {**other, "evidence_sha256": "9" * 64,
                   "diagnostics": {"peak_ram_observed_mib": 11}}
        with self.assertRaisesRegex(ValueError, "changed its measurement"):
            repeat_spans({"cases": [case], "other_attempts": [changed]})

    def test_latest_tag_numeric_order_not_lexicographic(self):
        refs = ("a refs/tags/v0.1.0-alpha.9^{}\n"
                "b refs/tags/v0.1.0-alpha.10^{}\n"
                "c refs/tags/v0.1.0-alpha.99\n"
                "d refs/tags/assembler-bench-independent-2026-11-24^{}\n")
        with patch("benchmarks.work_evidence.subprocess.check_output", return_value=refs):
            self.assertEqual(latest_tag(), "v0.1.0-alpha.10")


COUNTED_PINS = {"replaced_evidence_sha256": "a" * 64, "counted_evidence_sha256": "b" * 64,
                "input_sha256": "c" * 64}


class CountedAttempts(unittest.TestCase):

    def version(self, **later):
        failed = {"cohort": "real", "canonical_alias": "R1", "outcome": "failure",
                  "evidence_sha256": "a" * 64, "input_sha256": "c" * 64}
        success = {"cohort": "real", "canonical_alias": "R1", "outcome": "success",
                   "evidence_sha256": "b" * 64, "input_sha256": "c" * 64,
                   "covered_score": 10.0, **later}
        return {"identity": IMAGE, "cases": [failed], "other_attempts": [success]}, failed

    def test_counts_only_the_pinned_later_success(self):
        from benchmarks.work_evidence import COUNTED_ATTEMPTS, apply_counted_attempts
        version, failed = self.version()
        decisions = {(IMAGE, "real", "R1"): COUNTED_PINS}
        out = apply_counted_attempts(version, {("real", "R1"): failed}, decisions)
        self.assertEqual(out[("real", "R1")]["evidence_sha256"], "b" * 64)
        other = dict(version, identity="5" * 64)
        self.assertIs(apply_counted_attempts(other, {("real", "R1"): failed}, decisions)[("real", "R1")], failed)
        for bad in ({"input_sha256": "d" * 64}, {"outcome": "failure"}, {"input_variant": "x"},
                    {"canonical_alias": "R2"}):
            version, failed = self.version(**bad)
            with self.assertRaises(ValueError):
                apply_counted_attempts(version, {("real", "R1"): failed}, decisions)
        version, failed = self.version()
        with self.assertRaises(ValueError):
            apply_counted_attempts(version, {("real", "R1"): dict(failed, evidence_sha256="e" * 64)}, decisions)
        # A rerun of a measured success counts only with both outcomes pinned.
        success_first = dict(failed, outcome="success")
        rerun = {(IMAGE, "real", "R1"): dict(COUNTED_PINS, replaced_outcome="success",
                                             counted_outcome="failure")}
        version, _ = self.version(outcome="failure")
        out = apply_counted_attempts(dict(version, cases=[success_first]),
                                     {("real", "R1"): success_first}, rerun)
        self.assertEqual(out[("real", "R1")]["evidence_sha256"], "b" * 64)
        self.assertEqual(out[("real", "R1")]["outcome"], "failure")
        with self.assertRaises(ValueError):  # success replaced only when pinned so
            apply_counted_attempts(dict(version, cases=[success_first]),
                                   {("real", "R1"): success_first}, decisions)
        version, _ = self.version()
        with self.assertRaises(ValueError):  # the rerun's outcome is pinned too
            apply_counted_attempts(dict(version, cases=[success_first]),
                                   {("real", "R1"): success_first}, rerun)
        r128 = ("66d6acfbdd11e6a6b3e4a02cc147f39d7a896fb9f43a21b69680d4c988d78bdd", "real", "R128")
        # 2026-12-31 founder exception: f6a9b22e's R038, whose disk-starved
        # timeout is replaced by its fourth try.
        r038 = ("820c6e7db90ff61be7bdad11b192511906c8ebe7bd3391ace44d2940f51a5310", "real", "R038")
        retried = {k for k, v in COUNTED_ATTEMPTS.items()
                   if k not in (r128, r038) and v.get("replaced_outcome", "failure") == "failure"}
        self.assertIn(r128, COUNTED_ATTEMPTS)
        self.assertIn(r038, COUNTED_ATTEMPTS)
        self.assertEqual(len(retried), 66)
        self.assertEqual({(i, c) for i, c, _ in retried}, {(
            "726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real")})


if __name__ == "__main__":
    unittest.main()
