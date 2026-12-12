#!/usr/bin/env python3
"""Compare a source archive with a Git tree, entry by entry.

The archive must contain one top-level directory whose contents are the
tree at the given commit. Every regular file and symlink is hashed as a Git
blob and matched against ``git ls-tree -r``; directories are ignored.

Usage:
  verify_spades_archive.py ARCHIVE GIT_REPO COMMIT
"""

import hashlib
import subprocess
import sys
import tarfile


def git_tree(repo, commit):
    raw = subprocess.check_output(
        ["git", "-C", repo, "ls-tree", "-r", "-z", commit]
    )
    tree = {}
    for record in raw.split(b"\0"):
        if not record:
            continue
        meta, path = record.split(b"\t", 1)
        _mode, _type, obj = meta.split(b" ")
        tree[path.decode()] = obj.decode()
    return tree


def blob_sha1(data):
    digest = hashlib.sha1()
    digest.update(b"blob %d\0" % len(data))
    digest.update(data)
    return digest.hexdigest()


def archive_entries(archive):
    entries = {}
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar:
            if member.isdir():
                continue
            if member.issym():
                entries[member.name] = member.linkname.encode()
            elif member.isfile():
                entries[member.name] = tar.extractfile(member).read()
            else:
                raise SystemExit(f"unsupported archive member: {member.name}")
    return entries


def main(argv):
    if len(argv) != 4:
        raise SystemExit(__doc__)
    archive, repo, commit = argv[1:]
    tree = git_tree(repo, commit)
    entries = archive_entries(archive)
    prefixes = {name.split("/", 1)[0] for name in entries}
    if len(prefixes) != 1:
        raise SystemExit(f"expected one top-level directory, got {prefixes}")
    prefix = prefixes.pop() + "/"
    mismatched, extra, seen = [], [], set()
    for name, data in entries.items():
        if not name.startswith(prefix):
            raise SystemExit(f"member outside {prefix}: {name}")
        path = name[len(prefix):]
        seen.add(path)
        if path not in tree:
            extra.append(path)
        elif blob_sha1(data) != tree[path]:
            mismatched.append(path)
    missing = sorted(set(tree) - seen)
    print(f"tree entries: {len(tree)}")
    print(f"archive entries: {len(entries)}")
    print(f"mismatched: {len(mismatched)}")
    print(f"extra in archive: {len(extra)}")
    print(f"missing from archive: {len(missing)}")
    for path in (mismatched + extra + missing)[:20]:
        print(f"  {path}")
    return 1 if mismatched or extra or missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
