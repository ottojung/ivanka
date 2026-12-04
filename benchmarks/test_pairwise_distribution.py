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


    def test_exponent_views_use_paired_differences(self):
        script = r"""
const assert=require("node:assert/strict");
const path=require("node:path"),site=process.argv[1];
const views=require(path.join(site,"compare_views.js"));
const run={cohort:"real",sample_count:6,tools:["a","b"],samples:[
  {alias:"1",score:{a:4,b:1}},{alias:"2",score:{a:1,b:3}},
  {alias:"3",score:{a:4,b:4}},{alias:"4",score:{a:8,b:1}},
  {alias:"5",score:{a:2}},{alias:"6",score:{b:9}}]};
const subject={key:"alignment",direction:"higher",label:"Alignment"};
const ds=views.pairedDeltas(run,{},subject,"a","b");
assert.deepEqual(ds,[3,-2,0,7]);
assert.deepEqual(views.psiValues(ds,0),[1,-1,0,1]);
assert.deepEqual(views.psiValues(ds,1),ds);
assert.deepEqual(views.psiValues(ds,2),[9,-4,0,49]);
assert.deepEqual(views.pairedDeltas(run,{}, {...subject,direction:"lower"},"a","b"),[-3,2,0,-7]);
const charts=["0","1","2","Infinity","all"].map(r=>views.plotPsi(run,{},subject,"a","b",r));
assert.equal(new Set(charts).size,5);
assert.ok(charts[0].includes("Sign of paired difference"));
assert.ok(charts[2].includes("|p|^2"));
assert.ok(charts[3].includes("tail-marker"));
assert.ok(charts[4].includes("Normalized Ψ(r)"));
for(const html of charts)assert.ok(!/NaN|undefined/.test(html));
const entry={key:"alignment",paired:4,expected:6};
const html=views.matrixPlots(run,{},[subject],"a","b","2",[entry]);
assert.ok(html.includes("5 measured")&&html.includes("4/6 comparable cases"));
assert.equal((html.match(/class="pair-coverage"/g)||[]).length,1);
assert.ok(html.includes("Raw metric distributions"));
assert.ok(!html.includes("certified"));
const ties={...run,samples:[{alias:"1",score:{a:2,b:2}}]};
assert.ok(!/NaN|undefined/.test(views.plotPsi(ties,{},subject,"a","b","all")));
"""
        subprocess.run(["node", "-e", script, str(SITE)], check=True)

if __name__ == "__main__":
    unittest.main()
