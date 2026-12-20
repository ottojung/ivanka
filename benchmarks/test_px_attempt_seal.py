"""A later PX attempt gets its own seal; an earlier seal is never rewritten.

The canonical ``terminal_evidence.json`` is immutable once written.  When a
retry succeeds in the same output directory, the only honest way to bind the
new terminal receipt is an attempt-qualified sibling seal.  The stale seal
remains exactly as it was: it is neither success evidence nor a licence to
overwrite it.
"""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from benchmarks import clean_run
from benchmarks import retained_artifacts as r
from benchmarks.assembler_bench import px_retention as px
from benchmarks.assembler_bench import px_cohort_scheduler as sched
from benchmarks.retention_policy import allowed

CID1 = "1" * 64
CID2 = "2" * 64
LOG1 = "3" * 64
LOG2 = "4" * 64


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_attested(path, document):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, sort_keys=True))
    path.with_name(path.name + ".sha256").write_text(digest(path))


class AttemptSealFixture:
    """One canonical arm whose indexed receipt is a successful attempt 2."""

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.tool, self.alias = "minia", "PX-R001"
        self.cohort = "physical"
        self.ident = f"{self.tool}-{self.cohort}-{self.alias}"
        self.arm = {
            "tool_id": self.tool, "cohort": self.cohort, "alias": self.alias,
            "input_sha256": {"R1": "a" * 64, "R2": "b" * 64},
            "source_commit": "c" * 64, "adapter_commit": "d" * 64,
            "image_sha256": "e" * 64}
        self.output = self.root / "outputs" / f"{self.tool}-{self.alias}"
        self.output.mkdir(parents=True)
        self.final = self.output / sched.MAX_ARTIFACT
        self.final.write_text(
            "consensus-percent-cutoff,sequence\nMAX,ACGT\n")
        self.prior = sched.record_outcome(
            self.root, self.arm, None, "failure",
            failure_reason="identity_lost", runner_receipt_sha256=LOG1)
        self.current = sched.record_outcome(
            self.root, self.arm, self.final, "success", seconds=1,
            runner_receipt_sha256=LOG2)
        self.receipt = sched.receipt_path(self.root, self.arm)
        self.prior_path = sched.attempt_path(self.root, self.arm, 1)
        self.cid = CID2
        self.report = {"retention_container_id": CID2,
                       "runner_receipt_sha256": LOG2}
        self.results = (self.root / "results"
                        / (self.ident + "-results.json"))
        self.diagnostics = self.root / "diagnostics" / (self.ident + ".json")
        write_attested(self.results, {"schema": "fixture.results.v1"})
        write_attested(self.diagnostics, {
            "schema": px.DIAGNOSTICS_SCHEMA,
            "output_sha256": self.current["output_sha256"],
            "metrics": {name: {"status": "unavailable",
                               "unavailable_reason": "fixture"}
                        for name in px.METRICS}})
        # The historical attempt-1 failure seal, byte-immutable evidence.
        r.seal_terminal_evidence(
            self.output, {"failure": self.prior, "native_outputs": {}},
            {"receipt": digest(self.prior_path),
             "launcher_log": LOG1, "launcher_container_id": CID1})
        (self.root / ".global-worker.lock").touch()
        (self.root / "state" / "parallel-arm-locks").mkdir(parents=True)

    @property
    def canonical(self):
        return self.output / "terminal_evidence.json"

    @property
    def attempt_seal(self):
        return self.output / "terminal_evidence.attempt-002.json"

    def current_source(self):
        return {"receipt": digest(self.receipt),
                "launcher_log": LOG2,
                "launcher_container_id": CID2,
                self.results.name: digest(self.results),
                self.diagnostics.name: digest(self.diagnostics)}

    def write_attempt_seal(self, source=None):
        r.seal_terminal_evidence(
            self.output,
            {"metrics": {"outputs": {
                sched.MAX_ARTIFACT: {"sha256": self.current["output_sha256"]}}},
             "native_outputs": {}},
            self.current_source() if source is None else source,
            name=self.attempt_seal.name)


