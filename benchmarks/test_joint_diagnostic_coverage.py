from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import branch_data
from benchmarks.assembler_bench import joint_diagnostic_coverage as joint
from benchmarks.test_exact_likelihood_publication import base, report, proof


class JointCoverageTests(unittest.TestCase):
    def test_single_denominator_and_no_mutation(self):
        b = base()
        data = report(b)
        with tempfile.TemporaryDirectory() as directory:
            store = joint.exact.Cache(Path(directory) / "cache")
            store.put(b, "covered", proof(b))
            joint.exact.apply(data, store)
        before = deepcopy(data)
        result = joint.summarize(data)
        self.assertEqual(result["likelihood"]["real"]["covered"]["fixed"]["measured"], 1)
        self.assertEqual(result["support"]["real"]["covered"]["kmer"]["statuses"]["missing"], 1)
        self.assertEqual(result["likelihood"]["real"]["covered"]["eligible"], 1)
        self.assertEqual(result["support"]["real"]["covered"]["eligible"], 1)
        self.assertFalse(result["qualification_claim"])
        self.assertEqual(data, before)

    def test_reject_denominator_disagreement(self):
        data = report(base())
        invalid = joint.support.summarize(data)
        invalid["signed"]["real"]["covered"]["eligible"] += 1
        with patch.object(joint.support, "summarize", return_value=invalid):
            with self.assertRaisesRegex(ValueError, "eligible stage count differs"):
                joint.summarize(data)

    def test_latest_fetch_exactly_one_frame(self):
        data = report(base())
        frame = branch_data.pack({n: json.dumps(data if n == "runs.json" else {}).encode()
                                  for n in branch_data.ASSETS})
        with patch.object(joint.branch_data, "Branch") as branch, \
                patch("sys.argv", ["joint"]), patch("sys.stdout", new_callable=io.StringIO) as out:
            branch.return_value.tip.return_value = "a" * 40
            branch.return_value.read.return_value = frame
            joint.main()
            branch.return_value.tip.assert_called_once_with()
            branch.return_value.read.assert_called_once_with("a" * 40)
            self.assertEqual(json.loads(out.getvalue())["snapshot_commit"], "a" * 40)

    def test_local_pin_and_incomplete_argument_rejection(self):
        data = report(base())
        frame = branch_data.pack({n: json.dumps(data if n == "runs.json" else {}).encode()
                                  for n in branch_data.ASSETS})
        with patch.object(joint.branch_data, "read_local_commit", return_value=frame) as read, \
                patch("sys.argv", ["joint", "--snapshot-repository", "/unused",
                                   "--snapshot", "b" * 40]), \
                patch("sys.stdout", new_callable=io.StringIO) as out:
            joint.main()
            read.assert_called_once_with(Path("/unused"), "b" * 40)
            self.assertEqual(json.loads(out.getvalue())["snapshot_commit"], "b" * 40)
        with patch("sys.argv", ["joint", "--snapshot", "b" * 40]):
            with self.assertRaisesRegex(ValueError, "both local signed"):
                joint.main()
