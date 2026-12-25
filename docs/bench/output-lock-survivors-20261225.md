# Output lock: the 181 uncaught code changes, read one by one

December 25, 2026. Build tree: beta.1. Reference binary: a release build of that tree.

## What this is

The output lock's mutation audit changed one token at a time at 400 sampled places in `src/` (a comparison, an operator, a constant). After the lock, four rounds of extra random seeds and part of a fifth, 181 of those changes still produce byte-identical output on every locked input. The lock README calls them "unobservable code": each "touches a decision whose outcome is the same on every input the project knows".

Instead of adding more random seeds, I read each of the 181 changed lines in context and sorted them into three groups:

- **(a) equivalent**: the change cannot alter any output on any input. Examples: the code is only compiled with an experimental feature that the default build leaves off, it only feeds a progress line on standard error, it computes the same value by a slower route, or an earlier check already makes the changed test impossible.
- **(b) reachable but unexercised**: some input would make the output differ. The table says what that input looks like.
- **(c) unclear**: probably equivalent, but I could not prove it.

Then, for a sample of the (b) group, I built small targeted inputs and checked whether they really expose the change. A change counts as **killed** only when the reference build repeats its output on a second run and the changed build repeats its different output on a second run (the same rule as the retest script). Exit codes count, so "the reference rejects the file, the change accepts it" is a kill.

## Results in one paragraph

Of the 181 changes, **36 are equivalent** (no input can show them), **142 are reachable** (a concrete input would change the output) and **3 are unclear**. I built targeted inputs for 63 of the reachable changes and **19 were killed** by 16 small inputs; none of them needs more than 83,000 read pairs. The rest of the tried changes need inputs I did not manage to build in the time (the table notes what was tried).

## By area of the code

| Area | Changes | (a) equivalent | (b) reachable | (c) unclear | Killed by a targeted input |
| --- | --- | --- | --- | --- | --- |
| Primary choice and independent-path rules | 44 | 7 | 37 | 0 | 0 |
| Rescue stages | 23 | 0 | 23 | 0 | 0 |
| Candidate ranking and redundancy | 15 | 2 | 13 | 0 | 0 |
| MAS evidence (`--mas-anchor`) | 14 | 2 | 11 | 1 | 0 |
| Collapsed-repeat and fusion splits | 14 | 3 | 11 | 0 | 4 |
| Extension, forks and cycle detection | 10 | 8 | 2 | 0 | 1 |
| Other seeded fragment stages (`--seeds`) | 9 | 4 | 5 | 0 | 1 |
| Read-backed end trimming and depth islands | 9 | 0 | 9 | 0 | 9 |
| Output shaping | 8 | 1 | 6 | 1 | 0 |
| Residual peeling and high-depth seeds | 8 | 2 | 6 | 0 | 0 |
| Read loading and hashing internals | 7 | 5 | 1 | 1 | 0 |
| Circle and near-cycle repair | 7 | 1 | 6 | 0 | 0 |
| Reservoir and tandem stages | 5 | 0 | 5 | 0 | 0 |
| Input files and command line | 4 | 0 | 4 | 0 | 4 |
| SNV audit (`--unphased-snv-audit`) | 4 | 1 | 3 | 0 | 0 |

## What the targeted inputs show

1. **Random seeds of the existing families will not reach most of these.** Every kill below came from an input that is shaped on purpose: an odd header, a short read, a flag without its value, reads in a deliberate order, a genome with a perfect tandem repeat, more seeds than the lock passes. None needed a big input: the largest is 83,000 read pairs of a 6-kb genome.

2. **End trimming depends on read order.** The read-backed depth that decides end trimming and depth islands is counted only on the first 80,000 read pairs of the file. If those pairs happen to cover only part of the genome, Ivanka trims the rest away even when later pairs cover it fully. Example (`sortL`): a 6-kb genome, the first 80,000 pairs come from its right half, 3,000 more pairs cover all of it; Ivanka assembles the whole 6 kb and then writes only about 3.7 kb. All nine trimming and island changes were killed this way. MiCall's inputs are not sorted, so this is unlikely in production, but it is a real dependence on read order, and the lock had no input that exercises it.

3. **A long perfect tandem repeat gives no output at all.** With 2.5 kb of unique sequence, 18 copies of a 160-nt unit, then 2.5 kb more (`tandem160`), the reference writes zero contigs: every extension loops around the repeat until the 25,000-nt path limit rejects it. Change 134 (the cycle check needing 4 instead of 8 distinct anchors) stops at the repeat and writes contigs. So the 8-anchor rule decides between "no output" and "some output" on such genomes. Viral genomes in scope rarely have perfect repeats this long, but the behaviour is worth knowing.

4. **The lock passes at most four `--seeds` contigs.** With the default `--max-contigs 16` the seed quota is five, so the fifth seed is never tested. Six unrelated low-depth genomes with one seed each (`seeds6x`) kill change 4926.

5. **Input checking is not locked.** Mate headers that both say mate 1, a read shorter than 31 nt, an empty FASTQ record, and a flag given last without its value all expose a change (697, 776, 721, 5228). Short and empty reads are normal in trimmed data, so the read-length guard (776) matters for MiCall's trimmed inputs; the MiCall-input lock covers those, but the CI lock used by the audit does not.

6. **Whole stages seem never to change their decision on the corpus.** Many survivors sit in stages that run on the corpus but whose final yes/no apparently never flips (judging by which changes survive): the MAS extension (`--mas-anchor`; with change 1475 MAS never extends anything, and still no locked output moves), the split rescue, the collinear rescue, the contained-primary and complete-pair primary rules, and the residual peeling's second round. For these, a single input on which the stage really changes the output would likely catch several changes at once. I did not find such inputs in the time available for the rescue and primary-choice stages (see the "Tried, not killed" notes in the table).

7. **Fusion split cases are missing from the CI lock.** One input whose first 80,000 pairs leave an unbridged gap (`gap2`, also `isl2small`) makes the fusion split fire and kills four changes (3606, 3660, 3679, 3710).

8. **A side finding.** Supplying one 65-kb `--seeds` contig together with reads of a 3-kb genome (`longseed65000`) makes Ivanka write no contigs at all, although the reads alone assemble the genome. I did not dig into why.

## What this means for milestone 1

The README's description of the 181 survivors as "unobservable code" holds only for the inputs the project knows. By reading the code, about four in five of them are reachable by some input, and 19 were killed by small targeted inputs. Adding the killing inputs below to the CI lock closes those 19 and tests stages the lock does not reach today (read-order-dependent trimming, depth islands, fusion split, five or more seeds, input checking). The 36 equivalent changes can be dropped from the audit's count, since no input can show them. The founder's rule ("tests that break on any semantic change to the assembler first, then refactor") is therefore not met yet for the (b) group: those decisions still have no test that would notice a change.

## Targeted inputs

The killing cases are in `benchmarks/output_lock/targeted.py`, which regenerates each one byte for byte, and the CI lock runs them as `targeted-<name>`. The inputs that were tried and did not kill anything, and the harness that applied each change and compared builds, were kept with the audit's working files, not in the repository. Run the reference the way the lock does:

```sh
python3 -c 'from benchmarks.output_lock import targeted; targeted.CASES["sortL"](__import__("pathlib").Path("/tmp/sortL"))'
ivanka --reads1 /tmp/sortL/R1.fastq.gz --reads2 /tmp/sortL/R2.fastq.gz --output out.fa
```

