"use strict";
const el = (id) => document.getElementById(id);
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const fmt = (x, digits = 2) => Number.isFinite(x)
  ? Number(x).toLocaleString("en", { maximumFractionDigits: digits }) : "—";
const fmtPsi = x => {
  if(x===Infinity)return "+∞";
  if(x===-Infinity)return "−∞";
  if(!Number.isFinite(x))return "—";
  if(x===0)return "0";
  const abs=Math.abs(x);
  const value=(abs<0.0001||abs>=1000000)
    ?x.toExponential(3).replace("e+","e")
    :x.toLocaleString("en",{maximumSignificantDigits:4});
  return x>0?"+"+value:value;
};
// Apply only to already escaped text, keeping mathematical glyphs legible.
const infinityMarkup = escaped => escaped.replaceAll("∞",
  '<span class="infinity-symbol">∞</span>');
// Display names are presentation only. Roster membership is never read from
// this map: selectors, matrix axes, plots and headings come from run.tools.
// A cohort may publish its own labels; opaque ids fall back to a readable form.
const DISPLAY_NAMES = {iva:"IVA",ivanka:"Ivanka",haploflow:"Haploflow",
  megahit:"MEGAHIT",abyss:"ABySS",spades:"SPAdes",velvet:"Velvet"};
function toolLabel(tool) {
  const id=String(tool??"").toLowerCase();
  const published=state.run?.tool_labels?.[id]||state.run?.tool_names?.[id];
  if(typeof published==="string"&&published)return published;
  return DISPLAY_NAMES[id]||
    id.replace(/[_-]+/g," ").replace(/\b[a-z]/g,c=>c.toUpperCase());
}
function toolLabelHtml(tool) {
  return esc(toolLabel(tool));
}
// An unavailable measurement is shown as N/A. It is never rendered as zero
// and never enters a mean, distribution or paired difference.
function metricValue(value,digits=5) {
  return state.metric==="weighted_covered_alignment_score"?fmt(value,5):fmt(value,digits);
}
function na(value,digits=5) {
  return Number.isFinite(value)?metricValue(value,digits):"N/A";
}
const state = {data:null,run:null,metric:"weighted_covered_alignment_score",firstTool:null,tool:null,
  sort:"id",reverse:false,rows:[],diagnostics:null,imageIds:null,assemblerEvidence:null,
  direction:"higher",psiExponent:"1",mode:"total",
  totalTool:null,distributionTool:null,casePage:0,baseRun:null,versions:[],selectedVersions:[]};
const CASE_PAGE_SIZE=50;
// Per-view selections are independent, and survive a Ψ-only redraw.
const distributionWindows=new Map();
function rangeKey(...parts){return JSON.stringify([state.run.id,...parts]);}

function metricInfo() {
  return BenchRanks.definition(state.metric,state.diagnostics?.metric_catalog,state.run);
}
function primarySubject() {
  const key=state.metric==="score"?"alignment":state.metric==="seconds"?"runtime":state.metric;
  return {key,label:metricInfo()?.label||key,direction:state.direction};
}
function caseExponent() {
  return state.psiExponent==="all"?"all":Number(state.psiExponent);
}
function isTotalList() {
  return state.mode==="total"&&["0","1","2"].includes(state.psiExponent);
}
function isTotalGraph() {
  return state.mode==="total"&&!isTotalList();
}
function caseRows() {
  if(isTotalList())return state.totalTool?
    BenchRanks.cases(state.run,state.diagnostics,state.metric,state.totalTool):[];
  if(!state.firstTool||!state.tool)return [];
  return BenchRanks.pairs(state.run,state.diagnostics,state.metric,
    state.direction,state.firstTool,state.tool).map(row=>
    ({...row,psi:BenchSubjects.casePsi(row.delta,caseExponent())}));
}
function currentRows() {
  const query=el("search").value.trim().toLowerCase();
  const total=isTotalList();
  const outcome=el(total?"measurementFilter":"outcomeFilter").value;
  const rows=caseRows().filter(row=>{
    if(!row.id.toLowerCase().includes(query) &&
       !(row.detail?.family||"").toLowerCase().includes(query))return false;
    if(outcome==="all")return true;
    if(total){
      if(outcome==="failure")return failedArm(row.detail,state.totalTool);
      return outcome==="available"?!row.unavailable:row.unavailable;
    }
    if(outcome==="floor")return state.metric==="score" &&
      row.detail?.floor_ok===false;
    return outcome===classify(row);
  });
  rows.sort((a,b)=>{
    const sort=state.sort;
    const value=x=>sort==="id"?x.id:x[sort];
    const left=value(a),right=value(b);
    const cmp=sort==="id"?left.localeCompare(right):
      left===null?right===null?0:1:right===null?-1:left===right?0:left<right?-1:1;
    return state.reverse?-cmp:cmp;
  });
  state.rows=rows;
  return rows;
}
function failedArm(detail,tool) {
  const failures=detail?.failures;
  return Array.isArray(failures)?failures.includes(tool):Boolean(failures?.[tool]>0);
}
function classify(row) {
  if(row.unavailable) {
    const failures=row.detail?.failures;
    const affected=Array.isArray(failures)
      ?failures.includes(state.firstTool)||failures.includes(state.tool)
      :failures&&(failures[state.firstTool]>0||failures[state.tool]>0);
    return affected?"failure":"unavailable";
  }
  if(row.delta===0)return "tie";
  return row.delta>0?"win":"loss";
}
function metricOptions() {
  const select=el("diagnosticMetric");
  const catalog=state.diagnostics?.metric_catalog||{};
  const keys=["weighted_covered_alignment_score","covered_alignment_score","score","seconds",
    ...Object.keys(catalog)].filter((k,i,a)=>a.indexOf(k)===i);
  const groups=new Map(BenchRanks.categories.map(g=>[g,[]]));
  for(const key of keys) {
    const info=BenchRanks.definition(key,catalog,state.run);
    if(info?.competitive)groups.get(info.category).push([key,info.label]);
  }
  const markup=[...groups].filter(([,items])=>items.length).map(([group,items])=>
    '<optgroup label="'+esc(group)+'">'+items.map(([key,label])=>
      '<option value="'+esc(key)+'">'+esc(label)+'</option>').join("")+'</optgroup>').join("");
  if(select.dataset.metricMarkup!==markup){select.innerHTML=markup;select.dataset.metricMarkup=markup;}
  if(!BenchRanks.definition(state.metric,catalog,state.run)?.competitive){
    state.metric="score";state.direction="higher";
  }
  select.value=state.metric;
  const order=el("singleDirection");
  order.value=state.direction;
}
function preferredDirection(key) {
  const suggested=BenchRanks.definition(key,state.diagnostics?.metric_catalog,state.run)
    ?.direction;
  return suggested==="lower"?"lower":"higher";
}

