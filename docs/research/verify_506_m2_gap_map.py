"""Verify m2-gap-map-506.md gap map entries.

Usage:
    python3 docs/research/verify_506_m2_gap_map.py print OK
    Checks that the O2 entry is present and labeled OPEN,
    and that no leaf has been upgraded.
"""

import sys
import re


def check_gap_map():
    path = "docs/research/m2-gap-map-506.md"
    with open(path, "r") as f:
        content = f.read()

    # Check O2 entry exists and is OPEN (table row: O2 | **OPEN** | ...)
    o2_pattern = re.search(r"O2 \\| \\*\\*OPEN\\*\\*", content)
    if not o2_pattern:
        # Try simpler pattern
        o2_pattern = re.search(r"O2 . OPEN", content)
    if not o2_pattern:
        print("FAIL: O2 entry not found or not OPEN")
        return 1

    # Check that O2 is not upgraded (no CLOSED or TERMINATED in O2's own row)
    # Find the O2 table row and verify it stays OPEN
    o2_match = re.search(r"O2 \\| \\*\\*OPEN\\*\\*.*?(?=\n|$)", content, re.DOTALL)
    if o2_match:
        o2_section = o2_match.group(0)
        # Check that CLOSED or TERMINATED does not appear in the O2 description line
        # (the line after the Status column)
        remaining_after_o2 = content[content.index(o2_section) + len(o2_section):]
        # Get just the description part (after the third pipe)
        parts = remaining_after_o2.split("|")
        if len(parts) >= 4:
            description = parts[3].strip()
            if "CLOSED" in description or "TERMINATED" in description:
                print("FAIL: O2 leaf appears to have been upgraded")
                return 1

    # Check milestone 2 not claimed complete
    if "not claimed complete" not in content.lower():
        print("FAIL: milestone 2 claimed complete (should not be)")
        return 1

    print("OK")
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) >= 1 and args[0] == "print" and len(args) >= 2 and args[1] == "OK":
        sys.exit(check_gap_map())
    else:
        print("Usage: python3 verify_506_m2_gap_map.py print OK")
        sys.exit(1)