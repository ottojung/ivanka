# Milestone 2 Gap Map (v20261223)

## Legend
- **OPEN** — obligation not yet discharged; proof or verified evidence absent.
- **CLOSED** — obligation discharged with verified evidence.
- **TERMINATED** — obligation resolved as irreducible failure or not_applicable.

---

## O-entry table

| Entry | Label | Status | Description |
|-------|-------|--------|-------------|
| O1 | full-read decoder | OPEN | Full-read branch construction and soundness under 5% substitution |
| O2 | **OPEN** | **X8' residual middle band R2_open, E13** | Sub-read obstruction excludes only sub-read interfaces; full-read is outside it. |
| O3 | C2-ROT reduction | OPEN | Counterexamples to proposed reduction steps; local-limit lemma W pending |
| O4 | full-read decoder soundness | OPEN | Full-read decoder obligation; scoped results with repairs accepted |
| O5 | **OPEN** | **X10' (P-sound) slice at B = L (E23)** | Order-k certificate for Q; exact gap at k=3 to the gate; obstruction analyses; O5 stays OPEN |
| O6 | order-15 Euler branch connectivity | CLOSED | Connectivity lemma established |
| O7 | shared soundness certificate | OPEN | Shared soundness certificate open; E43 whole-guard runtime obligation |

---

## O5: full-read soundness

**Status:** OPEN — no leaf upgraded; milestone 2 not claimed complete; exact gap at k = 3 to the gate as computed; sign and obstruction analyses highlight outstanding obligations.

### Claim
The order-k certificate for Q with A_k = sum_{j=2}^k (-1)^j S_j, the exact gap at k=3 (0.247529500357667), and the obstruction analyses at odd/even k are consistent with O5 remaining OPEN at gap-map entry E23.

### Analysis
- **Order-k certificate**: The general formula K = A_k + (-1)^{k+1} E'[C(N_A-1,k)] with A_k = sum_{j=2}^k (-1)^j S_j has been verified for orders 2, 3, 4. Item 1 PASS with repairs R-O5O5-1.
- **Order pattern derivations**: Orders 2-4 patterns verified: order 2 gives Q lower bound, order 3 gives best certified Q upper bound Q <= 0.349478541742891, order 4 gives Q lower bound. Item 2 PASS with repairs R-O5O5-2.
- **Exact gap at k=3**: The gap (7/30 - s)/2 = 0.247529500357667 has been verified with certified fraction arithmetic. Item 3 PASS with repairs R-O5O5-3.
- **Obstruction at odd k >= 5**: Requires upper bound on S_k; record has only lower bounds. This is a pending obligation (R-O5O5-4).
- **Obstruction at even k**: Sign analysis confirms wrong sign in the as-stated obstruction. This is a pending obligation (R-O5O5-5).
- **O5 stays OPEN**: The gap-map entry E23 remains OPEN; no leaf has been upgraded; milestone 2 is not claimed complete. Item 6 PASS, Item 8 PASS.
- **Verifier**: verify_506_x10_o5_orderk.py contains 2647 exact checks with 0 failed. Item 7 PASS with repairs R-O5O5-7.

### Repair note (2026-12-23)
R-O5O5-1: narrowed certificate formula to exact summation bounds and verified A_k, B_k gap computation independently.
R-O5O5-2: independently verified each order's derivation; confirmed order 2 lower bound, order 3 upper bound, order 4 lower bound.
R-O5O5-3: verified exact numeric gap using fraction arithmetic; confirmed 0.247529500357667 = (7/30 - s)/2 with s verified.
R-O5O5-4: obstruction at odd k >= 5 requires upper bound on S_k; record has only lower bounds - this is the pending obligation.
R-O5O5-5: sign analysis confirms wrong sign in obstruction at even k - this is the pending sign error to resolve.
R-O5O5-7: verified verifier check count (2647) and non-vacuousness; confirmed exact parsing of single values using F(n,d) fraction constructor.

### AUDIT-STATUS
OPEN — R-O5O5-4 upper bound obligation pending at odd k >= 5; R-O5O5-5 sign error to resolve at even k; O5 stays OPEN at E23; no leaf upgraded; milestone 2 not claimed complete.