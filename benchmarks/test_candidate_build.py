import json
import unittest

from benchmarks.durable import candidate_build as cb
from benchmarks.expanded import p1_bounded_pilot_runner as runner

COMMIT = "cfa44e2a9c17dd3c5a6fd186c15ee1191e435e33"


class CandidateBuildTest(unittest.TestCase):
    def test_plan_layout_matches_the_committed_plan(self):
        path, _, _ = runner.portable_plan_identity(COMMIT)
        doc = json.loads(path.read_text())
        row = doc["candidates"][0]
        made = cb.plan_doc(
            commit=COMMIT, native=row["native_binary_path"], native_sha=row["native_binary_sha256"],
            native_interp=row["native_interp"], portable=row["portable_binary_path"],
            portable_sha=row["portable_binary_sha256"], receipt=doc["materialization_receipt"]["path"],
            receipt_sha=doc["materialization_receipt"]["sha256"],
            local_elf_sha=doc["materialization_receipt"]["local_elf_evidence_sha256"])
        self.assertEqual(json.dumps(made, indent=2, sort_keys=True) + "\n", path.read_text())
        self.assertEqual(runner.verify_portable_plan(made)["produced"], 1)

    def test_portable_contract(self):
        good = {"interp": runner.PORTABLE_INTERP, "guix_store_runpath": False, "runpath": [],
                "needed": list(runner.PORTABLE_NEEDED), "glibc_minor_versions": [2, 34]}
        cb.check_portable(good)
        cb.check_portable(dict(good, needed=list(runner.PORTABLE_NEEDED_WITH_LIBM)))
        for bad in ({"interp": "/gnu/store/x/ld.so"}, {"runpath": ["/gnu/store/x"]},
                    {"needed": ["libc.so.6"]}, {"glibc_minor_versions": [2, 35]},
                    {"needed": ["libgcc_s.so.1", "libc.so.6", "libm.so.6", "ld-linux-x86-64.so.2"]},
                    {"needed": ["libgcc_s.so.1", "libstdc++.so.6", "libc.so.6",
                                "ld-linux-x86-64.so.2"]}):
            with self.assertRaises(ValueError):
                cb.check_portable(dict(good, **bad))


if __name__ == "__main__":
    unittest.main()
