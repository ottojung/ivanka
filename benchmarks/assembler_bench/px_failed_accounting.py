"""Display resource use of terminal failed attempts, never comparable results."""
import hashlib
import json
import math
import re

from benchmarks.kernel_accounting.public import values
from .metric_catalog_kernel import catalog

KEY = "failed_attempt_kernel"
SCHEMA = "ivanka.px.failed-attempt-kernel.v1"


def observation(receipt):
    """Extract validated numerics from the immutable, index-bound receipt."""
    record = receipt.get("kernel_accounting")
    if receipt.get("outcome") != "failure" or not isinstance(record, dict):
        return None
    measured = values(record)
    if not measured:
        return None
    raw = json.dumps(record, sort_keys=True, separators=(",", ":"),
                     allow_nan=False).encode()
    result = {"schema": SCHEMA, "accounting_sha256": hashlib.sha256(raw).hexdigest(),
              "values": measured}
    validate(result, "failure")
    return result


def validate(record, outcome):
    if (outcome != "failure" or not isinstance(record, dict)
            or set(record) != {"schema", "accounting_sha256", "values"}
            or record["schema"] != SCHEMA
            or not re.fullmatch("[0-9a-f]{64}", record["accounting_sha256"])
            or not isinstance(record["values"], dict) or not record["values"]
            or set(record["values"]) - set(catalog())
            or any(type(v) not in (int, float) or not math.isfinite(v) or v < 0
                   for v in record["values"].values())):
        raise ValueError("invalid failed-attempt kernel observation")


def extend(existing, candidate):
    """Only attach the new field; an existing public observation is immutable."""
    if KEY not in candidate:
        return False
    validate(candidate[KEY], candidate.get("outcome"))
    if existing.get("attempt") != candidate.get("attempt"):
        # A later attempt of an already published arm (an intent 025 reissue
        # that ended in another harness fault) is not this case's evidence.
        # Ingest never lets an unauthorized extra attempt rewrite a published
        # case, with or without a kernel observation; the receipt stays in PX.
        return False
    if KEY in existing:
        if existing[KEY] != candidate[KEY]:
            raise ValueError("failed-attempt kernel observation changed")
        return False
    if existing != {k: v for k, v in candidate.items() if k != KEY}:
        raise ValueError("failed-attempt evidence differs from published case")
    existing[KEY] = candidate[KEY]
    return True
