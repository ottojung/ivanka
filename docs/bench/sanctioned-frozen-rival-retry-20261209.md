# Sanctioned frozen-rival grant retry

A preregistered frozen original-rival calibration grant is single-issuance.
Any historical grant for the same named case and rival blocks another one,
even after expiry or under a different plan, owner or evidence directory.
This is the conservative default in `scripts/core_parallel_campaign.py`
(`require_new_frozen_rival`), and it does not infer that a grant spawned.

One retry can become issuable only from an explicit operator authorization
verified by `benchmarks/expanded/p1_sanctioned_retry.py`. The authorization
is a JSON record pinned by SHA-256 on the command line:

```
--sanctioned-retry-authorization PATH
--sanctioned-retry-authorization-sha256 SHA256
```

It is accepted only with one armed, registered frozen original-rival
calibration case (`--armed --register-calibration-version`). It never mints
a grant by itself: the ordinary slot lock and grant creation still run, and
the retry is the second and last issuance for that case/rival.

## Record

Schema `ivanka.p1.sanctioned-retry-authorization.v1`, canonical self-digest
`authorization_sha256` over every other field:

```json
{
  "schema": "ivanka.p1.sanctioned-retry-authorization.v1",
  "prior_grant_id": "<grant filename stem>",
  "prior_grant_sha256": "<digest of the prior grant record bytes>",
  "case": "<exact case id>",
  "rival": {"tool": "<original rival>", "attestation_sha256": "<64 hex>"},
  "prior_evidence_root": "<absolute prior result root>",
  "prior_attempt_sha256": {
    "results_jsonl": "<64 hex>",
    "prepared_manifest": "<64 hex>",
    "case": "<64 hex>"
  },
  "scratch_teardown": {"method": "verified_prelaunch_no_spawn",
                       "reason": "<guard reason>_prelaunch",
                       "case_sha256": "<64 hex>",
                       "evidence_root": "<absolute prior result root>"},
  "expires_utc": 0,
  "authorized_by": "<explicit operator identity>",
  "reason": "<why this one retry is sanctioned>",
  "authorization_sha256": "<self digest>"
}
```

`scratch_teardown` has exactly two accepted shapes:

- `exact_cid_absence` adds `cid` and `proof`. The proof must equal the
  attempt's recorded `guard.teardown`, pass
  `fail_closed_guard.teardown.valid_proof`, and the exact CID must be proven
  absent again by an authoritative inspect at issuance.
- `verified_prelaunch_no_spawn` is for an attempt that never created a
  container. The attempt must carry an empty command and no CID, lease or
  teardown, and the ordinary pre-launch refusal verifier must re-prove the
  exact case inputs and no-spawn evidence. No CID can be invented for an
  attempt that had none.

## Fail-closed checks

The verifier re-derives everything instead of trusting the record: the pin
and self-digest; a future expiry and named author; exactly one matching prior
grant and its identity/record digest; the exact case, rival, plan, image,
source commit and prior evidence root; a fresh (different) retry evidence
root; one unsealed attempt with no terminal summary or sealed receipt; the
three attempt byte digests; a failed measurement-free guard interruption; and
the teardown shape above. A second matching grant means the retry was already
taken and refuses. A terminal or successful prior attempt, the never-reissue
megahit `hcv_hiv_30pct-s009-bg180` grant `ac64486b`, an expired or tampered
record, and any wrong binding all refuse.

## Actual failed attempt

`megahit hcv_hiv_15pct-s014-bg180` on 2026-12-09 ended `controller_unsealed`
after `watchdog_failed`, with no terminal summary. Its prior grant is
`3393eb892b99ed92536fa5fefa91dbadabbdbc85c3086779a8b89a7d3107321a`
(record digest `b4ade97f86cefaac69d5c4b2cba81aa6b75e6bb01c2926a7d4e0dafa60e8b4ed`),
and its result root is
`/tmp/opencode/gI3yQnkdmNDCdAKpZvGAS5-teno-jsh-20261209/runs/armed-megahit-hcv_hiv_15pct-s014-bg180/hcv_hiv_15pct-s014-bg180/result`.
No container, lease or teardown was recorded; the verified prelaunch no-spawn
receipt has case digest
`0f522a1884b0aa89e3cad2c8cbb53d78291cfe7a04b8af0e29fe1a6e9ee6c411`.
No authorization record exists, so the retry is currently not issuable.
The owner must issue the record above with these exact prior values, a
future expiry, and its SHA-256 passed to the launcher; retrying the arm is a
separate front after review and integration.
