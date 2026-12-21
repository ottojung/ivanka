# Unicycler SPAdes failure classes and adapter diagnostics

Status: diagnostic evidence and one adapter logging repair; no image, canary
or benchmark arm. All Unicycler work is nonqualifying. Measured on
marceline-dev on 2026-12-13 against `origin/main 269ba1f`, which advanced to
`300aaba` during the run (this note is based on `300aaba`); the retained PX
receipts live under `/workspace/ivanka-exploratory-ten-20261121`.

## Failure classes

Of 548 retained Unicycler case receipts, 487 succeeded. The 61 failures are:

- **Memory ceiling.** Four physical kernel OOM kills (PX-R123, R130, R136,
  R141) record `oom_kill 1` and `memory.peak 3999997952`, the cgroup
  `memory.max` under the 4 GB policy limit; their container peaks are
  3.89-3.99 GB. Five more physical cases were stopped by the RSS sampler at
  the container ceiling. Six synthetic cases (H117, H131, H139, H158, H162,
  H166) were also stopped at the 4 GB policy limit, but by the host MiCall
  process tree (`host_micall_tree_sampled_rss_v1`, about 3.70 GB) while the
  Unicycler container peaked at only 511 MB at most (cgroup; sampled RSS at
  most 442 MB). Nine physical cases hit the
  wall limit with recorded peaks of 0.52-3.46 GB. These are the fixed per-arm
  resource policy being reached, not an adapter logic defect.
- **SPAdes coverage-model rejection on synthetic samples.** The twelve
  SPAdes errors are exactly H289-H303 (with H292, H296 and H300 succeeding).
  All peak below 0.9 GB and finish in 4.9-23.8 s, and 8-9 of the nine rival
  assemblers assemble each of those inputs. SPAdes refuses the low coverage,
  not a malformed input.
- **Opaque logging.** SPAdes prints its error text on stdout, and Unicycler
  echoes that stream only at verbosity 2. At the default verbosity the
  retained log ends in an empty `Error: SPAdes encountered an error:`.

## Reproduced cause

Error-free paired 150 bp reads at about one fold coverage make `spades-core`
exit 21. `Invalid kmer coverage histogram` is printed on stdout with an empty
stderr. Unicycler at the pin logs only the empty SPAdes error at
`--verbosity 1`, and logs the full cause at `--verbosity 2`. k-mer sizes 21,
25 and 27 all fail, so a smaller-k fallback is not a repair.

## Disproven memory-cap hypothesis

Unicycler passes `-m 1024` (GB) to SPAdes unless the caller overrides it. On
the retained PX-R159 trimmed reads, SPAdes k=27 `--isolate -t 2` peaked at
369,147,904 B with `-m 1024` (38.7 s) and 368,254,976 B with `-m 3` (43.5 s).
Capping the limit does not reduce memory, so no SPAdes memory option was
changed.

## Adapter repair

`ottojung/MiCall` branch `bench/unicycler-verbosity-20261213`, commit
`df3f960eca9c1bff03cc8e1d067e6220bbe948b9` (parent `5ad7874f`), adds
`--verbosity 2` to the fixed Unicycler argv and asserts it in the focused
adapter test (5 passed, ruff clean). It changes only retained diagnostic
detail.

The frozen lineage still names `5ad7874f`: it pins the adapter of the measured
pilot image, and a new pin without an admitted image build would name an
adapter that no image contains. Cut the pin over together with the
donor/adapter rebuild.

## Remaining work

The 2026-12-13 build attested donor `12ae8f12…` / `sha256:871c90d2…` and
final image `865b3924…` / `sha256:1259ca8e…` in
`frozen_unicycler_lineage.json`, and `frozen_unicycler_canary_plan.json`
binds those identities. Both images are now absent from the configured
store (verified 2026-12-21, see the
[image loss note](px-unicycler-image-loss-20261220.md)), so what remains is
not only admission: a window must rebuild the donor and adapter as a new
identity (or an external store backup must restore the exact one), then run
one physical and one synthetic canary under build-mode registry authority
(or supervisor dispatch under an armed watchdog), then migrate the registry.
Adopting the diagnostic `--verbosity 2` pin `df3f960e` would need its own
final-image rebuild first.
VICUNA remains blocked on the founder licence and contig-FASTA decisions.
