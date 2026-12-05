import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from scripts import p1_selected_service_render as r


class ServiceRenderTest(unittest.TestCase):
    def test_exact_paths_and_pins(self):
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            plan = d / "plan.json"
            plan.write_text("{}")
            pp = hashlib.sha256(plan.read_bytes()).hexdigest()
            spec = d / "readback.json"
            out = d / "next-queue"
            spec.write_text(json.dumps({"lanes": [
                {"plan_path": str(plan), "plan_sha256": pp, "out": str(out)}
            ]}))
            sp = hashlib.sha256(spec.read_bytes()).hexdigest()
            args = dict(runtime=d / "different runtime", commit="a"*40,
                        python=d / "python", path="/command:/bin",
                        spec=spec, spec_pin=sp, plan=plan, plan_pin=pp,
                        out=out, status=d/"status.json", root=d/"lease",
                        graphroot=d/"graph")
            (d / "python").symlink_to(d / "venv-target")
            lane, observer = r.render(**args)
            for text in (lane, observer):
                subprocess.run(["sh", "-n"], input=text, text=True, check=True)
                self.assertIn("/command:/bin", text)
                self.assertIn("different runtime", text)
            self.assertIn(str(d / "next-service-terminal"), lane)
            self.assertIn(str(plan), lane)
            self.assertIn(pp, lane)
            self.assertIn('--root "$R"', lane)
            self.assertIn(str(d / "python"), lane)
            self.assertIn(str(spec), observer)
            self.assertIn(sp, observer)
            self.assertIn("--root " + str(d / "lease"), observer)
            self.assertNotIn("controller-live", observer)
            with self.assertRaisesRegex(ValueError, "does not match"):
                r.render(**{**args, "out": d/"other-queue"})
            with self.assertRaisesRegex(ValueError, "invalid evidence hash"):
                r.render(**{**args, "spec_pin": "bad"})
