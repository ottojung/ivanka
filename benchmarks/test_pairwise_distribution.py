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
assert.ok(missing.includes("No samples have recorded values for both assemblers."));
assert.equal((missing.match(/class="distribution-kde-outline"/g)||[]).length,0);
for(const s of run.samples)s.score.b=1;
assert.ok(!plot().includes('class="distribution-kde-outline"'));
for(const s of run.samples)delete s.score.b;
assert.ok(plot().includes("No samples have recorded values for both assemblers."));
"""
        subprocess.run(["node", "-e", script, str(SITE)], check=True)


    def test_raw_distributions_are_independent_of_exponent(self):
        script = r"""
const assert=require("node:assert/strict");
const path=require("node:path"),site=process.argv[1];
const views=require(path.join(site,"compare_views.js"));
const psi=require(path.join(site,"subjects.js"));
const run={cohort:"real",sample_count:6,tools:["a","b"],samples:[
  {alias:"1",score:{a:4,b:1}},{alias:"2",score:{a:1,b:3}},
  {alias:"3",score:{a:4,b:4}},{alias:"4",score:{a:8,b:1}},
  {alias:"5",score:{a:2}},{alias:"6",score:{b:9}}]};
const subject={key:"alignment",direction:"higher",label:"Alignment"};
const entry={key:"alignment",paired:4,expected:6};
const charts=[0,1,2,Infinity,"all"].map(r=>{
  psi.casePsi(3,r);
  return views.matrixPlots(run,{},[subject],"a","b",[entry]);
});
assert.equal(new Set(charts).size,1);
const html=charts[0];
assert.ok(html.includes("5 measured")&&html.includes("4/6 comparable cases"));
assert.ok(html.includes("4 paired samples plotted"));
assert.equal((html.match(/class="pair-coverage"/g)||[]).length,1);
assert.ok(html.indexOf('class="pair-coverage"')<html.indexOf("<svg"));
assert.ok(html.includes("distribution-kde series-a"));
assert.ok(html.includes("distribution-kde series-b"));
assert.ok(!html.includes("Raw metric distributions"));
assert.ok(!html.includes("certified"));
assert.ok(!html.includes("psi-contributions"));
assert.ok(!html.includes("<h4>"));
assert.equal((html.match(/<text x="57"/g)||[]).length,2);
assert.ok(views.matrixPlots(run,{},[subject],"a","b",[entry],true)
  .includes('<h4 class="metric-pair-label">Alignment</h4>'));
"""
        subprocess.run(["node", "-e", script, str(SITE)], check=True)

    def test_pairwise_uses_metric_specific_intersection_including_range(self):
        script = r"""
const assert=require("node:assert/strict");
const path=require("node:path"),site=process.argv[1];
const views=require(path.join(site,"compare_views.js"));
const ranks=require(path.join(site,"rankings.js"));
const subject={key:"alignment",direction:"higher",label:"Alignment"};
const run={cohort:"real",tools:["a","b"],sample_count:7,samples:[
  {alias:"both1",score:{a:0,b:3}},{alias:"both2",score:{a:4,b:1}},
  {alias:"aOnly",score:{a:1000}},{alias:"bOnly",score:{b:-1000}},
  {alias:"failed",score:{a:2000,b:2000},failures:["b"]},
  {alias:"invalid",score:{a:Infinity,b:-2000}},
  {alias:"missing",score:{a:null,b:null}}]};
