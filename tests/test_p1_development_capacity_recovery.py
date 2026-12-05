import unittest
from scripts.p1_development_capacity_recovery import check_unlaunched


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.owners = {"refused","later"}
        self.bindings = {"cases_sha256":"abc","evidence_root":"/refused"}
        self.consumptions = [{"owner":"refused","schema":"ivanka.p1.slot-consumption.v1",**self.bindings}]

    def check(self, events=(), claims=(), consumed=None):
        check_unlaunched(self.owners,"refused",self.bindings,list(events),list(claims),
                         self.consumptions if consumed is None else consumed)

    def test_exact_no_launch(self):
        self.check(events=[{"owner":"unrelated"}],claims=[{"lease_owner":"unrelated"}])

    def test_old_or_successor_lease_or_claim_refused(self):
        for owner in ("refused","later","refused-capacity-retry1","later-capacity-retry1"):
            with self.subTest(owner=owner):
                with self.assertRaises(ValueError):
                    self.check(events=[{"owner":owner}])
                with self.assertRaises(ValueError):
                    self.check(claims=[{"lease_owner":owner}])

    def test_missing_duplicate_or_wrong_consumption_refused(self):
        for consumed in ([],self.consumptions*2,[{**self.consumptions[0],"evidence_root":"/other"}],
                         self.consumptions+[{"owner":"later"}],
                         self.consumptions+[{"owner":"refused-capacity-retry1"}]):
            with self.subTest(consumed=consumed), self.assertRaises(ValueError):
                self.check(consumed=consumed)
