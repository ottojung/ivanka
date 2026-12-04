"use strict";
/* Ranked Pairs with conservative simultaneous equal-strength batches.
 * Only direct measured positive comparisons enter the graph. Closure is
 * represented by reachability; reduction never invents an edge or a value. */
const BenchTransitive=(()=>{
  const escape=x=>String(x).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const edgeKey=e=>JSON.stringify([e.from,e.to]);
  function adjacency(nodes,edges) {
    const out=new Map(nodes.map(n=>[n,[]]));
    for(const e of edges)out.get(e.from).push(e.to);
    return out;
  }
  function reachable(out,from,to) {
    const seen=new Set(),stack=[from];
    while(stack.length){
      const n=stack.pop();
      if(n===to)return true;
      if(seen.has(n))continue;
      seen.add(n);stack.push(...out.get(n));
    }
    return false;
  }
  function reduce(nodes,edges) {
    return edges.filter(e=>!reachable(adjacency(nodes,edges.filter(x=>x!==e)),e.from,e.to));
  }
  function order(nodes,comparisons) {
    const roster=new Set(nodes),unique=new Map();
    for(const e of comparisons){
      if(!roster.has(e.from)||!roster.has(e.to)||e.from===e.to||!(e.strength>0))continue;
      const key=edgeKey(e),prev=unique.get(key);
      if(!prev||e.strength>prev.strength)unique.set(key,e);
    }
    const sorted=[...unique.values()].sort((a,b)=>a.strength===b.strength?0:a.strength>b.strength?-1:1);
    const retained=[],discarded=[];
    for(let i=0;i<sorted.length;){
      let j=i+1;
      while(j<sorted.length&&sorted[j].strength===sorted[i].strength)j++;
      const batch=sorted.slice(i,j);
      const combined=adjacency(nodes,[...retained,...batch]);
      // An edge belongs to a cycle iff its head can reach its tail.
      // Reject all new edges on such cycles; never break ties by name/order.
      for(const e of batch){
        if(reachable(combined,e.to,e.from))discarded.push(e);
        else retained.push(e);
      }
      i=j;
    }
    const edges=reduce(nodes,retained);
    return {nodes:[...nodes],edges,retained,discarded};
  }

  function layers(nodes,edges) {
    const out=adjacency(nodes,edges),inc=new Map(nodes.map(n=>[n,[]]));
    for(const e of edges)inc.get(e.to).push(e.from);
    const degree=new Map(nodes.map(n=>[n,inc.get(n).length]));
    const rank=new Map(nodes.map(n=>[n,0])),queue=nodes.filter(n=>degree.get(n)===0);
    for(let i=0;i<queue.length;i++){
      const n=queue[i];
      for(const child of out.get(n)){
        rank.set(child,Math.max(rank.get(child),rank.get(n)+1));
        degree.set(child,degree.get(child)-1);
        if(degree.get(child)===0)queue.push(child);
      }
    }
    if(queue.length!==nodes.length)throw new Error("Transitive graph contains a cycle");
    return {out,inc,rank};
  }
  // Same level does not mean equal performance, and different levels need
  // not be comparable. Give isolated vertices no ordinal rank.
  function list(graph,rows) {
    const {out,inc,rank}=layers(graph.nodes,graph.edges);
    const level=row=>out.get(row.tool).length||inc.get(row.tool).length?rank.get(row.tool)+1:null;
    return rows.map(row=>({...row,rank:level(row)})).sort((a,b)=>
      (a.rank??Infinity)-(b.rank??Infinity)||a.tool.localeCompare(b.tool));
  }

  /* Uniform rank separation and node spacing, independent of edge weight.
   * Barycentric sweeps reduce crossings. Longer rank-spanning links can
   * occur in a non-graded poset. Keep disconnected vertices visible. */
  function layout(nodes,edges) {
    const {out,inc,rank}=layers(nodes,edges);
    const connected=nodes.filter(n=>out.get(n).length||inc.get(n).length);
    const isolated=nodes.filter(n=>!out.get(n).length&&!inc.get(n).length);
    const levels=[];
    for(const n of connected)(levels[rank.get(n)]??=[]).push(n);
    const positions=new Map();
    const orderLevel=(level,neighbors)=>{
      const index=new Map(level.map((n,i)=>[n,i]));
      function mean(n){
        const adjacent=neighbors.get(n);
        return adjacent.length?adjacent.reduce((s,v)=>s+(positions.get(v)??0),0)/adjacent.length:index.get(n);
      }
      level.sort((a,b)=>mean(a)-mean(b)||index.get(a)-index.get(b));
      level.forEach((n,i)=>positions.set(n,i-(level.length-1)/2));
    };
    for(const level of levels)level.forEach((n,i)=>positions.set(n,i-(level.length-1)/2));
    for(let i=0;i<5;i++){
      for(let j=1;j<levels.length;j++)orderLevel(levels[j],inc);
      for(let j=levels.length-2;j>=0;j--)orderLevel(levels[j],out);
    }
    const columns=Math.max(1,...levels.map(x=>x.length),Math.min(5,isolated.length));
    const stepX=180,stepY=104,nodeW=146,nodeH=40,pad=28;
    const width=Math.max(320,columns*stepX+pad*2);
    const pts=new Map();
    levels.forEach((level,r)=>level.forEach(n=>pts.set(n,{x:width/2+positions.get(n)*stepX,y:pad+nodeH/2+r*stepY})));
    const isolateStart=levels.length?pad+nodeH/2+(levels.length-1)*stepY+stepY:pad+nodeH/2;
    isolated.forEach((n,i)=>{
      const row=Math.floor(i/5),length=Math.min(5,isolated.length-row*5);
      pts.set(n,{x:width/2+(i%5-(length-1)/2)*stepX,y:isolateStart+row*68});
    });
    const height=Math.max(100,...[...pts.values()].map(p=>p.y+nodeH/2+pad));
    return {pts,width,height,nodeW,nodeH,isolated};
  }
  function markup(graph,label,format,showValues,selected) {
    const {pts,width,height,nodeW,nodeH,isolated}=layout(graph.nodes,graph.edges);
    const clip=(a,b)=>{
      const dx=b.x-a.x,dy=b.y-a.y;
      const t=Math.min(dx?nodeW/2/Math.abs(dx):Infinity,dy?nodeH/2/Math.abs(dy):Infinity);
      return {x:a.x+dx*t,y:a.y+dy*t};
    };
    const arrows=graph.edges.map(e=>{
      const a=pts.get(e.from),b=pts.get(e.to),p=clip(a,b),q=clip(b,a);
      const x=(p.x+q.x)/2,y=(p.y+q.y)/2;
      const text=showValues?format(e.value):"";
      const description=label(e.from)+" → "+label(e.to)+(text?" · "+text:"")+" · "+e.paired+" comparable cases";
      const path="M"+p.x+","+p.y+" L"+q.x+","+q.y;
      return '<g class="transitive-edge" role="button" tabindex="0" data-dominates-a="'+escape(e.from)+
        '" data-dominates-b="'+escape(e.to)+'" aria-pressed="'+(selected[0]===e.from&&selected[1]===e.to)+
        '" aria-label="'+escape(description)+'"><title>'+escape(description)+'</title>'+
        '<path class="transitive-edge-line" d="'+path+'" marker-end="url(#transitiveArrow)"/>'+
        '<path class="transitive-hit" d="'+path+'"/>'+
        (text?'<text class="transitive-edge-label" x="'+x+'" y="'+(y-5)+'" text-anchor="middle">'+escape(text)+'</text>':'')+'</g>';
    }).join("");
    const vertices=graph.nodes.map(n=>{
      const p=pts.get(n),name=label(n);
      return '<g class="transitive-node'+(isolated.includes(n)?' isolated':'')+'"><title>'+escape(name)+'</title>'+
        '<rect x="'+(p.x-nodeW/2)+'" y="'+(p.y-nodeH/2)+'" width="'+nodeW+'" height="'+nodeH+'" rx="7"/>'+
        '<text x="'+p.x+'" y="'+(p.y+4)+'" text-anchor="middle">'+escape(name)+'</text></g>';
    }).join("");
    return '<svg class="transitive-svg" xmlns="http://www.w3.org/2000/svg" role="group" aria-label="Transitive assembler order, better to worse" viewBox="0 0 '+width+' '+height+
      '" width="'+width+'" height="'+height+'"><defs><marker id="transitiveArrow" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0 0 L7 3.5 L0 7 Z"/></marker></defs>'+
      arrows+vertices+'</svg>';
  }
  return {order,reduce,reachable,adjacency,layers,list,layout,markup};
})();
if(typeof module!=="undefined")module.exports=BenchTransitive;
