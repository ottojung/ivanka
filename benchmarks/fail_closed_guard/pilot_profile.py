"""Grant-bound pilot resource profile for the frozen-stitcher memory pilot.

Ordinary benchmark arms keep the policy in ``watchdog`` (4 GB sampled RSS,
2,400 s wall). This module defines the only reviewed exception: a profile
recorded durably in a pilot (or COPY-only) lease under an explicit
``PX-ADMIT-`` grant. A lease without a profile behaves exactly as before;
a lease with one is validated against absolute ceilings here and fails
closed on any malformed, unknown or over-ceiling field.

The derivation is the corrected rule validated against the measured
frozen-stitcher Stage-0 curve: a host-sampled peak is a lower bound, so it
may raise the conservative 8 GB hard default but never lower it, and the
wall budget is derived from the measured Stage-0 time plus a downstream
reserve instead of a fixed guess. The profile is evidence for one named
pilot only; it changes no roster, gate or ordinary resource profile.
"""
import hashlib
import json
import math
import re

SCHEMA = "ivanka.px-stitcher-pilot-profile.v1"

GB = 1_000_000_000
GIB = 1024 ** 3

# Absolute reviewed ceilings. A profile above either needs a new owner
# decision; it is never clamped silently into range.
HARD_CEILING_BYTES = 10 * GB
WALL_CEILING_SECONDS = 7200
# Stage-0 peaks above this request no pilot at all.
PEAK_RSS_LIMIT_BYTES = 8 * GB
ADDRESS_SPACE_FLOOR_BYTES = 12 * GIB
# The pilot wall also covers trimming, assembly and downstream MiCall after
# the stitcher, so the measured stitcher time gets a reserve on top of 1.1x.
DOWNSTREAM_RESERVE_SECONDS = 900

_GRANT = re.compile(r"^PX-ADMIT-[A-Za-z0-9][A-Za-z0-9._-]*$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")

_KEYS = frozenset({
    "schema", "grant_id", "hard_limit_bytes", "soft_limit_bytes",
    "address_space_bytes", "wall_seconds", "input_sha256",
    "peak_rss_bytes", "peak_vsz_bytes", "stage0_seconds",
})


def _int_field(raw, key):
    value = raw.get(key)
    if type(value) is not int:
        raise ValueError(f"pilot profile {key} must be an integer")
    return value


def validate_profile(raw):
    """Return a normalized profile dict, or raise ValueError (fail closed)."""
    if not isinstance(raw, dict):
        raise ValueError("pilot profile must be an object")  # noqa: TRY004
    unknown = set(raw) - _KEYS
    if unknown:
        raise ValueError(f"pilot profile has unknown fields: {sorted(unknown)}")
    if raw.get("schema") != SCHEMA:
        raise ValueError("pilot profile schema mismatch")
    grant = raw.get("grant_id")
    if not isinstance(grant, str) or not _GRANT.match(grant):
        raise ValueError("pilot profile grant_id must name a PX-ADMIT grant")
    hard = _int_field(raw, "hard_limit_bytes")
    soft = _int_field(raw, "soft_limit_bytes")
    address = _int_field(raw, "address_space_bytes")
    wall = _int_field(raw, "wall_seconds")
    if not 0 < soft < hard <= HARD_CEILING_BYTES:
        raise ValueError("pilot profile memory bounds outside reviewed ceilings")
    if address < ADDRESS_SPACE_FLOOR_BYTES:
        raise ValueError("pilot profile address-space bound below the floor")
    if not 0 < wall <= WALL_CEILING_SECONDS:
        raise ValueError("pilot profile wall outside reviewed ceiling")
    profile = {
        "schema": SCHEMA,
        "grant_id": grant,
        "hard_limit_bytes": hard,
        "soft_limit_bytes": soft,
        "address_space_bytes": address,
        "wall_seconds": wall,
    }
    digest = raw.get("input_sha256")
    if digest is not None:
        if not isinstance(digest, str) or not _SHA256.match(digest):
            raise ValueError("pilot profile input_sha256 must be a sha256 hex digest")
        profile["input_sha256"] = digest
    for key in ("peak_rss_bytes", "peak_vsz_bytes"):
        value = raw.get(key)
        if value is not None:
            if type(value) is not int or value < 0:
                raise ValueError(f"pilot profile {key} must be a non-negative integer")
            profile[key] = value
    seconds = raw.get("stage0_seconds")
    if seconds is not None:
        if (isinstance(seconds, bool) or not isinstance(seconds, (int, float))
                or not math.isfinite(seconds) or seconds < 0):
            raise ValueError("pilot profile stage0_seconds must be finite and non-negative")
        profile["stage0_seconds"] = seconds
    return profile


