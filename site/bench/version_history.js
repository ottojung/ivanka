"use strict";
/* Each selectable entry has one immutable image (or an explicitly identified
   development overlay). Projection never fills holes from another version. */
const BenchVersionHistory = (() => {
  const esc = value => String(value ?? "").replace(/[&<>"']/g, c =>
    ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const finite = value => typeof value==="number" && Number.isFinite(value);
  const number = value => finite(value) ? value.toLocaleString("en", {
    maximumFractionDigits:6}) : "N/A";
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
  function project(base, entries, selected) {
    const active=entries.filter(v=>selected.includes(v.id));
    const run=copy(base), ids=active.map(v=>v.id);
    const originals=new Set(base.tools);
    run.tools=ids;
    run.tool_labels={...run.tool_labels};
    const counts=new Map();
    for(const v of active)counts.set(v.tool,(counts.get(v.tool)||0)+1);
    const labels=new Map();
    for(const v of active){
      const name=counts.get(v.tool)>1?label(v):v.name;
      labels.set(name,(labels.get(name)||0)+1);
      run.tool_labels[v.id]=name;
    }
    for(const v of active)if(labels.get(run.tool_labels[v.id])>1)
      run.tool_labels[v.id]+="-"+(v.identity||v.id).slice(0,12);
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
      row.score??={};row.seconds??={};row.diagnostics??={};row.exact_profiles??={};row.failures??=[];
      const failed=c.outcome==="failure";
      const ds={...c.diagnostics};
      const historical=v.legacy&&c.covered_score===undefined;
      if(!failed&&historical&&finite(c.score))ds.covered_alignment_score=c.score;
      // Old PX archive score is covered, not the current uncovered metric.
      row.score[v.id]=failed?null:(historical?
        (run.alignment_revision==="uncovered_whole_seed_max_v1"?null:c.score):c.uncovered_score);
      row.seconds[v.id]=failed?null:c.runtime_seconds;
      row.diagnostics[v.id]=failed?{}:ds;
      if(!failed&&c.exact_profile)row.exact_profiles[v.id]=c.exact_profile;
      if(failed)row.failures.push(v.id);
    }
    const extra=active.some(v=>!v.base||v.cases.length);
    for(const row of run.samples){
      for(const key of ["score","seconds","diagnostics","exact_profiles","measurement_evidence",
        "recovery","truth_recovery","covered_truth_recovery"]){
        if(row[key])for(const tool of Object.keys(row[key]))if(!ids.includes(tool))delete row[key][tool];
      }
      row.failures=(row.failures||[]).filter(t=>ids.includes(t));
      row.outcome=row.failures.length?"failure":ids.some(t=>finite(row.score?.[t])||
        finite(row.diagnostics?.[t]?.covered_alignment_score))?"success":"pending";
      if(extra){
        // One shared weight only when the canonical original rivals have an
        // attested minimum. Recompute scale across the selected versions.
        const baseRow=base.samples.find(s=>s.alias===row.alias);
        const minimum=baseRow&&Object.values(baseRow.diagnostics||{})
          .find(d=>finite(d.minimum_unmapped_to_covered_fraction))?.minimum_unmapped_to_covered_fraction;
        const scale=Math.max(100,...Object.values(baseRow?.diagnostics||{})
          .map(d=>d.covered_alignment_score).filter(finite),
          ...ids.map(t=>row.diagnostics?.[t]?.covered_alignment_score).filter(finite));
        row.version_scale=scale;
        for(const tool of ids){
          const d=row.diagnostics?.[tool];if(!d)continue;
          delete d.weighted_covered_alignment_score;
          if(finite(minimum)&&finite(d.covered_alignment_score)){
            d.minimum_unmapped_to_covered_fraction=minimum;
            d.weighted_covered_alignment_score=(1-minimum)*d.covered_alignment_score/scale;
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
      finished:run.samples.filter(r=>r.failures.includes(v.id)||finite(r.score?.[v.id])||
        finite(r.diagnostics?.[v.id]?.covered_alignment_score)).length,
      failed:run.samples.filter(r=>r.failures.includes(v.id)).length}]));
    if(extra){
      // Preserve immutable precomputed proofs only for unchanged comparisons
      // with unchanged rows; dynamic comparisons use actual paired values.
      const sameRows=base.samples.length===run.samples.length;
      const metrics={};
      if(sameRows)for(const [key,matrix] of Object.entries(base.dominance_matrix?.metrics||{})){
        if(key.includes("weighted_covered_alignment_score"))continue;
        metrics[key]=Object.fromEntries(Object.entries(matrix).filter(([a])=>originals.has(a)&&ids.includes(a))
          .map(([a,others])=>[a,Object.fromEntries(Object.entries(others).filter(([b])=>originals.has(b)&&ids.includes(b)))]));
      }
      run.dominance_matrix={expected_samples:run.samples.length,tools:ids,metrics};
      run.dynamic_versions=true;
    }
    return run;
  }
  function render(entries, selected) {
    if(!entries.length)return "";
    return '<section><h3>Assembler image versions</h3>'+
      '<p class="hint">Add or remove versions independently. Multiple versions of one assembler can be compared side by side. Missing measurements stay missing. Changed inputs have separate sample rows.</p>'+
      entries.map(v=>{
        const measured=v.cases.filter(c=>c.outcome==="success").length;
        const state=selected.includes(v.id);
        const description=v.base?"Original published version":v.overlay?"Development overlay":v.preferred?"Preferred measured version":"Other measured version";
        return '<details class="version-history"><summary><label><input type="checkbox" data-version="'+esc(v.id)+'" '+(state?'checked':'')+
          '> '+esc(label(v))+'</label> · '+esc(description)+
          (v.base?"":" · "+measured+"/"+v.cases.length+" successful")+'</summary>'+
          '<p class="hint">Container image ID: <code>'+esc(v.actual||"Not recorded")+
          '</code> · '+(v.overlay?'Artifact: ':'Receipt: ')+'<code>'+esc(v.overlay?v.provenance.artifact_sha256:v.identity)+'</code> · Source commit: <code>'+esc(v.source_commit||"Not recorded")+'</code></p>'+
          (v.cases.length?'<div class="table-scroll"><table class="dedicated-table"><thead><tr><th>Sample</th><th>Outcome</th><th>Covered alignment</th><th>Runtime (s)</th></tr></thead><tbody>'+
            v.cases.map(c=>'<tr><th scope="row">'+esc(c.canonical_alias)+'</th><td>'+esc(c.outcome)+'</td><td>'+
              number(c.covered_score??c.score)+'</td><td>'+number(c.runtime_seconds)+'</td></tr>').join("")+
            '</tbody></table></div>':"")+
          (v.attempts?.length?'<h4>Additional observations of the same version</h4>'+
            '<p class="hint">The first verified observation is used for comparison; distinct attempts remain visible here.</p>'+
            '<div class="table-scroll"><table class="dedicated-table"><thead><tr><th>Sample</th><th>Outcome</th><th>Covered alignment</th><th>Runtime (s)</th></tr></thead><tbody>'+
            v.attempts.map(c=>'<tr><td>'+esc(c.canonical_alias)+'</td><td>'+esc(c.outcome)+'</td><td>'+number(c.covered_score)+'</td><td>'+number(c.runtime_seconds)+'</td></tr>').join("")+
            '</tbody></table></div>':"")+
          (v.pilots?.length?'<h4>Previous pilot observations (separate timing method)</h4>'+
            '<div class="table-scroll"><table class="dedicated-table"><thead><tr><th>Sample</th><th>Alignment</th><th>Launcher wall time (s)</th></tr></thead><tbody>'+
            v.pilots.map(c=>'<tr><td>'+esc(c.canonical_alias)+'</td><td>'+number(c.score)+'</td><td>'+number(c.launcher_seconds)+'</td></tr>').join("")+
            '</tbody></table></div>':"")+'</details>';
      }).join("")+'</section>';
  }
  return {catalog,defaults,project,render};
})();
if(typeof module!=="undefined")module.exports=BenchVersionHistory;
