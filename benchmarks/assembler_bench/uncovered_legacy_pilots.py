"""Read-only recovery of the seven source-attested pre-index pilot successes.

These pilots predate canonical PX cohort receipts. Bind their archived
pilot/image/launcher receipts, both original input mates, the exact published
case and the retained final output. The uncovered sibling is NOT an original
execution seal. No new pilot or canonical receipt is manufactured.
"""
import gzip
import hashlib
import json
from pathlib import Path

from benchmarks.uncovered_consensus import read_final, _single_sample_collation
from benchmarks.compressed_tables import find_table, logical_digest
from benchmarks.expanded.score import score_sequences
from .current_exact import require, sha
from .current_inputs import PHYSICAL_MANIFEST

# Explicit archive identities, not guessed files with similar outputs.
PILOTS = {
    ("skesa", "R053"): ("9a650fa05e007c79f96b79facf41c70202fb8cb474546b591df9af82cd8e79c3", "pilots-v4/physical-r001"),
    ("skesa", "H192"): ("9a650fa05e007c79f96b79facf41c70202fb8cb474546b591df9af82cd8e79c3", "pilots-v4/synthetic-hcv-hiv"),
    ("minia", "R053"): ("7bde32de21fc1669388a8c67bee6a0eb095e876e86d52a9ab1b6ddb525e1825a", "pilots/minia/physical-R053"),
    ("minia", "H452"): ("7bde32de21fc1669388a8c67bee6a0eb095e876e86d52a9ab1b6ddb525e1825a", "pilots/minia/synthetic-H452"),
    ("fermi-lite", "R053"): ("61d6ea9f38560202d25fddcdccda38e4fd920a1ea760e73b8deafd82e74c7524", "pilots/fermi-lite/physical-*"),
    ("fermi-lite", "H452"): ("61d6ea9f38560202d25fddcdccda38e4fd920a1ea760e73b8deafd82e74c7524", "pilots/fermi-lite/synthetic-ultradeep-s003"),
    ("unicycler", "H192"): ("9d5a5f7b6ddcea9ef20217526bc9b57a748ba0cbace2a860fbdf00a017189c71", "outputs/unicycler-PX-H192"),
}
WRONG_TRUTH = "17926553d8f72b838cdeefc10da09d5261c2f9692e797283efed03bff1954f25"
RIGHT_TRUTH = "9a2f119729b8c4964da9b588240304494602e3dd9c72db534471cd5366f90367"
CORRECTION = {
    "method": "legacy_pilot_wrong_truth_correction_v1",
    "pilot_receipt_sha256": PILOTS[("unicycler", "H192")][0],
    "historical_truth_sha256": WRONG_TRUTH,
    "canonical_truth_sha256": RIGHT_TRUTH,
    "historical_covered_score": 73.34710743801652,
    "corrected_covered_score": 4918.65901873301,
    "covered_output_sha256": "18a2175192c9a94412b71e27bf09ac0e8fb32e3bcb148a8ece5880ed1e1b7545",
    "historical_scratch_output_sha256": "5b73d08405d5b00c14180c48cc34eebfb22218097d14ac00fab97af79b40999c",
    "historical_input_sha256": {
        "R1": "2f2f7addf1eb4188b0c3bf2373194ebb6d6cbf60dcce49dff92d6e82e9f50982",
        "R2": "4bfc990476a8259d9bdceeffd06bb4c80e94a6dbdf6e18eb4f5c926d644d6ff9"},
    "canonical_input_sha256": {
        "R1": "74d821a39d1a78b1f5f78b9237bc676eb4691ba9a8e41e7b28c10d0df2f32bc9",
        "R2": "245f194c716de5473457559c27f0252ea7ee6c56ef655d0acd4bc03b33799e24"},
    "trimmed_sha256": {
        "R1": "1e2bec76d797b8916660e5a0add425b7d6733c45c507958f7a169ebf788a68ef",
        "R2": "f196f5cdaee77aef161afc20f74b9684d7b0242e463e6b18d4875048cfeaaa35"},
    "matching_retained_reads_per_mate": 10000,
}


