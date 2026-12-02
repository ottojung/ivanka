"use strict";
/* Numeric ordering of available measurements. A rank is not an all-r Ψ proof.
   Every mean reports its own sample count; missing values are never zero. */
const BenchRanks = (() => {
  const CORE = {
    score:{label:"Uncovered alignment (MiCall)",unit:"alignment points",direction:"higher",
      stage:"Final MiCall dominant consensus",
      description:"For current unfiltered runs, score each whole-seed final MiCall MAX consensus (conseq_all.csv; minimum depth 1, no 100× clinical cutoff). Historical runs retain covered MAX scores. Physical cases use the maximum local alignment to the fixed independent viral reference panel (match +1, mismatch −1, gap open −2, gap extension −1). Synthetic cases use length-balanced recovery of all eligible generating truths, at least 15% abundance. These are alignment points, not percent identity or a measure of the assembler's raw FASTA.",
      denominator:"Physical: maximum alignment points; synthetic: length-balanced truth recovery. Combined views retain these distinct per-case units."},
    seconds:{label:"MiCall runtime",unit:"seconds",direction:"lower",
      stage:"In-container MiCall monotonic timer",
      description:"Elapsed monotonic wall-clock seconds measured inside each MiCall execution, including assembly and downstream pipeline work. Failed or missing timings are not treated as fast successful results. Lower is faster.",
      denominator:"One independently recorded in-container elapsed time per successful MiCall sample/assembler; not CPU time or assembler-only time."}
  };
  const finite = x => typeof x==="number"&&Number.isFinite(x);
  const isCore = key => key==="score"||key==="seconds";
  function definition(key,catalog,run) {
    if (key==="score"&&run&&run.alignment_revision!=="uncovered_whole_seed_max_v1")
      return {...CORE.score,label:"Historical covered alignment (MiCall)",
        description:"Historical final MiCall alignment under this archived run's scoring revision. No uncovered score is inferred."};
    if (CORE[key]) return CORE[key];
    const x=catalog?.[key];
    if (!x) return null;
    if (key==="covered_alignment_score") return {
      label:"Covered alignment (MiCall)",unit:x.unit,stage:x.stage,
      description:"Final whole-seed MAX consensus from conseq.csv, with MiCall's 100× clinical depth cutoff. Physical: reference-panel score; synthetic: length-balanced known-truth alignment score. The reconstruction-regret metric derives from this value.",
      denominator:x.denominator,direction:"higher"};
    return {label:x.label,unit:x.unit,stage:x.stage,
      description:x.description,denominator:x.denominator,
      direction:x.suggested_direction||"unspecified"};
  }
  function measurements(run,snapshot,key,tool) {
    if (!isCore(key)) {
      if (run.archive || (run.samples||[]).some(
        sample=>sample.diagnostics && Object.keys(sample.diagnostics).length)) {
        return (run.samples||[]).flatMap(sample=>{
          const value=sample.diagnostics?.[tool]?.[key];
          return finite(value)&&!sample.failures?.includes(tool)
            ?[{id:sample.alias,value,weight:1}]:[];
        });
      }
      if (snapshot?.run_id!==run.id) return [];
      const value=snapshot.tools?.[tool]?.values?.[key];
      return finite(value)?[{id:snapshot.sample_alias,value,weight:1}]:[];
    }
    if (run.hxb2_truth_verified||run.cohort==="real"||run.cohort==="combined") {
      return (run.samples||[]).flatMap(s=>{
        const value=s[key]?.[tool];
        return finite(value)&&!s.failures?.includes(tool)
          ?[{id:s.alias,value,weight:1}]:[];
      });
    }
    if (key==="seconds") return [];
    return (run.families||[]).flatMap(f=>{
      const value=f.scores?.[tool];
      const n=f.sample_count-(f.failures?.[tool]||0);
      return finite(value)&&n>0?[{id:f.family,value,weight:n}]:[];
    });
  }
  function summary(run,snapshot,key,direction) {
    const entries=run.tools.map(tool=>{
      const values=measurements(run,snapshot,key,tool);
      const observed=values.reduce((sum,x)=>sum+x.weight,0);
      const mean=observed?
        values.reduce((sum,x)=>sum+x.value*x.weight,0)/observed:null;
      return {tool,mean,observed,
        expected:run.expected_sample_count||run.sample_count};
    });
    const sortOrder=direction==="lower"?1:-1;
    entries.sort((a,b)=>a.mean===null?(b.mean===null?
      a.tool.localeCompare(b.tool):1):
      b.mean===null?-1:sortOrder*(a.mean-b.mean)||a.tool.localeCompare(b.tool));
    entries.forEach((item,index)=>{item.rank=index+1;});
    return entries;
  }
  // Signed metrics share a central zero baseline; missing values stay empty.
  function barGeometry(value,cap,signed=false) {
    if(!finite(value)||!finite(cap)||cap<=0)return {left:signed?50:0,width:0};
    const fraction=Math.min(1,Math.abs(value)/cap);
    if(!signed)return {left:0,width:100*fraction};
    const width=50*fraction;
    return {left:value<0?50-width:50,width};
  }
  function caseRecords(run,snapshot,key) {
    return isCore(key)
      ?run.hxb2_truth_verified||run.cohort==="real"||run.cohort==="combined"
        ?run.samples.map(s=>({id:s.alias,detail:s}))
        :(run.families||[]).map(f=>({id:f.family,detail:f}))
      :run.archive || (run.samples||[]).some(s=>s.diagnostics)
        ?run.samples.map(s=>({id:s.alias,detail:s}))
      :snapshot?.run_id===run.id?[{id:snapshot.sample_alias,detail:null}]:[];
  }
  function cases(run,snapshot,key,tool) {
    const values=new Map(measurements(run,snapshot,key,tool).map(x=>[x.id,x.value]));
    return caseRecords(run,snapshot,key).map(row=>{
      const first=values.get(row.id)??null;
      return {...row,first,unavailable:first===null};
    });
  }
  function pairs(run,snapshot,key,direction,first,second) {
    const one=new Map(measurements(run,snapshot,key,first).map(x=>[x.id,x.value]));
    const two=new Map(measurements(run,snapshot,key,second).map(x=>[x.id,x.value]));
    const all=caseRecords(run,snapshot,key);
    return all.map(row=>{
      const a=one.has(row.id)?one.get(row.id):null;
      const b=two.has(row.id)?two.get(row.id):null;
      const available=a!==null&&b!==null;
      const delta=available?(direction==="lower"?b-a:a-b):null;
      return {id:row.id,first:a,rival:b,delta,failed:!available,
        detail:row.detail,unavailable:!available};
    });
  }
  return {CORE,isCore,definition,measurements,summary,pairs,cases,barGeometry};
})();
if(typeof module!=="undefined")module.exports=BenchRanks;
