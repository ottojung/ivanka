#!/bin/sh
# Neutral Assembler Bench publication service.
#
# Replace the retired pinned publisher with the current neutral
# publication path. No benchmark execution, Podman, MiCall source or frozen
# evidence is touched: this only republishes already verified measurements.
set -eu
# Keep the literal format until every production reader supports v2.
SNAPSHOT_TRANSPORT_STAGE=${IVANKA_SNAPSHOT_TRANSPORT_STAGE:-0}
case "$SNAPSHOT_TRANSPORT_STAGE" in
    0|1) ;;
    *) echo "Unsupported benchmark snapshot transport stage" >&2; exit 3 ;;
esac
export PATH=/var/guix/profiles/per-user/puser/guix-profile/bin:/run/current-system/profile/bin:/home/lubko/.local/bin:/command:/usr/bin:/bin
export LD_LIBRARY_PATH=/gnu/store/fsgq601xi8k99r0dfgfvspx1qx60j5x2-profile/lib

R=/workspace/micall-frozen-seven-20261117
WEB="$R/live-comparator-pages"
# The publisher code is the same clean checkout that is published, so the
# service always uses the merged main version rather than a worktree pin.
REPO=${REPO:-"$WEB"}
LOG="$R/comparator-services/neutral-publisher.log"
PY="$R/bench-ci-venv/bin/python"
SYN_SOURCE=/workspace/ivanka-synthetic-v4-20261117
Q=/workspace/ivanka-caps-qualification-20261119
# Read-only PX receipt root: ingestion never launches or interrupts workers.
PX_ROOT=/workspace/ivanka-exploratory-ten-20261121
PX_REGISTRY="$PX_ROOT/private-frozen-ten-pilot-registry-20gib-20261124.json"
# Coordinator-owned canonical remap publication registry. The publisher only
# reads it; it is never installed, rewritten or defaulted by this script.
REMAP_PUBLICATION_REGISTRY=${REMAP_PUBLICATION_REGISTRY:-}
# Optional coordinator-owned verified readback. The private registry's exact
# digest must be explicitly configured; never use unverified legacy sidecars.
VERIFIED_EXACT_REGISTRY=${VERIFIED_EXACT_REGISTRY:-}
VERIFIED_EXACT_SHA256=${VERIFIED_EXACT_SHA256:-}
if { [ -n "$VERIFIED_EXACT_REGISTRY" ] && [ -z "$VERIFIED_EXACT_SHA256" ]; } ||
   { [ -z "$VERIFIED_EXACT_REGISTRY" ] && [ -n "$VERIFIED_EXACT_SHA256" ]; }; then
    echo "Incomplete verified exact coverage registry configuration" >&2
    exit 3
fi
VERIFIED_UNCOVERED_REGISTRY=${VERIFIED_UNCOVERED_REGISTRY:-}
VERIFIED_UNCOVERED_SHA256=${VERIFIED_UNCOVERED_SHA256:-}
if { [ -n "$VERIFIED_UNCOVERED_REGISTRY" ] && [ -z "$VERIFIED_UNCOVERED_SHA256" ]; } ||
   { [ -z "$VERIFIED_UNCOVERED_REGISTRY" ] && [ -n "$VERIFIED_UNCOVERED_SHA256" ]; }; then
    echo "Incomplete verified uncovered alignment registry configuration" >&2
    exit 3
fi
VERIFIED_WEIGHT_REGISTRY=${VERIFIED_WEIGHT_REGISTRY:-}
VERIFIED_WEIGHT_SHA256=${VERIFIED_WEIGHT_SHA256:-}
if { [ -n "$VERIFIED_WEIGHT_REGISTRY" ] && [ -z "$VERIFIED_WEIGHT_SHA256" ]; } ||
   { [ -z "$VERIFIED_WEIGHT_REGISTRY" ] && [ -n "$VERIFIED_WEIGHT_SHA256" ]; }; then
    echo "Incomplete verified weighted alignment registry configuration" >&2
    exit 3
