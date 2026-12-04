"""Historical sibling registry snapshots must remain content addressed."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from benchmarks.assembler_bench import uncovered_extended as ext
from benchmarks.assembler_bench.read_metrics_registry_versions import Versions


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
            self.assertEqual(version.extended_path,bp)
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
