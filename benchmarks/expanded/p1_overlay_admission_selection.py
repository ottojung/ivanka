"""Extend a pinned ordinary selection with explicitly replayed overlay witnesses.

Overlay admission is evidence of reconstructability only. Its composite
identity must not be substituted for an OCI image or a formal benchmark arm.
"""
import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import subprocess

from benchmarks.assembler_bench import branch_data, version_publication as v
from . import p1_admission_inventory as ordinary
from . import p1_overlay_witness_proposal as proposal
from .p1_full464_controller import DEFAULT_DATA

SCHEMA = "ivanka.p1.overlay-admission-selection.v2"
KIND = "development_overlay"
# Explicit reviewed historical source/artifact mapping. A matching hash in an
# arbitrary signed document is not a general build-attestation protocol.
PROMOTION = {
    "source_commit": "0a8c65dc524a2987502948edfec5d48a3b04b9bc",
    "artifact_sha256": "06ae86cb03c1fcae0b8f5ff82de198d0d7ecaf1b91cf9f4c741ddfa07f3db576",
    "native_sha256": "7dc496c83c1cf1cf23506a2be8a0a845fed9bab8dbbb518a9d34fc59a813f566",
    "promotion_commit": "c86b2eaa1edd2f54428924424e30d54115a28b24",
    "document": "docs/bench/p1-combined-memory-development-champion-20261206.md",
    "document_sha256": "37cdd7eb48053765b8b4fe1649e30e5c37133392173c0e50187e700c8f35e118",
}
require = v.require


def signed_commit(repository, commit):
    result = subprocess.run(["git", "-C", str(repository), "verify-commit", "--raw", commit],
                            capture_output=True, check=True)
    require(any(line.split()[2:3] == [branch_data.SIGNER.encode()]
                for line in result.stderr.splitlines()
                if line.startswith(b"[GNUPG:] VALIDSIG ")),
            "unexpected source attestation signer")


def artifact_attestation(repository, source, artifact):
    """Rebind a historical signed promotion, not a fabricated build receipt."""
    require((source, artifact) == (PROMOTION["source_commit"], PROMOTION["artifact_sha256"]),
            "overlay artifact lacks reviewed source attestation")
    repository = Path(repository)
    require(repository.is_absolute() and repository.resolve() == repository
            and repository.is_dir(), "noncanonical source repository")
    for commit in (source, PROMOTION["promotion_commit"]):
        signed_commit(repository, commit)
    raw = subprocess.check_output(["git", "-C", str(repository), "show",
                                   PROMOTION["promotion_commit"]+":"+PROMOTION["document"]])
    require(v.digest(raw) == PROMOTION["document_sha256"]
            and all(PROMOTION[key].encode() in raw for key in
                    ("source_commit", "artifact_sha256", "native_sha256")),
            "signed promotion document differs")
    return {**PROMOTION, "kind": "historical_signed_promotion",
            "contemporaneous_build_receipt": False}


def spec_paths(spec):
    require(set(spec) == {"proposal_path", "proposal_sha256", "publication_registry",
                         "snapshot_repository", "source_repository"},
            "unexpected overlay source specification")
    for key in ("proposal_path", "publication_registry", "snapshot_repository",
                "source_repository"):
        path = Path(spec[key])
        require(path.is_absolute() and path.resolve() == path, "noncanonical overlay source path")
    require(v.HEX.fullmatch(spec["proposal_sha256"]), "invalid overlay proposal pin")
    return spec


def replay_source(spec, base_path, base_pin, parent, original):
    spec_paths(spec)
    stored = v.pinned(spec["proposal_path"], spec["proposal_sha256"])
    require(stored["schema"] == proposal.SCHEMA and stored["selection_sha256"] == base_pin,
            "overlay proposal does not bind base selection")
    rebuilt = proposal.build(selection_path=Path(base_path), selection_pin=base_pin,
        original=original, parent=parent, registry=Path(spec["publication_registry"]),
        request_pin=stored["publication_request_sha256"],
        snapshot_commit=stored["snapshot"]["commit"],
        snapshot_repository=Path(spec["snapshot_repository"]))
    require(rebuilt == stored, "overlay proposal differs from independent replay")
    return rebuilt


def replacement(record, base_row, spec, attestation):
    """Convert only the admission input choice; preserve the composite proof."""
    require(record["review_candidate"] is True and record["selection_status"] == "outstanding"
            and base_row["status"] == "outstanding" and not base_row["original_witnesses"]
            and record["parent"] == base_row["parent"]
            and record["tool"] == "ivanka" and record["kind"] == "overlay"
            and record["formal_comparison_eligible"] is False
            and record["admission"]["pass"] is True
            and record["source_commit"] == attestation["source_commit"]
            and record["artifact_sha256"] == attestation["artifact_sha256"],
            "not an independently replayed overlay admission candidate")
    plan = v.pinned(record["development_plan_path"], record["development_plan_sha256"])
    require(plan["calibration_plan_sha256"] == record["calibration_plan_sha256"],
            "overlay calibration plan differs")
    return {"witness_kind": KIND, "case": record["case"], "depth": record["depth"],
            "input_sha256": record["input_sha256"], "sha256": record["candidate_sha256"],
            "candidate_manifest_sha256": record["candidate_manifest_sha256"],
            "plan_sha256": record["calibration_plan_sha256"],
            "calibration_plan_path": plan["calibration_plan_path"], "tool": "ivanka",
            "output_sha256": record["admission"]["output_sha256"],
            "terminal_sha256": record["terminal_sha256"],
            "evidence_root": record["evidence_root"], "truths": record["admission"]["truths"],
            "overlay": {k: record[k] for k in ("source_commit", "artifact_sha256",
                       "base_image_sha256", "version_identity", "development_plan_path",
                       "development_plan_sha256", "diagnostic_sha256")},
            "proposal_sha256": spec["proposal_sha256"], "source_attestation": attestation,
            "formal_comparison_eligible": False}


