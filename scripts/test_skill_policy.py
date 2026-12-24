"""Offline release checks. In CI these run after the static scan."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib

import skill_policy as policy
from scan_skill_updates import allowed

ROOT = policy.ROOT


class PolicyTests(unittest.TestCase):
    def test_decisions(self):
        for category in ("auto", "manual", "confirm"):
            self.assertTrue(allowed("SAFE", category))
            self.assertFalse(allowed("DO_NOT_INSTALL", category))
            self.assertFalse(allowed("UNKNOWN", category))
            self.assertEqual(allowed("CAUTION", category), category != "auto")
        self.assertFalse(allowed("SAFE", "BLOCKED"))

    def test_review_invalidation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            skill, review = root / "skill", root / "review"
            skill.mkdir()
            review.mkdir()
            spec = {"tree": "one"}
            doc = skill / "SKILL.md"
            doc.write_text("## Approval required\nWait for explicit user confirmation")
            change = review / "changes.patch"
            change.write_text("initial")
            manifest = review / "files.json"
            manifest.write_text(json.dumps(policy.files(skill)))
            decision = dict(category="confirm", reason="Device test",
                            import_sha256=policy.import_digest(spec, review))
            (review / "review.json").write_text(json.dumps(decision))
            check = lambda: policy.validate(skill, review, spec)
            self.assertEqual(check(), "confirm")
            spec["pending"] = "two"
            self.assertRaises(ValueError, check)
            del spec["pending"]
            extra = skill / "extra"
            extra.symlink_to(doc)
            self.assertRaises(ValueError, check)
            extra.unlink()
            extra.write_text("added")
            self.assertRaises(ValueError, check)
            extra.unlink()
            doc.chmod(0o755)
            self.assertRaises(ValueError, check)
            doc.chmod(0o644)
            change.write_text("modified")
            self.assertRaises(ValueError, check)
            change.write_text("initial")
            doc.write_text("edited")
            self.assertRaisesRegex(ValueError, "changed", check)
            manifest.write_text(json.dumps(policy.files(skill)))
            self.assertRaisesRegex(ValueError, "confirmation", check)

    def test_changed_parent_keeps_last_reviewed_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp).resolve()
            src = repo / "incoming"
            src.mkdir()
            (src / "SKILL.md").write_text("new upstream")
            git = ["git", "-C", str(repo)]
            subprocess.run(git + ["init", "-q"], check=True)
            subprocess.run(git + ["add", "incoming"], check=True)
            subprocess.run(git + ["-c", "user.name=Test", "-c", "user.email=test@example.org",
                                  "commit", "-qm", "test"], check=True)
            target = repo / "plugins/game-dev/skills/test"
            target.mkdir(parents=True)
            (target / "SKILL.md").write_text("approved")
            mapping = dict(tree="old", to=str(target.relative_to(repo)))
            mapping["from"] = "incoming"
            warnings = []
            with patch.object(policy, "ROOT", repo):
                policy.refresh_reviewed(repo, mapping, warnings)
                self.assertEqual(len(warnings), 1)
                self.assertEqual(len(mapping["pending"]), 40)
                self.assertRaises(ValueError, policy.refresh_reviewed, repo, mapping, warnings, verify=True)
            self.assertEqual((target / "SKILL.md").read_text(), "approved")


class HelperTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name)

    def invoke(self, script, *args, success=True):
        result = subprocess.run([sys.executable, "-B", ROOT / "plugins" / script, *args],
                                cwd=self.cwd, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout

    def test_distinct_rollback_and_no_clobber(self):
        script = "engineering/skills/sql-database-assistant/scripts/migration_generator.py"
        args = ["--change", "add index on orders(status)", "--output"]
        for filename, rollback in [("001.SQL", "001_down.SQL"), ("002", "002_down"),
                                   ("003.sql", "003_down.sql")]:
            self.invoke(script, *args, filename)
            self.assertIn("CREATE INDEX", (self.cwd / filename).read_text())
            self.assertIn("DROP INDEX", (self.cwd / rollback).read_text())
            self.invoke(script, *args, filename, success=False)
            self.assertIn("CREATE INDEX", (self.cwd / filename).read_text())
        (self.cwd / "004_down.sql").write_text("keep")
        self.invoke(script, *args, "004.sql", success=False)
        self.assertFalse((self.cwd / "004.sql").exists())
        self.assertEqual((self.cwd / "004_down.sql").read_text(), "keep")

    def test_png_report_and_preview(self):
        def chunk(tag, payload):
            return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload))
        png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 1, 8, 6, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(bytes([0, 255, 0, 0, 255, 0, 0, 0, 0]))) + chunk(b"IEND", b""))
        script = "game-dev/skills/create-game-assets/scripts/"
        report, sheet = script + "asset_report.py", script + "build_preview_sheet.py"
        (self.cwd / "test.png").write_bytes(png)
        row = json.loads(self.invoke(report, "test.png", "--json", "--require-alpha"))["assets"][0]
        self.assertEqual((row["color_count"], row["transparent_pixels"]), (2, 1))
        self.invoke(report, "test.png", "--max-colors", "1", success=False)
        self.invoke(sheet, "test.png", "--out", "sheet.png")
        self.invoke(report, "sheet.png", "--expect-size", "216x216")
        self.invoke(sheet, "test.png", "--out", "sheet.png", success=False)
        (self.cwd / "bad.png").write_bytes(png[:-4])
        self.invoke(report, "bad.png", success=False)
