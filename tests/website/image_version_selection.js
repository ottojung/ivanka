"use strict";
const assert=require("node:assert/strict");
const V=require("../../site/bench/version_history.js");
const ranks=require("../../site/bench/rankings.js");
const image="1".repeat(64),next="2".repeat(64),old="3".repeat(64);
const run={id:"synthetic",cohort:"synthetic",hxb2_truth_verified:true,
  alignment_revision:"uncovered_whole_seed_max_v1",tools:["ivanka","spades"],
  sample_count:2,expected_sample_count:2,roster:[
    {id:"ivanka",name:"Ivanka",provenance:{image_sha256:image},cases:[]},
    {id:"spades",name:"SPAdes",provenance:{},cases:[]}],
  samples:["H001","H002"].map(alias=>({alias,score:{ivanka:8,spades:7},
    seconds:{ivanka:1,spades:2},diagnostics:{ivanka:{covered_alignment_score:9},
      spades:{covered_alignment_score:8,minimum_unmapped_to_covered_fraction:0.1}},failures:[]}))};
const c=(alias,variant=false)=>({cohort:"synthetic",canonical_alias:alias,
  outcome:"success",covered_score:10,uncovered_score:11,runtime_seconds:1,
  diagnostics:{covered_alignment_score:10},...(variant?{input_variant:"4".repeat(64)}:{})});
const versions={assemblers:[{id:"ivanka",previous_versions:[{image_sha256:old,
  source_commit:"b".repeat(40),cases:[{cohort:"synthetic",canonical_alias:"H001",
    outcome:"success",score:6,runtime_seconds:null}]}]}],image_versions:[
  {tool:"ivanka",identity:next,container_image_id:next,kind:"image",preferred:true,
    source_commit:"a".repeat(40),git_describe:"v1-12-gaaaaaaa",source_epoch:2,
    cases:[c("H001"),c("H002-4444444444444444",true)]}]};
const entries=V.catalog(versions,run), id="ivanka--"+next,previous="ivanka--"+old;
assert.deepEqual(V.defaults(entries,run),[id,"spades"]);
const combined=V.project(run,entries,["ivanka",id,"spades",previous]);
assert.equal(combined.tools.length,4);
assert.equal(combined.tool_labels[id],"Ivanka");
assert.equal(combined.samples.length,3);
assert.equal(combined.samples[1].score[id],undefined);
assert.equal(combined.samples[2].score.ivanka,undefined);
assert.equal(combined.samples[2].score.spades,undefined);
assert.equal(combined.samples[0].score[previous],null);
assert.equal(combined.samples[0].diagnostics[previous].covered_alignment_score,6);
assert.equal(ranks.pairs(combined,null,"covered_alignment_score","higher","ivanka",id)
  .filter(r=>!r.unavailable).length,1);
assert.equal(run.samples.length,2);
assert.equal(run.samples[0].score[id],undefined);
const removed=V.project(run,entries,[id]);
assert.equal(removed.samples[0].score.ivanka,undefined);
assert.equal(removed.tool_labels[id],"Ivanka");
assert.match(combined.tool_labels.ivanka,/^Ivanka-/);
assert.match(combined.tool_labels[previous],/^Ivanka-/);
assert.equal(V.project(run,entries,["ivanka"]).tool_labels.ivanka,combined.tool_labels.ivanka);
assert.equal(V.project(run,entries,[previous]).tool_labels[previous],combined.tool_labels[previous]);
assert.equal(combined.tool_labels.spades,"SPAdes");
// The latest actual image can be absent from this dataset; an older
// image is still historical, even when selected alone.
const newest="f".repeat(64);
const future={...versions,image_versions:[...versions.image_versions,{
  tool:"ivanka",identity:newest,container_image_id:newest,kind:"image",
  preferred:false,source_commit:"f".repeat(40),git_describe:"v2",source_epoch:3,
  cases:[{...c("R001"),cohort:"real"}]}]};
const futureEntries=V.catalog(future,run);
assert.equal(V.project(run,futureEntries,[id]).tool_labels[id],"Ivanka-v1-12-gaaaaaaa");
const overlay={...versions,image_versions:[...versions.image_versions,{
  tool:"ivanka",identity:"8".repeat(64),container_image_id:next,kind:"overlay",
  preferred:false,source_commit:"8".repeat(40),git_describe:"v3",source_epoch:4,
  cases:[c("H001")]}]};
const overlayEntries=V.catalog(overlay,run);
const overlayRun=V.project(run,overlayEntries,[id,"ivanka--"+"8".repeat(64)]);
assert.equal(overlayRun.tool_labels[id],"Ivanka");
assert.equal(overlayRun.tool_labels["ivanka--"+"8".repeat(64)],"Ivanka-v3");
assert.equal(removed.micall_fork_provenance.images[id].container_image_id,next);
const legacyEntries=V.catalog({...versions,image_versions:[]},run);
assert.equal(V.project(run,legacyEntries,["ivanka",previous]).tool_labels.ivanka,"Ivanka");
assert.match(V.project(run,legacyEntries,[previous]).tool_labels[previous],/^Ivanka-/);
const builds=V.render(entries,[id],run,{identities:{
  [image]:{status:"verified",container_image_id:"d".repeat(64)},
  [old]:{status:"verified",container_image_id:"e".repeat(64)}
}});
assert.equal((builds.match(/<table\b/g)||[]).length,1);
assert.ok(builds.includes("<h3>Assembler builds</h3>"));
assert.ok(!builds.includes("Assembler image versions"));
assert.ok(!builds.includes("successful")&&!builds.includes("completed"));
assert.equal((builds.match(/type="checkbox"/g)||[]).length,entries.length);
assert.match(builds,new RegExp('data-version="'+id+'"[^>]* checked>'));
assert.doesNotMatch(builds,new RegExp('data-version="'+previous+'"[^>]* checked>'));
assert.equal((builds.match(/<th scope="row">Ivanka<\/th>/g)||[]).length,3);
assert.ok(!builds.includes('<th scope="row">Ivanka-'));
assert.equal(combined.tool_labels[id],"Ivanka");
assert.ok(builds.includes("d".repeat(64)));
assert.ok(builds.includes("e".repeat(64)));
assert.ok(builds.includes(next));
const empty=V.render(entries,[],run);
assert.ok(!empty.includes(" checked>"));
assert.equal((empty.match(/type="checkbox"/g)||[]).length,entries.length);
console.log("IMAGE_VERSION_SELECTION_TESTS_OK");
