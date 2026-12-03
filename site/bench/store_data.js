"use strict";
/* Public, credential-free reads of a single content-addressed snapshot.
   The production URL is deliberately unset until live Skrynia CORS and
   authenticated publication have been verified. No query-string override. */
const BenchStoreData = (() => {
  const manifestUrl = null;
  const SCHEMA = "ivanka.assembler-bench.store.v1";
  const MAX_CHUNK = 4 * 1024 * 1024;
  const MAX_DECODED = 512 * 1024 * 1024;
  const MAX_CHUNKS = 256;
  const names = ["runs.json", "history.json", "mapping-diagnostics.json",
    "assembler-evidence.json", "container-image-ids.json",
    "live-fork-attestation.json", "resource-policy.json"];
  const hex = /^[0-9a-f]{64}$/;
  const prefixPattern = /^ivanka_bench_[0-9a-f]{32}$/;
  const positive = x => Number.isSafeInteger(x) && x > 0;
  async function hash(bytes) {
    const digest = await crypto.subtle.digest("SHA-256", bytes);
    return Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2,"0")).join("");
  }
  function checkManifest(manifest, prefix) {
    if (!prefixPattern.test(prefix) || manifest?.schema !== SCHEMA ||
        !manifest.assets || Object.keys(manifest.assets).length !== names.length) {
      throw new Error("Invalid benchmark store manifest");
    }
    for (const name of names) {
      const asset = manifest.assets[name];
      if (!asset || asset.encoding !== "gzip" || !positive(asset.bytes) ||
          asset.bytes > MAX_DECODED || !hex.test(asset.sha256) ||
          !Array.isArray(asset.chunks) || !asset.chunks.length ||
          asset.chunks.length > MAX_CHUNKS) {
        throw new Error("Invalid benchmark store asset: " + name);
      }
      for (const part of asset.chunks) {
        if (!part || !hex.test(part.sha256) || part.key !== prefix + "." + part.sha256 ||
            !positive(part.bytes) || part.bytes > MAX_CHUNK) {
          throw new Error("Invalid benchmark store chunk: " + name);
        }
      }
    }
    return manifest;
  }
  async function open(url, fetcher=fetch) {
    const address = new URL(url);
    if (address.protocol !== "https:" || address.username || address.password ||
        address.search || address.hash) {
      throw new Error("Invalid benchmark store URL");
    }
    const prefix = address.pathname.split("/").pop();
    if (!prefixPattern.test(prefix)) throw new Error("Invalid benchmark store key");
    async function read(target) {
      const response = await fetcher(target, {cache:"no-store", credentials:"omit", redirect:"error"});
      if (!response.ok) throw new Error("Benchmark store HTTP " + response.status);
      return response;
    }
    const manifest = checkManifest(await (await read(address.href)).json(), prefix);
    return {
      async response(name) {
        if (!names.includes(name)) throw new Error("Unknown benchmark asset");
        const asset = manifest.assets[name], parts = [];
        for (const part of asset.chunks) {
          const target = new URL(part.key, address);
          const bytes = await (await read(target.href)).arrayBuffer();
          if (bytes.byteLength !== part.bytes || await hash(bytes) !== part.sha256) {
            throw new Error("Benchmark chunk integrity failure: " + name);
          }
          parts.push(bytes);
        }
        const stream = new Blob(parts).stream().pipeThrough(new DecompressionStream("gzip"));
        // Bound decompressed size before buffering or parsing a possibly corrupt object.
        const reader = stream.getReader(), decoded = [];
        let total = 0;
        try {
          while (true) {
            const {done,value} = await reader.read();
            if (done) break;
            total += value.byteLength;
            if (total > asset.bytes) throw new Error("Benchmark asset size mismatch: " + name);
            decoded.push(value);
          }
        } finally {
          await reader.cancel().catch(()=>{});
          reader.releaseLock();
        }
        const bytes = await new Blob(decoded).arrayBuffer();
        if (total !== asset.bytes || await hash(bytes) !== asset.sha256) {
          throw new Error("Benchmark asset integrity failure: " + name);
        }
        return new Response(bytes,{headers:{"Content-Type":"application/json"}});
      }
    };
  }
  return {manifestUrl,open,checkManifest};
})();
if(typeof module!=="undefined")module.exports=BenchStoreData;