fi
VERIFIED_EXTENDED_UNCOVERED_REGISTRY=${VERIFIED_EXTENDED_UNCOVERED_REGISTRY:-}
VERIFIED_EXTENDED_UNCOVERED_SHA256=${VERIFIED_EXTENDED_UNCOVERED_SHA256:-}
if { [ -n "$VERIFIED_EXTENDED_UNCOVERED_REGISTRY" ] && [ -z "$VERIFIED_EXTENDED_UNCOVERED_SHA256" ]; } ||
   { [ -z "$VERIFIED_EXTENDED_UNCOVERED_REGISTRY" ] && [ -n "$VERIFIED_EXTENDED_UNCOVERED_SHA256" ]; }; then
    echo "Incomplete extended uncovered alignment registry configuration" >&2
    exit 3
fi
# The archived read metric registry is independently recomputed and
# digest-pinned. Its historical sibling-readback sources must not follow
# the live extended registry's rolling pointer.
VERIFIED_ARCHIVE_READ_METRICS_REGISTRY=${VERIFIED_ARCHIVE_READ_METRICS_REGISTRY:-}
VERIFIED_ARCHIVE_READ_METRICS_SHA256=${VERIFIED_ARCHIVE_READ_METRICS_SHA256:-}
ARCHIVE_READ_METRICS_UNCOVERED_REGISTRY=${ARCHIVE_READ_METRICS_UNCOVERED_REGISTRY:-}
ARCHIVE_READ_METRICS_UNCOVERED_SHA256=${ARCHIVE_READ_METRICS_UNCOVERED_SHA256:-}
ARCHIVE_READ_METRICS_EXTENDED_REGISTRY=${ARCHIVE_READ_METRICS_EXTENDED_REGISTRY:-}
ARCHIVE_READ_METRICS_EXTENDED_SHA256=${ARCHIVE_READ_METRICS_EXTENDED_SHA256:-}
registry_pair() {
    if { [ -n "$1" ] && [ -z "$2" ]; } || { [ -z "$1" ] && [ -n "$2" ]; }; then
        echo "Incomplete $3 configuration" >&2
        exit 3
    fi
}
registry_pair "$VERIFIED_ARCHIVE_READ_METRICS_REGISTRY" "$VERIFIED_ARCHIVE_READ_METRICS_SHA256" "archive read metrics registry"
registry_pair "$ARCHIVE_READ_METRICS_UNCOVERED_REGISTRY" "$ARCHIVE_READ_METRICS_UNCOVERED_SHA256" "archive uncovered registry"
registry_pair "$ARCHIVE_READ_METRICS_EXTENDED_REGISTRY" "$ARCHIVE_READ_METRICS_EXTENDED_SHA256" "archive extended registry"
if [ -z "$VERIFIED_ARCHIVE_READ_METRICS_REGISTRY" ] &&
   { [ -n "$ARCHIVE_READ_METRICS_UNCOVERED_REGISTRY" ] || [ -n "$ARCHIVE_READ_METRICS_EXTENDED_REGISTRY" ]; }; then
    echo "Archive sibling registry requires archive read metrics registry" >&2
    exit 3
fi
if [ -n "$ARCHIVE_READ_METRICS_EXTENDED_REGISTRY" ] && [ -z "$REMAP_PUBLICATION_REGISTRY" ]; then
    echo "Archive extended registry requires canonical remap configuration" >&2
    exit 3
fi
# Optional continuously collected, independently verified final-consensus
# metrics. Queue publication and cache ingestion are part of every cycle;
# a separately supervised low-priority worker processes the durable queue.
AUTOMATIC_READ_METRICS_CACHE=${AUTOMATIC_READ_METRICS_CACHE:-}
READ_METRICS_SIBLING_REGISTRY=${READ_METRICS_SIBLING_REGISTRY:-}
READ_METRICS_SIBLING_SHA256=${READ_METRICS_SIBLING_SHA256:-}
registry_pair "$READ_METRICS_SIBLING_REGISTRY" "$READ_METRICS_SIBLING_SHA256" "read metrics sibling registry"
if [ -n "$AUTOMATIC_READ_METRICS_CACHE" ] && [ -z "$VERIFIED_ARCHIVE_READ_METRICS_REGISTRY" ]; then
    echo "Automatic metrics require pinned archive registry"; exit 3
