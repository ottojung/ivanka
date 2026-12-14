# Reconciliation: sealed strand v1 predeclaration status on 2026-12-14

## Identity

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1.
- Host: `marceline-dev` (`hostname` verified). The issue body places this work
  on marceline-dev; no newer message redirects it.
- Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
  `/workspace/nfnOajFUWlf2go4d76uUbW-choice-x0Ksvf-20261214/ivanka` at
  `origin/main` `43011e4bb79d5b3972c469c34b174700f289d6c0` (fetched
  2026-12-14). No shared checkout was edited.
- `AGENTS.md` sha256 `75d6965d...` and
  `docs/intents/021-alignment-ram-qualification.md` sha256 `9205af50...` were
  read at this main.

## The sealed experiment was already executed

The recovered predeclaration
(`PREDECLARATION-v1-recovered.md`, sha256 `9438052e...`) was written and
posted on 2026-12-11T14:29Z. The same agent then ran it and recorded:

- **v1 (seeds 1008-1023): NO-GO**, sole failing condition
  `jackpot-not-suppressed` (jackpot mean delta -23.31 against a required
  <= -100; 14/16 cases exactly zero).
- Post-seal diagnosis: copies were accumulated per exact k-mer identity, but
  sequencing errors disperse one molecule across k-mer variants (median 1 copy
  per (k-mer, molecule, placement) versus about 760 per (molecule, placement)).
- **v2 predeclaration** `d355a95a...` kept the coordinate, `COPY_CAP = 64`,
  pools, metric and the whole GO/NO-GO rule, counted copies per placement and
  dropped undecidable mate-overlap pairs instead of falling back to read
  placements. It used fresh seeds 1024-1039 and did not rerun v1.
- **v2 (seeds 1024-1039): GO**, no failing condition: clonal -155.34
  (16/16 negative), sparse jackpot -345.13 (16/16 negative), jackpot-dense 0.00,
  independent-dense +1410.10 (16/16 positive), independent 0.00,
  coordinate-collision -155.34 (declared tradeoff), umi-collision -163.50,
  umi-error -155.34, pooled safe mean +313.69. Identity I1/I2 byte-exact, all
  arms rc0, both seals 271/271.

These are already sealed results. Re-running the matrix would repeat sealed
work, which the issue's own instructions and the repository's no-rerun rule
forbid, and v2 already supersedes v1. This invocation therefore did not rerun
any arm or case.

## Independent check of the sealed decisions

`scripts/verify_sealed_decisions.py` re-reads the durable agent log, extracts
the recorded per-pool means and positive/negative/zero counts (no case data, no
assembler), and applies the binding v1 GO rule itself. Output
`sealed-decisions-recheck.txt`:

- v1 -> NO-GO, `['jackpot-not-suppressed']`, pooled safe mean 485.12605
  (sealed 485.126045) - decision matches.
- v2 -> GO, `[]`, pooled safe mean 313.68815 - decision matches.

## Branch verification

`work/x0Ksvf-strand-invariant-20261211` is at `27c85831`, pushed, remote tip
matching. Three commits on `d3fb50a5`, each Otto Jung author/committer and
GPG-signed; `verify-otto-commit --repo . 27c85831` reports OK with the
8dGA contributor trailer:

- `bf0cdf94` molecule support through extension consensus and read-backed
  statistics
- `059de5b5` default-off strand-invariant fragment-coordinate experiment (v1)
- `27c85831` per-placement copy correction (v2)

## In-memory fixture validation at the sealed tip (no case runs)

A detached worktree at `27c85831` was built and tested with a dedicated target
directory:

- `cargo fmt --all -- --check` rc 0.
- `cargo test --locked --all-targets --features
  umi-multimolecule-strand-experiment`: 230 + 51 + 13 + 6 tests passed,
  0 failed (`cargo-test-strand.log`).
- `pytest` on `benchmarks/test_pcr_jackpot_umi_strand.py` and
  `benchmarks/test_pcr_jackpot_umi_molecule.py`: 15 passed
  (`pytest-strand.log`).

## What remains

No new matrix is justified by this task. If a future decision ever requires a
fresh run under the v1 rule, the exact command is in the recovered
predeclaration and the sealed `COMMANDS.txt` recorded by the original agent;
it must use a new predeclaration because seeds 1008-1023 are consumed and v2
already superseded the fallback rule. The feature stays default-off; there is
no integration, enablement, qualification, MiCall, RAM or Psi claim here.
