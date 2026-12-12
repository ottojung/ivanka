"""Historical sibling registry snapshots must remain content addressed."""
import gzip
import hashlib
import os
import subprocess
import sys
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from benchmarks.assembler_bench import uncovered_extended as ext
from benchmarks.assembler_bench.read_metrics_registry_versions import Versions, OwnedReadback, sweep_owned
from benchmarks.assembler_bench.compact_registry_history import compact, retire_pending


class RegistryVersionsTests(unittest.TestCase):
    def test_pointer_advance_retains_original_version_and_detects_tamper(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            def write_version(entries):
                raw=json.dumps({"schema":ext.SCHEMA,"method":ext.METHOD,
                                "low_coverage_method":ext.LOW_COVERAGE_METHOD,
                                "entries":entries}).encode()
                pin=hashlib.sha256(raw).hexdigest()
                path=root/("registry-"+pin+".json")
                path.write_bytes(raw)
                (root/"latest").write_text(pin+" "+str(path)+"\n")
                return pin,path
            a,ap=write_version({})
            versions=Versions(root)
            self.assertEqual(versions.latest(),a)
            self.assertEqual(versions.sibling(a).entries,{})
            b,bp=write_version({"synthetic:H117:micall-remap":{}})
            self.assertEqual(versions.latest(),b)
            self.assertEqual(versions.sibling(a).entries,{})
            self.assertIn("synthetic:H117:micall-remap",versions.sibling(b).entries)
            original=Mock()
            original.extended_sha=a
            original.global_pins={"extended_registry":a,"images":"a"*64}
            original._global_pins.return_value={"extended_registry":b,"images":"a"*64}
            version=versions.archive(original,b)
            self.assertEqual(version.extended_path.read_bytes(),bp.read_bytes())
            self.assertEqual(version.global_pins["extended_registry"],b)
            self.assertEqual(original.global_pins["extended_registry"],a)
            ap.write_bytes(b"corrupted")
            with self.assertRaises(ValueError):
                versions.sibling(a)
            (root/"latest").write_text(b+" "+str(ap)+"\n")
            with self.assertRaises(ValueError):
                versions.latest()
            with self.assertRaises(ValueError):
                versions.path("../outside")


    def test_lossless_compaction_keeps_latest_and_pins_and_reads_cold_versions(self):
        with TemporaryDirectory() as d:
            root=Path(d).resolve()
            def version(i):
                raw=json.dumps({"schema":ext.SCHEMA,"method":ext.METHOD,
                                "low_coverage_method":ext.LOW_COVERAGE_METHOD,
                                "entries":{str(i):"ACGT"*4000}}).encode()
                pin=hashlib.sha256(raw).hexdigest()
                path=root/("registry-"+pin+".json")
                path.write_bytes(raw)
                os.utime(path,(1,1))
                return pin,path,raw
            a,ap,raw=version(1)
            b,bp,_=version(2)
            c,cp,_=version(3)
            (root/"latest").write_text(c+" "+str(cp)+"\n")
            self.assertEqual(len(list(compact(root,keep=[b],now=100000))),1)
            self.assertTrue(ap.exists())
            hot_reader=Versions(root).sibling(a)
            rows=list(compact(root,keep=[b],now=100000,apply=True))
            hot_reader.check()
            self.assertEqual(hot_reader.path.read_bytes(),raw)
            self.assertEqual(len(rows),1)
            self.assertFalse(ap.exists())
            self.assertEqual(gzip.decompress(ap.with_suffix(".json.gz").read_bytes()),raw)
            self.assertTrue(bp.exists())
            self.assertTrue(cp.exists())
            versions=Versions(root)
            self.assertEqual(versions.latest(),c)
            sibling=versions.sibling(a)
            self.assertEqual(sibling.path.read_bytes(),raw)
            versions.sibling(b)
            versions.sibling(c)
            self.assertEqual(sibling.path.read_bytes(),raw)
            del sibling
            self.assertEqual(list(compact(root,keep=[b],now=100000,apply=True)),[])
            ap.with_suffix(".json.gz").write_bytes(gzip.compress(b"tampered"))
            with self.assertRaises(ValueError):
                Versions(root).sibling(a)

    def test_refuses_corrupt_original(self):
        with TemporaryDirectory() as d:
            root=Path(d).resolve()
            raw=b"current"
            pin=hashlib.sha256(raw).hexdigest()
            p=root/("registry-"+pin+".json")
            p.write_bytes(raw)
            (root/"latest").write_text(pin+" "+str(p)+"\n")
            bad=root/("registry-"+"a"*64+".json")
            bad.write_bytes(b"invalid")
            with self.assertRaisesRegex(ValueError,"digest differs"):
                list(compact(root,min_age=0,apply=True))
            self.assertTrue(bad.is_file())


    def test_pending_retirement_keeps_recent_unknown_and_linked_files(self):
        with TemporaryDirectory() as d:
            root=Path(d).resolve()
            stale=root/"pending-20261210T083432Z-123.json"
            journal=root/"pending-20261210T083432Z-123.json.jsonl"
            recent=root/"pending-20261210T083433Z-124.json"
            other=root/"pending-important.json"
            linked=root/"pending-20261210T083434Z-125.json"
            for p in (stale,journal,recent,other,linked):
                p.write_bytes(b"123")
                os.utime(p,(1,1))
            os.utime(recent,(99999,99999))
            os.link(linked,root/"preserved")
            self.assertEqual(retire_pending(root,now=100000),
                             {"pending_files":2,"pending_bytes":6})
            self.assertTrue(stale.exists())
            self.assertEqual(retire_pending(root,now=100000,apply=True),
                             {"pending_files":2,"pending_bytes":6})
            self.assertFalse(stale.exists())
            self.assertFalse(journal.exists())
            for p in (recent,other,linked):
                self.assertTrue(p.exists())


    def test_owned_readback_survives_live_sweep_and_retires_crashed_owner(self):
        with TemporaryDirectory() as d:
            parent=Path(d)
            live=OwnedReadback(parent)
            file=Path(live.name)/("registry-"+"a"*64+".json")
            file.write_bytes(b"live")
            legacy=parent/"ivanka-registry-legacy"
            legacy.mkdir()
            (legacy/"registry.json").write_bytes(b"legacy")
            try:
                child=subprocess.run([sys.executable,"-c",
                    "import os,sys; from pathlib import Path; "
                    "from benchmarks.assembler_bench.read_metrics_registry_versions import OwnedReadback; "
                    "x=OwnedReadback(sys.argv[1]); "
                    "(Path(x.name)/('registry-'+'b'*64+'.json')).write_bytes(b'crashed'); "
                    "os._exit(137)",str(parent)],check=False)
                self.assertEqual(child.returncode,137)
                self.assertEqual(sweep_owned(parent),1)
                self.assertEqual(file.read_bytes(),b"live")
                self.assertTrue(legacy.is_dir())
                self.assertEqual(sweep_owned(parent),0)
            finally:
                live.cleanup()
            self.assertFalse(file.exists())
