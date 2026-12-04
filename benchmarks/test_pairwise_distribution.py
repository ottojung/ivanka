"""Keep shared-bin hints and pairwise series styling consistent."""
from pathlib import Path
import shutil
import subprocess
import unittest


SITE = Path(__file__).resolve().parents[1] / "site" / "bench"


@unittest.skipUnless(shutil.which("node"), "Node.js unavailable")
class PairwiseDistributionTests(unittest.TestCase):
    def test_shared_bin_hints_and_kde_outlines(self):
        script = r"""
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const site=process.argv[1];
const views=require(path.join(site,"compare_views.js"));
const density=require(path.join(site,"distribution.js"));
const a=[1,2,2,3,4,5], b=[2,3,4,4,4,6];
const run={cohort:"real",tool_labels:{a:"A & B",b:"C < D"},
  samples:a.map((v,i)=>({alias:"R"+i,score:{a:v,b:b[i]}}))};
const plot=()=>views.plotMetric(run,{}, {key:"alignment"},"a","b");
const html=plot(), comparison=density.compare(a,b);
const hits=[...html.matchAll(/<rect class="distribution-bin-hit"[^>]*><title>([^<]*)<\/title><\/rect>/g)];
assert.equal(hits.length,comparison.first.bins.length);
for(let i=0;i<hits.length;i++){
  const hint=hits[i][1];
  assert.ok(hint.includes("A &amp; B: "+comparison.first.bins[i].count+" values"));
  assert.ok(hint.includes("C &lt; D: "+comparison.second.bins[i].count+" values"));
  assert.equal(hint.split("\n").length,3);
  assert.ok(hits[i][0].includes('y="13"')&&hits[i][0].includes('height="195"'));
}
assert.equal((html.match(/<title>/g)||[]).length,hits.length);
const paths=[...html.matchAll(/<path class="(distribution-kde[^"]*)" d="([^"]+)"/g)];
assert.deepEqual(paths.map(p=>p[1]),[
  "distribution-kde-outline","distribution-kde series-a",
  "distribution-kde-outline","distribution-kde series-b"]);
assert.equal(paths[0][2],paths[1][2]);
assert.equal(paths[2][2],paths[3][2]);
assert.ok(html.indexOf('class="distribution-bin-hit"')>html.indexOf(paths[3][0]));
const css=fs.readFileSync(path.join(site,"style.css"),"utf8");
for(const [series,color] of [["a","blue"],["b","red"]]){
  assert.ok(css.includes(".matrix-plot .distribution-bin.series-"+series+"{fill:var(--"+color+")"));
  assert.ok(css.includes(".matrix-plot .distribution-kde.series-"+series+"{stroke:var(--"+color+")}"));
  assert.ok(css.includes(".series-key.series-"+series+"{color:var(--"+color+")}"));
}
assert.ok(css.includes("stroke:#000;stroke-width:5"));
assert.ok(css.includes(".distribution-bin-hit{fill:transparent;pointer-events:all}"));
for(const s of run.samples)delete s.score.a;
const missing=plot();
assert.ok(missing.includes("A &amp; B: N/A (no recorded values)"));
assert.equal((missing.match(/class="distribution-kde-outline"/g)||[]).length,1);
for(const s of run.samples)s.score.b=1;
assert.ok(!plot().includes('class="distribution-kde-outline"'));
for(const s of run.samples)delete s.score.b;
assert.ok(plot().includes("No recorded values for either assembler."));
"""
        subprocess.run(["node", "-e", script, str(SITE)], check=True)


if __name__ == "__main__":
    unittest.main()
