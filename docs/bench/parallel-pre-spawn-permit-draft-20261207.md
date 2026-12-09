# Draft: prospective exact pre-spawn recovery

**Not approved for deployment.** This candidate does not resolve the legacy
unbound lease and must not be used against live guard state. The
historical absence of a CID is not evidence of absence of spawn authority.

A new opted-in parallel claim binds a private permit namespace inode and
nonce, exact journal inode/prefix, and a unique token. The controller holds
an exclusive claim-inode flock throughout its scope. Before invoking spawn,
the controller revalidates the claim under the pool lock, writes a durable
immutable permit and independently appends a journal audit. Failure of
either write refuses spawn. A present marker OR audit blocks pre-spawn
recovery, including a single lost authority record. Joint deletion of both
records or arbitrary malicious rewriting is outside this protocol's proof;
operators must preserve the namespace and journal.

Recovery under the existing shared barrier and pool lock requires the exact
claim lock, dead controller identity, unchanged pinned storage namespace,
complete exact per-lease history, absent CID entry and compatible observer.
Global STOP and P1 boundary requests refuse this new branch. Recovery archives
its exact evidence before appending a CID-null reconciliation; the watchdog
can recognize that specific closed lease as neutral, not as a scientific
result or fresh readiness grant. An older observer lacks the new live
capability record. Its presence is not itself readiness. Existing bound-CID
recovery and legacy refusal remain unchanged.

Remaining review/cutover requirements:

- Independently review actual final code (the design-only review identified
  the compatibility, lifetime lock, exact history and ordering requirements).
- Keep prospective source pins aligned with the exact reviewed implementation.
  Live deployment pins remain separate; no historical fixture or deployed
  identity may be changed by source-only integration.
- Prove observer capability lifetime and namespace across a real isolated
  service restart; verify single-observer deployment, PID namespace,
  source immutability and cutover ordering. No live service restart here.
- Exercise real process death and fork/exec lock ownership at every boundary,
  archive interruption, mixed-version observer/controller, and durable
  journal/permit namespace replacement. Current tests are isolated fixtures.
- Independently review the exact P1 per-arm STOP/pinned-CID reservation
  binding and archival added below. Define explicit terminal permit and
  pinned marker retention before GC.
- Post-permit/pre-CID crashes are still ambiguous and require separate proof;
  no auto-close in that case. Existing positive pre-spawn abort after profile
  refusal remains distinct from crash recovery.

No measurements, live claims, guard deployments or execution authority were
changed by this development. The code is a review candidate, not an operator
instruction or an authorization to bypass existing guards.

## Follow-up: exact live claim inode binding

The original lock acquisition checked the inode only when opening the file.
Authorization and retirement subsequently compared pathname bytes; a new
inode containing identical bytes could escape that check. Hold the descriptor
and recheck that the pathname still identifies its locked regular inode
before and after durable authority publication, before normal retirement,
and throughout recovery proof and archive publication. A failed post-permit
check retains the authority evidence and refuses spawn. A substituted claim
is not unlinked or renamed. This protects the held-lock contract; it is not
proof of historical inode identity before a dead controller's recovery.

Four regression tests cover replacement before authority, replacement during
authority publication, replacement before ordinary exit, and replacement
during recovery proof. This remains an undeployed source-only draft; existing
reviewed source pins are deliberately unchanged.

Actual disposable child-process tests now exercise abrupt `os._exit` after
claim publication, after lease acquisition but before permit publication,
and after both durable authority records. Recovery uses real process
identity snapshots and the kernel-released claim lock. The isolated fixture
supplies its own live capability record and mocked store namespace; it does
not run Podman or exercise a real watchdog service restart. The first two
states recover without a scientific attempt; the last remains refused.

## Real-process fixture collision

