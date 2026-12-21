"""Automatic queue and immutable independently verified metric cache."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from benchmarks.assembler_bench import read_metrics_cache as c
from benchmarks.assembler_bench import read_metrics_worker as w
from benchmarks.assembler_bench import read_metrics_archive_publication as archive
from benchmarks.assembler_bench import read_metrics_publication as px
from benchmarks.assembler_bench import run_storage, metric_catalog_read, read_metrics_sidecar


class MetricCacheTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.cache=c.Cache(self.root/"cache")
        self.src={"tool":"ivanka","alias":"R001","cohort":"real","image_sha256":"a"*64}
        self.proof={"source":self.src,"value":1}
        self.name=c.token(self.src)

    def test_atomic_immutable_proof(self):
        self.assertTrue(self.cache.put("archive",self.proof))
        self.assertFalse(self.cache.put("archive",self.proof))
        self.assertEqual(self.cache.entries("archive"),{self.name:self.proof})
        with self.assertRaisesRegex(ValueError,"immutable"):
            self.cache.put("archive",{**self.proof,"value":2})
        p=self.cache.path("archive",self.name)
        d=json.loads(p.read_bytes())
        d["proof"]["value"]=2
        p.write_text(json.dumps(d))
        with self.assertRaisesRegex(ValueError,"invalid metric cache"):
            self.cache.get("archive",self.name)

    def test_refuses_unsafe_path(self):
        with self.assertRaises(ValueError):
            self.cache.path("archive","../anything")
        p=self.root/"public"
        p.mkdir(mode=0o755)
        with self.assertRaises(ValueError):
            c.Cache(p)
        link=self.cache.path("archive",self.name)
        link.symlink_to(self.root/"elsewhere")
        with self.assertRaises(ValueError):
            self.cache.get("archive",self.name)

    def test_queue_from_successful_canonical_rows_only(self):
        site=self.root/"site"
        (site/"data").mkdir(parents=True)
        row={"alias":"R001","score":{"ivanka":1,"minia":2,"iva":3,"abyss":None},
             "failures":["iva"],"diagnostics":{"ivanka":{"covered_alignment_score":4}}}
        run={"cohort":"real","tools":["ivanka","minia","iva","abyss"],
             "images":{"ivanka":"a"*64},"samples":[row]}
        report={"runs":[run,{**run,"cohort":"combined"}]}
        case={"cohort":"real","canonical_alias":"R001","outcome":"success",
              "image_sha256":"b"*64,"source_commit":"c"*40,"adapter_commit":"d"*40,
              "input_sha256":{"R1":"e"*64,"R2":"f"*64},"output_sha256":"0"*64}
        run_storage.write_bytes(site,json.dumps(report).encode())
        (site/"data/assembler-evidence.json").write_text(json.dumps(
            {"assemblers":[{"id":"minia","cases":[case]}]}))
        progress={}
        jobs=c.jobs_from_site(site,progress=progress)
        self.assertEqual(progress, {
            kind:dict(successful=1,covered_measured=0,uncovered_measured=0,unbound=0,
                      defined_values=dict.fromkeys(metric_catalog_read.catalog(),0))
            for kind in c.KINDS})
        self.assertEqual({j["tool"] for j in jobs},{"ivanka","minia"})
        self.assertEqual(next(j for j in jobs if j["tool"]=="ivanka")["covered_score"],4)
        self.cache.queue(jobs)
        self.assertEqual(self.cache.jobs(),jobs)
        self.assertEqual(w.grouped(self.cache,w.RetrySchedule(),0),[jobs])
        with self.assertRaises(ValueError):
            self.cache.queue(jobs+jobs)
        values=dict.fromkeys(read_metrics_sidecar.PUBLIC_VALUES,0.0)
        values["read_kmer_precision"]=None
        proof={"stages":{"covered":{"status":"measured","values":values},
                         "uncovered":{"status":"measured","values":values}}}
        row[archive.KEY]={"ivanka":proof}
        case[px.KEY]=proof
        run_storage.write_bytes(site,json.dumps(report).encode())
        (site/"data/assembler-evidence.json").write_text(json.dumps(
            {"assemblers":[{"id":"minia","cases":[case]}]}))
        self.assertEqual(c.jobs_from_site(site,progress=progress),[])
        for kind in c.KINDS:
            self.assertEqual(progress[kind]["covered_measured"],1)
            self.assertEqual(progress[kind]["uncovered_measured"],1)
            self.assertEqual(progress[kind]["defined_values"],{
                key:int(not key.endswith("_read_kmer_precision"))
                for key in metric_catalog_read.catalog()})
        # No value is silently inferred from a measured stage with a missing key.
        values.pop("read_kmer_recall")
        run_storage.write_bytes(site,json.dumps(report).encode())
        with self.assertRaisesRegex(ValueError,"incomplete measured-stage"):
            c.jobs_from_site(site,progress={})

    def test_queue_replacement_wakes_worker_without_early_retry(self):
        self.assertIsNone(self.cache.queue_revision())
        job={**self.src,"kind":"archive","token":self.name}
        self.cache.queue([])
        original=self.cache.queue_revision()
        self.cache.queue([job])
        self.assertNotEqual(self.cache.queue_revision(),original)
        with patch.object(w.time,"sleep") as sleep:
            w.wait_for_queue(self.cache,original,100)
            sleep.assert_not_called()
        schedule=w.RetrySchedule()
        schedule.failed(self.name,"ValueError:unavailable",0)
        self.assertEqual(w.grouped(self.cache,schedule,0),[])
        self.assertEqual(w.grouped(self.cache,schedule,w.RETRY_SECONDS),[[job]])
        before=w.queue_progress(self.cache,[job])
        self.assertEqual({k:v for k,v in before.items() if k!="queue_state_sha256"},
                         dict(queued=1,pending_compute=1,cached_awaiting_publication=0))
        self.cache.put("archive",self.proof)
        after=w.queue_progress(self.cache,[job])
        self.assertEqual({k:v for k,v in after.items() if k!="queue_state_sha256"},
                         dict(queued=1,pending_compute=0,cached_awaiting_publication=1))
        self.assertNotEqual(before["queue_state_sha256"],after["queue_state_sha256"])
        self.assertEqual(after,w.queue_progress(self.cache,[job]))
        other={**job,"token":"different"}
        with patch.object(self.cache,"needs_measurement",return_value=False):
            self.assertNotEqual(after["queue_state_sha256"],
                                w.queue_progress(self.cache,[other])["queue_state_sha256"])

    def test_idle_poll_has_bounded_retry_deadline(self):
        self.cache.queue([])
        revision=self.cache.queue_revision()
        with patch.object(w.time,"monotonic",side_effect=[0,10,15]), \
                patch.object(w.time,"sleep") as sleep:
            w.wait_for_queue(self.cache,revision,15)
            self.assertEqual([a.args[0] for a in sleep.call_args_list],[10,5])

    def test_stop_interrupts_idle_wait(self):
        self.cache.queue([])
        with patch.object(w.time,"sleep") as sleep:
            w.wait_for_queue(self.cache,self.cache.queue_revision(),100,lambda:True)
            sleep.assert_not_called()

    def test_queue_revision_rejects_symlink(self):
        (self.cache.root/"queue.json").symlink_to(self.root/"missing")
        with self.assertRaisesRegex(ValueError,"unsafe metric queue"):
            self.cache.queue_revision()

    def test_retry_schedule_backs_off_and_reports_reasons(self):
        schedule=w.RetrySchedule()
        name=self.name
        self.assertTrue(schedule.due(name,0))
        delays=[]
        for _ in range(6):
            schedule.failed(name,"ValueError:unavailable",0)
            delays.append(schedule.next_retry[name])
        self.assertEqual(delays,[300,600,1200,2400,3600,3600])
        self.assertFalse(schedule.due(name,3599))
        self.assertTrue(schedule.due(name,3600))
        self.assertEqual(schedule.summary([name,"other"],3600),
                         {"unavailable":1,
                          "unavailable_reasons":{"ValueError:unavailable":1},
                          "next_retry_seconds":0})
        schedule.verified(name)
        self.assertEqual(schedule.summary([name],3600),
                         {"unavailable":0,"unavailable_reasons":{},
                          "next_retry_seconds":0})
        self.assertTrue(schedule.due(name,3600))

    def test_retry_schedule_resets_on_queue_revision(self):
        schedule=w.RetrySchedule()
        schedule.failed(self.name,"OSError:gone",100)
        self.assertFalse(schedule.due(self.name,101))
        schedule.reset()
        self.assertTrue(schedule.due(self.name,101))
        self.assertEqual(schedule.summary([self.name],101),
                         {"unavailable":0,"unavailable_reasons":{},
                          "next_retry_seconds":0})

    def test_unavailable_reason_is_bounded_and_stable(self):
        self.assertEqual(w.unavailable_reason(ValueError("first line\nsecond")),
                         "ValueError:first line")
        self.assertEqual(w.unavailable_reason(KeyError()),"KeyError")
        self.assertEqual(w.unavailable_reason(ValueError("x"*500)),
                         "ValueError:"+"x"*120)

    def test_queue_progress_reports_unavailable_backlog(self):
        job={**self.src,"kind":"archive","token":self.name}
        self.cache.queue([job])
        schedule=w.RetrySchedule()
        schedule.failed(self.name,"ValueError:unavailable",10)
        progress=w.queue_progress(self.cache,[job],schedule,10)
        self.assertEqual({k:v for k,v in progress.items() if k!="queue_state_sha256"},
                         dict(queued=1,pending_compute=1,cached_awaiting_publication=0,
                              unavailable=1,
                              unavailable_reasons={"ValueError:unavailable":1},
                              next_retry_seconds=300))

    def test_silent_incomplete_measurement_still_backs_off(self):
        schedule=w.RetrySchedule()
        cache=Mock()
        cache.needs_measurement.return_value=True
        job={**self.src,"kind":"archive","token":self.name}
        w.apply_results(schedule,[job],[],cache,100)
        self.assertFalse(schedule.due(self.name,101))
        self.assertEqual(schedule.summary([self.name],101),
                         {"unavailable":1,
                          "unavailable_reasons":{"no_progress":1},
                          "next_retry_seconds":299})
        w.apply_results(schedule,[job],[(self.name,"verified",None)],cache,101)
        self.assertTrue(schedule.due(self.name,102))

    def test_reported_failure_is_scheduled_once(self):
        schedule=w.RetrySchedule()
        cache=Mock()
        cache.needs_measurement.return_value=True
        job={**self.src,"kind":"archive","token":self.name}
        w.apply_results(schedule,[job],[(self.name,"unavailable","ValueError:x")],cache,0)
        self.assertEqual(schedule.failures[self.name],1)
        self.assertEqual(schedule.summary([self.name],0)["unavailable_reasons"],
                         {"ValueError:x":1})

    def test_cached_partial_archive_proof_is_not_reported_verified(self):
        archive=Mock()
        archive.collect_many.side_effect=ValueError("uncovered final source not yet verified")
        cache=Mock()
        cache.needs_measurement.return_value=True
        cache.get.return_value={"stages":{"uncovered":{"status":"unavailable"}}}
        job={**self.src,"kind":"archive","tool":"micall-remap","token":self.name,
             "covered_score":1}
        with patch.object(w,"STATE",(archive,cache,None,None,None)):
            self.assertEqual(w.process_group([job]), [
                (self.name,"unavailable",
                 "ValueError:uncovered final source not yet verified")])
        cache.put.assert_not_called()

    def test_archive_requires_two_equal_computations(self):
        archive_mock=Mock()
        job={**self.src,"token":self.name,"covered_score":1}
        report={"source":self.src,"archive":{"covered_score":1}}
        archive_mock.collect_many.side_effect=[{"ivanka":report},{"ivanka":{**report,"different":True}}]
        with self.assertRaisesRegex(ValueError,"recomputation differs"):
            w.measure_archive(archive_mock,self.cache,[job])
        self.assertFalse(self.cache.exists("archive",self.name))
        self.assertEqual(archive_mock.collect_many.call_count,2)

    def test_px_requires_two_equal_computations_and_matching_receipt(self):
        from unittest.mock import patch
        job={**self.src,"token":self.name,"source_commit":"a"*40,"adapter_commit":"b"*40}
        report={"source":self.src}
        with patch.object(w,"source_paths",return_value=["r1","r2"]), patch.object(w.px,"collect_many",side_effect=[{w.px_id(job):report},{w.px_id(job):{**report,"different":True}}]) as m:
            with self.assertRaisesRegex(ValueError,"recomputation differs"):
                w.measure_px(Mock(),self.root,None,self.cache,[job])
            self.assertEqual(m.call_count,2)
        self.assertFalse(self.cache.exists("px",self.name))
