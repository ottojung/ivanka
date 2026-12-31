"""PX canary plans bind the attested image and render one guarded argv."""
import copy
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from assembler_bench import px_canary

_REPO = Path(__file__).resolve().parent.parent
CANARY = _REPO / "benchmarks/exploratory_builds/frozen_unicycler_canary_plan.json"
LINEAGE = _REPO / "benchmarks/exploratory_builds/frozen_unicycler_lineage.json"
TADPOLE_CANARY = (_REPO / "benchmarks/exploratory_builds"
                  / "frozen_tadpole_canary_plan.json")
TADPOLE_LINEAGE = (_REPO / "benchmarks/exploratory_builds"
                   / "frozen_tadpole_lineage.json")


class FakeCase:
    def __init__(self, alias, cohort, directory):
        self.alias, self.cohort, self.source_id = alias, cohort, "source-" + alias
        folder = Path(directory) / alias
        folder.mkdir(parents=True, exist_ok=True)
        self.r1 = folder / "R1.fastq.gz"
        self.r2 = folder / "R2.fastq.gz"
        self.r1.write_bytes(("mate one " + alias).encode())
        self.r2.write_bytes(("mate two " + alias).encode())

    def input_hashes(self):
        return {"R1": px_canary._sha256(self.r1), "R2": px_canary._sha256(self.r2)}

    def public(self):
        return {"alias": self.alias, "cohort": self.cohort,
                "input_sha256": self.input_hashes()}


class FakeSource:
    def __init__(self, cases):
        self._cases = cases

    def cases(self, cohort):
        return list(self._cases[cohort])


def write_receipt_index(root, entries=None):
    """The canonical pool receipt index the canary selection must read."""
    receipts = Path(root) / "receipts"
    receipts.mkdir(parents=True, exist_ok=True)
    (receipts / "index.json").write_text(json.dumps(
        {"schema": px_canary.sched.INDEX_SCHEMA, "entries": entries or {}}))