function syncUrl() {
  if(!state.run)return;
  const params=new URLSearchParams();
  params.set("run",state.run.id);
  params.set("versions",state.selectedVersions.join(","));
  params.set("mode",state.mode);
  if(state.totalTool)params.set("assembler",state.totalTool);
  params.set("metric",state.metric==="score"?"uncovered_alignment":
    state.metric==="seconds"?"runtime":state.metric);
  params.set("order",state.direction);
  if(state.firstTool)params.set("first",state.firstTool);
  if(state.tool)params.set("competitor",state.tool);
  if(el("search").value)params.set("search",el("search").value);
  params.set("psi_r",state.psiExponent);
  params.set("subjects",selectedSubjects().map(({key,direction})=>
    key+":"+direction).join(","));
  history.replaceState(null,"","?"+params.toString());
}

function drawOverview() {
  const run=state.run;
  const progress=BenchOverview.counts(run);
  const totals=run.tools.reduce((acc,tool)=>{
    const p=progress[tool]||{};
    acc.expected+=Number(p.expected||run.expected_sample_count||run.sample_count||0);
    acc.finished+=Number(p.finished||0);
    acc.failed+=Number(p.failed||0);
    return acc;
  },{expected:0,finished:0,failed:0});
  el("runSelect").value=run.id;
  const status=el("runStatus");
  status.textContent=(totals.finished<totals.expected?"Incomplete":"Complete")+
    " · "+totals.finished+"/"+totals.expected+" executions"+
    (totals.failed?" · "+totals.failed+" failed":"");
  status.className=totals.finished<totals.expected?"status-partial":"status-neutral";
  el("runCohort").textContent=(run.expected_sample_count||run.sample_count)+
    " cases · "+run.tools.length+" assemblers";
  const note=BenchOverview.notice(state.data,run);
  const published=state.data.published_at;
  el("globalNotice").textContent=(note||"No outstanding scheduled work reported.")+
    (published?" Updated "+new Date(published).toLocaleString()+".":"");
  el("benchmarkStatus").hidden=false;
}

function comparisonGraph(selected,numeric,r) {
  const report=state.run.dominance_matrix||{};
  const snapshot=state.diagnostics?.run_id===state.run.id?state.diagnostics:null;
  const chosen=selected[0],candidates=[];
  for(const a of state.run.tools)for(const b of state.run.tools){
    if(a===b)continue;
    const result=BenchSubjects.evaluate(report,a,b,selected,snapshot,state.run);
    const entry=result.entries.find(e=>e.key===chosen.key);
    const moment=numeric?BenchSubjects.moment(entry,r,{run:state.run,snapshot,a,b}):null;
    const wins=numeric?moment?.value>0:BenchSubjects.winner(BenchSubjects.observedVerdict(result),
      BenchSubjects.observedVerdict(BenchSubjects.evaluate(report,b,a,selected,snapshot,state.run)))>0;
    if(wins)candidates.push({from:a,to:b,strength:numeric?moment.value:1,
      value:numeric?moment.value:null,paired:entry?.paired||0});
  }
  return BenchTransitive.order(state.run.tools,candidates);
}
function drawCompare() {
  const info=metricInfo();
  const means=BenchRanks.summary(state.run,state.diagnostics,state.metric,state.direction);
  const paired=state.psiExponent!=="1";
  const graph=paired?comparisonGraph([primarySubject()],true,Number(state.psiExponent)):null;
  const ranking=paired?BenchTransitive.list(graph,means):means;
  const valid=ranking.filter(x=>x.mean!==null);
  const cap=Math.max(Number.MIN_VALUE,...valid.map(x=>Math.abs(x.mean)));
  el("comparisonContext").textContent=paired?
    "Mean ("+info.unit+") · ordered by Ψ("+state.psiExponent+")":
    "Mean ("+info.unit+")";
  el("comparisonContext").title=paired?
    "Rank numbers are levels in the retained comparison graph. Equal levels do not imply equal performance; different levels need not be comparable. Unconnected assemblers have no rank. Bars show untransformed means.":"";

  el("comparisonChart").innerHTML=ranking.map(row=>{
    const incomplete=BenchOverview.coverage(state.run,row.tool,row.observed);
    const geometry=BenchRanks.barGeometry(row.mean,cap);
    return '<button type="button" class="bar-line rank-trigger" data-tool="'+
    esc(row.tool)+'" aria-pressed="'+(row.tool===state.totalTool)+'" aria-label="Show '+esc(toolLabel(row.tool))+
    ' '+esc(info.label)+' distribution">'+
    '<span class="bar-name">'+(row.rank??'—')+'. '+
    toolLabelHtml(row.tool)+'</span>'+
    '<span class="bar-track"><span class="bar-fill '+
    (row.tool===state.totalTool?"":"other")+'" style="left:'+
    geometry.left.toFixed(3)+'%;width:'+geometry.width.toFixed(3)+'%"></span></span>'+
    '<span class="bar-value">'+(row.mean===null?"—":metricValue(row.mean,5))+'</span>'+
    '<span class="bar-count">'+esc(incomplete)+'</span>'+
    '</button>';
  }).join("");
  el("comparisonChart").querySelectorAll("button[data-tool]").forEach(button=>
    button.addEventListener("click",()=>{
      if(state.totalTool!==button.dataset.tool){el("caseDetails").open=false;state.casePage=0;}
      state.totalTool=button.dataset.tool;
      state.distributionTool=state.totalTool;
      drawCompare();drawTable();syncUrl();
    }));
  drawDistribution();

}
function drawExactProfiles(tool) {
  const holder=el("exactProfileChart");
  const cases=(state.run.samples||[]).map(s=>s.exact_profiles?.[tool])
    .filter(p=>p&&Array.isArray(p.full_span)&&Array.isArray(p.inner_70)
      &&p.full_span.length&&p.inner_70.length);
  if(!state.metric.startsWith("exact_coverage") || !cases.length) {
    holder.hidden=true;
    return;
  }
  const length=64, means=[Array(length).fill(0),Array(length).fill(0)];
  const tracks=["full_span","inner_70"];
  for(const item of cases) {
    tracks.forEach((track,index)=>{
      const data=item[track];
      for(let i=0;i<length;i++) {
        const val=data[Math.min(data.length-1,Math.floor(
          (i+.5)*data.length/length))];
        if(Number.isFinite(val)&&val>=0)means[index][i]+=val;
      }
    });
  }
  means.forEach(track=>track.forEach((v,i)=>track[i]=v/cases.length));
  const top=12,bottom=185,left=60,right=704;
  const max=Math.max(1,...means.flat())*1.06;
  const x=i=>left+i*(right-left)/(length-1);
  const y=v=>bottom-v/max*(bottom-top);
  const curves=means.map((array,index)=>
    '<path class="exact-profile '+(index?"inner":"full")+'" d="'+
    array.map((v,i)=>(i?"L":"M")+x(i).toFixed(1)+","+
      y(v).toFixed(1)).join(" ")+'"></path>').join("");
  holder.innerHTML='<h4>Exact-read coverage along the final consensus</h4>'+
    '<svg viewBox="0 0 735 220" role="img" aria-label="'+
    esc("Mean exact full-span and interior coverage profiles for "+
      cases.length+" measured "+toolLabel(tool)+" cases")+'">'+
    '<line class="distribution-axis" x1="'+left+'" x2="'+right+
    '" y1="'+bottom+'" y2="'+bottom+'"/>'+curves+
    '<text x="'+left+'" y="208">Start</text>'+
    '<text x="'+right+'" y="208" text-anchor="end">End</text>'+
    '</svg><p class="distribution-legend">'+cases.length+
    ' cases · mean depth across relative sequence position · '+
    '<span class="profile-full">Full read</span> · '+
    '<span class="profile-inner">Interior (70-nt ends excluded)</span></p>';
  holder.hidden=false;
}

