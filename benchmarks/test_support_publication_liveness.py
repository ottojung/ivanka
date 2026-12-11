"""Support family clocks attach only to the independently verified snapshot."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from benchmarks.assembler_bench import branch_data
from benchmarks.assembler_bench import read_support_coverage as coverage
from benchmarks.test_paired_consistency_publication import base, report
from scripts import benchmark_liveness_observer as observer


def marker(sha, *, eligible=10, kmer=1, continuity=1, paired=1):
    signed=coverage.empty()
    row=signed["real"]["covered"]
    row["eligible"]=eligible
    for n,v in (("kmer",kmer),("continuity",continuity),("paired",paired)):
        row[n]["statuses"].update(measured=v,missing=eligible-v)
    return "VERIFIED_READ_SUPPORT_COVERAGE "+json.dumps({
        "snapshot_commit":sha,"denominator":"source-bound prior read-metric stages",
        "signed":signed})


class LivenessTests(unittest.TestCase):
    def test_marker_after_readback_only(self):
        r=report(base())
        frame=branch_data.pack({n:json.dumps(r if n=="runs.json" else {}).encode()
                               for n in branch_data.ASSETS})
        with tempfile.TemporaryDirectory() as directory:
            branch=branch_data.Branch(directory)
        branch.tip=Mock(return_value="b"*40)
        branch.read=Mock(return_value=frame)
        branch.git=Mock()
        with patch("builtins.print") as out,self.assertRaisesRegex(ValueError,"advanced"):
            branch_data.publish_with_coverage(branch,frame,"a"*40)
        out.assert_not_called()
        with patch("builtins.print") as out:
            branch_data.publish_with_coverage(branch,frame,"b"*40)
        key,raw=out.call_args_list[2].args
        self.assertEqual(key,"VERIFIED_READ_SUPPORT_COVERAGE")
        self.assertEqual(json.loads(raw)["snapshot_commit"],"b"*40)

    def test_snapshot_pairing_and_duplicate_rejection(self):
        a,b="a"*40,"b"*40
        def branch(sha):return "VERIFIED_BENCHMARK_DATA_BRANCH "+sha
        done="NEUTRAL_DATA_BRANCH_VERIFIED 2026-12-08T00:00:00Z"
        self.assertEqual(observer.publication_observation([branch(a),marker(a),done,branch(b)])
                         ["reported_verified_sha"],a)
        self.assertNotIn("reported_support_coverage",observer.publication_observation(
            [branch(a),marker(a),done,branch(b),done]))
        for lines in ([branch(b),marker(a),done], [branch(a),marker(a),marker(a),done],
                      [branch(a),"VERIFIED_READ_SUPPORT_COVERAGE {",done]):
            observed=observer.publication_observation(lines)
            self.assertTrue(observed["support_coverage_invalid"])
            self.assertNotIn("reported_support_coverage",observed)

    def test_partition_and_defined_count_validation(self):
        sha="a"*40
        raw=marker(sha).split(" ",1)[1]
        for field,value in (("eligible",True),("eligible",9)):
            r=json.loads(raw);r["signed"]["real"]["covered"][field]=value
            with self.assertRaises(ValueError):observer.support_counts(json.dumps(r),sha)
        r=json.loads(raw)
        k=r["signed"]["real"]["covered"]["kmer"]["defined"]
        k[next(iter(k))]=2
        with self.assertRaises(ValueError):observer.support_counts(json.dumps(r),sha)

    def test_independent_stalls_and_high_water(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            index,pub,worker=(root/name for name in ("i","p","w"))
            index.write_text('{"entries":{}}')
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued":0,"pending_compute":0,"cached_awaiting_publication":0}\n')
            def publish(sha, **kwargs):
                pub.write_text("VERIFIED_BENCHMARK_DATA_BRANCH "+sha+"\n"+marker(sha,**kwargs)+
                               "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-08T00:00:00Z\n")
            publish("a"*40)
            a=observer.collect(index,pub,worker,{},0,require_support_coverage=True)
            publish("b"*40,eligible=12,kmer=2)
            b=observer.collect(index,pub,worker,a,2701)
            self.assertNotIn("kmer_support_no_observed_progress",b["warnings"])
            self.assertIn("paired_support_no_observed_progress",b["warnings"])
            self.assertIn("continuity_support_no_observed_progress",b["warnings"])
            publish("c"*40,eligible=13,kmer=1)
            c=observer.collect(index,pub,worker,b,2800)
            publish("d"*40,eligible=14,kmer=2)
            d=observer.collect(index,pub,worker,c,5502)
            self.assertIn("kmer_support_no_observed_progress",d["warnings"])
            saved=deepcopy(d)
            pub.write_text("VERIFIED_BENCHMARK_DATA_BRANCH "+"e"*40+
                           "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-08T00:00:00Z\n")
            e=observer.collect(index,pub,worker,d,5503)
            self.assertIn("support_coverage_unavailable",e["warnings"])
            self.assertEqual(d,saved)
            self.assertEqual(e["publication"]["support_progress"]["kmer"]["last_change_epoch"],2701)
            self.assertIn("support_coverage_unavailable",observer.collect(
                index,pub,worker,{},0,require_support_coverage=True)["warnings"])
