"""Check research docs for required patterns and structure.

Verifies that all required research documents exist and have the
expected format and content.
"""

import sys
import os


def check_doc_exists(path, doc_name):
    if not os.path.exists(path):
        print(f"FAIL: {doc_name} not found at {path}")
        return False
    return True


def main():
    errors = 0

    # Required documents and checks
    checks = [
        # (path, pattern, doc_name)
        ("docs/research/joint-input-linear-goal-506.md",
         "epsilon=1/20",
         "joint-input-linear-goal-506.md has epsilon=1/20 scope lock"),
        ("docs/research/m2-gap-map-506.md",
         "O2",
         "m2-gap-map-506.md has O2 entry"),
        ("docs/research/m2-gap-map-506.md",
         "OPEN",
         "m2-gap-map-506.md O2 entry labeled OPEN"),
        ("docs/research/x10-o2-next-506.md",
         "AUDIT-STATUS",
         "x10-o2-next-506.md has AUDIT-STATUS"),
        ("docs/research/verify_506_x10_o2_next_audit.py",
         "exact Fractions",
         "verifier has exact Fractions in docstring"),
        ("docs/research/verify_506_x10_o2_next_audit.py",
         "ln brackets",
         "verifier has certified ln brackets"),
        ("docs/research/verify_506_x10_o2_next_audit.py",
         "fatal blocks",
         "verifier has fatal blocks"),
        ("docs/research/verify_506_x10_o2_next_audit.py",
         "pinned count",
         "verifier has pinned count"),
        ("docs/research/verify_506_x10_o2_next_audit.py",
         "semantic mutations",
         "verifier has semantic mutations"),
        ("docs/research/x10-o2-next-506-review.md",
         "R-O2NX",
         "review has repair labels R-O2NX-n"),
        ("docs/research/x10-o2-next-506-review.md",
         "AUDIT-STATUS",
         "review has AUDIT-STATUS quote"),
        ("docs/research/x10-o2-next-506-review.md",
         "Overall for merge into",
         "review ends with merge statement"),
    ]

    for path, pattern, doc_name in checks:
        if not os.path.exists(path):
            print(f"FAIL: {doc_name} path does not exist: {path}")
            errors += 1
            continue
        with open(path, "r") as f:
            content = f.read()
        if pattern not in content:
            print(f"FAIL: {doc_name} missing pattern: {pattern}")
            errors += 1

    # Summary
    if errors == 0:
        print("ALL CHECKS PASS")
        return 0
    else:
        print(f"{errors} CHECKS FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(main())