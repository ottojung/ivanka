# Single-snapshot diagnostic coverage

Use one authenticated benchmark-data frame to compare likelihood and
read-support coverage:

```sh
PYTHONPATH=.:benchmarks python -m benchmarks.assembler_bench.joint_diagnostic_coverage
```

For reproducible reporting on a known publication, specify both
`--snapshot-repository` and `--snapshot` with the existing signed repository
and exact commit. The same signature-verified read path is used as for
other publication audits.

Both coverage families validate the same report and must agree on the
eligible stage counts for every canonical cohort and coverage stage.
The command reports the complete signed count buckets, preserving
missing, refusal, measured, held-out and defined-value distinctions.
It does not open worker caches, compare two independently fetched tips,
change a proof or make a qualification claim.
