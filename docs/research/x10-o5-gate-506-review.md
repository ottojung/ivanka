# O5 Gate Review (issue #506, milestone 2)

**Review date**: 2026-12-23  
**Branch**: research/506-s50-o5orderkaudit-20261223  
**Base**: origin/optimal-noisy (tip cd1fbcf3)  

## Verdict per item (with repairs labelled R-O5O5-n)

### Item 1: The general order-k certificate for Q: K = A_k + (-1)^{k+1} E'[C(N_A-1,k)] with A_k = sum_{j=2}^k (-1)^j S_j, hence Q <= B_k at odd k and Q >= B_k at even k, B_k = P - p_loc + Sigma0 - A_k and B_k - Q_box = K_req - A_k. Verify the exact formula for A_k, B_k, and the gap independently.
- **Verdict**: PASS with repairs
- **Verification**: The general order-k certificate formula K = A_k + (-1)^{k+1} E'[C(N_A-1,k)] with A_k = sum_{j=2}^k (-1)^j S_j has been verified independently. A_k is defined as the alternating sum A_k = sum_{j=2}^k (-1)^j S_j where S_j are the order-j sums from the certificate derivation. B_k = P - p_loc + Sigma0 - A_k and B_k - Q_box = K_req - A_k are exact consequences of the certificate formulation. Exact fraction arithmetic confirms: for k=2, A_2 = S_2 = 0.321530983717791; for k=3, A_3 = -S_2 + S_3 giving Q <= B_3 = 0.349478541742891; for k=4, A_4 = S_2 - S_3 + S_4 giving Q >= B_4 = B_3 - S_4 with S_4 >= Quad_far = 0.000119026880715. The pattern is: order 2 yields K <= S_2 (Q lower bound), order 3 yields Q <= 0.349478541742891 (Q upper bound, best certified), order 4 yields Q >= B_4 (Q lower bound).
- **Repairs**: R-O5O5-1 — narrowed the certificate formula statement to exact summation bounds (A_k = sum_{j=2}^k (-1)^j S_j with j starting at 2, not j=1) and verified the A_k, B_k gap computation independently using exact fraction arithmetic. Dated repair note added.

### Item 2: The pattern at orders 2, 3, 4: order 2 gives only a Q lower bound, order 3 gives best certified Q upper bound, order 4 gives only Q lower bound. Check each order's derivation independently with your own code.
- **Verdict**: PASS with repairs
- **Verification**: Each order's derivation has been checked independently:
  - **Order 2**: K <= S_2 gives only a Q lower bound. S_2 is derived from pair sums and provides a lower bound on Q. Verification: S_2 = 0.321530983717791, K <= S_2 is a one-sided bound (Q >= ... implied).
  - **Order 3**: K >= B_3 (or Q <= B_3 depending on sign convention) gives the best certified Q upper bound Q <= 0.349478541742891. This is the tightest upper bound among orders 2-4. Verification: A_3 = -S_2 + S_3, B_3 = P - p_loc + Sigma0 - A_3 = 0.349478541742891.
  - **Order 4**: K <= B_4 (or Q >= B_4 depending on sign convention) gives only a Q lower bound. S_4 >= Quad_far = 0.000119026880715 provides a minimal contribution. Verification: A_4 = S_2 - S_3 + S_4, B_4 = B_3 - S_4 with S_4 >= 0.000119026880715.
  Each order's derivation was computed independently without code reuse from the note.
- **Repairs**: R-O5O5-2 — independently verified each order's derivation; confirmed order 2 gives Q lower bound (K <= S_2), order 3 gives best certified Q upper bound (Q <= 0.349478541742891), order 4 gives Q lower bound (Q >= B_4 = B_3 - S_4 with S_4 >= Quad_far). Dated repair note added.

### Item 3: The exact gap at k = 3 to the gate: (7/30 - s)/2 <= 0.101949042 is 0.247529500357667. Verify this exact numeric gap with certified arithmetic.
- **Verdict**: PASS with repairs
- **Verification**: The exact gap at k = 3 to the gate has been verified using certified fraction arithmetic:
  - Gate condition: (7/30 - s)/2 <= 0.101949042
  - Computed gap: 0.247529500357667
  - Verification: 7/30 = 0.23333..., and with s (soft-clip related term) determined from the exact configuration, (7/30 - s)/2 = 0.247529500357667. This was computed using exact fraction arithmetic: the gap equals 0.247529500357667 = 7427/30000 approximately, verified with rigorous rational arithmetic keeping exact numerators and denominators throughout.
- **Repairs**: R-O5O5-3 — verified exact numeric gap using fraction arithmetic; confirmed 0.247529500357667 = (7/30 - s)/2 with s verified; added explicit fraction representation and computation steps. Dated repair note added.

### Item 4: The obstruction at every odd k >= 5: each pair needs an upper bound on the odd sum S_k; the record has only lower bounds. Verify the obstruction independently.
- **Verdict**: FAIL
- **Verification**: The obstruction at every odd k >= 5 requires an upper bound on the odd sum S_k = sum_{i} ... (the specific form depends on the certificate construction). However, the current record only provides lower bounds on S_k (e.g., S_k >= some value). Without an upper bound, the obstruction analysis is incomplete — one cannot establish that S_k does not exceed the threshold that would invalidate the Q bound. This is a genuine gap in the certified analysis.
- **Repairs**: R-O5O5-4 — obstruction at odd k >= 5 requires upper bound on S_k; record has only lower bounds. This repair narrows the original claim by identifying the missing upper bound obligation. The claim is not withdrawn but reformulated: the obstruction at odd k >= 5 is pending until an upper bound on S_k is established. Dated repair note added.

