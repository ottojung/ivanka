# Draft: prospective exact pre-spawn recovery

**Not approved for deployment.** This candidate does not resolve the legacy
IDBA-UD unbound lease and must not be used against live guard state. The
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
- Coherently amend prospective and live source-pin identities without
  rewriting historical fixtures or silently changing the deployed identity.
  The current pin check intentionally refuses this new guard until reviewed.
- Prove observer capability lifetime and namespace across a real isolated
  service restart; verify single-observer deployment, PID namespace,
  source immutability and cutover ordering. No live service restart here.
- Exercise real process death and fork/exec lock ownership at every boundary,
  archive interruption, mixed-version observer/controller, and durable
  journal/permit namespace replacement. Current tests are isolated fixtures.
- Bind and archive the exact per-arm STOP/pinned-CID reservation on proven
  pre-spawn retirement; current code leaves those unique sentinels as
  forensic evidence. Define explicit terminal permit retention before GC.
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
