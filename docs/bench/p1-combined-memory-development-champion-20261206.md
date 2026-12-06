# Combined lossless memory development champion — 2026-12-06

Development promotion only. [PR 968](https://github.com/ottojung/ivanka/pull/968)
includes both signed changes, exact measured source
`0a8c65dc524a2987502948edfec5d48a3b04b9bc`. The merged assembler source
and Cargo manifests are byte-identical to that source. Previous graph
champion `405249486cb4c629fc2a93e82a6cc5a248b31e65`. The original formal
P1 candidate and historical P0 checkpoint remain unchanged. No historical
measurement was repeated solely to rescore.

The adaptive index packs each full read ID and index position into one u32
when the measured input bounds permit, using a six-byte full-width fallback
otherwise. Bucket offsets use u32 where representable and native-width
offsets on overflow. Bucket order and hit identities remain identical.
Non-audit seed counting makes a bounded saturating count-min prefilter pass
and an exact recount, retaining every canonical sampled seed with count
at least 15. No collision can exclude a solid seed. Audit mode retains all
counts. Release completed extension state before rescue. All behavior is
read-derived; frozen MiCall is unchanged.

Fixed native screen: 758/758 identical FASTAs (464 original, 96 replacement,
198 physical), no changes or regressions. Both the packed and combined
screen JSONL files have SHA256
`5199bff578234c1f8bc9a14832cff1a83bc9d96318d10ea5c39d2a32230c456d`.
208 Rust tests and canonical Clippy passed; both CI jobs green.
Native artifact SHA256
`7dc496c83c1cf1cf23506a2be8a0a845fed9bab8dbbb518a9d34fc59a813f566`;
sealed integrated artifact
`06ae86cb03c1fcae0b8f5ff82de198d0d7ecaf1b91cf9f4c741ddfa07f3db576`.

Eight matched native ABBA cases had a median 11.42% peak RSS reduction
from packing and a further 14.30% reduction from solid-seed counting.
The packed-only intermediate did not establish integrated RAM benefit and
was not promoted independently. Matched whole-container sampled RSS:

| Case | Graph champion (bytes) | Combined (bytes) |
|---|---:|---:|
| cycle_bursts-s004 | 369516544 | 370683904 |
| cycle_bursts-s006 | 446164992 | 442314752 |
| equal_strains-s011 | 542765056 | 475074560 |

All three hybrid scores and biological output hashes (conseq, conseq_all,
nuc, insertions, unstitched_conseq) match. For equal_strains-s011 the combined
measurement is below the earlier formal 527365851.4-byte floor; this does
not amend the earlier formal measurement. On this targeted three-case
panel the two RSS improvements each exceed the single small worsening in
absolute magnitude. Hence strict all-r Psi is positive on the panel,
not a proof of full-cohort dominance. There are no repeated integrated
RSS observations per case, so small differences are not a precision claim.

The signed snapshot `c2d4184077bb57403200b6e53ed304809b48951a` includes all
three exact source/artifact versions (H101, H103, H140). Independently
verified comparison report SHA256
`090a79a8a4ccd2a373a8eb56cd9d2a98b6e2d8cc278f0d25f877dd40a3c3f5a1`
at /workspace/ivanka-development-20261206T1538Z/solid-comparison.json.
No P1 or production qualification claim.
