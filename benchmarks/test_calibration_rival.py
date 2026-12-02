import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.expanded import calibration_rival as cr
from benchmarks.reconstruction_regret import ROSTER


class CalibrationRivalTests(unittest.TestCase):
    def test_pinned_roster_and_image_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tool, commit, image = "spades", "b"*40, "a"*64
            roster = {t: hashlib.sha256(t.encode()).hexdigest() for t in ROSTER}
            roster[tool] = image
            doc = {"baseline_commit": cr.BASELINE, "source_repository": "repo",
                   "images": {t: {"image_sha256": i, "baseline_commit": cr.BASELINE,
                                  "source_commit": commit, "assembler_sha256": "c"*64}
                              for t, i in roster.items()}}
            att, images = root/"att.json", root/"images.json"
            att.write_text(json.dumps(doc))
            images.write_text(json.dumps(roster))
            sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
            labels = {"org.opencontainers.image.revision": commit,
                      "org.opencontainers.image.source": "repo",
                      "org.ottojung.micall.assembler": tool,
                      "org.ottojung.micall.frozen-upstream-master": cr.BASELINE}
            def inspect(i, fmt):
                self.assertEqual(i, image)
                return (0, image if fmt == "{{.Id}}" else json.dumps(labels))
            with patch.object(cr, "ATTESTATION_SHA256", sha(att)), patch.object(cr, "IMAGE_MANIFEST_SHA256", sha(images)):
                kwargs = dict(attestation=att, digest=sha(att), inspect=inspect, images=images)
                result = cr.verify_rival(tool, image, commit, **kwargs)
                self.assertEqual(result["kind"], "frozen_calibration_comparator")
                self.assertEqual(result["image_digest"], image)
                for bad in (("ivanka",image,commit), (tool,"f"*64,commit), (tool,image,"f"*40)):
                    with self.assertRaises(ValueError):
                        cr.verify_rival(*bad, **kwargs)
                labels["org.ottojung.micall.assembler"] = "megahit"
                with self.assertRaises(ValueError):
                    cr.verify_rival(tool, image, commit, **kwargs)
                labels["org.ottojung.micall.assembler"] = tool
                att.write_text("{}")
                with self.assertRaises(ValueError):
                    cr.verify_rival(tool, image, commit, **kwargs)
