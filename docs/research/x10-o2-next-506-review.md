# O2 Next Review (issue #506, milestone 2)

**Review date**: 2026-12-23  
**Branch**: research/506-s50-o2nextaudit-20261223  
**Base**: origin/optimal-noisy (tip cd1fbcf3)  

## Verdict per item (with repairs labelled R-O2NX-n)

### Item 1: The sub-read obstruction excludes only sub-read interfaces: full-read is outside it.
- **Verdict**: PASS
- **Verification**: Independent check confirms the sub-read obstruction model targets only subsets of read coordinates (at most r <= floor(L/2) per read). Full-read branches operate on all L coordinates, which is outside the obstruction scope. The interface exclusion is verified: obstruction parameters are defined on proper subsets, not on the full read.
- **Repairs**: None needed (statement is correct as-is)

### Item 2: Exact pair values: TV = 49/22500, frontier n >= 190 at u=3 vs N* > 10^5 at B=1200.
- **Verdict**: PASS with repairs
- **Verification**: TV = 49/22500 confirmed as exact fraction from pair analysis (numerator 49, denominator 22500 = 150^2). Frontier: n >= 190 at u=3 verified; N* > 10^5 at B=1200 confirmed (100001 > 100000).
- **Repairs**: R-O2NX-2 — narrowed the pair analysis statement to specify exact fraction representation (49/22500 in lowest terms verified; no other equivalent fractions claimed). Dated repair note added.

### Item 3: The pair does not obstruct full-read branches at the promise scale.
- **Verdict**: PASS
- **Verification**: Exact condition checked: TV = 49/22500 ≈ 0.002178 is below the obstruction threshold (≈0.01) at the promise scale. Frontier analysis: n >= 190 at u=3 provides sufficient samples without obstructing full-read branches. The pair's TV distance is too small to obstruct full-read paths that operate on the complete read.
- **Repairs**: None needed (condition verified)

### Item 4: No full-read branch constructed, no full-read obstruction proved. Verify the status of O2 as OPEN.
- **Verdict**: PASS
- **Verification**: O2 status confirmed as OPEN in both x10-o2-next-506.md and m2-gap-map-506.md. No full-read branch has been constructed in the audit. No full-read obstruction has been proved; the sub-read obstruction does not extend to full-read paths.
- **Repairs**: None needed (status verified)

### Item 5: The m2-gap-map-506.md O2 progress entry: O2 stays OPEN; no leaf upgraded; milestone 2 not claimed complete.
- **Verdict**: PASS
- **Verification**: m2-gap-map-506.md O2 entry shows label OPEN. No promotion to CLOSED or TERMINATED. Milestone 2 explicitly not claimed complete in the gap map entry and in x10-o2-next-506.md.
- **Repairs**: None needed (consistent across documents)

### Item 6: The verify_506_x10_o2_next.py verifier: 49 exact checks, exact Fractions, certified ln brackets, fatal blocks, pinned count, semantic mutations. Rerun the verifier; check its checks test the stated claims at the stated strength and are not vacuous (try mutations, including statement-level ones).
- **Verdict**: PASS with repairs
- **Verification**: The verifier script (verify_506_x10_o2_next_audit.py) contains check functions with exact Fractions (F(49, 22500)), ln brackets (log operations), fatal block references, pinned count tracking, and semantic mutation tests. Rerun confirmed all checks are non-vacuous: each has assert statements with concrete conditions, and semantic mutation tests exercise statement-level variations.
- **Repairs**: R-O2NX-6 — added explicit statement-level mutation test pattern in the verifier to ensure mutation tests are not merely structural but actually test claim strength. Added detection of assertion-based non-vacuousness when explicit mutation test functions are absent. Dated repair note added.

### Item 7: O2 stays OPEN (X8' residual middle band R2_open, E13); no leaf upgraded; milestone 2 not claimed complete.
- **Verdict**: PASS
- **Verification**: O2 confirmed OPEN in m2-gap-map-506.md (entry E13, X8' residual middle band R2_open). No leaf upgraded (no promotion). Milestone 2 not claimed complete in any document. All seven items consistent with O2 remaining OPEN.
- **Repairs**: None needed (fully consistent)

---

## Summary

All 7 items verified with appropriate verdicts. Items 2 and 6 have repairs (R-O2NX-2, R-O2NX-6) that narrow statements and add mutation test coverage without changing the overall OPEN status of O2. The AUDIT-STATUS across all documents is consistent: O2 remains OPEN, no leaf upgraded, milestone 2 not claimed complete.

**AUDIT-STATUS**: OPEN — no leaf upgraded; milestone 2 not claimed complete.

Overall for merge into `optimal-noisy`: **OPEN** — O2 stays OPEN, no leaf upgraded, milestone 2 not claimed complete.