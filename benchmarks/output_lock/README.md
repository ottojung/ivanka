# Output lock

Intent 027 milestone 1: checks that break on any semantic change to the
assembler's output, added before the core is refactored. They live outside
the Ivanka build tree (`src`, `Cargo.toml`, `Cargo.lock`, `build.rs`,
`source_lints`, `tests`), so adding or updating them never changes a
measured build.

## Generated corpus (`lock.py`, run by CI)

`generate.py` writes a corpus with the synthetic benchmark generator
(`benchmarks/expanded/synthetic.py`): all 29 active families, seeds 0 and 1,
at 250, 500, 1,000, 2,000 and 4,000 read pairs, plus one 90,000-pair
ultradeep case (more than 65,535 oriented reads, which uses the wide read
index). Three cases also get plain, uncompressed FASTQ copies, and every
2,000-pair seed-0 case gets four read-derived seeds. It also writes the
242 realistic cohort cases up to 300-fold (`benchmarks/realistic`: 2x251
and 2x301 reads with indels, contamination and within-patient diversity,
eleven designs at 5x to 300x); the 1000x and 3000x cases are left out to
keep the job short. The eight mixture families (minority 5% and 30%,
complex mixture, equal strains, and the HCV-HIV and HCV-V3 mixtures at 15%
and 30%) get 20 more seeds at 2,000 pairs, and discordant pairs 20 more
seeds at 500 pairs (see "How strong the lock is").
Last, it writes the whole 464-case synthetic benchmark cohort (16 seeds of
every family at 10,000 normal pairs). The generator rebuilds it byte for
byte: all 928 read files match the digests in the cohort's `cohort.json` on
the benchmark host. It is the one generated set on which special-case
stages change the output (see "Which stages the corpus reaches").

`lock.py` runs a release `ivanka` binary on every case with no options (the
way MiCall runs it), on the plain copies, and with eight option sets on the
2,000-pair seed-0 cases: `--unphased-snv-audit`, `--seeds`, `--seeds` with
`--mas-anchor`, `--mas-anchor`, `--max-contigs 1` and `3`, and
`--max-pairs 400` and `120`. `manifest.tsv` records the SHA-256 of every
input file, and the exit code and the SHA-256 of every output file of all
2,154 runs (with the targeted cases below). A changed input digest means the generator changed, and the check
stops before comparing outputs.

```sh
cargo build --release
python -m benchmarks.output_lock.lock --binary target/release/ivanka
```

## Benchmark cohorts on MiCall's own inputs (`micall_host.py`)

MiCall does not hand Ivanka the raw reads. Frozen MiCall
(`micall/core/benchmark_assembler.py`) runs it on its trimmed reads, and
adds `--seeds` with the contigs of its V3 amplicon merge when there are
any. With `--seeds`, Ivanka takes its seeded path (native fragments) and
skips the read-backed pipeline. 135 of the 198 physical samples and 32 of
the 464 synthetic cases get seeds.

`micall_host.py` replays this exactly. For each case it runs the frozen
MiCall image with a stand-in `/usr/local/bin/ivanka` that keeps the files
and options MiCall passes and then stops MiCall, runs the binary under test
on them, and compares input digests, exit code and output digest with
`micall-host-manifest.tsv` (digests only). With the beta.1 build, all 198
physical outputs and all 347 synthetic outputs that the beta.1 measuring
campaign kept are byte for byte the FASTA MiCall got in that campaign. It
takes about four hours with three jobs.

```sh
CONTAINERS_STORAGE_CONF=... python -m benchmarks.output_lock.micall_host \
  --binary target/release/ivanka --physical-spec PHYSICAL_SPEC.json \
  --synthetic-cohort COHORT_DIR --scratch DIR
```

`host.py` runs the binary on the same cases' raw reads with no options and
compares with `host-manifest.tsv`. It is quicker, but it is not how MiCall
runs Ivanka, so it guards the raw-read behaviour only.

## Which stages the corpus reaches

