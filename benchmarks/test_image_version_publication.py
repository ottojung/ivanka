import json
from pathlib import Path
import tempfile
import unittest
from benchmarks.assembler_bench import version_publication as v


class VersionPublicationTests(unittest.TestCase):
    def version(self, image="1"*64, source="a"*40, **kwargs):
        return {**v.version("ivanka",source,image),**kwargs}

    def case(self, fingerprint="2"*64, evidence="3"*64, variant=False):
        return v.case("H001","adapter_tails","synthetic",fingerprint,
                      {"status":"success","score":9000},evidence,variant=variant)

    def test_append_and_retry_preserve_measurement(self):
        one=self.version(cases=[self.case()])
        two=self.version(cases=[self.case(evidence="4"*64)])
        actual=v.merge([one],[two])
        self.assertEqual(actual[0]["cases"],one["cases"])
        self.assertEqual(actual[0]["other_attempts"],two["cases"])
        self.assertEqual(v.merge(actual,[two]),actual)
        changed={**two["cases"][0],"runtime_seconds":1}
        with self.assertRaisesRegex(ValueError,"immutable"):
            v.merge(actual,[{**two,"cases":[changed]}])

    def test_changed_inputs_separate_and_no_fabrication(self):
        a=self.version(cases=[self.case()])
        b=self.version(image="5"*64,cases=[self.case("6"*64,"7"*64,True)])
        v.validate([a,b])
        with self.assertRaisesRegex(ValueError,"mismatched"):
            v.validate([a,{**b,"cases":[self.case("6"*64,"7"*64)]}])
        failed={**a["cases"][0],"outcome":"failure"}
        with self.assertRaisesRegex(ValueError,"failed arm"):
            v.validate([{**a,"cases":[failed]}])
        with self.assertRaisesRegex(ValueError,"unexpected"):
            v.validate([{**a,"cases":[{**a["cases"][0],"private":"/workspace/x"}]}])

    def test_registration_idempotent_and_pinned(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            p=root/"spec.json"
            p.write_text(json.dumps({"schema":"ivanka.p1.selected-readback.v1"}))
            pin=v.digest(p.read_bytes())
            self.assertEqual(v.register("selected",p,pin,registry=root),
                             v.register("selected",p,pin,registry=root))
            with self.assertRaisesRegex(ValueError,"digest"):
                v.register("selected",p,"0"*64,registry=root)

    def test_distinct_overlay_identity(self):
        a=v.version("ivanka","a"*40,"1"*64,artifact="2"*64)
        b=v.version("ivanka","a"*40,"1"*64,artifact="3"*64)
        self.assertNotEqual(a["identity"],b["identity"])
        self.assertEqual(a["container_image_id"],b["container_image_id"])
        v.validate([a,b])

    def test_exact_replay_cache_content_and_scope(self):
        from unittest.mock import patch
        from benchmarks import reference_panel as panel
        from benchmarks.assembler_bench.alignment_replay import exact_alignment_replay_cache
        seqs=["ACGTT","GGAAA"]
        refs=[("ref","ACGT")]
        expected=panel.best_panel_alignment(seqs,refs)
        with patch.object(panel,"best_panel_alignment",wraps=panel.best_panel_alignment) as exact:
            with exact_alignment_replay_cache() as stats:
                a=panel.best_panel_alignment(seqs,refs)
                a["score"]=-100
                self.assertEqual(panel.best_panel_alignment(list(seqs),tuple(refs)),expected)
                self.assertEqual(exact.call_count,1)
                panel.best_panel_alignment(seqs,[("ref","ACGA")])
                panel.best_panel_alignment(list(reversed(seqs)),refs)
                self.assertEqual(exact.call_count,3)
                self.assertEqual(stats().hits,1)
            self.assertEqual(panel.best_panel_alignment(seqs,refs),expected)
            self.assertEqual(exact.call_count,4)

    def test_unpublished_request_first(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            ready=root/"ready"
            ready.mkdir()
            ids=[]
            for i in range(2):
                p=root/f"spec{i}.json"
                p.write_text(json.dumps({"schema":"ivanka.p1.selected-readback.v1","i":i}))
                ids.append(v.register("selected",p,v.digest(p.read_bytes()),registry=root))
            (ready/(ids[0]+".json")).write_text("[]")
            calls=[]
            def read(req,spec,*,mixture_registry):
                self.assertEqual(mixture_registry,root)
                calls.append(spec["i"])
                return []
            with patch.object(v,"selected_versions",side_effect=read):
                v.collect(root)
            self.assertEqual(calls,[1,0])