Linux process starttime is tick-granular, so two independent processes in the
same PID namespace can share the two-field fingerprint. A live-host fixture
on December 8 reproduced the existing conservative
`parallel_recovery_identity_present` refusal after its child had exited.
The guard must not treat the ambiguity as proof of absence. The real-process
fixture now captures actual kernel snapshots; on this exact refusal it
requires another PID with the same fingerprint, verifies unchanged claim and
lease evidence and tries a fresh disposable child (at most three attempts).
Deterministic fixtures separately require successful unambiguous recovery
and refusal for another PID with the same fingerprint. No production guard
semantics are changed by this test correction.

Two further isolated process fixtures verify the exact inode lock lifetime:
a fork descendant retains its inherited descriptor after the controller
exits and recovery remains blocked until that descendant exits; a descendant
that executes a new program closes the descriptor through `O_CLOEXEC`.
Both use temporary claim files, bounded waits and no live worker or Podman.
These tests do not establish watchdog service cutover or legacy recovery.

## Merge-forward: controller PID reuse

Mainline PR #1070 distinguishes a reused PID number with a complete,
different kernel identity from the original controller. Pre-spawn recovery
now uses that same conservative absence predicate. Incomplete structural
identity, a live original identity, another PID with the original fingerprint
and an unconfirmed absence still refuse. Tests cover all these cases. This
does not authorize any legacy unbound recovery or alter deployment pins.

## Actual isolated observer restart

The new test starts the real watchdog CLI in a temporary root with a local
command stub that accepts only its exact Podman namespace query. It confirms
capability and readiness bind the actual live process, terminates it, and
requires refusal of its unchanged stale capability. A legacy-style observer
then advertises valid readiness without a new capability; recovery still
refuses the dead capability. A restarted compatible CLI issues a distinct
live capability, which becomes unusable when that process exits.

This is a process-lifetime test, not an s6 deployment or a proof that an old
and a new observer cannot coexist. Single-observer cutover and immutable
executing source still require independent operator attestation.

## P1-only reservation binding

For prospective parallel P1 calls, the immutable claim now binds the
24-hex STOP token and the claim's 32-hex token for the deterministic pinned
CID pathname. Before acquisition the harness publishes a durable marker
containing the exact lease, owner and claim token. The authority write checks
that the initial lease names that CID pathname, the marker and STOP are
exact, and the CID file is genuinely absent. The nonparallel P1 and PX
reservation paths are unchanged.

Pre-spawn recovery observes only these claim-derived paths, never scans a
directory for ownership. It checks bounded regular-file bytes and exact
device/inode, requires the marker for an acquired lease and refuses late CID,
foreign owner, missing marker, symlink or evidence drift. Its recovery
record archives the exact bytes and digests; only the arm-owned STOP is
renamed after proven closure. The marker stays as a non-reusable tombstone
and the CID file stays absent. An interruption after STOP archival can
resume without another lease close. Neutral watchdog recognition rechecks
the retained marker and requires either the recorded STOP or its absence.

The new binding is prospective only. Old claims without the new field gain
no reservation ownership. Ordinary normal exits and terminal marker garbage
collection are separate from this crash-recovery transaction. This draft
still requires an independent review and prospective pin amendment; no
live claims, deployed source identity, historical image or receipt changed.


## Observer record replacement during verification

The prospective capability proof now compares the exact bytes read after
capability verification against the verified digest, before interpreting
their controller identity. It also rechecks ALIVE against that identity,
including the graphroot, and rechecks capability and storage configuration
bytes. A fresh heartbeat by the same observer is permitted; a withdrawal
or replacement cannot certify this check. It does not claim continuous
observer liveness across arbitrary future process exits.

Before the change, deterministic isolated tests demonstrated acceptance
of a different capability between verification and owner readback, and
acceptance of a withdrawn ALIVE record. Both now refuse. Further tests
prove individually live mismatched observers are refused and a valid
replacement observer is refused at spawn authority by the originally
admitted digest. No live state, historical claims, or deployment pins
were changed.
