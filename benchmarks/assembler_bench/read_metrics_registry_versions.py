"""Resolve immutable verified sibling registry versions for metric readback.

The alignment publisher maintains a content-addressed history and advances
its latest pointer only after successful signed publication. Never change
the pins of an existing proof merely because that pointer has advanced.
"""
from copy import copy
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
        if path.resolve() != path or not path.is_file():
            raise ValueError("verified registry version unavailable")
        return path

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
        if self.path(pin) != Path(path):
            raise ValueError("verified registry pointer differs from digest")
        return pin

    def sibling(self, pin):
        if pin not in self.siblings:
            # Bound memory even when old proofs span many snapshots.
            if len(self.siblings) >= 2:
                self.siblings.pop(next(iter(self.siblings)))
            self.siblings[pin] = SiblingRegistry(self.path(pin), pin)
        result = self.siblings[pin]
        result.check()
        return result

    def archive(self, original, pin):
        if pin == original.extended_sha:
            return original
        sibling = self.sibling(pin)
        archive = copy(original)
        archive.extended_path = sibling.path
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
