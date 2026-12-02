import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.expanded import calibration_execution as cal
from benchmarks.expanded.reconstructable_calibration import VERSION, fingerprint


class CalibrationExecutionTests(unittest.TestCase):
    def test_augmented_bytes_are_bound_separately_from_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            parent = 'clonal-s001'
            case = parent + '-bg180'
            base, dest = root / 'parent' / parent, root / 'new' / case
            for folder in (base, dest):
                (folder / 'reads').mkdir(parents=True)
                (folder / 'hidden-truth').mkdir()
                (folder / cal.TRUTH).write_bytes(b'unchanged truth')
                for mate in cal.MATES:
                    (folder / mate).write_bytes(b'parent reads' + (b' augmented' if folder == dest else b''))
            def hashes(folder):
                return {name: fingerprint(folder / name) for name in (cal.TRUTH, *cal.MATES)}
            old, new = hashes(base), hashes(dest)
            common = dict(family='clonal', seed=1, nominal_fractions=[1.0], hidden_truth_file=cal.TRUTH,
                          haplotype_count=1, truth_model_revision=2, score_model_revision=2,
                          truth_is_evaluation_only=True)
            (base/'manifest.json').write_text(json.dumps(dict(common, sha256=old, pairs=10, sampled_haplotype_pairs=[10])))
            (dest/'manifest.json').write_text(json.dumps(dict(common, sha256=new, pairs=15, sampled_haplotype_pairs=[15],
                calibration=dict(schema=VERSION, status='unwitnessed_candidate', parent_id=parent, parent_sha256=old,
                                 background_target_x=180, background_pairs_per_truth=[5]))))
            entry = dict(parent_id=parent, case_id=case, background_target_x=180, parent_sha256=old, candidate_sha256=new,
                         parent_manifest_sha256=fingerprint(base/'manifest.json'), candidate_manifest_sha256=fingerprint(dest/'manifest.json'))
            self.assertEqual(cal.validate_case(base.parent, dest.parent, entry, {parent: old}), (dest, new))
            with self.assertRaises(ValueError):
                cal.validate_case(base.parent, dest.parent, dict(entry, candidate_sha256=old), {parent: old})
            (dest/cal.MATES[0]).write_bytes(b'mutated')
            with self.assertRaises(ValueError):
                cal.validate_case(base.parent, dest.parent, entry, {parent: old})

    def test_explicit_retry_depth_and_parent_subset(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            parents = {f'clonal-s{i:03d}': {} for i in range(464)}
            name = 'clonal-s000'
            (root/'plan.json').write_text(json.dumps({
                'schema': cal.VERSION, 'parent_cohort_sha256': cal.PARENT,
                'source_registry_sha256': cal.REGISTRY,
                'rows': [{'id': p, 'parent_sha256': h, 'status': 'calibrate'}
                         for p, h in parents.items()]}))
            candidate = root/(name+'-bg240')
            candidate.mkdir()
            (candidate/'manifest.json').write_text(json.dumps({'sha256': {}}))
            base = root/name
            base.mkdir()
            (base/'manifest.json').write_text('{}')
            with patch.object(cal, 'parent_rows', return_value=parents), patch.object(cal, 'validate_case'):
                plan = cal.create_plan(root, root, depth=240, parent_ids=[name])
                self.assertEqual([r['case_id'] for r in plan['cases']], [name+'-bg240'])
                with self.assertRaises(ValueError):
                    cal.create_plan(root, root, depth=241, parent_ids=[name])
                with self.assertRaises(ValueError):
                    cal.create_plan(root, root, depth=240, parent_ids=['unknown-s000'])
