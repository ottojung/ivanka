"use strict";
/* Numeric ordering of available measurements. A rank is not an all-r Ψ proof.
   Every mean reports its own sample count; missing values are never zero. */
const BenchRanks = (() => {
  const descriptions=typeof BenchMetricDescriptions!=="undefined"
    ?BenchMetricDescriptions:require("./metric_descriptions.js");
  const taxonomy=typeof BenchMetricCategories!=="undefined"?BenchMetricCategories:require("./metric_categories.js");
  const CORE={
    score:{label:"Uncovered alignment (MiCall)",unit:"alignment points",direction:"higher",stage:"Final MiCall consensus"},
    seconds:{label:"MiCall runtime",unit:"seconds",direction:"lower",stage:"Integrated MiCall execution"}
  };
  const finite = x => typeof x==="number"&&Number.isFinite(x);
  const isCore = key => key==="score"||key==="seconds";
  const rawKey="raw_alignment_score";
  const rawAvailable=run=>!run?.archive&&
    (run?.raw_alignment_revision==="hybrid_raw_multitruth_final_v1"||
      run?.alignment_revision==="hybrid_raw_multitruth_final_v1");
  function metricKeys(catalog,run) {
    const keys=Object.keys(catalog||{});
    // Prefer exact likelihood in the catalogue without aliasing historical
    // seeded measurements, even when exact coverage is still partial.
    const preferred=["uncovered_exact_mean_pair_nll","covered_exact_mean_pair_nll",
      "uncovered_abundance_fitted_mean_pair_nll","covered_abundance_fitted_mean_pair_nll",
      "uncovered_abundance_cross_fitted_mean_pair_nll","covered_abundance_cross_fitted_mean_pair_nll",
      "uncovered_abundance_uniform_mean_pair_nll","covered_abundance_uniform_mean_pair_nll"]
      .filter(key=>keys.includes(key));
    return [...new Set([...(rawAvailable(run)?[rawKey]:[]),...preferred,...keys])];
  }
  function definition(key,catalog,run) {
    if(key===rawKey)return rawAvailable(run)?{
      label:"Raw alignment (combined contigs)",unit:"alignment points",
      stage:"Raw assembly before MiCall stitching and mapping",
      category:"Reference agreement",competitive:true,direction:"higher",
      description:"Raw assembler output, without MiCall postprocessing. Synthetic: each distinct contig can serve only one of its best-fitting generating genomes present at 15% abundance or more. Physical: best local alignment across all distinct raw contigs and the fixed reference panel; the true genome is unknown. Duplicate and reverse-complement-equivalent contigs count once. Missing measurements are not zero.",
      denominator:"Synthetic: 10,000 × equally weighted mean of assigned local alignment scores divided by truth lengths; unmatched truths contribute zero. Physical: maximum raw alignment points, not a sum of overlapping contigs. Combined cohort retains these units.",
      method:"Use the signed raw alignment registry. No consensus score, stitching, depth filter or read mapping is substituted."
    }:null;
    const historical=key==="score"&&run&&!["uncovered_whole_seed_max_v1","hxb2_count_mixture_jaccard_v1","hybrid_raw_multitruth_final_v1"].includes(run.alignment_revision);
    const x=CORE[key]||catalog?.[key];
    if(!x||!taxonomy.category[key])return null;
    const copy=descriptions.get(historical?"historical_score":key);
    // A signed snapshot may predate the semantic names; use the same
    // final-only labels during the rollout instead of exposing native variants.
    const finalLabel=taxonomy.finalLabels[key]||x.label;
    const mixture=run?.alignment_revision==="hxb2_count_mixture_jaccard_v1"&&
      ["score","covered_alignment_score","weighted_covered_alignment_score"].includes(key);
    const mixtureNote=" For related synthetic HIV mixtures, the active score compares count-supported allele sets at homologous HXB2 positions using 2 × Jaccard similarity − 1, including deletion alleles; 10% minimum allele support, depth 100 (covered) or 1 (uncovered). Uncovered insertion identities are limited to reported covered insertions. Other cases retain the existing alignment rule.";
    const hybrid=run?.alignment_revision==="hybrid_raw_multitruth_final_v1"&&
      ["score","covered_alignment_score","weighted_covered_alignment_score"].includes(key);
    const rawNote=" Multiple synthetic truths meeting the abundance cutoff use one length-balanced exclusive raw-contig alignment score (no depth filter); it is the same in both hybrid alignment views. Single-truth and physical inputs retain final MiCall evaluation. Missing raw assemblies and the nonassembly remap comparator have no raw alignment value. Historical final scores are not substituted.";
    const hybridLabel=key==="score"?"Alignment (raw / uncovered MiCall)":key==="covered_alignment_score"?"Alignment (raw / covered MiCall)":"Weighted alignment (raw / covered MiCall)";
    return {label:hybrid?hybridLabel:historical?"Historical covered alignment (MiCall)":
      key==="covered_alignment_score"?"Covered alignment (MiCall)":finalLabel,
      unit:x.unit,stage:hybrid?"Raw assembly for multi-truth; final MiCall otherwise":x.stage,category:taxonomy.category[key],competitive:!taxonomy.context.has(key),direction:x.direction||x.suggested_direction||"unspecified",
      description:hybrid?rawNote+(key==="weighted_covered_alignment_score"?" The fixed shared sample weight and normalization are applied to these hybrid values.":""):(copy?.[0]||x.description)+(mixture?mixtureNote:""),denominator:copy?.[1]||x.denominator,method:copy?.[2]||null};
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
      let delta=available?(direction==="lower"?b-a:a-b):null;
      if(available && key==="weighted_covered_alignment_score" && row.detail?.diagnostics) {
        const ds=row.detail.diagnostics;
        const c=ds[first]?.covered_alignment_score, d=ds[second]?.covered_alignment_score;
        const minimum=ds[first]?.minimum_unmapped_to_covered_fraction;
        const scale=row.detail.version_scale??Math.max(100,...run.tools.filter(t=>!row.detail.failures?.includes(t))
          .map(t=>ds[t]?.covered_alignment_score).filter(finite));
        if(finite(c)&&finite(d)&&finite(minimum)&&minimum===ds[second]?.minimum_unmapped_to_covered_fraction)
          delta=(1-minimum)*((direction==="lower"?d-c:c-d)/scale);
      }
      return {id:row.id,first:a,rival:b,delta,failed:!available,
        detail:row.detail,unavailable:!available};
    });
  }
  return {CORE,isCore,definition,metricKeys,categories:taxonomy.order,measurements,summary,pairs,cases,barGeometry};
})();
if(typeof module!=="undefined")module.exports=BenchRanks;
