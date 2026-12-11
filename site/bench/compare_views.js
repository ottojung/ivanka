"use strict";
/* Render comparable metric values and densities without imputing missing evidence. */
const BenchViews = (() => {
  const ranks=typeof BenchRanks!=="undefined"?BenchRanks:require("./rankings.js");
  const density=typeof BenchDistribution!=="undefined"
    ?BenchDistribution:require("./distribution.js");
  const safe=value=>String(value??"").replace(/[&<>"']/g,c=>
    ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const label=(run,tool)=>{
    const id=String(tool??"").toLowerCase();
    return run?.tool_labels?.[id]||run?.tool_names?.[id]||
      ({iva:"IVA",ivanka:"Ivanka",megahit:"MEGAHIT",
        haploflow:"Haploflow",abyss:"ABySS",spades:"SPAdes",
        velvet:"Velvet"})[id]||id.replace(/[_-]+/g," ").replace(/\b[a-z]/g,c=>c.toUpperCase());
  };
  // Missing measurements remain N/A and are never plotted as zero.
  const value=x=>Number.isFinite(x)?x.toLocaleString("en",{
    maximumSignificantDigits:8}):"N/A";
  const keyFor=key=>key==="alignment"?"score":key==="runtime"?"seconds":key;
  function measured(run,snapshot,key,tool) {
    return ranks.measurements(run,snapshot,keyFor(key),tool);
  }
  function sampleGroups(run,snapshot,alias,a,b) {
    const catalog=snapshot?.metric_catalog||{};
    const groups=new Map(ranks.categories.map(g=>[g,[]]));
    for(const key of ["score","seconds",...ranks.metricKeys(catalog,run).sort()]) {
      const info=ranks.definition(key,catalog,run);
      if(!info)continue;
      const first=measured(run,snapshot,key,a).find(x=>x.id===alias);
      const second=b?measured(run,snapshot,key,b).find(x=>x.id===alias):null;
      const stage=info.category;
      if(!groups.has(stage))groups.set(stage,[]);
      groups.get(stage).push({key,info,first:first?.value??null,
        second:second?.value??null});
    }
    // Derive this display-only count from the same authenticated per-case
    // coverage measurements. The stored measurements and comparison criteria remain unchanged.
    for(const [track,label] of [["exact_coverage","Exact read"],
      ["exact_coverage_overlapped","Exact interior read"]]) {
      const length=track+"_length",zeros=track+"_zero_count";
      if(!catalog[length]||!catalog[zeros])continue;
      const stage=ranks.definition(length,catalog,run)?.category;
      if(!groups.has(stage))continue;
      const rows=groups.get(stage);
      const supported=side=>{
        const n=rows.find(r=>r.key===length)?.[side];
        const z=rows.find(r=>r.key===zeros)?.[side];
        return Number.isSafeInteger(n)&&Number.isSafeInteger(z)&&
          n>0&&z>=0&&z<=n?n-z:null;
      };
      const copy=(typeof BenchMetricDescriptions!=="undefined"?BenchMetricDescriptions:
        require("./metric_descriptions.js")).get(track+"_supported_bases");
      rows.push({key:track+"_supported_bases",info:{
        label:label+" supported bases (derived)",unit:"bases",
        description:copy[0],denominator:copy[1],method:copy[2]},
        first:supported("first"),second:supported("second")});
    }
    return [...groups].filter(([,rows])=>rows.length).map(([stage,rows])=>({stage,rows}));
  }
  function resourceStopNotes(run,alias,a,b) {
    const sample=(run.samples||[]).find(s=>s.alias===alias);
    return [a,b].filter(Boolean).map(tool=>{
      const stop=sample?.diagnostics?.[tool]?.resource_stop_observation;
      if(!sample?.failures?.includes(tool)||
         stop?.method!=="host_micall_tree_sampled_rss_v1"||
         ![stop.rss_bytes,stop.soft_trip_bytes,stop.limit_bytes].every(Number.isFinite))
        return "";
      const bytes=n=>n.toLocaleString("en")+" bytes";
      return '<p class="subtle">'+safe(label(run,tool))+
        ': host RSS guard stopped the arm at '+bytes(stop.rss_bytes)+
        ' (soft threshold '+bytes(stop.soft_trip_bytes)+
        '; limit '+bytes(stop.limit_bytes)+
        '). This is a separate stop observation, not a comparable container peak.</p>';
    }).join("");
  }
  function kernelRows(record,snapshot,run) {
    if(record?.schema!=="ivanka.px.failed-attempt-kernel.v1")return "";
    return Object.entries(record.values||{}).filter(([k,v])=>
      k.startsWith("kernel_")&&Number.isFinite(v)).map(([key,v])=>{
      const info=ranks.definition(key,snapshot?.metric_catalog,run);
      return info?'<tr><th scope="row">'+safe(info.label)+'</th><td class="number">'+
        value(v)+' '+safe(info.unit)+'</td></tr>':"";
    }).join("");
  }
  function failedAttemptNotes(run,snapshot,alias,a,b) {
    const sample=(run.samples||[]).find(s=>s.alias===alias);
    return [a,b].filter(Boolean).map(tool=>{
      const evidence=sample?.measurement_evidence?.[tool];
      if(!sample?.failures?.includes(tool))return "";
      const sections=[];
      const current=kernelRows(evidence?.failed_attempt_kernel,snapshot,run);
      if(current)sections.push(["resources consumed by failed attempt",current]);
      for(const entry of evidence?.previous_failed_attempts||[]){
        const rows=kernelRows(entry?.case?.failed_attempt_kernel,snapshot,run);
        if(rows)sections.push(["resources consumed by earlier failed attempt "+
          Number(entry?.attempt),rows]);
      }
      return sections.map(([title,rows])=>'<section class="sample-metric-group"><h3>'+
        safe(label(run,tool))+': '+safe(title)+'</h3><p class="subtle">These kernel measurements describe incomplete work and are excluded from comparisons and rankings.</p>'+
        '<table class="sample-metric-table"><tbody>'+rows+'</tbody></table></section>').join("");
    }).join("");
  }
  function sampleTable(run,snapshot,alias,a,b) {
    const groups=sampleGroups(run,snapshot,alias,a,b);
    const known=groups.flatMap(g=>g.rows).filter(r=>r.first!==null||
      r.second!==null).length;
    return '<p class="subtle">'+known+' of '+
      groups.reduce((n,g)=>n+g.rows.length,0)+
      ' metrics have at least one recorded value. N/A means unavailable, not zero.</p>'+
      resourceStopNotes(run,alias,a,b)+failedAttemptNotes(run,snapshot,alias,a,b)+
      groups.map(g=>'<section class="sample-metric-group"><h3>'+safe(g.stage)+
        '</h3><table class="sample-metric-table"><thead><tr>'+
        '<th>Metric</th><th'+(b?' class="assembler-blue"':'')+'>'+safe(label(run,a))+
        '</th>'+(b?'<th class="assembler-red">'+safe(label(run,b))+'</th>':'')+'</tr></thead><tbody>'+
        g.rows.map(row=>'<tr><td><details><summary>'+safe(row.info.label)+(row.info.competitive===false?" (context only)":"")+
          '</summary><p>'+safe(row.info.description)+'</p>'+
          '<details class="metric-method"><summary>How is this calculated?</summary>'+
          (row.info.method?'<p>'+safe(row.info.method)+'</p>':'')+
          '<p><strong>Basis:</strong> '+safe(row.info.denominator)+'</p>'+
          (row.info.stage?'<p><strong>Source:</strong> '+safe(row.info.stage)+'</p>':'')+
          '</details></details><small>'+safe(row.info.unit)+
          '</small></td><td class="number">'+value(row.first)+'</td>'+
          (b?'<td class="number">'+value(row.second)+'</td>':'')+'</tr>').join("")+
        '</tbody></table></section>').join("");
  }
  function measuredCount(run,snapshot,key,tool) {
    return measured(run,snapshot,key,tool).reduce((n,row)=>n+Math.min(400,row.weight),0);
  }
  function pairCoverage(run,snapshot,subject,a,b,entry) {
    const key=keyFor(subject.key);
    const nA=measuredCount(run,snapshot,key,a), nB=measuredCount(run,snapshot,key,b);
    const expected=entry?.expected??run.expected_sample_count??run.sample_count;
    const paired=pairedValues(run,snapshot,key,a,b).first.length;
    return '<p class="pair-coverage"><span class="series-key series-a">'+safe(label(run,a))+
      '</span> · '+nA+' measured; <span class="series-key series-b">'+safe(label(run,b))+
      '</span> · '+nB+' measured'+(Number.isFinite(expected)?' · '+paired+'/'+expected+' comparable cases':'')+' · '+paired+' paired samples plotted</p>';
  }
  function pairedValues(run,snapshot,key,a,b) {
    // Family averages cannot establish that individual samples match.
    if(ranks.isCore(key)&&!run.hxb2_truth_verified&&run.cohort!=="real"&&run.cohort!=="combined")
      return {first:[],second:[]};
    const other=new Map(measured(run,snapshot,key,b).map(row=>[row.id,row.value]));
    const first=[],second=[];
    for(const row of measured(run,snapshot,key,a)) {
      if(!other.has(row.id))continue;
      first.push(row.value);second.push(other.get(row.id));
    }
    return {first,second};
  }
  function plotData(run,snapshot,subject,a,b) {
    const key=keyFor(subject.key);
    const info=ranks.definition(key,snapshot?.metric_catalog,run);
    const {first,second}=pairedValues(run,snapshot,key,a,b);
    return {info,first,second,full:density.compare(first,second)};
  }
  function plotMetric(run,snapshot,subject,a,b,showCoverage=true) {
    const data=plotData(run,snapshot,subject,a,b),info=data.info;
    if(!info)return '<p>Metric definition unavailable: '+safe(subject.key)+'</p>';
    const legend=showCoverage?pairCoverage(run,snapshot,subject,a,b):"";
    return '<article class="matrix-plot" aria-label="'+safe(info.label)+'">'+legend+
      '<div class="range-chart">'+drawPairHistogram(run,a,b,data.full,data.full,info)+'</div>'+
      (data.full.pooled.n?'<div class="range-host"></div>':'')+'</article>';
  }
  function drawPairHistogram(run,a,b,comparison,full,info) {
    const nA=comparison.first.n,nB=comparison.second.n;
    if(!full.pooled.n)return '<p class="hint">No samples have recorded values for both assemblers.</p>';
    const left=64,right=700,top=13,bottom=208;
    const [low,high]=comparison.pooled.range;
    const x=v=>left+(v-low)/(high-low)*(right-left);
    const peak=Math.max(1e-12,...comparison.first.bins.map(b=>b.density),
      ...comparison.second.bins.map(b=>b.density),
      ...comparison.first.curve.map(p=>p.y),
      ...comparison.second.curve.map(p=>p.y))*1.12;
    const y=v=>bottom-v/peak*(bottom-top);
    // Bars share their complete bin interval; render taller bars behind shorter.
    const bins=comparison.first.bins.length
      ?comparison.first.bins:comparison.second.bins;
    const binPairs=bins.map((sourceBin,index)=>{
      const empty={...sourceBin,count:0,density:0};
      return [comparison.first.bins[index]||empty,
        comparison.second.bins[index]||empty];
    });
    const bars=binPairs.map(([firstBin,secondBin])=>{
      const draw=(bin,series)=>'<rect class="distribution-bin '+series+
        '" x="'+(x(bin.from)+.5).toFixed(2)+'" y="'+
        y(bin.density).toFixed(2)+'" width="'+
        Math.max(0,x(bin.to)-x(bin.from)-1).toFixed(2)+
        '" height="'+Math.max(0,bottom-y(bin.density)).toFixed(2)+
        '"></rect>';
      const first=draw(firstBin,"series-a");
      const second=draw(secondBin,"series-b");
      return firstBin.density>=secondBin.density?first+second:second+first;
    }).join("");
    // A single transparent, full-height target per shared x-bin means
    // the native tooltip never depends on bar height or KDE overlap.
    const binHint=(bin,tool,n)=>safe(label(run,tool))+': '+
      (n?bin.count+' values (density '+value(bin.density)+')':"N/A (no recorded values)");
    const hints=binPairs.map(([firstBin,secondBin])=>
      '<rect class="distribution-bin-hit" x="'+x(firstBin.from).toFixed(2)+
      '" y="'+top+'" width="'+(x(firstBin.to)-x(firstBin.from)).toFixed(2)+
      '" height="'+(bottom-top)+'"><title>'+
      value(firstBin.from)+' to '+value(firstBin.to)+'\n'+
      binHint(firstBin,a,full.first.n)+'\n'+binHint(secondBin,b,full.second.n)+'</title></rect>'
    ).join("");
    const curve=(model,series)=>{
      if(!model.curve.length)return "";
      const path=model.curve.map((p,i)=>
        (i?"L":"M")+x(p.x).toFixed(2)+","+y(p.y).toFixed(2)).join(" ");
      return '<path class="distribution-kde-outline" d="'+path+'"></path>'+
        '<path class="distribution-kde '+series+'" d="'+path+'"></path>';
    };
    const ticks=[low,(low+high)/2,high].map(t=>
      '<text x="'+x(t).toFixed(2)+'" y="230" text-anchor="middle">'+
      safe(value(t))+'</text>').join("");
    const yTicks=[0,peak].map(t=>
      '<text x="57" y="'+(y(t)+3).toFixed(2)+'" text-anchor="end">'+
      safe(value(t))+'</text>').join("");
    const axes='<text x="12" y="111" text-anchor="middle" transform="rotate(-90 12 111)">Probability density</text>'+
      '<text x="382" y="249" text-anchor="middle">'+safe(info.unit)+'</text>';
    return (nA!==full.first.n||nB!==full.second.n?
      '<p class="range-count"><span class="assembler-blue">'+safe(label(run,a))+' '+nA+'/'+full.first.n+
      '</span> · <span class="assembler-red">'+safe(label(run,b))+' '+nB+'/'+full.second.n+
      '</span> values in range</p>':'')+
      '<svg viewBox="0 0 735 260" role="img" aria-label="'+
      safe(info.label+', '+label(run,a)+' and '+label(run,b)+' histogram and KDE')+'">'+
      '<line class="distribution-axis" x1="'+left+'" x2="'+right+
      '" y1="'+bottom+'" y2="'+bottom+'"></line>'+
      bars+
      curve(comparison.first,"series-a")+curve(comparison.second,"series-b")+
      hints+ticks+yTicks+axes+'</svg>';
  }
  function matrixPlots(run,snapshot,subjects,a,b,entries=[],showMetric=false) {
    return '<section class="matrix-distributions" aria-label="Per-metric comparison plots">'+
      subjects.map(s=>'<div class="metric-pair">'+
        (showMetric||subjects.length>1?'<h4 class="metric-pair-label">'+safe(s.label)+'</h4>':"")+
        pairCoverage(run,snapshot,s,a,b,entries.find(e=>e.key===s.key))+
        plotMetric(run,snapshot,s,a,b,false)+'</div>').join("")+'</section>';
  }
  function bindRanges(holder,run,snapshot,subjects,a,b,keyForSubject,windows) {
    const nodes=holder.querySelectorAll(".metric-pair");
    subjects.forEach((subject,i)=>{
      const node=nodes[i],host=node?.querySelector(".range-host");
      if(!host)return;
      const chart=node.querySelector(".range-chart"),data=plotData(run,snapshot,subject,a,b);
      const key=keyForSubject(subject),initial=windows.get(key);
      const render=range=>{chart.innerHTML=drawPairHistogram(run,a,b,
        density.windowCompare(data.first,data.second,data.full,range),data.full,data.info);};
      render(initial||null);
      BenchRange.mount(host,[data.full.pooled,data.full.first,data.full.second],render,initial,
        range=>{if(range)windows.set(key,range);else windows.delete(key);});
    });
  }
  return {sampleGroups,sampleTable,plotMetric,matrixPlots,pairCoverage,bindRanges};
})();
if(typeof module!=="undefined")module.exports=BenchViews;
