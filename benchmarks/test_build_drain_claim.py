import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import build_drain_claim as d


class DrainClaimTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root/d.CLAIM
        self.doc = dict(schema=d.SCHEMA,owner="copy-"+"a"*16,pid=20,
                        created=100,expires_utc=200,plan_sha256="a"*64,
                        boot_id="a24a2397-4424-44c4-b537-e0ce8e8b2497",
                        controller=dict(pid=20,fingerprint=[10,123],cmdline_sha="b"*64))
        self.write()

    def write(self):
        raw = json.dumps(self.doc).encode()
        self.path.write_bytes(raw)
        self.path.chmod(0o600)
        self.pin = hashlib.sha256(raw).hexdigest()

    def test_live_and_expired_observation_never_mutates(self):
        self.assertEqual(d.observe(self.root, 150, state=lambda _: "live")["status"],"bounded_drain")
        result = d.observe(self.root, 201, state=lambda _: "absent")
        self.assertEqual(result["status"],"expired_claim")
        self.assertEqual(result["claim_sha256"],self.pin)
        self.assertTrue(self.path.exists())

    def test_expired_exact_dead_claim_removed_with_audit(self):
        result = d.recover(self.root,self.pin,now=201,state=lambda _: "absent")
        self.assertFalse(self.path.exists())
        self.assertEqual(result["claim_sha256"],self.pin)
        self.assertTrue((self.root/"state/prelaunch-drain-recovery"/(self.pin+".removed.json")).is_file())

    def test_refuses_live_unknown_not_expired_wrong_hash_or_stop(self):
        for pin,now,state in ((self.pin,199,"absent"),(self.pin,201,"live"),
                              (self.pin,201,"unknown_identity"),("0"*64,201,"absent")):
            with self.assertRaises(ValueError):
                d.recover(self.root,pin,now=now,state=lambda _, state=state:state)
            self.assertTrue(self.path.exists())
        (self.root/"STOP").write_text("foreign")
        with self.assertRaisesRegex(ValueError,"STOP present"):
            d.recover(self.root,self.pin,now=201,state=lambda _: "absent")
        self.assertTrue(self.path.exists())

    def test_refuses_exclusive_lease_and_unknown_claim(self):
        with patch.object(d.lease,"latest",return_value={"x":{"state":"active","mode":"copy_overlay"}}):
            with self.assertRaisesRegex(ValueError,"exclusive build lease"):
                d.recover(self.root,self.pin,now=201,state=lambda _: "absent")
        self.doc["schema"]="legacy";self.write()
        self.assertEqual(d.observe(self.root,201)["status"],"unverified_claim")
        with self.assertRaises(ValueError):
            d.recover(self.root,self.pin,now=201,state=lambda _: "absent")
        self.assertTrue(self.path.exists())

    def test_no_claim_and_symlink(self):
        self.path.unlink()
        self.assertEqual(d.observe(self.root,150),{"status":"clear"})
        target=self.root/"target";target.write_text("do not remove")
        self.path.symlink_to(target)
        self.assertEqual(d.observe(self.root,150)["status"],"unverified_claim")
        with self.assertRaises(OSError):
            d.recover(self.root,self.pin,now=201,state=lambda _: "absent")
        self.assertTrue(target.exists())