function drawDistribution() {
  const tool=state.distributionTool, panel=el("distributionPanel");
  if(!tool || !state.run.tools.includes(tool)) {
    panel.hidden=true;
    return;
  }
  const info=metricInfo();
  const readings=BenchRanks.measurements(
    state.run,state.diagnostics,state.metric,tool);
  const values=readings.flatMap(row=>
    Array.from({length:Math.min(400,row.weight)},()=>row.value));
  const result=BenchDistribution.model(values);
  const label=toolLabel(tool);
  el("distributionTitle").textContent=label;
  el("distributionSummary").textContent="";
  panel.hidden=false;
  drawExactProfiles(tool);
  document.querySelectorAll("#comparisonChart button[data-tool]").forEach(
    button=>button.setAttribute("aria-pressed",String(button.dataset.tool===state.totalTool)));
  const holder=el("distributionChart");
  if(!result.n) {
    holder.textContent="No measurements for this assembler.";
    return;
  }
  const key=rangeKey("total",state.metric,tool);
  holder.innerHTML='<div class="range-chart"></div><div class="range-host"></div>';
  const chart=holder.querySelector(".range-chart");
  const render=range=>drawTotalHistogram(chart,BenchDistribution.windowModel(values,result,range),info,label,result.n);
  render(distributionWindows.get(key)||null);
  BenchRange.mount(holder.querySelector(".range-host"),[result],render,distributionWindows.get(key),
    range=>{if(range)distributionWindows.set(key,range);else distributionWindows.delete(key);});
}

function drawTotalHistogram(holder,result,info,label,total) {
  const left=65,right=705,top=14,bottom=220;
  const height=bottom-top, width=right-left;
  const maxDensity=Math.max(1e-12,
    ...result.bins.map(x=>x.density),
    ...result.curve.map(x=>x.y))*1.12;
  const [min,max]=result.range;
  const x=v=>left+(v-min)/(max-min)*width;
  const y=v=>bottom-v/maxDensity*height;
  const bars=result.bins.map(bin=>
    '<rect x="'+x(bin.from).toFixed(2)+'" y="'+y(bin.density).toFixed(2)+
    '" width="'+Math.max(0,x(bin.to)-x(bin.from)-.75).toFixed(2)+
    '" height="'+Math.max(0,bottom-y(bin.density)).toFixed(2)+
    '" class="distribution-bin"><title>'+bin.count+
    ' cases · '+BenchRange.format(bin.from)+' to '+BenchRange.format(bin.to)+'</title></rect>').join("");
  const density=result.curve.length?
    '<path class="distribution-kde" d="'+result.curve.map((p,i)=>
      (i?"L":"M")+x(p.x).toFixed(2)+","+y(p.y).toFixed(2)).join(" ")+'"></path>':"";
  const ticks=[min,(min+max)/2,max].map(v=>
    '<text x="'+x(v).toFixed(2)+'" y="243" text-anchor="middle">'+
    esc(BenchRange.format(v))+'</text>').join("");
  holder.innerHTML=
    (result.n<total?'<p class="range-count">'+result.n+'/'+total+' values in range</p>':'')+
    '<svg viewBox="0 0 735 263" role="img" aria-label="'+
    esc(label+" "+info.label+" histogram and kernel density estimate")+'">'+
    '<line x1="'+left+'" x2="'+right+'" y1="'+bottom+'" y2="'+bottom+
    '" class="distribution-axis"/>'+bars+density+ticks+
    '<text x="15" y="117" transform="rotate(-90 15 117)" text-anchor="middle">Probability density</text>'+
    '<text x="385" y="258" text-anchor="middle">'+esc(info.unit)+'</text></svg>';
}

function drawDiagnostics() {
  const info=metricInfo();
  const ranking=BenchRanks.summary(state.run,state.diagnostics,
    state.metric,state.direction);
  const panel=el("diagnosticExplanation");
  const wasOpen=panel.dataset.metric===state.metric&&panel.querySelector("details")?.open;
  panel.dataset.metric=state.metric;
  panel.innerHTML=
    '<div class="metric-explanation-head"><h3>'+esc(info.label)+'</h3>'+
    '<span>'+esc(info.unit)+'</span></div>'+
    '<p>'+esc(info.description)+'</p>'+
    '<p class="subtle">'+ranking.reduce((n,r)=>n+Number(r.observed>0),0)+' of '+ranking.length+
    ' assemblers have measurements in this run.</p>'+
    '<details class="metric-method"'+(wasOpen?' open':'')+'><summary>How is this calculated?</summary>'+
    (info.method?'<p>'+esc(info.method)+'</p>':'')+
    '<dl><dt>Calculation / basis</dt><dd>'+esc(info.denominator)+'</dd>'+
    '<dt>Source</dt><dd>'+esc(info.stage)+'</dd>'+
    '<dt>Unit</dt><dd>'+esc(info.unit)+'</dd></dl></details>';
}

