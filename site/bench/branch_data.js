"use strict";
/* One public GitHub raw request per page load. All assets are from the same
   signed data-branch snapshot, regardless of concurrent publication. */
const BenchBranchData = (() => {
  const url = "https://raw.githubusercontent.com/ottojung/ivanka/benchmark-data/snapshot.gz";
  const schema = "ivanka.assembler-bench.branch-snapshot.v1";
  const schemaV2 = "ivanka.assembler-bench.branch-snapshot.v2";
  const stage = 1;
  const combinedEncoding = "combined-samples-reference-v1";
  const names = ["runs.json", "history.json", "mapping-diagnostics.json",
    "assembler-evidence.json", "container-image-ids.json",
    "live-fork-attestation.json", "resource-policy.json"];
  const maxDecoded = 512 * 1024 * 1024;
  const maxCompressed = 90 * 1024 * 1024;
  const sha256 = /^[0-9a-f]{64}$/;
  const decoder = new TextDecoder("utf-8", {fatal:true});
  async function limited(stream, limit) {
    const reader=stream.getReader(), parts=[];
    let count=0;
    try {
      while(true) {
        const {done,value}=await reader.read();
        if(done)break;
        count+=value.byteLength;
        if(count>limit)throw new Error("Benchmark snapshot exceeds size limit");
        parts.push(value);
      }
    } finally {
      await reader.cancel().catch(()=>{});
      reader.releaseLock();
    }
    return new Blob(parts);
  }
  /* Rebuild combined rows from the literal source rows. This mirrors the
     Python transport: prefix the alias by cohort and default the family. */
  function expand(runs) {
    const source=new Map();
    for(const run of runs) {
      if(run.cohort!=="real"&&run.cohort!=="synthetic")continue;
      const prefix=run.cohort==="real"?"R-":"S-";
      for(const sample of run.samples) {
        const alias=prefix+sample.alias;
        if(source.has(alias))throw new Error("Duplicate benchmark source alias");
        source.set(alias,sample);
      }
    }
    for(const run of runs) {
      if(run.cohort!=="combined")continue;
      run.samples=run.samples.map(item=>{
        if(typeof item==="string") {
          const origin=source.get(item);
          if(!origin)throw new Error("Unknown combined sample reference");
          return {...origin,alias:item,
                  family:origin.family===undefined?"physical":origin.family};
        }
        if(item&&typeof item==="object"&&!Array.isArray(item))return item;
        throw new Error("Invalid combined sample entry");
      });
    }
    return runs;
  }
  async function load(fetcher=fetch) {
    const response=await fetcher(url,{cache:"no-store",credentials:"omit",redirect:"error"});
    if(!response.ok||!response.body)throw new Error("Benchmark data HTTP "+response.status);
    const compressed=await limited(response.body,maxCompressed);
    const data=await limited(compressed.stream().pipeThrough(new DecompressionStream("gzip")),maxDecoded);
    const bytes=new Uint8Array(await data.arrayBuffer());
    const end=bytes.subarray(0,16385).indexOf(10);
    if(end<0)throw new Error("Invalid benchmark snapshot header");
    const header=JSON.parse(decoder.decode(bytes.subarray(0,end)));
    const v2=header.schema===schemaV2;
    if(!v2&&header.schema!==schema)
      throw new Error("Invalid benchmark snapshot schema");
    if(v2&&header.stage!==stage)
      throw new Error("Unsupported benchmark snapshot stage");
    if(!header.assets||Object.keys(header.assets).length!==names.length)
      throw new Error("Invalid benchmark snapshot schema");
    const entries=new Map();
    let offset=end+1;
    for(const name of names) {
      const entry=header.assets[name];
      if(!entry||!Number.isSafeInteger(entry.bytes)||entry.bytes<=0)
        throw new Error("Invalid benchmark asset: "+name);
      let stored=entry.bytes, check=entry.sha256;
      if(v2&&name==="runs.json") {
        if(entry.encoding!==combinedEncoding||
           !Number.isSafeInteger(entry.transport_bytes)||entry.transport_bytes<=0||
           !sha256.test(entry.transport_sha256))
          throw new Error("Invalid benchmark asset: "+name);
        stored=entry.transport_bytes;
        check=entry.transport_sha256;
      }
      if(!Number.isSafeInteger(stored)||stored<=0||stored>bytes.length-offset||
         !sha256.test(check))
        throw new Error("Invalid benchmark asset: "+name);
      entries.set(name,{entry,offset,stored,check,v2});
      offset+=stored;
    }
    if(offset!==bytes.length)throw new Error("Unexpected benchmark snapshot bytes");
    return {
      async get(name) {
        const item=entries.get(name);
        if(!item)throw new Error("Unknown benchmark asset");
        const view=bytes.subarray(item.offset,item.offset+item.stored);
        const hash=new Uint8Array(await crypto.subtle.digest("SHA-256",view));
        const hex=Array.from(hash,b=>b.toString(16).padStart(2,"0")).join("");
        if(hex!==item.check)throw new Error("Benchmark asset integrity failure: "+name);
        const parsed=JSON.parse(decoder.decode(view));
        /* The logical digest is verified by the Python publisher/reader;
           the browser verifies the exact transported bytes and expands
           deterministically to the same object. */
        if(item.v2&&name==="runs.json")expand(parsed.runs);
        return parsed;
      }
    };
  }
  return {load,url};
})();
if(typeof module!=="undefined")module.exports=BenchBranchData;
