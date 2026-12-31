"""Read-only rescore of canonical PX and remap terminal evidence.

Each entry binds the exact existing case receipt and covered result, checks
the original reads/truth/image, then records both final CSV digests. A legacy
sibling snapshot is explicitly distinguished from an execution-sealed report.
Neither the index, original receipts nor the scientific output is rewritten.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from pathlib import Path

from benchmarks.uncovered_scoring import evaluate, physical_panel
from benchmarks.uncovered_consensus import read_final, METHOD, LOW_COVERAGE_METHOD
from .current_exact import sha, require
from .current_inputs import PANEL
from . import px_cohort_ingest as ingest
from . import px_cohort_scheduler as sched
from . import remap_cohort_publication as remap
from . import remap_runner
from . import remap_diagnostic
from . import remap_pilot_controller as ctl
from . import uncovered_legacy_pilots as legacy

SCHEMA = "ivanka.extended-uncovered-alignment-readback.v1"


def token(cohort, alias, tool):
    return ":".join((cohort, alias, tool))


def source_binding(cohort, alias, tool, image, reads, covered, receipt_sha):
    require(ingest.SHA64.fullmatch(image or "")
            and ingest.SHA64.fullmatch(covered or "")
            and ingest.SHA64.fullmatch(receipt_sha or "")
            and set(reads) == {"R1", "R2"}
            and all(ingest.SHA64.fullmatch(v) for v in reads.values()),
            "invalid extended source binding")
    return {"cohort": cohort, "alias": alias, "tool": tool, "image_sha256": image,
            "reads": dict(reads), "covered_sha256": covered,
            "receipt_file_sha256": receipt_sha}


def verify_prior_failure_seal(folder, source, seal):
    """Validate an earlier failed attempt, never treat it as a success seal."""
    # A preserved infrastructure-failure seal can predate a legitimate
    # successful retry. Verify the actual indexed receipt, every prior
    # attempt, and the exact earlier seal's receipt bytes. Do not claim
    # that the old seal attests the new consensus.
    require(source["tool"] != "micall-remap" and isinstance(seal.get("failure"), dict),
            "terminal seal receipt binding differs")
    root = folder.parent.parent
    cohort = "physical" if source["cohort"] == "real" else "synthetic"
    receipt = root / "receipts" / (source["tool"] + "-" + cohort + "-PX-" + source["alias"] + ".json")
    require(sha(receipt) == source["receipt_file_sha256"], "retry receipt drift")
    current = json.loads(receipt.read_bytes())
    arm = ingest._arm_of(current)
    require(sched.verify_receipt(root, arm) == current
            and current["outcome"] == "success"
            and current["image_sha256"] == source["image_sha256"]
            and current["input_sha256"] == source["reads"]
            and current["output_sha256"] == source["covered_sha256"],
            "unverified retry receipt")
    attempt = seal["failure"].get("attempt", 1)
    require(type(attempt) is int and 1 <= attempt < current.get("attempt", 1),
            "failure seal is not a previous attempt")
    prior = sched.attempt_path(root, arm, attempt)
    require(sha(prior) == seal["source_hashes"]["receipt"]
            and json.loads(prior.read_bytes()) == seal["failure"],
            "previous failure seal receipt drift")


def seal_digest(folder, source):
    path = folder / "terminal_evidence.json"
    if not path.is_file():
        return None
    require(not path.is_symlink() and
            (folder / "terminal_evidence.json.sha256").read_text().strip() == sha(path),
            "terminal seal digest differs")
    seal = json.loads(path.read_bytes())
    require(seal["schema"] == "ivanka.retention.terminal.v1"
            and seal["sealed"] is True, "invalid terminal seal")
    if seal["source_hashes"]["receipt"] != source["receipt_file_sha256"]:
        verify_prior_failure_seal(folder, source, seal)
        return None
    outputs = seal["metrics"]["outputs"]
    require(outputs["conseq.csv"]["sha256"] == source["covered_sha256"],
            "terminal seal covered digest differs")
    return outputs.get("conseq_all.csv", {}).get("sha256")


def score_job(job):
    t, source, folder, receipt, expected, manifest, truth, panel = job
    try:
        result = (evaluate(folder, panel=panel) if manifest is None else
                  evaluate(folder, manifest=manifest, truth_path=truth))
        require(sha(receipt) == source["receipt_file_sha256"]
                and result["covered"]["output_sha256"] == source["covered_sha256"],
                "extended covered output or receipt drift")
        if result["covered"]["score"] != expected:
            require("legacy_pilot" in source, "extended covered score drift")
            result["legacy_covered_truth_correction"] = legacy.verify_wrong_truth(
                source, folder, manifest, truth, result)
        pin = None if "legacy_pilot" in source else seal_digest(folder, source)
        if source["tool"] == "micall-remap":
            receipt_pin = json.loads(receipt.read_bytes())["outputs"].get("conseq_all_csv_sha256")
            if receipt_pin is not None:
                require(not pin or pin == receipt_pin, "remap seal and receipt disagree")
                pin = receipt_pin
        if pin:
            require(pin == result["uncovered"]["output_sha256"],
                    "execution-pinned uncovered digest differs")
        return t, {"source": source, "rescore": result,
                   "archive_provenance": "execution_pinned" if pin else
                   "retained_sibling_snapshot"}, None
    except FileNotFoundError:
        return t, None, "missing"
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return t, None, "rejected:" + type(exc).__name__ + ":" + str(exc)[:100]


def jobs(root, site, real_data, synthetic_data, remap_registry, panel, prior_entries=None):
    evidence = json.loads((site / "data/assembler-evidence.json").read_text())
    assemblers = {a["id"]: a for a in evidence["assemblers"]}
    cohort_path = synthetic_data / "cohort.json"
    require(sha(cohort_path) == sched.SYNTHETIC_COHORT_SHA256, "synthetic cohort drift")
    roster = sorted(json.loads(cohort_path.read_text())["cases"], key=lambda c: c["id"])
    synthetic = {f"H{i:03d}": c for i, c in enumerate(roster, 1)}

    def truth_inputs(cohort, alias):
        if cohort == "real":
            return None, None
        case = synthetic[alias]
        folder = synthetic_data / case["id"]
        manifest = json.loads((folder / "manifest.json").read_text())
        truth = folder / "hidden-truth/haplotypes.fasta"
        require(manifest["sha256"] == case["sha256"]
                and manifest["hidden_truth_file"] == "hidden-truth/haplotypes.fasta"
                and sha(truth) == case["sha256"]["hidden-truth/haplotypes.fasta"],
                "extended truth source drift")
        return manifest, truth

    index = ingest._read_index(root)
    physical = ingest._PhysicalBindings(real_data)
    synthetic_binding = ingest._SyntheticBindings()
    indexed = {}
    for name, digest in index["entries"].items():
        receipt_path = root / "receipts" / (name + ".json")
        receipt = json.loads(receipt_path.read_bytes())
        require(sha(receipt_path) == digest, "index changed during readback")
        tool = receipt["tool_id"]
        if tool not in assemblers or receipt["outcome"] != "success":
            continue
        # A receipt measured under a binding that is not published yet is
        # held back exactly as the PX ingest holds it.
        if not ingest.provenance_matches(receipt, assemblers[tool]):
            continue
        if not (root / "outputs" / (tool + "-" + receipt["alias"])).is_dir():
            continue  # outputs not on this machine: carried from the prior
        # Same source verifier that admits covered results to public views.
        case = ingest._case(root, name, receipt, assemblers[tool], real_data,
                            physical, synthetic_binding)
        if case is None:
            continue
        cohort, alias = case["cohort"], case["canonical_alias"]
        source = source_binding(cohort, alias, tool, receipt["image_sha256"],
                                receipt["input_sha256"], receipt["output_sha256"], digest)
        folder = root / "outputs" / (tool + "-" + receipt["alias"])
        require(folder.resolve() == folder and folder.is_dir(), "PX output path drift")
        manifest, truth = truth_inputs(cohort, alias)
        job = (token(cohort, alias, tool), source, folder, receipt_path,
               case["score"], manifest, truth, panel)
        require(job[0] not in indexed, "duplicate indexed extended source")
        indexed[job[0]] = job
    # A fully checked historical correction can retain its legacy identity
    # instead of the byte-identical, independently executed canonical arm.
    legacy_items = list(legacy.jobs(root, assemblers, real_data, synthetic_data, synthetic,
                                   physical, truth_inputs, panel, indexed, prior_entries))
    legacy_tokens = {j[0] for j in legacy_items}
    require(len(legacy_tokens) == len(legacy_items), "duplicate legacy extended source")
    yield from (j for t, j in indexed.items() if t not in legacy_tokens)
    yield from legacy_items
    physical.verify_unchanged()
    synthetic_binding.verify_unchanged()

    registry = remap.verify_publication_registry(json.loads(remap_registry.read_bytes()))
    require(registry["image"]["sha256"] == remap_runner.IMAGE_ID, "remap image drift")
    paths = {}
    deliveries, files = remap.load_deliveries(root, plan_paths=paths)
    manifest = remap.gexec.load_original_input_manifest()
    accepted, _ = remap.filter_deliveries_against_original(deliveries, manifest)
    for cohort, groups in accepted.items():
        for group in groups:
            rows = remap_runner.build_rows(group["receipts"], run_id=group["run_id"],
                                           cohort=cohort)
            remap_diagnostic.validate_rows(rows)
            ctl.require_independent_attested_mapping(
                ctl.attested_input_mapping(group["plans"]), rows)
            for receipt in group["receipts"]:
                if receipt["status"] != "measured":
                    continue
                alias = receipt["alias"]
                receipt_path = root / "remap/receipts" / (alias + ".json")
                folder = paths[alias].parent
                # R001 was adopted from its original external attempt; only
                # this exact historical receipt/plan pair may use that path.
                if alias == "R001" and folder.name == "remap015ycf":
                    legacy_folder = Path("/workspace/YCFluvWKhAem0xYTtXHk3v-r001-remap015ycf-attempt")
                    require((legacy_folder / "plan.json").read_bytes() == paths[alias].read_bytes(),
                            "adopted remap plan differs")
                    folder = legacy_folder
                else:
                    require(folder.parent == root / "remap/attempts",
                            "remap attempt outside canonical root")
                require(folder.is_dir()
                        and folder.resolve() == folder
                        and sha(receipt_path) == files["receipt_files"][alias]
                        and (folder / "receipt.json").read_bytes() == receipt_path.read_bytes()
                        and receipt["image"]["id"] == remap_runner.IMAGE_ID
                        and receipt["source"]["commit"] == remap_runner.SOURCE_COMMIT,
                        "remap attempt source differs")
                final = folder / "conseq.csv"
                require(str(final) == receipt["outputs"]["final_max_path_retained"],
                        "remap final output path differs")
                source = source_binding(cohort, alias, "micall-remap", receipt["image"]["id"],
                                        receipt["inputs"]["read_sha256"],
                                        receipt["outputs"]["conseq_csv_sha256"],
                                        files["receipt_files"][alias])
                m, truth = truth_inputs(cohort, alias)
                yield (token(cohort, alias, "micall-remap"), source, folder,
                       receipt_path, receipt["score"], m, truth, panel)


def published_tokens(site):
    """Tokens of every case the site's assembler evidence publishes."""
    evidence = json.loads((Path(site) / "data/assembler-evidence.json").read_text())
    return {token(case.get("cohort"), case.get("canonical_alias"), item["id"])
            for item in evidence["assemblers"] for case in item.get("cases", [])}


