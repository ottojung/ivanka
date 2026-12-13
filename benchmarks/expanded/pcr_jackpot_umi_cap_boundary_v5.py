"""Lower cap boundary in (16, 32] and cap-independence of the seed-1082 residual.

Every v5 case and arm is fixed by PREDECLARATION-v5.md (sha256 below) before
this module ran. The matrix is native-only and reads-only: each cap is a
separate default-off build, no truth, label, seed or cap argument reaches the
assembler, and sealed v4 outputs are reused only after digest verification.
Truth is opened exclusively in the post-seal scoring phase.
"""
import argparse
import json
import time
from pathlib import Path
from statistics import mean

from .pcr_jackpot_umi_cap import score_output
from .pcr_jackpot_umi_cap_boundary import case_name, ensure_case
from .pcr_jackpot_umi_molecule import run_arm, seal_outputs
from .synthetic import fingerprint

PREDECLARATION_SHA256 = (
    "3b2954d1eb25ee0ca49ac9f9ea903b604fbc7fdb29bd0979b56d06f72155378d")
BOUNDARY_SEEDS = tuple(range(1072, 1080))
RESIDUAL_SEED = 1082
NEW_CAPS = (20, 24, 28)
SEALED_CAPS = (16, 32)
RESIDUAL_CAPS = (32, 96, 128)
PRIMARY_CAP = 64
DENSE_POOL = "jackpot-dense"
EXPECTED_READS = {
    1072: ("232e0e0e28676ad58615157d5ddbb623c521d33de615b06bdf367a75984bb26f",
           "1b43e6884250c60d345cf29d0081a1b077982eab4b4b0ec32e1c5a9d59ddc2d3"),
    1073: ("0e2872102183c6a72127ab9f9cfcd68c256e875c988f9d435de9d015204d726f",
           "b87240f0c639dc1cc8523940a582b3878eb93f683cb461834b54df326c2deed7"),
    1074: ("f81ed7a8b58684b43e7886c1c6d780965253ae3238d3418de374f46f60575444",
           "d4bbaf69b4af50b751be6c3de80566d16a4723f0c87c00489e05c371e85de773"),
    1075: ("19751265547a41e0043eebb410fe9cf06f4b524e76cd0a7dcdf23193602a9dc6",
           "bf0c733c0ccff2110ec65e8fc2e2ede1755c8e129788f96fe563262b7fd11a6a"),
    1076: ("f798f8e49dc98814444ef194056b6a1ab08683f6b09083f1ac1101cf71b6de90",
           "395818485038fb27e8009b2b6cc49f6d4dadbf3be05205e12573cbc5f7eb381f"),
    1077: ("beb4b7836dab8232b077415366c0613398a430717939b837c1d3360b2742f2f6",
           "a02083b650c78a69d92f22d37b0d073407ab3dc46959f8df51285c5b4ce04178"),
    1078: ("ec0ac8bac11402b2515dbe6142187b67c9022e2ba92bbb9a1b6b124b88af01f9",
           "7002185001864cd92d8274678237da066c17fa07339f6a46211de974dd61f9ef"),
    1079: ("7354215ffb14bfeb0edbb4f838eaec0bc20a9ab59cc080ca59e24ab1e1b1733b",
           "bd53b2aa2a4c49744b542ee7243090405f4246d2fae1b39ce55ec9b1f9ca9083"),
    1082: ("7e29e0cfd945b95f8a131011a394dc00a78d1d295369377360b2a3cc473f51c6",
           "f937c3ad1620bfbfb95544d75bd3cc45c9dd8571ad98395f6bb661f5af08def8"),
}
EXPECTED_SEALED = {
    1072: ("54485d7b86adabf97b92968587e22bcdb5bc8b5d0d948f655f45a5e47224fb13",
           "1596b5f465bea5443131521fe54225dd519a8a13809ca0c36cb61435e6b26135"),
    1073: ("6ca1b3c141f52796053a57a03bf89b92223eb5e1e2bae89376fe57a0538c138c",
           "6ca1b3c141f52796053a57a03bf89b92223eb5e1e2bae89376fe57a0538c138c"),
    1074: ("4da1bb9e09b5ad7ec966c3e4e4402821e0b3c012d558f39c99228848e41c583d",
           "4da1bb9e09b5ad7ec966c3e4e4402821e0b3c012d558f39c99228848e41c583d"),
    1075: ("5565cb1c1a75f97d56429907d0863fbe150e8a2b5ccf6d760263ec7c8f963188",
           "5565cb1c1a75f97d56429907d0863fbe150e8a2b5ccf6d760263ec7c8f963188"),
    1076: ("b1e152db22d7243b0085e31010768b144adaa642cd7ba73f7fb1f1c85210fc6b",
           "b1e152db22d7243b0085e31010768b144adaa642cd7ba73f7fb1f1c85210fc6b"),
    1077: ("4af84299b657a1c5cd835ed57c2684140bfe2934fcacb1cf01e0e5e489e580eb",
           "4af84299b657a1c5cd835ed57c2684140bfe2934fcacb1cf01e0e5e489e580eb"),
    1078: ("f9caec73aa8b3d1a4b18a6d1579fe288bce651387989c8c957a5f26621a9077c",
           "f9caec73aa8b3d1a4b18a6d1579fe288bce651387989c8c957a5f26621a9077c"),
    1079: ("ae92368bdc8f9d92a95b223a9e462850591539d2ba53123585be8114559488fb",
           "84ad7a63c4a2870ed5a72175de280600e39e816de9acae25fb3e5d230b324b5c"),
    1082: ("d904e6093f6f1e96beb570faf9140deb9e0b053794be257343f63f670be81367",
           "cf8754ac56aac02a08d14b6286579012b76fd40734744cba807303ec9cb82a31"),
}
EXPECTED_BINARIES = {
    "on32": "a2c211b97e9e01f4115791ebbea2d31d60549b753de2a0f641aa25648baeccb7",
    "on96": "5b6ce6571a7e45f3e9ff78b936177aeebb5b730d6807c0d92af998ebe4391664",
    "on128": "f1a7a41b5a2c04e58243cf97c29a9d4f1794b4eb2a86eee5a79fe26ad28a4694",
}


