"use strict";
/* A full-domain overview stays fixed while its selected window is re-binned.
 * Selection changes affect only the chart, never rankings or case evidence. */
const BenchRange=(()=>{
  const format=v=>Number.isFinite(v)?Number(v.toPrecision(8)).toString():"—";
  const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
  function mount(holder,models,render,initial,onChange) {
    if(!holder)return;
    const primary=models[0],domain=primary.range;
    if(!domain||!primary.n){render(null);return;}
    const [min,max]=domain,span=max-min;
    if(!Number.isFinite(span)||span<=0){render(null);return;}
    let low=0,high=1,drag=null,queued=false;
    const minimum=1e-6;
    if(initial&&initial.every(Number.isFinite)){
      low=clamp((initial[0]-min)/span,0,1-minimum);
      high=clamp((initial[1]-min)/span,low+minimum,1);
    }
    const panel=document.createElement("div");
    panel.className="range-control";
    panel.innerHTML='<div class="range-heading"><span>Value range</span>'+
      '<output class="range-value"></output><button type="button" class="range-reset">Reset</button></div>'+
      '<svg class="range-overview" viewBox="0 0 735 50" preserveAspectRatio="none" role="group" aria-label="Drag to select a value range">'+
      '<rect class="range-background" x="0" y="0" width="735" height="50" rx="3"/>'+
      '<g class="range-mini-bars"></g>'+
      '<rect class="range-shade range-shade-left" x="0" y="0" height="50"/>'+
      '<rect class="range-shade range-shade-right" y="0" height="50"/>'+
      '<rect class="range-selection" y="1" height="48" fill="none"/>'+
      '<rect class="range-handle range-low" role="slider" tabindex="0" aria-label="Minimum value" y="0" width="14" height="50" rx="3"/>'+
      '<rect class="range-handle range-high" role="slider" tabindex="0" aria-label="Maximum value" y="0" width="14" height="50" rx="3"/>'+
      '</svg>';
    holder.replaceChildren(panel);
    const svg=panel.querySelector("svg"),width=735,output=panel.querySelector("output");
    const left=svg.querySelector(".range-low"),right=svg.querySelector(".range-high");
    const reset=panel.querySelector("button");
    const all=models.slice(1).length?models.slice(1):models;
    const peak=Math.max(1e-12,...all.flatMap(m=>m.bins.map(b=>b.density)));
    const bins=primary.bins;
    svg.querySelector(".range-mini-bars").innerHTML=bins.map((b,i)=>{
      const sorted=all.map((m,j)=>({b:m.bins[i],j})).filter(x=>x.b)
        .sort((a,b)=>b.b.density-a.b.density);
      return sorted.map(({b,j})=>{
        const h=44*b.density/peak;
        return '<rect class="range-mini series-'+(j?"b":"a")+'" x="'+
          (width*(b.from-min)/span).toFixed(4)+'" y="'+(50-h).toFixed(4)+
          '" width="'+Math.max(0,width*(b.to-b.from)/span-.5).toFixed(4)+
          '" height="'+h.toFixed(4)+'"/>';
      }).join("");
    }).join("");
    function values(){return [low===0?min:min+low*span,high===1?max:min+high*span];}
    function refresh(){
      const a=low*width,b=high*width,[lo,hi]=values();
      svg.querySelector(".range-shade-left").setAttribute("width",a);
      const shade=svg.querySelector(".range-shade-right");
      shade.setAttribute("x",b);shade.setAttribute("width",width-b);
      const selection=svg.querySelector(".range-selection");
      selection.setAttribute("x",a);selection.setAttribute("width",b-a);
      left.setAttribute("x",clamp(a-7,0,width-14));
      right.setAttribute("x",clamp(b-7,0,width-14));
      for(const [node,v,lower,upper] of [[left,lo,min,hi],[right,hi,lo,max]]){
        node.setAttribute("aria-valuemin",lower);node.setAttribute("aria-valuemax",upper);
        node.setAttribute("aria-valuenow",v);node.setAttribute("aria-valuetext",format(v));
      }
      output.textContent=format(lo)+" – "+format(hi);
      reset.disabled=low===0&&high===1;
      const range=reset.disabled?null:[lo,hi];
      onChange?.(range);
      if(!queued){
        queued=true;
        requestAnimationFrame(()=>{queued=false;if(holder.isConnected)
          render(low===0&&high===1?null:values());});
      }
    }
    const position=e=>clamp((e.clientX-svg.getBoundingClientRect().left)/
      svg.getBoundingClientRect().width,0,1);
    svg.addEventListener("pointerdown",e=>{
      if(e.button!==0)return;
      const p=position(e),target=e.target;
      let mode=target===left?"low":target===right?"high":
        p>low&&p<high&&(low!==0||high!==1)?"move":"new";
      drag={mode,start:p,low,high,id:e.pointerId};
      svg.setPointerCapture(e.pointerId);
      e.preventDefault();
    });
    svg.addEventListener("pointermove",e=>{
      if(!drag||drag.id!==e.pointerId)return;
      const p=position(e);
      if(drag.mode==="low")low=clamp(p,0,high-minimum);
      else if(drag.mode==="high")high=clamp(p,low+minimum,1);
      else if(drag.mode==="move"){
        const w=drag.high-drag.low;
        low=clamp(drag.low+p-drag.start,0,1-w);high=low+w;
        if(high>1-minimum/100)high=1;
      }else{
        low=clamp(Math.min(p,drag.start),0,1-minimum);
        high=clamp(Math.max(p,drag.start),low+minimum,1);
      }
      refresh();
    });
    const end=e=>{if(drag?.id===e.pointerId)drag=null;};
    svg.addEventListener("pointerup",end);
    svg.addEventListener("pointercancel",end);
    svg.addEventListener("lostpointercapture",end);
    for(const [node,side] of [[left,"low"],[right,"high"]]){
      node.addEventListener("keydown",e=>{
        const delta=(e.shiftKey?.05:.01)*({ArrowLeft:-1,ArrowDown:-1,ArrowRight:1,ArrowUp:1}[e.key]||0);
        if(!delta&&!["Home","End"].includes(e.key))return;
        const v=e.key==="Home"?0:e.key==="End"?1:(side==="low"?low:high)+delta;
        if(side==="low")low=clamp(v,0,high-minimum);
        else high=clamp(v,low+minimum,1);
        e.preventDefault();refresh();
      });
    }
    reset.addEventListener("click",()=>{low=0;high=1;refresh();});
    refresh();
  }
  return {mount,format};
})();