def run(args):
    prior = None
    if args.prior:
        require(args.prior_sha256 and sha(args.prior) == args.prior_sha256,
                "prior extended registry digest differs")
        prior = json.loads(args.prior.read_text())
        require(prior["schema"] == SCHEMA and prior["method"] == METHOD
                and prior["low_coverage_method"] == LOW_COVERAGE_METHOD,
                "prior extended registry method differs")
    panel = physical_panel(args.projects, args.hxb2, PANEL)
    items = list(jobs(args.root.resolve(), args.site, args.real_data, args.synthetic_data,
                      args.remap_registry, panel, prior["entries"] if prior else None))
    by_token = {j[0]: j for j in items}
    require(len(by_token) == len(items), "duplicate extended source")
    print("EXTENDED_AUTHENTICATED", len(items), flush=True)
    journal = Path(str(args.out) + ".jsonl")
    completed, entries, unavailable = set(), {}, {}
    counts = Counter()
    # Refresh uses an explicitly pinned earlier immutable snapshot. Reuse
    # only exact source- and output-matched entries; do not reuse rejections.
    if prior is not None:
        for t, entry in prior["entries"].items():
            if t not in by_token:
                continue
            j = by_token[t]
            if entry["source"] != j[1]:
                continue
            try:
                require(read_final(j[2], uncovered=False)["sha256"] == j[1]["covered_sha256"]
                        and read_final(j[2])["sha256"] == entry["rescore"]["uncovered"]["output_sha256"]
                        and (entry["rescore"]["covered"]["score"] == j[4]
                             or entry["rescore"].get("legacy_covered_truth_correction") == legacy.CORRECTION
                             and j[4] == legacy.CORRECTION["historical_covered_score"]),
                        "prior extended output drift")
            except (OSError, ValueError):
                continue
            entries[t] = entry
            completed.add(t)
            counts[t.split(":")[0] + ":verified"] += 1
        print("EXTENDED_REUSED", len(completed), flush=True)
        # Entries whose sources are not on this machine (moved away by the
        # disk janitor, or never copied to a new disk) stay exactly as the
        # pinned prior registry has them, while their case is still
        # published. They were verified when they were made and published.
        published = published_tokens(args.site)
        carried = 0
        for t, entry in prior["entries"].items():
            if t in by_token or t not in published:
                continue
            entries[t] = entry
            completed.add(t)
            counts[t.split(":")[0] + ":carried"] += 1
            carried += 1
        for t, err in prior.get("unavailable", {}).items():
            if t not in by_token and t in published and t not in entries:
                unavailable[t] = err
                completed.add(t)
        print("EXTENDED_CARRIED", carried, flush=True)
    if journal.exists():
        for line in journal.read_text().splitlines():
            t, entry, err = json.loads(line)
            require(t in by_token, "invalid extended journal identity")
            if t in completed:
                require(entries[t] == entry and err is None,
                        "overlapping extended journal and prior differ")
                continue
            if entry:
                j = by_token[t]
                require(entry["source"] == j[1]
                        and read_final(j[2])["sha256"] == entry["rescore"]["uncovered"]["output_sha256"],
                        "extended journal source drift")
                entries[t] = entry
            else:
                unavailable[t] = err
            completed.add(t)
            counts[t.split(":")[0] + ":" + (err.split(":")[0] if err else "verified")] += 1
    # Synthetic cases first, then physical. Keep each completed row durably
    # readable so a subsequent coordinator may make an immutable snapshot.
    with journal.open("a") as log, ProcessPoolExecutor(max_workers=args.workers) as pool:
        fs = [pool.submit(score_job, j) for j in sorted(items, key=lambda j: not j[0].startswith("synthetic:"))
              if j[0] not in completed]
        for i, future in enumerate(as_completed(fs), len(completed)+1):
            t, entry, err = future.result()
            log.write(json.dumps([t, entry, err], sort_keys=True, separators=(",", ":")) + "\n")
            log.flush()
            if entry:
                entries[t] = entry
            else:
                unavailable[t] = err
            counts[t.split(":")[0] + ":" + (err.split(":")[0] if err else "verified")] += 1
            if i % 50 == 0:
                print("EXTENDED_RESCORE", i, "/", len(items), dict(counts), flush=True)
    with args.out.open("x") as stream:
        json.dump({"schema": SCHEMA, "method": METHOD, "low_coverage_method": LOW_COVERAGE_METHOD,
                   "entries": entries, "unavailable": unavailable, "counts": dict(counts)},
                  stream, sort_keys=True, separators=(",", ":"))
    print("EXTENDED_REGISTRY", sha(args.out), dict(counts), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("root", "site", "real-data", "synthetic-data", "remap-registry", "projects",
                "hxb2", "out"):
        p.add_argument("--" + arg, type=Path, required=True)
    p.add_argument("--prior", type=Path)
    p.add_argument("--prior-sha256")
    p.add_argument("--workers", type=int, default=3)
    args = p.parse_args()
    if bool(args.prior) != bool(args.prior_sha256):
        p.error("prior registry and digest must both be specified")
    run(args)


if __name__ == "__main__":
    main()
