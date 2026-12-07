"""Static inventory is a lower bound and never grants cleanup permission."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from scripts.benchmark_dependency_audit import Audit


class DependencyAuditTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name).resolve()
        self.workspace=self.root/"workspace";self.workspace.mkdir()
        self.units=self.root/"services";self.units.mkdir()
        self.audit=Audit(self.workspace)

    def script(self,text):
        p=self.units/"ivanka-worker";p.mkdir()
        (p/"run").write_text(text)

    def test_service_source_and_missing_literal_are_protected(self):
        source=self.workspace/"source";source.mkdir()
        missing=self.workspace/"missing-plan.json"
        self.script(f'cd {source}\nexec tool --plan "{missing}"\n')
        self.audit.services(self.units)
        report=self.audit.report([source,missing,self.workspace/"other"])
        self.assertEqual([x["status"] for x in report["candidates"]],
                         ["referenced","referenced","not_proven_unused"])
        self.assertIn(str(missing),report["missing"])
        self.assertFalse(report["deletion_authorized"])
        self.assertTrue(all(not x["deletion_authorized"] for x in report["candidates"]))

    def test_shared_git_worktree_parent_protected(self):
        parent=self.workspace/"parent"
        common=parent/".git";worktree=common/"worktrees/service";worktree.mkdir(parents=True)
        (common/"objects").mkdir()
        (worktree/"commondir").write_text("../..\n")
        source=self.workspace/"service";source.mkdir()
        (source/".git").write_text("gitdir: "+str(worktree)+"\n")
        self.script(f"cd {source}\n")
        self.audit.services(self.units)
        report=self.audit.report([parent])
        self.assertIn(str(common),report["references"])
        self.assertEqual(report["candidates"][0]["status"],"referenced")

    def test_git_alternates_and_symlink_targets(self):
        source=self.workspace/"source"
        objects=source/".git/objects";(objects/"info").mkdir(parents=True)
        external=self.workspace/"borrowed";external.mkdir()
        (objects/"info/alternates").write_text(str(external)+"\n")
        alias=self.workspace/"alias";alias.symlink_to(source,target_is_directory=True)
        self.script(f"cd {alias}\n")
        self.audit.services(self.units)
        report=self.audit.report([external,source])
        self.assertTrue(all(x["status"]=="referenced" for x in report["candidates"]))

    def test_registry_follows_nested_plan_pins(self):
        registry=self.workspace/"registry";(registry/"requests").mkdir(parents=True)
        (registry/"ready").mkdir()
        spec=self.workspace/"spec.json";plan=self.workspace/"plan.json"
        inv=self.workspace/"inventory.json"
        (registry/"requests"/"x.json").write_text(json.dumps({"path":str(spec)}))
        spec.write_text(json.dumps({"inventory_path":str(inv),"lanes":[{"plan_path":str(plan)}]}))
        plan.write_text(json.dumps({"out":str(self.workspace/"evidence")}))
        self.audit.registry(registry)
        report=self.audit.report([inv,self.workspace/"evidence",registry/"ready"])
        self.assertTrue(all(x["status"]=="referenced" for x in report["candidates"]))
        self.assertIn(str(inv),report["missing"])

    def test_registry_retained_manifest_protects_nested_dependencies(self):
        registry=self.workspace/"registry"
        (registry/"requests").mkdir(parents=True)
        archive=registry/"source-specs"
        archive.mkdir()
        missing=self.workspace/"deleted-spec.json"
        evidence=self.workspace/"remaining-evidence"
        raw=json.dumps({"out":str(evidence)}).encode()
        pin=hashlib.sha256(raw).hexdigest()
        (registry/"requests"/"x.json").write_text(json.dumps({"path":str(missing),"sha256":pin}))
        (archive/(pin+".json")).write_bytes(raw)
        bad=archive/("0"*64+".json")
        hidden=self.workspace/"not-verified"
        bad.write_text(json.dumps({"out":str(hidden)}))
        self.audit.registry(registry)
        report=self.audit.report([evidence])
        self.assertEqual(report["candidates"][0]["status"],"referenced")
        self.assertIn(str(missing),report["missing"])
        self.assertNotIn(str(hidden),report["references"])
        self.assertTrue(any(row["path"]==str(bad) for row in report["errors"]))
        self.assertFalse(report["deletion_authorized"])

    def test_never_execute_service_script_or_follow_invalid_json(self):
        would_create=self.workspace/"unsafe"
        invalid=self.workspace/"bad.json";invalid.write_text("{")
        self.script(f"touch {would_create}\nexec tool --plan {invalid}\n")
        self.audit.services(self.units)
        self.assertFalse(would_create.exists())
        self.assertTrue(self.audit.report()["errors"])

    def test_recursive_metadata_cycle_terminates(self):
        a=self.workspace/"a.json";b=self.workspace/"b.json"
        a.write_text(json.dumps({"path":str(b)}))
        b.write_text(json.dumps({"path":str(a)}))
        self.audit.follow(a,"explicit")
        self.assertEqual(self.audit.report()["metadata_files_scanned"],2)

    def test_path_key_and_relative_git_pointer(self):
        source=self.workspace/"source";source.mkdir()
        git=self.workspace/"repo"/".git";(git/"objects").mkdir(parents=True)
        (source/".git").write_text("gitdir: ../repo/.git\n")
        spec=self.workspace/"spec.json";spec.write_text(json.dumps(
            {"readback_sha256":{str(source):"hash"}}))
        self.audit.follow(spec,"explicit")
        self.assertIn(str(git),self.audit.report()["references"])

    def test_broken_git_pointer_reports_missing_not_unused(self):
        source=self.workspace/"source";source.mkdir()
        target=self.workspace/"removed"/".git"
        (source/".git").write_text(f"gitdir: {target}\n")
        self.script(f"cd {source}\n")
        self.audit.services(self.units)
        report=self.audit.report([target.parent])
        self.assertIn(str(target),report["missing"])
        self.assertEqual(report["candidates"][0]["status"],"referenced")

    def test_workspace_escape_is_reported_not_parsed(self):
        outside=self.root/"external.json"
        hidden=self.workspace/"should-not-be-followed"
        outside.write_text(json.dumps({"path":str(hidden)}))
        link=self.workspace/"link.json";link.symlink_to(outside)
        self.script(f"exec tool --plan {link}\n")
        self.audit.services(self.units)
        report=self.audit.report()
        self.assertIn(str(link),report["references"])
        self.assertNotIn(str(hidden),report["references"])
        self.assertTrue(report["errors"])

    def test_external_interpreter_symlink_is_protected_without_parsing(self):
        external=self.root/"python";external.write_text("executable")
        link=self.workspace/"python";link.symlink_to(external)
        self.script(f"exec {link}\n")
        self.audit.services(self.units)
        report=self.audit.report([link])
        self.assertEqual(report["references"][str(link)]["resolved"],str(external))
        self.assertEqual(report["errors"],[])
        self.assertFalse(report["candidates"][0]["deletion_authorized"])