Ivanka prints an `IVANKA_*` line on standard error each time a stage makes
a decision. Counting those lines with the beta.1 build shows which stages
can change the output on which inputs:

| Inputs | Cases | Special-case stages that fire |
| --- | --- | --- |
| 198 physical samples, MiCall's inputs | 198 | seeded-path fragment stages on 135; novel path and novel append on 9; tandem split and drop, fusion repeat and residual graph on 1 each |
| 464-case benchmark cohort, MiCall's inputs | 464 | 28 of them; nine fire on no generated input below (tandem split and drop, collinear split, collapsed-repeat split, mosaic split, reservoir pair and three primary-choice rules) |
| Earlier corpus and seeded retest, raw reads | 1,853 | 11 |

Six stages never fire on any input: late alternate, late append, shadow,
residual-fragment emission, rescue append and phase variant. Each sits
behind a cargo feature that is off by default, so the default build does
not contain them. Step 1 of the simpler core (docs/model-core.md) removes
them on the integration branch.

## How strong the lock is

A mutation audit, run in December 2026 on the beta.1 build tree, changed one
token at a time (a comparison, an operator, a constant) at 400 randomly
sampled places in `src/` and rebuilt. 6 changes did not build. Each of the
other 394 was run against the lock as it grew:

| Step | Changes caught | Still uncaught |
| --- | --- | --- |
| The first lock (526 runs, raw generated reads) | 153 | 241 |
| Adding the 464-case benchmark cohort | 43 | 198 |
| Seeded retest: seeds 2 to 21 of every family, 500 and 2,000 pairs (1,000 cases) | 1 | 197 |
| Second seeded retest: seeds 22 to 41 of every family, 500 and 2,000 pairs (1,160 cases) | 7 | 190 |
| Third seeded retest: seeds 42 to 61 of every family, 500 and 2,000 pairs (1,160 cases) | 8 | 182 |
| Fourth seeded retest: seeds 62 to 81 of every family, 500 and 2,000 pairs (1,160 cases) | 1 | 181 |
| Reading each uncaught change, then 16 targeted cases built for it (`targeted.py`) | 19 | 162 |
| A second round of targeted cases (`targeted_b.py`) | 25 | 137 |
| A third round of targeted cases (`targeted_c.py`) | 9 | 128 |
| A fourth round of targeted cases (`targeted_d.py`) | 23 | 105 |

The cohort's catches came from complex mixtures (29), equal strains (5),
coverage holes (4), clonal (3) and 30% minorities (2) at 10,000 pairs. The
one seeded catch was a 500-pair discordant-pairs case, so the lock also
holds seeds 2 to 21 of that family at 500 pairs. The second seeded retest
caught 7 more, all at 2,000 pairs: four with complex mixtures (seeds 24 and
27), one each with equal strains (seed 29), homopolymer slippage (seed 37)
and ultradeep reads (seed 26). Each catch was confirmed by running the
reference build and the changed build on that case again. So the lock
took seeds 2 to 41 of every mixture family, homopolymer slippage and
ultradeep at 2,000 pairs. The third seeded retest, on seeds 42 to 61, caught
8 more: three with complex mixtures (seeds 45 and 57) and two with 30%
minorities (seed 58) at 2,000 pairs, one each with coverage holes (seed 49)
and amplicon hotspots (seed 47) at 2,000 pairs, and one with discordant
pairs at 500 pairs (seed 42). So the lock now holds seeds 2 to 61 of every
mixture family and of coverage holes and amplicon hotspots at 2,000 pairs,
and of discordant pairs at 500 pairs. The fourth seeded retest, on seeds 62
to 81, caught one more, with a 500-pair overlapping mates case (seed 73), so
the lock also holds seeds 2 to 81 of overlapping mates at 500 pairs (2,052
runs then). A fifth seeded retest, on seeds 82 to 101, was stopped at 106 of
the 181 changes with none caught: more random seeds of the same families
had stopped paying off.

