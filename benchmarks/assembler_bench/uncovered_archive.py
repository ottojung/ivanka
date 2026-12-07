"""Read-only, digest-pinned offline rescore of original seven-arm cohorts.

Uses the existing authenticated cohort readers as the sole admission path.
Physical uncovered bytes have an original checkpoint digest. Synthetic
legacy receipts pin only conseq.csv, so the sibling conseq_all.csv is a
source-associated retained snapshot, NOT retroactively execution-sealed.
Both reports are independently read back, old score reproduced, and the new
snapshot digest pinned. Any unavailable or inconsistent output stays absent.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed

from benchmarks.uncovered_consensus import (
    COVERED_PHYSICAL_ORIGIN, COVERED_SYNTHETIC_ORIGIN, METHOD, LOW_COVERAGE_METHOD,
)
from benchmarks.uncovered_scoring import evaluate, physical_panel
from .current_exact import key, binding, require, sha
from .current_inputs import PANEL, physical
from .current_inputs_v6 import synthetic
from .resource_retry import select

SCHEMA = "ivanka.current-uncovered-alignment-readback.v1"


def _job(job):
    (token, source, cohort, case, folder, original, expected_uncovered,
     provenance, data, panel) = job
    try:
        if cohort == "synthetic":
            directory = data / case
            manifest = json.loads((directory / "manifest.json").read_text())
            score = evaluate(folder, manifest=manifest,
                             truth_path=directory / manifest["hidden_truth_file"])
        else:
            score = evaluate(folder, panel=panel)
        require(score["covered"]["output_sha256"] == source["conseq_sha256"],
                "covered source digest differs")
        require(score["covered"]["score"] == original["score"]
                and score["covered"]["score_origin"] == original["score_origin"],
                "old score does not reproduce")
        if "per_truth" in original:
            require(score["covered"]["per_truth"] == original["per_truth"],
                    "old per-truth scores differ")
        if expected_uncovered:
            require(score["uncovered"]["output_sha256"] == expected_uncovered,
                    "execution-pinned uncovered digest differs")
        return token, {"source": source, "archive_provenance": provenance,
                       "rescore": score}, None
    except FileNotFoundError:
        return token, None, "missing"
    except (OSError, ValueError, TypeError, KeyError) as exc:
        # Private log uses hashed case key, never original sample names.
        return token, None, "rejected:" + type(exc).__name__ + ":" + str(exc)[:100]


class Readback:
    def __init__(self, real, retries, synthetic_root, data, panel):
        self.real = Path(real)
        self.retries = Path(retries) if retries else None
        self.synthetic = Path(synthetic_root)
        self.data = Path(data)
        self.panel = panel
        self.jobs = []
        self.seen = set()
        self.entries = {}
        self.counts = Counter()
        self.unavailable = {}
        from benchmarks.expanded.p1_full464_controller import PINS
        path = self.synthetic / "results.jsonl"
        self.frozen_sha = sha(path)
        require(self.frozen_sha == PINS["phase-synthetic464/results.jsonl"],
                "original synthetic result matrix digest differs")
        self.frozen = {row["id"]: row for row in
                       map(json.loads, path.read_text().splitlines())}

    def attach(self, cohort, case, tool, image, reads, final, expected, *, weight_pins=None):
        # The shared physical reader also supplies P0 weighting-table pins.
        # This readback scores the two consensus CSVs only; weighted
        # alignment evidence is independently authenticated by its registry.
        del weight_pins
        token = key(cohort, case, tool)
        require(token not in self.seen, "duplicate uncovered alignment source")
        self.seen.add(token)
        source = binding(image, reads, expected)
        require(sha(final) == expected, "covered file digest differs")
        folder = Path(final).parent
        if folder.name == "scratch":
            folder = folder.parent
        if cohort == "synthetic":
            receipt = self.synthetic / case / tool / "execution.json"
            original = json.loads(receipt.read_text())
            require(original == self.frozen[case]["results"][tool]
                    and original["score_origin"] == COVERED_SYNTHETIC_ORIGIN
                    and original["sha256"] == image,
                    "original synthetic execution differs")
            expected_uncovered = None
            provenance = {"kind": "retained_sibling_snapshot",
                          "execution_sha256": sha(receipt),
                          "matrix_sha256": self.frozen_sha}
        else:
            case_hash = hashlib.sha256(case.encode()).hexdigest()
            cp = self.real / tool / "checkpoints" / (case_hash + ".json")
            raw, recovery = select(json.loads(cp.read_text()), cp, self.retries,
                                   tool, case, image)
            original = {"score": raw["measurement"]["score"],
                        "score_origin": COVERED_PHYSICAL_ORIGIN}
            expected_uncovered = raw["arm"]["metrics"]["outputs"].get(
                "conseq_all.csv", {}).get("sha256")
            if not expected_uncovered:
                self.counts[cohort + ":unbound"] += 1
                self.unavailable[token] = "no_original_uncovered_digest"
                return {}, None
            require(Path(raw["arm"]["artifact_dir"]).resolve() == folder.resolve(),
                    "uncovered physical source directory differs")
            provenance = {"kind": "execution_pinned",
                          "checkpoint_sha256": sha(cp),
                          "retry": recovery, "uncovered_sha256": expected_uncovered}
        self.jobs.append((token, source, cohort, case, folder, original,
                          expected_uncovered, provenance, self.data, self.panel))
        return {}, None

    def run(self, output, workers):
        journal = Path(str(output) + ".jsonl")
        by_token = {j[0]: j for j in self.jobs}
        completed = set()
        if journal.exists():
            for line in journal.read_text().splitlines():
                token, entry, error = json.loads(line)
                require(token in by_token and token not in completed,
                        "invalid rescore journal identity")
                if entry:
                    job = by_token[token]
                    require(entry["source"] == job[1]
                            and entry["archive_provenance"] == job[7]
                            and sha(job[4] / entry["rescore"]["uncovered"]["source_output"])
                            == entry["rescore"]["uncovered"]["output_sha256"],
                            "rescore journal source drift")
                    self.entries[token] = entry
                    self.counts[token.split(":", 1)[0] + ":verified"] += 1
                else:
                    self.unavailable[token] = error
                    self.counts[token.split(":", 1)[0] + ":" + error.split(":")[0]] += 1
                completed.add(token)
        with journal.open("a") as log, ProcessPoolExecutor(max_workers=workers) as pool:
            # Prioritize synthetic P1, and persist each completed result rather
            # than waiting for a slow earlier physical arm.
            futures = [pool.submit(_job, j) for j in sorted(self.jobs, key=lambda j: j[2] != "synthetic")
                       if j[0] not in completed]
            for i, future in enumerate(as_completed(futures), len(completed)+1):
                token, entry, error = future.result()
                log.write(json.dumps([token, entry, error], sort_keys=True, separators=(",", ":")) + "\n")
                log.flush()
                cohort = token.split(":", 1)[0]
                if error:
                    self.unavailable[token] = error
                    self.counts[cohort + ":" + error.split(":")[0]] += 1
                    if error != "missing":
                        print("REJECTED", token, error, flush=True)
                else:
                    self.entries[token] = entry
                    self.counts[cohort + ":verified"] += 1
                if i % 100 == 0:
                    print("RESCORE", i, "/", len(self.jobs), dict(self.counts), flush=True)
        document = {"schema": SCHEMA, "method": METHOD,
                    "low_coverage_method": LOW_COVERAGE_METHOD,
                    "entries": self.entries, "unavailable": self.unavailable,
                    "counts": dict(self.counts)}
        with Path(output).open("x") as stream:
            json.dump(document, stream, sort_keys=True, separators=(",", ":"))
            stream.write("\n")
        print("REGISTRY", sha(output), dict(self.counts), flush=True)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("synthetic", "synthetic-data", "synthetic-runner", "real",
                 "real-data", "runner", "attestation", "images",
                 "physical-witness", "physical-attestation", "projects",
                 "hxb2", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--real-retries", type=Path)
    p.add_argument("--workers", type=int, default=2)
    a = p.parse_args(argv)
    images = json.loads(a.images.read_text())
    panel = physical_panel(a.projects, a.hxb2, PANEL)
    builder = Readback(a.real, a.real_retries, a.synthetic, a.synthetic_data, panel)
    real, _ = physical(a.real, a.real_data, images, a.attestation, a.runner,
                       a.physical_witness, a.physical_attestation,
                       retries=a.real_retries, coverage=builder)
    print("AUTHENTICATED REAL", len(real), len(builder.jobs), flush=True)
    syn, _ = synthetic(a.synthetic, a.synthetic_data, images, a.attestation,
                       a.synthetic_runner, coverage=builder)
    print("AUTHENTICATED SYNTHETIC", len(syn), len(builder.jobs), flush=True)
    builder.run(a.out, a.workers)


if __name__ == "__main__":
    main()
