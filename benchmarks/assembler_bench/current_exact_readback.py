"""Generate a separate fully verified current-cohort coverage registry."""
import argparse
import json
from pathlib import Path

from .current_exact import Readback
from .current_inputs import physical
from .current_inputs_v6 import synthetic


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("synthetic", "synthetic-data", "synthetic-runner", "real",
                 "real-data", "runner", "attestation", "images",
                 "physical-witness", "physical-attestation",
                 "exact-real", "exact-synthetic", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--real-retries", type=Path)
    a = p.parse_args(argv)
    images = json.loads(a.images.read_text())
    builder = Readback(a.exact_real, a.exact_synthetic)
    real, _ = physical(a.real, a.real_data, images, a.attestation, a.runner,
                       a.physical_witness, a.physical_attestation,
                       retries=a.real_retries, coverage=builder)
    print("REAL_READBACK", len(real), dict(builder.counts), flush=True)
    syn, _ = synthetic(a.synthetic, a.synthetic_data, images, a.attestation,
                       a.synthetic_runner, coverage=builder)
    print("SYNTHETIC_READBACK", len(syn), dict(builder.counts), flush=True)
    print("VERIFIED_EXACT_REGISTRY", builder.write(a.out), flush=True)


if __name__ == "__main__":
    main()