def sealed_digests(v4_out):
    """Digest of every sealed v4 FASTA, from its SEAL file."""
    lines = (v4_out / "SEAL.sha256").read_text().splitlines()
    return dict(reversed(line.split("  ", 1)) for line in lines)


def verified(v4_out, seal, arm, name):
    path = v4_out / arm / f"{name}.fasta"
    digest = fingerprint(path)
    if seal[f"{arm}/{name}.fasta"] != digest:
        raise ValueError(f"sealed v4 output digest mismatch: {arm}/{name}")
    return path, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--v4-evidence", type=Path, required=True)
    parser.add_argument("--bin-on64new", type=Path, required=True)
    for cap in NEW_CAPS:
        parser.add_argument(f"--bin-on{cap}", type=Path, required=True)
    for cap in RESIDUAL_CAPS:
        parser.add_argument(f"--bin-on{cap}", type=Path, required=True)
    args = parser.parse_args()
    out_dir = args.out
    v4_out = args.v4_evidence / "out-v4"
    binaries = {"on64new": args.bin_on64new}
    for cap in NEW_CAPS:
        binaries[f"on{cap}"] = getattr(args, f"bin_on{cap}")
    for cap in RESIDUAL_CAPS:
        binaries[f"on{cap}"] = getattr(args, f"bin_on{cap}")
    for arm, expected in EXPECTED_BINARIES.items():
        if fingerprint(binaries[arm]) != expected:
            raise ValueError(f"sealed v4 binary digest mismatch: {arm}")
    seal = sealed_digests(v4_out)
    started = time.monotonic()

    # Phase A: regenerate the nine declared cases and verify them against v4.
    cases = {seed: ensure_case(args.data_root, DENSE_POOL, seed)
             for seed in BOUNDARY_SEEDS + (RESIDUAL_SEED,)}
    cases_ok = True
    for seed, case in cases.items():
        for relative, expected in zip(("reads/R1.fastq.gz", "reads/R2.fastq.gz"),
                                      EXPECTED_READS[seed]):
            if fingerprint(case / relative) != expected:
                cases_ok = False
    reused = {}
    reuse_ok = True
    for seed in BOUNDARY_SEEDS + (RESIDUAL_SEED,):
        name = case_name(DENSE_POOL, seed)
        for arm, expected in zip(("off", f"on{PRIMARY_CAP}"),
                                 EXPECTED_SEALED[seed]):
            path, digest = verified(v4_out, seal, arm, name)
            reused[(arm, seed)] = path
            reuse_ok = reuse_ok and digest == expected
    for seed in BOUNDARY_SEEDS:
        name = case_name(DENSE_POOL, seed)
        for cap in SEALED_CAPS:
            if f"on{cap}/{name}.fasta" in seal:
                reused[(f"on{cap}", seed)] = verified(
                    v4_out, seal, f"on{cap}", name)[0]

    # Phase B: run exactly the 29 declared arms (resumable by verified digest).
    out_dir.mkdir(parents=True, exist_ok=True)
    records = {}
    records_path = out_dir / "runs.jsonl"
    if records_path.is_file():
        for line in records_path.read_text().splitlines():
            row = json.loads(line)
            output = out_dir / row["arm"] / f"{row['name']}.fasta"
            record = row["record"]
            if (output.is_file() and record["sha256"]
                    and fingerprint(output) == record["sha256"]):
                records[(row["arm"], row["name"])] = record

    def run(arm, seed):
        name = case_name(DENSE_POOL, seed)
        if (arm, name) in records:
            return
        record = run_arm(binaries[arm], cases[seed],
                         out_dir / arm / f"{name}.fasta",
                         out_dir / "logs" / arm / f"{name}.log")
        records[(arm, name)] = record
        with records_path.open("a") as handle:
            handle.write(json.dumps({"arm": arm, "name": name,
                                     "record": record}, sort_keys=True) + "\n")

    for cap in NEW_CAPS:
        for seed in BOUNDARY_SEEDS:
            run(f"on{cap}", seed)
    for cap in RESIDUAL_CAPS:
        run(f"on{cap}", RESIDUAL_SEED)
    for seed in (BOUNDARY_SEEDS[0], RESIDUAL_SEED):
        run("on64new", seed)

    # Phase C: seal every new output before any truth is opened.
    seal_outputs(out_dir, records)
    arms_ok = all(record["rc"] == 0 and record["sha256"]
                  for record in records.values())
    new64_ok = all(
        records[("on64new", case_name(DENSE_POOL, seed))]["sha256"]
        == EXPECTED_SEALED[seed][1]
        for seed in (BOUNDARY_SEEDS[0], RESIDUAL_SEED))

    # Phase D: open truth post hoc and score each arm/case once.
    cache = {}

    def scored(seed, path):
        key = (seed, str(path))
        if key not in cache:
            cache[key] = score_output(cases[seed], path)
        return cache[key]

    boundary = {}
    for cap in SEALED_CAPS + NEW_CAPS:
        rows = []
        for seed in BOUNDARY_SEEDS:
            path = (out_dir / f"on{cap}" / f"{case_name(DENSE_POOL, seed)}.fasta"
                    if cap in NEW_CAPS else reused[(f"on{cap}", seed)])
            off = scored(seed, reused[("off", seed)])
            rows.append({"seed": seed,
                         "off": off["score"],
                         "on": scored(seed, path)["score"],
                         "delta": scored(seed, path)["score"] - off["score"]})
        values = [row["delta"] for row in rows]
        boundary[cap] = {"mean": mean(values), "deltas": values,
                         "survives": mean(values) >= -50, "cases": rows}
    residual = {}
    for cap in (PRIMARY_CAP,) + RESIDUAL_CAPS:
        path = (reused[(f"on{PRIMARY_CAP}", RESIDUAL_SEED)]
                if cap == PRIMARY_CAP
                else out_dir / f"on{cap}" / f"{case_name(DENSE_POOL, RESIDUAL_SEED)}.fasta")
        off = scored(RESIDUAL_SEED, reused[("off", RESIDUAL_SEED)])
        on = scored(RESIDUAL_SEED, path)
        residual[cap] = {"off": off["score"], "on": on["score"],
                         "delta": on["score"] - off["score"],
                         "sha256": fingerprint(path),
                         "equals_sealed_on64":
                             fingerprint(path) == EXPECTED_SEALED[RESIDUAL_SEED][1]}

    g1 = bool(cases_ok and reuse_ok and arms_ok and new64_ok)
    g2 = boundary[28]["survives"]
    g3 = all(residual[cap]["equals_sealed_on64"] for cap in (96, 128))
    reasons = [name for name, ok in (
        ("g1-identity-or-digest-failed", g1),
        ("g2-cap-28-dense-not-surviving", g2),
        ("g3-residual-cap-dependent", g3)) if not ok]
    summary = {
        "schema": "ivanka.pcr-jackpot-umi-cap-boundary-v5.summary.v1",
        "experiment_rule": "cap-v5",
        "predeclaration_sha256": PREDECLARATION_SHA256,
        "boundary_seeds": list(BOUNDARY_SEEDS),
        "residual_seed": RESIDUAL_SEED,
        "new_caps": list(NEW_CAPS), "residual_caps": list(RESIDUAL_CAPS),
        "binaries": {arm: {"path": str(path), "sha256": fingerprint(path)}
                     for arm, path in binaries.items()},
        "cases_ok": cases_ok, "reuse_ok": reuse_ok, "arms_ok": arms_ok,
        "on64new_reproduces_sealed": new64_ok,
        "boundary": {str(cap): row for cap, row in boundary.items()},
        "residual": {str(cap): row for cap, row in residual.items()},
        "g1": g1, "g2": g2, "g3": g3,
        "go": g1 and g2 and g3, "no_go_reasons": reasons,
        "runs": {f"{arm}/{name}": record
                 for (arm, name), record in sorted(records.items())},
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"go": summary["go"], "reasons": reasons,
                      "boundary_mean": {cap: boundary[cap]["mean"]
                                        for cap in boundary},
                      "residual_delta": {cap: residual[cap]["delta"]
                                         for cap in residual},
                      "cases_ok": cases_ok, "reuse_ok": reuse_ok,
                      "arms_ok": arms_ok, "on64new_reproduces_sealed": new64_ok},
                     sort_keys=True))


if __name__ == "__main__":
    main()
