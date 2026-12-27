"""S0.2: a built wheel carries the rubric and schema files and loads them through importlib.resources.

Builds the wheel from this checkout, installs it into a scratch target directory
(no site-packages changes), and imports from there in a subprocess with the
source tree removed from sys.path.
"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).parents[1]
EXPECTED = {
    "ux_recast/rubric/rubric.md", "ux_recast/rubric/autowork-reviewer.md", "ux_recast/rubric/walkthrough.md",
    "ux_recast/rubric/VERSION",
    "ux_recast/schemas/task.schema.json", "ux_recast/schemas/state.schema.json",
    "ux_recast/schemas/packet.schema.json", "ux_recast/schemas/receipt.schema.json",
    "ux_recast/schemas/findings.schema.json", "ux_recast/schemas/comparison.schema.json",
    "ux_recast/schemas/check.schema.json",
    "ux_recast/records/templates/PRODUCT.md", "ux_recast/records/templates/DESIGN.md",
    "ux_recast/records/templates/comparison.html",
    "ux_recast/schemas/lesson.schema.json", "ux_recast/schemas/documentation.schema.json",
    "ux_recast/docs/templates/guide.md", "ux_recast/docs/templates/sheet.html",
    "ux_recast/checks/v1/index.json",
    "ux_recast/skill_data/manifest.json",
    "ux_recast/skill_data/explore-interactions/SKILL.md",
    "ux_recast/skill_data/explore-interactions/agents/openai.yaml",
    "ux_recast/skill_data/explore-interactions/references/examples.md",
    "ux_recast/skill_data/explore-interactions/references/tools.md",
    "ux_recast/skill_data/explore-interactions/references/toolkit.json",
    "ux_recast/skill_data/explore-interactions/references/scenarios.json",
    "ux_recast/skill_data/explore-interactions/references/batu-license.txt",
    "ux_recast/skill_data/improve-ux/SKILL.md",
    "ux_recast/skill_data/improve-ux/references/playbook-improve-ux.md",
    "ux_recast/skill_data/improve-ux/references/redesign-references.md",
    "ux_recast/skill_data/improve-ux/references/surfaces.md",
    "ux_recast/skill_data/improve-ux/templates/brief.md",
    "ux_recast/skill_data/improve-ux/templates/comparison-cli.example.json",
    "ux_recast/skill_data/improve-ux/templates/comparison.example.json",
    "ux_recast/skill_data/improve-ux/templates/flows.md",
    "ux_recast/skill_data/tools/assets/coverage.html",
    "ux_recast/skill_data/tools/assets/gallery.html",
    "ux_recast/skill_data/tools/scripts/coverage_sketch.py",
    "ux_recast/skill_data/tools/scripts/design_reference.py",
}
EXPECTED.update(f"ux_recast/skill_data/tools/assets/toolkit/{path.name}"
                for path in (ROOT / "skills/explore-interactions/assets/toolkit").glob("*.html"))
EXPECTED.update(f"ux_recast/skill_data/tools/assets/comparisons/{name}" for name in (
    "library.html", "library.js", "frame.html", "runtime.js", "match.js",
    "continuity.js", "feedback.js", "data.js", "tools.js",
    "queue.js", "inspection.js", "exercises.js", "verified-v1.json", "verified-v2.json", "verified-v3.json"))

PROBE = r"""
import json, pathlib, sys, tempfile
sys.path.insert(0, sys.argv[1])
import ux_recast
from ux_recast import rubric, contracts, skills, toolkit
from ux_recast.records import context, checks
from ux_recast.cycle import control
from ux_recast.providers import lugos_autowork, local_agent
bundle = skills.load_bundle()
with tempfile.TemporaryDirectory() as td:
    cases = pathlib.Path(td) / "cases.json"
    out_html = pathlib.Path(td) / "study.html"
    cases.write_text(json.dumps([{
        "name": "Wheel", "question": "When?", "context": "Test.", "remove": "B",
        "slots": [{"label": "10:00", "available": ["A", "B"], "need": 1}],
    }]), encoding="utf-8")
    cov_rc = skills.run_tool("coverage", [str(cases), "--out", str(out_html)])
    cov_ok = cov_rc == 0 and out_html.is_file() and "<table" in out_html.read_text(encoding="utf-8")
    gallery = pathlib.Path(td) / "gallery.html"
    patterns = json.loads(bundle["files"][toolkit.CATALOG])["patterns"]
    best = toolkit.search(patterns, "export twice")["matches"][0]["id"]
    gallery_ok = toolkit.main(["gallery", "--out", str(gallery)]) == 0 and best in gallery.read_text(encoding="utf-8")
print(json.dumps({
    "file": ux_recast.__file__,
    "rubric_version": rubric.version(),
    "rubric_bytes": len(rubric.read_bytes("rubric.md")),
    "schemas": sorted(k for k in contracts.KINDS if contracts.schema(k)["title"]),
    "starters": [len(context.starter(n)) > 0 for n in context.NAMES],
    "skill_bundle_files": sorted(bundle["files"]),
    "gallery_ok": gallery_ok and best == "button-to-progress",
    "checks_match_builtin": checks.match(["list", "item", "detail", "return"], include_local=False)["matches"],
    "coverage_tool_ok": cov_ok,
}))
"""


def _build_available():
    return subprocess.run([sys.executable, "-c", "import build"], capture_output=True).returncode == 0


@unittest.skipUnless(_build_available(), "needs the build package")
class WheelPackageData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="ux-recast-wheel-"))
        out = cls.tmp / "dist"
        proc = subprocess.run([sys.executable, "-m", "build", "--wheel", "--outdir", str(out), str(ROOT)],
                              capture_output=True, text=True, encoding="utf-8")
        if proc.returncode:
            raise unittest.SkipTest(f"wheel build failed: {proc.stderr[-800:]}")
        cls.wheel = next(out.glob("ux_recast-*.whl"))
        cls.target = cls.tmp / "site"
        proc = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--no-deps", "--target", str(cls.target), str(cls.wheel)],
                              capture_output=True, text=True, encoding="utf-8")
        if proc.returncode:
            raise unittest.SkipTest(f"pip install --target failed: {proc.stderr[-800:]}")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_wheel_lists_package_data(self):
        names = set(zipfile.ZipFile(self.wheel).namelist())
        missing = EXPECTED - names
        self.assertFalse(missing, f"missing from wheel: {sorted(missing)}")
        self.assertFalse([n for n in names if n.startswith("tests/") or "lugos_compat" in n], "tests leaked into the wheel")

    def test_installed_package_loads_data(self):
        proc = subprocess.run([sys.executable, "-I", "-c", PROBE, str(self.target)], cwd=str(self.tmp),
                              capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertTrue(payload["file"].replace("\\", "/").startswith(str(self.target).replace("\\", "/")), payload["file"])
        self.assertEqual(payload["rubric_version"], "2")
        self.assertGreater(payload["rubric_bytes"], 1000)
        self.assertEqual(payload["schemas"], ["check", "comparison", "documentation", "findings", "lesson", "packet", "receipt", "state", "task"])
        self.assertEqual(payload["starters"], [True, True])
        prefix = "ux_recast/skill_data/"
        self.assertEqual(payload["skill_bundle_files"], sorted(
            path[len(prefix):] for path in EXPECTED if path.startswith(prefix) and path != prefix + "manifest.json"
        ))
        self.assertTrue(payload["gallery_ok"])
        self.assertEqual(payload["checks_match_builtin"], [])
        self.assertTrue(payload["coverage_tool_ok"])


if __name__ == "__main__":
    unittest.main()
