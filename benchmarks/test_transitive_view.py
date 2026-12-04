"""Verify the partial order preserves evidence and has no arbitrary tie break."""
from pathlib import Path
import shutil
import subprocess
import unittest

SITE = Path(__file__).resolve().parents[1] / "site" / "bench"


@unittest.skipUnless(shutil.which("node"), "Node.js unavailable")
class TransitiveViewTests(unittest.TestCase):
    def test_ranked_pairs_and_transitive_reduction(self):
        script = r"""
const assert=require("node:assert/strict");
const t=require(process.argv[1]);
const edge=(from,to,strength)=>({from,to,strength,value:strength,paired:12});
const nodes=["a","b","c","d","e"];
const candidates=[edge("a","b",.12),edge("b","c",.09),edge("c","a",.03),
  edge("a","c",.1),edge("a","d",.05),edge("d","c",.02)];
const result=t.order(nodes,candidates);
assert.deepEqual(result.discarded,[candidates[2]]);
assert.deepEqual(result.edges.map(e=>e.from+e.to).sort(),["ab","ad","bc","dc"]);
assert.deepEqual(result.nodes,nodes);
const kept=t.adjacency(nodes,result.retained),reduced=t.adjacency(nodes,result.edges);
for(const a of nodes)for(const b of nodes)assert.equal(t.reachable(kept,a,b),t.reachable(reduced,a,b));
for(const e of result.edges)assert.ok(candidates.includes(e));
const tie=[edge("a","b",1),edge("b","c",1),edge("c","a",1),edge("c","d",1)];
for(const input of [tie,[...tie].reverse(),[tie[2],tie[0],tie[3],tie[1]]]){
  const r=t.order(nodes,input);
  assert.deepEqual(r.edges,[tie[3]]);
  assert.equal(r.discarded.length,3);
}
const stronger=t.order(nodes,[edge("a","b",2),edge("b","c",1),edge("c","a",1)]);
assert.deepEqual(stronger.edges.map(e=>e.from+e.to),["ab"]);
assert.equal(stronger.discarded.length,2);
const noEvidence=t.order(nodes,[edge("a","b",0),edge("b","c",NaN),edge("d","a",-1)]);
assert.equal(noEvidence.edges.length,0);
assert.equal(t.layout(noEvidence.nodes,noEvidence.edges).isolated.length,5);
const html=t.markup(result,x=>x,String,true,["a","b"]);
assert.equal((html.match(/class="transitive-edge-label"/g)||[]).length,4);
assert.equal((html.match(/aria-pressed="true"/g)||[]).length,1);
const all=t.markup(result,x=>x,String,false,[]);
assert.ok(!all.includes('class="transitive-edge-label"'));
const inf=t.order(nodes,[edge("a","b",Infinity),edge("b","a",Infinity)]);
assert.equal(inf.edges.length,0);
assert.equal(inf.discarded.length,2);
assert.ok(!/NaN|undefined/.test(html));
const list=t.list(result,nodes.map((tool,i)=>({tool,mean:i,observed:12,rank:99})));
assert.deepEqual(list.map(row=>[row.tool,row.rank,row.mean]),[
  ["a",1,0],["b",2,1],["d",2,3],["c",3,2],["e",null,4]]);
assert.deepEqual(t.list(noEvidence,nodes.map(tool=>({tool}))).map(row=>row.rank),
  [null,null,null,null,null]);
const positions=t.layout(result.nodes,result.edges);
for(const e of result.edges)assert.ok(positions.pts.get(e.from).y<positions.pts.get(e.to).y);
// Numeric magnitudes never affect graph coordinates.
const relabel={...result,edges:result.edges.map(e=>({...e,strength:e.strength*100,value:e.value*100}))};
assert.deepEqual(t.layout(result.nodes,result.edges),t.layout(relabel.nodes,relabel.edges));
"""
        subprocess.run(["node", "-e", script, str(SITE / "transitive.js")], check=True)


if __name__ == "__main__":
    unittest.main()