fi
if [ -z "$AUTOMATIC_READ_METRICS_CACHE" ] && [ -n "$READ_METRICS_SIBLING_REGISTRY" ]; then
    echo "Sibling metrics require automatic cache"; exit 3
fi
PX_STORAGE_CONF="$PX_ROOT/storage.conf"
export PX_STORAGE_CONF
REAL_DATA=/workspace/denovo-example-io-1
TRANSACTION="$R/comparator-services/neutral-publisher-transaction.json"
# IVANKA_DATA_BRANCH_STAGE_PROTOCOL=v1
: "${IVANKA_BRANCH_STAGE_ROOT:?missing owned per-cycle staging directory}"
transaction() {
  PYTHONPATH="$REPO:$REPO/benchmarks" "$PY" -m \
    benchmarks.assembler_bench.publisher_transaction "$1" \
    --repo "$WEB" --marker "$TRANSACTION"
}

mkdir -p "$R/comparator-services"
while :; do
  # Keep the child out of an OR-list: POSIX shells suppress errexit there.
  # The parent records the exit status and retries on the next cycle.
  set +e
  (
    set -eu
    flock -n 9 || exit 0
    echo "NEUTRAL_PUBLICATION_BEGIN $(date -u +%FT%TZ)"
    # Untracked paths are not source, but the drift check below refuses them
    # before the checkout can ever be reset, so one stray build artifact stops
    # publication forever. Preserve them in an immutable quarantine with a
    # manifest; tracked modifications still fail closed. The helper is a
    # stable copy outside the checkout and runs isolated from PYTHONPATH.
    QUARANTINE="$R/comparator-services/publisher-checkout-quarantine/$(date -u +%Y%m%dT%H%M%SZ)-$$"
    if ! "$PY" -I "$(dirname "$0")/publisher_checkout.py" quarantine \
            --repo "$REPO" --destination "$QUARANTINE" \
            >>"$R/comparator-services/publisher-checkout-quarantine.log" 2>&1; then
      echo "NEUTRAL_PUBLISHER_SOURCE_DRIFT"; exit 3
    fi
    if [ -f "$QUARANTINE/manifest.json" ]; then
      echo "NEUTRAL_PUBLISHER_UNTRACKED_QUARANTINED $QUARANTINE/manifest.json"
    fi
    # Never execute recovery code from a modified source checkout. Only
    # the generated data allowlist may be dirty, and the journal must prove
    # those changes belong to an interrupted, previously clean transaction.
    if [ -n "$(git -C "$REPO" status --porcelain --untracked-files=all -- . \
      ':(exclude)site/bench/data/runs.json' \
      ':(exclude)site/bench/data/runs.json.gz' \
      ':(exclude)site/bench/data/assembler-evidence.json' \
      ':(exclude)site/bench/data/mapping-diagnostics.json' \
      ':(exclude)site/bench/data/live-fork-attestation.json' \
      ':(exclude)site/bench/data/resource-policy.json' \
      ':(exclude)site/bench/data/container-image-ids.json')" ]; then
      echo "NEUTRAL_PUBLISHER_SOURCE_DRIFT"; exit 3
    fi
    if [ "$REPO" != "$WEB" ] && [ -n "$(git -C "$REPO" status --porcelain)" ]; then
      echo "NEUTRAL_PUBLISHER_SOURCE_DRIFT"; exit 3
    fi
    transaction recover
    if [ -n "$(git -C "$WEB" status --porcelain)" ]; then
      echo "NEUTRAL_PUBLISHER_CHECKOUT_DRIFT"; exit 3
    fi
    if [ ! -f "$R/phase-synthetic464/run_manifest.json" ]; then
      echo "WAITING_FOR_SYNTHETIC_V6_SOURCE"; exit 0
    fi
    git -C "$WEB" fetch -q origin main
    git -C "$WEB" reset -q --hard origin/main
    # Restore only a missing exact local source dependency, before the costly
    # readback. A dirty or mismatched existing checkout still fails closed.
    PYTHONPATH="$REPO:$REPO/benchmarks" "$PY" -m \
      benchmarks.assembler_bench.pinned_checkout --repo "$WEB" --target "$Q" \
      --commit f06da0e6fb151f092c8f0b8d9d70615a0cd2d0e3
    PUBLISH_SITE="$IVANKA_BRANCH_STAGE_ROOT/site"
    PRIOR="$IVANKA_BRANCH_STAGE_ROOT/prior"
    PYTHONPATH="$REPO:$REPO/benchmarks" "$PY" -m benchmarks.assembler_bench.branch_data stage \
      --site "$WEB/site/bench" --stage "$PUBLISH_SITE" --prior "$PRIOR"

    # Optional new PX receipts are routed to the neutral evidence publisher,
    # never to the retired exploratory-candidates snapshot.
    if [ -n "${PX_RESULTS:-}" ]; then
      PYTHONPATH="$REPO:$REPO/benchmarks" "$PY" -m \
        benchmarks.assembler_bench.exploratory_publication \
        --site "$PUBLISH_SITE" \
        $(for spec in $PX_RESULTS; do printf '%s' "--results $spec "; done) \
        --publish-neutral
    fi

    # A fresh read-only actual-ID inventory each cycle: as soon as a new image
    # is verified in the pinned store, its receipt and local ID are available
    # to the neutral publisher. An unavailable inventory never blocks an
    # ordinary publication of already verified measurements.
    PX_IDENTITY_ARGS=""
    PX_IDENTITY_FLAG=""
    IDENTITY_INVENTORY="$R/comparator-services/px-identity-inventory.json"
    if [ -f "$PX_STORAGE_CONF" ] && [ -f "$PX_REGISTRY" ] &&
       [ -d "$PX_ROOT/receipts" ]; then
      if PYTHONPATH="$REPO:$REPO/benchmarks" "$PY" -m \
           benchmarks.assembler_bench.px_identity_inventory \
           --registry "$PX_REGISTRY" --storage-conf "$PX_STORAGE_CONF" \
           --receipts "$PX_ROOT/receipts" --output "$IDENTITY_INVENTORY"; then
        PX_IDENTITY_ARGS="--identity-preflight $IDENTITY_INVENTORY --identity-receipts $PX_ROOT/receipts"
        PX_IDENTITY_FLAG="--px-identity-inventory $IDENTITY_INVENTORY"
      else
        echo "PX_IDENTITY_INVENTORY_UNAVAILABLE $(date -u +%FT%TZ)"
      fi
    fi

    # Ingest newly immutable PX cohort case receipts (score, diagnostics,
    # failures, peak RAM) before republishing; read-only on PX state.
    if [ -f "$PX_ROOT/receipts/index.json" ]; then
      set --
      if [ -n "$AUTOMATIC_READ_METRICS_CACHE" ]; then
        set -- --automatic-read-metrics-cache "$AUTOMATIC_READ_METRICS_CACHE"
        if [ -n "$READ_METRICS_SIBLING_REGISTRY" ]; then
          set -- "$@" --read-metrics-sibling-registry "$READ_METRICS_SIBLING_REGISTRY" --read-metrics-sibling-sha256 "$READ_METRICS_SIBLING_SHA256"
        fi
      fi
      PYTHONPATH="$REPO:$REPO/benchmarks" "$PY" -m \
        benchmarks.assembler_bench.px_cohort_ingest "$@" \
        --site "$PUBLISH_SITE" --root "$PX_ROOT" \
        --real-data "$REAL_DATA" --registry "$PX_REGISTRY" \
        --handoff-dir "$PX_ROOT/handoff" $PX_IDENTITY_ARGS
    fi

    REMAP_ARGS=""
    if [ -n "$REMAP_PUBLICATION_REGISTRY" ]; then
      REMAP_ARGS="--remap-root $PX_ROOT --remap-registry $REMAP_PUBLICATION_REGISTRY"
    fi
    set --
    if [ -n "$VERIFIED_EXACT_REGISTRY" ]; then
      set -- --verified-exact-registry "$VERIFIED_EXACT_REGISTRY" --verified-exact-sha256 "$VERIFIED_EXACT_SHA256"
    fi
    if [ -n "$VERIFIED_EXTENDED_UNCOVERED_REGISTRY" ]; then
      # The initial registry is pinned by the coordinator. Later snapshots
      # are generated from the same source-attested reader, with verified
      # previous entries reused. The pointer advances only after a successful
      # complete publication; no archived registry is rewritten.
      if [ -n "${EXTENDED_UNCOVERED_REFRESH_DIR:-}" ]; then
        mkdir -p "$EXTENDED_UNCOVERED_REFRESH_DIR"
        pointer="$EXTENDED_UNCOVERED_REFRESH_DIR/latest"
        if [ -f "$pointer" ]; then
          read -r VERIFIED_EXTENDED_UNCOVERED_SHA256 VERIFIED_EXTENDED_UNCOVERED_REGISTRY < "$pointer"
          case "$VERIFIED_EXTENDED_UNCOVERED_REGISTRY" in
            "$EXTENDED_UNCOVERED_REFRESH_DIR"/registry-*.json) ;;
            *) echo "EXTENDED_UNCOVERED_POINTER_ESCAPED"; exit 3 ;;
          esac
        fi
        pending_registry="$EXTENDED_UNCOVERED_REFRESH_DIR/pending-$(date -u +%Y%m%dT%H%M%SZ)-$$.json"
        trap 'rm -f -- "$pending_registry" "$pending_registry.jsonl"' EXIT
        PYTHONPATH="$REPO:$REPO/benchmarks" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
          nice -n 15 "$PY" -m benchmarks.assembler_bench.uncovered_extended \
          --root "$PX_ROOT" --site "$PUBLISH_SITE" --real-data "$REAL_DATA" \
          --synthetic-data /workspace/ivanka-synthetic-abundance15-464-20261117 \
          --remap-registry "$REMAP_PUBLICATION_REGISTRY" \
          --projects "$R/ivanka/micall/projects.json" \
          --hxb2 "$REPO/benchmarks/expanded/references/K03455.1.fasta" \
          --prior "$VERIFIED_EXTENDED_UNCOVERED_REGISTRY" \
          --prior-sha256 "$VERIFIED_EXTENDED_UNCOVERED_SHA256" \
          --out "$pending_registry" --workers 3
        VERIFIED_EXTENDED_UNCOVERED_SHA256=$(sha256sum "$pending_registry" | cut -d' ' -f1)
        new_registry="$EXTENDED_UNCOVERED_REFRESH_DIR/registry-$VERIFIED_EXTENDED_UNCOVERED_SHA256.json"
        if [ -e "$new_registry" ]; then
          cmp "$pending_registry" "$new_registry"
          rm "$pending_registry"
        else
          mv "$pending_registry" "$new_registry"
        fi
        rm -f "$pending_registry.jsonl"
        VERIFIED_EXTENDED_UNCOVERED_REGISTRY="$new_registry"
      fi
      set -- "$@" --verified-extended-uncovered-registry "$VERIFIED_EXTENDED_UNCOVERED_REGISTRY" --verified-extended-uncovered-sha256 "$VERIFIED_EXTENDED_UNCOVERED_SHA256" --extended-uncovered-root "$PX_ROOT"
    fi
    if [ -n "$VERIFIED_UNCOVERED_REGISTRY" ]; then
      set -- "$@" --verified-uncovered-registry "$VERIFIED_UNCOVERED_REGISTRY" --verified-uncovered-sha256 "$VERIFIED_UNCOVERED_SHA256"
    fi
    if [ -n "$VERIFIED_WEIGHT_REGISTRY" ]; then
      set -- "$@" --verified-weight-registry "$VERIFIED_WEIGHT_REGISTRY" --verified-weight-sha256 "$VERIFIED_WEIGHT_SHA256"
    fi
    if [ -n "$VERIFIED_ARCHIVE_READ_METRICS_REGISTRY" ]; then
      set -- "$@" --verified-archive-read-metrics-registry "$VERIFIED_ARCHIVE_READ_METRICS_REGISTRY" --verified-archive-read-metrics-sha256 "$VERIFIED_ARCHIVE_READ_METRICS_SHA256"
      if [ -n "$ARCHIVE_READ_METRICS_UNCOVERED_REGISTRY" ]; then
        set -- "$@" --archive-read-metrics-uncovered-registry "$ARCHIVE_READ_METRICS_UNCOVERED_REGISTRY" --archive-read-metrics-uncovered-sha256 "$ARCHIVE_READ_METRICS_UNCOVERED_SHA256"
      fi
      if [ -n "$ARCHIVE_READ_METRICS_EXTENDED_REGISTRY" ]; then
        set -- "$@" --archive-read-metrics-extended-registry "$ARCHIVE_READ_METRICS_EXTENDED_REGISTRY" --archive-read-metrics-extended-sha256 "$ARCHIVE_READ_METRICS_EXTENDED_SHA256"
      fi
    fi
    if [ -n "$AUTOMATIC_READ_METRICS_CACHE" ]; then
      set -- "$@" --automatic-read-metrics-cache "$AUTOMATIC_READ_METRICS_CACHE"
      if [ -n "${EXTENDED_UNCOVERED_REFRESH_DIR:-}" ]; then
        set -- "$@" --automatic-read-metrics-registry-versions "$EXTENDED_UNCOVERED_REFRESH_DIR"
      fi
    fi
    if [ -n "${EXACT_LIKELIHOOD_CACHE:-}" ]; then
      set -- "$@" --exact-likelihood-cache "$EXACT_LIKELIHOOD_CACHE"
    fi
    if [ -n "${ABUNDANCE_LIKELIHOOD_CACHE:-}" ]; then
      set -- "$@" --abundance-likelihood-cache "$ABUNDANCE_LIKELIHOOD_CACHE"
    fi
    if [ -n "${KMER_SUPPORT_CACHE:-}" ]; then
      set -- "$@" --kmer-support-cache "$KMER_SUPPORT_CACHE"
    fi
    if [ -n "${CONTINUITY_SUPPORT_CACHE:-}" ]; then
      set -- "$@" --continuity-support-cache "$CONTINUITY_SUPPORT_CACHE"
    fi
    if [ -n "${PAIRED_CONSISTENCY_CACHE:-}" ]; then
      set -- "$@" --paired-consistency-cache "$PAIRED_CONSISTENCY_CACHE"
    fi
    PYTHONPATH="$REPO:$REPO/benchmarks" "$PY" -m \
      benchmarks.assembler_bench.current_publish "$@" \
      --site "$PUBLISH_SITE" \
      --synthetic "$R/phase-synthetic464" \
      --synthetic-data /workspace/ivanka-synthetic-abundance15-464-20261117 \
      --synthetic-runner "$SYN_SOURCE" $PX_IDENTITY_FLAG \
      --real "$R/phase-real198" --real-data /workspace/denovo-example-io-1 \
      --runner "$R/comparators-real-source" \
      --attestation "$R/minimal-images-attestation-v2.json" \
      --images "$R/minimal-images.json" \
      --physical-witness "$R/physical-input-pairs-witness.json" \
      --physical-attestation "$R/physical198-input-attestation.json" \
      --resources "$R/phase-resources" \
      --real-retries "$R/phase-real198-memory-retries" \
      --exact-real "$R/exact-sidecar-v6-20261120" \
      --exact-synthetic "$R/exact-sidecar-v6-20261120" \
      --with-activity --cohort-order real,synthetic --migrate $REMAP_ARGS

    # Source-attested resource evidence, scrubbed at the publication boundary.
    if [ "$(git -C "$Q" rev-parse HEAD)" = \
           f06da0e6fb151f092c8f0b8d9d70615a0cd2d0e3 ] &&
       [ -z "$(git -C "$Q" status --porcelain)" ]; then
      PYTHONPATH="$Q:$Q/benchmarks" "$PY" -m \
        benchmarks.resource_limits.report_cli --root "$R" \
        --output "$PUBLISH_SITE/data/resource-policy.json"
      PYTHONPATH="$REPO:$REPO/benchmarks" "$PY" -m \
        benchmarks.assembler_bench.resource_policy_neutral \
        --path "$PUBLISH_SITE/data/resource-policy.json"
    else
      echo "RESOURCE_POLICY_SOURCE_DRIFT"; exit 3
    fi

    # Founder-requested mixture score migration is a derived registry, not
    # a mutation of the execution receipts. Reuse exact bound previous values;
    # new/missing evidence never receives a legacy MAX fallback.
    if [ -n "$VERIFIED_UNCOVERED_REGISTRY" ] && [ -n "$VERIFIED_EXTENDED_UNCOVERED_REGISTRY" ]; then
      MIXTURE_REGISTRY=/workspace/ivanka-version-publication-registry
      if [ -d "$MIXTURE_REGISTRY" ]; then
        PYTHONPATH="$REPO:$REPO/benchmarks" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
          nice -n 15 "$PY" -m benchmarks.assembler_bench.mixture_publication \
          --site "$PUBLISH_SITE" --core "$VERIFIED_UNCOVERED_REGISTRY" \
          --core-pin "$VERIFIED_UNCOVERED_SHA256" \
          --extended "$VERIFIED_EXTENDED_UNCOVERED_REGISTRY" \
          --extended-pin "$VERIFIED_EXTENDED_UNCOVERED_SHA256" \
          --out "$MIXTURE_REGISTRY/mixture-base.json" --workers 3
        PYTHONPATH="$REPO:$REPO/benchmarks" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
          nice -n 15 "$PY" -m benchmarks.assembler_bench.raw_publication \
          --site "$PUBLISH_SITE" --core "$VERIFIED_UNCOVERED_REGISTRY" \
          --core-pin "$VERIFIED_UNCOVERED_SHA256" \
          --extended "$VERIFIED_EXTENDED_UNCOVERED_REGISTRY" \
          --extended-pin "$VERIFIED_EXTENDED_UNCOVERED_SHA256" \
          --out "$MIXTURE_REGISTRY/raw-base.json" --workers 3
      fi
    fi

    # Full public evidence and vocabulary validation precede the signed data-branch push.
    PYTHONPATH="$REPO:$REPO/benchmarks" "$PY" -m benchmarks.assembler_bench.branch_data publish \
      --site "$PUBLISH_SITE" --prior "$PRIOR" --transport-stage "$SNAPSHOT_TRANSPORT_STAGE"
    echo "NEUTRAL_DATA_BRANCH_VERIFIED $(date -u +%FT%TZ)"
    if [ -n "$AUTOMATIC_READ_METRICS_CACHE" ]; then
      PYTHONPATH="$REPO:$REPO/benchmarks" "$PY" -m benchmarks.assembler_bench.read_metrics_worker schedule \
        --site "$PUBLISH_SITE" --cache "$AUTOMATIC_READ_METRICS_CACHE"
    fi
    if [ -n "${new_registry:-}" ]; then
      printf '%s %s\n' "$VERIFIED_EXTENDED_UNCOVERED_SHA256" "$new_registry" > "$pointer.pending"
      mv "$pointer.pending" "$pointer"
      # The coordinator installs this explicit keep list only after all
      # historical registry readers support cold storage. This runs inside
      # the publisher lock, after the successful pointer advance.
      keep_file="$EXTENDED_UNCOVERED_REFRESH_DIR/cold-storage-keep"
      if [ -f "$keep_file" ]; then
        set -- --keep-file "$keep_file" --apply
        if [ -n "$READ_METRICS_SIBLING_SHA256" ]; then
          set -- "$@" --keep "$READ_METRICS_SIBLING_SHA256"
        fi
        if ! PYTHONPATH="$REPO:$REPO/benchmarks" "$PY" -m \
          benchmarks.assembler_bench.compact_registry_history \
          "$EXTENDED_UNCOVERED_REFRESH_DIR" "$@"; then
          echo "EXTENDED_REGISTRY_COMPACTION_DEFERRED $(date -u +%FT%TZ)"
        fi
      fi
    fi
  ) 9>"$R/comparator-services/neutral-publisher.lock" >>"$LOG" 2>&1
  rc=$?
  set -e
  if [ "$rc" -ne 0 ]; then
    echo "NEUTRAL_PUBLICATION_RETRY rc=$rc $(date -u +%FT%TZ)" >>"$LOG"
  fi
  exit "$rc"
done