def run_retire(fixture, terminal=None):
    terminal = terminal or mock.Mock(return_value={"retired": True})
    with mock.patch.object(px, "_observed_dead", return_value=True), \
         mock.patch.object(px, "terminal_retire", terminal), \
         mock.patch("benchmarks.podman_full_micall.score_outputs",
                    return_value={"outputs": {sched.MAX_ARTIFACT: {
                        "sha256": fixture.current["output_sha256"]}}}), \
         mock.patch("benchmarks.assembler_bench.sam_metrics.public_diagnostics",
                    return_value={"schema": "fixture.diagnostics.v1"}):
        result = px.retire_finished_arm(
            fixture.root, fixture.arm, fixture.current, fixture.report)
    return result, terminal


class AttemptSealWriteTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.fixture = AttemptSealFixture(temporary.name)

    def test_attempt_success_writes_a_sibling_and_preserves_the_old_seal(self):
        fixture = self.fixture
        canonical = fixture.canonical.read_bytes()
        sidecar = (fixture.output / "terminal_evidence.json.sha256").read_bytes()
        _, terminal = run_retire(fixture)
        self.assertEqual(fixture.canonical.read_bytes(), canonical)
        self.assertEqual(
            (fixture.output / "terminal_evidence.json.sha256").read_bytes(),
            sidecar)
        self.assertTrue(fixture.attempt_seal.is_file())
        document = json.loads(fixture.attempt_seal.read_text())
        self.assertEqual(document["source_hashes"], fixture.current_source())
        self.assertEqual(document["metrics"]["outputs"][sched.MAX_ARTIFACT]
                         ["sha256"], fixture.current["output_sha256"])
        self.assertNotIn("failure", document)
        self.assertEqual(terminal.call_args.kwargs["evidence_path"],
                         fixture.attempt_seal)

    def test_repeat_is_idempotent_and_never_rewrites_the_attempt_seal(self):
        fixture = self.fixture
        run_retire(fixture)
        before = fixture.attempt_seal.read_bytes()
        _, terminal = run_retire(fixture)
        self.assertEqual(fixture.attempt_seal.read_bytes(), before)
        self.assertEqual(terminal.call_args.kwargs["evidence_path"],
                         fixture.attempt_seal)

    def test_existing_attempt_seal_with_a_different_binding_is_refused(self):
        fixture = self.fixture
        fixture.write_attempt_seal(source={"receipt": "0" * 64})
        before = fixture.attempt_seal.read_bytes()
        with self.assertRaisesRegex(ValueError, "attempt terminal seal differs"):
            run_retire(fixture)
        self.assertEqual(fixture.attempt_seal.read_bytes(), before)

    def test_prior_receipt_hash_with_a_foreign_payload_is_refused(self):
        fixture = self.fixture
        fixture.canonical.unlink()
        (fixture.output / "terminal_evidence.json.sha256").unlink()
        r.seal_terminal_evidence(
            fixture.output,
            {"failure": {**fixture.prior, "failure_reason": "disk_stop"},
             "native_outputs": {}},
            {"receipt": digest(fixture.prior_path),
             "launcher_log": LOG1, "launcher_container_id": CID1})
        with self.assertRaisesRegex(ValueError, "not bound to a superseded"):
            run_retire(fixture)
        self.assertFalse(fixture.attempt_seal.exists())

    def test_canonical_seal_not_bound_to_an_earlier_attempt_is_refused(self):
        fixture = self.fixture
        fixture.canonical.unlink()
        (fixture.output / "terminal_evidence.json.sha256").unlink()
        r.seal_terminal_evidence(
            fixture.output, {"failure": fixture.prior, "native_outputs": {}},
            {"receipt": "0" * 64, "launcher_log": LOG1,
             "launcher_container_id": CID1})
        before = fixture.canonical.read_bytes()
        with self.assertRaisesRegex(ValueError, "not bound to a superseded"):
            run_retire(fixture)
        self.assertEqual(fixture.canonical.read_bytes(), before)
        self.assertFalse(fixture.attempt_seal.exists())


class AttemptSealBindingTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.fixture = AttemptSealFixture(temporary.name)
        self.store = clean_run.SharedStore(self.fixture.root)

    def test_unique_attempt_seal_binds_the_indexed_receipt(self):
        fixture = self.fixture
        fixture.write_attempt_seal()
        evidence, source, cid, key = clean_run.sealed_binding(
            fixture.output, self.store)
        self.assertEqual(cid, CID2)
        self.assertEqual(key, "px:" + fixture.ident)
        self.assertEqual(source, fixture.current_source())
        self.assertEqual(evidence["metrics"]["outputs"][sched.MAX_ARTIFACT]
                         ["sha256"], fixture.current["output_sha256"])

    def _collided_third_copy(self, table="nuc.csv", content="third intermediate"):
        """Force promotion to refuse so only the collated path can proceed."""
        path = (self.fixture.output
                / ("scratch_" + hashlib.sha256(content.encode()).hexdigest()[:16]
                   + "_" + table))
        path.write_text("unrelated occupant")
        return path

    def _clean_sealed(self):
        with mock.patch.object(self.store, "dead", return_value=True), \
             mock.patch.object(self.store, "lease_active", return_value=False), \
             mock.patch.object(clean_run, "_active_fds", return_value=None):
            return clean_run.clean_sealed(self.fixture.output, self.store, True)

    def test_already_collated_success_can_retire_conflicting_third_copy(self):
        fixture = self.fixture
        fixture.write_attempt_seal()
        scratch=fixture.output/"scratch"
        scratch.mkdir()
        (fixture.output/"nuc.csv").write_text("collated")
        (fixture.output/"scratch_nuc.csv").write_text("retained variant")
        third = "third intermediate"
        (scratch/"nuc.csv").write_text(third)
        # The content-qualified promotion name is occupied by different bytes,
        # so _promotion_plan refuses and the verified-collation path is used.
        collided = self._collided_third_copy(content=third)
        before=fixture.final.read_bytes()
        row=self._clean_sealed()
        self.assertEqual(row["status"],"cleaned")
        self.assertTrue(row["policy_verified"])
        self.assertFalse(scratch.exists())
        self.assertEqual(fixture.final.read_bytes(),before)
        self.assertEqual((fixture.output/"nuc.csv").read_text(),"collated")
        self.assertEqual((fixture.output/"scratch_nuc.csv").read_text(),"retained variant")
        self.assertEqual(collided.read_text(),"unrelated occupant")

    def test_collated_path_refuses_a_scratch_output_with_no_final_copy(self):
        fixture = self.fixture
        fixture.write_attempt_seal()
        scratch=fixture.output/"scratch"
        scratch.mkdir()
        (fixture.output/"nuc.csv").write_text("collated")
        (fixture.output/"scratch_nuc.csv").write_text("retained variant")
        third = "third intermediate"
        (scratch/"nuc.csv").write_text(third)
        collided = self._collided_third_copy(content=third)
        unique = "unique intermediate"
        (scratch/"amino.csv").write_text(unique)
        with self.assertRaisesRegex(ValueError,"scientific scratch output not collated"):
            self._clean_sealed()
        self.assertEqual((scratch/"nuc.csv").read_text(),third)
        self.assertEqual((scratch/"amino.csv").read_text(),unique)
        self.assertEqual(collided.read_text(),"unrelated occupant")
        self.assertEqual((fixture.output/"scratch_nuc.csv").read_text(),"retained variant")

    def test_collated_path_refuses_an_uncollated_native_scratch_output(self):
        fixture = self.fixture
        fixture.write_attempt_seal()
        scratch=fixture.output/"scratch"
        scratch.mkdir()
        (fixture.output/"nuc.csv").write_text("collated")
        (fixture.output/"scratch_nuc.csv").write_text("retained variant")
        third = "third intermediate"
        (scratch/"nuc.csv").write_text(third)
        collided = self._collided_third_copy(content=third)
        native = scratch/"assembly_minia/contigs.fasta"
        native.parent.mkdir()
        native.write_text("native contigs")
        with self.assertRaisesRegex(ValueError,"native scratch output not collated"):
            self._clean_sealed()
        self.assertEqual(native.read_text(),"native contigs")
        self.assertEqual((scratch/"nuc.csv").read_text(),third)
        self.assertEqual(collided.read_text(),"unrelated occupant")

    def test_collated_path_accepts_a_sealed_native_root_copy(self):
        fixture = self.fixture
        native = "native contigs"
        digest = hashlib.sha256(native.encode()).hexdigest()
        r.seal_terminal_evidence(
            fixture.output,
            {"metrics": {"outputs": {sched.MAX_ARTIFACT: {
                "sha256": fixture.current["output_sha256"]}}},
             "native_outputs": {"assembly_minia/contigs.fasta": digest}},
            fixture.current_source(), name=fixture.attempt_seal.name)
        scratch=fixture.output/"scratch"
        scratch.mkdir()
        (fixture.output/"nuc.csv").write_text("collated")
        (fixture.output/"scratch_nuc.csv").write_text("retained variant")
        third = "third intermediate"
        (scratch/"nuc.csv").write_text(third)
        collided = self._collided_third_copy(content=third)
        scratch_native = scratch/"assembly_minia/contigs.fasta"
        scratch_native.parent.mkdir()
        scratch_native.write_text(native)
        root_native = fixture.output/"assembly_minia/contigs.fasta"
        root_native.parent.mkdir()
        root_native.write_text(native)
        row=self._clean_sealed()
        self.assertEqual(row["status"],"cleaned")
        self.assertTrue(row["policy_verified"])
        self.assertFalse(scratch.exists())
        self.assertEqual(root_native.read_text(),native)
        self.assertEqual(collided.read_text(),"unrelated occupant")

    def test_stale_canonical_seal_alone_is_never_accepted(self):
        with self.assertRaisesRegex(ValueError,
                                    "PX terminal seal differs"):
            clean_run.sealed_binding(self.fixture.output, self.store)

    def test_two_seals_binding_the_same_receipt_are_ambiguous(self):
        fixture = self.fixture
        fixture.write_attempt_seal()
        r.seal_terminal_evidence(
            fixture.output,
            {"metrics": {"outputs": {
                sched.MAX_ARTIFACT: {"sha256": fixture.current["output_sha256"]}}},
             "native_outputs": {}},
            fixture.current_source())
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            clean_run.sealed_binding(fixture.output, self.store)

    def test_clean_one_routes_a_superseded_seal_to_the_independent_path(self):
        fixture = self.fixture
        with mock.patch.object(clean_run, "clean_unsealed_px",
                               return_value={"route": "unsealed"}) as unsealed, \
             mock.patch.object(clean_run, "clean_sealed") as sealed:
            result = clean_run.clean_one(fixture.output, self.store, False)
        self.assertEqual(result, {"route": "unsealed"})
        unsealed.assert_called_once()
        sealed.assert_not_called()

    def test_clean_one_prefers_the_sealed_path_once_an_attempt_seal_exists(self):
        fixture = self.fixture
        fixture.write_attempt_seal()
        with mock.patch.object(clean_run, "clean_unsealed_px") as unsealed, \
             mock.patch.object(clean_run, "clean_sealed",
                               return_value={"route": "sealed"}) as sealed:
            result = clean_run.clean_one(fixture.output, self.store, False)
        self.assertEqual(result, {"route": "sealed"})
        sealed.assert_called_once()
        unsealed.assert_not_called()

    def test_clean_one_keeps_a_current_canonical_seal_on_the_sealed_path(self):
        fixture = self.fixture
        fixture.canonical.unlink()
        (fixture.output / "terminal_evidence.json.sha256").unlink()
        r.seal_terminal_evidence(
            fixture.output,
            {"metrics": {"outputs": {
                sched.MAX_ARTIFACT: {"sha256": fixture.current["output_sha256"]}}},
             "native_outputs": {}},
            fixture.current_source())
        with mock.patch.object(clean_run, "clean_unsealed_px") as unsealed, \
             mock.patch.object(clean_run, "clean_sealed",
                               return_value={"route": "sealed"}) as sealed:
            result = clean_run.clean_one(fixture.output, self.store, False)
        self.assertEqual(result, {"route": "sealed"})
        sealed.assert_called_once()
        unsealed.assert_not_called()


