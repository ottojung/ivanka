"""Safety properties for the read-only transition planner."""
import json
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import readonly_store_transition as t


class TransitionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.graph, self.run, self.source, self.namespace = [self.root / s for s in ('graph', 'run', 'archive', 'isolated')]
        for p in (self.graph, self.run, self.source, self.namespace):
            p.mkdir()
        self.conf = self.root / 'storage.conf'
        self.conf.write_text(f'[storage]\ndriver="overlay"\ngraphroot="{self.graph}"\nrunroot="{self.run}"\n')
        self.att = self.root / 'attestation.json'
        self.images = {name: f'{i:064x}' for i, name in enumerate(sorted(t.ROSTER), 1)}
        self.att.write_text(json.dumps({'images': {name: {'image_sha256': img} for name, img in self.images.items()}}))
        self.metadata = self.source / 'overlay-images/images.json'
        self.metadata.parent.mkdir()
        self.rows = [{'id': i, 'digest': 'sha256:' + 'f'*64} for i in self.images.values()]
        self.metadata.write_text(json.dumps(self.rows))
        self.live = [{'Id': 'sha256:' + self.images[n]} for n in ('ivanka', 'spades')]
        self.info = {'store': {'graphRoot': str(self.graph), 'runRoot': str(self.run), 'graphDriverName': 'overlay'}}

    def invoke(self, *, pin=None, verify=None):
        with patch.object(t.reuse, 'command', side_effect=[self.info, self.live]), patch.object(t.reuse, 'verify', side_effect=verify or self.verify):
            return t.plan(self.conf, pin or t.digest(self.conf.read_bytes()), self.source, self.namespace, self.att, t.digest(self.att.read_bytes()))

    def verify(self, source, namespace, image, manifest, run):
        return {'source_metadata_sha256': t.digest(self.metadata.read_bytes()), 'image_id': image, 'manifest_sha256': manifest}

    def test_plan_preserves_config_and_has_no_authority(self):
        original = self.conf.read_bytes()
        metadata = self.metadata.read_bytes()
        plan, proposed = self.invoke()
        self.assertEqual(self.conf.read_bytes(), original)
        self.assertEqual(self.metadata.read_bytes(), metadata)
        decoded = tomllib.loads(proposed.decode())['storage']
        self.assertEqual(decoded.pop('options'), {'additionalimagestores': [str(self.source)]})
        self.assertEqual(decoded, tomllib.loads(original.decode())['storage'])
        self.assertEqual(plan['proposed_conf_sha256'], t.digest(proposed))
        self.assertEqual(sum(x['status']=='read_only_preflight' for x in plan['images'].values()), 5)
        self.assertFalse(plan['execution_authorized'])
        self.assertFalse(plan['deployment_authorized'])
        self.assertTrue(plan['requires_quiescence'])
        self.assertTrue(plan['requires_repin_and_watchdog_review'])

    def test_wrong_pin(self):
        with self.assertRaisesRegex(ValueError, 'pin differs'):
            self.invoke(pin='0'*64)

    def test_wrong_live_root(self):
        self.info['store']['graphRoot'] = str(self.namespace)
        with self.assertRaisesRegex(ValueError, 'live store differs'):
            self.invoke()

    def test_missing_archived_image(self):
        self.metadata.write_text(json.dumps([r for r in self.rows if r['id'] != self.images['abyss']]))
        with self.assertRaisesRegex(ValueError, 'missing from archived'):
            self.invoke()

    def test_metadata_drift(self):
        def drift(*args):
            self.metadata.write_text(self.metadata.read_text()+' ')
            return self.verify(*args)
        with self.assertRaisesRegex(ValueError, 'metadata changed'):
            self.invoke(verify=drift)

    def test_unknown_options(self):
        with self.conf.open('a') as f:
            f.write('[storage.options]\nadditionalimagestores=[]\n')
        with self.assertRaisesRegex(ValueError, 'simple overlay'):
            self.invoke()

    def test_overlapping_roots(self):
        self.namespace = self.source / 'nested'
        self.namespace.mkdir()
        with self.assertRaisesRegex(ValueError, 'roots overlap'):
            self.invoke()
