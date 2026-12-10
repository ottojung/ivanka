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
const sharedOverlay=JSON.parse(JSON.stringify(overlay));
sharedOverlay.image_versions.at(-1).cases.push({...c("H002"),source_commit:"b".repeat(40)});
sharedOverlay.image_versions.at(-1).other_attempts=[{...c("H001"),source_commit:"c".repeat(40)}];
const sharedEntries=V.catalog(sharedOverlay,run);
const sharedId="ivanka--"+"8".repeat(64);
assert.equal(sharedEntries.filter(v=>v.id===sharedId).length,1);
const sharedBuilds=V.render(sharedEntries,[sharedId],run);
assert.ok(sharedBuilds.includes("Other measured sources"));
assert.ok(sharedBuilds.includes("https://github.com/ottojung/ivanka/tree/"+"b".repeat(40)));
assert.ok(sharedBuilds.includes("https://github.com/ottojung/ivanka/tree/"+"c".repeat(40)));
assert.equal(V.project(run,sharedEntries,[sharedId]).roster[0].cases[1].source_commit,"b".repeat(40));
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

// Reprojection must replace both alignment axes and invalidate old proofs,
// never retain a MAX fallback on a related mixture with missing evidence.
const mixed=JSON.parse(JSON.stringify(run));
mixed.samples[0].family="equal_strains";
mixed.samples[1].family="single";
mixed.samples[0].unmapped_to_covered_evidence={
  ivanka:{image_sha256:image,conseq_sha256:"a".repeat(64)},
  spades:{image_sha256:old,conseq_sha256:"b".repeat(64)}};
mixed.dominance_matrix={tools:mixed.tools,metrics:{alignment:{stale:true},
  "diagnostic:covered_alignment_score:higher":{stale:true},runtime:{}}};
const mx={revision:"hxb2_count_mixture_jaccard_v1",base:{
  ["H001:ivanka:"+image+":"+"a".repeat(64)]:{
    alias:"H001",tool:"ivanka",image_sha256:image,covered_sha256:"a".repeat(64),
    covered:{score:123},uncovered:{score:456}}},versions:{}};
const mr=V.project(mixed,V.catalog(versions,mixed),["ivanka","spades"],mx);
assert.equal(mr.samples[0].score.ivanka,456);
assert.equal(mr.samples[0].diagnostics.ivanka.covered_alignment_score,123);
assert.equal(mr.samples[0].score.spades,null);
assert.equal(mr.samples[0].diagnostics.spades.covered_alignment_score,undefined);
assert.equal(mr.samples[1].score.ivanka,8);
assert.equal(mr.dominance_matrix.metrics.alignment,undefined);
assert.equal(mr.dominance_matrix.metrics["diagnostic:covered_alignment_score:higher"],undefined);
assert.ok(Math.abs(mr.samples[0].diagnostics.ivanka.weighted_covered_alignment_score-0.9)<1e-12);
// The projected weighted value must remain the binding Q=(1-UM)*C/M with
// the comparison roster's shared scale, never an inverse-square score.
const wi=mr.samples[0].diagnostics.ivanka;
const wscale=Math.max(100,...Object.values(mr.samples[0].diagnostics)
  .map(d=>d.covered_alignment_score).filter(Number.isFinite));
assert.ok(Math.abs(wi.weighted_covered_alignment_score
  -(1-wi.minimum_unmapped_to_covered_fraction)*wi.covered_alignment_score/wscale)<1e-12);
// A genuine zero shared minimum is valid and keeps full weight.
const zero=JSON.parse(JSON.stringify(run));
for(const row of zero.samples)for(const t of zero.tools){
  row.diagnostics[t].minimum_unmapped_to_covered_fraction=0;
  row.diagnostics[t].weighted_covered_alignment_score=row.diagnostics[t].covered_alignment_score/100;
}
const zp=ranks.pairs(zero,null,"weighted_covered_alignment_score","higher","ivanka","spades");
assert.equal(zp[0].failed,false);
assert.ok(Math.abs(zp[0].delta-0.01)<1e-12);
assert.equal(mixed.samples[0].score.ivanka,8);
const nr=V.project(mixed,V.catalog(versions,mixed),[id],mx);
assert.equal(nr.samples[0].score[id],null);
console.log("MIXTURE_PROJECTION_TESTS_OK");