So each of the 181 changes was read in its code instead
([docs/bench/output-lock-survivors-20261225.md](../../docs/bench/output-lock-survivors-20261225.md)).
36 are equivalent: no input can show them (code compiled only with a cargo
feature the default build leaves off, a value that only reaches a progress
line on standard error, or a test an earlier check makes impossible). 142
are reachable: some input would change the output, and the page says what
that input looks like. 3 are unclear. Targeted inputs were built for 63 of
the reachable changes, and 16 small cases caught 19 of them. Those cases
are in `targeted.py` and run in the lock as `targeted-<name>` with the
options in their `args.txt`. They test what no
generated family reached: input checking (mate headers, a 20-nt read, an
empty record, a flag with no value), more than four `--seeds` contigs, the
read-backed end trimming and depth islands, the fusion split, and a long
perfect tandem repeat.

Two of the catches, and one input that caught nothing, show behaviour worth
fixing rather than only locking:

- **End trimming depends on read order.** The read-backed depth that decides
  end trimming and depth islands is counted on the first 80,000 read pairs
  only. When those pairs cover part of the genome (`sortL`: a 6-kb genome,
  the first 80,000 pairs from its right half, 3,000 more over all of it),
  Ivanka assembles the whole genome and then writes about 3.7 kb of it.
- **A long perfect tandem repeat gives no output** (`tandem160`: 2.5 kb,
  18 copies of a 160-nt unit, 2.5 kb). Every extension loops until the
  25,000-nt path limit rejects it, so no contig is written.
- **One 65-kb `--seeds` contig with reads of a 3-kb genome gives no
  output**, although the reads alone assemble the genome. This input caught
  no audit change, so it is not in the lock.

The lock records today's behaviour on `sortL` and `tandem160`; a fix updates
the manifest as an intended change.

A second round aimed at the stages whose decision never flipped. Eighteen
more cases (`targeted_b.py`) catch 25 changes: 9 in the MAS extension under
`--mas-anchor`, 9 in the contained-primary rule and its breadth tests, 5 in
the complete-pair and discordant rules, and 2 in path eligibility. The lock
now has 2,086 runs. One more change (1494, the MAS minimum overlap 25 to 24)
turned out to be equivalent: a 24-nt overlap still has to pass the anchor
check, which needs a 25-nt match that cannot exist there.

Most of these cases work through three properties of the input that
deserve a fix of their own:

- **Seed k-mers are counted on the first 50,000 pairs only**, so reads
  placed after that never seed the ordinary assembly.
- **Read pairs too short to hold a 31-mer still count in the 15% pair-share
  floors.** Such reads are normal in trimmed data. In `rep_floor15`'s setup (`rep_dl220`'s two strains without its extra genome), adding
  12,500 or more pairs of 20-nt reads, which carry no usable sequence,
  turns one 3,018-nt contig into two different contigs (1,145 and
  2,864 nt).
- **Moving about 3% of pairs past the first 80,000** changes the primary
  choice and splits the output (the `hole_` cases): the same read-order
  dependence as the end trimming above.

A third round screened mutants of all 97 remaining reachable changes on the
inputs where their stage runs, then aimed inputs at about 30 of them. Nine
cases (`targeted_c.py`) catch 9 more: the reservoir search's 10% strain
share (2), its placed-pair share (1), residual-graph admission at exactly
5% novel pairs (1), the pair-cover length ratio (1), two-strain independent
paths (1), circle repair on a linear genome with short repeated ends
(1), and the collapsed-repeat split minimum (2). The lock has 2,095 runs.
Change 4132 is equivalent (with one placed pair every alternative has no
novel pairs, so the original admits nothing either). Changes 1916 and 1940
look equivalent on the repair path, which never sees a 2,500-nt core, but
their other caller was never reached, so they count as unclear. The split
rescue never fired on any input tried, so its 12 changes are untested.

The round also found output that looks wrong:

- **Small circles.** Circular genomes of 600 to 1,200 nt all come out as
  one 2,831-nt contig; circles of 3,600 to 5,000 nt keep a 512-nt duplicate
  at the end.