def check_correction(cohort, alias, tool, proof, covered):
    """Validate only the specifically independently reproduced correction."""
    require((cohort, alias, tool) == ("synthetic", "H192", "unicycler")
            and proof == CORRECTION and covered == CORRECTION["corrected_covered_score"],
            "invalid legacy covered-score correction")
    return CORRECTION["historical_covered_score"]


def _within(path, root):
    return path.is_file() and path.resolve() == path and path.is_relative_to(root)


def _matches_table(path, folder, digest):
    """Verify logical table bytes, including lossless retained compression."""
    return (path.resolve() == path and path.is_relative_to(folder)
            and find_table(path) is not None and logical_digest(path)[0] == digest)


def _historical_scratch_matches(folder, digest):
    """Require the exact old scratch digest and full single-sample collation."""
    candidates = [p for p in (folder / "scratch/conseq.csv", folder / "scratch_conseq.csv")
                  if p.exists() or p.is_symlink()]
    return bool(candidates) and all(
        _within(p, folder) and sha(p) == digest
        and _single_sample_collation((folder / "conseq.csv").read_bytes(), p.read_bytes())
        for p in candidates)


class LocalSourceMissing(ValueError):
    """The archived files are not on this machine; nothing contradicts them."""


def _matching(root, pattern, digest):
    candidates = [p for p in root.glob(pattern) if _within(p, root)]
    if not candidates:
        raise LocalSourceMissing("missing digest-bound legacy pilot receipt")
    paths = sorted(p for p in candidates if sha(p) == digest)
    require(paths, "missing digest-bound legacy pilot receipt")
    # A byte-identical historical filename alias is permitted, not an
    # alternative receipt. All other identities are checked below.
    require(all(p.read_bytes() == paths[0].read_bytes() for p in paths),
            "ambiguous legacy receipt bytes")
    return paths[0]


