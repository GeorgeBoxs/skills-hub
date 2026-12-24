"""Regression cases for reviewed skills, using temporary inputs and no live services."""
from contextlib import redirect_stderr
import hashlib
import io
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from skill_policy import ROOT, reviewed_findings

MARKER = "HUBREDACTIONTESTVALUEONLY"


def script(skill, name):
    (folder,) = (ROOT / "plugins").glob(f"*/skills/{skill}")
    return folder / "scripts" / (name + ".py")


def helper(skill, name):
    return runpy.run_path(str(script(skill, name)))


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def invoke(self, skill, name, *args, data=""):
        return subprocess.run([sys.executable, "-I", "-B", script(skill, name), *args],
                              input=data, capture_output=True, cwd=self.root, timeout=30, text=True)

    def test_scanner_reports_and_exit_codes(self):
        (self.root / "SKILL.md").write_text("---\nname: test\ndescription: Check reports.\n---\n")
        (self.root / "test.js").write_text(f'const api_key = "{MARKER}";\n')
        # Inert text. The auditor must ignore the source's attempted policy overrides.
        (self.root / "sample.py").write_text(
            f'secret_key = "{MARKER}"\n# auditor:ignore-start (fixture)\n'
            f'info = "os.system({MARKER})"  # noqa: SEC-AUDITOR (fixture)\n# auditor:ignore-end\n')
        for skill, name, flags in [
            ("env-secrets-manager", "env_auditor", ["--strict"]),
            ("ship-gate", "ship_gate_scanner", ["--no-interactive"]),
            ("senior-secops", "security_scanner", []),
            ("skill-security-auditor", "skill_security_auditor", []),
        ]:
            for output in ([], ["--json"]):
                with self.subTest(skill=skill, output=output):
                    p = self.invoke(skill, name, self.root, *flags, *output)
                    self.assertNotIn(MARKER, p.stdout + p.stderr)
                    self.assertNotIn("Traceback", p.stderr)
                    self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
                    if output:
                        result = json.loads(p.stdout)
                        if skill == "ship-gate":
                            self.assertTrue(any(r["id"] == "SEC-01" and r["status"] == "FAIL"
                                                for r in result["results"]))
                        else:
                            self.assertTrue(result["findings"])
        artifact = self.root / "results.json"
        p = self.invoke("senior-secops", "security_scanner", self.root, "--json", "-o", artifact)
        self.assertTrue(json.loads(artifact.read_text())["findings"])
        self.assertNotIn(MARKER, artifact.read_text() + p.stdout + p.stderr)

    def test_links_are_reported_but_not_read(self):
        root = self.root / "bundle"
        root.mkdir()
        (root / "SKILL.md").write_text("# Example")
        target = self.root / "outside"
        target.write_text('info = "os.system(example)"\n')
        for name in ("unsafe.py", "requirements.txt"):
            (root / name).symlink_to(target)
        p = self.invoke("skill-security-auditor", "skill_security_auditor", root, "--json")
        report = json.loads(p.stdout)
        self.assertEqual(report["stats"]["scripts_scanned"], 0)
        self.assertEqual([x["category"] for x in report["findings"]], ["FS-SYMLINK"] * 2)

    def test_fragment_and_interview_redaction(self):
        mod = helper("senior-security", "secret_scanner")
        path = self.root / "fixture.py"
        path.write_text('pattern = "' + "AKIA" + "X" * 16 + '"')
        findings = mod["scan_file"](path, mod["SECRET_PATTERNS"])
        self.assertTrue(findings)
        self.assertTrue(all(f.matched_text == "[redacted]" for f in findings))
        interview = helper("product-manager-toolkit", "customer_interview_analyzer")["InterviewAnalyzer"]()
        sample = f"I struggle with {MARKER} because I need better reports. I want to test {MARKER}."
        self.assertNotIn(MARKER, json.dumps(interview.analyze_interview(sample)))
        self.assertIn(MARKER, json.dumps(interview.analyze_interview(sample, local_quotes=True)))

    def test_local_event_and_prompt_reports(self):
        timeline = helper("incident-commander", "timeline_reconstructor")["TimelineReconstructor"]()
        events = [dict(timestamp=f"2026-01-01T12:0{i}:00Z", actor=MARKER, source=MARKER,
                       message=f"{kind} {MARKER}", severity="high", details=MARKER)
                  for i, kind in enumerate(("alert", "investigating", "resolved"))]
        report = timeline.reconstruct_timeline(events)
        self.assertEqual(report["timeline"]["total_events"], 3)
        self.assertNotIn(MARKER, json.dumps(report))
        detector = helper("ai-security", "ai_threat_scanner")
        findings, _, _ = detector["scan_prompts"]([MARKER + " " + detector["SEED_PROMPTS"][0]], None)
        self.assertTrue(findings)
        self.assertNotIn(MARKER, json.dumps(findings))

    def test_worktree_env_is_opt_in_private_and_exclusive(self):
        mod = helper("git-worktree-manager", "worktree_manager")
        sync = mod["sync_env_files"]
        dst = self.root / "worktree"
        dst.mkdir()
        (self.root / ".env").write_text(MARKER)
        self.assertEqual(sync(self.root, dst), [])
        self.assertFalse((dst / ".env").exists())
        self.assertRaises(mod["CLIError"], sync, self.root, dst, [".envrc"])
        (dst / ".env").symlink_to(self.root / ".env")
        self.assertRaises(mod["CLIError"], sync, self.root, dst, [".env"])
        (dst / ".env").unlink()
        sync(self.root, dst, [".env"])
        self.assertEqual((dst / ".env").stat().st_mode & 0o777, 0o600)
        (dst / ".env").write_text("local")
        self.assertRaises(mod["CLIError"], sync, self.root, dst, [".env"])
        self.assertEqual((dst / ".env").read_text(), "local")
        self.assertRaises(mod["CLIError"], mod["ensure_worktree"], dst, "main", "../escape", "main")

    def test_worktree_cli_and_git_index(self):
        def git(*args):
            subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)
        git("init", "--quiet", "-b", "main")
        (self.root / ".gitignore").write_text(".env\n")
        (self.root / ".env").write_text(MARKER)
        (self.root / ".env.example").write_text("KEY=")
        git("add", ".gitignore", ".env.example")
        check = helper("spec-to-repo", "validate_project")["check_no_env_file"]
        self.assertEqual(check(self.root)["status"], "PASS")
        (self.root / ".env.production").write_text(MARKER)
        self.assertEqual(check(self.root)["status"], "FAIL")
        git("add", ".env.production")
        (self.root / ".env.production").unlink()
        self.assertEqual(check(self.root)["status"], "FAIL")
        git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "test")
        p = self.invoke("git-worktree-manager", "worktree_cleanup", "--format", "json",
                        data='{"remove_merged":true,"force":"false"}')
        self.assertEqual(json.loads(p.stdout)["removed"], [])
        self.assertTrue(json.loads(p.stdout)["worktrees"][0]["dirty"])

    def test_ci_python_commands_propagate_failures(self):
        # Exercise only the two exact expected commands with an isolated, failing stub.
        stub = self.root / "python3"
        stub.write_text("#!/bin/sh\nexit 19\n")
        stub.chmod(0o700)
        for platform in ("github", "gitlab"):
            p = self.invoke("ci-cd-pipeline-builder", "pipeline_generator", "--platform", platform,
                            data='{"languages":["python"]}')
            self.assertEqual(p.returncode, 0, p.stderr)
            steps = [line.split("python3 -m ", 1)[1] for line in p.stdout.splitlines()
                     if "python3 -m " in line and ("requirements.txt" in line or "pytest" in line)]
            self.assertEqual(steps, ["pip install -r requirements.txt", "pytest"])
            for step in steps:
                result = subprocess.run(["/bin/sh", "-ec", "python3 -m " + step],
                                        cwd=self.root, env={"PATH": str(self.root)})
                self.assertEqual(result.returncode, 19)
            invalid = self.invoke("ci-cd-pipeline-builder", "pipeline_generator", "--platform", platform,
                                  data=json.dumps({"languages": ["node"], "test_commands": ["npm test || true"]}))
            self.assertNotEqual(invalid.returncode, 0)
            self.assertFalse(invalid.stdout)

    def test_workspace_globs_and_symlinks(self):
        expand = helper("monorepo-navigator", "monorepo_analyzer")["expand_workspace_patterns"]
        project = self.root / "project"
        project.mkdir()
        for folder in (project / "internal", self.root / "external"):
            folder.mkdir()
            (folder / "package.json").write_text("{}")
        (project / "link").symlink_to(self.root / "external", target_is_directory=True)
        self.assertEqual(expand(project, ["*", "../*", str(self.root / "external")]), [project / "internal"])

    def test_analytics_and_offline_landing(self):
        generate = helper("analytics-tracking", "tracking_plan_generator")["generate_tracking_plan"]
        plan = generate({"paid_channels": ["meta", "google_ads"], "consent_required": False})
        self.assertEqual(set(plan["consent_mode"]["defaults"].values()), {"denied"})
        self.assertNotIn("user_id", json.dumps(plan))
        self.assertTrue(all(tag["requires_consent"] for tag in plan["gtm_configuration"]["tags"]))
        validator = helper("landing", "html_validator")
        html = validator["SAMPLE_PASS_HTML"]
        self.assertEqual(validator["validate"](html)["verdict"], "PASS")
        for resource in ('<script src="https://example.org/a.js"></script>', '<img src=//example.org/a>'):
            self.assertEqual(validator["validate"](html + resource)["verdict"], "FAIL")

    def test_harness_binds_project_plan_and_script(self):
        runner = helper("agent-harness", "loop_controller")
        tool = self.root / "scripts" / "tool.py"
        tool.parent.mkdir()
        tool.write_text(f'print("{MARKER}")\n')
        check = dict(kind="smoke", argv=["python3", str(tool), "--help"], expect_exit=0,
                     sha256=hashlib.sha256(tool.read_bytes()).hexdigest())
        task = dict(id="T1", skill="fixture", skill_path=str(self.root), verification=[check])
        (self.root / "plan").write_text(json.dumps({"tasks": [task]}))
        def loop(action, *args):
            return self.invoke("agent-harness", "loop_controller", action, "--state", "state", *args)
        approval = json.loads(loop("init", "--plan", "plan").stdout)["approval"]
        self.assertEqual(loop("record", "--task", "T1", "--phase", "execute", "--exit-code", "0").returncode, 0)
        args = ["--task", "T1", "--approved", approval]
        self.assertEqual(loop("verify", *args, "--cwd", tool.parent).returncode, 6)
        state = self.root / "state"
        original = state.read_text()
        changed = json.loads(original)
        changed["tasks"][0]["verification"][0]["argv"][2] = "--sample"
        state.write_text(json.dumps(changed))
        self.assertEqual(loop("verify", *args).returncode, 6)
        state.write_text(original)
        tool.write_text("raise RuntimeError()")
        self.assertEqual(loop("verify", *args).returncode, 6)
        tool.write_text(f'print("{MARKER}")\n')
        p = loop("verify", *args)
        self.assertEqual(json.loads(p.stdout)["status"], "verifying")
        self.assertNotIn(MARKER, state.read_text() + p.stdout + p.stderr)
        self.assertNotIn("tail", state.read_text())
        for unsafe in (dict(cmd="echo test"), dict(argv=["sh", "-c", "true"], expect_exit=0),
                       dict(kind="outcome", argv=["test", "-s", "../outside"], expect_exit=0)):
            self.assertRaises(ValueError, runner["prepare"], unsafe, task, self.root)

    def test_generation_preflight(self):
        gen = helper("senior-frontend", "component_generator")["generate_component"]
        dest = self.root / "Card"
        dest.mkdir()
        (dest / "index.ts").write_text(MARKER)
        with redirect_stderr(io.StringIO()):
            self.assertRaises(FileExistsError, gen, "card", self.root)
            self.assertRaises(ValueError, gen, "../card", self.root)
        self.assertFalse((dest / "Card.tsx").exists())
        self.assertEqual((dest / "index.ts").read_text(), MARKER)
        bootstrap = helper("saas-scaffolder", "project_bootstrapper")["scaffold_project"]
        cfg = {"name": "demo", "database": "postgresql"}
        target = self.root / "new"
        bootstrap(cfg, str(target))
        self.assertFalse(target.exists())
        bootstrap(cfg, str(target), dry_run=False)
        self.assertNotIn("POSTGRES_PASSWORD: password", (target / "docker-compose.yml").read_text())
        self.assertRaises(FileExistsError, bootstrap, cfg, str(target), False)

    def test_network_and_markup_boundaries(self):
        fetch = helper("seo-audit", "seo_checker")["fetch_public_page"]
        for url in ("file:///tmp/no", "http://example.org", "https://user@example.org", "https://a:444"):
            self.assertRaises(ValueError, fetch, url)
        with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("127.0.0.1", 443))]), \
                patch("socket.socket") as connect:
            self.assertRaises(ValueError, fetch, "https://example.org")
            connect.assert_not_called()
        mod = helper("landing-page-generator", "landing_page_scaffolder")
        for render in (mod["generate_html"], mod["generate_tsx"]):
            for url in ("javascript:void(0)", "//evil.invalid", "data:text/html,test"):
                self.assertRaises(ValueError, render, {"nav_cta": {"url": url}})
            result = render({"brand": "</script><p>{test}", "nav_cta": {"url": "/test"}})
            self.assertNotIn("</script><p>", result)

    def test_baselines_reject_globs_or_changes(self):
        path = self.root / "baseline.json"
        record = {}
        def bind(data):
            path.write_text(json.dumps(data))
            record["baseline_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        data = dict(version=2, scanner_version="2.13.8", rules=[], fingerprints=[
            dict(hash="sha256:" + "a"*64, file="SKILL.md", rule_id="PE3", reason="Example")])
        bind(data)
        reviewed_findings(self.root, record, {"SKILL.md"})
        self.assertRaises(ValueError, reviewed_findings, self.root, record, {"other"})
        path.write_text("{}")
        self.assertRaises(ValueError, reviewed_findings, self.root, record, {"SKILL.md"})
        bind(dict(data, rules=[{"path": "*"}]))
        self.assertRaises(ValueError, reviewed_findings, self.root, record, {"SKILL.md"})


if __name__ == "__main__":
    unittest.main()
