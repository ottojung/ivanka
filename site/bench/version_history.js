"use strict";
// Historical observations are never fed into the active comparison matrix.
const BenchVersionHistory = (() => {
  const esc = value => String(value ?? "").replace(/[&<>"']/g, c =>
    ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const number = value => Number.isFinite(value) ? value.toLocaleString("en", {
    maximumFractionDigits: 6}) : "N/A";
  function render(evidence, run, identities) {
    if (!Array.isArray(evidence?.assemblers) || !run?.tools) return "";
    const sections = [];
    for (const item of evidence.assemblers) {
      if (!run.tools.includes(item.id)) continue;
      for (const version of item.previous_versions || []) {
        const cases = (version.cases || []).filter(c => run.cohort === "combined" ||
          c.cohort === run.cohort);
        const pilotCases = [
          ...cases.filter(c => c.previous_publication?.kind === "legacy_pilot")
            .map(c => c.previous_publication.case),
          ...(version.pilot_only_cases || []).map(p => p.case)
            .filter(c => run.cohort === "combined" || c.cohort === run.cohort)
        ];
        if (!cases.length && !pilotCases.length) continue;
        const image = identities?.[version.image_sha256];
        const actual = image?.status === "verified" ? image.container_image_id : "Not recorded";
        const passed = cases.filter(c => c.outcome === "success").length;
        sections.push('<details class="version-history"><summary>' +
          esc(item.name || item.id) + " · " + esc(version.image_sha256.slice(0,12)) +
          " · " + passed + "/" + cases.length + " successful</summary>" +
          '<p class="hint">Container image ID: <code>' + esc(actual) +
          '</code> · Receipt: <code>' + esc(version.image_sha256) +
          '</code> · Adapter commit: <code>' + esc(version.adapter_commit) + '</code></p>' +
          '<div class="table-scroll"><table class="dedicated-table"><thead><tr>' +
          '<th>Sample / family</th><th>Outcome</th><th>Alignment</th><th>Runtime (s)</th>' +
          '<th>Failure reason</th></tr></thead><tbody>' + cases.map(c =>
            '<tr><th scope="row">' + esc(c.canonical_alias) + '</th><td>' +
            esc(c.outcome) + '</td><td>' + number(c.score) + '</td><td>' +
            number(c.runtime_seconds) + '</td><td>' + esc(c.failure_reason || "—") +
            '</td></tr>').join("") + '</tbody></table></div>' +
          (pilotCases.length ? '<h4>Previously published pilot observations</h4>' +
            '<p class="hint">Distinct pilot executions; launcher wall time includes setup and cleanup, ' +
            'not comparable in-container runtime.</p><div class="table-scroll">' +
            '<table class="dedicated-table"><thead><tr><th>Sample / family</th>' +
            '<th>Alignment</th><th>Launcher wall time (s)</th></tr></thead><tbody>' +
            pilotCases.map(c => '<tr><th scope="row">' + esc(c.canonical_alias) +
              '</th><td>' + number(c.score) + '</td><td>' + number(c.launcher_seconds) +
              '</td></tr>').join("") + '</tbody></table></div>' : "") + '</details>');
      }
    }
    return sections.length ? '<section><h3>Previous image versions</h3>' +
      '<p class="hint">Earlier measurements are preserved separately and never mixed into the active image comparison. ' +
      '<a href="./data/assembler-evidence.json">Full evidence and diagnostic metrics</a>.</p>' +
      sections.join("") + '</section>' : "";
  }
  return {render};
})();
