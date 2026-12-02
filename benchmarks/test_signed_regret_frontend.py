"""Signed regret must reach website ranking, geometry, and paired rows."""
import shutil
import subprocess
from pathlib import Path
import unittest


class SignedRegretFrontendTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node not available")
    def test_rankings_show_negative_values_and_paired_difference(self):
        root = Path(__file__).resolve().parents[1]/"site/bench"
        script = r"""
const assert=require("node:assert/strict");
const R=require(process.argv[1]);
const D=require(process.argv[2]);
const key="useful_reconstruction_regret";
const run={id:"signed",tools:["ivanka","iva","missing"],sample_count:3,samples:[
 {alias:"a",diagnostics:{ivanka:{[key]:-.2},iva:{[key]:.2}},failures:[]},
 {alias:"b",diagnostics:{ivanka:{[key]:-.1},iva:{[key]:.1}},failures:[]},
 {alias:"c",diagnostics:{ivanka:{},iva:{},missing:{}},failures:[]}
]};
const rows=R.summary(run,null,key,"lower");
assert.deepEqual(rows.map(r=>r.tool),["ivanka","iva","missing"]);
assert.ok(rows[0].mean<0);
assert.equal(rows[0].observed,2);
assert.equal(rows[2].mean,null);
assert.deepEqual(R.barGeometry(-.2,.4,true),{left:25,width:25});
assert.deepEqual(R.barGeometry(.2,.4,true),{left:50,width:25});
assert.deepEqual(R.barGeometry(0,.4,true),{left:50,width:0});
assert.deepEqual(R.barGeometry(null,.4,true),{left:50,width:0});
assert.deepEqual(R.barGeometry(.2,.4,false),{left:0,width:50});
assert.equal(R.pairs(run,null,key,"lower","ivanka","iva")[0].delta,.4);
assert.equal(R.pairs(run,null,key,"lower","ivanka","iva")[2].delta,null);
const dist=D.model([-0.2,0,.1]);
assert.equal(dist.n,3);
assert.ok(dist.range[0]<0 && dist.range[1]>0);
"""
        result = subprocess.run(["node", "-e", script, str(root/"rankings.js"),
                                 str(root/"distribution.js")],
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
