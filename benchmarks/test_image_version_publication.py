from concurrent.futures import ThreadPoolExecutor
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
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

    def test_merge_does_not_normalize_duplicate_prior_inventory(self):
        first=self.version(cases=[self.case()])
        second=self.version(cases=[self.case(evidence="4"*64)])
        with self.assertRaisesRegex(ValueError,"duplicate public version"):
            v.merge([first,second],[])

    def test_apply_refuses_invalid_prior_without_replacing_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            (root/"data").mkdir()
            (root/"ready").mkdir()
            source=root/"source.json"
            source.write_bytes(v.encode({"schema":"ivanka.p1.selected-readback.v1"}))
            key=v.register("selected",source,v.digest(source.read_bytes()),registry=root)
            first=self.version(cases=[self.case()])
            second=self.version(cases=[self.case(evidence="4"*64)])
            (root/"ready"/(key+".json")).write_bytes(v.encode([first]))
            path=root/"data"/"assembler-evidence.json"
            raw=v.encode({"image_versions":[first,second]})
            path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"duplicate public version"):
                v.apply(root,root)
            self.assertEqual(path.read_bytes(),raw)

    def test_identical_overlay_preserves_actual_source_per_receipt(self):
        a={**v.version("ivanka","a"*40,"1"*64,artifact="2"*64),
           "source_epoch":1,"cases":[self.case()]}
        b={**v.version("ivanka","b"*40,"1"*64,artifact="2"*64),
           "source_epoch":2,"cases":[self.case(evidence="4"*64),
                                      {**self.case(evidence="5"*64),"canonical_alias":"H002"}]}
        c={**v.version("ivanka","c"*40,"1"*64,artifact="2"*64),
           "source_epoch":3,"cases":[self.case(evidence="6"*64)]}
        result,=v.merge([a],[b,c])
        self.assertEqual(result["source_commit"],a["source_commit"])
        self.assertEqual(result["source_epoch"],1)
        self.assertEqual(result["cases"],[a["cases"][0],
            {**b["cases"][1],"source_commit":"b"*40}])
        self.assertEqual(result["other_attempts"],[
            {**b["cases"][0],"source_commit":"b"*40},
            {**c["cases"][0],"source_commit":"c"*40}])
        self.assertEqual(v.merge([result],[b,c]),[result])
        self.assertEqual(v.merge([a],v.merge([b],[c])),[result])
        self.assertNotIn("source_commit",b["cases"][0])
        with self.assertRaisesRegex(ValueError,"immutable"):
            v.merge([result],[{**c,"cases":[b["cases"][0]]}])
        with self.assertRaisesRegex(ValueError,"metadata conflict"):
            v.merge([self.version()],[self.version(source="b"*40)])
        for bad in ({**a,"cases":[{**a["cases"][0],"source_commit":"invalid"}]},
                    {**self.version(),"cases":[{**self.case(),"source_commit":"b"*40}]}):
            with self.assertRaisesRegex(ValueError,"alternate overlay source"):
                v.validate([bad])

    def test_apply_skips_only_unchanged_validated_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            (root/"ready").mkdir()
            (root/"data").mkdir()
            base=self.version(cases=[self.case()])
            incoming=self.version(cases=[self.case(evidence="4"*64)])
            bad={**incoming,"cases":[{**incoming["cases"][0],"runtime_seconds":1}]}
            pins=[]
            for i in range(5):
                spec=root/(f"source-{i}.json")
                spec.write_bytes(v.encode({"schema":"ivanka.p1.selected-readback.v1","index":i}))
                pins.append(v.register("selected",spec,v.digest(spec.read_bytes()),registry=root))
            values=[[base],[base],[incoming],[bad],[incoming]]
            expected=[base]
            for rows in values:
                try:
                    expected=v.merge(expected,rows)
                except ValueError:
                    pass
            for pin,rows in zip(sorted(pins),values):
                (root/"ready"/(pin+".json")).write_bytes(v.encode(rows))
            path=root/"data"/"assembler-evidence.json"
            path.write_bytes(v.encode({"image_versions":[base]}))
            with patch.object(v,"validate",wraps=v.validate) as validate, \
                 contextlib.redirect_stdout(io.StringIO()) as log:
                v.apply(root,root)
            self.assertEqual(path.read_bytes(),v.encode({"image_versions":expected}))
            self.assertIn("immutable receipt measurement changed",log.getvalue())
            # Initial inventory, all five ready documents, changed merged
            # inventories and final write; exact no-op merges need no recheck.
            self.assertEqual(validate.call_count,9)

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

    def test_pinned_read_refuses_nonregular_sources(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            fifo=root/"fifo"
            os.mkfifo(fifo)
            with self.assertRaisesRegex(ValueError,"invalid evidence path or pin"):
                v._pinned_bytes(fifo,"a"*64)
            with self.assertRaisesRegex(ValueError,"invalid evidence path or pin"):
                v._pinned_bytes(root,"a"*64)

    def test_pinned_read_refuses_replaced_path_even_for_identical_bytes(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            source=root/"source"
            replacement=root/"replacement"
            raw=b"identical"
            source.write_bytes(raw)
            replacement.write_bytes(raw)
            actual_fstat=os.fstat
            calls=0
            def fstat(fd):
                nonlocal calls
                calls+=1
                result=actual_fstat(fd)
                if calls==2:
                    replacement.replace(source)
                return result
            with patch.object(v.os,"fstat",side_effect=fstat):
                with self.assertRaisesRegex(ValueError,"changed during read"):
                    v._pinned_bytes(source,v.digest(raw))
            self.assertEqual(source.read_bytes(),raw)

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

    def test_archive_retains_exact_bytes_and_collects_after_source_loss(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            source=root/"spec.json"
            raw=b'{ "schema": "ivanka.p1.selected-readback.v1" }\n'
            source.write_bytes(raw)
            pin=v.digest(raw)
            request=v.register("selected",source,pin,registry=root)
            archive=root/"source-specs"/(pin+".json")
            self.assertEqual(archive.read_bytes(),raw)
            self.assertEqual(archive.stat().st_mode & 0o777,0o600)
            self.assertEqual(archive.parent.stat().st_mode & 0o777,0o700)
            source.unlink()
            with patch.object(v,"selected_versions",return_value=[]) as read:
                v.collect(root,request=request)
            self.assertEqual(read.call_count,1)
            self.assertEqual(read.call_args.args[1],json.loads(raw))
            self.assertTrue((root/"ready"/(request+".json")).is_file())

    def test_archive_does_not_mask_source_or_archive_corruption(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            source=root/"spec.json"
            raw=v.encode({"schema":"ivanka.p1.selected-readback.v1"})
            source.write_bytes(raw)
            pin=v.digest(raw)
            request=v.register("selected",source,pin,registry=root)
            archive=root/"source-specs"/(pin+".json")
            ready=root/"ready"
            ready.mkdir()
            published=ready/(request+".json")
            published.write_bytes(b"[]")
            source.write_bytes(b"{}")
            with patch.object(v,"selected_versions") as read, contextlib.redirect_stdout(io.StringIO()) as log:
                v.collect(root,request=request)
            read.assert_not_called()
            self.assertIn("version source digest differs",log.getvalue())
            self.assertEqual(published.read_bytes(),b"[]")
            source.unlink()
            source.symlink_to(archive)
            with patch.object(v,"selected_versions") as read, contextlib.redirect_stdout(io.StringIO()) as log:
                v.collect(root,request=request)
            read.assert_not_called()
            self.assertIn("invalid evidence path or pin",log.getvalue())
            source.unlink()
            archive.write_bytes(b"{}")
            with patch.object(v,"selected_versions") as read, contextlib.redirect_stdout(io.StringIO()) as log:
                v.collect(root,request=request)
            read.assert_not_called()
            self.assertIn("version source digest differs",log.getvalue())
            self.assertEqual(published.read_bytes(),b"[]")

    def test_legacy_manifest_backfill_and_archive_failure_are_safe(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            source=root/"spec.json"
            raw=v.encode({"schema":"ivanka.p1.selected-readback.v1"})
            source.write_bytes(raw)
            pin=v.digest(raw)
            with patch.object(v.os,"link",side_effect=OSError("disk full")):
                with self.assertRaisesRegex(OSError,"disk full"):
                    v.register("selected",source,pin,registry=root)
            self.assertFalse((root/"requests").exists())
            self.assertFalse(list((root/"source-specs").iterdir()))
            requests=root/"requests"
            requests.mkdir()
            req=v.encode({"schema":v.REQUEST,"kind":"selected","path":str(source),
                          "sha256":pin,"preferred":False})
            request=v.digest(req)
            (requests/(request+".json")).write_bytes(req)
            with patch.object(v,"selected_versions",return_value=[]):
                v.collect(root,request=request)
            self.assertEqual((root/"source-specs"/(pin+".json")).read_bytes(),raw)
            source.unlink()
            (root/"source-specs"/(pin+".json")).unlink()
            with patch.object(v,"selected_versions") as read, contextlib.redirect_stdout(io.StringIO()) as log:
                v.collect(root,request=request)
            read.assert_not_called()
            self.assertIn("VERSION_SOURCE_ERROR",log.getvalue())
            self.assertEqual((root/"ready"/(request+".json")).read_bytes(),b"[]\n")

    def test_distinct_overlay_identity(self):
        a=v.version("ivanka","a"*40,"1"*64,artifact="2"*64)
        b=v.version("ivanka","a"*40,"1"*64,artifact="3"*64)
        self.assertNotEqual(a["identity"],b["identity"])
        self.assertEqual(a["container_image_id"],b["container_image_id"])
        v.validate([a,b])

    def test_exact_replay_cache_content_and_scope(self):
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

    def test_unchanged_ready_file_is_not_rewritten(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            spec=root/"spec.json"
            spec.write_text(json.dumps({"schema":"ivanka.p1.selected-readback.v1","i":0}))
            ident=v.register("selected",spec,v.digest(spec.read_bytes()),registry=root)
            (root/"ready").mkdir()
            target=root/"ready"/(ident+".json")
            target.write_text("[]")
            os.utime(target,(1,1))
            writes=[]
            real=v.run_storage.atomic_write
            def counted(path,data,**kw):
                writes.append(Path(path).name)
                return real(path,data,**kw)
            with patch.object(v,"selected_versions",return_value=[]), \
                    patch.object(v.run_storage,"atomic_write",side_effect=counted):
                v.collect(root)
            self.assertNotIn(target.name,writes)
            self.assertEqual(target.read_text(),"[]")
            # Its age still moves, so the next sweep revisits it after the others.
            self.assertGreater(target.stat().st_mtime,1)
            status=json.loads((root/"collection-status.json").read_bytes())
            self.assertEqual((status["requests"],status["verified"]),(1,1))

    def test_collection_status_records_failures_beside_ready_output(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            good=root/"good.json"
            good.write_bytes(v.encode({"schema":"ivanka.p1.selected-readback.v1","i":0}))
            good_id=v.register("selected",good,v.digest(good.read_bytes()),registry=root)
            bad_ids=[]
            for i in (1,2):
                bad=root/f"bad{i}.json"
                bad.write_bytes(v.encode({"schema":"ivanka.p1.selected-readback.v1","i":i}))
                pin=v.digest(bad.read_bytes())
                bad_ids.append(v.register("selected",bad,pin,registry=root))
                bad.unlink()
                (root/"source-specs"/(pin+".json")).unlink()
            (root/"ready").mkdir()
            (root/"ready"/(bad_ids[1]+".json")).write_text("[]")
            with patch.object(v,"selected_versions",return_value=[]):
                v.collect(root)
            self.assertTrue((root/"ready"/(good_id+".json")).is_file())
            status=json.loads((root/"collection-status.json").read_bytes())
            self.assertEqual(status["schema"],v.COLLECTION_STATUS)
            self.assertEqual((status["requests"],status["verified"],status["error_total"],
                              status["blocked"]),(3,1,2,1))
            self.assertEqual(status["errors"][bad_ids[0]]["type"],"ValueError")
            self.assertFalse(status["errors"][bad_ids[0]]["ready"])
            self.assertTrue(status["errors"][bad_ids[1]]["ready"])
            self.assertNotIn(good_id,status["errors"])
            self.assertEqual(status["error_stages"]["source_manifest"],
                             {"blocked":1,"retained_ready":1})
            self.assertEqual(status["blocked_errors"],{
                bad_ids[0]:status["errors"][bad_ids[0]]})
            self.assertEqual(sum(x["blocked"]+x["retained_ready"]
                                 for x in status["error_stages"].values()),2)

    def test_ready_transaction_preserves_both_concurrent_writers(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            (root/"ready").mkdir()
            p=root/"spec.json"
            p.write_bytes(v.encode({"schema":"ivanka.p1.selected-readback.v1"}))
            key=v.register("selected",p,v.digest(p.read_bytes()),registry=root)
            ready=root/"ready"/(key+".json")
            barrier=threading.Barrier(2)
            counter=iter(("3"*64,"4"*64))
            mutex=threading.Lock()
            def read(*args, **kwargs):
                with mutex:
                    pin=next(counter)
                barrier.wait(timeout=5)
                return [self.version(cases=[self.case(evidence=pin)])]
            with patch.object(v,"selected_versions",side_effect=read):
                with ThreadPoolExecutor(max_workers=2) as pool:
                    futures=[pool.submit(v.collect,root,request=key) for _ in range(2)]
                    for future in futures:
                        future.result(timeout=10)
            result,=json.loads(ready.read_bytes())
            pins={c["evidence_sha256"] for c in result["cases"]+result["other_attempts"]}
            self.assertEqual(pins,{"3"*64,"4"*64})

    def test_ready_transaction_refuses_symlink_lock(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            outside=root/"outside"
            outside.write_bytes(b"untouched")
            (root/".ready-merge.lock").symlink_to(outside)
            with self.assertRaises(OSError), v._ready_transaction(root):
                self.fail("must not enter a foreign lock")
            self.assertEqual(outside.read_bytes(),b"untouched")

    def test_collection_status_error_map_is_bounded(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            for i in range(3):
                p=root/f"spec{i}.json"
                p.write_bytes(v.encode({"schema":"ivanka.p1.selected-readback.v1","i":i}))
                pin=v.digest(p.read_bytes())
                v.register("selected",p,pin,registry=root)
                p.unlink()
                (root/"source-specs"/(pin+".json")).unlink()
            with patch.object(v,"MAX_COLLECTION_ERRORS",2):
                v.collect(root)
            status=json.loads((root/"collection-status.json").read_bytes())
            self.assertEqual((status["error_total"],status["blocked"]),(3,3))
            self.assertEqual(len(status["errors"]),2)
            self.assertEqual(len(status["blocked_errors"]),2)
            self.assertEqual(status["error_stages"]["source_manifest"],
                             {"blocked":3,"retained_ready":0})

    def test_collection_error_stage_identifies_adapter_failure(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            p=root/"spec.json"
            p.write_bytes(v.encode({"schema":"ivanka.p1.selected-readback.v1"}))
            key=v.register("selected",p,v.digest(p.read_bytes()),registry=root)
            with patch.object(v,"selected_versions",side_effect=ValueError("fixture")):
                v.collect(root)
            status=json.loads((root/"collection-status.json").read_bytes())
            self.assertEqual(status["blocked_errors"][key]["stage"],"adapter")
            self.assertEqual(status["error_stages"]["adapter"],
                             {"blocked":1,"retained_ready":0})
