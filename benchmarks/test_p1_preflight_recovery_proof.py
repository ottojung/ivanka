"""Only an exact no-grant, no-dispatch watchdog preflight is recoverable."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import p1_preflight_recovery_proof as p


class ProofTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.auth = self.root / "auth"
        self.grant = self.auth / "parallel-grants" / ("a"*64+".json")
        self.grant.parent.mkdir(parents=True)
        self.ledger = self.auth / p.core.runner.SLOT_LEDGER_NAME
        self.ledger.touch()
        self.worker = self.root / "worker"
        (self.worker / "state" / "parallel-claims").mkdir(parents=True)
        self.home = self.root / "case"
        check = self.home / "check"
        check.mkdir(parents=True)
        self.manifest = check / "prepared_manifest.json"
        self.log = self.home / "controller.log"
        self.doc = {"owner": "old"}
        self.batch = {"tool": "ivanka", "image": "image", "source": "source"}
        self.campaign = {"parallel_contract": {"fixture": True}}
        self.row = {"case": "case", "status": "preflight_refused", "returncode": 2}
        self.payload = {"candidate_source_commit": "source", "candidate_image": "image",
            "candidate_image_contract": {"image_digest": "image"},
            "owner": "old-0000-case", "explicit_case_list": ["case"],
            "parallel_contract": self.campaign["parallel_contract"],
            "spawned": False, "truth_used_at_assembly_time": False,
            "paths": {"slot_auth": str(self.grant), "evidence_root": str(check),
                      "lease_root": str(self.worker), "lock": str(self.worker/".global-worker.lock")}}
        self.manifest.write_text(json.dumps(self.payload))
        self.log.write_text("runner: error: gate failed closed: live watchdog readiness failed: watchdog_failed\n")
        patches = [
            patch.object(p.core.runner, "SLOT_AUTH_ROOT", self.auth),
            patch.object(p.core.runner, "DEFAULT_LEASE_ROOT", str(self.worker)),
            patch.object(p.resource_pool, "read_budget", return_value=(None,"pin")),
        ]
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)

    def prove(self):
        return p.proof(self.row,self.home,doc=self.doc,batch=self.batch,
                       index=0,campaign=self.campaign)

    def test_exact_refusal(self):
        self.assertTrue(self.prove()["execution_authority_absent"])

    def test_actual_request_refuses(self):
        (self.home/"request.json").touch()
        with self.assertRaisesRegex(ValueError,"execution artifacts"):
            self.prove()

    def test_grant_exists_refuses(self):
        self.grant.touch()
        with self.assertRaisesRegex(ValueError,"grant exists"):
            self.prove()

    def test_consumed_grant_refuses(self):
        self.ledger.write_text(json.dumps({"schema":"ivanka.p1.slot-consumption.v1",
            "slot_sha256":self.grant.stem,"owner":"old-0000-case"})+"\n")
        with self.assertRaisesRegex(ValueError,"consumed"):
            self.prove()

    def test_prior_lease_refuses(self):
        p.lease.acquire(self.worker,"other","pilot",owner="old-0000-case",cid="a"*64)
        with self.assertRaisesRegex(ValueError,"lease history"):
            self.prove()

    def test_unrecognized_error_refuses(self):
        self.log.write_text("runner: error: gate failed closed: image missing\n")
        with self.assertRaisesRegex(ValueError,"known exact"):
            self.prove()

    def test_manifest_spawned_refuses(self):
        self.manifest.write_text(json.dumps({**self.payload,"spawned":True}))
        with self.assertRaisesRegex(ValueError,"prepared core manifest"):
            self.prove()