`args.txt` in a case lists extra arguments (`SEEDS` stands for the case's `seeds.fasta`).

| Case | Kills | What it is |
| --- | --- | --- |
| `hdr_both1` | 697 | both mates' headers say mate 1 (the reference rejects the pair, the change accepts it). |
| `shortread20` | 776 | one read cut to 20 nt (the change crashes). |
| `emptyread` | 721 | one empty FASTQ record (the change rejects the file). |
| `flaglast` | 5228 | --max-contigs given last, with no value (the change panics, exit 101 instead of 1). |
| `seeds6x` | 4926 | six unrelated 1.5-kb genomes at about 25-fold, one 150-nt --seeds contig from each. |
| `sortL` | 4880, 4886 | left trim (contig in forward orientation, first 80k pairs from 3,000-6,000). |
| `sortR` | 4880, 4886 | first 80k pairs from 0-3,000 (contig comes out reverse-complemented). |
| `sortL5` | 4888 | a right-end trim in contig coordinates (other genome, contig reverse-complemented). |
| `gap3` | 4890 | a left trim with a small extra island (first 80k pairs from 1,100-1,400 and 1,700-6,000, insert 250). |
| `island` | 2296, 2306 | two depth islands (first 80k pairs from 0-800 and 1,300-6,000); the island rule trims. |
| `isl2small` | 2325, 3606, 3660, 3679, 3710 | two 400-nt islands (fewer than 500 good positions each); also triggers a fusion split. |
| `islA530` | 2299 | an island of exactly 500 good positions (530-nt region) and a smaller one. |
| `tie1028` | 4881 | first well-covered contig position exactly 1,024 (the contig starts 4 nt into the genome). |
| `gap2` | 3606, 3660, 3679, 3710 | first 80k pairs from 1,500-3,000 and 3,300-6,000 (fusion split fires). |
| `tandem160` | 134 | 2.5 kb + 18 copies of a 160-nt unit + 2.5 kb; the reference writes no contig (path rejected at 25,000 nt). |
| `tandem224` | 134 | 2.5 kb + 13 copies of a 224-nt unit + 2.5 kb; same behaviour as tandem160. |

## The 181 changes

Line numbers are in the beta.1 tree; paths are under `src/assembler/`. "Killed by" names a targeted case; "Tried, not killed" names inputs that did not expose the change.

| Id | File:line | Change | Class | Reason, or the input that would show the change |
| --- | --- | --- | --- | --- |
| 2 | `extension/branch.rs:48` | `&&` → `||` | a | Inside `collect_late`, compiled only with the `late-fork-append-experiment` cargo feature, which is off in the default build. The release binary does not contain this code. |
| 50 | `extension_helpers/choose/consensus.rs:29` | `+` → `-` | b | Fork test for a minority base: the original records a fork when the second base is at least 10% of the top two counts; the change lowers that to about 8.3%. Input: a three-strain mixture where one strain sits at 8.5-9.9% of reads at a site, plus a real minority (30%) elsewhere; the change makes the 9% site take the single "first fork" slot. (Tried, not killed: `forkdiv8.5, forkdiv9, forkdiv9.5, forklow8.5, forklow9, forklow9.5`.) |
| 91 | `extension_helpers/cycle/anchor.rs:9` | `31` → `32` | a | Turns off the rolling shortcut in `next_anchor`; the fallback `encode(&seq[i..i+k])` computes the same forward 2-bit value the shortcut builds (the caller always passes the forward `encode`). Only speed changes. |
| 84 | `extension_helpers/cycle/anchor.rs:9` | `>` → `<` | a | `i < 0` is never true for an unsigned index, so the shortcut is always skipped and the same value is computed by `encode`. Only speed changes. |
| 134 | `extension_helpers/cycle/repeat.rs:23` | `1` → `2` | b | **Killed** by `tandem160, tandem224`. The cycle check then needs only 4 distinct sampled anchors in a repeated 512-nt window instead of 8. Input: a genome with a perfect tandem repeat at least 2.5 kb long whose unit gives 4-7 distinct anchors at the 32-nt sampling step (for example a 160-nt or 224-nt unit). The original rejects the looping path at 25,000 nt and writes no contig; the change stops at the repeat. |
| 157 | `extension_helpers/cycle_state/mod.rs:39` | `0` → `1` | a | This branch is reached only when `scanned == 0`, and the tracker then is always in its new state (empty map, zero shift), so resetting it again changes nothing. |
| 163 | `extension_helpers/cycle_state/prepend.rs:21` | `-` → `+` | a | The bound only matters when the prefix length n exceeds `seq.len() - 512 + 1`. Here the previous path was already scanned, so it is at least 512 nt long and n is at most `seq.len() - 512`: the minimum is always n. |
| 173 | `extension_helpers/cycle_state/scan.rs:25` | `+` → `-` | a | Recording `scanned` two positions short makes the next scan revisit two old positions. Their comparisons with their earliest occurrence were already false and use only bases that do not change, so no new repeat is found; extra duplicate positions are stored but only the first occurrence is ever read. |
| 186 | `extension_helpers/support.rs:27` | `3` → `2` | a | Inside a `#[test]` function; not part of the release binary. |
| 187 | `extension_helpers/support.rs:27` | `3` → `4` | a | Inside a `#[test]` function; not part of the release binary. |
| 217 | `ranking/evaluation.rs:19` | `>=` → `>` | b | Changes the 128-nt length floor of the "keep an unauditable Hamming-1 haplotype" rule to 129. Input: two candidate contigs exactly 128 nt long, one base apart near an end, each with at least 50 supporting reads. |
| 225 | `ranking/evaluation.rs:29` | `!=` → `==` | b | The rule then looks for neighbours with exactly one matching base instead of one mismatching base, so it effectively never fires. Input: two equal-length strains (minor at least a quarter of the major) that differ by one base within 31 nt of a contig end, so the SNV audit cannot see it; the original keeps the minor as its own contig. A first try (one SNV 10-25 nt from the end, 35-50% minor) gave one contig in the reference, so the minor was dropped earlier. |
| 344 | `ranking/redundancy.rs:34` | `>=` → `>` | b | Exact 85% tie in the short-shadow test (`shared * 20 == valid * 17`) for a contig at most 3/4 the length of the longest retained one. |
| 382 | `ranking/redundancy.rs:35` | `20` → `21` | b | Union-shadow cutoff moves from 95% to about 90.5%: a candidate whose k-mers are 90.5-95% covered by the union of retained contigs is then dropped. Input: a partial mosaic of two retained strains. (Tried, not killed: `forkdiv9, forklow9, seeds6x`.) |
| 346 | `ranking/redundancy.rs:35` | `>=` → `>` | b | Exact 95% tie in the union-shadow test (`union * 20 == valid * 19`). |
| 384 | `ranking/redundancy.rs:35` | `19` → `20` | b | Union-shadow cutoff moves from 95% to 100%: a candidate 95-99.9% covered by the union of retained contigs is then kept. Input: a recombinant whose novel junction adds under 5% new k-mers. (Tried, not killed: `forkdiv9, forklow9, seeds6x`.) |
| 388 | `ranking/report.rs:27` | `1` → `0` | a | The duplicate counter only feeds the `IVANKA_QUALITY` line on standard error. |
| 409 | `ranking/selection.rs:22` | `0usize` → `1usize` | a | The duplicate counter only feeds the `IVANKA_QUALITY` line on standard error. |
| 420 | `ranking_score/extension/containment.rs:33` | `<` → `<=` | b | Exact 95% tie between shared offset votes and the short path's k-mer count in the containment test. |
| 422 | `ranking_score/extension/containment.rs:33` | `<` → `<=` | b | Exact 95% tie between shared offset votes and the long path's k-mer count in the containment test. |
| 472 | `ranking_score/extension/containment.rs:52` | `9` → `8` | b | Near-identity cutoff for two paths moves from 90% to 80% shared k-mers. Input: two strains whose canonical 31-mers overlap 80-90% (roughly 0.35-0.7% divergence). (Tried, not killed: `forkdiv9, forklow9, seeds6x`.) |
| 549 | `ranking_score/rank.rs:12` | `0` → `1` | b | Span favourites then skip candidates with exactly one supporting read. Input: a non-protected candidate with one supporting read that would rank among the span favourites (a long contig grown from a single read set). (Tried, not killed: `forkdiv9, forklow9, seeds6x`.) |
| 586 | `ranking_score/snv.rs:13` | `50` → `51` | b | SNV-alternative support floor moves from 50 to 51 reads: a one-base alternative with exactly 50 supporting reads. |
| 580 | `ranking_score/snv.rs:32` | `||` → `&&` | b | For an SNV within 31 nt of the right end, the original stops; the changed code goes on and slices past the end of the contig (a crash) or treats it as an audited SNV. Input: two equal-length strains one base apart within 31 nt of the right end, both kept as candidates with at least 50 supporting reads. |
| 576 | `ranking_score/snv.rs:42` | `&&` → `||` | b | A window then counts as SNV evidence when it is either new or sampled at least 5 times (instead of both). Input: an equal-length one-base alternative whose flanking 31-mers are all already in the major contig: the original rejects it, the change accepts it. |
| 622 | `reads/dna/canonical.rs:5` | `0u64` → `1u64` | a | The starting 1 in the forward accumulator is shifted out by the 62-bit mask before the first k-mer is emitted (emission waits for 31 bases). |
| 663 | `reads/dna/encoding.rs:21` | `0` → `1` | a | Every element of the output vector is overwritten by the loop that follows. |
| 674 | `reads/dna/hash.rs:34` | `30` → `29` | c | Changes the hash mixing of FastMap. Outputs change only if some output depends on the iteration order of a FastMap; none was found on the corpus and the uses read so far (minimum, exact lookups) are order free, but this was not proved for every use. |
| 697 | `reads/fastq/id.rs:38` | `&&` → `||` | b | **Killed** by `hdr_both1`. Accepts read pairs whose headers both say mate 1 (or both mate 2), which the original rejects as a bad pair. |
| 721 | `reads/fastq/reader/record.rs:29` | `0` → `1` | b | **Killed** by `emptyread`. An empty FASTQ record (empty sequence and quality lines) is rejected by the change but accepted by the original. |
| 754 | `reads/index/compact/storage/layout.rs:21` | `32` → `33` | b | Picks the compact 32-bit index layout when read-id bits plus position bits total 33, which overflows the packed value. Input: about 8.4 million oriented reads (2.1 million pairs) of 300-nt reads, or more pairs of shorter reads. Too big for a small targeted case. |
| 776 | `reads/index/mod.rs:16` | `||` → `&&` | b | **Killed** by `shortread20`. Reads shorter than 31 nt are no longer skipped; the position range underflows and the program crashes. Input: any read shorter than 31 nt (common in trimmed reads). |
| 849 | `reads/load/seed_counts/sketch.rs:30` | `1` → `2` | a | The sketch is only an upper-bound pre-filter; exact counts are recomputed for every k-mer it lets through and then cut at 15. A counter that reaches 15 sooner only lets more k-mers through to the exact count. |
| 862 | `reads/load/seed_counts/solid.rs:8` | `1` → `0` | a | Only changes the sketch size estimate. A count-min sketch of any size never under-counts, so the exact second pass still sees every k-mer with 15 or more windows. |
| 864 | `reads/load/seed_counts/solid.rs:8` | `3` → `2` | a | Only changes the sketch size estimate (see 862). |
| 1003 | `run/finish/reservoir.rs:9` | `>=` → `>` | b | Exact 95% tie in the reservoir duplicate test: shared k-mers exactly 95% of the first contig's k-mers. (Tried, not killed: `forkdiv9, forklow8.5, forklow9, forklow9.5`.) |
| 1005 | `run/finish/reservoir.rs:9` | `>=` → `>` | b | Exact 95% tie in the reservoir duplicate test for the second contig. (Tried, not killed: `forkdiv9, forklow8.5, forklow9, forklow9.5`.) |
| 1007 | `run/finish/reservoir.rs:17` | `>=` → `>` | b | A reservoir candidate exactly 500 nt long is dropped. Input: a component that assembles to exactly 500 nt in a standard run that reaches the rescue stage. (Tried, not killed: `forkdiv9, forklow8.5, forklow9, forklow9.5`.) |
| 1011 | `run/finish/reservoir.rs:17` | `&&` → `||` | b | Reservoir then also takes short (<500 nt) contigs with support, or long ones without support, into the 15-slot rescue pool. Input: a standard run with a short well-supported contig that sorts ahead of long ones and then takes part in rescue. (Tried, not killed: `forkdiv9, forklow8.5, forklow9, forklow9.5`.) |
| 1061 | `run/finish/tandem/detect.rs:8` | `100` → `99` | b | Tandem copy detection groups offsets in bands of 99 instead of 100 nt. Input: two homologous strains joined head to tail (tandem split stage) where the copy offsets straddle a band edge and the hit count sits near the 300-hit floor. |
| 1457 | `run/native_fragments/extension/choose.rs:38` | `0` → `1` | b | An extension that adds exactly one new k-mer (one base) is no longer taken. Input: a seeded run where the only extension candidate for a fragment contig is one base longer. |
| 1461 | `run/native_fragments/extension/evidence/anchor.rs:31` | `0` → `1` | a | Uses the reverse complement of mate 1 instead of mate 1. The joining code tries all four orientations and returns the orientation-free (canonical) join, and the set of joins for (rc r1, r2) is the set for (r1, r2) reverse-complemented, so the joined fragment and the ambiguity flag are the same. |
| 1494 | `run/native_fragments/extension/evidence/identity.rs:5` | `25` → `24` | b | Accepts an extending mate whose longest exact overlap with the contig end is exactly 24 nt. MAS path (`--mas-anchor`) only. |
| 1480 | `run/native_fragments/extension/evidence/identity.rs:17` | `>=` → `>` | b | Rejects an extending mate whose overlap with the contig end is exactly 25 nt. MAS path only. |
| 1474 | `run/native_fragments/extension/evidence/identity.rs:54` | `<=` → `<` | c | A witness fragment exactly as long as a contig no longer finds that contig inside it (MAS path only). For the contig equal to the fragment, the original also finds no extending mate unless the contig end repeats inside it, and an equal candidate adds no new k-mers, so this is probably equivalent; not proved. |
| 1475 | `run/native_fragments/extension/evidence/identity.rs:54` | `<=` → `>` | b | The contig offset is then never found, so the MAS floor is never computed and MAS extension never happens. Input: any `--mas-anchor` run in which a MAS extension is actually applied; none of the locked MAS runs applies one. |
| 1505 | `run/native_fragments/extension/evidence/locus.rs:19` | `<=` → `<` | b | Exact tie: a mate match starting exactly 1,000 nt from the contig end. MAS path only. |
| 1506 | `run/native_fragments/extension/evidence/locus.rs:19` | `<=` → `>` | b | Inverts the insert window, so only far matches count. Any `--mas-anchor` run that applies a MAS extension. |
| 1525 | `run/native_fragments/extension/evidence/locus.rs:27` | `1` → `2` | b | Requires two loci instead of one, so no mate is ever unique. Any `--mas-anchor` run that applies a MAS extension. |
| 1511 | `run/native_fragments/extension/evidence/locus.rs:53` | `==` → `!=` | b | `find` returns the first non-matching window. Any `--mas-anchor` run that applies a MAS extension through this lookup. |
| 1537 | `run/native_fragments/extension/evidence/mas.rs:13` | `3` → `4` | b | MAS minimum anchors 3 -> 4: a MAS extension whose weakest window has exactly 3 distinct anchors. |
| 1538 | `run/native_fragments/extension/evidence/mas.rs:13` | `3` → `2` | b | MAS minimum anchors 3 -> 2: a MAS extension whose weakest window has exactly 2 distinct anchors. |
| 1533 | `run/native_fragments/extension/evidence/mas.rs:34` | `>=` → `>` | b | Exact tie: weakest window has exactly the minimum number of anchors. MAS only. |
| 1542 | `run/native_fragments/extension/evidence/mas.rs:50` | `30` → `29` | b | One fewer boundary window is scored at the left boundary. MAS extension whose weakest window is that last window. |
| 1588 | `run/native_fragments/extension/evidence/records.rs:26` | `2` → `3` | a | Uses the stored reverse complement of mate 2 instead of mate 2; canonical k-mers of a read and of its reverse complement are the same set. |
| 1613 | `run/native_fragments/rank/fragments.rs:46` | `>` → `<` | b | Mate merging keeps the first orientation unless a shorter overlap appears, instead of the longest overlap. Input: a pair whose mates overlap by 16 nt or more in two orientations (low-complexity or palindromic ends, such as poly-A runs at both mate ends) in a seeded run. |
| 1637 | `run/native_fragments/rank/mates.rs:37` | `0` → `1` | b | Stores the reverse complement of mate 1 for the second identity. The same four orientations are tried but in another order, so only an exact tie between two orientations with the same overlap length but different joins changes the result (low-complexity mates). |
| 1681 | `run/native_fragments/recycle/mod.rs:25` | `2` → `1` | a | Only a pre-check. The real chooser (`recycle::choose::best`) skips every candidate covering fewer than two slots, so with no two-slot candidate nothing is applied either way; evidence gathering in between has no side effects. |
| 1689 | `run/native_fragments/recycle/refill/mod.rs:36` | `>` → `>=` | a | Also passes candidates with no novel k-mers to the evidence step. Their presence does not change any other candidate's counts or the library total (one per distinct pair), and `additive::fill` skips candidates with no novel k-mers anyway. |
| 1703 | `run/native_fragments/select.rs:33` | `1` → `0` | a | `added` is only printed to standard error; `retain_seeded` discards the returned count. |
| 1699 | `run/native_fragments/select.rs:35` | `+=` → `-=` | a | `added` is only printed to standard error; `retain_seeded` discards the returned count. |
| 1712 | `run/native_fragments/support.rs:5` | `15` → `14` | b | Native fragment support floor 15 -> 14 distinct pairs. Input: a `--seeds` run with a fragment observed by exactly 14 distinct pairs. |
| 1916 | `run/read_backed/circle/breakpoint/locate.rs:5` | `<` → `<=` | b | A cycle core exactly 2,500 nt long is no longer considered for the one-junction breakpoint. Input: a circular or concatemer-like contig whose core is exactly 2,500 nt, with one unsupported junction. |
| 1940 | `run/read_backed/circle/breakpoint/locate.rs:5` | `2500` → `2499` | b | A cycle core of exactly 2,499 nt is then considered for the breakpoint. |
| 1972 | `run/read_backed/circle/mod.rs:34` | `2` → `3` | b | Cycle repair then needs 4,036 nt instead of 3,524 nt. Input: a closed-path contig 3,524-4,035 nt long with a 256-512 nt terminal duplicate and one read-rejected adjacency. |
| 1980 | `run/read_backed/circle/overlap/mod.rs:6` | `/` → `*` | b | For contigs under 1,024 nt the overlap search runs past half the length, so a short periodic contig (for example 600 nt with a 250-nt period) is called cyclic by the change and not by the original. |
| 1981 | `run/read_backed/circle/overlap/mod.rs:6` | `2` → `3` | b | For contigs under 1,536 nt the overlap search stops at a third of the length. Input: a contig of about 800 nt whose first and last 300-400 nt are identical. |
| 1998 | `run/read_backed/circle/overlap/near_cycle/period.rs:11` | `512` → `511` | b | Exact tie: the 256-nt prefix recurs starting exactly 512 nt before the end of a near-cycle contig. |
| 2047 | `run/read_backed/circle/seam.rs:5` | `*` → `+` | a | The seam check is only called on a cycle core, which is at least 3,524 - 512 = 3,012 nt long, so the 250-nt length floor (or 127 nt) never decides anything. |
| 2291 | `run/read_backed/index/cap.rs:12` | `8` → `9` | b | A candidate placed exactly 9 times locally is kept by the change. Input: a read whose 31-mer occurs 9 times in a contig (a 9-copy repeat). |
| 2306 | `run/read_backed/island.rs:21` | `-` → `+` | b | **Killed** by `island`. Island splitting then treats every position as its own island, so the island trim never happens. Input: reads whose first 80,000 pairs leave two depth islands on the contig (see targeted case). |
| 2296 | `run/read_backed/island.rs:21` | `>` → `<` | b | **Killed** by `island`. Inverted gap test: islands split at every step, so the island trim never happens (same input as 2306). |
| 2325 | `run/read_backed/island.rs:28` | `1` → `2` | b | **Killed** by `isl2small`. Counts every good position twice, so islands of 250-499 positions or 42-85% density qualify. |
| 2299 | `run/read_backed/island.rs:34` | `>=` → `>` | b | **Killed** by `islA530`. Exact tie: an island with exactly 500 good positions. |
| 2348 | `run/read_backed/output/phase_variants/gate/mod.rs:38` | `&&` → `||` | b | Two near-identical full-length contigs (95% or more shared k-mers) then count as two haplotypes, so novel paths are not appended. Input: output with two full-length contigs under about 0.16% apart plus a novel path candidate. (Tried, not killed: `forkdiv9, forklow9, seeds6x`.) |
| 2433 | `run/read_backed/output/polish/nest.rs:22` | `2` → `1` | b | Secondary contigs of 300-599 nt are then also nested (trimmed to start inside the primary). Input: a 300-599 nt secondary contig that overhangs an end of the dominant contig. (Tried, not killed: `forkdiv9, forklow9, seeds6x`.) |
| 2414 | `run/read_backed/output/polish/nest.rs:50` | `&&` → `||` | b | A computed cut of 300 nt or more is then applied. Input: a secondary contig that extends at least 280 nt beyond the start or end of the dominant contig while sharing one unique 21-mer near that end. (Tried, not killed: `forkdiv9, forklow9, seeds6x`.) |
| 2579 | `run/read_backed/output/repeat_join.rs:43` | `>` → `>=` | b | Exact tie: two output contigs whose best terminal overlap has a net score of exactly 150. |
| 2534 | `run/read_backed/output/repeat_join/overlap.rs:13` | `50` → `51` | a | Any overlap passing the net-score floor (2*matches - length >= 60) over at most 1,500 nt has identity of at least 52%, so a 50% or 51% identity floor never rejects anything. |
| 2518 | `run/read_backed/output/repeat_join/overlap.rs:31` | `>` → `<` | b | Picks the weakest qualifying overlap instead of the strongest. Input: exactly two output contigs with a terminal overlap of 256 nt or more, at least 52% identity, whose strongest net score is over 150 but a weaker overlap length scores 60-150. (Tried, not killed: `forkdiv9, forklow9, seeds6x`.) |
| 2611 | `run/read_backed/output/secondary.rs:30` | `true` → `false` | b | Line never executed on the corpus: it runs only when near-cycle repair succeeds for a secondary contig. Input: a secondary contig over 3,013 nt with a 256-nt exact prefix repeat (near-cycle). |
| 2652 | `run/read_backed/ranking/independent/choice/cover/fit.rs:20` | `+=` → `-=` | b | The pair-cover `novel` count wraps around instead of adding. Input: a run that reaches the pair-cover search with two qualified components (each at least 500 nt with 95% read-covered breadth). (Tried, not killed: `forkdiv9, forklow9, seeds6x`.) |
| 2620 | `run/read_backed/ranking/independent/choice/cover/fit.rs:34` | `>=` → `>` | b | Exact 15% tie on pairs not on the primary in the pair-cover test. |
| 2687 | `run/read_backed/ranking/independent/choice/cover/mod.rs:33` | `>=` → `>` | b | Exact tie: a pair-cover component of exactly 500 nt. |
| 2689 | `run/read_backed/ranking/independent/choice/cover/mod.rs:33` | `>=` → `>` | b | Exact 95% tie on read-covered breadth of a pair-cover component. |
| 2709 | `run/read_backed/ranking/independent/choice/cover/mod.rs:33` | `95` → `96` | b | Pair-cover breadth floor 95% -> 96%: a component with 95-96% read-covered breadth. |
| 2738 | `run/read_backed/ranking/independent/choice/cover/search.rs:12` | `100` → `99` | b | Primary share floor for pair cover moves from 15% to about 15.15%: a primary carrying 15.0-15.15% of pairs. |
| 2747 | `run/read_backed/ranking/independent/choice/cover/search.rs:26` | `4` → `3` | b | Pair-cover components may then differ in length by up to 40% instead of 20%. Input: two qualified components with a length ratio of 0.6-0.8. (Tried, not killed: `forkdiv9, forklow9, seeds6x`.) |
| 2838 | `run/read_backed/ranking/independent/choice/paths.rs:11` | `500` → `501` | b | Exact tie: a non-primary path of exactly 500 nt. |
| 2840 | `run/read_backed/ranking/independent/choice/paths.rs:11` | `5` → `6` | b | Path breadth floor 80% -> 67%: a non-primary path with 67-80% read-covered breadth then counts as an independent witness. (Tried, not killed: `forkdiv9, forklow9, seeds6x`.) |
| 2888 | `run/read_backed/ranking/independent/evidence/relaxed.rs:17` | `3` → `2` | b | Pair identity uses raw mate 2 instead of its orientation-free form, so the same molecule read from both strands is no longer merged. Matters only when the split rescue stage selects a pair (never on the corpus). |
| 2889 | `run/read_backed/ranking/independent/evidence/relaxed.rs:19` | `0u16` → `1u16` | b | Every pair is marked as uniquely placed on path 0. Matters only when the split rescue stage reaches its fit test with candidates (never decides on the corpus). |
| 2955 | `run/read_backed/ranking/independent/placement/ambiguous.rs:14` | `false` → `true` | b | Pairs whose first 31-mers are not in the index are counted as relaxed placements. Split rescue only. |
| 2952 | `run/read_backed/ranking/independent/placement/ambiguous.rs:34` | `1` → `0` | b | Checks (mate 2, mate 1) instead of (mate 2, rc mate 1) for relaxed placement. Split rescue only. |
| 3086 | `run/read_backed/ranking/independent/primary/contained.rs:23` | `*` → `+` | b | Length window for "contained" alternatives becomes almost unbounded above. Input: a long repeated primary (at least 2,500 nt, 2% repeated 31-mers) with another densely supported contig longer than two thirds of it. |
| 3102 | `run/read_backed/ranking/independent/primary/contained.rs:24` | `5` → `6` | b | Lower length bound for contained alternatives moves from 40% to 33% of the primary. |
| 3062 | `run/read_backed/ranking/independent/primary/contained.rs:25` | `>=` → `>` | b | Exact 95% tie on read-covered breadth of a contained alternative. |
| 3108 | `run/read_backed/ranking/independent/primary/contained.rs:25` | `1` → `2` | b | Breadth denominator off by one for contained alternatives (tie case). |
| 3091 | `run/read_backed/ranking/independent/primary/contained.rs:25` | `*` → `+` | b | Breadth test becomes `coverage + 100 >= ...`, nearly never true, so the contained rule almost never has an alternative. Input: any run where the contained-primary rule actually switches the primary. (Tried, not killed: `forkdiv9, forklow9, seeds6x`.) |
| 3110 | `run/read_backed/ranking/independent/primary/contained.rs:25` | `95` → `96` | b | Breadth floor 95% -> 96% for contained alternatives. |
| 3050 | `run/read_backed/ranking/independent/primary/contained.rs:28` | `<` → `<=` | b | Needs three eligible paths instead of two. Input: a run where the contained rule switches the primary with exactly one alternative. |
| 3112 | `run/read_backed/ranking/independent/primary/contained.rs:28` | `2` → `3` | b | Same as 3050. |
| 3058 | `run/read_backed/ranking/independent/primary/contained.rs:51` | `>` → `>=` | a | Differs only when `own == 0`; then the next-but-one test `own * 100 >= masks.len() * 15` needs an empty mask list, and the list has one entry per distinct read pair, never empty when contigs exist. |
| 3127 | `run/read_backed/ranking/independent/primary/contained.rs:53` | `15` → `16` | b | Abundance floor 15% -> 16% for a contained alternative. |
| 3153 | `run/read_backed/ranking/independent/primary/discordant.rs:5` | `*` → `+` | b | The baseline product becomes count + length instead of count x length, so a shorter path with more exclusive pairs wins much more easily. Input: a long repeated primary and a shorter eligible path with at least 15% of pairs and more exclusive wins than losses but a smaller support x length product. (Tried, not killed: `forkdiv9, forklow9, seeds6x`.) |
| 3165 | `run/read_backed/ranking/independent/primary/discordant.rs:6` | `0` → `1` | b | With no pairs on the primary the change still searches; with exactly one it stops. Input: a primary with 0 or 1 complete pairs and a competing eligible path. |
| 3168 | `run/read_backed/ranking/independent/primary/discordant.rs:13` | `0usize` → `1usize` | b | Support counted one too high: ties at the 15% floor or the product test. |
| 3146 | `run/read_backed/ranking/independent/primary/discordant.rs:16` | `!=` → `==` | b | Inverts which pairs count as on the primary. Input: any run that reaches the discordant rule with a shorter eligible path (long repeated primary). (Tried, not killed: `forkdiv9, forklow9, seeds6x`.) |
| 3135 | `run/read_backed/ranking/independent/primary/discordant.rs:27` | `>` → `>=` | a | With `wins * 4 >= losses * 5` also required, `wins >= losses` differs from `wins > losses` only at wins = losses = 0. Then the two paths have exactly the same pairs, so their products differ only by length, and the path is required to be shorter: the product test fails. |
| 3219 | `run/read_backed/ranking/independent/primary/mod.rs:15` | `100` → `99` | b | Repeated-primary cutoff 2% -> 2.02% of repeated 31-mers. |
| 3225 | `run/read_backed/ranking/independent/primary/mod.rs:24` | `16` → `15` | b | Exactly 16 candidate contigs then skip the primary-choice rules. Input: 16 candidates with a long repeated primary. |
| 3200 | `run/read_backed/ranking/independent/primary/mod.rs:34` | `&&` → `||` | b | Eligibility needs only length or breadth instead of both. Input: a long repeated primary and a competing path that is long but poorly covered. (Tried, not killed: `forkdiv9, forklow9, seeds6x`.) |
| 3214 | `run/read_backed/ranking/independent/primary/mod.rs:34` | `*` → `+` | b | Length test becomes `len + 5 >= 4 x primary length`, so no other path is eligible and the complete-pair rule never switches. (Tried, not killed: `forkdiv9, forklow9, seeds6x`.) |
| 3189 | `run/read_backed/ranking/independent/primary/mod.rs:37` | `>` → `>=` | a | With only the primary eligible, both rules in `decision::select` filter out every index and return the primary, and the code falls through to the same contained rule. Mask building has no side effects. |
| 3262 | `run/read_backed/ranking/independent/primary/primary_choice.rs:7` | `100` → `101` | b | Abundance floor 15% -> about 14.85% in the complete-pair choice. |
| 3276 | `run/read_backed/ranking/independent/report.rs:23` | `0usize` → `1usize` | a | Report-only counters printed to standard error. |
| 3278 | `run/read_backed/ranking/independent/report.rs:25` | `0` → `1` | a | Report-only counters printed to standard error. |
| 3285 | `run/read_backed/ranking/independent/report.rs:35` | `1` → `2` | a | Report-only counters printed to standard error. |
| 3274 | `run/read_backed/ranking/independent/report.rs:37` | `+=` → `-=` | a | Report-only counter printed to standard error (release builds wrap on overflow, so no crash). |
| 3370 | `run/read_backed/ranking/independent/single/mod.rs:43` | `100` → `101` | b | Single-alternative rule needs 101 exact pairs instead of 100 (tie). |
| 3372 | `run/read_backed/ranking/independent/single/mod.rs:43` | `10` → `11` | b | Single-alternative rule needs exact pairs to be 1/11 instead of 1/10 of placed pairs. |
| 3436 | `run/read_backed/ranking/independent/single/threshold.rs:7` | `100` → `101` | b | Near-boundary deficit uses 101 x support: alternatives sitting just under 15% abundance. |
| 3470 | `run/read_backed/ranking/independent/single/threshold.rs:29` | `2` → `1` | b | Near-boundary test uses the primary count instead of the alternative count. Input: a single alternative with 12-15% of assigned pairs. |
| 3559 | `run/read_backed/ranking/independent/split/collapse.rs:40` | `*` → `+` | b | Collapsed-repeat split minimum length drops from 3,000 to 2,002 nt. Input: a lone primary 2,002-2,999 nt long joined through one repeat copy, with at least 1,000 placed pairs. (Tried, not killed: `gap2, gap3, isl2small`.) |
| 3580 | `run/read_backed/ranking/independent/split/collapse.rs:40` | `2` → `1` | b | Collapsed-repeat split minimum length drops to 2,000 or 2,500 nt (same kind of input as 3559). (Tried, not killed: `gap2, gap3, isl2small`.) |
| 3507 | `run/read_backed/ranking/independent/split/collapse/depth.rs:16` | `2` → `3` | a | One extra unused element at the end of the `ends` vector; only indices 0..=length are read. (Tried, not killed: `gap2, gap3, isl2small`.) |
| 3508 | `run/read_backed/ranking/independent/split/collapse/depth.rs:16` | `2` → `1` | a | The `ends` vector is one shorter, still covering every index used (0..=length). (Tried, not killed: `gap2, gap3, isl2small`.) |
| 3509 | `run/read_backed/ranking/independent/split/collapse/depth.rs:18` | `1` → `2` | b | Pair ends counted twice in the collapsed-repeat profile, changing the balance test. Input: a collapsed-repeat split case near its balance threshold. (Tried, not killed: `gap2, gap3, isl2small`.) |
| 3653 | `run/read_backed/ranking/independent/split/detect.rs:13` | `5` → `4` | b | Fusion split share floor 1/5 -> 1/4. Input: a fusion split whose smaller flank carries 20-25% of spanning pairs. (Tried, not killed: `gap2, gap3, isl2small, share23, share27`.) |
| 3660 | `run/read_backed/ranking/independent/split/detect.rs:23` | `0i64` → `1i64` | b | **Killed** by `gap2, isl2small`. Every position gets one extra crossing pair, so no unbridged gap is ever found and the fusion split never happens. Input: any fusion-split case. |
| 3667 | `run/read_backed/ranking/independent/split/detect.rs:25` | `2` → `3` | a | One extra unused element at the end of the `right` vector; only indices 0..=length are read. (Tried, not killed: `gap2, gap3, isl2small`.) |
| 3679 | `run/read_backed/ranking/independent/split/detect.rs:39` | `1` → `2` | b | **Killed** by `gap2, isl2small`. Suffix sums skip every other position, so the flank counts are wrong. Input: any fusion-split case. |
| 3603 | `run/read_backed/ranking/independent/split/detect/compare.rs:12` | `>` → `>=` | b | Exact tie: a gap exactly INSERT_MAX wide. (Tried, not killed: `gap2, gap3, isl2small`.) |
| 3606 | `run/read_backed/ranking/independent/split/detect/compare.rs:12` | `>` → `<` | b | **Killed** by `gap2, isl2small`. Inverted width test: narrow gaps rejected, wide ones accepted. Input: any fusion-split case. |
| 3625 | `run/read_backed/ranking/independent/split/detect/repeat.rs:9` | `50` → `51` | b | Flank repeat cutoff 50% -> 51% shared k-mers. (Tried, not killed: `gap2, gap3, isl2small`.) |
| 3710 | `run/read_backed/ranking/mod.rs:17` | `==` → `!=` | b | **Killed** by `gap2, isl2small`. Fusion split (default feature, compiled in) then runs only when there is not exactly one output entry. Input: any fusion-split case. |
| 3717 | `run/read_backed/ranking/mod.rs:33` | `*` → `+` | b | Second tie-breaker in contig ranking uses a sum instead of a product. Only when two contigs tie exactly on coverage^2 x pairs x length with different coverage x pairs; an exact numeric tie between different contigs. (Tried, not killed: `forkdiv9, forklow8.5, forklow9, forklow9.5`.) |
| 3791 | `run/read_backed/ranking/rescue/collinear/candidates.rs:13` | `<` → `<=` | b | Exact tie: exactly half the pairs placed in the collinear rescue. (Tried, not killed: `forkdiv9, forklow8.5, forklow9, forklow9.5`.) |
| 3854 | `run/read_backed/ranking/rescue/collinear/candidates.rs:18` | `1` → `2` | b | Histogram counts doubled in collinear rescue, making its union and share tests easier. (Tried, not killed: `forkdiv9, forklow8.5, forklow9, forklow9.5`.) |
| 3819 | `run/read_backed/ranking/rescue/collinear/candidates.rs:23` | `+` → `-` | b | Collinear rescue also tries pairs (a, a-1) and (a, a) and (a, 0); duplicates can change which pair wins a tie. Input: a run where collinear rescue has candidates. (Tried, not killed: `forkdiv9, forklow8.5, forklow9, forklow9.5`.) |
| 3868 | `run/read_backed/ranking/rescue/collinear/candidates.rs:46` | `100` → `99` | b | Line never executed on the corpus (no collinear candidates). Coverage floor 95% -> about 96%. |
| 4058 | `run/read_backed/ranking/rescue/mod.rs:19` | `2` → `1` | b | Rescue then runs with a pool of one. Input: a reservoir pool holding one contig different from the output (for example the untrimmed version of a trimmed primary) that passes the rescue tests. (Tried, not killed: `forkdiv9, forklow8.5, forklow9, forklow9.5`.) |
| 4069 | `run/read_backed/ranking/rescue/mod.rs:29` | `95` → `96` | b | Rescue eligibility floor 95% -> 96% read-covered breadth. (Tried, not killed: `forkdiv9, forklow8.5, forklow9, forklow9.5`.) |
| 4070 | `run/read_backed/ranking/rescue/mod.rs:29` | `95` → `94` | b | Rescue eligibility floor 95% -> 94% read-covered breadth. (Tried, not killed: `forkdiv9, forklow8.5, forklow9, forklow9.5`.) |
| 4132 | `run/read_backed/ranking/rescue/residual_graph/admission.rs:12` | `0` → `1` | b | With exactly one placed pair the residual-graph admission stops; with none it continues but then returns None as the original does. Input: a rescue case where exactly one distinct pair places exactly. Contrived. (Tried, not killed: `forkdiv9, forklow8.5, forklow9, forklow9.5`.) |
| 4124 | `run/read_backed/ranking/rescue/residual_graph/admission.rs:36` | `*` → `+` | b | Union test becomes `union + 100 >= placed x 85`. Input: any run where residual-graph admission chooses an alternative. (Tried, not killed: `forkdiv9, forklow8.5, forklow9, forklow9.5`.) |
| 4110 | `run/read_backed/ranking/rescue/residual_graph/admission.rs:36` | `>=` → `>` | b | Exact 85% tie in residual-graph admission. (Tried, not killed: `forkdiv9, forklow8.5, forklow9, forklow9.5`.) |
| 4309 | `run/read_backed/ranking/rescue/residual_graph/graph/walk.rs:2` | `1` → `2` | b | Line never executed on the corpus (residual graph walk). The k-mer mask keeps one extra bit, so rolled k-mers no longer match. Input: a case that reaches the residual-graph walk. |
| 4554 | `run/read_backed/ranking/rescue/search.rs:7` | `0` → `1` | b | With total 0 the change continues and with total 1 it stops. Total is the number of distinct read pairs, so this needs a library of exactly one distinct pair. Degenerate. |
| 4555 | `run/read_backed/ranking/rescue/search.rs:7` | `2` → `3` | b | Rescue placed-share floor 1/2 -> 1/3. (Tried, not killed: `forkdiv9, forklow8.5, forklow9, forklow9.5`.) |
| 4572 | `run/read_backed/ranking/rescue/search.rs:24` | `100` → `99` | b | Rescue union floor 90% -> about 90.9%. (Tried, not killed: `forkdiv9, forklow8.5, forklow9, forklow9.5`.) |
| 4573 | `run/read_backed/ranking/rescue/search.rs:24` | `10` → `11` | b | Rescue smaller-share floor 10% -> 11%. (Tried, not killed: `forkdiv9, forklow8.5, forklow9, forklow9.5`.) |
| 4608 | `run/read_backed/ranking/rescue/split_rescue/search.rs:10` | `0` → `1` | b | Split rescue counts masks other than "primary only" as placed. Matters only when the split rescue stage selects a pair. |
| 4597 | `run/read_backed/ranking/rescue/split_rescue/search.rs:12` | `||` → `&&` | b | Split rescue early exit needs both conditions. Split rescue only. |
| 4660 | `run/read_backed/ranking/rescue/split_rescue/shape.rs:5` | `*` → `+` | b | Split rescue shape test becomes much looser. Split rescue only. |
| 4643 | `run/read_backed/ranking/rescue/split_rescue/shape.rs:5` | `>=` → `<` | b | Split rescue shape test inverted (accepts unequal pieces). Split rescue only. |
| 4649 | `run/read_backed/ranking/rescue/split_rescue/shape.rs:5` | `&&` → `||` | b | Split rescue shape test needs any one of three conditions. Split rescue only. |
| 4683 | `run/read_backed/ranking/rescue/split_rescue/shape.rs:17` | `100` → `99` | b | Line never executed on the corpus. Split rescue k-mer cover floor 95% -> about 96%. |
| 4646 | `run/read_backed/ranking/rescue/split_rescue/shape.rs:18` | `>=` → `>` | b | Exact 95% tie in split rescue k-mer cover. |
| 4686 | `run/read_backed/ranking/rescue/split_rescue/shape.rs:26` | `0` → `1` | b | Split rescue shape uses path 1's length as the base instead of path 0's. |
| 4787 | `run/read_backed/scoring.rs:16` | `0usize` → `1usize` | b | Every contig gets one extra supporting pair, which can flip the coverage^2 x pairs x length ranking of two close candidates. Input: two candidate contigs whose ranking scores are within a factor of (p+1)/p. (Tried, not killed: `forkdiv9, forklow8.5, forklow9, forklow9.5`.) |
| 4852 | `run/read_backed/tiling.rs:14` | `32` → `33` | c | Tiling allows 33 tiles, which matters only for a contig of 64,001-66,000 nt. Assembled paths are rejected above 25,000 nt; the only way past that limit is an over-long `--seeds` contig, and a test with a 65-kb seed (`longseed65000`) gave no output at all. Probably unreachable; not proved. |
| 4880 | `run/read_backed/trimming.rs:9` | `>=` → `<` | b | **Killed** by `sortL, sortR`. Inverts the depth test, so the trim keeps the low-depth part. Input: a contig whose first 80,000 pairs leave 1,024 nt or more at one end with depth under 3. |
| 4890 | `run/read_backed/trimming.rs:16` | `-` → `+` | b | **Killed** by `gap3`. Density test uses first + last instead of the span, so the trim is refused and the island rule decides. Input: a left trim with a small extra island. |
| 4881 | `run/read_backed/trimming.rs:23` | `>=` → `>` | b | **Killed** by `tie1028`. Exact tie: the first well-covered position is exactly 1,024. |
| 4888 | `run/read_backed/trimming.rs:28` | `+` → `-` | b | **Killed** by `sortL5`. Right trim boundary 62 nt shorter. Input: a right-end trim. |
| 4886 | `run/read_backed/trimming.rs:34` | `>=` → `<` | b | **Killed** by `sortL, sortR`. Inverted test: a real trim is replaced by no trim. Input: any trim. |
| 4926 | `run/seeds.rs:20` | `3` → `4` | b | **Killed** by `seeds6x`. Seed quota 16/3 = 5 -> 16/4 = 4. Input: five or more distinct `--seeds` contigs (the lock passes four). |
| 4952 | `run_seed/assembly/deep.rs:36` | `20` → `21` | a | Only decides when to print a progress line to standard error. |
| 5074 | `run_seed/residual/driver.rs:27` | `>` → `>=` | b | The residual round whose limit equals the number of original contigs is skipped. Input: a run with exactly as many contigs as rounds reached (for example 2) where the last residual round adds a novel contig. |
| 5101 | `run_seed/residual/merge.rs:27` | `0` → `1` | b | A fruitless residual round no longer ends the loop, so a second round runs. Input: a hidden minority that only appears after removing pairs explained by the top two contigs (round 1 adds nothing, round 2 adds it). |
| 5097 | `run_seed/residual/merge.rs:29` | `||` → `&&` | a | Differs only for a fresh contig with zero support; such contigs are unextended 31-nt seeds, which have one k-mer and fail the 200-novel-k-mer floor that follows. |
| 5152 | `run_seed/residual/span.rs:14` | `0` → `1` | b | For a junction at position 0 or 1 both versions find no read on one side, except when more than 100,000 index hits are seen first, which returns "supported". Needs ultra-deep data and an end junction. |
| 5134 | `run_seed/residual/span.rs:14` | `>=` → `>` | b | Junction at the very end: same as 5152, only differs past the 100,000-hit budget. |
| 5157 | `run_seed/residual/span.rs:34` | `1` → `0` | b | The 100,000-hit budget is never reached. Input: ultra-deep data with more than 100,000 index hits within 64 nt of a residual junction that has no consistent read. |
| 5130 | `run_seed/residual/span.rs:39` | `<=` → `<` | b | Exact tie: a 31-mer ending exactly at the junction is not counted on the left. |
| 5164 | `setup/audit/candidate/evidence.rs:27` | `>=` → `>` | b | Exact tie in the SNV audit: an SNV exactly 31 nt from the right end (`--unphased-snv-audit`). (Tried, not killed: `auditend26, auditend28, auditend30, auditend32, auditend34, auditend36, auditend38, auditend40`.) |
| 5191 | `setup/audit/candidate/evidence.rs:33` | `0` → `1` | a | A k-mer missing from the sample is treated as count 1 instead of 0; both are below the floor of 5. |
| 5162 | `setup/audit/candidate/evidence.rs:35` | `<` → `<=` | b | SNV audit needs 4 novel witnesses instead of 3 (tie at exactly 3). (Tried, not killed: `audit20, auditend26, auditend28, auditend30, auditend32, auditend34, auditend36, auditend38, auditend40`.) |
| 5203 | `setup/audit/candidate/mod.rs:20` | `16` → `17` | b | SNV audit keeps up to 17 observations instead of 16. Input: an `--unphased-snv-audit` run with more than 16 rejected one-base variants. (Tried, not killed: `audit20`.) |
| 5228 | `setup/cli/mod.rs:27` | `+` → `-` | b | **Killed** by `flaglast`. A flag given as the last argument without its value crashes instead of failing with a message. |

## Second round (December 25, 2026)

A second round of targeted cases, aimed at the stages whose decision never flipped, caught 25 more changes with 18 cases (`benchmarks/output_lock/targeted_b.py`). Change 1494 is equivalent. Two rows of the first-round table describe the change wrongly: 3091 and 3214 change the second `*` on their line, `(len - K + 1) * 95` to `+ 95`, which makes the breadth test always true. The round's own notes follow.


Two input tricks made most of these reachable:
- Solid seed k-mers are counted on the first 50,000 pairs only, so reads placed after
  50,000 filler pairs never seed the ordinary assembly (MAS cases).
- Read-backed statistics (depth, breadth, pair masks) use the first 80,000 pairs only,
  and pairs of 20-nt reads have no 31-mer: identical 20-nt pairs fill the first 80,000
  slots without being placed (hole_* cases), distinct ones dilute pair shares (rep_floor*).

## MAS extension (--mas-anchor), native fragments
- 1475 KILLED mas_floor3, mas_overlap25 (W 180 nt extended to Y 220 nt with 3 anchors; change never finds the contig offset).
- 1537 KILLED mas_floor3, mas_overlap25 (floor exactly 3; change needs 4).
- 1533 KILLED mas_floor3, mas_overlap25 (floor exactly 3; change needs > 3).
- 1506 KILLED mas_floor3, mas_overlap25 (inverted insert window: no anchor).
- 1525 KILLED mas_floor3, mas_overlap25 (two loci needed: no anchor).
- 1511 KILLED mas_floor3, mas_overlap25 (find returns a mismatching window).
- 1538 KILLED mas_floor2 (floor 2 refused by the reference, accepted at min 2).
- 1542 KILLED mas_floor2 (the one boundary window with 2 anchors is the one the change no longer scores).
- 1480 KILLED mas_dupkey25 (an overlap-exactly-25 anchor that, when rejected, falls through to the pair's other mate and collides with an existing anchor key). mas_overlap25 did not kill it: there the 25-nt pair anchors through its other mate anyway.
- 1494 not built; believed EQUIVALENT: an accepted 24-nt overlap still has to pass locus::unique, whose 25-nt minimum match cannot start 24 nt before the contig end, so the mate is dropped either way, exactly as when the overlap is rejected.

## Contained-primary rule (primary/contained.rs)
- 3050 KILLED contained20, contained_q15 (exactly two eligible paths; change needs three).
- 3112 KILLED contained20, contained_q15 (same).
- 3102 KILLED contained_lo (C at 37.8% of P; lower bound lowered to 33%).
- 3086 KILLED contained_hi (C at 76% of P; upper bound removed).
- 3127 KILLED contained_q15 (C's pair share just above 15%, set with 13,400 pairs of an unrelated genome).
- 3062 KILLED hole_tie95 (C has exactly 2,831 of 2,980 windows read-covered = 95.00%).
- 3108 KILLED hole_tie95 (same tie; denominator one larger).
- 3110 KILLED hole_tie95, hole_96 (breadth 95-96%).
- 3091 KILLED hole_lt95 (breadth just under 95%; the change makes the breadth test always true). Note: the changed token is the second `*` on that line, `(len - K + 1) * 95`, not the first; the doc's reading ("nearly never true") is the other `*`.

## Complete-pair and discordant rules (primary/mod.rs, primary_choice.rs, discordant.rs)
- 3146 KILLED rep_q3000 (with pairs that place on neither path, inverted primary test turns them into losses). rep_discordant alone did not kill it: there wins still exceed losses.
- 3200 KILLED rep_q3000, rep_dl220 (eligibility by length or breadth: the 800-nt Q genome becomes eligible).
- 3262 KILLED rep_floor15 (C's complete-pair share just under 15%, set with 12,540 distinct 20-nt pairs; the threshold sits between 12,460 and 12,500).
- 3168 KILLED rep_floor_disc (C's share just under the discordant rule's 15% floor: 12,462 short pairs fire, 12,463 do not).
- 3225 KILLED rep16 (exactly 16 read-backed candidates: 13 extra 600-nt genomes).
- 3153 not killed (rep_q3000, rep_dl280, rep_dl220, rep_floor15, rep_floor_disc; probes with the cached binary over copy lengths 250-350 and strain-2 depth 400-800): in every probe the discordant rule failed (or passed) on wins/losses or the floor, never on the product test alone.
- 3165 not killed (same cases): needs a primary with 0 or 1 complete pairs and a competing path; not built.
- 3219 not killed (rep_*): needs 2.00-2.02% repeated windows on the primary; small copies (98-150 nt) stop the rules from firing at all, so the tie was not reached.
- 3214 not killed (rep_*, plus probes with a third 1.5-2.7-kb genome and with depth holes): the changed token is `(len - K + 1) * 95` -> `+ 95` in the complete-pair eligibility, so it needs a >= 80%-length alternative with breadth under 95% that would win the choice; the hole probes moved the rules off entirely.
- 3189 tried on rep_* only; classed equivalent in the first round.
- Observation: on rep_discordant / rep_choice (no dilution) the later pair-cover/replace stage writes C anyway, so the two primary rules are redundant there; only with extra unplaced pairs (Q or 20-nt pairs) does their decision reach the output.

## Independent-path eligibility (choice/paths.rs)
- 2838 KILLED q500 (an unrelated genome assembling to exactly 500 nt is an independent path).
- 2840 KILLED q_hole (Q's read-covered breadth 72.7%: under 80%, over 66.7%).

## Tried, not killed, this round
- 2348 (phase-variant gate) on contained20, q500, rep_q3000, contained_q15: none has two near-identical full-length contigs, which the gate needs.
- 3653, 3603, 3625 (fusion split share, exact INSERT_MAX gap, flank repeat 50%) on rep_floor15 and rep_floor_disc, where IVANKA_FUSION_SPLIT fires; the split there is far from all three thresholds.

## Not attempted (time)
Rescue stages (reservoir pair, collinear, split rescue, residual graph), pair cover, single-alternative rule, residual peeling rounds (5074, 5101: designs below), circle/near-cycle repair, SNV audit, ranking/redundancy ties.
- 5074 design: needs exactly as many original candidates as the productive residual round; every single-genome input tried gives 2 candidates (A plus a duplicate), so round 2 never adds.
- 5101 design: a hidden genome H that round 1 misses because it lies past the first 50,000 kept pairs, found in round 2 after the second contig's pairs are peeled; needs about 105,000 pairs and H inside the first 80,000 pairs for read-backed depth, which conflict. Not built.

## Possible assembler issues seen
- Pairs with no 31-mer (reads under 31 nt, normal in trimmed data) count in the denominators of the 15% pair-share floors (masks.len() counts every distinct pair in the first 80,000). With rep_dl220's two strains (no Q), 8,000-12,460 added distinct 20-nt pairs give one contig (C, 3,018 nt); 12,500 or more give two other contigs (1,145 + 2,864 nt): reads that carry no 31-mer change which genome is reported.
- Read order again: the read-backed statistics see only the first 80,000 pairs, so moving 3% of the pairs to the end of the file (hole_* cases) changes the primary choice and splits the output.

## Third round (December 25, 2026)

Nine cases in `benchmarks/output_lock/targeted_c.py` catch 9 more changes; 4132 is equivalent; 1916 and 1940 are unclear. The first-round table above still shows each change as it stood before rounds 2 and 3; these sections record the later catches. Two rows of that table name the wrong token on their line: the audit's patch (by byte offset) changes the `100` in `fit.smaller * 100 < total * 10` for 4572 (search.rs:24) and the second `>=`, in `f.novel * 100 >= placed * 5`, for 4110 (admission.rs:36). The round's notes follow.

One line per change attempted: id, result, input, and for failures why. Killing cases are in
targeted_c.py (LOCKED); a kill repeats on a rerun of both builds. The harness and the
exploratory generators were kept with the audit's working files, not in the repository.

Method: an instrumented copy of the beta.1 tree (extra eprintln lines only: rescue entry,
reservoir search, residual-graph admission/selection, split rescue, collinear candidates, pair
cover) showed each stage's counts on probe inputs, so thresholds could be hit exactly. Tricks:
- distinct 20-nt pairs raise the distinct-pair total without placing (rescue shares);
- extra exact pairs of the major strain raise placed pairs without adding novel pairs;
- a linear genome R + V + R with a short (< 125 nt) terminal repeat makes the assembler close a
  cycle that the circle repair reopens;
- two molecules sharing a repeat with a few SNPs per copy (fus3) are joined into one contig.

## Killed this round (9 changes, 9 cases)
- 4572 KILLED rt_508 (reservoir search: smaller strain's exclusive pairs 10.02% of the total).
- 4573 KILLED rt_508 (same).
- 4555 KILLED dil60_5000 (placed pairs under half the total, over a third); also dil60_4000.
- 4110 KILLED tie_90_13_249 (residual-graph admission: novel pairs exactly 5.00% of placed).
- 2652 KILLED two_s90_m13, two_s90_m11 (pair cover's novel count wraps; screen also showed
  differences on tie_90_13_249, two_s90_m8, mix2_s150_m14, mix2_s45_m20, mix2_s45_m35).
- 2747 KILLED fxa_900_6 (pair cover length ratio 0.77); also fxa_900_10, fxa_800_6.
- 1972 KILLED rvr_3000_100, rvr_3300_60 (closed path 3,524-4,035 nt reopened).
- 3559 KILLED f3_r250_k2_w10 (joined contig 2,643 nt, under the 3,000-nt split minimum).
- 3580 KILLED f3_r250_k2_w10 (same; screen: also f3_r250_*, fzf_r250_k8, fzf_r400_k8).

## Tried, not killed
- 4554: rt_508. Needs a library of exactly one distinct pair (degenerate).
- 4124: two_s90_m13, tie_90_13_249, mx_s30_m50, tandemhom1500 (the last two are inputs where the
  changed admission does pick another alternative, but the residual graph then adds nothing).
  Needs an alternative with the most novel pairs, under 85% union, whose residual path is accepted.
- 4309 (residual-graph walk mask keeps one extra bit): rp_13_40_AC/GT (B with an exact 40-nt
  repeat preceded by bases of different low bit, so the changed walk passes the revisit). The
  reference's residual graph produced no candidate there, so nothing to change.
- 4597, 3791: dil60_5000 (with placed under half the total the split rescue and collinear
  stages still find no candidates).
- 3509: f3L_1450_100/_70/_45, f3L_1600_100/_45 (the collapsed-repeat split fires on the 1,450
  cases, but its balance test is far from the threshold).
- 1916, 1940, 1980, 1981, 1998, 2611: rvr_3000_100, rvr_3300_60, rvr_3700_100 and the circ*/termdup*
  corpus. 1916/1940 look EQUIVALENT on the repair path: repair needs a sequence of at least
  3,524 nt, so the core passed to breakpoint::locate is at least 3,012 nt and never 2,499-2,500;
  the other caller (near_cycle) was not reached by any input, so not proved.
- 2620, 2687, 2689, 2709, 2738: fxa_1000_10, fxa_1000_6, fxa_900_6 and the 39 pair-cover inputs of
  the screen. Exact ties (500 nt, 95% breadth) not built: depth holes that lower breadth also make
  the primary tile (tiling.rs) and the pair cover stops firing (covh_*, cove_*).
- 4069, 4070 (rescue eligibility 95%): snph_3..6 tried to lower the pool strain's breadth by moving
  its SNP-covering pairs late; the assembler then builds the strain with the major allele at those
  sites, so its breadth does not drop.

## Screened only (no difference on the inputs named)
- Rescue group (35 inputs where the rescue stage runs): 4058 4069 4070 4124 4309 4597 4608 4643
  4646 4649 4660 4683 4686 2888 2889 2952 2955 1003 1005 1007 1011 3791 3819 3854 3868.
  Split rescue never fired on any input (it needs exact losses over 5% of baseline pairs that are
  only ambiguously placed on the two parts: parts with an internal repeat the joined contig lacks).
- Pair cover group (39 inputs): 2620 2687 2689 2709 2738.
- Circle group (13 circ*/termdup* inputs): 1916 1940 1972 1980 1981 1998 2611.
- Fusion group (44 fusion inputs): 3509 3603 3625 3653 1061.
- Seeds/audit group (seedlow1/3, audit2/6): 1457 1505 1613 1637 1712 5162 5164 5203 576 580 586.
- Mixture group (49 mixture inputs): 3370 3372 3436 3470 4787 3717 2348 2414 2433 2518 2579 3153
  3165 3214 3219 5074 5101 2291 (all 882 runs the same).
- First corpus pass (77 inputs, all same): 50 217 225 344 346 382 384 420 422 472.

## Believed equivalent
- 4132 (residual-graph admission `placed == 0` -> `== 1`): with exactly one placed pair either
  counts[0] is 0 (the original returns None too) or that pair is on the primary, so every
  alternative has 0 novel pairs and fails the 5% floor (0 < 5): None either way.
- 1916, 1940: see above (only on the repair path).

## Possible assembler bugs / behaviour worth a look
- Small circular genomes: reads of a 600-, 800- or 1,200-nt circle all give one 2,831-nt contig
  (several copies of the circle); circles of 3,600-5,000 nt give L + 512 nt (the 512-nt terminal
  duplicate is kept, since every adjacency is read-supported and the repair only reopens at an
  unsupported junction). A linear genome with an identical 300-400 nt start and end (termdup*)
  is also written longer than the genome (3,600 -> 3,785 nt; 1,000 -> 2,831 nt).
- Reads that carry no 31-mer again move decisions: 20 more distinct 20-nt pairs (rt_500 -> rt_520,
  distinct-pair totals 4,492 -> 4,512) switch the second output contig from the reservoir pair
  (2,994 nt) to a different residual-graph path (2,966 nt).
- 2652's change (pair cover novel count wrapping) changes output on 7 of 39 inputs, so the
  novel-pair floor of the pair cover is often the only thing standing between a mosaic pair and
  the output: on two_s90_m11 the changed build writes 2 contigs instead of the reference's 3.
