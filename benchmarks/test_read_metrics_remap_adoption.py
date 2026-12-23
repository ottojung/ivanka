"""One pinned external historical remap attempt, not a general path exception."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from benchmarks.assembler_bench import read_metrics_core as core
from benchmarks.assembler_bench import read_metrics_archive_publication as pub


class RemapAdoptionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.canonical=self.root/"remap"
        self.external=self.root/"legacy"
        self.external.mkdir()
        self.receipt=self.canonical/"receipts/R001.json"
        self.receipt.parent.mkdir(parents=True)
        self.receipt.write_bytes(b"original receipt")
        (self.external/"receipt.json").write_bytes(self.receipt.read_bytes())
        self.adopted=self.canonical/"attempts/remap015ycf/plan.json"
        self.adopted.parent.mkdir(parents=True)
        self.adopted.write_bytes(b"original plan")
        (self.external/"plan.json").write_bytes(self.adopted.read_bytes())
        self.covered=self.external/"conseq.csv"
        self.covered.write_bytes(b"unchanged output")
        self.patches=patch.multiple(core,LEGACY_REMAP_R001=self.external,
                                   LEGACY_REMAP_RECEIPT=core.sha(self.receipt),
                                   LEGACY_REMAP_PLAN=core.sha(self.adopted))
        self.patches.start()
        self.addCleanup(self.patches.stop)

    def resolve(self,alias="R001",cohort="real",covered=None):
        return core.remap_attempt_folder(self.canonical,alias,cohort,self.receipt,
                                         covered or self.covered)

    def test_exact_adopted_attempt(self):
        self.assertEqual(self.resolve(),self.external)
        self.assertEqual(self.resolve(covered=self.adopted.parent/"conseq.csv"),
                         self.adopted.parent)

    def test_refuses_any_other_external_identity(self):
        for alias,cohort in (("R002","real"),("R001","synthetic")):
            with self.assertRaisesRegex(ValueError,"outside"):
                self.resolve(alias,cohort)
        other=self.root/"another"
        other.mkdir()
        with self.assertRaisesRegex(ValueError,"outside"):
            self.resolve(covered=other/"conseq.csv")

    def test_rejects_changed_adopted_plan_even_if_both_copies_agree(self):
        self.adopted.write_bytes(b"altered plan")
        (self.external/"plan.json").write_bytes(self.adopted.read_bytes())
        with self.assertRaisesRegex(ValueError,"evidence differs"):
            self.resolve()

    def test_rejects_changed_receipt_even_if_both_copies_agree(self):
        self.receipt.write_bytes(b"altered receipt")
        (self.external/"receipt.json").write_bytes(self.receipt.read_bytes())
        with self.assertRaisesRegex(ValueError,"evidence differs"):
            self.resolve()

    def test_rejects_symlinked_historical_plan(self):
        (self.external/"plan.json").unlink()
        (self.external/"plan.json").symlink_to(self.adopted)
        with self.assertRaisesRegex(ValueError,"unsafe"):
            self.resolve()

    def test_prior_nonremap_retry_refactor_is_compatible_only_for_exact_pair(self):
        current=core.code_identity()
        key="benchmarks.assembler_bench.uncovered_extended"
        old_sha="0302becd9489c6c80aaef494ff2d00e7b9c1fa2fe41d7f54174e2181a97ea3b3"
        self.assertEqual(current[key],"b8c703cd6a453a8669e23828a5caacd87539a45a75e03ce6bd702adffa512734")
        for variant in (current,
                        {**current,"core_archive":"bf39b22fe3c6d76cb08b1871b37122df52cd15649bde8b3efa07913cc7faa03c",
                         "benchmarks.assembler_bench.read_metrics_sidecar":"ba2f1df586af500c7636d35c12806a63ca42fd733ee32623ff13f8a57da49dff"},
                        {**current,"core_archive":"c2de2e7eec0c59d29e5d5417955ae814d24a641d38d09325bc0a8051d4a4c84a"}):
            old={**variant,key:old_sha}
            self.assertTrue(pub.compatible_archive_implementation(old,current))
            reviewed={**variant,key:"029289dd6c3032e125c2130bdbed0f6d9c6090d1d0e5aca4146b7be283138f18"}
            self.assertTrue(pub.compatible_archive_implementation(reviewed,current))
            self.assertFalse(pub.compatible_archive_implementation({**old,key:"0"*64},current))
            self.assertFalse(pub.compatible_archive_implementation(old,{**current,key:"0"*64}))
            self.assertFalse(pub.compatible_archive_implementation(
                {**old,"benchmarks.read_metrics_oracle":"0"*64},current))

    def test_remap_exit127_fix_is_compatible_only_for_exact_pair(self):
        current=core.code_identity()
        key="benchmarks.assembler_bench.remap_guarded_exec"
        self.assertEqual(current[key],"2ed8d97ea238efd66224b7ad9921aa2452fc0b925003e9d5b0af3d7c9633721e")
        old={**current,key:"c6d8ebb4d7f0731c739f8ed2a0fce33f0361d16503a77db35f2713f6e0b931e4"}
        self.assertTrue(pub.compatible_archive_implementation(old,current))
        self.assertFalse(pub.compatible_archive_implementation({**old,key:"0"*64},current))
        self.assertFalse(pub.compatible_archive_implementation(old,{**current,key:"0"*64}))
        self.assertFalse(pub.compatible_archive_implementation(
            {**old,"benchmarks.read_metrics_oracle":"0"*64},current))

    def test_exact_previous_implementation_only(self):
        current=core.code_identity()
        prior={**current,"core_archive":"c2de2e7eec0c59d29e5d5417955ae814d24a641d38d09325bc0a8051d4a4c84a"}
        self.assertTrue(pub.compatible_archive_implementation(prior,current))
        self.assertFalse(pub.compatible_archive_implementation({**prior,"core_archive":"0"*64},current))
        self.assertFalse(pub.compatible_archive_implementation(
            {**prior,"benchmarks.read_metrics_oracle":"0"*64},current))
