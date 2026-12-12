"""Resolve immutable verified sibling registry versions for metric readback.

The alignment publisher maintains a content-addressed history and advances
its latest pointer only after successful signed publication. Never change
the pins of an existing proof merely because that pointer has advanced.
"""
from copy import copy
import gzip
import hashlib
import tempfile
from pathlib import Path
import re

from .read_metrics_sidecar import SiblingRegistry

SHA = re.compile(r"[0-9a-f]{64}")


class Versions:
    def __init__(self, directory):
        self.directory = Path(directory).absolute()
        if self.directory.resolve() != self.directory or not self.directory.is_dir():
            raise ValueError("invalid verified registry history directory")
        self.siblings = {}

    def path(self, pin):
        if not isinstance(pin, str) or not SHA.fullmatch(pin):
            raise ValueError("invalid verified registry version digest")
        path = self.directory / ("registry-" + pin + ".json")
        if path.is_symlink():
            raise ValueError("unsafe verified registry version")
        if path.is_file():
            return path
        archived = path.with_suffix(".json.gz")
        if archived.resolve() != archived or not archived.is_file():
            raise ValueError("verified registry version unavailable")
        return archived

    def latest(self):
        pointer = self.directory / "latest"
        if not pointer.exists():
            return None
        if pointer.resolve() != pointer or not pointer.is_file():
            raise ValueError("unsafe verified registry pointer")
        fields = pointer.read_text().split()
        if len(fields) != 2:
            raise ValueError("invalid verified registry pointer")
        pin, path = fields
        if self.path(pin) != Path(path) or not path.endswith(".json"):
            raise ValueError("verified registry pointer differs from digest")
        return pin

    def sibling(self, pin):
        if pin not in self.siblings:
            # Bound memory even when old proofs span many snapshots.
            if len(self.siblings) >= 2:
                self.siblings.pop(next(iter(self.siblings)))
            source = self.path(pin)
            if source.suffix == ".gz":
                # Keep the original validation and provenance implementation
                # unchanged. Only the byte-identical temporary readback is
                # exposed to SiblingRegistry and CoreArchive.
                temporary = tempfile.TemporaryDirectory(prefix="ivanka-registry-")
                try:
                    raw = gzip.decompress(source.read_bytes())
                    if hashlib.sha256(raw).hexdigest() != pin:
                        raise ValueError("compressed registry digest differs")
                    restored = Path(temporary.name) / ("registry-" + pin + ".json")
                    restored.write_bytes(raw)
                    sibling = SiblingRegistry(restored, pin)
                    sibling._temporary_registry = temporary
                except BaseException:
                    temporary.cleanup()
                    raise
            else:
                sibling = SiblingRegistry(source, pin)
            self.siblings[pin] = sibling
        result = self.siblings[pin]
        result.check()
        return result

    def archive(self, original, pin):
        if pin == original.extended_sha:
            return original
        sibling = self.sibling(pin)
        archive = copy(original)
        archive.extended_path = sibling.path
        # A shallow archive copy can outlive eviction from the two-version
        # cache. Retain the owner of its temporary readback until it dies.
        archive._registry_version_owner = sibling
        archive.extended_sha = pin
        archive.extended = sibling.entries
        pins = archive._global_pins()
        expected = {**original.global_pins, "extended_registry": pin}
        if pins != expected:
            raise ValueError("archive version differs outside extended registry")
        archive.global_pins = pins
        return archive

    def check(self):
        for sibling in self.siblings.values():
            sibling.check()
