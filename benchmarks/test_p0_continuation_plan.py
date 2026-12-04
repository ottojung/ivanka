import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.expanded import p0_continuation_plan as c
from benchmarks.expanded.p1_full464_controller import sha256


class ContinuationPlanTests(unittest.TestCase):
    def test_preserves_terminals_and_rejects_hidden_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            ids=["physical-canary-R001","physical-canary-R002","physical-canary-R003"]
            target=ids+["physical-canary-R004"]
            manifest=root/"campaign.json"
            manifest.write_text(json.dumps({"explicit_case_list":ids}))
            a=root/ids[0]/"result";b=root/ids[1]/"result"
            for path in (a,b):
                path.mkdir(parents=True)
                (path/"results.jsonl").write_text("{}\n")
            summary=root/"controller-summary.json"
            rows=[{"case":ids[0],"status":"controller_terminal","evidence_root":str(a)},
                  {"case":ids[1],"status":"controller_terminal","evidence_root":str(b)},
                  {"case":ids[2],"status":"not_launched_after_local_drain"}]
            summary.write_text(json.dumps({"controllers":rows}))
            def batch(path,*_):
                return [(path.parent.name[-4:],"a"*64,
                         {"status":"success","score":1} if path==a else {"status":"failed"})]
            kwargs=dict(campaign_sha=sha256(manifest),summary_sha=sha256(summary),
                        image="b"*64,commit="c"*40,target=target)
            with patch.object(c,"campaign_batches",return_value=[a,b]),patch.object(c,"batch_rows",side_effect=batch):
                report=c.collect(root,**kwargs)
                self.assertEqual(report["ordered_cases"],target[2:])
                self.assertEqual([r["case"] for r in report["successful"]],ids[:1])
                self.assertEqual([r["case"] for r in report["failed_requires_review"]],ids[1:2])
                self.assertFalse(report["launch_authorized"])
                self.assertFalse(report["qualification_claim"])
                for change in ({"summary_sha":"0"*64},{"target":target[1:]},{"target":target+target}):
                    with self.assertRaises(ValueError):
                        c.collect(root,**{**kwargs,**change})
                (root/ids[2]).mkdir()
                with self.assertRaisesRegex(ValueError,"filesystem evidence"):
                    c.collect(root,**kwargs)
                (root/ids[2]).rmdir()
                rows[2]["status"]="controller_unsealed"
                summary.write_text(json.dumps({"controllers":rows}))
                report=c.collect(root,**{**kwargs,"summary_sha":sha256(summary)})
                self.assertEqual(report["ordered_cases"],[target[-1]])
                self.assertEqual(report["blocked_requires_review"],[rows[2]])
