"""A compact, user-oriented site with one complete build provenance table."""
import shutil
import subprocess
import unittest

from assembler_bench.site_build import SITE


class CleanWebsiteTests(unittest.TestCase):
    def test_page_has_no_redundant_panels_or_decorative_title_period(self):
        html = (SITE/"index.html").read_text()
        js = (SITE/"app.js").read_text()
        self.assertIn("<em>Bench</em>", html)
        self.assertNotIn("<em>Bench.</em>", html)
        self.assertNotIn("PUBLIC RESULTS · SOURCE-ATTESTED", html)
        for removed in ("diagnosticMatrix", "diagnosticChart",
                        "diagnosticContext", "evidenceContent",
                        'class="evidence"', 'coverage-section'):
            self.assertNotIn(removed, html)
        self.assertNotIn("drawEvidence()", js)
        self.assertNotIn("drawEvidence()", html)
        self.assertNotIn("drawEvidence();", js)
        self.assertNotIn("Unmeasured diagnostics cannot be scored as zero", js)
        self.assertNotIn("Failures are not wins", js)
        self.assertNotIn("Only fully measured cases are checked", js)
        self.assertNotIn("different original score scales", js)

    def test_js_shows_four_headers_and_full_source_bound_image_ids(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node unavailable")
        code = r"""
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const js=fs.readFileSync(process.argv[1],'utf8');
const runs=JSON.parse(fs.readFileSync(process.argv[2],'utf8')).runs;
const ids=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));
const result={innerHTML:''};
const context={document:{getElementById:id=>{
  assert.equal(id,'provenanceContent');return result;
}},BenchRanks:{},BenchSubjects:{},console};
const sandbox=vm.createContext(context);
vm.runInContext(js.replace(/\bmain\(\);\s*$/,''),sandbox);
vm.runInContext('state.imageIds='+JSON.stringify(ids)+';',sandbox);
for(const run of runs){
  sandbox.TEST_RUN=run;
  vm.runInContext('state.run=TEST_RUN;drawProvenance();',sandbox);
  const html=result.innerHTML;
  assert(html.includes('class="table-scroll provenance-scroll"'));
  assert(html.includes('<h3>Assembler builds</h3>'));
  assert(html.includes('<th>Assembler</th><th>Branch</th>'));
  assert(html.includes('<th>Commit</th><th>Container image ID</th>'));
  assert(!html.includes('Image SHA256 (receipt)'));
  assert(!html.includes('= receipt'));
  const rows=(html.match(/<tr><th scope="row">/g)||[]).length;
  assert.equal(rows,run.tools.length,run.cohort);
  for(const tool of run.tools){
    const label=vm.runInContext('toolLabel('+JSON.stringify(tool)+')',sandbox);
    assert(html.includes('<th scope="row">'+label),tool);
    const image=run.micall_fork_provenance.images[tool];
    const provenance=run.roster.find(row=>row.id===tool)?.provenance||{};
    const digest=image?.image_sha256||provenance.image_sha256||run.images[tool]||
      ids.builds[tool]?.image_sha256;
    const commit=image?.source_commit||provenance.adapter_commit||
      ids.builds[tool]?.adapter_commit;
    if(commit)assert(html.includes(commit),tool);
    const branch=image?.source_branch||provenance.source_branch||
      ids.builds[tool]?.source_branch;
    assert(branch,tool+" missing branch");
    assert(html.includes("<td>"+branch+"</td>"),tool+" branch not rendered");
    const actual=digest&&ids.identities[digest]?.container_image_id;
    if(digest){
      assert(html.includes('title="Receipt identity (SHA256): '+digest+'"'),
        tool+" receipt SHA not kept in tooltip");
      const appearances=html.split(digest).length-1;
      assert.equal(appearances,actual===digest?2:1,tool+" digest exposure");
    } else if(!actual) assert(html.includes('Not recorded'),tool);
    if(actual)assert(html.includes('>'+actual+'</td>'),tool+" actual ID not shown");
  }
  // A different cohort roster must never show out-of-cohort builds.
  sandbox.TEST_RUN={...run,tools:[run.tools.at(-1)]};
  vm.runInContext('state.run=TEST_RUN;drawProvenance();',sandbox);
  assert.equal((result.innerHTML.match(/<tr><th scope="row">/g)||[]).length,1);
  // Build-only SAVAGE context is shown without any measured outcome.
  sandbox.TEST_RUN={...run,tools:['savage-denovo'],roster:[{
    ...run.roster.find(item=>item.id==='savage-denovo'),cases:[]}]};
  vm.runInContext('state.run=TEST_RUN;drawProvenance();',sandbox);
  const build=result.innerHTML;
  assert(build.includes('build evidence'));
  assert(build.includes('no measured cases'));
  assert(build.includes(ids.builds['savage-denovo'].adapter_commit));
  assert(!build.includes('>score<'));
  // Measured Unicycler is never marked as build-only evidence.
  sandbox.TEST_RUN={...run,tools:['unicycler'],
    roster:run.roster.filter(item=>item.id==='unicycler')};
  vm.runInContext('state.run=TEST_RUN;drawProvenance();',sandbox);
  assert(!result.innerHTML.includes('build evidence'));
  assert(result.innerHTML.includes(ids.identities[
    '7eded2788631859bb0fbe6b6f84f3d28e12d0546e0b11dd5a019b72e1ec4c411'
  ].container_image_id));
}
console.log('COMPLETE_SINGLE_IMAGE_TABLE_OK');
"""
        process = subprocess.run(
            [node, "-e", code, str(SITE/"app.js"),
             str(SITE/"data/runs.json"),
             str(SITE/"data/container-image-ids.json")],
            capture_output=True, text=True, timeout=15)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertIn("COMPLETE_SINGLE_IMAGE_TABLE_OK", process.stdout)


if __name__ == "__main__":
    unittest.main()
