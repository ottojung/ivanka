# Complete pilot RSS resampling (prospective)
 
A readback of the selected P1 evidence observed ten identity-lost
controller failures with the original live anchor and a non-anchor member
whose RSS was temporarily unavailable. The first failure was measurement
unavailable, not identity loss. The subsequent natural-exit probe could
not attest the still-live container. These historical failures remain
unchanged. Two other watchdog failures are outside this diagnosis.

For a strict pilot with a stable exact binding, permit at most three
immediate complete fresh snapshots for a structurally identified live
non-anchor member whose RSS is absent and whose status read did not
report a permission or other unexpected failure. Discard the incomplete
sample. Reprove the anchor, reject identity drift or a previously missing
live member that escapes the refreshed roster, and require a complete
RSS sum over the fresh roster. The original deadline and RSS limit are
unchanged. Any unresolved or unproved exit remains fail-closed. This
is sampled RSS, not an assertion of exact instantaneous peak memory.
The independent watchdog is not modified by this patch.

The new sample-gap record retains the attempt count, resolved flag,
fresh roster size and number of previously missing members absent in the
fresh snapshot. Tests cover recovery, child exit, PID/anchor reuse,
roster escape, persistent gaps, permission failure, memory breach and
wall-time expiry. No historical receipt is rewritten and no currently
running controller is replaced. A reviewed source change is not a
claim that the live controller or independent watchdog has been upgraded.