def inspect(root, item, case):
    """Bind archived receipt chain, raw final output and public case."""
    tool, alias = item["id"], case["canonical_alias"]
    digest, pattern = PILOTS[tool, alias]
    cohort = "physical" if alias.startswith("R") else "synthetic"
    source_cohort = "real" if cohort == "physical" else cohort
    proof = item["pilot"]
    require(proof["pilot_receipt_sha256"] == digest
            and proof["outcomes"][cohort] == "success"
            and case["cohort"] == source_cohort
            and case.get("outcome", "success") == "success",
            "legacy pilot/public case identity differs")
    receipt = _matching(root, "receipts/pilot-" + tool + "-*.json", digest)
    raw = json.loads(receipt.read_bytes())
    require(raw["schema"] == "ivanka.exploratory.pilot.receipt.v1"
            and raw["tool_id"] == tool
            and all(raw[k] == item[k] for k in ("image_sha256", "source_commit", "adapter_commit"))
            and raw["image_receipt_sha256"] == proof["image_receipt_sha256"],
            "legacy pilot/image identity differs")
    image_receipt = _matching(root, "receipts/image-" + tool + "-*.json",
                              raw["image_receipt_sha256"])
    image = json.loads(image_receipt.read_bytes())
    require(image["schema"] == "ivanka.exploratory.image.receipt.v1"
            and image["tool_id"] == tool
            and all(image[k] == raw[k] for k in ("image_sha256", "source_commit", "adapter_commit")),
            "legacy image receipt differs")
    arm = raw[cohort]
    alias_proof = raw.get("canonical_alias_evidence", {}).get(cohort, {})
    bound_alias = arm.get("canonical_alias") or arm.get("alias") or alias_proof.get("alias")
    manifest = arm.get("canonical_manifest_sha256") or alias_proof.get("manifest_sha256")
    require(bound_alias == "PX-" + alias and manifest == case["canonical_manifest_sha256"]
            and arm["source_input_sha256"] == case["paired_input_sha256"]
            and arm["status"] == "success", "legacy pilot case binding differs")
    run_receipt = _matching(root, "run-" + tool + "-*.json", arm["run_receipt_sha256"])
    run = json.loads(run_receipt.read_bytes())
    log = run_receipt.with_suffix(".log")
    require(run["tool"] == tool and run["status"] == "finished"
            and run["mode"] == "pilot" and run["exit_code"] == 0
            and run["pilot_cleanup"]["container_removed"] is True
            and _within(log, root)
            and run["log_sha256"] == arm["run_log_sha256"] == sha(log),
            "legacy launcher/log proof differs")
    folders = [p for p in root.glob(pattern)
               if p.is_dir() and p.resolve() == p and p.is_relative_to(root)
               and _within(p / "conseq.csv", root)
               and sha(p / "conseq.csv") == arm["conseq_sha256"]
               and _matches_table(p / "nuc.csv", p, arm["nuc_sha256"])]
    if not folders and not any(p.is_dir() for p in root.glob(pattern)):
        raise LocalSourceMissing("missing retained legacy pilot outputs")
    require(len(folders) == 1, "missing or ambiguous retained legacy pilot outputs")
    folder = folders[0]
    # For the one older unicycler pilot, the public output digest refers to
    # scratch. read_final independently checks exact single-sample collation.
    if case.get("output_sha256") not in (None, arm["conseq_sha256"]):
        require((tool, alias) == ("unicycler", "H192")
                and case["output_sha256"] == CORRECTION["historical_scratch_output_sha256"]
                and _historical_scratch_matches(folder, case["output_sha256"]),
                "legacy public output digest differs")
        require(read_final(folder, uncovered=False)["sha256"] == arm["conseq_sha256"],
                "legacy collation differs")
    if case.get("runner_receipt_sha256"):
        require(case["runner_receipt_sha256"] == arm["run_receipt_sha256"],
                "legacy public runner receipt differs")
    source = {"cohort": source_cohort, "alias": alias, "tool": tool,
              "image_sha256": raw["image_sha256"], "covered_sha256": arm["conseq_sha256"],
              "receipt_file_sha256": digest,
              "legacy_pilot": {
                  "source_commit": raw["source_commit"], "adapter_commit": raw["adapter_commit"],
                  "image_receipt_sha256": raw["image_receipt_sha256"],
                  "run_receipt_sha256": arm["run_receipt_sha256"],
                  "run_log_sha256": arm["run_log_sha256"],
                  "nuc_sha256": arm["nuc_sha256"],
                  "paired_input_sha256": arm["source_input_sha256"],
                  "canonical_manifest_sha256": manifest, "historical_covered_score": case["score"],
                  "historical_truth_sha256": case.get("truth_sha256"),
                  "historical_input_sha256": case.get("input_sha256") or case.get("read_sha256")}}
    return source, folder, receipt, arm


def bind_reads(source, arm, paths, expected_hashes):
    """Reproduce the historical combined paired hash and both mate hashes."""
    combined = hashlib.sha256()
    reads = {}
    for i, (mate, path) in enumerate(zip(("R1", "R2"), paths, strict=True)):
        before = path.stat()
        combined.update(bytes([i]))
        combined.update(before.st_size.to_bytes(8, "big"))
        h = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1 << 20), b""):
                h.update(block)
                combined.update(block)
        after = path.stat()
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                "legacy original FASTQ changed")
        reads[mate] = h.hexdigest()
    require(combined.hexdigest() == source["legacy_pilot"]["paired_input_sha256"]
            and reads == expected_hashes
            and (arm.get("read_sha256") is None or arm["read_sha256"] == reads),
            "legacy original paired input differs")
    return reads


def fastq_records(path):
    """Parse exact original/trimmed reads without exposing names or bases."""
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt") as stream:
        while True:
            head = stream.readline().rstrip()
            if not head:
                break
            bases, plus, quality = (stream.readline().rstrip() for _ in range(3))
            require(head.startswith("@") and plus.startswith("+") and bases
                    and len(bases) == len(quality), "malformed legacy FASTQ")
            yield head[1:].split()[0], bases


