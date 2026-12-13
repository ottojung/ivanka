"""A crash before the namespace link must not poison every later admission.

``parallel_spawn_permit._namespace`` creates its identity with the shared
no-replace ``resource_pool._create``: a fsynced temporary file is hard-linked
to the authoritative name, and only that link publishes it. A crash between
the temporary write and the link leaves a ``.pending`` file behind. The
namespace emptiness proof then saw a non-empty directory and refused forever,
although no namespace or permit had ever been published.

The claim roster already keeps its unpublished staging outside the scanned
directory. The namespace is the remaining scanned directory, so its exact
dead staging entries are recognized as unpublished while every other entry
still refuses.
"""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fail_closed_guard import parallel_spawn_permit as permit, resource_pool
from fail_closed_guard.errors import GuardExceeded


class NamespaceStagingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.base = permit.directory(self.root)
        self.base.parent.mkdir(mode=0o700)

    def crash_before_link(self):
        """Fork a real crash exactly between the temporary write and link."""
        pid = os.fork()
        if pid == 0:
            def crash(*_args, **_kwargs):
                os._exit(73)
            with patch.object(resource_pool.os, "link", side_effect=crash):
                permit._namespace(self.root, create=True)
            os._exit(99)
        _, status = os.waitpid(pid, 0)
        self.assertEqual(os.waitstatus_to_exitcode(status), 73)

    def test_crash_before_namespace_link_does_not_poison_admission(self):
        self.crash_before_link()
        self.assertFalse((self.base / "namespace.json").exists())
        [pending] = list(self.base.iterdir())
        self.assertTrue(pending.name.startswith(".namespace.json."))
        self.assertTrue(pending.name.endswith(".pending"))
        raw = pending.read_bytes()
        # Before the fix this raises: the never-published temporary is the
        # only entry, but the emptiness proof treated it as prior authority.
        identity = permit._namespace(self.root, create=True)
        self.assertEqual(identity, permit._namespace(self.root))
        self.assertTrue((self.base / "namespace.json").is_file())
        # The dead staging bytes are evidence, not authority: never adopted
        # as the namespace and never silently rewritten.
        self.assertEqual(pending.read_bytes(), raw)

    def test_unknown_entry_still_refuses_namespace_creation(self):
        self.base.mkdir(mode=0o700)
        (self.base / "foreign.json").write_text("{}\n")
        with self.assertRaises(GuardExceeded):
            permit._namespace(self.root, create=True)
        self.assertFalse((self.base / "namespace.json").exists())

    def test_pending_of_another_name_is_not_ignored(self):
        self.base.mkdir(mode=0o700)
        (self.base / ".permit.json.dead.pending").write_text("{}\n")
        with self.assertRaises(GuardExceeded):
            permit._namespace(self.root, create=True)

    def test_namespace_pending_symlink_still_refuses(self):
        self.base.mkdir(mode=0o700)
        target = self.root / "foreign"
        target.write_text("{}\n")
        (self.base / ".namespace.json.dead.pending").symlink_to(target)
        with self.assertRaises(GuardExceeded):
            permit._namespace(self.root, create=True)

    def test_existing_namespace_is_unaffected(self):
        identity = permit._namespace(self.root, create=True)
        self.assertEqual(permit._namespace(self.root), identity)
        document = json.loads((self.base / "namespace.json").read_bytes())
        self.assertEqual(document["schema"], permit.NAMESPACE)


if __name__ == "__main__":
    unittest.main()
