"""Frozen rival replacement-input arms replay through the same signed diagnostics."""
import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks import work_candidate_synthetic_diagnostics as c

IMAGE = "a" * 64
INPUT = "b" * 64
NUC = ("seed,q-cutoff,query.nuc.pos,coverage\n"
       "HIV1B-seed,15,1,120\nHIV1B-seed,15,2,80\nHIV1B-seed,0,2,999\n")
REMAP = "type,count\nraw,400\nunmapped,40\n"


def version(tool="megahit", identity=IMAGE, source="c" * 40):
    return {"tool": tool, "kind": "image", "identity": identity,
            "container_image_id": identity, "source_commit": source}


def arm_folder(root):
    folder = Path(root)
    (folder / "nuc.csv").write_text(NUC)
    (folder / "remap_counts.csv").write_text(REMAP)
    return folder


def seal(nuc=None, conseq="d" * 64):
    nuc = nuc or hashlib.sha256(NUC.encode()).hexdigest()
    return {"metrics": {"outputs": {"conseq.csv": {"sha256": conseq},
                                    "nuc.csv": {"sha256": nuc}}}}


class RivalCalibrationDiagnostics(unittest.TestCase):
    binding = {"identity": IMAGE, "input_sha256": INPUT, "tool": "megahit"}
    arm = {"final_dominant": {"conseq_csv_sha256": "d" * 64}}

    def test_only_signed_roster_images_are_replayed(self):
        self.assertEqual(c.arm_tool(version()), "megahit")
        self.assertEqual(c.arm_tool(version("ivanka")), "ivanka")
        for bad in (version("quast"), {**version(), "kind": "source"},
                    {**version(), "container_image_id": "e" * 64}):
            with self.assertRaisesRegex(ValueError, "not a signed roster image"):
                c.arm_tool(bad)

    def test_rival_binding_selects_its_one_frozen_version(self):
        evidence = {"image_versions": [version(), version("spades", "e" * 64),
                                       version("megahit", "f" * 64)]}
        binding = {"tool": "megahit", "identity": IMAGE, "source_commit": "c" * 40}
        self.assertEqual(c.version_for(evidence, binding), version())
        with self.assertRaisesRegex(ValueError, "no unique signed version"):
            c.version_for(evidence, {**binding, "source_commit": "9" * 40})
        with self.assertRaisesRegex(ValueError, "no unique signed version"):
            c.version_for({"image_versions": [version(), version()]}, binding)

    def test_rival_reports_carry_their_own_schema(self):
        self.assertEqual(c.report_schema({**self.binding, "sample": "H001"}), c.RIVAL_SCHEMA)
        self.assertEqual(c.report_schema({"sample": "H001"}), c.SCHEMA)

    def test_unmapped_proof_is_pinned_to_the_sealed_covered_stage(self):
        with TemporaryDirectory() as tmp:
            folder = arm_folder(tmp)
            proof = c.rival_unmapped(self.binding, self.arm, seal(), folder=folder)
            self.assertEqual((proof["raw_reads"], proof["unmapped_reads"]), (400, 40))
            self.assertEqual(proof["total_q15_depth"], 200)
            self.assertEqual(proof["conseq_sha256"], "d" * 64)
            # The compact retained copy replays to the identical proof.
            retained = c.unmapped_tables(folder)
            self.assertEqual(c.rival_unmapped(self.binding, self.arm, seal(),
                                              retained=retained), proof)
            with self.assertRaisesRegex(ValueError, "nucleotide table differs"):
                c.rival_unmapped(self.binding, self.arm, seal(nuc="9" * 64), folder=folder)
            with self.assertRaisesRegex(ValueError, "covered stage differs"):
                c.rival_unmapped(self.binding, self.arm, seal(conseq="9" * 64), folder=folder)

    def test_retained_rival_source_needs_its_unmapped_tables(self):
        retained = {"case": json.dumps({"result": {}, "case_id": "x"}), "seal": "{}",
                    "uncovered": ""}
        with self.assertRaisesRegex(ValueError, "invalid retained diagnostic source"):
            c.bind_retained(version(), {**self.binding, "batch": "/arm"}, retained)
        full = {**retained, "nuc": "", "remap_counts": ""}
        with self.assertRaisesRegex(ValueError, "retained diagnostic tool differs"):
            c.bind_retained(version(), {"batch": "/arm", "tool": "spades"}, full)
        with self.assertRaisesRegex(ValueError, "invalid retained diagnostic source"):
            c.bind_retained(version("ivanka"), {"batch": "/arm"}, full)


if __name__ == "__main__":
    unittest.main()
