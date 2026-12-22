# Service source guards that survive a shared git parent

Supervised services execute from pinned checkouts. The usual run-script
guard is

```sh
test "$(git -C "$SOURCE" rev-parse HEAD)" = "$PIN"
test -z "$(git -C "$SOURCE" status --porcelain)"
```

That is sufficient for a standalone clone, but not for a linked worktree.
A worktree keeps HEAD, the index and the object store in the parent
repository (`$SOURCE/.git` is a `gitdir:` pointer). If the parent is moved
or reclaimed, every git command fails even though the working tree that
the service executes is complete, and the service cannot start at all.

`scripts/service_source_guard.py` separates the two facts:

* **Content is authoritative.** `capture` records every source path except
  the root `.git` metadata: file type, mode, size and SHA-256, symlink
  targets, directory modes and the source root's own mode. The document
  also carries the exact commit pin and an `identity_sha256` over the
  canonical `(schema, pin, root_mode, entries)` body. `verify` re-walks the
  tree and fails closed on any missing, extra or changed path, including an
  unreadable subtree.
* **Git metadata is an additional check.** When `git rev-parse HEAD` is
  readable, `verify` also requires it to equal the pinned commit and
  reports `head_verified`. When it is not readable (dangling worktree
  parent, git absent), verification continues by content and reports
  `unavailable: <reason>`; it never silently accepts a different HEAD.

Pin the manifest file digest in the run script, not just its path. The
manifest and the optional status document must live outside the guarded
source, otherwise they would themselves become extra content.

```sh
test "$(sha256sum "$GUARD" | cut -d' ' -f1)" = "$GUARD_SHA256"
test "$(sha256sum "$MANIFEST" | cut -d' ' -f1)" = "$MANIFEST_SHA256"
"$PYTHON" "$GUARD" verify --source "$SOURCE" --manifest "$MANIFEST" \
  --manifest-sha256 "$MANIFEST_SHA256" --status "$STATUS" || exit 1
exec flock --no-fork -n "$LOCK" "$WORKER"
```

Keep the guard file outside the guarded checkout as well: a guard stored
inside the source it verifies would be covered by the same manifest and
could not detect its own modification. A small standalone copy in the
service directory, with its digest pinned literally in the run script,
keeps the root of trust in the run script.

`--status` writes an `ivanka.service-source-status.v1` document atomically
on success and on failure, with the source path, pin, manifest and content
identity digests, git state, entry count, UTC check time and the bounded
error text. A repeated s6 restart therefore leaves a durable reason
instead of only a log tail.

## Refresh and rollback

Refresh and rollback change service files, so they are operator actions.
The safe shape is:

1. Capture the manifest of the currently executed source while it is
   still intact, and archive its working tree (without `.git`) as the
   rollback bundle. Do this before any parent repository is retired.
2. Verify the new merged source (`capture --pin EXACT_MERGE`, then
   `verify`) in a separate directory; never overwrite the old one.
3. Back up both copies of the run script (`/etc/services.d/.../run` and
   the live `/run/service/.../run`), edit both to the new source, manifest
   digest, guard digest and expected pin, then restart only that service.
4. Confirm the status document says `verified` with the expected pin, and
   confirm the worker's own progress markers.
5. Roll back by restoring the run-script copies and the archived source
   tree, then restarting the same service. A rollback needs the archive
   because a pin that was never pushed to the remote cannot be fetched.

No step checks available disk space; a real I/O failure is reported by
the guard's status document.