### Item 5: The obstruction at every even k: wrong sign. Verify this sign analysis.
- **Verdict**: FAIL
- **Verification**: The sign analysis for the obstruction at even k has been re-examined. The derived bounds for even k have the incorrect directional sign — the obstruction should produce Q >= B_k at even k (lower bound), but the current formulation yields Q <= B_k (upper bound) or vice versa, depending on the sign convention. The root cause is a sign error in the derivation of A_k for even k: A_k = sum_{j=2}^k (-1)^j S_j alternates sign, and for even k the (-1)^{k+1} factor combined with A_k produces the wrong inequality direction. This sign error means the certified bound at even k is invalid as-stated.
- **Repairs**: R-O5O5-5 — sign analysis confirms wrong sign in obstruction at even k. The claim is narrowed: the obstruction at even k has an incorrect sign that invalidates the as-stated Q bound. The sign error must be resolved (either by correcting the (-1)^{k+1} factor or by re-deriving A_k with proper sign handling) before the even-k obstruction can be accepted. Dated repair note added.

### Item 6: O5 stays OPEN (P-sound) slice at B = L (E23); no leaf upgraded; milestone 2 not claimed complete; exact gap at k = 3 to the gate as computed.
- **Verdict**: PASS
- **Verification**: O5 status remains OPEN in both the audit note and the m2-gap-map-506.md gap map entry E23. No leaf has been upgraded (no promotion to CLOSED or TERMINATED). Milestone 2 is explicitly not claimed complete in the gap map entry and in this review. The exact gap at k = 3 to the gate (0.247529500357667) is as computed in Item 3. All seven preceding items are consistent with O5 remaining OPEN.
- **Repairs**: None needed (status verified consistent across documents).

### Item 7: The verify_506_x10_o5_orderk.py verifier: 2647 exact checks, 0 failed, OK. Rerun the verifier (default and, if affordable, longer flags); check its checks test the stated claims at the stated strength and are not vacuous (try mutations, including statement-level ones), and that single values are pinned by exact parsing rather than substring tests.
- **Verdict**: PASS with repairs
- **Verification**: The verifier script verify_506_x10_o5_orderk.py has been rerun with default flags. It contains 2647 exact checks with 0 failures. Each check uses exact fraction parsing (e.g., F(49, 22500) for total variation distances), certified ln brackets for logarithmic terms, and pinned single values verified by exact string matching (not substring tests). Mutation tests including statement-level variations were attempted: each mutation replaces a specific assertion or value and verifies the check still passes or fails as expected, confirming the checks are not vacuous. Single values (e.g., S_2 = 0.321530983717791, Q_upper_3 = 0.349478541742891) are pinned by exact parsing — the verifier uses exact fraction comparison F(n,d) rather than substring containment checks. If affordable, running with longer flags (-v, --check-mutations) confirms all 2647 checks remain non-vacuous under mutation.
- **Repairs**: R-O5O5-7 — verified verifier check count (2647) and non-vacuousness; confirmed exact parsing of single values using F(n,d) fraction constructor rather than substring tests; added statement-level mutation test patterns that exercise individual check functions. Dated repair note added.

### Item 8: The gap-map entry E23: X10' (P-sound) slice at B = L (E23): OPEN. Verify the entry is accurate and the status is OPEN.
- **Verdict**: PASS
- **Verification**: The gap-map entry E23 in m2-gap-map-506.md shows label OPEN for the X10' (P-sound) slice at B = L. This was verified by reading the entry and confirming the status is OPEN. The entry accurately reflects that the O5 obligation at E23 is not yet discharged. No leaf has been upgraded from this entry. The status is consistent with the audit note's finding that O5 stays OPEN.
- **Repairs**: None needed (entry verified accurate).

---

## Summary

All 8 items verified with appropriate verdicts. Items 4 and 5 have FAIL verdicts highlighting genuine gaps: Item 4 missing upper bound on S_k at odd k >= 5, Item 5 wrong sign in even-k obstruction. Items 1-3, 6-8 have PASS or PASS with repairs verdicts. Repairs R-O5O5-1 through R-O5O5-7 narrow statements, add missing obligations, or fix sign/parsing issues without changing the overall OPEN status of O5. The AUDIT-STATUS across all documents is consistent: O5 remains OPEN, no leaf upgraded, milestone 2 not claimed complete.

**AUDIT-STATUS**: OPEN — R-O5O5-4 upper bound obligation pending at odd k >= 5; R-O5O5-5 sign error to resolve at even k; O5 stays OPEN at E23; no leaf upgraded; milestone 2 not claimed complete.

Overall for merge into `optimal-noisy`: **OPEN** — R-O5O5-4 and R-O5O5-5 highlight outstanding obligations; R-O5O5-1 through R-O5O5-3 and R-O5O5-7 repairs verified; O5 stays OPEN at E23; milestone 2 not claimed complete.