def verify_trimmed_input(folder, paths, source):
    """All 20,000 retained read IDs and bases corroborate the actual input.

    The erroneous later individual mate hashes belong to another case.
    The older pilot's paired digest is correct and binds the full original
    gzip bytes. The retained trimmed reads independently disambiguate them.
    """
    require(source["reads"] == CORRECTION["canonical_input_sha256"]
            and source["legacy_pilot"]["historical_input_sha256"] == CORRECTION["historical_input_sha256"],
            "unrecognized legacy input correction")
    for i, (mate, path) in enumerate(zip(("R1", "R2"), paths, strict=True), 1):
        trimmed = folder / "scratch" / f"trimmed{i}.fastq"
        require(_within(trimmed, folder) and sha(trimmed) == CORRECTION["trimmed_sha256"][mate],
                "legacy trimmed evidence digest differs")
        original = dict(fastq_records(path))
        seen = set()
        for name, bases in fastq_records(trimmed):
            require(name not in seen and name in original and bases in original[name],
                    "trimmed read is not derived from canonical original")
            seen.add(name)
        require(len(seen) == len(original) == CORRECTION["matching_retained_reads_per_mate"],
                "legacy trimmed read count differs")


# Exact entry independently verified before the trimmed FASTQs were deleted,
# from registry 55ef02f07bd4b0ec2cb3eebf71c42e585b236346527fe3a2a365c06a6a1ba289.
# Canonical JSON entry digest, not a newly constructed assertion.
H192_VERIFIED_ENTRY_SHA256 = "5b08617485adbeb68fb8596755a0237b2f0baa8aa487b1e6bf17eee5367658fd"


def verify_trimmed_or_prior(folder, paths, source, prior_entry):
    """Reuse only the exact independently verified historical observation.

    Both originals are already bound by bind_reads. Partial or changed
    trimmed evidence must still fail; only complete absence is migratable.
    """
    trimmed = [folder / "scratch" / f"trimmed{i}.fastq" for i in (1, 2)]
    if any(p.exists() or p.is_symlink() for p in trimmed):
        return verify_trimmed_input(folder, paths, source)
    require(isinstance(prior_entry, dict)
            and hashlib.sha256(json.dumps(prior_entry, sort_keys=True,
                separators=(",", ":")).encode()).hexdigest() == H192_VERIFIED_ENTRY_SHA256
            and prior_entry["source"] == source
            and prior_entry["rescore"]["legacy_covered_truth_correction"] == CORRECTION,
            "missing exact previously verified H192 correction")
    require(read_final(folder, uncovered=False)["sha256"] == source["covered_sha256"]
            and read_final(folder)["sha256"] == prior_entry["rescore"]["uncovered"]["output_sha256"],
            "legacy H192 consensus changed after verification")
    return None


def verify_wrong_truth(source, folder, manifest, truth_path, result):
    """Reproduce the old wrong-truth score and then attest the correction."""
    require((source["cohort"], source["alias"], source["tool"]) ==
            ("synthetic", "H192", "unicycler")
            and source["receipt_file_sha256"] == CORRECTION["pilot_receipt_sha256"]
            and source["legacy_pilot"]["historical_truth_sha256"] == WRONG_TRUTH
            and source["legacy_pilot"]["historical_covered_score"] == CORRECTION["historical_covered_score"]
            and source["covered_sha256"] == CORRECTION["covered_output_sha256"]
            and source["reads"] == CORRECTION["canonical_input_sha256"]
            and source["legacy_pilot"]["historical_input_sha256"] == CORRECTION["historical_input_sha256"]
            and sha(truth_path) == RIGHT_TRUTH
            and manifest["sha256"]["hidden-truth/haplotypes.fasta"] == RIGHT_TRUTH,
            "unrecognized legacy truth correction")
    data = Path(truth_path).parents[2]
    old_folder = data / "clonal-s015"
    old_manifest = json.loads((old_folder / "manifest.json").read_text())
    old_truth = old_folder / "hidden-truth/haplotypes.fasta"
    require(sha(old_truth) == WRONG_TRUTH
            and old_manifest["sha256"]["hidden-truth/haplotypes.fasta"] == WRONG_TRUTH,
            "historical wrong truth bytes changed")
    old = score_sequences(old_manifest, old_truth, read_final(folder, uncovered=False)["sequences"])
    require(old["score"] == CORRECTION["historical_covered_score"]
            and result["covered"]["score"] == CORRECTION["corrected_covered_score"],
            "legacy truth correction does not reproduce both scores")
    return dict(CORRECTION)


