"""Fail-closed validation of pairwise evidence and public mapping densities."""
import json
import math
import re

from .public_metrics import CATALOG, SCHEMA as DIAGNOSTIC_SCHEMA
from .public_psi import public_matrix
from .metric_explanations import INFO

SHA = re.compile(r"^[a-f0-9]{64}$")


def check_matrices(report):
    """Recompute all-r proofs from public measurements, tool-neutrally."""
    for run in report["runs"]:
        from .public_validation import check_weighted
        check_weighted(run)
        rebuilt = public_matrix(run)
        if run.get("dominance_matrix") != rebuilt:
            raise ValueError("pairwise PSI matrix differs from independent proof")
        if (rebuilt["tools"] != run["tools"]
                or any("eligib" in key.lower() or "qualif" in key.lower()
                       for key in rebuilt)):
            raise ValueError("public matrix is incomplete or carries policy")


def _check_mapping_snapshot_body(source, snapshot, run, sample):
    # ``run`` is run metadata without samples; ``sample`` is the single
    # measured sample when the snapshot carries one case, else None. The
    # caller resolves both so streaming validation never retains the run.
    from .metric_catalog_kernel import catalog as kernel_catalog
    # A signed snapshot carries exactly one published catalogue vintage.
    # Accept only an exact vintage or the full current catalogue, never a
    # partial mix.
    catalog_keys = set(snapshot.get("metric_catalog", {}))
    from .uncovered_publication import DIAGNOSTICS, WEIGHT_DIAGNOSTICS, REVISION
    from .metric_catalog_read import catalog as read_catalog
    from .metric_catalog_read import explanations as read_explanations
    from .current_mapping import catalog
    current_catalog = catalog()
    old_read_catalog = read_catalog(legacy=True)
    from .metric_catalog_likelihood import catalog as likelihood_catalog, explanations as likelihood_explanations
    from .metric_catalog_kmer import catalog as kmer_catalog
    from .metric_catalog_kmer import explanations as kmer_explanations
    from .metric_catalog_abundance import catalog as abundance_catalog
    from .metric_catalog_abundance import explanations as abundance_explanations
    from .metric_catalog_continuity import catalog as continuity_catalog
    from .metric_catalog_continuity import explanations as continuity_explanations
    from .metric_catalog_paired import catalog as paired_catalog
    from .metric_catalog_paired import explanations as paired_explanations
    from .metric_catalog_paired_v3 import catalog as paired_v3_catalog
    # The v2 families retain prior wording. Admit one exact prior revision
    # (in any semantic vintage key set), never a mix of prior and current
    # wording.
    prior_text = {**continuity_explanations(legacy_description=True),
                  **paired_explanations(legacy_description=True),
                  **kmer_explanations(legacy_description=True),
                  **abundance_explanations(legacy_description=True)}
    prior_text_catalog = {
        key: ({**value, "description": prior_text[key][0],
               "denominator": prior_text[key][1]}
              if key in prior_text else value)
        for key, value in current_catalog.items()}

    def _prior_text(cat):
        return {key: prior_text_catalog[key] if key in prior_text_catalog
                else value for key, value in cat.items()}
    # Exact and abundance likelihood have several published wording
    # revisions. Admit each precise revision, never a mix.
    exact_prior_text = likelihood_explanations(prior_description=True)
    exact_model_text = likelihood_explanations(revision="model_constants")
    abundance_prior_text = abundance_explanations(revision="rigor_audit")

    def _wording(cat, text):
        return {key: ({**value, "description": text[key][0],
                       "denominator": text[key][1]}
                      if key in text else value)
                for key, value in cat.items()}

    def _exact_prior(cat):
        return _wording(cat, exact_prior_text)

    def _exact_model(cat):
        return _wording(cat, exact_model_text)

    def _abundance_prior(cat):
        return _wording(cat, abundance_prior_text)
    junction_keys = {key for key in continuity_catalog()
                     if key.endswith("junction_supported_fraction")}
    v3_keys = set(paired_v3_catalog())
    # The paired v3 values are the newest addition. Every older vintage
    # predates them, so subtract them first; then the junction value, the
    # next-newest addition, whose older vintages likewise predate it. This
    # keeps each previously signed catalogue exactly as it was.
    pre_v3_full = set(CATALOG) - v3_keys
    pre_junction_full = pre_v3_full - junction_keys
    prior_uniform_full = pre_junction_full - {
        key for key in abundance_catalog()
        if key.endswith("abundance_uniform_mean_pair_nll")}
    prior_paired_full = prior_uniform_full - set(paired_catalog())
    prior_continuity_full = prior_paired_full - set(continuity_catalog())
    prior_exact_full = prior_continuity_full - set(abundance_catalog())
    pre_kmer_full = prior_exact_full - set(kmer_catalog())
    prior_read_full = prior_exact_full - set(likelihood_catalog())
    legacy_full = prior_read_full | set(old_read_catalog)
    previous_full = prior_read_full - set(read_catalog())
    uncovered_keys = previous_full - set(WEIGHT_DIAGNOSTICS)
    previous_keys = uncovered_keys - set(DIAGNOSTICS)
    legacy_keys = previous_keys - set(kernel_catalog())
    if run and run.get("weighted_alignment_revision"):
        allowed_catalogs = (previous_full, prior_read_full, pre_kmer_full, prior_exact_full, prior_continuity_full, prior_paired_full, prior_uniform_full, pre_junction_full, pre_v3_full, set(CATALOG), legacy_full)
    elif run and run.get("alignment_revision") == REVISION:
        allowed_catalogs = (uncovered_keys, previous_full, prior_read_full, pre_kmer_full, prior_exact_full, prior_continuity_full, prior_paired_full, prior_uniform_full, pre_junction_full, pre_v3_full, set(CATALOG), legacy_full)
    else:
        allowed_catalogs = (legacy_keys, previous_keys, uncovered_keys, previous_full, prior_read_full, pre_kmer_full, prior_exact_full, prior_continuity_full, prior_paired_full, prior_uniform_full, pre_junction_full, pre_v3_full, set(CATALOG), legacy_full)
    if (snapshot.get("schema") != DIAGNOSTIC_SCHEMA
            or run is None
            or run.get("hxb2_truth_verified") is not True
            or snapshot.get("status") != "INCOMPLETE"
            or snapshot.get("cases_measured") not in (0, 1)
            or snapshot.get("expected_cases") != run["expected_sample_count"]
            or (snapshot.get("cases_measured") == 1
                and sample is None)
            or (snapshot.get("cases_measured") == 0
                and snapshot.get("sample_alias") is not None)
            or not set(snapshot.get("tools", {}))
            or not set(snapshot.get("tools", {})) <= set(run["tools"])
            or catalog_keys not in allowed_catalogs):
        raise ValueError("unverified or incomplete diagnostic snapshot")
    legacy_info = {**INFO, **read_explanations(legacy=True)}
    legacy_labels = {**CATALOG, **old_read_catalog}
    semantic = any("category" in v or "competitive" in v
                   for v in snapshot["metric_catalog"].values())
    # Build each accepted vintage from the current catalogue so wording is
    # compared exactly; arbitrary descriptions and semantic changes are
    # rejected.
    prior_paired_catalog = {k:v for k,v in current_catalog.items() if k in prior_paired_full}
    prior_exact_catalog = {k:v for k,v in current_catalog.items() if k in prior_exact_full}
    prior_continuity_catalog = {k:v for k,v in current_catalog.items() if k in prior_continuity_full}
    pre_kmer_catalog = {k:v for k,v in current_catalog.items() if k in pre_kmer_full}
    first_exact_catalog = {**_prior_text(prior_exact_catalog), **{
        key: {**current_catalog[key], "description": info[0]}
        for key, info in likelihood_explanations(legacy_description=True).items()}}
    prior_uniform_catalog = {k:v for k,v in current_catalog.items() if k in prior_uniform_full}
    prior_read_catalog = {k:v for k,v in current_catalog.items()
                          if k in prior_read_full}
    # The junction and paired-v3 values were never signed with any prior
    # wording revision, so every non-current semantic vintage excludes
    # both. This restores each vintage to exactly what was published before
    # those additions; the pre-v3 catalogue (with the junction value) is
    # the newest previously signed vintage.
    def _pre_junction(cat):
        return {key: value for key, value in cat.items()
                if key not in junction_keys and key not in v3_keys}
    pre_junction_catalog = _pre_junction(current_catalog)
    pre_v3_catalog = {key: value for key, value in current_catalog.items()
                      if key not in v3_keys}
    # Accepted combinations of key vintage and wording revision: prior v2
    # wording; first exact text; adapter-prefix exact text over each v2
    # vintage; abundance revision over adapter-prefix and model-constant
    # exact text (other v2 families current); current catalogue. No other
    # cross-family mixture is accepted.
    semantic_catalogs = (
        _pre_junction(_prior_text(prior_read_catalog)),
        _pre_junction(first_exact_catalog),
        _pre_junction(_exact_prior(_prior_text(prior_exact_catalog))),
        _pre_junction(_exact_prior(_prior_text(pre_kmer_catalog))),
        _pre_junction(_exact_prior(_prior_text(prior_continuity_catalog))),
        _pre_junction(_exact_prior(_prior_text(prior_paired_catalog))),
        _pre_junction(_exact_prior(_prior_text(prior_uniform_catalog))),
        _pre_junction(_exact_prior(prior_text_catalog)),
        _pre_junction(_abundance_prior(_exact_prior(current_catalog))),
        _pre_junction(_abundance_prior(_exact_model(current_catalog))),
        pre_junction_catalog,
        pre_v3_catalog,
        current_catalog,
    )
    if semantic and snapshot["metric_catalog"] not in semantic_catalogs:
        raise ValueError("incomplete or inconsistent semantic metric catalogue")
    exact_current = _abundance_prior(_exact_prior(current_catalog))
    exact_model_current = _abundance_prior(_exact_model(current_catalog))
    exact_prior = _exact_prior(prior_text_catalog)
    for metric in catalog_keys:
        label, unit = legacy_labels[metric]
        info = legacy_info[metric]
        old = {"label": label, "unit": unit, "description": info[0],
               "denominator": info[1], "stage": info[2], "suggested_direction": info[3]}
        actual = snapshot["metric_catalog"][metric]
        if actual not in (old, current_catalog.get(metric), first_exact_catalog.get(metric),
                          exact_current.get(metric), exact_model_current.get(metric),
                          prior_text_catalog.get(metric), exact_prior.get(metric)):
            raise ValueError("diagnostic unit, category or label drift")
    if snapshot["cases_measured"] == 0:
        if re.search(r"/workspace/|/home/|\.fastq|patient[-_]?id",
                     source.read_text(), re.IGNORECASE):
            raise ValueError("private identifiers leaked into mapping data")
        from .current_mapping import missing_arm
        expected = missing_arm()
        ordered = list(CATALOG)
        if catalog_keys == legacy_full:
            ordered = [k for k in CATALOG if k in previous_full] + list(old_read_catalog)
        expected["values"] = {k: None for k in ordered if k in catalog_keys}
        expected["unavailable"] = [k for k in ordered if k in catalog_keys]
        for name, arm in snapshot["tools"].items():
            if arm != expected:
                raise ValueError(f"{name}: missing mapping case must be null")
        return
    for name, arm in snapshot["tools"].items():
        data = arm.get("values", {})
        for key in WEIGHT_DIAGNOSTICS:
            if data.get(key) is not None and data[key] != sample.get("diagnostics", {}).get(name, {}).get(key):
                raise ValueError("mapping snapshot weighted diagnostic differs from verified case")
        denom = arm.get("denominators", {})
        mapped = denom.get("mapped_primary_records")
        bases = denom.get("mapped_primary_read_bases")
        if (arm.get("status") != "measured"
                or not SHA.fullmatch(arm.get("source_sha256") or "")
                or arm.get("mapping_stage") != "MiCall scratch/temp.sam"
                or type(mapped) is not int or mapped < 1
                or type(bases) is not int or bases < 1):
            raise ValueError(f"{name}: unverified mapping source/denominator")
        for key, val in data.items():
            if key not in catalog_keys or (val is not None and (
                    type(val) not in (int, float)
                    or not math.isfinite(val)
                    or val < 0)):
                raise ValueError(f"{name}: invalid public diagnostic value")
        for key in ("soft_clipped_reads", "soft_clip_events",
                    "soft_clipped_bases", "clipped_read_fraction",
                    "soft_clip_events_per_1000_primary_mapped",
                    "soft_clipped_bases_per_1000_read_bases"):
            if key not in data or data[key] is None:
                raise ValueError(f"{name}: missing mandatory soft clipping")
        reads, events, clipped_bases = (
            data["soft_clipped_reads"], data["soft_clip_events"],
            data["soft_clipped_bases"])
        if not (reads <= mapped and events <= 2*reads
                and clipped_bases <= bases):
            raise ValueError(f"{name}: impossible soft-clip counts")
        if (not math.isclose(data["clipped_read_fraction"], reads/mapped)
                or not math.isclose(
                    data["soft_clip_events_per_1000_primary_mapped"],
                    events/mapped*1000)
                or not math.isclose(
                    data["soft_clipped_bases_per_1000_read_bases"],
                    clipped_bases/bases*1000)):
            raise ValueError(f"{name}: soft-clip density mismatch")
    if re.search(r"/workspace/|/home/|\.fastq|patient[-_]?id",
                 source.read_text(), re.IGNORECASE):
        raise ValueError("private identifiers leaked into public diagnostics")