- **Repeated ends.** Linear genomes whose two ends are the same 300 to
  400 nt come out longer than the genome.

A fourth round (December 30) made the two stuck rescues fire for the first
time. Two strains built as R + body + R, sharing one 100-nt end repeat, are
joined into one contig, and the reservoir keeps each strain as its own
piece: with 5% random divergence and 6 to 8 kb bodies the split rescue
fires, and with evenly spaced divergence (no shared 31-mer) and 12-kb bodies
the collinear rescue fires, just over its 90% span test. Nineteen cases
(`targeted_d.py`) catch 23 changes: 8 in the split rescue and its placement, 2 in the
collinear rescue, 5 in the one-base haplotype and SNV audit rules, 4 in the
seeded fragment stages, 2 in the pair cover's breadth tie, and one each in
the depth index and the reservoir pool's length floor. Six more are equivalent:
346, 382 and 384 (the union-shadow result is not used by the default build),
2955, 5134, and the unclear 674 (no hash map is iterated in an order that
reaches the output). The lock has 2,114 runs.

Three of these cases lock output that looks wrong, so a fix there is an
intended change that updates the manifest:

- **The audit option changes the ordinary FASTA** (`snv_end2975`): the
  one-base haplotype rules run only with `--unphased-snv-audit`, so this
  case writes two contigs with the option and one without, although the
  audit header says `ordinary_micall_fasta_unchanged=true`.
- **Reverse-complement duplicates** (`snv_tiny128`): the one-base haplotype
  rule compares contigs in their given orientation, so the reference writes
  A, B, the reverse complement of B and the reverse complement of A.
- **A short repeat splits a covered genome** (`rep9x70`): nine copies of a
  70-nt unit make a fully covered 6-kb genome come out as three pieces
  (with eight copies it is one contig), because 31-mers placed more than
  eight times are left out of the depth index.

The round also saw a 65-kb genome with one coverage gap give an empty
FASTA, even with the whole genome as `--seeds` (every path is over the
25,000-nt limit), and 1,000 mate-swapped duplicate pairs change which
pieces are written (they merge in the distinct-pair tables but still add
depth). Neither input catches an audit change, so neither is in the lock.

The 105 changes still uncaught: 44 equivalent, 4 unclear (1474, 1916,
1940, 4852), and 57 reachable with no input yet. The survivors page
lists every one by area of the code; the rounds' notes are with the case
docstrings.

### Audit B (fifth round)