def extend(base, base_path, base_pin, sources, *, parent, original):
    require(base["schema"] == ordinary.SCHEMA and base["cohort_adopted"] is False
            and base["p1_pass"] is False and sources, "expected ordinary unadopted selection")
    specs = sorted((spec_paths(dict(s)) for s in sources), key=lambda s: s["proposal_sha256"])
    require(len({s["proposal_sha256"] for s in specs}) == len(specs),
            "duplicate overlay proposal")
    rows = {r["parent"]: r for r in base["rows"]}
    require(len(rows) == len(base["rows"]), "duplicate base parent")
    candidates = {}
    attestations = {}
    for spec in specs:
        replay = replay_source(spec, base_path, base_pin, parent, original)
        for record in replay["records"]:
            if record["review_candidate"] is not True:
                continue
            identity = (spec["source_repository"], record["source_commit"], record["artifact_sha256"])
            if identity not in attestations:
                attestations[identity] = artifact_attestation(*identity)
            row = replacement(record, rows[record["parent"]], spec, attestations[identity])
            key = (record["parent"], row["overlay"]["diagnostic_sha256"])
            prior = candidates.get(key)
            # The same attempt may appear in different snapshot proposals.
            # Keep the deterministic first source, but refuse divergent evidence.
            require(prior is None or
                    {k:x for k,x in prior.items() if k != "proposal_sha256"} ==
                    {k:x for k,x in row.items() if k != "proposal_sha256"},
                    "conflicting duplicate overlay witness")
            candidates.setdefault(key, row)
    require(candidates, "no passing outstanding overlay candidates")
    result = copy.deepcopy(base)
    for r in result["rows"]:
        choices = [w for (name,_),w in candidates.items() if name == r["parent"]]
        if choices:
            r["status"] = "replacement_witness"
            r["replacement"] = min(choices, key=lambda w: (w["depth"], w["input_sha256"],
                w["overlay"]["version_identity"], w["overlay"]["diagnostic_sha256"]))
    counts = dict(Counter(r["status"] for r in result["rows"]))
    result.update(schema=SCHEMA, base_selection_path=str(base_path), base_selection_sha256=base_pin,
                  overlay_sources=specs, counts=counts,
                  all_witnessed=not counts.get("outstanding"))
    return result


def build(base_path, base_pin, sources, *, parent, original):
    # Verify the v1 source before passing it to the ordinary reconstruction;
    # nested overlays cannot recursively become their own proof.
    base = v.pinned(base_path, base_pin)
    require(base["schema"] == ordinary.SCHEMA, "overlay selection requires ordinary v1 base")
    rebuilt = ordinary.select(parent, original, base["original_admission_sha256"],
                              base["calibration_readback_sha256"].items())
    require(rebuilt == base, "ordinary base selection differs")
    return extend(base, base_path, base_pin, sources, parent=parent, original=original)


def verify(doc, *, parent, original):
    require(doc["schema"] == SCHEMA and doc["cohort_adopted"] is False
            and doc["p1_pass"] is False, "invalid overlay selection")
    rebuilt = build(doc["base_selection_path"], doc["base_selection_sha256"],
                    doc["overlay_sources"], parent=parent, original=original)
    require(rebuilt == doc, "overlay selection differs from independent reconstruction")
    return doc


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-selection", type=Path, required=True)
    p.add_argument("--base-selection-sha256", required=True)
    p.add_argument("--original", type=Path, required=True)
    p.add_argument("--parent", type=Path, default=Path(DEFAULT_DATA))
    p.add_argument("--source", nargs=5, action="append", required=True,
                   metavar=("PROPOSAL", "SHA256", "REGISTRY", "SNAPSHOT_REPO", "SOURCE_REPO"))
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    keys = ("proposal_path", "proposal_sha256", "publication_registry",
            "snapshot_repository", "source_repository")
    sources = [dict(zip(keys, values, strict=True)) for values in a.source]
    result = build(a.base_selection, a.base_selection_sha256, sources,
                   parent=a.parent, original=a.original)
    with a.out.open("x") as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write("\n")
    print("P1_OVERLAY_ADMISSION_SELECTION", result["counts"], "cohort adopted", False)


if __name__ == "__main__":
    main()