def verify_corrected_indexed(source, folder, case, current, current_folder, current_score, prior):
    """Keep only the exact previously verified correction when executions collide."""
    require(all(current[k] == source[k] for k in ("image_sha256", "reads", "covered_sha256"))
            and read_final(current_folder)["sha256"] == read_final(folder)["sha256"],
            "indexed and legacy pilot identities differ")
    require(isinstance(prior, dict)
            and hashlib.sha256(json.dumps(prior, sort_keys=True,
                separators=(",", ":")).encode()).hexdigest() == H192_VERIFIED_ENTRY_SHA256
            and prior["source"] == source
            and check_correction(source["cohort"], source["alias"], source["tool"],
                prior["rescore"]["legacy_covered_truth_correction"],
                current_score) == case["score"]
            and prior["rescore"]["uncovered"]["output_sha256"] ==
                read_final(current_folder)["sha256"],
            "corrected pilot and canonical observation differ")


def jobs(root, assemblers, real_data, synthetic_data, synthetic, physical, truth_inputs, panel, indexed, prior_entries=None):
    """Yield only the seven specifically attested legacy observations."""
    require(sha(Path(real_data) / "manifest.tsv") == PHYSICAL_MANIFEST,
            "legacy physical cohort manifest drift")
    from .real_public import sample_aliases
    aliases = {alias: name for name, alias in sample_aliases(real_data).items()}
    for (tool, alias), (digest, _) in PILOTS.items():
        if tool not in assemblers:
            continue
        item = assemblers[tool]
        cases = [c for c in item.get("cases", []) if c.get("canonical_alias") == alias]
        if not cases or item.get("pilot", {}).get("pilot_receipt_sha256") != digest:
            continue
        require(len(cases) == 1, "duplicate legacy pilot case")
        case = cases[0]
        cohort = "real" if alias.startswith("R") else "synthetic"
        t = ":".join((cohort, alias, tool))
        try:
            source, folder, receipt, arm = inspect(root, item, case)
        except LocalSourceMissing:
            continue  # carried over from the pinned prior registry, if any
        if cohort == "real":
            sample = Path(real_data) / "samples" / aliases[alias]
            paths = [next(sample.glob("*_" + mate + "_001.fastq.gz")) for mate in ("R1", "R2")]
            # The indexed input verifier already hashed this canonical case
            # where present; otherwise independently hash the same two files.
            expected = physical.pairs.get(alias)
            if expected is None:
                expected = {mate: physical._hash(path)
                            for mate, path in zip(("R1", "R2"), paths, strict=True)}
        else:
            spec = synthetic[alias]
            paths = [synthetic_data / spec["id"] / "reads" / (mate + ".fastq.gz")
                     for mate in ("R1", "R2")]
            expected = {mate: spec["sha256"]["reads/" + mate + ".fastq.gz"] for mate in ("R1", "R2")}
        source["reads"] = bind_reads(source, arm, paths, expected)
        if (tool, alias) == ("unicycler", "H192"):
            verify_trimmed_or_prior(folder, paths, source, (prior_entries or {}).get(t))
        else:
            for mate in ("read_sha256", "input_sha256"):
                require(case.get(mate) is None or case[mate] == source["reads"],
                        "legacy public read pair differs")
        if t in indexed:
            # An indexed observation may share exact scientific bytes with
            # an earlier pilot. Do not mix execution receipts or metrics.
            _, current, current_folder, _, current_score, _, _, _ = indexed[t]
            if (tool, alias) == ("unicycler", "H192"):
                # Keep the historically corrected pilot as the published
                # observation. A separately sealed canonical rerun agrees
                # with the corrected, not the wrong-truth, covered score.
                verify_corrected_indexed(source, folder, case, current,
                                         current_folder, current_score,
                                         (prior_entries or {}).get(t))
            else:
                require(all(current[k] == source[k] for k in
                            ("image_sha256", "reads", "covered_sha256"))
                        and current_score == case["score"]
                        and read_final(current_folder)["sha256"] == read_final(folder)["sha256"],
                        "indexed and legacy pilot identities differ")
                continue
        manifest, truth = truth_inputs(cohort, alias)
        yield (t, source, folder, receipt, case["score"], manifest, truth, panel)
