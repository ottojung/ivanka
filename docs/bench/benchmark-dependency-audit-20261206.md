# Dependency inventory before whole-tree retirement

The static audit is an additional diagnostic for maintenance, not a new
benchmark admission gate and not permission to remove anything. Service
uptime, an ignored Git directory, or an already published score does not
prove a checkout or run tree is disposable.

Example (read-only except the fresh report):

```sh
python3 scripts/benchmark_dependency_audit.py \
  --service-root /etc/services.d --service-root /run/service \
  --registry /workspace/ivanka-version-publication-registry \
  --protect /workspace/micall-frozen-seven-20261117/service-runtime \
  --protect /path/to/pinned-selected-readback-spec.json \
  --candidate /workspace/proposed-retirement-root \
  --out /path/to/fresh-audit.json
```

The report inventories literal workspace paths in Ivanka/PX service scripts,
bounded referenced shell/JSON metadata, publication requests and ready
registry roots, digest-verified archived source manifests, explicit retained
roots, resolved symlink targets, Git
worktree common directories and alternate object stores. It flags missing
or unreadable dependencies separately. It never executes shell text, probes
containers, changes services, or deletes files. Candidate status
`not_proven_unused` expressly does not authorize deletion.

Shell expressions, dynamic paths, process open files, private scientific
dependencies not named in the supplied metadata, and bounded traversal
refusals require separate proof. The existing evidence and worker guards
remain unchanged. Avoid deleting a whole worktree's parent Git directory
while its checkout is deployed; use independently restored source checkouts
instead. Retain exact plans, selection inventories, immutable terminal
evidence and provenance needed for independent re-scoring even when a
public metric snapshot already exists.