// An exact backend certificate is reusable only for the same difference
// multiset, including ties. Arbitrary version selection must not reuse an
// incompatible weighted scale or a stale MAX proof.
global.BenchRanks=ranks;
const S=require("../../site/bench/subjects.js");
assert.deepEqual(S.exactMomentSigns([0.1,0.2,-0.3]),[0,-1]);
const proof={gains:1,losses:0,ties:1,psi0:0.5,psi1:0.5,psi2:0.5,
  positive_all_nonnegative:true,certificate:"exact_nonnegative_tail_counts"};
const cr={...run,dynamic_versions:true,canonical_alignment_certificates:{alignment:{
  ivanka:{spades:[{vector:[[0,1],[1,1]],status:"dominates",proof}]}}}};
cr.samples=JSON.parse(JSON.stringify(run.samples));
cr.samples[1].score.spades=8;
let ce=S.criterion({expected_samples:2,metrics:{}},"ivanka","spades","alignment","higher",null,cr);
assert.deepEqual(ce.subset.proof,proof);
cr.samples[1].score.spades=9;
ce=S.criterion({expected_samples:2,metrics:{}},"ivanka","spades","alignment","higher",null,cr);
assert.notDeepEqual(ce.subset.proof,proof);
assert.equal(ce.subset.status,"does-not-dominate");
assert.equal(mr.tool_progress.spades.finished,2); // execution != score availability
console.log("EXACT_CERTIFICATE_BINDING_TESTS_OK");

const rawRun=JSON.parse(JSON.stringify(mixed));
rawRun.samples[0].family="hcv_hiv_15pct";
const rawRegistry={revision:"hybrid_raw_multitruth_final_v1",base:{
  ["H001:ivanka:"+image+":"+"a".repeat(64)]:{
    alias:"H001",tool:"ivanka",image_sha256:image,covered_sha256:"a".repeat(64),score:9123}},versions:{}};
const hybrid=V.project(rawRun,V.catalog(versions,rawRun),["ivanka","spades"],rawRegistry);
assert.equal(hybrid.samples[0].score.ivanka,9123);
assert.equal(hybrid.samples[0].diagnostics.ivanka.covered_alignment_score,9123);
assert.equal(hybrid.samples[0].score.spades,null);
assert.equal(hybrid.samples[0].diagnostics.spades.covered_alignment_score,undefined);
assert.equal(hybrid.samples[1].score.ivanka,rawRun.samples[1].score.ivanka);
assert.equal(hybrid.samples[0].alignment_basis,"raw_assembly");
console.log("RAW_MAINLINE_PROJECTION_TESTS_OK");

// The raw-only metric must never inherit a final consensus measurement.
const rawKey="raw_alignment_score";
assert.equal(hybrid.samples[0].diagnostics.ivanka[rawKey],9123);
assert.equal(hybrid.samples[0].diagnostics.spades[rawKey],undefined);
assert.equal(hybrid.samples[1].diagnostics.ivanka[rawKey],undefined);
assert.deepEqual(ranks.measurements(hybrid,null,rawKey,"ivanka"),
  [{id:"H001",value:9123,weight:1}]);
assert.equal(ranks.definition(rawKey,{},hybrid).direction,"higher");
assert.equal(ranks.definition(rawKey,{},run),null);
assert.ok(ranks.metricKeys({},hybrid).includes(rawKey));
assert.ok(!ranks.metricKeys({},run).includes(rawKey));
assert.equal(ranks.pairs(hybrid,null,rawKey,"higher","ivanka","spades")[0].delta,null);
const rawVersion={...versions,image_versions:[{...versions.image_versions[0],
  cases:[{...c("H001"),input_sha256:"input",evidence_sha256:"ev"}]}]};