function drawTable() {
  const rows=currentRows(),total=isTotalList();
  const info=metricInfo(),r=caseExponent();
  const exponent=r===Infinity?"∞":r==="all"?"All":String(r);
  const suffix=info?.unit==="seconds"?" s":"";
  const chosen=total?state.totalTool:state.firstTool&&state.tool;
  el("redCaseHeading").hidden=total;
  el("psiCaseHeading").hidden=total;
  el("firstColumn").classList.toggle("assembler-blue",!total);
  el("firstColumn").innerHTML=(chosen?toolLabelHtml(total?state.totalTool:state.firstTool):"Assembler")+' <span>↕</span>';
  el("secondColumn").innerHTML=(chosen&&!total?toolLabelHtml(state.tool):"Assembler")+' <span>↕</span>';
  el("psiColumn").innerHTML='Ψ('+infinityMarkup(esc(exponent))+') <span>↕</span>';
  const section=el("caseDetails").closest("section");
  section.hidden=!chosen;
  el("caseContext").textContent="";
  el("exportCsv").disabled=!chosen;
  const all=caseRows().length;
  el("caseSummaryCount").textContent=chosen?"("+all+")":"";
  const pages=Math.max(1,Math.ceil(rows.length/CASE_PAGE_SIZE));
  state.casePage=Math.min(state.casePage,pages-1);
  el("casePrev").disabled=state.casePage===0;
  el("caseNext").disabled=state.casePage>=pages-1;
  el("casePage").textContent=(state.casePage+1)+" / "+pages;
  const start=state.casePage*CASE_PAGE_SIZE;
  const pageRows=rows.slice(start,start+CASE_PAGE_SIZE);
  el("resultRows").innerHTML=pageRows.map(row=>{
    const tone=row.psi>0?"assembler-blue":row.psi<0?"assembler-red":"neutral";
    const value=row.psi===null?"N/A":r==="all"?
      (row.psi>0?"YES":row.psi<0?"NO":"0"):fmtPsi(row.psi);
    return '<tr tabindex="0" role="button" data-alias="'+esc(row.id)+
      '" aria-label="Inspect '+esc(row.id)+'">'+
      '<td class="cell-title">'+esc(row.id)+'</td>'+
      '<td class="number">'+na(row.first)+(Number.isFinite(row.first)?suffix:"")+'</td>'+
      (total?'':'<td class="number">'+na(row.rival)+(Number.isFinite(row.rival)?suffix:"")+'</td>'+
      '<td class="number '+tone+'">'+infinityMarkup(esc(value))+'</td>')+'</tr>';
  }).join("")||'<tr><td colspan="'+(total?2:4)+'">'+(chosen?"No matching measurements.":total?"Select an assembler in the ranking.":"Select an assembler pair in the matrix.")+'</td></tr>';
  el("resultCount").textContent=chosen?
    (rows.length?(start+1)+"–"+(start+pageRows.length)+" of "+rows.length:"0 results"):"";
  el("resultsTable").querySelectorAll("tr[data-alias]").forEach(node=>{
    const show=()=>showDetail(rows.find(row=>row.id===node.dataset.alias));
    node.addEventListener("click",show);
    node.addEventListener("keydown",event=>{
      if(["Enter"," "].includes(event.key)){event.preventDefault();show();}
    });
  });
}

function showDetail(row) {
  if(!row)return;
  const dialog=el("sampleDialog"),detail=row.detail;
  const a=isTotalList()?state.totalTool:state.firstTool,b=isTotalList()?null:state.tool;
  el("sampleDialogTitle").textContent=row.id+" · All recorded metrics";
  const failures=Array.isArray(detail?.failures)?detail.failures:Object.keys(detail?.failures||{}).filter(key=>detail.failures[key]>0);
  const provenance=detail?.family?" · Family: "+detail.family:"";
  const floor=detail?.floor_ok===null||detail?.floor_ok===undefined
    ?"unresolved":detail.floor_ok?"met":"not met";
  el("sampleDialogSummary").textContent=toolLabel(a)+(b?" vs "+toolLabel(b):"")+provenance+(detail?.floor_ok!==undefined?" · Historical alignment floor: "+floor:"")+
    " · Failed arms: "+(failures.length?failures.join(", "):"none")+".";
  el("sampleDialogMetrics").innerHTML=BenchViews.sampleTable(
    state.run,state.diagnostics,row.id,a,b);
  if(!dialog.open)dialog.showModal();
}

function drawProvenance() {
  const r=state.run;
  const fields=[["Run",r.id],["Source commit",r.source_commit],
    ["Samples",String(r.sample_count)]];
  if(r.archive) {
    fields.push(["Execution manifest SHA256",r.archive.manifest_sha256],
      ["Execution results SHA256",r.archive.results_sha256],
      ["Source attestation SHA256",r.archive.source_attestation_sha256]);
  }
  for(const [label,key] of [["Manifest SHA256","manifest_sha256"],
    ["HXB2 cohort SHA256","cohort_manifest_sha256"],
    ["Benchmark source SHA256","source_manifest_sha256"],
    ["Result SHA256","results_sha256"],
    ["Proof SHA256","certificate_sha256"],
    ["Diagnostic SHA256","diagnostic_sha256"]]) {
    if(r[key])fields.push([label,r[key]]);
  }
  const inventory=r.micall_fork_provenance?.images||{};
  const roster=new Map((r.roster||[]).map(item=>[item.id,item]));
  const identities=state.imageIds?.identities||{};
  const builds=state.imageIds?.builds||{};
  // Identity-keyed lookup: a tool can carry different identities across runs,
  // and several tools can share one image ID. The receipt SHA stays internal.
  const resolveId=receipt=>{
    const record=receipt&&identities[receipt];
    return record?.status==="verified"?record.container_image_id:null;
  };
  const buildLinks=r.tools?.length?
    '<section class="dedicated-builds"><h3>Assembler builds</h3>'+
    '<div class="table-scroll provenance-scroll"><table class="dedicated-table"><thead><tr>'+
    '<th>Assembler</th><th>Branch</th>'+
    '<th>Commit</th><th>Container image ID</th></tr></thead><tbody>'+
    r.tools.map(name=>{
      const provenance=roster.get(name)?.provenance||{};
      // Use the recorded source identity when no adapter commit is present.
      const adapter=provenance.source_commit||provenance.adapter_commit;
      const build=builds[name];
      const item=inventory[name]||{
        source_branch:provenance.source_branch,
        source_commit:adapter,
        source_url:provenance.source_url||(/^[a-f0-9]{40}$/.test(adapter||"")?
          "https://github.com/ottojung/MiCall/tree/"+adapter:null),
        image_sha256:provenance.image_sha256||r.images?.[name]
      };
      const branch=item.source_branch||(inventory[name]?
        "Common source commit (not dedicated)":"—");
      const commit=item.source_commit?
        (item.source_url?'<a target="_blank" rel="noopener noreferrer" href="'+
          esc(item.source_url)+'">'+esc(item.source_commit)+'</a>':
          esc(item.source_commit)):"—";
      const measured=(roster.get(name)?.cases||[]).length>0;
      // A verified standalone build may precede cohort admission. Never
      // replace an already measured image identity with a different build.
      const buildReceipt=!measured&&build?.status==="build-only"&&
        resolveId(build.image_sha256)===build.container_image_id?
        build.image_sha256:null;
      const receipt=item.image_sha256||buildReceipt;
      const imageId=item.container_image_id||resolveId(receipt);
      const marker=buildReceipt&&!measured&&receipt===buildReceipt?
        ' <span class="build-only-note" title="Standalone build evidence; no measured cases in this cohort">build evidence</span>':"";
      const tip=receipt?' title="Receipt identity (SHA256): '+esc(receipt)+'"':"";
      return '<tr><th scope="row">'+toolLabelHtml(name)+marker+'</th>'+
        '<td>'+esc(branch)+'</td><td>'+commit+
        '</td><td class="code-hash"'+tip+'>'+
        (esc(imageId)||"Not recorded")+(item.overlay?
          '<br><small>Mounted binary: '+esc(item.artifact_sha256)+'</small>':"")+'</td></tr>';
    }).join("")+'</tbody></table></div></section>':
    '<p class="hint">Assembler build details unavailable.</p>';
  el("provenanceContent").innerHTML='<div class="provenance-box"><dl>'+fields.map(([k,v])=>
    '<dt>'+esc(k)+'</dt><dd>'+esc(v)+'</dd>').join("")+
    '</dl></div>'+buildLinks+BenchVersionHistory.render(state.versions,state.selectedVersions);
}

