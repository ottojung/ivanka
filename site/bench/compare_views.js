"use strict";
/* Render comparable metric values and densities without imputing missing evidence. */
const BenchViews = (() => {
  const ranks=typeof BenchRanks!=="undefined"?BenchRanks:require("./rankings.js");
  const psi=typeof BenchSubjects!=="undefined"?BenchSubjects:require("./subjects.js");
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
    for(const key of ["score","seconds",...Object.keys(catalog).sort()]) {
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
  function failedAttemptNotes(run,snapshot,alias,a,b) {
    const sample=(run.samples||[]).find(s=>s.alias===alias);
    return [a,b].filter(Boolean).map(tool=>{
      const record=sample?.measurement_evidence?.[tool]?.failed_attempt_kernel;
      if(!sample?.failures?.includes(tool)||
         record?.schema!=="ivanka.px.failed-attempt-kernel.v1")return "";
      const rows=Object.entries(record.values||{}).filter(([k,v])=>
        k.startsWith("kernel_")&&Number.isFinite(v)).map(([key,v])=>{
        const info=ranks.definition(key,snapshot?.metric_catalog,run);
        return info?'<tr><th scope="row">'+safe(info.label)+'</th><td class="number">'+
          value(v)+' '+safe(info.unit)+'</td></tr>':"";
      }).join("");
      return rows?'<section class="sample-metric-group"><h3>'+safe(label(run,tool))+
        ': resources consumed by failed attempt</h3><p class="subtle">These kernel measurements describe incomplete work and are excluded from comparisons and rankings.</p>'+
        '<table class="sample-metric-table"><tbody>'+rows+'</tbody></table></section>':"";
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
    const paired=entry?.paired??ranks.pairs(run,snapshot,key,subject.direction,a,b)
      .filter(row=>Number.isFinite(row.delta)).length;
    return '<p class="pair-coverage"><span class="series-key series-a">'+safe(label(run,a))+
      '</span> · '+nA+' measured; <span class="series-key series-b">'+safe(label(run,b))+
      '</span> · '+nB+' measured'+(Number.isFinite(expected)?' · '+paired+'/'+expected+' comparable cases':'')+'</p>';
  }
  function plotMetric(run,snapshot,subject,a,b,showCoverage=true) {
    const key=keyFor(subject.key);
    const info=ranks.definition(key,snapshot?.metric_catalog,run);
    if(!info)return '<p>Metric definition unavailable: '+safe(subject.key)+'</p>';
    const first=measured(run,snapshot,key,a),second=measured(run,snapshot,key,b);
    const expand=rows=>rows.flatMap(row=>Array.from({length:Math.min(
      400,row.weight)},()=>row.value));
    const comparison=density.compare(expand(first),expand(second));
    const title='<h4>'+safe(info.label)+'</h4>';
    const nA=comparison.first.n,nB=comparison.second.n;
    const legend=showCoverage?pairCoverage(run,snapshot,subject,a,b):"";
    if(!comparison.pooled.n)return '<article class="matrix-plot">'+title+legend+
      '<p class="hint">No recorded values for either assembler.</p></article>';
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
      binHint(firstBin,a,nA)+'\n'+binHint(secondBin,b,nB)+'</title></rect>'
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
    const yTicks=[0,peak/2,peak].map(t=>
      '<text x="57" y="'+(y(t)+3).toFixed(2)+'" text-anchor="end">'+
      safe(value(t))+'</text>').join("");
    const axes='<text x="12" y="111" text-anchor="middle" transform="rotate(-90 12 111)">Probability density</text>'+
      '<text x="382" y="249" text-anchor="middle">'+safe(info.unit)+'</text>';
    return '<article class="matrix-plot">'+title+legend+
      '<svg viewBox="0 0 735 260" role="img" aria-label="'+
      safe(info.label+', '+label(run,a)+' and '+label(run,b)+' histogram and KDE')+'">'+
      '<line class="distribution-axis" x1="'+left+'" x2="'+right+
      '" y1="'+bottom+'" y2="'+bottom+'"></line>'+
      bars+
      curve(comparison.first,"series-a")+curve(comparison.second,"series-b")+
      hints+ticks+yTicks+axes+'</svg></article>';
  }
  function pairedDeltas(run,snapshot,subject,a,b) {
    if(!["higher","lower"].includes(subject.direction))return [];
    return ranks.pairs(run,snapshot,keyFor(subject.key),subject.direction,a,b)
      .map(row=>row.delta).filter(Number.isFinite);
  }
  function psiValues(deltas,exponent) {
    return deltas.map(d=>psi.casePsi(d,exponent));
  }
  function allPlot(deltas) {
    // Positive rescaling by M^r preserves the sign of Ψ(r), avoids overflow,
    // and permits metrics of very different magnitudes. A sampled curve is
    // descriptive, never an all-r proof.
    const max=Math.max(...deltas.map(Math.abs));
    if(max===0)return '<p class="plot-note">All comparable differences are zero.</p>';
    const points=Array.from({length:161},(_,i)=>{
      const r=i/20;
      const v=deltas.reduce((sum,d)=>sum+(d===0?0:
        Math.sign(d)*Math.pow(Math.abs(d)/max,r)),0)/deltas.length;
      return {r,v};
    });
    const left=64,right=700,top=13,bottom=208;
    const peak=Math.max(.01,...points.map(p=>Math.abs(p.v)))*1.1;
    const x=r=>left+r/8*(right-left),y=v=>top+(peak-v)/(2*peak)*(bottom-top);
    const path=points.map((p,i)=>(i?"L":"M")+x(p.r).toFixed(2)+","+y(p.v).toFixed(2)).join(" ");
    const segments=points.slice(1).map((p,i)=>{
      const prev=points[i],xa=x(prev.r),xb=x(p.r),ya=y(prev.v),yb=y(p.v);
      const line=(x1,y1,x2,y2,positive)=>'<path class="distribution-kde '+(positive?"series-a":"series-b")+
        '" d="M'+x1.toFixed(2)+','+y1.toFixed(2)+' L'+x2.toFixed(2)+','+y2.toFixed(2)+'"></path>';
      if(prev.v*p.v<0){
        const cross=xa+(xb-xa)*Math.abs(prev.v)/(Math.abs(prev.v)+Math.abs(p.v));
        return line(xa,ya,cross,y(0),prev.v>0)+line(cross,y(0),xb,yb,p.v>0);
      }
      return line(xa,ya,xb,yb,prev.v+p.v>=0);
    }).join("");
    return '<svg viewBox="0 0 735 260" role="img" aria-label="Sampled normalized Ψ by exponent">'+
      '<line class="distribution-axis" x1="'+left+'" x2="'+right+'" y1="'+y(0)+'" y2="'+y(0)+'"></line>'+
      '<path class="distribution-kde-outline" d="'+path+'"></path>'+segments+
      [0,2,4,6,8].map(r=>'<text x="'+x(r)+'" y="230" text-anchor="middle">'+r+'</text>').join("")+
      [-peak,0,peak].map(v=>'<text x="57" y="'+(y(v)+3)+'" text-anchor="end">'+safe(value(v))+'</text>').join("")+
      '<text x="382" y="249" text-anchor="middle">r</text>'+
      '<text x="12" y="111" text-anchor="middle" transform="rotate(-90 12 111)">Normalized Ψ(r)</text></svg>'+
      '<p class="plot-note">Sampled r = 0–8; normalized by max |p|<sup>r</sup>.</p>';
  }
  function plotPsi(run,snapshot,subject,a,b,exponent) {
    const deltas=pairedDeltas(run,snapshot,subject,a,b);
    const r=exponent==="all"?"all":Number(exponent);
    const name=r==="all"?"Ψ across exponents":r===Infinity?"Largest paired differences":
      "Per-case Ψ("+r+") contributions";
    const title='<h4>'+safe(name)+'</h4>';
    if(!deltas.length)return '<article class="matrix-plot psi-contributions">'+title+
      '<p class="hint">No comparable case values.</p></article>';
    if(r==="all")return '<article class="matrix-plot psi-contributions">'+title+allPlot(deltas)+'</article>';
    // ∞ in the matrix is the eventual sign, not a numeric limit.
    // Show absolute differences by winning side to expose tail cancellation.
    const values=r===Infinity?deltas.map(Math.abs):psiValues(deltas,r);
    if(values.some(v=>!Number.isFinite(v)))return '<article class="matrix-plot psi-contributions">'+title+
      '<p class="hint">Contributions exceed the finite numeric range.</p></article>';
    const triples=[[],[],[]];
    deltas.forEach((d,i)=>{
      if(Number.isFinite(values[i]))triples[d>0?0:d<0?1:2].push(values[i]);
    });
    const pooled=density.model(triples.flat(),r===0?{range:[-1.5,1.5],bins:3}:{});
    if(!pooled.n)return '<article class="matrix-plot psi-contributions">'+title+'<p>Values unavailable.</p></article>';
    const config={range:pooled.range,bins:pooled.bins.length};
    const models=triples.map(v=>density.model(v,config));
    const normalizers=models.map(m=>m.n/pooled.n);
    const left=64,right=700,top=13,bottom=208,[low,high]=pooled.range;
    const x=v=>left+(v-low)/(high-low)*(right-left);
    const peak=Math.max(1e-12,...pooled.bins.map(b=>b.density),
      ...models.flatMap((m,i)=>m.curve.map(p=>p.y*normalizers[i])))*1.12;
    const y=v=>bottom-v/peak*(bottom-top);
    const classes=["series-a","series-b","series-tie"];
    const bars=pooled.bins.map((bin,j)=>{
      let height=0;
      return models.map((model,i)=>{
        const d=(model.bins[j]?.density||0)*normalizers[i],previous=height;height+=d;
        return '<rect class="distribution-bin '+classes[i]+'" x="'+(x(bin.from)+.5).toFixed(2)+
          '" y="'+y(height).toFixed(2)+'" width="'+Math.max(0,x(bin.to)-x(bin.from)-1).toFixed(2)+
          '" height="'+(y(previous)-y(height)).toFixed(2)+'"></rect>';
      }).join("");
    }).join("");
    const curves=models.slice(0,2).map((model,i)=>{
      if(!model.curve.length||r===0)return "";
      const path=model.curve.map((p,j)=>(j?"L":"M")+x(p.x).toFixed(2)+","+
        y(p.y*normalizers[i]).toFixed(2)).join(" ");
      return '<path class="distribution-kde-outline" d="'+path+'"></path>'+
        '<path class="distribution-kde '+classes[i]+'" d="'+path+'"></path>';
    }).join("");
    const hints=pooled.bins.map((bin,j)=>
      '<rect class="distribution-bin-hit" x="'+x(bin.from).toFixed(2)+
      '" y="'+top+'" width="'+(x(bin.to)-x(bin.from)).toFixed(2)+'" height="'+(bottom-top)+
      '"><title>'+value(bin.from)+' to '+value(bin.to)+'\n'+safe(label(run,a))+": "+
      (models[0].bins[j]?.count||0)+'\n'+safe(label(run,b))+": "+
      (models[1].bins[j]?.count||0)+'\nTies: '+(models[2].bins[j]?.count||0)+'</title></rect>').join("");
    const ticks=(r===0?[-1,0,1]:[low,(low+high)/2,high]).map(t=>
      '<text x="'+x(t).toFixed(2)+'" y="230" text-anchor="middle">'+safe(value(t))+'</text>').join("");
    const yTicks=[0,peak/2,peak].map(t=>'<text x="57" y="'+(y(t)+3).toFixed(2)+
      '" text-anchor="end">'+safe(value(t))+'</text>').join("");
    let tail="";
    if(r===Infinity){
      const counts=new Map();
      deltas.forEach(d=>{if(d!==0)counts.set(Math.abs(d),(counts.get(Math.abs(d))||0)+Math.sign(d));});
      const last=[...counts.keys()].sort((u,v)=>v-u).find(m=>counts.get(m)!==0);
      if(last!==undefined)tail='<line class="tail-marker" x1="'+x(last)+'" x2="'+x(last)+
        '" y1="'+top+'" y2="'+bottom+'"></line>';
    }
    const axis=r===Infinity?"Absolute paired difference |p|":r===0?"Sign of paired difference":
      "sign(p) × |p|^"+r;
    return '<article class="matrix-plot psi-contributions">'+title+
      '<svg viewBox="0 0 735 260" role="img" aria-label="'+safe(name)+'">'+
      '<line class="distribution-axis" x1="'+left+'" x2="'+right+'" y1="'+bottom+'" y2="'+bottom+'"></line>'+
      bars+curves+tail+hints+ticks+yTicks+
      '<text x="12" y="111" text-anchor="middle" transform="rotate(-90 12 111)">Probability density</text>'+
      '<text x="382" y="249" text-anchor="middle">'+safe(axis)+'</text></svg>'+
      (r===Infinity?'<p class="plot-note">Marker: largest magnitude with unequal blue and red counts (if any).</p>':'')+
      '</article>';
  }
  function matrixPlots(run,snapshot,subjects,a,b,exponent,entries=[],showMetric=false) {
    return '<section class="matrix-distributions" aria-label="Per-metric comparison plots">'+
      subjects.map(s=>'<div class="metric-pair">'+
        (showMetric||subjects.length>1?'<h4>'+safe(s.label)+'</h4>':'')+
        pairCoverage(run,snapshot,s,a,b,entries.find(e=>e.key===s.key))+
        plotPsi(run,snapshot,s,a,b,exponent)+
        '<details class="raw-plots"><summary>Raw metric distributions</summary>'+
        plotMetric(run,snapshot,s,a,b,false)+'</details></div>').join("")+'</section>';
  }
  return {sampleGroups,sampleTable,plotMetric,matrixPlots,pairedDeltas,psiValues,plotPsi,pairCoverage};
})();
if(typeof module!=="undefined")module.exports=BenchViews;
