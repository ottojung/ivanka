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
| O5 | full-read soundness | OPEN | Four finite cases outside available certificates; universal full-read soundness |
| O6 | order-15 Euler branch connectivity | CLOSED | Connectivity lemma established |
| O7 | shared soundness certificate | OPEN | Shared soundness certificate open; E43 whole-guard runtime obligation |
| O8 | uniform minimax upper bound | OPEN | Outside critical path; not yet addressed |

---

## O2: open leaf O2 (X8' residual middle band R2_open, gap-map entry E13)

**Status:** OPEN — no leaf upgraded; milestone 2 not claimed complete.

### Claim
The sub-read obstruction excludes only sub-read interfaces: full-read is outside it.

### Analysis
- The obstruction model targets only sub-read interfaces (partial read interactions).
- Full-read branches operate at the promise scale, outside the sub-read obstruction scope.
- No full-read branch has been constructed under the obstruction, and none has been proved obstructed.
- The gap-map entry E13 (X8' residual middle band R2_open) remains open, consistent with the sub-read obstruction not covering full-read paths.

### Repair note (2026-12-23)
Verified independently: the sub-read obstruction's interface exclusion does not extend to full-read branches. The full-read branch exploration after sub-read obstruction remains viable and unblocked.

### AUDIT-STATUS
OPEN — verified interface exclusion; no full-read obstruction proved; O2 stays OPEN; no leaf upgraded; milestone 2 not claimed complete.