class AttemptSealPolicyTests(unittest.TestCase):
    def test_only_the_exact_attempt_seal_shape_is_allowlisted(self):
        self.assertTrue(allowed("terminal_evidence.attempt-002.json"))
        self.assertTrue(allowed("terminal_evidence.attempt-002.json.sha256"))
        self.assertFalse(allowed("terminal_evidence.attempt-2.json"))
        self.assertFalse(allowed("terminal_evidence.attempt-002.json.bak"))
        self.assertFalse(allowed("terminal_evidence.attempt-0002.json"))

    def test_attempt_seal_name_is_bounded(self):
        self.assertEqual(r.attempt_seal_name(2),
                         "terminal_evidence.attempt-002.json")
        for invalid in (0, -1, 1000, "2", True):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    r.attempt_seal_name(invalid)

    def test_deletion_plan_preserves_the_attempt_seal(self):
        with TemporaryDirectory() as td:
            arm = Path(td).resolve()
            (arm / "terminal_evidence.attempt-002.json").write_text("{}")
            (arm / "terminal_evidence.attempt-002.json.sha256").write_text("")
            (arm / "disposable.bin").write_text("x")
            files, _ = r.deletion_plan(arm)
            names = {path.name for path in files}
            self.assertNotIn("terminal_evidence.attempt-002.json", names)
            self.assertNotIn("terminal_evidence.attempt-002.json.sha256", names)
            self.assertIn("disposable.bin", names)

    def test_seal_name_cannot_escape_the_arm(self):
        with TemporaryDirectory() as td:
            arm = Path(td).resolve()
            with self.assertRaisesRegex(ValueError, "invalid evidence filename"):
                r.seal_terminal_evidence(arm, {}, {}, name="../outside.json")
            self.assertFalse((arm.parent / "outside.json").exists())