const clean={...run,samples:run.samples.slice(0,2)};
const svg=html=>html.match(/<svg[\s\S]*<\/svg>/)?.[0];
const draw=(r,a="a",b="b")=>views.plotMetric(r,{},subject,a,b);
assert.equal(svg(draw(run)),svg(draw(clean)));
assert.equal(svg(draw(run,"b","a")),svg(draw(clean,"b","a")));
assert.ok(draw(run).includes("2 paired samples plotted"));
assert.equal(ranks.measurements(run,{},"score","a").length,4);
assert.equal(ranks.measurements(run,{},"score","b").length,4);
const disjoint={...run,samples:run.samples.slice(2,4)};
assert.ok(draw(disjoint).includes("No samples have recorded values for both assemblers."));
assert.ok(!svg(draw(disjoint)));
const legacy={cohort:"historical",families:[{family:"f",sample_count:5,scores:{a:2,b:3}}]};
assert.ok(!svg(draw(legacy)));
const diagnostic={key:"covered_alignment_score",direction:"higher"};
const snapshot={metric_catalog:{covered_alignment_score:{unit:"points",direction:"higher"}}};
const diagRun={...run,samples:[
  {alias:"one",score:{a:1},diagnostics:{a:{covered_alignment_score:7},b:{covered_alignment_score:8}}},
  {alias:"two",score:{a:1,b:2},diagnostics:{a:{covered_alignment_score:1000}}},
  {alias:"three",diagnostics:{b:{covered_alignment_score:2000}}}]};
assert.equal(svg(views.plotMetric(diagRun,snapshot,diagnostic,"a","b")),
  svg(views.plotMetric({...diagRun,samples:diagRun.samples.slice(0,1)},snapshot,diagnostic,"a","b")));
const zoom=r=>{
  const chart={innerHTML:""}, host={};
  const node={querySelector:s=>s===".range-host"?host:chart};
  global.BenchRange={mount:(host,models,render)=>{
    assert.deepEqual(models.map(x=>x.n),[4,2,2]);
    render([0,3]);
  }};
  views.bindRanges({querySelectorAll:()=>[node]},r,{},[subject],"a","b",()=> "key",new Map());
  return chart.innerHTML;
};
assert.equal(zoom(run),zoom(clean));
"""
        subprocess.run(["node", "-e", script, str(SITE)], check=True)

    def test_window_rebins_and_excludes_outside_values(self):
        script = r"""
const assert=require("node:assert/strict");
const path=require("node:path"),site=process.argv[1];
const d=require(path.join(site,"distribution.js"));
const a=Array.from({length:100},(_,i)=>i),b=a.map(x=>x+.25);
const full=d.compare(a,b),n=full.pooled.bins.length;
const range=[20,40], zoom=d.windowCompare(a,b,full,range);
assert.equal(zoom.first.n,21);
assert.equal(zoom.second.n,20);
assert.equal(zoom.pooled.n,41);
for(const series of [zoom.first,zoom.second,zoom.pooled]){
  assert.equal(series.bins.length,n);
  assert.equal(series.bins[0].from,20);
  assert.ok(Math.abs(series.bins.at(-1).to-40)<1e-10);
  assert.equal(series.bins.reduce((sum,b)=>sum+b.count,0),series.n);
  assert.ok(Math.abs(series.bins.reduce((sum,b)=>sum+b.density*(b.to-b.from),0)-1)<1e-10);
}
assert.deepEqual(zoom.first.bins.map(x=>x.from),zoom.second.bins.map(x=>x.from));
assert.ok(zoom.first.bandwidth<full.first.bandwidth);
const empty=d.windowCompare(a,b,full,[1000,1001]);
assert.equal(empty.pooled.n,0);
assert.equal(empty.first.bins.length,n);
assert.ok(empty.first.bins.every(b=>b.count===0&&b.density===0));
const one=d.windowCompare(a,b,full,[0,.1]);
assert.equal(one.first.n,1);
assert.equal(one.second.n,0);
assert.equal(one.second.bins.length,n);
assert.equal(one.first.curve.length,0);
assert.equal(d.windowCompare(a,b,full,null),full);
const single=d.model(a);
assert.equal(d.windowModel(a,single,range).bins.length,single.bins.length);
assert.throws(()=>d.windowModel(a,single,[1,1]),RangeError);
"""
        subprocess.run(["node", "-e", script, str(SITE)], check=True)


if __name__ == "__main__":
    unittest.main()
