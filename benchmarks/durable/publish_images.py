"""Publish exact benchmark images from a podman store to GitHub Packages.

Usage: python3 -m benchmarks.durable.publish_images STORE IMAGE_ID... [--missing-files DIR]

GitHub Packages takes a push from the repository's own workflow token, so no
personal token is needed: this writes an exact docker-archive of the images
(benchmarks/durable/image_archive.py), pushes it in parts on a temporary
``images-upload-*`` branch, waits until every tag is public with the same
image ID (see benchmarks/durable/images.py), and deletes the branch.
"""
import argparse
import hashlib
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from benchmarks.durable import images

REMOTE = "git@github.com:ottojung/ivanka.git"
WORKFLOW = Path(__file__).resolve().parents[2] / ".github/workflows/publish-benchmark-images.yml"
PART = 95 * 1024 * 1024
WAIT_SECONDS = 3600


def upload_tree(root, archive, ids):
    """Lay out the branch the workflow reads: parts, checksums, tags."""
    root = Path(root)
    (root / ".github/workflows").mkdir(parents=True)
    (root / ".github/workflows" / WORKFLOW.name).write_bytes(WORKFLOW.read_bytes())
    folder = root / "images"
    folder.mkdir()
    whole, sums = hashlib.sha256(), []
    with open(archive, "rb") as stream:
        for index in range(1000):
            data = stream.read(PART)
            if not data:
                break
            whole.update(data)
            name = "part-%03d" % index
            (folder / name).write_bytes(data)
            sums.append("%s  %s\n" % (hashlib.sha256(data).hexdigest(), name))
    (folder / "SHA256SUMS").write_text("".join(sums))
    (folder / "archive.sha256").write_text(whole.hexdigest() + "\n")
    (folder / "images.tsv").write_text("".join("%s %s\n" % (images.tag(i), i) for i in ids))


def git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True)


def publish(store, ids, *, missing=None, remote=REMOTE, wait=WAIT_SECONDS, scratch=None):
    todo = [image for image in ids if not images.published(image)]
    if not todo:
        return []
    with tempfile.TemporaryDirectory(prefix="ivanka-images-", dir=scratch) as tmp:
        archive = Path(tmp) / "images.tar.gz"
        # The store's layer files belong to the user's sub-uids: read them in
        # podman's user namespace; the push below runs as the user (ssh).
        repo = Path(__file__).resolve().parents[2]
        subprocess.run(["podman", "unshare", "env", "PYTHONPATH=%s" % repo, sys.executable, "-m",
                        "benchmarks.durable.image_archive", str(store), str(archive), *todo]
                       + (["--missing-files", str(missing)] if missing else []), check=True)
        root = Path(tmp) / "branch"
        upload_tree(root, archive, todo)
        archive.unlink()
        branch = "images-upload-%s" % time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        git(root, "init", "-q")
        git(root, "checkout", "-q", "--orphan", branch)
        git(root, "add", "-A")
        git(root, "-c", "user.name=Ivanka benchmark images",
            "-c", "user.email=ivanka-bench-publisher@marceline-dev",
            "commit", "-q", "-m", "Temporary: benchmark images for GitHub Packages")
        git(root, "push", "-q", remote, "%s:refs/heads/%s" % (branch, branch))
        try:
            deadline = time.time() + wait
            while not all(images.published(image) for image in todo):
                if time.time() > deadline:
                    raise SystemExit("images not public on GitHub Packages after %d s" % wait)
                time.sleep(30)
        finally:
            git(root, "push", "-q", remote, "--delete", branch)
    return todo


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("store")
    p.add_argument("images", nargs="+")
    p.add_argument("--missing-files", default=None)
    p.add_argument("--scratch", default=None)
    a = p.parse_args(argv)
    done = publish(a.store, a.images, missing=a.missing_files, scratch=a.scratch)
    for image in a.images:
        print("PUBLISHED" if image in done else "ALREADY_PUBLISHED", images.reference(image), image)


if __name__ == "__main__":
    sys.exit(main())
