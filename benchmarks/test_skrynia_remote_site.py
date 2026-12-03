"""Remote publication retains exact data, and Pages emits only source assets."""
import gzip
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from assembler_bench import skrynia_publish, skrynia_snapshot, site_build
from test_skrynia_publish import FakeStore, PREFIX

SITE = Path(__file__).resolve().parents[1] / "site" / "bench"


class RemoteSiteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "source"
        shutil.copytree(SITE, self.source, ignore=shutil.ignore_patterns("data"))

    def test_source_only_build_has_no_data(self):
        config = self.source / "store_data.js"
        config.write_text(config.read_text().replace(
            "const manifestUrl = null;",
            f'const manifestUrl = "https://vau.place/_skrynia/store/{PREFIX}";',
        ))
        site_build.build(self.root / "output", self.source)
        self.assertFalse((self.root / "output" / "bench" / "data").exists())
        self.assertTrue((self.root / "output" / "bench" / "store_data.js").is_file())

    def test_invalid_public_url_refused(self):
        config = self.source / "store_data.js"
        original = config.read_text()
        for address in ("https://example.com/_skrynia/store/"+PREFIX,
                        "https://vau.place/_skrynia/store/"+PREFIX+"?token=bad"):
            config.write_text(original.replace("const manifestUrl = null;",
                "const manifestUrl = "+json.dumps(address)+";"))
            with self.assertRaisesRegex(ValueError, "invalid public store manifest URL"):
                site_build.manifest_url(self.source)

    def test_stage_restores_remote_generation_without_git_data(self):
        files = {name:json.dumps({"asset":name}).encode()
                 for name in skrynia_snapshot.ASSETS}
        package = self.root / "package"
        skrynia_snapshot.pack_files(files, package, PREFIX, chunk_bytes=32)
        store = FakeStore()
        skrynia_publish.publish_package(store, package, PREFIX, prior=store.preflight(PREFIX))
        stage = self.root / "stage"
        prior_file = self.root / "prior"
        with patch.object(site_build,"validate_public_site",return_value=1) as validate:
            skrynia_publish.stage(store,self.source,stage,PREFIX,prior_file)
            validate.assert_called_once_with(stage)
        self.assertEqual(prior_file.read_bytes(),store.objects[PREFIX])
        for name, payload in files.items():
            if name == "runs.json":
                self.assertEqual(gzip.decompress((stage/"data"/"runs.json.gz").read_bytes()),payload)
            else:
                self.assertEqual((stage/"data"/name).read_bytes(),payload)
        self.assertFalse((self.source/"data").exists())

    def test_absent_remote_cannot_seed_from_missing_git_data(self):
        with self.assertRaisesRegex(skrynia_publish.PublicationError,"no bootstrap"):
            skrynia_publish.stage(FakeStore(),self.source,self.root/"stage",PREFIX,self.root/"prior")
