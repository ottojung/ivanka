import unittest
from unittest.mock import patch

from benchmarks.expanded import p1_development_readback as r


class ReadbackTests(unittest.TestCase):
    def test_release_and_stop_proof_bind_exact_owner(self):
        cid = "a"*64
        guard = {"lease":"lease", "status":"completed", "stop_retired_by":"owner",
                 "result":{"teardown":{"cid":cid}}}
        proof = {"cid":cid}
        rows = [
            {"lease":"lease", "state":"active", "owner":"owner", "cid":cid},
            {"lease":"lease", "event":"stop_retired", "owner":"owner", "cid":cid,
             "proof":{"cid":cid}},
            {"lease":"lease", "state":"released", "owner":"owner", "cid":cid},
        ]
        with patch.object(r.teardown, "require_proof"):
            r.validate_lease(rows, guard, proof, "owner")
            for bad in (rows[:-1], [rows[0], rows[2]],
                        [rows[0], rows[1], {**rows[2], "owner":"other"}]):
                with self.assertRaises(ValueError):
                    r.validate_lease(bad, guard, proof, "owner")
            with self.assertRaises(ValueError):
                r.validate_lease(rows, guard, {"cid":"b"*64}, "owner")
