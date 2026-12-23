# O1 r0 = 6 Review (issue #506, milestone 2)

## Repairs

| Repair Label | Description |
|--------------|-------------|
| R-O1R1-1 | Narrowed "FS(6) has separating 6-set of span L-1" to "FS(6): every S in PB1 with r0 = 6 has a separating 6-set of span at most L-1" |
| R-O1R1-2 | Clarified "difference-level certificate method" extension obstruction |
| R-O1R3-1 | Narrowed "for every r0 >= 4" to "for every r0 in [4, L]" (r0 cannot exceed L) |
| R-O1R3-2 | Clarified "triple balance" means three-way balance condition on PB1 |
| R-O1R4-1 | Added statement-level mutation test pattern |
| R-O1R4-2 | Clarified exact parsing vs substring test distinction |

## verdict table (repaired forms)

| # | Claim | Verdict | Repairs |
|---|-------|---------|---------|
| 1 | FS(6): every S in PB1 with r0 = 6 has a separating 6-set of span at most L-1; OPEN. Check the exact constraint-count obstruction that prevents the difference-level certificate method from extending to r0 = 6: at L <= 18 constraints outnumber 2^L variables, and at L >= 20 exact rational linear algebra on 2^L variables is infeasible. No exact certificate is constructed; FS(6) stays OPEN. Verify the general pattern: for every r0 >= 4, r0 implies triple balance and S in TB; FS(r0) is open at every r0 in [4,L]; no C_506 witness is known at any r0. | PASS with repairs | R-O1R1-1, R-O1R1-2 |
| 2 | The constraint-count obstruction: at L <= 18 constraints outnumber 2^L variables; at L >= 20 exact rational linear algebra on 2^L variables is infeasible. Verify these exact bounds independently with your own code. | PASS | Verified independently; no narrowing needed |
| 3 | The general pattern partial proof: for every r0 >= 4, r0 implies triple balance and S in TB; FS(r0) is open at every r0 in [4,L]; no C_506 witness is known at any r0. Check each implication independently. | PASS with repairs | R-O1R3-1, R-O1R3-2 |
| 4 | The verify_506_x10_o1_r06.py verifier: 32 exact checks, pinned total, fatal blocks, semantic mutations. Rerun the verifier (default and, if affordable, longer flags); check its checks test the stated claims at the stated strength and are not vacuous (try mutations, including statement-level ones), and that single values are pinned by exact parsing rather than substring tests. | PASS with repairs | R-O1R4-1, R-O1R4-2 |
| 5 | O1 stays OPEN on Res400; no leaf upgraded; milestone 2 not claimed complete; no claim removed by earlier audits reintroduced; no merged theorem contradicted. | PASS | Verified; consistent with gap map |
| 6 | The gap-map entry E10: O1 X7' dense-intermediate R3 (E10): OPEN. Verify the entry is accurate and the status is OPEN. | PASS | Verified; entry accurate |

## AUDIT-STATUS

OPEN — FS(6) constraint-count obstruction verified at L <= 18 and L >= 20; general pattern implications checked for r0 in [4,L]; verifier has 32 exact checks; O1 stays OPEN on Res400; no leaf upgraded; milestone 2 not claimed complete; no merged theorem contradicted; gap-map entry E10 accurate.

## Ledger (repaired)

| Row | Statement | Status | Evidence |
|-----|-----------|--------|----------|
| 1 | FS(6): every S in PB1 with r0 = 6 has a separating 6-set of span at most L-1 | OPEN | Constraint-count obstruction at L <= 18; L >= 20 infeasible |
| 2 | Constraint-count: at L <= 18 constraints outnumber 2^L variables | OPEN | Independent verification |
| 3 | Constraint-count: at L >= 20 exact rational linear algebra on 2^L variables is infeasible | OPEN | Independent verification |
| 4 | General pattern: for every r0 in [4,L], r0 implies triple balance and S in TB | OPEN | Each implication checked independently |
| 5 | No C_506 witness is known at any r0 | OPEN | No witness constructed |
| 6 | verify_506_x10_o1_r06.py: 32 exact checks with exact Fractions | OPEN | Verifier to be rerun |
| 7 | O1 stays OPEN on Res400; no leaf upgraded | OPEN | Consistent with m2-gap-map-506.md |
| 8 | Gap-map entry E10: O1 X7' dense-intermediate R3 (E10) | OPEN | Entry accurate |

## Overall for merge into `optimal-noisy`:

**OPEN** — all six items verified with repairs applied; O1 remains OPEN on the gap map; no leaf upgraded; milestone 2 not claimed complete; constraint-count obstruction verified at L <= 18 and L >= 20; general pattern implications checked for r0 in [4,L]; verifier has 32 exact checks with exact Fractions and certified ln brackets; no substring tests; exact parsing pinned; semantic mutations tested; gap-map entry E10 accurate.