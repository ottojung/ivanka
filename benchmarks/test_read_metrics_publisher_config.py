"""The pinned historical readback must never follow a live rolling registry."""
import argparse
import contextlib
import io
from types import SimpleNamespace
import unittest

from benchmarks.assembler_bench.current_publish import archive_registry_options


def opts(**changes):
    values = dict(
        verified_archive_read_metrics_registry=None,
        verified_archive_read_metrics_sha256=None,
        archive_read_metrics_uncovered_registry=None,
        archive_read_metrics_uncovered_sha256=None,
        archive_read_metrics_extended_registry=None,
        archive_read_metrics_extended_sha256=None,
        verified_uncovered_registry="live.json",
        verified_uncovered_sha256="a"*64,
        synthetic_data="data", synthetic_runner="runner", remap_root="remap")
    return SimpleNamespace(**{**values,**changes})


class ArchivePublisherConfigTests(unittest.TestCase):
    def setUp(self):
        self.parser = argparse.ArgumentParser()

    def parse(self, **changes):
        return archive_registry_options(opts(**changes), self.parser)

    def test_disabled_and_compatible_original_pin(self):
        self.assertIsNone(self.parse())
        self.assertEqual(self.parse(
            verified_archive_read_metrics_registry="metrics.json",
            verified_archive_read_metrics_sha256="b"*64),
            dict(uncovered_registry="live.json",uncovered_sha256="a"*64,
                 extended_registry=None,extended_sha256=None))

    def test_separate_historical_pins(self):
        result = self.parse(
            verified_archive_read_metrics_registry="metrics.json",
            verified_archive_read_metrics_sha256="b"*64,
            archive_read_metrics_uncovered_registry="original.json",
            archive_read_metrics_uncovered_sha256="c"*64,
            archive_read_metrics_extended_registry="older-extended.json",
            archive_read_metrics_extended_sha256="d"*64)
        self.assertEqual(result,dict(uncovered_registry="original.json",
             uncovered_sha256="c"*64,extended_registry="older-extended.json",
             extended_sha256="d"*64))

    def test_refuses_partial_or_orphan_configuration(self):
        for change in (
            {"verified_archive_read_metrics_registry":"metrics.json"},
            {"archive_read_metrics_uncovered_registry":"orig.json",
             "archive_read_metrics_uncovered_sha256":"c"*64},
            {"archive_read_metrics_extended_registry":"ext.json"},
            {"archive_read_metrics_extended_sha256":"d"*64},
            {"verified_archive_read_metrics_registry":"metrics.json",
             "verified_archive_read_metrics_sha256":"b"*64,
             "synthetic_runner":None},
            {"verified_archive_read_metrics_registry":"metrics.json",
             "verified_archive_read_metrics_sha256":"b"*64,
             "archive_read_metrics_extended_registry":"ext.json",
             "archive_read_metrics_extended_sha256":"d"*64,
             "remap_root":None},
        ):
            with self.subTest(change=change), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    self.parse(**change)
                self.assertEqual(caught.exception.code,2)
