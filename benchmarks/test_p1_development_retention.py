import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.expanded import p1_development_retention as r


class RetentionTests(unittest.TestCase):
    def test_refuses_present_container(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"outputs").mkdir()
            with patch.object(r.readback, "verify", return_value={"cid":"a"*64}), \
                 patch.object(r.readback, "read", return_value={"evidence_root":str(root)}), \
                 patch.object(r.d.r, "pinned_podman_env", return_value={}), \
                 patch.object(r.teardown, "_inspected", return_value=True), \
                 patch.object(r, "terminal_retire") as cleanup:
                with self.assertRaisesRegex(ValueError, "still present"):
                    r.retire(root/"plan", "b"*64)
                cleanup.assert_not_called()

    def test_bad_readback_never_reaches_cleanup(self):
        with patch.object(r.readback, "verify", side_effect=ValueError("bad seal")), \
             patch.object(r, "terminal_retire") as cleanup:
            with self.assertRaisesRegex(ValueError, "bad seal"):
                r.retire(Path("/invalid"), "b"*64)
            cleanup.assert_not_called()
