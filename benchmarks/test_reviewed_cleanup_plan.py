import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from benchmarks.reviewed_cleanup_plan import targets, execute, check_arm, POLICY


class ReviewedPlanTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = self.base/"px"
        self.path = self.root/"outputs"/"minia-PX-R001"
        self.path.mkdir(parents=True)
        self.manifest = self.base/"plan.jsonl"
        self.row = {"status":"planned","path":str(self.path),"policy":POLICY,
                    "planned_bytes":100,"planned_files":2}

    def write(self, rows=None):
        rows = [self.row] if rows is None else rows
        from collections import Counter
        totals = Counter(x["status"] for x in rows)
        totals["planned_bytes"] = sum(x.get("planned_bytes",0) for x in rows)
        totals["removed_unlisted_allocated_bytes"] = 0
        rows = [*rows, {"root":str(self.root),"policy":POLICY,"summary":dict(totals)}]
        data = ("\n".join(map(json.dumps,rows))+"\n").encode()
        self.manifest.write_bytes(data)
        return hashlib.sha256(data).hexdigest()

    def test_reviewed_plan_pins_nonempty_terminal_arms(self):
        refused = {"status":"refused","path":str(self.root/"outputs"/"other")}
        pin = self.write([self.row,refused])
        self.assertEqual(targets(self.root,self.manifest,pin),[self.row])
        with self.assertRaisesRegex(ValueError,"digest differs"):
            targets(self.root,self.manifest,"0"*64)
        for bad in (self.root/"inputs"/"R001",self.base/"outside",
                    self.root/"outputs"/"nested"/"arm"):
            pin=self.write([{**self.row,"path":str(bad)}])
            with self.assertRaisesRegex(ValueError,"out-of-scope"):
                targets(self.root,self.manifest,pin)
        pin=self.write([self.row,self.row])
        with self.assertRaisesRegex(ValueError,"duplicate"):
            targets(self.root,self.manifest,pin)

    def test_changed_target_does_not_get_applied(self):
        pin=self.write()
        store=SimpleNamespace(root=self.root)
        def refused(folder, shared, apply, *, reviewed):
            self.assertTrue(apply)
            check_arm({**reviewed,"planned_bytes":101},reviewed)
            self.fail("changed target could mutate")
        cleaner=Mock(side_effect=refused)
        result=list(execute(self.root,self.manifest,pin,store,cleaner,apply=True))
        self.assertEqual(result[0]["status"],"refused")
        cleaner.assert_called_once_with(self.path,store,True,reviewed=self.row)
        cleaner.reset_mock()
        cleaner.side_effect=None
        cleaner.return_value={"status":"cleaned"}
        self.assertEqual(list(execute(self.root,self.manifest,pin,store,cleaner,apply=True)),
                         [{"status":"cleaned"}])
        cleaner.assert_called_once_with(self.path,store,True,reviewed=self.row)
