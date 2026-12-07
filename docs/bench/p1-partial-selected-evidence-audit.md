# Partial P1 selected-evidence replay

The default selected-evidence audit still requires a complete unadopted
selection. During cohort recovery, an incomplete inventory is not a reason
to postpone checking the witnesses that are already selected.

Use the same pinned selection, inventory and original registry with the
explicit flag `--allow-incomplete-selection`. The separate
`ivanka.p1.selected-evidence-partial-audit.v1` report binds the same source
pins, checks the exact original/replacement/outstanding roster and lists the
outstanding parents separately. It never marks a cohort adopted or a phase
qualified. It does not replay the original registry's witnesses; use
`p1_admission_audit --replay-registry` for that independent check.

The CLI exits 1 on any unverified selected replacement or existing rival
evidence, 2 when those replays succeed but the selection is incomplete, and
0 only when the selected evidence is verified and the selection is complete.
Do not use an exit-2 report as a qualification claim or authorization for
execution. No historical receipt is altered and no new assembly is run.
