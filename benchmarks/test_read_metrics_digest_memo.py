import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from benchmarks.assembler_bench import read_metrics_archive_publication as publication
from benchmarks.assembler_bench import read_metrics_core as core


CORE_ARCHIVE = "2c66142662e55274b44633f2b0dc47fe312ec6e7307819d6ef613b4e15729755"


class DigestMemoTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.file = self.folder / "reads.fastq"
        self.file.write_bytes(b"ACGT\n")

    def count_hashes(self):
        real = core.px.sha
        calls = []

        def counted(path):
            calls.append(Path(path))
            return real(path)
        return calls, mock.patch.object(core, "sha", counted)

    def test_unchanged_file_is_hashed_once_inside_the_block(self):
        calls, patch = self.count_hashes()
        with patch, publication.digest_memo():
            first = core.sha(self.file)
            second = core.sha(self.file)
        self.assertEqual(first, second)
        self.assertEqual(len(calls), 1)

    def test_outside_the_block_every_call_hashes(self):
        calls, patch = self.count_hashes()
        with patch:
            core.sha(self.file)
            core.sha(self.file)
        self.assertEqual(len(calls), 2)

    def test_rewritten_file_is_hashed_again(self):
        calls, patch = self.count_hashes()
        with patch, publication.digest_memo():
            first = core.sha(self.file)
            self.file.write_bytes(b"TTTTTT\n")
            stamp = os.stat(self.file).st_mtime_ns + 10**9
            os.utime(self.file, ns=(stamp, stamp))
            second = core.sha(self.file)
        self.assertNotEqual(first, second)
        self.assertEqual(len(calls), 2)

    def test_memo_ends_with_the_block(self):
        calls, patch = self.count_hashes()
        with patch:
            with publication.digest_memo():
                core.sha(self.file)
            core.sha(self.file)
        self.assertEqual(len(calls), 2)
        self.assertFalse(getattr(core.sha, "memoized", False))

    def test_symlink_is_still_refused(self):
        link = self.folder / "link"
        link.symlink_to(self.file)
        with publication.digest_memo():
            core.sha(self.file)
            with self.assertRaises(ValueError):
                core.sha(link)


class ArchivedImplementationTest(unittest.TestCase):
    def test_core_module_bytes_match_the_archived_proofs(self):
        # Every archived read-metric proof binds these exact bytes as its
        # "core_archive" implementation; a change rejects the whole registry
        # on the next publisher cycle. Speed-ups belong outside this module.
        self.assertEqual(core.code_identity()["core_archive"], CORE_ARCHIVE)


if __name__ == "__main__":
    unittest.main()