A second sample of 400 changes ("audit B", December 30, again on the beta.1
tree, whose `src/` is main's) ran against the 2,114-run lock: first a screen
on the runs that caught earlier changes, then every run. When it stopped (a
machine restart ended it early), 227 changes were caught, 1 did not build,
55 had only passed the screen and 117 had survived every run. Each of the
117 was read in its code, as for sample A:
`auditB-classification.tsv` gives each one's class, the reason and the case
that catches it. 42 are equivalent (code behind a cargo feature that is off,
values that only reach standard error, a test made impossible by an earlier
one, or a different route to the same value), 2 are unclear (1672, 1994) and
73 are reachable. Twenty-eight cases (`targeted_e.py`) catch 29 of the
reachable ones, each confirmed by the rerun rule on the cases as the module
writes them: input checking (a 65,535-nt read, `--max-contigs 0`), the seed
quota under `--max-contigs 3`, the SNV test's left bound, the
single-component supplement and its abundance band (two unrelated genomes,
one at 11 to 16%), the primary-support and path-breadth floors, the 2,000-nt
insert bound, read-backed depth from 31-nt reads, end trimming and island
ties, presentation tiling, the reservoir search at exactly half the pairs
placed, the contained-primary floor and two native-fragment thresholds. The
lock has 2,142 runs. The other 44 reachable changes have no input yet; the
table says what one needs and, where tried, what did not work.

Two side findings: a tandem split whose first copy runs past the start of
the second (change 1054) needs overlapping copies, for example three in
tandem, which no input builds;
and the seed-sampling cut at 50,000 pairs (changes 919 and 870) did not show
in the output, because later stages assemble the region anyway.

### Round 6

A sixth round (December 30) went back to the 44 reachable audit-B changes with
no input. Nine cases (`targeted_f.py`) catch 10 of them, each confirmed by the
rerun rule on the case as the module writes it:

- **Repeat join** (5 changes: 2513, 2547, 2548, 2566, 2567). Two unrelated
  3.5-kb genomes, one ending and one starting with its own copy of a 560-nt
  repeat (the copies about 57% identical), are written as two contigs, and the
  second loses 150 nt of its repeated start. Variants put the overlap's score
  exactly on the floor (net 60), leave less than 256 nt of one contig outside
  the overlap, and plant short shared words in the bodies so that the shared
  15-mers are 1.2% (over the 1% guard) or exactly one over it (38 x 100 =
  3,799 + 1).
- **Polish floor** (2399): a 1,019-nt genome whose contig is exactly 999 nt
  before the terminal polish.
- **Tandem split** (1067, 1054): a 1,514-nt segment twice in one genome, so
  the copy hits span exactly 1,499 nt; and three copies of a 2,100-nt unit in
  tandem, so the first copy runs past the start of the second.
- **Reservoir search union floor** (4567, 4569): `targeted_c`'s two-strain
  reservoir case plus 570 or 600 pairs of a third, shorter strain, which put
  the best pair's union at 90.42% and 89.99% of the placed pairs.

The nine cases add about 4.5 s of single-thread run time (each under 1 s).
The lock has 2,151 runs. Change 2566 was described wrongly in round 5: it
turns the refusal into `shared * 100 > total + 1`, an exact tie, not a
`shared + 100` test. Of audit B's 73 reachable changes, 39 are now caught and
34 still have no input. Tried this round without a catch: 3221 (the repeated-
primary test at 1%, with 60- to 100-nt copies in `targeted_b`'s complete-pair
genomes), 3203 (the same genomes with a 1.5- to 1.8-kb A) and 2346 (the
novel-path gate needs a second contig of exactly 80% of the longest next to
supported novel paths; in the two-strain cases the second contig stays about
as long as the first).

### Round 7

A seventh round (December 31) read the 47 audit-B survivors that round 5 had
left unread (they finished their full runs on a second machine after the
restart). `auditB-classification.tsv` now covers all 164 survivors. Of the
47, 12 are equivalent (the count-min sketch is only a prefilter before exact
counts, a cache limit, a count that only reaches standard error, a merit
shifted uniformly, a test implied by another, spans that always have
`lo < hi`, an array read only up to `length`, a polish loop that differs only
when its budget is spent, an audit window that always equals a parent window,
and the incremental cycle scan forced to its full-rescan equivalent), 2 are
unclear (1684: the refill and extension after recycling then always run;
3429: the near-boundary test differs only with 0 or 1 assigned pairs) and 33
are reachable. One of the reachable ones (2305, the island density floor) is
already caught by round 5's `ihole_102`: the audit ran on the lock before
`targeted_e.py` existed. Twenty-one of the other reachable ones were rerun
against all 37 round 5 and 6 cases with no catch; the rest (3205, 3478, 4051,
4067, 4521, 4525, 4638, 5048) and the two unclear ones have not been rerun
against them yet.

Three cases (`targeted_g.py`) catch three more, each confirmed by the rerun
rule on the case as the module writes it:

- **`--max-contigs 1000`** (`maxc1000`, 5223): the largest accepted value.
- **Repeat-join guard at 0%** (`rj_seg1`, 2568): `targeted_f`'s pair with one
  shared 24-nt word (0.3% of the 15-mers), so the reference still joins.
- **An equal-mate pair** (`frag_self14`, 1656): a fragment in 13 pairs with
  random mates and one pair (U, reverse complement of U), so its support is
  14 and the reference drops it; voting twice for that pair keeps it.

The three cases add under 1 s of single-thread run time. The lock has 2,154
runs. Tried without a catch: the native support floor at exactly 15 pairs
(1704, and 1640 with the fragment as mate 2; from 15 pairs on the fragment is
written whatever that stage decides), the shared-word guard on 14-mers (2570,
words of 22, 22, 22 and 24 nt) and the SNV test with a third genome of
another length (608).

Audit B at the end of round 7 (400 changes): 235 caught by the lock the audit
ran against, 43 caught by targeted cases (rounds 5 to 7), 54 equivalent,
4 unclear (1672, 1684, 1994, 3429), 63 reachable with no input yet, and 1 that
does not build.

## When milestone 1 is done

Intent 027 asks for tests that break on any semantic change to the
assembler's output. The lock meets that in two parts.

1. **Every benchmark input is locked.** The CI lock holds the whole
   464-case synthetic cohort, the realistic cases up to 300-fold and the
   generated corpus; the MiCall-input lock holds the 198 physical samples
   and the cohort as MiCall runs Ivanka on them. So any change to the
   output on any input the benchmark scores fails a check, with no
   sampling involved.
2. **Changes beyond the benchmark are audited.** A mutation audit of at
   least 400 sampled single-token changes runs against the CI lock (a
   MiCall-input run per change would take hours, so the audit uses the
   generated inputs, whose seeded runs exercise the seeded path). Every
   change that no locked run catches is then read in its code and sorted:
   equivalent (no input can show it; the reason is written down), unclear,
   or reachable (some input would change the output; the input is
   described). For each reachable change a small targeted case is built in
   `targeted.py`; a case that catches a change joins the lock. Random
   seeded retests of the generated families are no longer the method:
   four rounds of 1,000 to 1,160 cases caught 17 changes between them, and
   the fifth caught none in 106 tries.

The milestone is done when both parts hold on main's build:

- Every uncaught change in the audit is read. An equivalent one has its
  reason written down; an unclear one is settled as equivalent (with its
  reason) or reachable; and each reachable one has a case in the lock that
  catches it. A case is a small one in `targeted.py` where that works; a
  change that only shows on a large input (for example change 754, which
  needs about 2.1 million pairs) may be caught by a larger case or by a
  unit test of the decision in `src/`.
- "Output" means what MiCall reads: the exit code and the files written.
  Standard error is not output. Only the default build (no extra cargo
  features) is locked.
- The audit sample was drawn on the beta.1 tree. Before the milestone is
  marked done, a fresh sample of at least 400 changes is drawn on main's
  build and goes through the same steps.

At the last count (January 1, 2027), of the beta.1 sample, 61 changes that
no locked run catches were checked against unit tests of the decision in
`src/` ([beta1-sample-unit-catches.tsv](beta1-sample-unit-catches.tsv)):
59 are caught (7 by tests that already existed on main, the rest by tests
written for them, each seen to fail with its change applied), 4554 is
equivalent and 674 stays unclear. 2611 and 3819 were the last open ones:
a near-cycle test with 300 missing end letters and a collinear pair test
with two strains 5% apart catch them. The 4
unclear changes of the first rounds (1474, 1916, 1940, 4852) are caught by
unit tests too, so the table now lists 65 changes. Of audit B (every change read),
5 reachable changes are open and none unclear; change 1596 was settled as
equivalent (its reason is in the table). 61 changes are caught by unit
tests of the decision in `src/` (the `caught_by_case` column says `unit:`
and the test module): 51 by tests written for them, each seen to fail with
its change applied, and 10 by tests that already existed. The 5 open ones
(870, 1632, 2401, 4943, 4944) sit in code that the development branch has
already rewritten (the solid seed filter's floor, the mate identity, the
left polish loop, the deep-rescue floor), so they are left for the fresh
sample drawn on main's build once that code reaches main.

## Intended changes

When a change to the output is intended, rerun either check with `--update`
and commit the new manifest with the change.
