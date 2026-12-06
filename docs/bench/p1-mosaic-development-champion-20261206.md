# Ambiguous-pair mosaic split development champion — 2026-12-06

Development promotion only. The P0 checkpoint and the formal P1
candidate campaign remain immutable and separately identified.

Exact measured source: `047a04e2e2164f7c526c5a76ac2c458c0760fcad`.
Native binary SHA256:
`215adbf085a1cd6dfaf603dbae59d182748cea1f7b612530321f62daf92c5f47`.
Portable overlay SHA256:
`ebd1c92b1818101d20f49a2d4733f5cd0702778a8a7eaa57a06de95d1354c456`.

The fallback runs only if the established reservoir cannot accept a
pair. It retains comparable shorter paths, the existing unique-pair
union and exclusive support thresholds, and at least 95% baseline
canonical k-mer retention. Full inward-facing ambiguous exact paired
placements can explain otherwise lost baseline support; they cannot
count as unique exclusive support. The assembler receives no truth,
reference, or expected genome length.

All 758 fixed native inputs completed: 464 original, 96 replacement,
198 physical. 757 outputs byte-identical to PR960, one improved and
zero regressed. Equal strains s003 changes from 4998.451373115838
to 9516.549380270215 (+90.39%). This is the same development roster
used to select the heuristic, not independent validation.

Two guarded frozen MiCall overlays completed successfully:
- equal_strains-s003: 9516.549380270215, 98.481% of best frozen rival;
  prior formal candidate 4998.451373115838. Sampled whole-container RSS
  369041408 -> 375111680 bytes (+1.64%).
- complex_mixture-s004: 9975.13553168461, identical to PR960;
  sampled whole-container RSS 485085184 -> 482660352 bytes.

The full native screen SHA256 is
`44059d0d15d0d749cf7a3eae76cb84b655aa2082e75d9b54b68354a0122361b2`.
Retained at `/workspace/ivanka-development-20261206T0339Z/mosaic-screen.jsonl`.
Publication registration `620c356773d1a4549c842c0e33ea04b248de7b4a7f8ce48e6565365693f13576`.
Independently verified signed snapshot `af5c9d5f3bdc520c7e5c75a1bbcb9534b32c528c`: both exact
artifact results present, H132 and H053. All 192 Rust tests, canonical
Clippy, both CI jobs and 21 reference-isolation checks pass.

Promote only as development champion, not as a formal qualification,
new physical integrated pass or proof of RAM dominance.
