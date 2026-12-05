"""Restore an absent read-only source dependency, never overwrite drift."""
import argparse
from pathlib import Path
import re
import subprocess


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def ensure(repo, target, commit):
    repo, target = Path(repo), Path(target)
    if (not re.fullmatch("[0-9a-f]{40}", commit) or not repo.is_absolute()
            or repo.resolve() != repo or not repo.is_dir()
            or not target.is_absolute() or target.resolve() != target
            or not target.parent.is_dir() or repo == target):
        raise ValueError("invalid pinned dependency identity")
    if not target.exists():
        # Never fetch a moving ref or repair an existing wrong checkout.
        if git(repo, "rev-parse", commit+"^{commit}") != commit:
            raise ValueError("pinned dependency commit unavailable")
        subprocess.run(["git", "-C", str(repo), "worktree", "add", "--detach",
                        str(target), commit], check=True)
        restored = True
    else:
        restored = False
    if (not target.is_dir() or target.is_symlink()
            or Path(git(target, "rev-parse", "--show-toplevel")).resolve() != target
            or git(target, "rev-parse", "HEAD") != commit
            or git(target, "status", "--porcelain", "--untracked-files=all")):
        raise ValueError("pinned dependency source drift")
    return restored


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", required=True, type=Path)
    p.add_argument("--target", required=True, type=Path)
    p.add_argument("--commit", required=True)
    a = p.parse_args()
    restored = ensure(a.repo, a.target, a.commit)
    print("PINNED_DEPENDENCY_RESTORED" if restored else "PINNED_DEPENDENCY_VERIFIED",
          a.commit, flush=True)


if __name__ == "__main__":
    main()
