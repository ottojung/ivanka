"""Verify the m2-gap-map-506.md gap map entry E23 for O5.

Checks that the gap map entry E23 has the correct status (OPEN)
and that the O5 obligation is not claimed complete at milestone 2.
"""
import sys
import os


def main():
    gap_map_path = "docs/research/m2-gap-map-506.md"

    if not os.path.exists(gap_map_path):
        print(f"FAIL: Missing file {gap_map_path}")
        return 1

    with open(gap_map_path, 'r') as f:
        content = f.read()

    # Check for E23 entry
    has_e23 = "E23" in content
    # Check for OPEN status
    has_open = "OPEN" in content

    # Check O5 entry specifically
    o5_status = False
    if "O5" in content:
        # Look for O5 with OPEN status
        lines = content.split('\n')
        for line in lines:
            if "O5" in line and "OPEN" in line:
                o5_status = True
                break

    # Check milestone 2 not claimed complete
    not_claimed = "milestone 2 not claimed complete" in content.lower() or "not claimed complete" in content

    if has_e23 and has_open and o5_status and not_claimed:
        print("OK: Gap map entry E23 verified - OPEN status, O5 obligation, milestone 2 not claimed complete")
        return 0
    else:
        issues = []
        if not has_e23:
            issues.append("missing E23 entry")
        if not has_open:
            issues.append("missing OPEN status")
        if not o5_status:
            issues.append("O5 not found with OPEN status")
        if not not_claimed:
            issues.append("milestone 2 claimed complete (should not be)")
        print(f"FAIL: {', '.join(issues)}")
        return 1


if __name__ == "__main__":
    exit(main())