class AttemptSealSymlinkTests(unittest.TestCase):
    """A seal is evidence only as a regular file inside its own arm."""

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.fixture = AttemptSealFixture(temporary.name)

    def test_symlinked_canonical_seal_is_refused(self):
        fixture = self.fixture
        outside = fixture.root / "outside-evidence.json"
        outside.write_bytes(fixture.canonical.read_bytes())
        fixture.canonical.unlink()
        fixture.canonical.symlink_to(outside)
        with self.assertRaises(r.RetentionGateError):
            run_retire(fixture)
        self.assertFalse(fixture.attempt_seal.exists())

    def test_symlinked_attempt_seal_is_refused(self):
        fixture = self.fixture
        outside = fixture.root / "outside-attempt.json"
        outside.write_text("{}")
        fixture.attempt_seal.symlink_to(outside)
        with self.assertRaises(r.RetentionGateError):
            run_retire(fixture)

    def test_symlinked_seal_sidecar_is_refused(self):
        fixture = self.fixture
        sidecar = fixture.output / "terminal_evidence.json.sha256"
        outside = fixture.root / "outside.sha256"
        outside.write_bytes(sidecar.read_bytes())
        sidecar.unlink()
        sidecar.symlink_to(outside)
        with self.assertRaises(r.RetentionGateError):
            r.sealed_document(fixture.canonical)

    def test_symlinked_arm_output_directory_is_refused(self):
        fixture = self.fixture
        real = fixture.output.with_name(fixture.output.name + "-real")
        fixture.output.rename(real)
        fixture.output.symlink_to(real, target_is_directory=True)
        result, terminal = run_retire(fixture)
        self.assertIsNone(result)
        terminal.assert_not_called()