class TestCanaryPlan(unittest.TestCase):
    def setUp(self):
        self.plan = px_canary.load_plan(CANARY, lineage_path=LINEAGE)
        # Most tests exercise the default replacement contract, so they use
        # the packet without its committed synthetic-selection opt-in. The
        # committed policy itself is asserted by
        # test_real_plan_opts_into_canonical_reuse.
        self.plan.pop("synthetic_case_selection", None)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cases = {
            "physical": FakeCase("PX-R001", "physical", self.tmp.name),
            "synthetic": FakeCase("PX-H001", "synthetic", self.tmp.name),
        }

    def test_real_plan_opts_into_canonical_reuse(self):
        # Every synthetic case is already measured for Unicycler, so the
        # committed packet explicitly reuses the first canonical one instead
        # of pretending an untouched case exists.
        committed = px_canary.load_plan(CANARY, lineage_path=LINEAGE)
        self.assertEqual(px_canary.synthetic_selection(committed),
                         px_canary.CANONICAL_REUSE)

    def test_real_plan_binds_the_frozen_lineage(self):
        self.assertEqual(px_canary.tool_name(self.plan), "unicycler")
        lineage = json.loads(LINEAGE.read_text())
        self.assertEqual(self.plan["final_image_id"],
                         lineage["attested_build"]["final_image_id"])

    def test_lineage_drift_is_rejected(self):
        lineage = json.loads(LINEAGE.read_text())
        lineage["attested_build"]["final_image_id"] = "0" * 64
        with tempfile.NamedTemporaryFile("w", suffix=".json") as handle:
            json.dump(lineage, handle)
            handle.flush()
            with self.assertRaises(px_canary.CanaryError):
                px_canary.load_plan(CANARY, lineage_path=handle.name)

    def test_tadpole_plan_binds_the_rebuilt_lineage(self):
        # The frozen Tadpole packet is plan-only, but every identity an admitted
        # run would use must already bind to the lineage the window attested.
        plan = px_canary.load_plan(TADPOLE_CANARY,
                                   lineage_path=TADPOLE_LINEAGE)
        self.assertEqual(px_canary.tool_name(plan), "tadpole")
        lineage = json.loads(TADPOLE_LINEAGE.read_text())
        attested = lineage["attested_build"]
        self.assertEqual(plan["final_image_id"], attested["final_image_id"])
        self.assertEqual(plan["image_tag"], attested["final_image_tag"])
        self.assertEqual(plan["donor_image_sha256"],
                         attested["donor_image_sha256"])
        self.assertEqual(plan["tool_script_sha256"],
                         lineage["tool_script_sha256"])

    def test_tadpole_lineage_drift_is_rejected(self):
        lineage = json.loads(TADPOLE_LINEAGE.read_text())
        lineage["attested_build"]["final_image_tag"] = \
            "localhost/ivanka-exploratory-tadpole:stale"
        with tempfile.NamedTemporaryFile("w", suffix=".json") as handle:
            json.dump(lineage, handle)
            handle.flush()
            with self.assertRaisesRegex(px_canary.CanaryError,
                                        "image tag drifted"):
                px_canary.load_plan(TADPOLE_CANARY, lineage_path=handle.name)

    def _tool_packet(self):
        """A second tool's packet: identities named by the plan, no donor."""
        plan = copy.deepcopy(self.plan)
        plan.update({
            "schema": "ivanka.exploratory.frozen-tadpole-canary.v1",
            "image_tag": "localhost/ivanka-exploratory-tadpole:3fd7f695-final",
            "final_image_sha256": "1" * 64,
            "final_image_id": "2" * 64,
            "lineage_identity_fields": ["tool_script_sha256"],
            "tool_script_sha256": "3" * 64,
            "lineage_commit": "d" * 40,
        })
        for field in ("spades_core_sha256", "cpp_functions_sha256",
                      "donor_image_id", "donor_image_sha256",
                      "donor_evidence_commit"):
            plan.pop(field, None)
        lineage = {
            "schema": "ivanka.exploratory.frozen-tadpole-lineage.v1",
            "adapter_commit": "d" * 40,
            "tool_script_sha256": "3" * 64,
            "final_image_sha256": "1" * 64,
            "attested_build": {
                "final_image_tag": plan["image_tag"],
                "final_image_id": "2" * 64,
            },
        }
        return plan, lineage

    def _load_packet(self, plan, lineage):
        plan_path = Path(self.tmp.name) / "tool-plan.json"
        lineage_path = Path(self.tmp.name) / "tool-lineage.json"
        plan_path.write_text(json.dumps(plan))
        lineage_path.write_text(json.dumps(lineage))
        return px_canary.load_plan(plan_path, lineage_path=lineage_path)

    def test_a_tool_specific_plan_binds_its_declared_identity(self):
        plan, lineage = self._tool_packet()
        loaded = self._load_packet(plan, lineage)
        self.assertEqual(px_canary.tool_name(loaded), "tadpole")
        self.assertNotIn("donor_image_id", loaded)

    def test_declared_identity_drift_is_rejected(self):
        plan, lineage = self._tool_packet()
        lineage["tool_script_sha256"] = "0" * 64
        with self.assertRaisesRegex(px_canary.CanaryError,
                                    "tool_script_sha256 drifted"):
            self._load_packet(plan, lineage)

    def test_schema_must_name_the_image_tool(self):
        plan, lineage = self._tool_packet()
        plan["schema"] = "ivanka.exploratory.frozen-vicuna-canary.v1"
        with self.assertRaisesRegex(px_canary.CanaryError,
                                    "schema names a different tool"):
            self._load_packet(plan, lineage)

    def test_a_non_legacy_plan_must_declare_identity_fields(self):
        plan, lineage = self._tool_packet()
        plan.pop("lineage_identity_fields")
        with self.assertRaisesRegex(px_canary.CanaryError,
                                    "no lineage identity fields"):
            self._load_packet(plan, lineage)

    def test_identity_field_names_are_validated(self):
        for fields in ([], ["tool_script_sha256", "tool_script_sha256"],
                       [["tool_script_sha256"]], [None],
                       "tool_script_sha256"):
            plan, lineage = self._tool_packet()
            plan["lineage_identity_fields"] = fields
            with self.subTest(fields=fields):
                with self.assertRaises(px_canary.CanaryError):
                    self._load_packet(plan, lineage)

    def test_legacy_plan_still_requires_donor_identities(self):
        plan = json.loads(CANARY.read_text())
        lineage = json.loads(LINEAGE.read_text())
        for field in ("donor_image_id", "donor_image_sha256",
                      "donor_evidence_commit"):
            plan.pop(field, None)
        lineage.pop("donor_image_id", None)
        lineage.pop("donor_evidence_commit", None)
        lineage["attested_build"].pop("donor_image_sha256", None)
        plan_path = Path(self.tmp.name) / "legacy-plan.json"
        lineage_path = Path(self.tmp.name) / "legacy-lineage.json"
        plan_path.write_text(json.dumps(plan))
        lineage_path.write_text(json.dumps(lineage))
        with self.assertRaisesRegex(px_canary.CanaryError,
                                    "must bind its donor identities"):
            px_canary.load_plan(plan_path, lineage_path=lineage_path)

    def test_donor_identities_are_bound_only_when_attested(self):
        plan, lineage = self._tool_packet()
        plan["donor_image_id"] = "4" * 64
        with self.assertRaises(px_canary.CanaryError):
            self._load_packet(plan, lineage)
        plan, lineage = self._tool_packet()
        lineage["donor_image_id"] = "4" * 64
        lineage["attested_build"]["donor_image_sha256"] = "sha256:" + "5" * 64
        with self.assertRaises(px_canary.CanaryError):
            self._load_packet(plan, lineage)
        plan["donor_image_id"] = "4" * 64
        plan["donor_image_sha256"] = "sha256:" + "5" * 64
        self._load_packet(plan, lineage)

    def test_structural_guard_refusals(self):
        for field, value in (("reserve_bytes", 1),
                             ("qualifying", True),
                             ("canaries", {"physical": 2, "synthetic": 1}),
                             ("max_sampled_process_tree_rss_bytes", 1)):
            document = copy.deepcopy(self.plan)
            document[field] = value
            with tempfile.NamedTemporaryFile("w", suffix=".json") as handle:
                json.dump(document, handle)
                handle.flush()
                with self.subTest(field=field):
                    with self.assertRaises(px_canary.CanaryError):
                        px_canary.load_plan(handle.name, lineage_path=LINEAGE)

    def test_no_available_space_field_may_return(self):
        document = copy.deepcopy(self.plan)
        document["min_workspace_free_bytes"] = 0
        with tempfile.NamedTemporaryFile("w", suffix=".json") as handle:
            json.dump(document, handle)
            handle.flush()
            with self.assertRaises(px_canary.CanaryError):
                px_canary.load_plan(handle.name, lineage_path=LINEAGE)

    def test_plan_must_record_the_registry_absence(self):
        for value in (True, None):
            document = copy.deepcopy(self.plan)
            if value is None:
                document.pop("pilot_registry_names_this_image")
            else:
                document["pilot_registry_names_this_image"] = value
            with tempfile.NamedTemporaryFile("w", suffix=".json") as handle:
                json.dump(document, handle)
                handle.flush()
                with self.subTest(value=value):
                    with self.assertRaises(px_canary.CanaryError):
                        px_canary.load_plan(handle.name, lineage_path=LINEAGE)

    def test_registry_naming_the_canary_image_is_refused(self):
        def registry(image, alias="unicycler"):
            return {
                "candidates": [{"id": "unicycler", "image_sha256": "a" * 64,
                                "source_commit": "c" * 40},
                               {"id": alias, "image_sha256": image,
                                "source_commit": "c" * 40}],
                "adapter_branch_commits": {"unicycler": "d" * 40},
            }

        canary = self.plan["final_image_sha256"]
        for alias in ("unicycler", "tadpole"):
            with mock.patch.object(px_canary.exploratory_policy, "checked",
                                   return_value=registry(canary, alias)):
                with self.assertRaisesRegex(px_canary.CanaryError,
                                            "already names the canary"):
                    px_canary._prior_binding("registry", "unicycler",
                                             canary_image=canary)
        prior = "b" * 64
        with mock.patch.object(px_canary.exploratory_policy, "checked",
                               return_value=registry(prior)):
            self.assertEqual(
                px_canary._prior_binding("registry", "unicycler",
                                         canary_image=canary),
                ("a" * 64, "c" * 40, "d" * 40))

    def test_render_matches_the_ordinary_arm_argv(self):
        from assembler_bench import px_execution

        case = self.cases["physical"]
        rendered = px_canary.render(self.plan, case, self.tmp.name,
                                    container_name="px-unicycler-fixture")
        ordinary = px_execution.micall_argv(
            "unicycler", self.plan["final_image_sha256"], case, self.tmp.name,
            timeout=self.plan["max_wall_seconds"], threads=2,
            image_resolver=lambda _image: self.plan["final_image_id"])
        ordinary[ordinary.index("--name") + 1] = "px-unicycler-fixture"
        self.assertEqual(rendered, ordinary)

    def test_case_selection_needs_the_pool_binding(self):
        with self.assertRaises(TypeError):
            px_canary.select_cases(  # noqa: B018 - missing required bindings
                FakeSource({cohort: [case] for cohort, case in self.cases.items()}))

    def test_contract_selection_prefers_a_verifiable_prior_failure(self):
        root = Path(self.tmp.name) / "pool"
        (root / "receipts" / "attempts").mkdir(parents=True)
        write_receipt_index(root)
        physical = [FakeCase("PX-R%03d" % i, "physical", self.tmp.name)
                    for i in (1, 2, 3, 4)]
        synthetic = [FakeCase("PX-H%03d" % i, "synthetic", self.tmp.name)
                     for i in (1, 2, 3)]
        (root / "receipts" / "unicycler-synthetic-PX-H001.json").write_text("{}")
        (root / "receipts" / "attempts"
         / "unicycler-synthetic-PX-H002.attempt-001.json").write_text("{}")
        by_alias = {case.alias: case for case in physical}
        source_commit, adapter_commit = "c" * 40, "d" * 40

        def verify(_root, arm):
            case = by_alias[arm["alias"]]
            base = dict(outcome="failure", image_sha256="a" * 64,
                        source_commit=source_commit,
                        adapter_commit=adapter_commit,
                        input_sha256=case.input_hashes())
            if case.alias == "PX-R001":
                return dict(base, image_sha256="b" * 64)
            if case.alias == "PX-R002":
                swollen = dict(case.input_hashes())
                swollen["R1"] = "0" * 64
                return dict(base, input_sha256=swollen)
            if case.alias == "PX-R003":
                return dict(base, adapter_commit="e" * 40)
            return base

        with mock.patch.object(px_canary, "_arm",
                               side_effect=lambda _r, _t, case: {"alias": case.alias}), \
                mock.patch.object(px_canary.sched, "verify_receipt",
                                  side_effect=verify):
            selected = px_canary.select_cases(
                FakeSource({"physical": physical, "synthetic": synthetic}),
                root=root, tool="unicycler", prior_image="a" * 64,
                source_commit=source_commit, adapter_commit=adapter_commit)
        self.assertEqual(selected["physical"].alias, "PX-R004")
        self.assertEqual(selected["synthetic"].alias, "PX-H003")

    def test_selection_evidence_names_the_prior_receipt(self):
        root = Path(self.tmp.name) / "pool"
        (root / "receipts" / "attempts").mkdir(parents=True)
        receipt = root / "receipts" / "unicycler-physical-PX-R001.json"
        receipt.write_text('{"prior": true}')
        with mock.patch.object(px_canary, "_arm",
                               side_effect=lambda _r, _t, case: {
                                   "alias": case.alias}), \
                mock.patch.object(px_canary.sched, "verify_receipt",
                                  return_value={
                                      "outcome": "failure",
                                      "image_sha256": "a" * 64}):
            evidence = px_canary.selection_evidence(
                self.cases, root=root, tool="unicycler", prior_image="a" * 64)
        self.assertEqual(evidence["physical"]["selection"],
                         "prior_failed_physical")
        self.assertEqual(evidence["physical"]["original_failed_receipt_sha256"],
                         px_canary._sha256(receipt))
        self.assertEqual(evidence["physical"]["original_image_sha256"],
                         "a" * 64)
        self.assertEqual(evidence["synthetic"]["selection"],
                         "first_untouched_synthetic")
        self.assertIsNone(evidence["synthetic"]
                          ["original_failed_receipt_sha256"])
        self.assertIsNone(evidence["synthetic"]["original_image_sha256"])

    def test_selection_evidence_refuses_a_changed_prior_receipt(self):
        root = Path(self.tmp.name) / "changed-pool"
        (root / "receipts" / "attempts").mkdir(parents=True)
        receipt = root / "receipts" / "unicycler-physical-PX-R001.json"
        receipt.write_text('{"now": "success"}')
        with mock.patch.object(px_canary, "_arm",
                               side_effect=lambda _r, _t, case: {
                                   "alias": case.alias}), \
                mock.patch.object(px_canary.sched, "verify_receipt",
                                  return_value={
                                      "outcome": "success",
                                      "image_sha256": "a" * 64}):
            with self.assertRaisesRegex(px_canary.CanaryError,
                                        "changed before evidence"):
                px_canary.selection_evidence(
                    {"physical": self.cases["physical"]}, root=root,
                    tool="unicycler", prior_image="a" * 64)

    def test_contract_selection_fails_closed_without_a_prior_failure(self):
        root = Path(self.tmp.name) / "empty-pool"
        (root / "receipts" / "attempts").mkdir(parents=True)
        with mock.patch.object(px_canary, "_arm", return_value=None):
            with self.assertRaises(px_canary.CanaryError):
                px_canary.select_cases(
                    FakeSource({"physical": [self.cases["physical"]],
                                "synthetic": [self.cases["synthetic"]]}),
                    root=root, tool="unicycler", prior_image="a" * 64,
                    source_commit="c" * 40, adapter_commit="d" * 40)

    def test_untouched_case_skips_a_dangling_receipt_symlink(self):
        root = Path(self.tmp.name) / "dangling-pool"
        (root / "receipts" / "attempts").mkdir(parents=True)
        write_receipt_index(root)
        first = FakeCase("PX-H001", "synthetic", self.tmp.name)
        second = FakeCase("PX-H002", "synthetic", self.tmp.name)
        (root / "receipts" / "unicycler-synthetic-PX-H001.json").symlink_to(
            root / "absent")
        self.assertEqual(
            px_canary._untouched_case([first, second], root,
                                      "unicycler").alias, "PX-H002")

    def test_untouched_case_refuses_when_the_receipt_index_is_unavailable(self):
        # A lost or binned receipts tree must not make every case look
        # untouched: the "first untouched" claim needs the canonical index.
        root = Path(self.tmp.name) / "no-index-pool"
        (root / "receipts" / "attempts").mkdir(parents=True)
        case = FakeCase("PX-H001", "synthetic", self.tmp.name)
        with self.assertRaisesRegex(px_canary.CanaryError,
                                    "receipt index is unavailable"):
            px_canary._untouched_case([case], root, "tadpole")

    def test_untouched_case_refuses_an_invalid_receipt_index(self):
        root = Path(self.tmp.name) / "invalid-index-pool"
        (root / "receipts").mkdir(parents=True)
        case = FakeCase("PX-H001", "synthetic", self.tmp.name)
        for content in ("not json", json.dumps({"schema": "wrong",
                                                "entries": {}}),
                        json.dumps({"schema": px_canary.sched.INDEX_SCHEMA,
                                    "entries": []}),
                        json.dumps([]), json.dumps(None)):
            with self.subTest(content=content):
                (root / "receipts" / "index.json").write_text(content)
                with self.assertRaisesRegex(px_canary.CanaryError,
                                            "receipt index is invalid"):
                    px_canary._untouched_case([case], root, "tadpole")

    def test_untouched_case_honours_the_index_without_a_receipt_file(self):
        # The index is the canonical history: an entry there is a measurement
        # even when the individual receipt file is no longer on disk.
        root = Path(self.tmp.name) / "indexed-pool"
        (root / "receipts" / "attempts").mkdir(parents=True)
        first = FakeCase("PX-H001", "synthetic", self.tmp.name)
        second = FakeCase("PX-H002", "synthetic", self.tmp.name)
        identifier = px_canary.sched.receipt_id(
            dict(tool_id="tadpole", cohort="synthetic", alias="PX-H001"))
        write_receipt_index(root, {identifier: "f" * 64})
        self.assertEqual(
            px_canary._untouched_case([first, second], root,
                                      "tadpole").alias, "PX-H002")
        with self.assertRaisesRegex(px_canary.CanaryError,
                                    "no untouched synthetic case"):
            px_canary._untouched_case([first], root, "tadpole")

    def test_untouched_case_fails_closed_when_every_case_is_measured(self):
        # A fully measured tool has no unspent synthetic case (the current
        # Tadpole admission blocker). The contract must refuse rather than
        # reuse a measured receipt or a retry history for a canary.
        root = Path(self.tmp.name) / "measured-pool"
        (root / "receipts" / "attempts").mkdir(parents=True)
        write_receipt_index(root)
        case = FakeCase("PX-H001", "synthetic", self.tmp.name)
        receipt = root / "receipts" / "unicycler-synthetic-PX-H001.json"
        attempt = (root / "receipts" / "attempts"
                   / "unicycler-synthetic-PX-H001.attempt-001.json")
        for record in (receipt, attempt):
            with self.subTest(record=record.name):
                record.write_text("{}")
                with self.assertRaisesRegex(px_canary.CanaryError,
                                            "no untouched synthetic case"):
                    px_canary._untouched_case([case], root, "unicycler")
                record.unlink()

    def _measure(self, root, tool, case, *, outcome="success",
                 image="b" * 64):
        """Publish one real prior receipt and index it canonically."""
        receipt = (Path(root) / "receipts"
                   / ("%s-%s-%s.json" % (tool, case.cohort, case.alias)))
        receipt.parent.mkdir(parents=True, exist_ok=True)
        receipt.write_text(json.dumps({"outcome": outcome,
                                       "image_sha256": image}))
        digest = px_canary._sha256(receipt)
        index = Path(root) / "receipts" / "index.json"
        data = json.loads(index.read_text())
        data["entries"][px_canary.sched.receipt_id(
            dict(tool_id=tool, cohort=case.cohort, alias=case.alias))] = digest
        index.write_text(json.dumps(data))
        return receipt, digest

    def test_synthetic_selection_policy_is_validated(self):
        self.assertEqual(px_canary.synthetic_selection(self.plan),
                         px_canary.FIRST_UNTOUCHED)
        document = copy.deepcopy(self.plan)
        document["synthetic_case_selection"] = px_canary.CANONICAL_REUSE
        with tempfile.NamedTemporaryFile("w", suffix=".json") as handle:
            json.dump(document, handle)
            handle.flush()
            loaded = px_canary.load_plan(handle.name, lineage_path=LINEAGE)
        self.assertEqual(px_canary.synthetic_selection(loaded),
                         px_canary.CANONICAL_REUSE)
        document["synthetic_case_selection"] = "reuse-anything"
        with tempfile.NamedTemporaryFile("w", suffix=".json") as handle:
            json.dump(document, handle)
            handle.flush()
            with self.assertRaisesRegex(px_canary.CanaryError,
                                        "not a known policy"):
                px_canary.load_plan(handle.name, lineage_path=LINEAGE)

    def test_canonical_reuse_is_ordered_by_source_identity_not_outcome(self):
        root = Path(self.tmp.name) / "reuse-pool"
        (root / "receipts" / "attempts").mkdir(parents=True)
        write_receipt_index(root)
        first = FakeCase("PX-H001", "synthetic", self.tmp.name)
        second = FakeCase("PX-H002", "synthetic", self.tmp.name)
        _receipt, second_digest = self._measure(root, "unicycler", second)
        self.assertEqual(
            px_canary._measured_case([first, second], root,
                                     "unicycler")[0].alias, "PX-H002")
        _receipt, first_digest = self._measure(root, "unicycler", first,
                                              outcome="failure")
        case, prior = px_canary._measured_case([first, second], root,
                                               "unicycler")
        # PX-H001 is chosen although PX-H002 succeeded: outcome is not a key.
        self.assertEqual(case.alias, "PX-H001")
        self.assertEqual(prior["prior_receipt_sha256"], first_digest)
        self.assertEqual(prior["prior_receipt_outcome"], "failure")

    def test_canonical_reuse_refuses_a_pool_with_no_measurement(self):
        root = Path(self.tmp.name) / "unmeasured-pool"
        (root / "receipts" / "attempts").mkdir(parents=True)
        write_receipt_index(root)
        with self.assertRaisesRegex(px_canary.CanaryError,
                                    "no measured synthetic case"):
            px_canary._measured_case(
                [FakeCase("PX-H001", "synthetic", self.tmp.name)], root,
                "unicycler")

    def test_canonical_reuse_evidence_records_the_prior_receipt(self):
        root = Path(self.tmp.name) / "reuse-evidence-pool"
        (root / "receipts" / "attempts").mkdir(parents=True)
        write_receipt_index(root)
        case = FakeCase("PX-H001", "synthetic", self.tmp.name)
        _receipt, digest = self._measure(root, "unicycler", case,
                                         outcome="success", image="b" * 64)
        evidence = px_canary.selection_evidence(
            {"synthetic": case}, root=root, tool="unicycler",
            prior_image="a" * 64,
            synthetic_selection=px_canary.CANONICAL_REUSE)["synthetic"]
        self.assertEqual(evidence["selection"], "reused_measured_synthetic")
        self.assertEqual(evidence["prior_receipt_sha256"], digest)
        self.assertEqual(evidence["prior_receipt_outcome"], "success")
        self.assertEqual(evidence["prior_image_sha256"], "b" * 64)
        self.assertIsNone(evidence["original_failed_receipt_sha256"])
        self.assertIsNone(evidence["original_image_sha256"])

    def test_admission_records_reused_measured_synthetic(self):
        root = Path(self.tmp.name) / "reuse-admission-pool"
        (root / "receipts" / "attempts").mkdir(parents=True)
        write_receipt_index(root)
        synthetic = self.cases["synthetic"]
        prior_receipt, prior_digest = self._measure(
            root, "unicycler", synthetic, outcome="success")
        physical = self.cases["physical"]
        physical_receipt = (root / "receipts"
                            / "unicycler-physical-PX-R001.json")
        physical_receipt.write_text('{"prior": "failed physical"}')
        plan = copy.deepcopy(self.plan)
        plan["synthetic_case_selection"] = px_canary.CANONICAL_REUSE
        baseline = Path(self.tmp.name) / "reuse-baseline.json"
        baseline.write_text(json.dumps({"root": str(root)}))
        results = Path(self.tmp.name) / "reuse-results"
        seen = []

        def operate(_registry, _baseline, tool, mode, argv, _reserve):
            seen.append((tool, mode, list(argv)))
            return {"status": "finished"}

        def verify(_root, arm):
            case = {"PX-R001": physical,
                    "PX-H001": synthetic}[arm["alias"]]
            return {"outcome": "failure", "image_sha256": "a" * 64,
                    "source_commit": "c" * 40, "adapter_commit": "d" * 40,
                    "input_sha256": case.input_hashes()}

        with mock.patch.object(px_canary, "_prior_binding",
                               return_value=("a" * 64, "c" * 40, "d" * 40)), \
                mock.patch.object(px_canary, "_arm",
                                  side_effect=lambda _r, _t, case: {
                                      "alias": case.alias}), \
                mock.patch.object(px_canary.sched, "verify_receipt",
                                  side_effect=verify):
            receipts = px_canary.admission(
                plan, "registry", baseline,
                FakeSource({"physical": [physical],
                            "synthetic": [synthetic]}), results,
                lineage_path=LINEAGE, operate=operate,
                container_names={"physical": "px-p",
                                 "synthetic": "px-s"})
        self.assertEqual(len(seen), 2)
        record = json.loads((results / "results-synthetic"
                             / "canary-receipt.json").read_text())
        self.assertEqual(receipts["synthetic"]["selection"],
                         "reused_measured_synthetic")
        self.assertEqual(record["selection"], "reused_measured_synthetic")
        self.assertEqual(record["selection_evidence"]["prior_receipt_sha256"],
                         prior_digest)
        self.assertEqual(record["selection_evidence"]["prior_receipt_outcome"],
                         "success")
        # Reuse reads the prior case; it never rewrites its receipt or index.
        self.assertEqual(px_canary._sha256(prior_receipt), prior_digest)
        index = json.loads((root / "receipts" / "index.json").read_text())
        self.assertEqual(index["entries"][px_canary.sched.receipt_id(
            dict(tool_id="unicycler", cohort="synthetic",
                 alias=synthetic.alias))], prior_digest)

    def test_render_is_the_guarded_foreground_command(self):
        argv = px_canary.render(self.plan, self.cases["physical"],
                                self.tmp.name,
                                container_name="px-unicycler-fixture")
        self.assertEqual(argv[:8], ["podman", "run", "--rm", "--pull=never",
                                    "--userns=host", "--cpus=2", "--name",
                                    "px-unicycler-fixture"])
        self.assertEqual(argv.count(self.plan["final_image_id"]), 1)
        self.assertEqual(argv[-4:], ["/results", "--denovo", "--keep_scratch",
                                     "--all_projects"])
        self.assertEqual(argv[argv.index("--entrypoint") + 1],
                         "/opt/venv/bin/python")
        for flag in ("--cidfile", "--memory", "--network", "--net", "-m"):
            self.assertFalse(any(token == flag or token.startswith(flag + "=")
                                 for token in argv))
        self.assertTrue(argv[argv.index("-v") + 1].endswith(":/reads:ro"))
        self.assertTrue(argv[argv.index("-v", argv.index("-v") + 1) + 1]
                        .endswith(":/results:rw"))

    def test_render_refuses_a_flag_the_launcher_must_own(self):
        document = copy.deepcopy(self.plan)
        document["forbidden_podman_flags"].append("--timeout")
        with self.assertRaises(px_canary.CanaryError):
            px_canary.render(document, self.cases["physical"], self.tmp.name)

    def test_render_refuses_predeclared_native_flags(self):
        document = copy.deepcopy(self.plan)
        document["required_native_flags"].append("--rm")
        with self.assertRaises(px_canary.CanaryError):
            px_canary.render(document, self.cases["physical"], self.tmp.name)

    def _good_final(self):
        return mock.Mock(stdout=self.plan["final_image_id"] + " sha256:"
                         + self.plan["final_image_sha256"] + "\n")

    def _good_donor(self):
        return mock.Mock(stdout=self.plan["donor_image_id"] + " "
                         + self.plan["donor_image_sha256"] + "\n")

    def test_image_identity_requires_the_attested_digest(self):
        with mock.patch.object(px_canary.subprocess, "run",
                               side_effect=[self._good_final(),
                                            self._good_donor()]):
            identity = px_canary.image_identity(self.plan, "/dev/null")
        self.assertEqual(identity["image_digest"],
                         "sha256:" + self.plan["final_image_sha256"])
        bad = mock.Mock(stdout=self.plan["final_image_id"] + " sha256:" + "0" * 64)
        with mock.patch.object(px_canary.subprocess, "run",
                               side_effect=[bad, self._good_donor()]):
            with self.assertRaises(px_canary.CanaryError):
                px_canary.image_identity(self.plan, "/dev/null")
        missing = subprocess.CalledProcessError(
            125, ["podman"], stderr="image not known")
        with mock.patch.object(px_canary.subprocess, "run",
                               side_effect=missing):
            with self.assertRaisesRegex(px_canary.CanaryError,
                                        "attested image is not inspectable"):
                px_canary.image_identity(self.plan, "/dev/null")
        truncated = mock.Mock(stdout=self.plan["final_image_id"])
        with mock.patch.object(px_canary.subprocess, "run",
                               side_effect=[truncated, self._good_donor()]):
            with self.assertRaises(px_canary.CanaryError):
                px_canary.image_identity(self.plan, "/dev/null")

    def test_image_identity_verifies_the_attested_donor(self):
        with mock.patch.object(px_canary.subprocess, "run",
                               side_effect=[self._good_final(),
                                            self._good_donor()]):
            identity = px_canary.image_identity(self.plan, "/dev/null")
        self.assertEqual(identity["donor_image_id"],
                         self.plan["donor_image_id"])
        self.assertEqual(identity["donor_image_digest"],
                         self.plan["donor_image_sha256"])

    def test_image_identity_rejects_a_donor_only_loss(self):
        missing = subprocess.CalledProcessError(
            125, ["podman"], stderr="image not known")
        with mock.patch.object(px_canary.subprocess, "run",
                               side_effect=[self._good_final(), missing]):
            with self.assertRaisesRegex(px_canary.CanaryError,
                                        "attested donor image is not "
                                        "inspectable"):
                px_canary.image_identity(self.plan, "/dev/null")

    def test_image_identity_rejects_a_donor_mismatch(self):
        wrong = mock.Mock(stdout=self.plan["donor_image_id"] + " sha256:"
                          + "0" * 64 + "\n")
        with mock.patch.object(px_canary.subprocess, "run",
                               side_effect=[self._good_final(), wrong]):
            with self.assertRaisesRegex(px_canary.CanaryError,
                                        "local donor image digest differs"):
                px_canary.image_identity(self.plan, "/dev/null")

    def test_image_identity_skips_a_plan_without_a_donor(self):
        loaded = self._load_packet(*self._tool_packet())
        good = mock.Mock(stdout=loaded["final_image_id"] + " sha256:"
                         + loaded["final_image_sha256"] + "\n")
        with mock.patch.object(px_canary.subprocess, "run",
                               return_value=good) as run:
            identity = px_canary.image_identity(loaded, "/dev/null")
        self.assertEqual(run.call_count, 1)
        self.assertNotIn("donor_image_id", identity)

    def _admission(self, results, operate, evidence):
        baseline = Path(self.tmp.name) / "baseline.json"
        baseline.write_text(json.dumps({"root": self.tmp.name}))
        write_receipt_index(self.tmp.name)
        binding = ("a" * 64, "c" * 40, "d" * 40)
        with mock.patch.object(px_canary, "_prior_binding",
                               return_value=binding), \
                mock.patch.object(px_canary, "select_cases",
                                  return_value=self.cases), \
                mock.patch.object(px_canary, "selection_evidence",
                                  return_value=evidence):
            return px_canary.admission(
                self.plan, "registry", baseline,
                FakeSource({cohort: [case] for cohort, case
                            in self.cases.items()}), results,
                lineage_path=LINEAGE, operate=operate,
                container_names={"physical": "px-p", "synthetic": "px-s"})

    @staticmethod
    def _evidence():
        return {
            "physical": {"selection": "prior_failed_physical",
                         "original_failed_receipt_sha256": "1" * 64,
                         "original_image_sha256": "a" * 64},
            "synthetic": {"selection": "first_untouched_synthetic",
                          "original_failed_receipt_sha256": None,
                          "original_image_sha256": None},
        }

    def test_admission_writes_no_receipt_when_the_launcher_refuses(self):
        results = Path(self.tmp.name) / "refused"

        def refuse(*args, **kwargs):
            raise BlockingIOError(11, "Resource temporarily unavailable")

        with self.assertRaises(BlockingIOError):
            self._admission(results, refuse, self._evidence())
        self.assertFalse((results / "results-physical"
                          / "canary-receipt.json").exists())

    def test_admission_writes_no_receipt_for_a_failed_launcher_state(self):
        results = Path(self.tmp.name) / "failed-state"
        states = iter(({"status": "finished"}, {"status": "failed"}))

        def operate(*args, **kwargs):
            return next(states)

        with self.assertRaises(px_canary.CanaryError):
            self._admission(results, operate, self._evidence())
        for cohort in ("physical", "synthetic"):
            self.assertFalse((results / ("results-" + cohort)
                              / "canary-receipt.json").exists())

    def test_admission_refuses_to_overwrite_an_existing_receipt(self):
        for cohort in ("physical", "synthetic"):
            results = Path(self.tmp.name) / ("existing-" + cohort)
            receipt = results / ("results-" + cohort) / "canary-receipt.json"
            receipt.parent.mkdir(parents=True)
            receipt.write_text('{"prior": true}\n')
            seen = []

            def operate(*args, seen=seen, **kwargs):
                seen.append(args)
                return {"status": "finished"}

            with self.subTest(cohort=cohort):
                with self.assertRaisesRegex(px_canary.CanaryError,
                                            "refusing to overwrite"):
                    self._admission(results, operate, self._evidence())
                self.assertEqual(seen, [])
                self.assertEqual(receipt.read_text(), '{"prior": true}\n')

    def test_admission_refuses_a_linked_receipt_path(self):
        results = Path(self.tmp.name) / "linked"
        receipt = results / "results-physical" / "canary-receipt.json"
        receipt.parent.mkdir(parents=True)
        receipt.symlink_to(results / "absent")
        with self.assertRaisesRegex(px_canary.CanaryError,
                                    "refusing to overwrite"):
            self._admission(results, lambda *args: {"status": "finished"},
                            self._evidence())

    def test_racing_receipt_is_never_replaced(self):
        results = Path(self.tmp.name) / "racing"

        def operate(*args, **kwargs):
            receipt = results / "results-physical" / "canary-receipt.json"
            receipt.parent.mkdir(parents=True, exist_ok=True)
            receipt.write_text('{"winner": "other"}\n')
            return {"status": "finished"}

        with self.assertRaisesRegex(px_canary.CanaryError,
                                    "refusing to overwrite"):
            self._admission(results, operate, self._evidence())
        self.assertEqual(
            (results / "results-physical" / "canary-receipt.json").read_text(),
            '{"winner": "other"}\n')
        self.assertFalse(
            (results / "results-synthetic" / "canary-receipt.json").exists())

    def test_link_failure_withdraws_the_already_published_receipt(self):
        results = Path(self.tmp.name) / "partial-link"
        real_link = os.link
        racing = results / "results-synthetic" / "canary-receipt.json"

        def link(src, dst, **kwargs):
            if Path(dst) == racing:
                racing.parent.mkdir(parents=True, exist_ok=True)
                racing.write_text('{"winner": "other"}\n')
                raise FileExistsError(17, "File exists", str(dst))
            return real_link(src, dst, **kwargs)

        with mock.patch.object(px_canary.os, "link", side_effect=link):
            with self.assertRaisesRegex(px_canary.CanaryError,
                                        "refusing to overwrite"):
                self._admission(results,
                                lambda *args: {"status": "finished"},
                                self._evidence())
        self.assertFalse((results / "results-physical"
                          / "canary-receipt.json").exists())
        self.assertEqual(racing.read_text(), '{"winner": "other"}\n')

    def test_receipt_write_failure_leaves_no_partial_pair(self):
        results = Path(self.tmp.name) / "io-failure"
        real_open = os.open

        def fail_open(path, flags, mode=0o777):
            if "results-synthetic/canary-receipt.json.tmp-" in str(path):
                raise OSError(28, "No space left on device")
            return real_open(path, flags, mode)

        with mock.patch.object(px_canary.os, "open", side_effect=fail_open):
            with self.assertRaisesRegex(px_canary.CanaryError,
                                        "write failed"):
                self._admission(results,
                                lambda *args: {"status": "finished"},
                                self._evidence())
        for cohort in ("physical", "synthetic"):
            self.assertFalse((results / ("results-" + cohort)
                              / "canary-receipt.json").exists())

    def test_admission_binds_the_live_registry_image(self):
        baseline = Path(self.tmp.name) / "baseline.json"
        baseline.write_text(json.dumps({"root": self.tmp.name}))
        registry = {
            "candidates": [{"id": "unicycler",
                            "image_sha256": self.plan["final_image_sha256"],
                            "source_commit": "c" * 40}],
            "adapter_branch_commits": {"unicycler": "d" * 40},
        }
        with mock.patch.object(px_canary.exploratory_policy, "checked",
                               return_value=registry):
            with self.assertRaisesRegex(px_canary.CanaryError,
                                        "already names the canary"):
                px_canary.admission(
                    self.plan, "registry", baseline,
                    FakeSource({cohort: [case] for cohort, case
                                in self.cases.items()}),
                    Path(self.tmp.name) / "bound", lineage_path=LINEAGE,
                    operate=lambda *args: {"status": "finished"})

    def test_admission_records_both_cohorts(self):
        seen = []

        def operate(registry, baseline, tool, mode, argv, reserve):
            seen.append((tool, mode, list(argv)))
            return {"status": "finished", "peak_rss": 1}

        results = Path(self.tmp.name) / "admitted"
        evidence = self._evidence()
        receipts = self._admission(results, operate, evidence)
        self.assertEqual([tool for tool, _, _ in seen],
                         ["unicycler", "unicycler"])
        self.assertEqual({mode for _, mode, _ in seen}, {"pilot"})
        self.assertEqual(set(receipts), {"physical", "synthetic"})
        executed = dict(zip(("physical", "synthetic"), seen))
        for cohort in receipts:
            record = json.loads((results / ("results-" + cohort)
                                 / "canary-receipt.json").read_text())
            tool_seen, mode_seen, argv_seen = executed[cohort]
            self.assertEqual(tool_seen, "unicycler")
            self.assertEqual(mode_seen, "pilot")
            self.assertEqual(record["argv"], argv_seen)
            self.assertEqual(record["launcher_state"],
                             {"status": "finished", "peak_rss": 1})
            hashes = self.cases[cohort].input_hashes()
            self.assertFalse(record["qualifying"])
            self.assertFalse(record["grants_promotion"])
            self.assertFalse(record["pilot_registry_compatible"])
            self.assertEqual(record["image_id"], self.plan["final_image_id"])
            self.assertEqual(record["read_sha256"], hashes)
            self.assertEqual(record["source_input_sha256"], hashlib.sha256(
                json.dumps(hashes, sort_keys=True).encode()).hexdigest())
            self.assertEqual(record["selection"],
                             evidence[cohort]["selection"])
            self.assertEqual(record["selection_evidence"], evidence[cohort])
            self.assertEqual(record["original_failed_receipt_sha256"],
                             evidence[cohort]["original_failed_receipt_sha256"])
            self.assertEqual(record["original_image_sha256"],
                             evidence[cohort]["original_image_sha256"])
            self.assertEqual(record["raw_argv_sha256"], hashlib.sha256(
                repr(argv_seen).encode()).hexdigest())
            self.assertNotIn("argv_sha256", record)

    def test_synthetic_case_is_reselected_immediately_before_its_run(self):
        results = Path(self.tmp.name) / "reselect"
        physical = self.cases["physical"]
        first = self.cases["synthetic"]
        second = FakeCase("PX-H999", "synthetic", self.tmp.name)
        source = FakeSource({"physical": [physical],
                             "synthetic": [first, second]})
        baseline = Path(self.tmp.name) / "baseline.json"
        baseline.write_text(json.dumps({"root": self.tmp.name}))
        write_receipt_index(self.tmp.name)
        operated = []

        def operate(registry, baseline, tool, mode, argv, reserve):
            operated.append(list(argv))
            if len(operated) == 1:
                receipts = Path(self.tmp.name) / "receipts"
                receipts.mkdir(exist_ok=True)
                (receipts / "unicycler-synthetic-PX-H001.json").write_text(
                    "{}")
            return {"status": "finished"}

        def evidence(selected, **_kwargs):
            return {cohort: {"selection": "recorded",
                             "original_failed_receipt_sha256": None,
                             "original_image_sha256": None}
                    for cohort in selected}

        with mock.patch.object(px_canary, "_prior_binding",
                               return_value=("a" * 64, "c" * 40, "d" * 40)), \
                mock.patch.object(px_canary, "select_cases",
                                  return_value={"physical": physical,
                                                "synthetic": first}), \
                mock.patch.object(px_canary, "selection_evidence",
                                  side_effect=evidence):
            px_canary.admission(
                self.plan, "registry", baseline, source, results,
                lineage_path=LINEAGE, operate=operate)

        self.assertIn(str(second.r1.parent) + ":/reads:ro", operated[1])
        self.assertNotIn(str(first.r1.parent) + ":/reads:ro", operated[1])


if __name__ == "__main__":
    unittest.main()
