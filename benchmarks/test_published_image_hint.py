import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from benchmarks.assembler_bench import version_publication as v


class PublishedImageHintTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.registry = Path(self.tmp.name) / "registry"
        (self.registry / "ready").mkdir(parents=True)
        env = mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(Path(self.tmp.name) / "cache")})
        env.start()
        self.addCleanup(env.stop)

    def ready(self, name, values):
        (self.registry / "ready" / (name * 64 + ".json")).write_text(json.dumps(values))

    def test_readback_is_read_first_and_the_answer_comes_from_it(self):
        image = "b" * 64
        for name in "0123456789":
            self.ready(name, [{"tool": "megahit", "container_image_id": image}])
        self.ready("e", [{"tool": "ivanka", "container_image_id": image}])
        self.assertTrue(v._ivanka_image_published(self.registry, image))
        self.assertFalse(v._ivanka_image_published(self.registry, "c" * 64))
        reads = []
        real = v._holds_ivanka_image
        with mock.patch.object(v, "_holds_ivanka_image",
                               side_effect=lambda p, i: reads.append(p.name) or real(p, i)):
            self.assertTrue(v._ivanka_image_published(self.registry, image))
        self.assertEqual(reads, ["e" * 64 + ".json"])
        # A remembered readback that no longer holds the image is not trusted.
        self.ready("e", [{"tool": "ivanka", "container_image_id": "d" * 64}])
        self.assertFalse(v._ivanka_image_published(self.registry, image))
        self.ready("f", [{"tool": "ivanka", "container_image_id": image}])
        self.assertTrue(v._ivanka_image_published(self.registry, image))

    def test_a_broken_cache_costs_one_scan(self):
        self.ready("a", [{"tool": "ivanka", "container_image_id": "b" * 64}])
        cache = v._image_hints_path()
        cache.parent.mkdir(parents=True)
        cache.write_text("[not a cache")
        self.assertTrue(v._ivanka_image_published(self.registry, "b" * 64))
        self.assertFalse(v._ivanka_image_published(self.registry, "../x"))


if __name__ == "__main__":
    unittest.main()