class AttemptSealDeadlineTests(unittest.TestCase):
    """Nothing is sealed or deleted while the exact container may be alive."""

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.fixture = AttemptSealFixture(temporary.name)

    def test_live_container_never_seals_or_retires(self):
        fixture = self.fixture
        canonical = fixture.canonical.read_bytes()
        terminal = mock.Mock()
        with mock.patch.object(px, "_observed_dead", return_value=False), \
             mock.patch.object(px, "terminal_retire", terminal):
            result = px.retire_finished_arm(
                fixture.root, fixture.arm, fixture.current, fixture.report)
        self.assertIsNone(result)
        terminal.assert_not_called()
        self.assertEqual(fixture.canonical.read_bytes(), canonical)
        self.assertFalse(fixture.attempt_seal.exists())

    def test_dead_probe_is_rechecked_inside_terminal_retire(self):
        fixture = self.fixture
        scratch = fixture.output / "scratch"
        scratch.mkdir()
        disposable = scratch / "temporary.fastq"
        disposable.write_text("read")
        with mock.patch.object(px, "_observed_dead",
                               side_effect=[True, False]), \
             mock.patch("benchmarks.podman_full_micall.score_outputs",
                        return_value={"outputs": {sched.MAX_ARTIFACT: {
                            "sha256": fixture.current["output_sha256"]}}}), \
             mock.patch("benchmarks.assembler_bench.sam_metrics.public_diagnostics",
                        return_value={"schema": "fixture.diagnostics.v1"}):
            with self.assertRaisesRegex(r.RetentionGateError,
                                        "container has not terminated"):
                px.retire_finished_arm(
                    fixture.root, fixture.arm, fixture.current, fixture.report)
        self.assertTrue(disposable.exists())

    def test_retirement_receives_an_on_disk_seal_bound_to_its_sources(self):
        fixture = self.fixture
        seen = {}

        def terminal(arm, *, evidence_path, container_dead, source_hashes):
            seen["path"] = Path(evidence_path)
            seen["document"] = r.sealed_document(evidence_path)
            seen["source"] = source_hashes
            seen["dead"] = container_dead()
            return {"retired": True}

        run_retire(fixture, mock.Mock(side_effect=terminal))
        self.assertEqual(seen["path"], fixture.attempt_seal)
        self.assertEqual(seen["document"]["source_hashes"], seen["source"])
        self.assertTrue(seen["dead"])

    def test_consensus_digest_mismatch_is_refused_before_sealing(self):
        fixture = self.fixture
        canonical = fixture.canonical.read_bytes()
        with mock.patch.object(px, "_observed_dead", return_value=True), \
             mock.patch.object(px, "terminal_retire") as terminal, \
             mock.patch("benchmarks.podman_full_micall.score_outputs",
                        return_value={"outputs": {sched.MAX_ARTIFACT: {
                            "sha256": "0" * 64}}}), \
             mock.patch("benchmarks.assembler_bench.sam_metrics.public_diagnostics",
                        return_value={"schema": "fixture.diagnostics.v1"}):
            with self.assertRaisesRegex(ValueError,
                                        "terminal PX consensus differs"):
                px.retire_finished_arm(
                    fixture.root, fixture.arm, fixture.current, fixture.report)
        terminal.assert_not_called()
        self.assertEqual(fixture.canonical.read_bytes(), canonical)
        self.assertFalse(fixture.attempt_seal.exists())

    def test_missing_publication_evidence_is_refused_before_sealing(self):
        fixture = self.fixture
        fixture.diagnostics.unlink()
        (fixture.diagnostics.parent / (fixture.diagnostics.name + ".sha256")).unlink()
        with self.assertRaisesRegex(ValueError, "attested before retention"):
            run_retire(fixture)
        self.assertFalse(fixture.attempt_seal.exists())


