from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from scripts import p1_copy_build_handoff as h


class BuildHandoffTests(unittest.TestCase):
    def test_restart_preserves_original_deadline(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"state"
            a=h.state_load(path,"a"*64,60,now=lambda:100)
            b=h.state_load(path,"a"*64,60,now=lambda:120)
            self.assertEqual(a,b)
            self.assertEqual(b["expires_utc"],160)
            with self.assertRaises(ValueError):
                h.state_load(path,"b"*64,60)

    def test_exact_claim_and_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            proof=h.claim(root,"a"*64,time.time()+30)
            self.assertEqual(h.claims.read_claim(root),proof)
            with self.assertRaises(ValueError):
                h.claim(root,"b"*64,time.time()+30)
            with self.assertRaises(ValueError):
                h.remove_claim(root,(proof[0],"wrong",proof[2]))
            self.assertTrue((root/h.claims.CLAIM).exists())
            h.remove_claim(root,proof)
            self.assertFalse((root/h.claims.CLAIM).exists())

    def test_prior_reservation_prevents_retry_even_without_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with patch.object(h.terminal,"records",return_value=[{"owner":"copy-"+"a"*16}]):
                self.assertFalse(h.no_reservation(root,"copy-"+"a"*16))

    def test_deadline_does_not_arm(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            proof=h.claim(root,"a"*64,time.time()+60)
            now=[10]
            def sleep(seconds):
                now[0]+=seconds
            self.assertFalse(h.drain(root,proof,15,clock=lambda:now[0],
                monotonic=lambda:now[0],sleep=sleep,probe=lambda _:False))
            h.remove_claim(root,proof)