function drawSubjectControls() {
  const catalog=state.diagnostics?.metric_catalog||{};
  const groups=new Map(BenchRanks.categories.map(g=>[g,[]]));
  const keys=[["alignment","score"],["runtime","seconds"],
    ...Object.keys(catalog).map(k=>[k,k])];
  for(const [key,metric] of keys) {
    const info=BenchRanks.definition(metric,catalog,state.run);
    if(!info?.competitive)continue;
    groups.get(info.category).push({key,label:info.label,direction:info.direction,
      description:info.description});
  }
  const chosen=new Map([...el("dominanceSubjects").querySelectorAll("input:checked")]
    .map(node=>[node.value,node.closest(".subject-option")
      .querySelector("select")?.value]));
  el("dominanceSubjects").innerHTML='<legend>Additional dominance requirements</legend>'+[...groups].filter(([,items])=>items.length).map(([group,items])=>
    '<div class="subject-group" data-subject-group="'+esc(group)+'">'+
    '<h3>'+esc(group)+'</h3><div class="subject-options">'+
    items.map(subject=>{
      const isCore=subject.key==="alignment"||subject.key==="runtime";
      const dir=chosen.get(subject.key)||subject.direction;
      const checked=chosen.has(subject.key);
      return '<div class="subject-option" data-subject-label="'+
        esc((subject.label+" "+subject.description).toLowerCase())+'">'+
        '<label title="'+esc(subject.description)+'"><input type="checkbox" value="'+
        esc(subject.key)+'"'+(checked?' checked':'')+'>'+
        '<span>'+esc(subject.label)+'</span></label>'+
        (isCore?'<span class="subject-direction">Respectively '+(dir==="higher"?"higher":"lower")+' is better</span>':
        '<select aria-label="Preference for '+esc(subject.label)+'" title="User-selected comparison preference; never a biological proof">'+
        [['unspecified','No direction'],['higher','Higher preferred'],['lower','Lower preferred']].map(([value,label])=>
          '<option value="'+value+'"'+(dir===value?' selected':'')+'>'+label+'</option>').join("")+
        '</select>')+'</div>';
    }).join("")+'</div></div>'
  ).join("");
  el("dominanceSubjects").querySelectorAll("input[type=checkbox]").forEach(node=>
    node.addEventListener("change",()=>{
      drawMode();syncSubjectCount();syncUrl();
    }));
  el("dominanceSubjects").querySelectorAll("select").forEach(node=>
    node.addEventListener("change",()=>{
      drawMode();syncUrl();
    }));
  filterSubjects();
}
function selectedSubjects() {
  const catalog=state.diagnostics?.metric_catalog||{};
  return [...el("dominanceSubjects").querySelectorAll("input:checked")]
    .filter(node=>node.value!==primarySubject().key)
    .map(node=>{
      const key=node.value;
      const core=key==="alignment"||key==="runtime";
      return {key,label:core?(key==="alignment"?"Uncovered alignment (MiCall)":"MiCall runtime")
        :catalog[key]?.label||key,
        direction:core?(key==="alignment"?"higher":"lower")
          :node.closest(".subject-option").querySelector("select").value};
    });
}
function syncSubjectCount() {
  const total=selectedSubjects().length;
  el("subjectsCount").textContent=total+" selected";
}
function filterSubjects() {
  const query=el("subjectSearch").value.trim().toLowerCase();
  el("dominanceSubjects").querySelectorAll(".subject-option").forEach(node=>{
    const checkbox=node.querySelector("input");
    checkbox.disabled=checkbox.value===primarySubject().key;
    if(checkbox.disabled)checkbox.checked=false;
    node.hidden=checkbox.disabled||(query!==""&&!node.dataset.subjectLabel.includes(query));
  });
  el("dominanceSubjects").querySelectorAll(".subject-group").forEach(node=>{
    node.hidden=![...node.querySelectorAll(".subject-option")]
      .some(item=>!item.hidden);
  });
  syncSubjectCount();
}
function pairProofStatus(entry) {
  if(!entry?.paired)return "No paired data";
  const status=["dominates","does-not-dominate","unresolved"].includes(entry.status)?
    entry.status:entry.subset?.status;
  return ({dominates:"Yes","does-not-dominate":"No",unresolved:"Undetermined"})[status]||"Undetermined";
}
function proofReason(entry) {
  if(!entry?.paired)return "No comparable measurements.";
  const proof=entry.proof||entry.subset?.proof;
  const status=pairProofStatus(entry);
  if(!proof)return "No all-r result available.";
  if(proof.kind==="exact-single-observation")
    return proof.sign>0?"The single difference is positive.":"The single difference is nonpositive.";
  if(status==="Yes"){
    if(entry.observed?.losses===0&&entry.observed?.gains>0)
      return "All differences are nonnegative, with at least one positive.";
    if(proof.certificate==="normalized_monotone_interval_bounds")
      return "Interval bounds establish Ψ(r) > 0 for every r ≥ 0.";
    if(proof.positive_all_nonnegative===true)
      return "The all-r test establishes Ψ(r) > 0 for every r ≥ 0.";
    return "Strict positivity for all r ≥ 0.";
  }
  if(status==="No"){
    const witness=proof.negative_witness_r;
    if(Number.isFinite(witness))return "Nonpositive Ψ at r = "+fmt(witness,6)+".";
    const failed=[0,1,2].find(r=>Number.isFinite(proof["psi"+r])&&proof["psi"+r]<=0);
    if(failed!==undefined)return "Ψ("+failed+") = "+fmtPsi(proof["psi"+failed])+" ≤ 0.";
    if(Array.isArray(proof.zeros_nonnegative)&&proof.zeros_nonnegative.length)
      return "Ψ equals zero at r = "+proof.zeros_nonnegative.slice(0,4).map(r=>fmt(r,6)).join(", ")+".";
    if(proof.psi_at_positive_infinity==="-inf"||
       (typeof proof.psi_at_positive_infinity==="number"&&proof.psi_at_positive_infinity<0))
      return "Ψ is negative for sufficiently large r.";
    return "The all-r test found a nonpositive value.";
  }
  return "The available test does not establish or refute strict positivity.";
}
function proofMarkup(result,reverse,a,b) {
  return '<p class="proof-definition">A dominates B when Ψ(r) &gt; 0 for every real r ≥ 0, using their comparable cases.</p>'+
    '<div class="proof-metrics">'+result.entries.map((entry,i)=>{
      const other=reverse.entries[i],statusA=pairProofStatus(entry),statusB=pairProofStatus(other);
      const row=(tool,status,e,color)=>'<tr><th scope="row" class="'+color+'">'+
        toolLabelHtml(tool)+'</th><td>'+esc(status)+'</td><td>'+esc(proofReason(e))+'</td></tr>';
      const moments=[0,1,2].filter(r=>String(r)!==state.psiExponent).map(r=>{
        const moment=BenchSubjects.moment(entry,r,{run:state.run,snapshot:state.diagnostics,a,b});
        return '<div><dt>Ψ('+r+')</dt><dd>'+infinityMarkup(esc(fmtPsi(moment.value)))+'</dd></div>';
      }).join("");
      return '<section class="proof-metric"><h4>'+esc(entry.label)+'</h4>'+
        (i?'<p class="subtle">'+(entry.paired||0)+'/'+(entry.expected??"—")+' comparable cases</p>':'')+
        '<table class="proof-table"><thead><tr><th>Assembler</th><th>Dominates</th><th>Reason</th></tr></thead><tbody>'+
        row(a,statusA,entry,"assembler-blue")+row(b,statusB,other,"assembler-red")+
        '</tbody></table>'+(moments?'<div class="proof-moment-row"><span class="subtle">'+toolLabelHtml(a)+' advantage:</span>'+
        '<dl class="proof-moments" aria-label="Other Ψ values for '+esc(toolLabel(a))+'">'+moments+'</dl></div>':'')+'</section>';
    }).join("")+'</div>';
}
function syncPsiControls(numeric, additional) {
  el("psiExponent").value=state.psiExponent;
  el("dominanceLegend").hidden=state.mode!=="pairwise"||numeric;
  el("momentLegend").hidden=state.mode!=="pairwise"||!numeric;
  document.querySelectorAll("[data-exponent]").forEach(button=>{
    button.setAttribute("aria-pressed",String(button.dataset.exponent===state.psiExponent));
  });
  el("exponentMode").textContent=additional?
    "All-r on every selected metric.":({all:"Strict dominance",0:"Mean sign",
    1:"Mean paired difference",2:"Mean signed squared difference",Infinity:"Eventual sign"})[state.psiExponent];
}
function drawDominance() {
  const holder=el("dominanceMatrix"), details=el("dominanceDetails");
  const oldPair=[state.firstTool,state.tool];
  const oldExtraOpen=details.querySelector(".extra-plots")?.open;
  details.classList.add("is-empty");
  const report=state.run.dominance_matrix||{};
  const additional=selectedSubjects();
  const chosen=primarySubject();
  const selected=[chosen,...additional];
  const numeric=state.psiExponent!=="all"&&!additional.length;
  syncSubjectCount();
  syncPsiControls(numeric,additional.length);
  const tools=(Array.isArray(report.tools)&&report.tools.length
    ?report.tools.filter(t=>state.run.tools.includes(t))
    :state.run.tools).filter(t=>state.run.tools.includes(t));
  const matrixTools=tools.length?tools:state.run.tools;
  const snapshot=state.diagnostics?.run_id===state.run.id
    ?state.diagnostics:null;
  const r=numeric?Number(state.psiExponent):null;
  const exponentLabel=r===Infinity?"∞":r;
  el("dominanceContext").textContent="";
  const transitive=isTotalGraph();
  holder.hidden=transitive;
  el("transitivePanel").hidden=!transitive;
  if(!transitive)holder.innerHTML='<table class="psi-matrix" style="--matrix-columns:'+matrixTools.length+'"><thead><tr><th>BLUE ↓ / RED →</th>'+
    matrixTools.map(tool=>'<th scope="col">'+toolLabelHtml(tool)+'</th>').join("")+
    '</tr></thead><tbody>'+
    matrixTools.map(a=>'<tr><th scope="row">'+toolLabelHtml(a)+'</th>'+
      matrixTools.map(b=>{
        if(a===b)return '<td class="dom-self">—</td>';
        const result=BenchSubjects.evaluate(report,a,b,selected,snapshot,state.run);
        const verdict=BenchSubjects.observedVerdict(result);
        const evidence=BenchSubjects.evidence(result);
        const reverse=numeric?null:BenchSubjects.observedVerdict(
          BenchSubjects.evaluate(report,b,a,selected,snapshot,state.run));
        const winner=numeric?0:BenchSubjects.winner(verdict,reverse);
        const shortLabel=winner>0?"YES":winner<0||verdict.label==="NO"?"NO":"—";
        const moment=numeric?BenchSubjects.moment(
          result.entries.find(e=>e.key===chosen.key),r,{run:state.run,snapshot,a,b}):null;
        const number=moment?.value;
        const numberClass=number==null?"psi-unavailable":
          number>0?"psi-positive":number<0?"psi-negative":"psi-zero";
        const label=numeric?(number==null?"—":fmtPsi(number)):shortLabel;
        const style=numeric?"psi-number "+numberClass:
          winner>0?"psi-positive":winner<0?"psi-negative":"psi-zero";
        const meaning=numeric?"Ψ("+exponentLabel+") for "+chosen.label+
          ": "+(number==null?"numeric value unavailable":fmtPsi(number))+
          "; "+(moment?.paired||0)+" paired cases":
          (winner>0?a+" dominates "+b:winner<0?b+" dominates "+a:
          verdict.label==="NO"?"Row dominance refuted; column dominance not established":
      "Neither direction demonstrated strict dominance on all selected metrics")+
          " · On available pairs — row: "+verdict.label+"; column: "+reverse.label;
        return '<td class="'+esc(style)+'"><button type="button" data-dominates-a="'+
          esc(a)+'" data-dominates-b="'+esc(b)+'" aria-pressed="'+
          (a===state.firstTool&&b===state.tool)+'" title="'+
          esc(meaning)+(evidence.description?' · Observed: '+
          esc(evidence.description):'')+'" aria-label="'+
          esc(a)+' versus '+esc(b)+': '+esc(meaning)+'"><span class="dom-verdict">'+
          infinityMarkup(esc(label))+'</span></button></td>';
      }).join("")+'</tr>').join("")+'</tbody></table>';
  const graphHolder=el("transitiveGraph"),discardedHolder=el("discardedEdges");
  if(transitive){
    const graph=comparisonGraph(selected,numeric,r);
    graphHolder.innerHTML=BenchTransitive.markup(graph,toolLabel,fmtPsi,numeric,[state.firstTool,state.tool]);
    el("transitiveEmpty").hidden=graph.edges.length>0;
    el("discardedComparisons").hidden=!graph.discarded.length;
    el("discardedCount").textContent="("+graph.discarded.length+")";
    discardedHolder.innerHTML=graph.discarded.map(e=>'<button class="discarded-edge" type="button" data-dominates-a="'+esc(e.from)+
      '" data-dominates-b="'+esc(e.to)+'" aria-pressed="'+(state.firstTool===e.from&&state.tool===e.to)+'">'+
      toolLabelHtml(e.from)+' → '+toolLabelHtml(e.to)+(numeric?' · '+infinityMarkup(esc(fmtPsi(e.value))):"")+'</button>').join("");
  }
  const roots=transitive?[graphHolder,discardedHolder]:[holder];
  details.textContent="";details.hidden=true;
  el("mathematicalEvidence").hidden=true;
  el("proofContent").textContent="";
  const targets=roots.flatMap(root=>[...root.querySelectorAll("[data-dominates-a]")]);
  targets.forEach(button=>{
    button.addEventListener("click",()=>{
      details.classList.remove("is-empty");details.hidden=false;
      targets.forEach(target=>target.setAttribute("aria-pressed","false"));
      button.setAttribute("aria-pressed","true");
      const a=button.dataset.dominatesA,b=button.dataset.dominatesB;
      const result=BenchSubjects.evaluate(report,a,b,selected,snapshot,state.run);
      const reverse=BenchSubjects.evaluate(report,b,a,selected,snapshot,state.run);
      const samePair=state.firstTool===a&&state.tool===b;
      const sameOld=oldPair[0]===a&&oldPair[1]===b;
      const wasExtraOpen=samePair&&(details.querySelector(".extra-plots")?.open??(sameOld&&oldExtraOpen));
      if(!samePair){el("caseDetails").open=false;el("proofDetails").open=false;state.casePage=0;}
      details.innerHTML=BenchViews.matrixPlots(state.run,state.diagnostics,[chosen],a,b,result.entries)+
        (additional.length?'<details class="extra-plots"'+(wasExtraOpen?' open':'')+
          '><summary>Additional distributions ('+additional.length+')</summary>'+
          BenchViews.matrixPlots(state.run,state.diagnostics,additional,a,b,result.entries,true)+'</details>':'');
      BenchViews.bindRanges(details,state.run,state.diagnostics,selected,a,b,
        subject=>rangeKey("pairwise",subject.key,a,b),distributionWindows);
      el("proofContent").innerHTML=proofMarkup(result,reverse,a,b);
      el("mathematicalEvidence").hidden=false;
      state.firstTool=a;state.tool=b;
      drawTable();syncUrl();
    });
    if(button.namespaceURI==="http://www.w3.org/2000/svg"){
      button.addEventListener("keydown",event=>{
        if(event.key==="Enter"||event.key===" "){event.preventDefault();button.dispatchEvent(new Event("click"));}
      });
    }
  });
  const active=targets.find(button=>button.dataset.dominatesA===state.firstTool&&button.dataset.dominatesB===state.tool);
  if(active)active.dispatchEvent(new Event("click"));
  else {
    el("proofDetails").open=false;
    if(transitive){state.firstTool=null;state.tool=null;el("caseDetails").open=false;state.casePage=0;}
  }
}