class FailedAttemptFixture:
    """One canonical arm whose indexed receipt is a failed attempt 2."""

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.tool, self.alias = "minia", "PX-R002"
        self.cohort = "physical"
        self.ident = f"{self.tool}-{self.cohort}-{self.alias}"
        self.arm = {
            "tool_id": self.tool, "cohort": self.cohort, "alias": self.alias,
            "input_sha256": {"R1": "a" * 64, "R2": "b" * 64},
            "source_commit": "c" * 64, "adapter_commit": "d" * 64,
            "image_sha256": "e" * 64}
        self.output = self.root / "outputs" / f"{self.tool}-{self.alias}"
        self.output.mkdir(parents=True)
        self.prior = sched.record_outcome(
            self.root, self.arm, None, "failure",
            failure_reason="disk_stop", runner_receipt_sha256=LOG1)
        self.current = sched.record_outcome(
            self.root, self.arm, None, "failure",
            failure_reason="identity_lost", runner_receipt_sha256=LOG2)
        self.receipt = sched.receipt_path(self.root, self.arm)
        self.prior_path = sched.attempt_path(self.root, self.arm, 1)
        self.cid = CID2
        self.report = {"retention_container_id": CID2,
                       "runner_receipt_sha256": LOG2}
        (self.root / ".global-worker.lock").touch()

    @property
    def canonical(self):
        return self.output / "terminal_evidence.json"

    @property
    def attempt_seal(self):
        return self.output / "terminal_evidence.attempt-002.json"

    def seal_canonical(self, receipt, receipt_path, log, cid):
        r.seal_terminal_evidence(
            self.output, {"failure": receipt, "native_outputs": {}},
            {"receipt": digest(receipt_path), "launcher_log": log,
             "launcher_container_id": cid})


def run_failed_retire(fixture, terminal=None):
    terminal = terminal or mock.Mock(return_value={"retired": True})
    with mock.patch.object(px, "_observed_dead", return_value=True), \
         mock.patch.object(px, "terminal_retire", terminal):
        result = px.retire_finished_arm(
            fixture.root, fixture.arm, fixture.current, fixture.report)
    return result, terminal


class AttemptSealFailureTests(unittest.TestCase):
    """A failed later attempt is sealed only by evidence for that attempt."""

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.fixture = FailedAttemptFixture(temporary.name)

    def test_current_failure_seal_is_used_for_failure_receipt_retirement(self):
        fixture = self.fixture
        fixture.seal_canonical(fixture.current, fixture.receipt, LOG2, CID2)
        before = fixture.canonical.read_bytes()
        _, terminal = run_failed_retire(fixture)
        self.assertEqual(terminal.call_args.kwargs["evidence_path"],
                         fixture.canonical)
        self.assertEqual(fixture.canonical.read_bytes(), before)
        document = json.loads(fixture.canonical.read_text())
        self.assertEqual(document["failure"], fixture.current)
        self.assertEqual(
            document["source_hashes"],
            {"receipt": digest(fixture.receipt), "launcher_log": LOG2,
             "launcher_container_id": CID2})

    def test_stale_canonical_seal_cannot_retire_a_failed_later_attempt(self):
        fixture = self.fixture
        fixture.seal_canonical(fixture.prior, fixture.prior_path, LOG1, CID1)
        before = fixture.canonical.read_bytes()
        with self.assertRaisesRegex(ValueError,
                                    "not bound to the current receipt"):
            run_failed_retire(fixture)
        self.assertEqual(fixture.canonical.read_bytes(), before)
        self.assertFalse(fixture.attempt_seal.exists())

    def test_terminal_retirement_failure_is_not_swallowed(self):
        fixture = self.fixture
        fixture.seal_canonical(fixture.current, fixture.receipt, LOG2, CID2)
        before = fixture.canonical.read_bytes()
        terminal = mock.Mock(side_effect=r.RetentionGateError("fixture refusal"))
        with self.assertRaisesRegex(r.RetentionGateError, "fixture refusal"):
            run_failed_retire(fixture, terminal)
        self.assertEqual(fixture.canonical.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
