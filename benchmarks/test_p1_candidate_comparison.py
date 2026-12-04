import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.expanded import p1_candidate_comparison as c
from benchmarks.uncovered_consensus import COVERED_SYNTHETIC_ORIGIN
from benchmarks.weighted_alignment import ROSTER


def row(name, score, image="a"*64, source="b"*40):
    def arm(v, digest):
        return {"status":"success", "score":v, "sha256":digest,
                "score_origin":COVERED_SYNTHETIC_ORIGIN}
    return {"id":name,"cohort":"synthetic","family":"test","input_sha256":"c"*64,
            "truth_validation":{"test":True},
            "results":{k:arm(score,image) if k=="ivanka" else arm(100,"d"*64) for k in ROSTER},
            "provenance":{"candidate_image":image,"candidate_source_commit":source,
                "frozen_results_sha256":c.PINS["phase-synthetic464/results.jsonl"],"original_arms_rerun":False}}


def summary(rows):
    r=rows[0]
    return {"schema":c.READBACK,"alignment_revision":c.REVISION,
            "candidate_source_commit":r["provenance"]["candidate_source_commit"],
            "candidate_image":r["provenance"]["candidate_image"],
            "cohort_sha256":c.PINS["cohort.json"],
            "frozen_results_sha256":c.PINS["phase-synthetic464/results.jsonl"],
            "release_qualified":False,"attempted":len(rows),"successful":len(rows),
            "remaining":[f"missing{i}" for i in range(464-len(rows))],"all_attempted":False}


class ComparisonTests(unittest.TestCase):
    def test_matched_floor_and_signed_delta(self):
        a={"x":row("x",95),"y":row("y",80),"z":row("z",100)}
        b={"x":row("x",80),"y":row("y",95),"z":row("z",100)}
        r=c.compare(a,b)
        self.assertEqual((r["paired"],r["wins"],r["losses"],r["ties"]),(3,1,1,1))
        self.assertEqual((r["new_floor_passes"],r["new_floor_failures"]),(1,1))
        self.assertEqual(r["mean_delta"],0)
        self.assertFalse(r["qualification_claim"])

    def test_missing_and_unavailable_are_not_ties(self):
        a=row("x",95); b=row("x",80)
        b["results"]["ivanka"].update(status="failed",score=None)
        r=c.compare({"x":a,"y":row("y",100)},{"x":b,"z":row("z",100)})
        self.assertEqual(r["paired"],0)
        self.assertEqual(r["ties"],0)
        self.assertEqual(r["status_counts"],{"incumbent_unavailable":1,"incumbent_missing":1,"current_missing":1})

    def test_rivals_and_input_must_match(self):
        a,b=row("x",95),row("x",80)
        for changed in (dict(b,input_sha256="e"*64),dict(b,truth_validation={}),
                        dict(b,results={**b["results"],"iva":{}})):
            with self.assertRaisesRegex(ValueError,"matched input or frozen rivals"):
                c.compare({"x":a},{"x":changed})

    def test_pinned_readback_and_unique_rows(self):
        a=row("x",95); s=summary([a])
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp); m=p/"matrix.jsonl"; q=p/"summary.json"
            m.write_text(json.dumps(a)+"\n");q.write_text(json.dumps(s))
            pin=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
            got, meta=c.load(p,pin(m),pin(q))
            self.assertEqual(got,{"x":a})
            self.assertEqual(meta["attempted"],1)
            with self.assertRaisesRegex(ValueError,"pin differs"):
                c.load(p,"0"*64,pin(q))
            with self.assertRaisesRegex(ValueError,"row identity"):
                c.index([a,a],s)
            with self.assertRaisesRegex(ValueError,"row identity"):
                c.index([dict(a,provenance={**a["provenance"],"original_arms_rerun":True})],s)
            with self.assertRaisesRegex(ValueError,"roster"):
                c.index([a],dict(s,remaining=[]))
