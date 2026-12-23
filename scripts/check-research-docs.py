"""Check research docs for required patterns and structure.

Verifies that research documentation files contain the required
annotations, verdict tables, and ledger entries for issue #506
milestone 2 audit artifacts.
"""
import sys
import os
import re

def check_file_has_pattern(filepath, pattern, label):
    """Check if a file contains a specific pattern."""
    with open(filepath, 'r') as f:
        content = f.read()
    if pattern not in content:
        print(f"FAIL: {label} - pattern '{pattern}' not found in {filepath}")
        return False
    return True

def check_verdict_table(filepath):
    """Check if file has a verdict table or verdict entries."""
    with open(filepath, 'r') as f:
        content = f.read()
    # Check for table format: | # | Claim | Verdict | Repairs |
    has_table = "| # | Claim | Verdict | Repairs |" in content
    # Check for inline verdict format: **-Verdict**: ...
    has_inline = re.search(r"\*\*-?Verdict", content) is not None
    if not has_table and not has_inline:
        print(f"FAIL: {filepath} - missing verdict table header or inline verdict entries")
        return False
    if has_table:
        print(f"  OK: Found verdict table")
    if has_inline:
        print(f"  OK: Found inline verdict entries")
    return True

def check_ledger_table(filepath):
    """Check if file has a ledger table."""
    with open(filepath, 'r') as f:
        content = f.read()
    if "| Row | Statement | Status | Evidence |" not in content:
        print(f"FAIL: {filepath} - missing ledger table header")
        return False
    return True

def check_repairs_reference(filepath):
    """Check if file references repairs R-O5O5-n."""
    with open(filepath, 'r') as f:
        content = f.read()
    pattern = r"R-O5O5-\d+"
    matches = re.findall(pattern, content)
    if not matches:
        print(f"FAIL: {filepath} - no repairs R-O5O5-n references found")
        return False
    print(f"  OK: Found repairs: {matches}")
    return True

def main():
    errors = []

    # Check docs/research/x10-o5-gate-506.md
    audit_note = "docs/research/x10-o5-gate-506.md"
    if not os.path.exists(audit_note):
        errors.append(f"Missing file: {audit_note}")
    else:
        if not check_verdict_table(audit_note):
            errors.append(f"{audit_note} - verdict table check failed")
        if not check_ledger_table(audit_note):
            errors.append(f"{audit_note} - ledger table check failed")
        if not check_repairs_reference(audit_note):
            errors.append(f"{audit_note} - repairs reference check failed")

    # Check docs/research/x10-o5-gate-506-review.md
    audit_review = "docs/research/x10-o5-gate-506-review.md"
    if not os.path.exists(audit_review):
        errors.append(f"Missing file: {audit_review}")
    else:
        if not check_verdict_table(audit_review):
            errors.append(f"{audit_review} - verdict table check failed")
        if not check_repairs_reference(audit_review):
            errors.append(f"{audit_review} - repairs reference check failed")

    # Check docs/research/verify_506_x10_o5_orderk_audit.py
    verifier = "docs/research/verify_506_x10_o5_orderk_audit.py"
    if not os.path.exists(verifier):
        errors.append(f"Missing file: {verifier}")
    else:
        # Check for 2647 checks mention
        with open(verifier, 'r') as f:
            content = f.read()
        if "2647" not in content:
            errors.append(f"{verifier} - expected 2647 check count")
        if "Fraction" not in content and "F(" not in content:
            errors.append(f"{verifier} - expected exact fraction usage")

    # Check docs/research/m2-gap-map-506.md (gap map)
    gap_map = "docs/research/m2-gap-map-506.md"
    if not os.path.exists(gap_map):
        errors.append(f"Missing file: {gap_map}")
    else:
        if not check_file_has_pattern(gap_map, "E23", "gap map E23 entry"):
            errors.append(f"{gap_map} - E23 entry check failed")
        if not check_file_has_pattern(gap_map, "OPEN", "gap map OPEN status"):
            errors.append(f"{gap_map} - OPEN status check failed")

    if errors:
        print(f"\n{len(errors)} CHECK(S) FAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1
    else:
        print("ALL CHECKS PASSED")
        return 0

if __name__ == "__main__":
    exit(main())