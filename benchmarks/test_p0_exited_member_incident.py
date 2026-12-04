import copy
import unittest

from benchmarks.expanded import p0_exited_member_incident as c
from benchmarks import test_p0_watchdog_collateral as fixture

OWN, FOREIGN = fixture.OWN, fixture.FOREIGN


class ExitedMemberIncidentTests(unittest.TestCase):
    def fixture(self):
        row, events, incident = fixture.CollateralWatchdogTests().fixture()
        events[1]["pid"] = 10
        events.append({"event": "stop_retired", "lease": "own",
                       "owner": "own", "cid": OWN, "at_utc": 2403,
                       "proof": events[3]["proof"]})
        incident.update(reason="measurement_unavailable", observations={
            "measurement_detail": {"pid": 11, "pid_field": 11, "scope": "member",
                "state": "Z", "exit_proven": True, "record_present": True,
                "identity_hash_present": True, "pid_ns_present": True,
                "rss_present": False, "structural_unavailable": False, "starttime": 10,
                "stat_first_error": None, "stat_second_error": None, "status_error": None},
            "controller": {"identity": {"observed": {
                "identity_matches": True, "present": True, "pid": 12}}},
            "heartbeat": {"cid": FOREIGN, "pid": 12, "age_seconds": .1}})
        race = {"worker": "own", "cid": None, "reason": "unsupported_lease",
                "lease_state": "unsupported", "action": "none", "observations": {},
                "teardown": None, "at_utc": 2403.5, "result": "fail_closed"}
        return row, events, [incident, race]

    def test_exact_pattern_is_proposal_only(self):
        row, events, observations = self.fixture()
        result = c.correlate(row, events, observations)
        self.assertEqual(result["own_cid"], OWN)
        self.assertFalse(result["launch_authorized"])
        self.assertFalse(result["recovery_authorized"])
        self.assertFalse(result["historical_marker_observed_directly"])

    def test_live_missing_leader_or_unproven_member_rejected(self):
        for changes in ({"state": "R"}, {"exit_proven": False},
                        {"scope": "leader"}, {"pid": 10, "pid_field": 10},
                        {"identity_hash_present": False}, {"structural_unavailable": True},
                        {"starttime": None}, {"rss_present": True}):
            row, events, observations = self.fixture()
            observations[0]["observations"]["measurement_detail"].update(changes)
            with self.subTest(changes=changes):
                self.assertIsNone(c.correlate(row, events, observations))

    def test_race_must_be_between_retirement_and_release(self):
        row, events, observations = self.fixture()
        for changes in ({"at_utc": 2402}, {"at_utc": 2404}, {"action": "teardown"},
                        {"cid": OWN}, {"reason": "identity_lost"}):
            altered = copy.deepcopy(observations)
            altered[1].update(changes)
            self.assertIsNone(c.correlate(row, events, altered))
        self.assertIsNone(c.correlate(row, events[:-1], observations))
        self.assertIsNone(c.correlate(row, events, observations + [observations[0]]))
        self.assertIsNone(c.correlate(row, events, observations[:1]))

    def test_unverified_foreign_close_or_controller_rejected(self):
        row, events, observations = self.fixture()
        events[2]["proof"]["fresh_absence_check"] = False
        self.assertIsNone(c.correlate(row, events, observations))
        row, events, observations = self.fixture()
        observations[0]["observations"]["controller"]["identity"]["observed"]["identity_matches"] = False
        self.assertIsNone(c.correlate(row, events, observations))