def profile_sha256(profile):
    """Canonical digest binding a lease and its watchdog evidence to one profile."""
    canonical = json.dumps(validate_profile(profile), sort_keys=True,
                           separators=(",", ":")).encode()
    return hashlib.sha256(canonical).hexdigest()


def _ceil_mul(value, numerator, denominator):
    return -(-int(value) * numerator // denominator)


def derive_profile(peak_rss, peak_vsz=None, stage0_seconds=None, *,
                   grant_id, input_sha256=None):
    """Derive the corrected pilot profile from an exact-input Stage-0 run.

    ``peak_rss`` is the sampled process-tree peak on the pilot's exact
    stitcher input and ``stage0_seconds`` its measured wall time. Both are
    required: without the measured time no defensible wall exists.
    """
    if type(peak_rss) is not int or peak_rss < 0:
        raise ValueError("peak_rss must be a non-negative integer")
    if peak_rss > PEAK_RSS_LIMIT_BYTES:
        raise ValueError("Stage-0 peak above 8 GB: no pilot may be requested")
    if peak_vsz is not None and (type(peak_vsz) is not int or peak_vsz < 0):
        raise ValueError("peak_vsz must be a non-negative integer or None")
    if (isinstance(stage0_seconds, bool) or not isinstance(stage0_seconds, (int, float))
            or not math.isfinite(stage0_seconds) or stage0_seconds <= 0):
        raise ValueError("corrected derivation needs the measured Stage-0 wall time")
    hard = min(HARD_CEILING_BYTES, max(8 * GB, _ceil_mul(peak_rss, 5, 4)))
    wall = max(3600, _ceil_mul(int(stage0_seconds), 11, 10) + DOWNSTREAM_RESERVE_SECONDS)
    if wall > WALL_CEILING_SECONDS:
        raise ValueError("derived pilot wall above the reviewed ceiling")
    address = max(ADDRESS_SPACE_FLOOR_BYTES,
                  _ceil_mul(peak_vsz, 6, 5) if peak_vsz else 0)
    raw = {
        "schema": SCHEMA,
        "grant_id": grant_id,
        "hard_limit_bytes": hard,
        "soft_limit_bytes": hard * 9 // 10,
        "address_space_bytes": address,
        "wall_seconds": wall,
        "peak_rss_bytes": peak_rss,
        "peak_vsz_bytes": peak_vsz,
        "stage0_seconds": stage0_seconds,
    }
    if input_sha256 is not None:
        raw["input_sha256"] = input_sha256
    return validate_profile(raw)


def profile_for_events(events, ident):
    """Validated profile recorded anywhere in this lease's journal, or None.

    The last event carrying the field wins, so a bind/release event appended
    after acquisition cannot silently drop the grant-bound profile. A
    malformed recorded profile raises ValueError; callers fail closed.
    """
    raw = None
    for event in events:
        if event.get("lease") == str(ident) and event.get("pilot_profile") is not None:
            raw = event.get("pilot_profile")
    return None if raw is None else validate_profile(raw)


def effective_limits(rss_limit, wall_seconds, profile, *,
                     ordinary_rss, ordinary_wall):
    """Effective (rss, wall) for one lease under the ordinary ceilings.

    Without a durable pilot profile this is exactly the historical clamp.
    With one, the validated grant-bound profile is authoritative: the
    watchdog's sampled-RSS guard is the profile soft limit (the hard limit
    is the caller's cgroup ceiling) and the wall is the profile wall, so
    ordinary caller defaults can neither shrink nor extend a pilot.
    """
    if type(rss_limit) is not int or type(wall_seconds) is not int \
            or rss_limit <= 0 or wall_seconds <= 0:
        raise ValueError("resource limits must be positive integers")
    if profile is None:
        return min(rss_limit, ordinary_rss), min(wall_seconds, ordinary_wall)
    validated = validate_profile(profile)
    return validated["soft_limit_bytes"], validated["wall_seconds"]
