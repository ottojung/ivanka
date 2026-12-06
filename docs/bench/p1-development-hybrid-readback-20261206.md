# Development readback: current hybrid score

A development overlay's original diagnostic and `readback.json` retain
the historical final-MAX score and their exact v1 schema. They are
immutable execution evidence, and existing publication and recovery
verifiers still reproduce them unchanged.

The development campaign additionally writes a separate
`hybrid-readback.json` after verified terminal retention. It binds the
plan, exact diagnostic, input, manifest, generating truth, mounted
artifact, and final covered consensus. It uses exclusive raw alignment
for multi-truth synthetic cases, and covered final MiCall alignment for
single-truth inputs. The controller's new score/ratio refer to this
sidecar; historical values are explicitly labeled. Missing raw
alignment is unavailable, never zero or a historical final score.
An execution can be terminal-success while alignment is unavailable.

Original-input ratios use the six exact frozen rival arms projected
onto the same hybrid basis, not final-MAX rivals. Their input and frozen
results digest are checked; only available successful rivals contribute
to the maximum. Calibrated replacements have no ratio to original-input
rivals. This is a development diagnostic, not a formal P1 gate.

For existing retained overlays, replay without modifying any historical
receipt:

```sh
python -m benchmarks.expanded.p1_development_readback \
  --plan /path/to/plan.json --plan-sha256 EXACT_SHA256 \
  --out /new/path/legacy.json --hybrid-out /new/path/hybrid.json
```

Both paths must be new. Capacity recovery continues to verify the
legacy receipt and also checks any present new sidecar against the
same exact terminal source. Existing old campaigns do not acquire
retroactive sidecars or changed ratios.