function drawMode() {
  const list=isTotalList();
  el("totalPanel").hidden=!list;
  el("pairwisePanel").hidden=list;
  el("totalMode").setAttribute("aria-pressed",String(state.mode==="total"));
  el("pairwiseMode").setAttribute("aria-pressed",String(state.mode==="pairwise"));
  el("totalFilter").hidden=!list;
  el("pairwiseFilter").hidden=list;
  if(list){
    syncPsiControls(true,0);
    el("mathematicalEvidence").hidden=true;
    el("proofDetails").open=false;
    drawCompare();
  }else drawDominance();
  drawTable();
}
function switchMode(mode) {
  if(mode===state.mode||!state.run)return;
  const pinned=el("metricControls").getBoundingClientRect().top<=0;
  state.mode=mode;
  el("caseDetails").open=false;state.casePage=0;
  state.sort="id";state.reverse=false;
  el("sampleDialog").close();
  drawMode();syncUrl();
  if(pinned)el("metricWorkspace").scrollIntoView({block:"start"});
}

function render() {
  const run=state.run;
  const roster=Array.isArray(run.tools)?run.tools:[];
  if(!roster.length) {
    el("loadError").hidden=false;
    el("loadError").textContent="Selected dataset has no assembler roster.";
    return;
  }
  if(!roster.includes(state.firstTool)||!roster.includes(state.tool)||
      state.firstTool===state.tool){state.firstTool=null;state.tool=null;}
  if(!roster.includes(state.totalTool)){state.totalTool=null;state.distributionTool=null;}
  el("runSelect").value=run.id;
  metricOptions();
  filterSubjects();
  el("outcomeFilter").querySelector('[value="floor"]').disabled=
    state.metric!=="score";
  if(state.metric!=="score"&&el("outcomeFilter").value==="floor")
    el("outcomeFilter").value="all";
  drawOverview();
  drawMode();
  drawDiagnostics();
  drawProvenance();
  syncUrl();
}