def _load_mapping_snapshot(site):
    source = site / "data/mapping-diagnostics.json"
    if not source.is_file():
        raise ValueError("missing public mapping/soft-clip metrics")
    return source, json.loads(source.read_text())


def check_mapping_snapshot(site, report):
    source, snapshot = _load_mapping_snapshot(site)
    run = next((r for r in report["runs"]
                if r["id"] == snapshot.get("run_id")), None)
    sample = None
    if run is not None and snapshot.get("cases_measured") == 1:
        sample = next((row for row in run.get("samples", [])
                       if row["alias"] == snapshot.get("sample_alias")), None)
    return _check_mapping_snapshot_body(source, snapshot, run, sample)


def check_mapping_snapshot_spooled(site, spooled):
    """Mapping check over spooled runs without retaining the matched run."""
    source, snapshot = _load_mapping_snapshot(site)
    matched = next((r for r in spooled.runs
                    if r.meta["id"] == snapshot.get("run_id")), None)
    sample = None
    if matched is not None and snapshot.get("cases_measured") == 1:
        sample = next((row for row in matched.iter_samples()
                       if row["alias"] == snapshot.get("sample_alias")), None)
    run = matched.meta if matched is not None else None
    return _check_mapping_snapshot_body(source, snapshot, run, sample)