const rawVersionRegistry={...rawRegistry,versions:{ev:{
  identity:next,tool:"ivanka",input_sha256:"input",alias:"H001",score:9876}}};
const selectedRaw=V.project(rawRun,V.catalog(rawVersion,rawRun),
  ["ivanka",id],rawVersionRegistry);
assert.equal(selectedRaw.samples[0].diagnostics[id][rawKey],9876);
assert.equal(ranks.pairs(selectedRaw,null,rawKey,"higher",id,"ivanka")[0].delta,753);
const mismatched=V.project(rawRun,V.catalog(rawVersion,rawRun),[id],
  {...rawVersionRegistry,versions:{ev:{...rawVersionRegistry.versions.ev,input_sha256:"different"}}});
assert.equal(mismatched.samples[0].diagnostics[id][rawKey],undefined);
const views=require("../../site/bench/compare_views.js");
assert.ok(views.sampleTable(selectedRaw,null,"H001",id,"ivanka").includes("Raw alignment (combined contigs)"));
console.log("RAW_STANDALONE_METRIC_TESTS_OK");

// Single-truth and physical raw values are a separate diagnostic; never
// alter either final-consensus axis or infer a raw value from it.
const allRun=JSON.parse(JSON.stringify(rawRun));
allRun.samples[1].unmapped_to_covered_evidence={ivanka:{
  image_sha256:image,conseq_sha256:"c".repeat(64),input_sha256:"single-input"}};
const extendedRaw={...rawRegistry,base:{...rawRegistry.base,
  ["H002:ivanka:"+image+":"+"c".repeat(64)]:{
    alias:"H002",tool:"ivanka",image_sha256:image,covered_sha256:"c".repeat(64),
    input_sha256:"single-input",score:7654},
  ["R001:ivanka:"+image+":"+"d".repeat(64)]:{
    alias:"R001",tool:"ivanka",image_sha256:image,covered_sha256:"d".repeat(64),
    input_sha256:"physical-input",score:4321}}};
const singleRaw=V.project(allRun,V.catalog(versions,allRun),["ivanka","spades"],extendedRaw);
assert.equal(singleRaw.samples[1].diagnostics.ivanka[rawKey],7654);
assert.equal(singleRaw.samples[1].score.ivanka,8);
assert.equal(singleRaw.samples[1].diagnostics.ivanka.covered_alignment_score,9);
const physical={...run,id:"physical",cohort:"real",samples:[{
  ...run.samples[0],alias:"R001",family:"physical",unmapped_to_covered_evidence:{
    ivanka:{image_sha256:image,conseq_sha256:"d".repeat(64),input_sha256:"physical-input"}}}]};
const physicalRaw=V.project(physical,V.catalog(versions,physical),["ivanka","spades"],extendedRaw);
assert.equal(physicalRaw.samples[0].diagnostics.ivanka[rawKey],4321);
assert.equal(physicalRaw.samples[0].score.ivanka,8);
assert.equal(physicalRaw.samples[0].diagnostics.ivanka.covered_alignment_score,9);
assert.ok(ranks.metricKeys({},physicalRaw).includes(rawKey));
assert.equal(physicalRaw.alignment_revision,"uncovered_whole_seed_max_v1");
const both={...run,id:"combined",cohort:"combined",samples:[
  {...physical.samples[0],alias:"R-R001"},{...allRun.samples[0],alias:"S-H001"},
  {...allRun.samples[1],alias:"S-H002"}]};
const bothRaw=V.project(both,V.catalog(versions,both),["ivanka","spades"],extendedRaw);
assert.equal(bothRaw.samples[0].diagnostics.ivanka[rawKey],4321);
assert.equal(bothRaw.samples[1].diagnostics.ivanka[rawKey],9123);
assert.equal(bothRaw.samples[2].diagnostics.ivanka[rawKey],7654);
assert.equal(bothRaw.samples[0].score.ivanka,8);
assert.equal(bothRaw.samples[1].score.ivanka,9123);
assert.equal(bothRaw.samples[2].score.ivanka,8);
console.log("ALL_COHORT_RAW_METRIC_TESTS_OK");
