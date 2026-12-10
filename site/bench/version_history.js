"use strict";
/* Each selectable entry has one immutable image (or an explicitly identified
   development overlay). Projection never fills holes from another version. */
const BenchVersionHistory = (() => {
  const esc = value => String(value ?? "").replace(/[&<>"']/g, c =>
    ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const finite = value => typeof value==="number" && Number.isFinite(value);
  const copy = value => JSON.parse(JSON.stringify(value));
  const belongs = (c, run) => run.cohort==="combined" || c.cohort===run.cohort;
  const alias = (c, run) => (run.cohort==="combined" ?
    (c.cohort==="real"?"R-":"S-") : "") + c.canonical_alias;
  const names = {ivanka:"Ivanka",iva:"IVA",abyss:"ABySS",spades:"SPAdes",
    megahit:"MEGAHIT",velvet:"Velvet",haploflow:"Haploflow"};
  const versionId = (tool, identity) => tool+"--"+identity;
  function label(entry) {
    return entry.name+"-"+(entry.describe||entry.source_commit?.slice(0,12)||
      entry.identity?.slice(0,12)||"unrecorded");
  }
  function catalog(evidence, run, identities={}) {
    const result=[];
    const roster=new Map((run.roster||[]).map(x=>[x.id,x]));
    const items=new Map((evidence?.assemblers||[]).map(x=>[x.id,x]));
    const known=new Set();
    function push(entry) {
      if(known.has(entry.id))return;
      known.add(entry.id);result.push(entry);
    }
    for(const tool of run.tools||[]) {
      const item=items.get(tool)||{}, row=roster.get(tool)||{};
      const p={...row.provenance,...run.micall_fork_provenance?.images?.[tool]};
      const receipt=p.image_sha256||run.images?.[tool]||item.image_sha256;
      const name=names[tool]||run.tool_labels?.[tool]||run.tool_names?.[tool]||item.name||row.name||tool;
      const source=p.source_commit||item.source_commit||p.adapter_commit;
      const actual=identities[receipt]?.container_image_id;
      push({id:tool,tool,name,identity:receipt,base:true,source_commit:source,
        describe:item.git_describe,provenance:p,actual,cases:[]});
      if(run.archive)continue;
      for(const v of item.previous_versions||[]) {
        const cases=(v.cases||[]).filter(c=>belongs(c,run));
        const pilots=(v.pilot_only_cases||[]).map(p=>p.case).filter(c=>belongs(c,run));
        if(!cases.length&&!pilots.length)continue;
        push({id:versionId(tool,v.image_sha256),tool,name,identity:v.image_sha256,
          actual:identities[v.image_sha256]?.container_image_id,
          source_commit:v.source_commit,describe:v.git_describe,
          provenance:v,cases,pilots,legacy:true});
      }
    }
    if(!run.archive)for(const v of evidence?.image_versions||[]) {
      if(!run.tools.includes(v.tool))continue;
      const cases=v.cases.filter(c=>belongs(c,run));
      if(!cases.length)continue;
      const existing=result.find(e=>e.tool===v.tool&&!e.overlay&&
        (e.identity===v.identity||e.actual===v.container_image_id));
      if(existing&&v.kind==="image"){
        // Exact same frozen image: append only distinct changed-input rows,
        // not new copies of canonical observations already on the site.
        const added=cases.filter(c=>c.input_variant&&!existing.cases.some(x=>
          x.cohort===c.cohort&&x.canonical_alias===c.canonical_alias));
        existing.cases.push(...added);
        continue;
      }
      push({id:versionId(v.tool,v.identity),tool:v.tool,
        name:names[v.tool]||items.get(v.tool)?.name||v.tool,
        identity:v.identity,actual:v.container_image_id,source_commit:v.source_commit,
        describe:v.git_describe,source_epoch:v.source_epoch||0,provenance:v,cases,preferred:v.preferred===true,
        overlay:v.kind==="overlay",attempts:(v.other_attempts||[]).filter(c=>belongs(c,run))});
    }
    // Naming describes the image, not the current selection or dataset.
    // Use all published image versions, including those with no measurements
    // for this cohort. Overlays are experiments, not new container images.
    for(const tool of run.tools||[]){
      const item=items.get(tool)||{};
      const newest=(evidence?.image_versions||[]).filter(v=>
        v.tool===tool&&v.kind==="image"&&v.cases?.length&&
        (v.source_epoch>0||v.preferred===true))
        .sort((a,b)=>(b.source_epoch||0)-(a.source_epoch||0)||
          Number(b.preferred===true)-Number(a.preferred===true)||
          b.identity.localeCompare(a.identity))[0];
      const base=result.find(v=>v.tool===tool&&v.base);
      const receipt=newest?.identity||item.image_sha256||base?.identity;
      const actual=newest?.container_image_id||identities[receipt]?.container_image_id;
      const current=result.find(v=>v.tool===tool&&!v.overlay&&
        (receipt&&v.identity===receipt||actual&&v.actual===actual));
      if(current)current.current=true;
      else if(!receipt&&base)base.current=true;
    }
    return result;
  }
  function defaults(entries,run) {
    const selected=new Set(), cohorts=run.cohort==="combined"?["real","synthetic"]:[run.cohort];
    for(const base of entries.filter(v=>v.base))for(const cohort of cohorts){
      const newest=entries.filter(v=>v.tool===base.tool&&v.preferred&&!v.overlay&&
        v.cases.some(c=>c.cohort===cohort&&c.outcome==="success"))
        .sort((a,b)=>b.source_epoch-a.source_epoch||b.id.localeCompare(a.id))[0];
      selected.add(newest?.id||base.id);
    }
    return [...selected];
  }
  const MIXTURE_REVISION="hxb2_count_mixture_jaccard_v1";
  const RAW_REVISION="hybrid_raw_multitruth_final_v1";
  const rawFamilies=new Set(["equal_strains","minority_30pct","complex_mixture","hcv_hiv_15pct","hcv_hiv_30pct","hcv_v3_15pct","hcv_v3_30pct"]);
  const related=new Set(["equal_strains","minority_30pct","complex_mixture"]);
  const mixtureEnabled=(run,mixtures)=>!run.archive&&
    run.cohort!=="real"&&[MIXTURE_REVISION,RAW_REVISION].includes(mixtures?.revision);
  function baseMixture(row,tool,mixtures){
    const ev=row.unmapped_to_covered_evidence?.[tool]||row.measurement_evidence?.[tool];
    const image=ev?.image_sha256, output=ev?.conseq_sha256||ev?.output_sha256;
    if(!image||!output)return null;
    const alias=row.alias.replace(/^[RS]-/,"");
    const entry=mixtures.base?.[[alias,tool,image,output].join(":")];
    return entry?.alias===alias&&entry?.tool===tool&&entry?.image_sha256===image&&
      entry?.covered_sha256===output&&
      (typeof ev.input_sha256!=="string"||entry?.input_sha256===ev.input_sha256)?entry:null;
  }
  function setRaw(row,tool,value){
    row.diagnostics??={};
    const ds=row.diagnostics[tool]??={};
    if(finite(value?.score))ds.raw_alignment_score=value.score;
    else delete ds.raw_alignment_score;
  }
  function versionMeasurement(v,c,mixtures){
    let value=mixtures.versions?.[c.evidence_sha256];
    if(value&&(![v.identity,v.actual].includes(value.identity)||value.tool!==v.tool||
        value.input_sha256!==c.input_sha256||value.alias!==c.canonical_alias))value=null;
    if(v.legacy&&c.output_sha256){
      value=mixtures.base?.[[c.canonical_alias,v.tool,v.identity,c.output_sha256].join(":")];
      if(value&&(value.alias!==c.canonical_alias||value.tool!==v.tool||
          value.image_sha256!==v.identity||value.covered_sha256!==c.output_sha256))value=null;
    }
    return value;
  }
  function setMixture(row,tool,value,rawMode=false){
    row.score??={};row.diagnostics??={};
    const ds=row.diagnostics[tool]??={};
    const u=rawMode?value?.score:value?.uncovered?.score;
    const c=rawMode?value?.score:value?.covered?.score;
    if(rawMode){
      // A single raw value feeds both hybrid comparison axes. Preserve
      // original final scores explicitly as diagnostics, not alternatives.
      if(finite(row.score[tool]))ds.historical_final_uncovered_alignment_score=row.score[tool];
      if(finite(ds.covered_alignment_score))ds.historical_final_covered_alignment_score=ds.covered_alignment_score;
      row.alignment_basis="raw_assembly";
      // Independent display metric, never a final-consensus fallback.
      setRaw(row,tool,value);
    }
    row.score[tool]=finite(u)?u:null;
    if(finite(c))ds.covered_alignment_score=c;
    else delete ds.covered_alignment_score;
    // Per-haplotype MAX recovery is not a claim about unphased mixtures.
    if(row.truth_recovery)delete row.truth_recovery[tool];
    if(row.covered_truth_recovery)delete row.covered_truth_recovery[tool];
    row.mixture_alignment_status??={};
    row.mixture_alignment_status[tool]=value?"measured":"unavailable";
  }
  function project(base, entries, selected, mixtures=null) {
    const active=entries.filter(v=>selected.includes(v.id));
    const run=copy(base), ids=active.map(v=>v.id);
    const originals=new Set(base.tools);
    const executed=new Map((base.samples||[]).map(row=>[row.alias,new Set(base.tools.filter(t=>
      row.failures?.includes(t)||finite(row.score?.[t])||finite(row.seconds?.[t])||
      finite(row.diagnostics?.[t]?.covered_alignment_score)))]));
    const mixed=mixtureEnabled(base,mixtures);
    const rawMode=mixtures?.revision===RAW_REVISION&&!base.archive;
    const families=rawMode?rawFamilies:related;
    const canonical=mixed?mixtures.canonical?.views?.[base.id]:null;
    // Recalculate every affected original arm before selecting versions.
    // This also supplies a coherent sample scale for weighted scores.
    if(mixed||rawMode){
      base=copy(base);
      for(const row of base.samples||[]){
        for(const tool of base.tools)if(!row.failures?.includes(tool)){
          const value=baseMixture(row,tool,mixtures);
          if(rawMode)setRaw(row,tool,value);
          if(mixed&&families.has(row.family))setMixture(row,tool,value,rawMode);
        }
        if(mixed&&families.has(row.family))delete row.floor_ok;
      }
      run.samples=copy(base.samples);
      if(mixed)run.alignment_revision=mixtures.revision;
      if(rawMode)run.raw_alignment_revision=mixtures.revision;
    }
    run.tools=ids;
    run.tool_labels={...run.tool_labels};
    const labels=new Map(), names=new Map();
    // Compute from the complete catalog, so toggling a version cannot rename
    // any remaining entry. Only the current actual image gets a plain name.
    for(const v of entries){
      const name=v.current?v.name:label(v);
      names.set(v.id,name);
      labels.set(name,(labels.get(name)||0)+1);
    }
    for(const v of active){
      const name=names.get(v.id);
      run.tool_labels[v.id]=!v.current&&labels.get(name)>1?
        name+"-"+(v.identity||v.id).slice(0,12):name;
    }
    run.roster=active.map(v=>v.base?
      (base.roster||[]).find(x=>x.id===v.id)||{id:v.id,name:v.name,provenance:{},cases:[]}:
      {id:v.id,name:v.name,status:"measured",cases:v.cases,
        provenance:{source_commit:v.source_commit,source_url:v.provenance.source_url||
            (v.tool==="ivanka"&&v.source_commit?"https://github.com/ottojung/ivanka/tree/"+v.source_commit:null),
          source_branch:v.provenance.source_branch,image_sha256:v.identity}});
    const inventory=run.micall_fork_provenance?.images||{};
    run.micall_fork_provenance={...run.micall_fork_provenance,images:{...inventory}};
    for(const v of active)if(!v.base)run.micall_fork_provenance.images[v.id]={
      source_commit:v.source_commit,source_url:v.provenance.source_url||
            (v.tool==="ivanka"&&v.source_commit?"https://github.com/ottojung/ivanka/tree/"+v.source_commit:null),
      source_branch:v.provenance.source_branch,image_sha256:v.identity,
      container_image_id:v.actual,overlay:v.overlay,artifact_sha256:v.provenance.artifact_sha256};
    run.samples??=[];
    const rows=new Map(run.samples.map(s=>[s.alias,s]));
    for(const v of active)for(const c of v.cases){
      const key=alias(c,run);
      if(!rows.has(key)){
        // A changed input has its own public alias. No base arm is copied.
        if(!c.input_variant)continue;
        const row={alias:key,family:c.family,score:{},seconds:{},diagnostics:{},
          exact_profiles:{},failures:[],outcome:"pending"};
        rows.set(key,row);run.samples.push(row);
      }
      const row=rows.get(key);
      if(!executed.has(key))executed.set(key,new Set());
      executed.get(key).add(v.id);
      row.score??={};row.seconds??={};row.diagnostics??={};row.exact_profiles??={};row.failures??=[];
      const failed=c.outcome==="failure";
      const ds={...c.diagnostics};
      const historical=v.legacy&&c.covered_score===undefined;
      if(!failed&&historical&&finite(c.score))ds.covered_alignment_score=c.score;
      // Old PX archive score is covered, not the current uncovered metric.
      row.score[v.id]=failed?null:(historical?
        (["uncovered_whole_seed_max_v1",MIXTURE_REVISION,RAW_REVISION].includes(run.alignment_revision)?null:c.score):c.uncovered_score);
      row.seconds[v.id]=failed?null:c.runtime_seconds;
      row.diagnostics[v.id]=failed?{}:ds;
      if(!failed&&c.exact_profile)row.exact_profiles[v.id]=c.exact_profile;
      if(failed)row.failures.push(v.id);
      if(!failed&&(rawMode||mixed&&families.has(row.family||c.family))){
        const value=versionMeasurement(v,c,mixtures);
        if(rawMode)setRaw(row,v.id,value);
        if(mixed&&families.has(row.family||c.family))setMixture(row,v.id,value,rawMode);
      }
    }
    const extra=mixed||active.some(v=>!v.base||v.cases.length);
    for(const row of run.samples){
      const derived=canonical?.rows?.[row.alias];
      if(canonical){
        if(!derived)throw new Error("Missing canonical alignment row");
        for(const tool of ids){
          if(row.failures?.includes(tool))continue;
          const values=derived.values[tool];
          row.score??={};row.diagnostics??={};
          row.score[tool]=finite(values?.[0])?values[0]:null;
          const d=row.diagnostics[tool]??={};
          if(finite(values?.[1]))d.covered_alignment_score=values[1];
          else delete d.covered_alignment_score;
        }
      }
      for(const key of ["score","seconds","diagnostics","exact_profiles","measurement_evidence",
        "recovery","truth_recovery","covered_truth_recovery"]){
        if(row[key])for(const tool of Object.keys(row[key]))if(!ids.includes(tool))delete row[key][tool];
      }
      row.failures=(row.failures||[]).filter(t=>ids.includes(t));
      row.execution_observed=ids.filter(t=>executed.get(row.alias)?.has(t));
      if(row.mixture_alignment_status)for(const t of Object.keys(row.mixture_alignment_status))
        if(!ids.includes(t))delete row.mixture_alignment_status[t];
        else if(!row.execution_observed.includes(t))row.mixture_alignment_status[t]="pending";
      row.outcome=row.failures.length?"failure":row.execution_observed.length?"success":"pending";
      if(extra){
        // One shared weight only when the canonical original rivals have an
        // attested minimum. Recompute scale across the selected versions.
        const baseRow=base.samples.find(s=>s.alias===row.alias);
        const minimum=derived?derived.minimum:baseRow&&Object.values(baseRow.diagnostics||{})
          .find(d=>finite(d.minimum_unmapped_to_covered_fraction))?.minimum_unmapped_to_covered_fraction;
        const scale=Math.max(100,derived?.base_scale||100,...Object.values(baseRow?.diagnostics||{})
          .map(d=>d.covered_alignment_score).filter(finite),
          ...ids.map(t=>row.diagnostics?.[t]?.covered_alignment_score).filter(finite));
        row.version_scale=scale;
        for(const tool of ids){
          const d=row.diagnostics?.[tool];if(!d)continue;
          delete d.weighted_covered_alignment_score;
          if(finite(minimum)&&finite(d.covered_alignment_score)){
            d.minimum_unmapped_to_covered_fraction=minimum;
            d.weighted_covered_alignment_score=(1-minimum)*(d.covered_alignment_score/scale);
          }
        }
      }
    }
    if(!extra){
      if(run.tool_progress)run.tool_progress=Object.fromEntries(Object.entries(run.tool_progress)
        .filter(([id])=>ids.includes(id)));
      if(run.dominance_matrix)run.dominance_matrix.tools=ids;
      return run;
    }
    run.sample_count=run.samples.length;
    run.expected_sample_count=run.samples.length;
    run.tool_progress=Object.fromEntries(active.map(v=>[v.id,{
      expected:run.samples.length,
      finished:run.samples.filter(r=>r.execution_observed?.includes(v.id)).length,
      failed:run.samples.filter(r=>r.failures.includes(v.id)).length}]));
    if(extra){
      // Preserve immutable precomputed proofs only for unchanged comparisons
      // with unchanged rows; dynamic comparisons use actual paired values.
      const sameRows=base.samples.length===run.samples.length;
      const metrics={};
      if(sameRows)for(const [key,matrix] of Object.entries(base.dominance_matrix?.metrics||{})){
        if(key.includes("weighted_covered_alignment_score")||
           (mixed&&(key==="alignment"||key.includes("covered_alignment_score"))))continue;
        metrics[key]=Object.fromEntries(Object.entries(matrix).filter(([a])=>originals.has(a)&&ids.includes(a))
          .map(([a,others])=>[a,Object.fromEntries(Object.entries(others).filter(([b])=>originals.has(b)&&ids.includes(b)))]));
      }
      run.dominance_matrix={expected_samples:run.samples.length,tools:ids,metrics};
      run.dynamic_versions=true;
      if(canonical)run.canonical_alignment_certificates=canonical.metrics;
    }
    return run;
  }
  function render(entries, selected, base={}, imageIds={}) {
    if(!entries.length)return '<p class="hint">Assembler build details unavailable.</p>';
    const inventory=base.micall_fork_provenance?.images||{};
    const roster=new Map((base.roster||[]).map(item=>[item.id,item]));
    const identities=imageIds?.identities||{}, builds=imageIds?.builds||{};
    const resolveId=receipt=>identities[receipt]?.status==="verified"?
      identities[receipt].container_image_id:null;
    // Keep all builds visible, including unchecked entries. Group versions
    // under the same assembler without changing comparison membership.
    const ordered=(base.tools||[...new Set(entries.map(v=>v.tool))])
      .flatMap(tool=>entries.filter(v=>v.tool===tool));
    return '<section class="dedicated-builds"><h3>Assembler builds</h3>'+
      '<div class="table-scroll provenance-scroll"><table class="dedicated-table"><thead><tr>'+
      '<th scope="col">Include</th><th scope="col">Assembler</th><th scope="col">Branch</th>'+
      '<th scope="col">Commit</th><th scope="col">Container image ID</th></tr></thead><tbody>'+
      ordered.map(v=>{
        const name=v.name;
        const p=v.provenance||{};
        const commit=v.source_commit||p.source_commit||p.adapter_commit;
        const link=p.source_url||(commit&&/^[a-f0-9]{40}$/.test(commit)?
          "https://github.com/ottojung/"+(v.tool==="ivanka"&&!v.base&&!v.legacy?
            "ivanka":"MiCall")+"/tree/"+commit:null);
        const alternate=v.overlay?[...new Set([...(p.cases||[]),...(p.other_attempts||[])]
          .map(c=>c.source_commit).filter(c=>c&&c!==commit))].sort():[];
        const alternateLinks=alternate.length?'<br><small>Other measured sources: '+
          alternate.map(c=>v.tool==="ivanka"?'<a target="_blank" rel="noopener noreferrer" href="https://github.com/ottojung/ivanka/tree/'+
            esc(c)+'">'+esc(c)+'</a>':esc(c)).join('<br>')+'</small>':"";
        const branch=p.source_branch||(v.base&&inventory[v.tool]?
          "Common source commit (not dedicated)":"—");
        const build=v.base?builds[v.tool]:null;
        const measured=(roster.get(v.tool)?.cases||[]).length>0;
        // Build-only provenance is only a fallback for the base entry.
        const buildReceipt=build?.status==="build-only"&&!measured&&
          resolveId(build.image_sha256)===build.container_image_id?
          build.image_sha256:null;
        const receipt=v.identity||buildReceipt;
        const imageId=(v.base||v.legacy?resolveId(receipt):v.actual)||"Not recorded";
        const buildOnly=buildReceipt&&receipt===buildReceipt?
          ' <span class="build-only-note">build evidence</span>':"";
        const overlay=v.overlay?' <span class="build-only-note">Development overlay</span>':"";
        const tip=receipt?' title="Receipt identity (SHA256): '+esc(receipt)+'"':"";
        return '<tr><td class="build-selection"><input type="checkbox" data-version="'+
          esc(v.id)+'" aria-label="Include '+esc(label(v))+' in comparison"'+
          (selected.includes(v.id)?' checked':'')+'></td><th scope="row">'+esc(name)+
          buildOnly+overlay+'</th><td>'+esc(branch)+'</td><td>'+
          (commit?(link?'<a target="_blank" rel="noopener noreferrer" href="'+esc(link)+
            '">'+esc(commit)+'</a>':esc(commit)):"—")+alternateLinks+'</td><td class="code-hash"'+tip+'>'+
          esc(imageId)+(v.overlay?'<br><small>Mounted binary: '+esc(p.artifact_sha256)+'</small>':"")+
          '</td></tr>';
      }).join("")+'</tbody></table></div></section>';
  }
  return {catalog,defaults,project,render};
})();
if(typeof module!=="undefined")module.exports=BenchVersionHistory;