/* Cohort rosters are data-defined. Former experimental rows, if present in a
   published run or separate file, are ordinary roster members in that cohort. */

function exportCsv() {
  const info=metricInfo(),r=caseExponent(),total=isTotalList();
  if(total?!state.totalTool:!state.firstTool||!state.tool)return;
  const header=total?["alias",state.totalTool+"_"+state.metric,"metric_unit"]:
    ["alias",state.firstTool+"_"+state.metric,state.tool+"_"+state.metric,
      "psi","psi_exponent","metric_unit","numeric_preference"];
  const csv=x=>'"'+String(x??"").replace(/"/g,'""')+'"';
  const rows=[header.map(csv).join(",")].concat(state.rows.map(row=>
    (total?[row.id,row.first,info.unit]:
      [row.id,row.first,row.rival,r==="all"&&row.psi!==null?
      (row.psi>0?"YES":row.psi<0?"NO":"0"):row.psi,state.psiExponent,
      info.unit,state.direction]).map(csv).join(",")));
  const href=URL.createObjectURL(new Blob([rows.join("\n")+"\n"],
    {type:"text/csv"}));
  const link=document.createElement("a");
  link.href=href;
  link.download=state.run.id+"-"+state.metric+(total?"-"+state.totalTool:"-psi-"+state.psiExponent)+".csv";
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(href);
}

// Native dialog backdrops retarget pointer events to the dialog itself.
// Check coordinates too, so clicking internal padding is not dismissal.
function bindBackdropDismiss(dialog) {
  const outside=event=>{
    const rect=dialog.getBoundingClientRect();
    return event.target===dialog&&(event.clientX<rect.left||event.clientX>=rect.right||
      event.clientY<rect.top||event.clientY>=rect.bottom);
  };
  let startedOutside=false;
  dialog.addEventListener("pointerdown",event=>{startedOutside=outside(event);});
  dialog.addEventListener("pointercancel",()=>{startedOutside=false;});
  dialog.addEventListener("click",event=>{
    if(startedOutside&&outside(event)&&dialog.open)dialog.close();
    startedOutside=false;
  });
  dialog.addEventListener("close",()=>{startedOutside=false;});
}

function selectRun(base, requested=null) {
  state.baseRun=base;
  state.versions=BenchVersionHistory.catalog(state.assemblerEvidence,base,state.imageIds?.identities);
  const valid=new Set(state.versions.map(v=>v.id));
  state.selectedVersions=requested===null?BenchVersionHistory.defaults(state.versions,base):
    [...new Set(requested)].filter(id=>valid.has(id));
  if(!state.selectedVersions.length)state.selectedVersions=BenchVersionHistory.defaults(state.versions,base);
  state.run=BenchVersionHistory.project(base,state.versions,state.selectedVersions);
}
function bind() {
  el("provenanceContent").addEventListener("change",event=>{
    const box=event.target.closest("input[data-version]");
    if(!box)return;
    const selection=new Set(state.selectedVersions);
    if(box.checked)selection.add(box.dataset.version);
    else selection.delete(box.dataset.version);
    if(!selection.size){box.checked=true;return;}
    distributionWindows.clear();
    state.selectedVersions=[...selection];
    state.run=BenchVersionHistory.project(state.baseRun,state.versions,state.selectedVersions);
    state.casePage=0;
    render();
  });
  document.querySelectorAll("dialog").forEach(bindBackdropDismiss);
  el("psiInfoButton").addEventListener("click",()=>el("psiInfoDialog").showModal());
  el("psiInfoClose").addEventListener("click",()=>el("psiInfoDialog").close());
  el("totalMode").addEventListener("click",()=>switchMode("total"));
  el("pairwiseMode").addEventListener("click",()=>switchMode("pairwise"));
  const refreshCases=()=>{state.casePage=0;drawTable();};
  el("measurementFilter").addEventListener("change",refreshCases);
  el("casePrev").addEventListener("click",()=>{state.casePage--;drawTable();});
  el("caseNext").addEventListener("click",()=>{state.casePage++;drawTable();});
  el("metricInfoButton").addEventListener("click",()=>el("metricInfoDialog").showModal());
  el("metricInfoClose").addEventListener("click",()=>el("metricInfoDialog").close());
  document.querySelectorAll("[data-exponent]").forEach(button=>button.addEventListener("click",()=>{
    el("psiExponent").value=button.dataset.exponent;
    el("psiExponent").dispatchEvent(new Event("change"));
  }));
  el("sampleDialogClose").addEventListener("click",()=>el("sampleDialog").close());
  el("distributionClose").addEventListener("click",()=>{
    state.distributionTool=null;
    el("distributionPanel").hidden=true;
  });
  el("runSelect").addEventListener("change",()=>{
    distributionWindows.clear();
    selectRun(state.data.runs.find((r)=>r.id===el("runSelect").value));
    state.firstTool=null;state.tool=null;state.totalTool=null;state.distributionTool=null;
    el("caseDetails").open=false;state.casePage=0;
    el("search").value="";
    el("outcomeFilter").value="all";
    el("measurementFilter").value="all";
    el("sampleDialog").close();render();
  });
  el("diagnosticMetric").addEventListener("change",()=>{
    state.metric=el("diagnosticMetric").value;
    state.direction=preferredDirection(state.metric);
    state.sort="id";state.reverse=false;
    el("sampleDialog").close();
    render();
  });
  el("singleDirection").addEventListener("change",()=>{
    state.direction=el("singleDirection").value;
    render();
  });
  el("psiExponent").addEventListener("change",()=>{
    const wasList=isTotalList();
    state.psiExponent=el("psiExponent").value;
    if(wasList!==isTotalList()){
      el("caseDetails").open=false;el("proofDetails").open=false;state.casePage=0;
      state.sort="id";state.reverse=false;
      el("sampleDialog").close();
    }
    drawMode();syncUrl();
  });
  el("subjectSearch").addEventListener("input",filterSubjects);
  el("selectSubjects").addEventListener("click",()=>{
    el("dominanceSubjects").querySelectorAll("input[type=checkbox]")
      .forEach(node=>{if(!node.disabled)node.checked=true;});
    drawMode();syncSubjectCount();syncUrl();
  });
  el("clearSubjects").addEventListener("click",()=>{
    el("dominanceSubjects").querySelectorAll("input[type=checkbox]")
      .forEach(node=>{node.checked=false;});
    drawMode();syncSubjectCount();syncUrl();
  });
  el("outcomeFilter").addEventListener("change",refreshCases);
  el("search").addEventListener("input",()=>{refreshCases();syncUrl();});
  el("exportCsv").addEventListener("click",exportCsv);
  document.querySelectorAll("th button[data-sort]").forEach((button)=>
    button.addEventListener("click",()=>{
      state.reverse=state.sort===button.dataset.sort?!state.reverse:false;
      state.sort=button.dataset.sort;refreshCases();
    }));
}

function runOptions() {
  el("runSelect").innerHTML=state.data.runs.map((r)=>
    '<option value="'+esc(r.id)+'">'+
    (r.archive?"Earlier · ":"")+esc(r.title)+'</option>').join("");
  el("runSelect").disabled=false;
}
async function main() {
  bind();
  try {
    const snapshot=await BenchBranchData.load();
    state.data=await snapshot.get("runs.json");
    const history=await snapshot.get("history.json");
    if(history.schema!=="ivanka.assembler-bench.execution-history.v1"||
       !Array.isArray(history.runs)) {
      throw new Error("Unsupported execution history");
    }
    state.data.runs.push(...history.runs);
    state.diagnostics=await snapshot.get("mapping-diagnostics.json");
    state.imageIds=await snapshot.get("container-image-ids.json");
    state.assemblerEvidence=await snapshot.get("assembler-evidence.json");
    if(!Array.isArray(state.data?.runs)||!state.data.runs.length)
      throw new Error("Unsupported or missing public data");
    runOptions();
    const params=new URLSearchParams(location.search);
    const latest=state.data.runs.find(r=>r.cohort==="combined")||
      state.data.runs[0];
    selectRun(state.data.runs.find((r)=>r.id===params.get("run"))||latest,
      params.has("versions")?params.get("versions").split(","):null);
    const requested=params.get("metric")||params.get("diagnostic")||params.get("psi_metric");
    state.metric=requested==="runtime"?"seconds":
      requested==="uncovered_alignment"?"score":requested==="alignment"||!requested?(state.run.weighted_alignment_revision?"weighted_covered_alignment_score":"score"):requested;
    state.direction=["higher","lower"].includes(params.get("order"))
      ?params.get("order"):preferredDirection(state.metric);
    state.mode=params.get("mode")==="pairwise"||(!params.has("mode")&&
      (params.has("first")||params.has("psi_r")||params.has("psi_metric")))?"pairwise":"total";
    state.totalTool=params.get("assembler");
    state.distributionTool=state.totalTool;
    state.firstTool=params.get("first");
    state.tool=params.get("competitor");
    el("search").value=params.get("search")||"";
    state.psiExponent=["all","0","1","2","Infinity"].includes(params.get("psi_r"))
      ?params.get("psi_r"):"1";
    drawSubjectControls();
    const selected=params.get("subjects");
    if(selected!==null) {
      const options=[...el("dominanceSubjects").querySelectorAll("input[type=checkbox]")];
      options.forEach(node=>{node.checked=false;});
      selected.split(",").forEach(token=>{
        const separator=token.lastIndexOf(":");
        if(separator<0)return;
        const key=token.slice(0,separator),direction=token.slice(separator+1);
        if(!["higher","lower","unspecified"].includes(direction))return;
        const node=options.find(item=>item.value===key);
        if(!node)return;
        node.checked=true;
        const dropdown=node.closest(".subject-option").querySelector("select");
        if(dropdown)dropdown.value=direction;
      });
    }
    render();
  } catch(error) {
    el("loadError").hidden=false;
    el("loadError").textContent="Couldn't load the results: "+error.message;
  }
}
main();
