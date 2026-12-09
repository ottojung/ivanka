"""Every displayed metric has a standalone explanation in every view."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

from benchmarks.assembler_bench.current_mapping import catalog
from benchmarks.assembler_bench.public_vocabulary import find_tokens

SITE = Path(__file__).resolve().parents[1] / "site" / "bench"


@unittest.skipUnless(shutil.which("node"), "Node.js not installed")
class MetricDescriptionsTests(unittest.TestCase):
    def test_catalog_uses_neutral_public_vocabulary(self):
        self.assertEqual(find_tokens(json.dumps(catalog())), [])
        self.assertEqual(find_tokens((SITE / "metric_descriptions.js").read_text()), [])

    def test_technical_details_are_optional_in_both_views(self):
        for filename in ("app.js", "compare_views.js"):
            text = (SITE / filename).read_text()
            self.assertIn('class="metric-method"', text)
            self.assertIn("How is this calculated?", text)
            self.assertIn("info.method", text)

    def test_complete_display_catalog_and_consistent_views(self):
        script = """
const assert = require('node:assert/strict');
const catalog = JSON.parse(process.argv[1]);
const copy = require(process.argv[2]);
const ranks = require(process.argv[3]);
const run = {alignment_revision: 'uncovered_whole_seed_max_v1'};
for(const [key, raw] of Object.entries(catalog)){
    const pair=copy.get(key);
    assert.ok(pair && pair[0].length>60 && pair[1].length>20 && pair[2].length>60, key);
    assert.match(pair[0], /^(How|What|On average|Across|For every|For how long|Approximately|When)[ ,]/, key);
    assert.notEqual(pair[0],pair[2],key);
    const info=ranks.definition(key,catalog,run);
    assert.equal(info.description,pair[0],key);
    assert.equal(info.denominator,pair[1],key);
    assert.equal(info.method,pair[2],key);
    assert.equal(info.unit,raw.unit,key);
    assert.equal(info.category,raw.category,key);
    assert.equal(info.competitive,raw.competitive,key);
    assert.equal(info.direction,raw.suggested_direction,key);
}
for(const key of ['score','seconds','historical_score','exact_coverage_supported_bases','exact_coverage_overlapped_supported_bases']){
    assert.ok(copy.get(key),key);
}
assert.match(ranks.definition('covered_alignment_score',catalog,run).description,/100-read/);
assert.match(ranks.definition('score',catalog,run).description,/one read/);
assert.match(ranks.definition('score',catalog,{}).description,/archived/);
const weighted=copy.get('weighted_covered_alignment_score');
assert.match(weighted[0],/less weight to samples/);
assert.match(weighted[2],/smallest estimated unmapped-to-covered fraction/);
assert.match(weighted[2],/same sample weight/);
assert.match(weighted[1],/Zero minimum is valid/);
assert.ok(weighted[1].includes("max(100, best observed covered alignment)"));
assert.match(copy.get('unmapped_to_covered_fraction')[0],/not an exact count/);
assert.match(copy.get('exact_coverage_overlapped_mean')[0],/first and last 70 letters/);
for (const stage of ['covered','uncovered']) {
    const likelihood=copy.get(stage+'_seeded_mean_pair_nll_upper_bound');
    assert.match(likelihood[0],/^How well could the reconstructed DNA explain/);
    assert.match(likelihood[0],/lower this score/);
    assert.match(likelihood[0],/not the probability that the reconstruction is correct/);
    assert.doesNotMatch(likelihood[0],/whole-seed|Phred|seed-based|deterministic sample/i);
    assert.match(likelihood[2],/Phred substitution errors/);
    assert.match(likelihood[2],/1% noise component/);
    assert.match(likelihood[2],/upper bound/);
    assert.match(copy.get(stage+'_read_kmer_recall')[0],/90%.*0.90/);
    assert.match(copy.get(stage+'_read_kmer_precision')[0],/90%/);
    assert.match(copy.get(stage+'_paired_read_consistency')[0],/opposite ends of the same DNA fragment/);
    assert.match(copy.get(stage+'_abundance_uniform_mean_pair_nll')[0],/^How well can the reconstructed DNA explain/);
    assert.match(copy.get(stage+'_abundance_uniform_mean_pair_nll')[0],/counts equally/);
    assert.match(copy.get(stage+'_abundance_uniform_mean_pair_nll')[1],/uncertified/);
    assert.equal(ranks.definition(stage+'_abundance_uniform_mean_pair_nll',catalog,run).direction,'lower');
}
const ordered=ranks.metricKeys(catalog,run);
for(const stage of ['covered','uncovered']){
    const exact=stage+'_exact_mean_pair_nll',approx=stage+'_seeded_mean_pair_nll_upper_bound';
    assert.ok(ordered.indexOf(exact)<ordered.indexOf(approx));
    assert.match(copy.get(exact)[2],/every feasible fragment/);
    assert.match(copy.get(exact)[0],/not just placements/);
    assert.equal(ranks.definition(exact,catalog,run).direction,'lower');
}
assert.equal(ranks.definition('unknown',catalog,run),null);
assert.equal(ranks.definition('native_read_kmer_recall',{native_read_kmer_recall:{label:"native"}},run),null);
assert.equal(ranks.definition('minimum_unmapped_to_covered_fraction',catalog,run).competitive,false);
assert.equal(ranks.definition('score',catalog,run).category,'Reference agreement');
assert.equal(ranks.definition('seconds',catalog,run).category,'Resource usage');
assert.equal(ranks.categories.length,6);
"""
        result = subprocess.run(
            ["node", "-e", script, json.dumps(catalog()),
             str(SITE / "metric_descriptions.js"), str(SITE / "rankings.js")],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
