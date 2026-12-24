#!/usr/bin/env python3
"""Compare deterministic skill behavior in clean consumers. No model or API keys."""
import argparse
import json
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(args, cwd, expected=0):
    proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=60)
    if proc.returncode != expected:
        raise ValueError(f"{Path(args[0]).name} {args[1:3]} returned {proc.returncode}, "
                         f"expected {expected}: {(proc.stderr or proc.stdout)[-400:]}")
    return proc.stdout


def require(condition, message):
    if not condition:
        raise ValueError(message)


def design_reference(project, core, engineering):
    harness = core / "skills/agent-harness/scripts"
    plan = json.loads(run([sys.executable, harness / "goal_compiler.py", "--goal",
                           "choose design references for dashboard typography",
                           "--max-tasks", "1"], project))
    skill = Path(plan["tasks"][0]["skill_path"])
    require(skill == core / "skills/design-references", "wrong installed design skill")
    catalog = (skill / "references/catalog.md").read_text()
    require("`stripe`" in catalog, "Stripe missing from the installed catalog")
    design = project / "design-md/stripe"
    design.mkdir(parents=True)
    (design / "DESIGN.md").write_text("---\nname: Stripe\ncolors:\n  accent: purple\n---\n## Overview\nDashboard\n")
    output = run([sys.executable, skill / "scripts/design_brief.py", "stripe",
                  "--base-url", design.parent.as_uri()], project)
    require("accent: purple" in output and "Dashboard" in output, "incomplete design brief")


def bug_evidence(project, core, engineering):
    checker = engineering / "skills/agent-run-forensics/scripts/claim_checker.py"
    test = project / "verify_slug.py"
    test.write_text("from slug import normalize\nassert normalize(' Stripe ') == 'stripe'\n")
    command = [sys.executable, "-B", test.name]
    trace = project / "pilot-trace.jsonl"
    # Serialize the observed command and result in the supported transcript format.
    # This fixture never reads a developer's real session.
    for attempt, implementation in enumerate(["s.lower()", "s.strip().lower()"]):
        (project / "slug.py").write_text(f"def normalize(s):\n    return {implementation}\n")
        proc = subprocess.run(command, cwd=project, capture_output=True, text=True, timeout=10)
        require(proc.returncode == 1 - attempt, "expected the test to fail before the fix and pass after it")
        records = [
            {"type": "assistant", "message": {"role": "assistant", "content": [
                {"type": "tool_use", "name": "Bash", "id": "test-command",
                 "input": {"command": shlex.join(command)}}]}},
            {"type": "user", "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "test-command", "is_error": bool(proc.returncode),
                 "content": f"Exit code {proc.returncode}\n{proc.stdout}{proc.stderr}"}]}},
        ]
        trace.write_text("".join(json.dumps(row) + "\n" for row in records))
        run([sys.executable, checker, "--trace", trace, "--claim", "passed:verify_slug.py"],
            project, expected=4 if proc.returncode else 0)


def run_control(scripts, project, action, *args, expected=0):
    if action == "verify" and project in approvals:
        args = (*args, "--approved", approvals[project])
    result = json.loads(run([sys.executable, scripts / "loop_controller.py", action,
                           "--state", "state.json", *args], project, expected))
    if action == "init" and "approval" in result:
        approvals[project] = result["approval"]
    return result


# Simulate trusted session storage outside the consumer project.
approvals = {}


def smoke_only(project, core, engineering):
    scripts = core / "skills/agent-harness/scripts"
    run([sys.executable, scripts / "goal_compiler.py", "--goal",
         "choose design references for dashboard typography", "--max-tasks", "1",
         "--out", "plan.json"], project)
    run_control(scripts, project, "init", "--plan", "plan.json")
    run_control(scripts, project, "record", "--task", "T1", "--phase", "execute", "--exit-code", "0")
    result = run_control(scripts, project, "verify", "--task", "T1")
    require(result["status"] == "verifying", "CLI help alone verified a task")
    run_control(scripts, project, "close", expected=4)
    # Resume the same on-disk evidence with the status written by the previous release.
    state_file = project / "state.json"
    state = json.loads(state_file.read_text())
    state["tasks"][0]["status"] = "verified"
    state_file.write_text(json.dumps(state))
    run_control(scripts, project, "close", expected=4)
    require(run_control(scripts, project, "next").get("manual_evidence_required"),
            "resuming an older smoke-only verification lost the evidence request")
    run_control(scripts, project, "record", "--task", "T1", "--phase", "verify",
                "--exit-code", "0", expected=6)
    # Produce and inspect the actual design reference before recording manual evidence.
    design_reference(project, core, engineering)
    run_control(scripts, project, "record", "--task", "T1", "--phase", "verify",
                "--exit-code", "0", "--evidence", "Inspected Stripe brief: purple accent and Dashboard overview")
    require(run_control(scripts, project, "close")["verdict"] == "CLOSED", "manual outcome did not close")


def marketing_discovery(project, core, engineering):
    harness = core / "skills/agent-harness"
    plan = json.loads(run([sys.executable, harness / "scripts/goal_compiler.py",
                           "--manifest", harness / "assets/harnesses/marketing-skill.json",
                           "--goal", "run technical SEO audit for keywords indexing",
                           "--max-tasks", "1"], project))
    selected = plan["tasks"][0]
    require(selected["skill"] == "seo-audit" and (Path(selected["skill_path"]) / "SKILL.md").is_file(),
            "marketing domain failed to resolve the installed seo-audit")


def resume_task(project, core, engineering):
    scripts = core / "skills/agent-harness/scripts"
    legacy = json.loads(run([sys.executable, scripts / "goal_compiler.py", "--goal",
                             "compile agent harness goal plan", "--max-tasks", "1",
                             "--manifest", scripts.parent / "assets/harnesses/engineering.json"], project))
    legacy_task = legacy["tasks"][0]
    require(Path(legacy_task["skill_path"]).is_absolute() and
            Path(legacy_task["skill_path"], "SKILL.md").is_file(), "bundled manifest kept an upstream path")
    for check in legacy_task["verification"]:
        run(check.get("argv") or shlex.split(check["cmd"]), project)
    outcome = "test -s acceptance.txt"
    plan = json.loads(run([sys.executable, scripts / "goal_compiler.py", "--goal",
                           "apply verification before completion to bug fix", "--plugin-root",
                           engineering, "--max-tasks", "1", "--check", outcome], project))
    skill = engineering / "skills/verification-before-completion"
    require(plan["tasks"][0]["skill_path"] == str(skill) and (skill / "SKILL.md").is_file(),
            "expected the installed verification skill")
    (project / "plan.json").write_text(json.dumps(plan))

    def control(action, *args, expected=0):
        return run_control(scripts, project, action, *args, expected=expected)

    control("init", "--plan", "plan.json")
    require(control("next")["skill_path"] == str(skill), "execute directive lost installed skill")
    control("record", "--task", "T1", "--phase", "execute", "--exit-code", "0")
    require(control("next")["action"] == "verify", "lost state between processes")
    control("record", "--task", "T1", "--phase", "verify", "--exit-code", "0",
            "--evidence", "unverified claim", expected=6)
    require(control("verify", "--task", "T1")["status"] == "pending", "missing output passed")
    control("close", expected=4)
    require(control("next")["attempt"] == 2, "resume did not preserve the retry count")
    result = run([sys.executable, "-c", "print('verified from the consumer directory')"], project)
    (project / "acceptance.txt").write_text(result)
    control("record", "--task", "T1", "--phase", "execute", "--exit-code", "0")
    control("verify", "--task", "T1")
    closed = control("close")
    check = closed["handoff"]["tasks"][0]["evidence"]["checks"][-1]
    require(closed["verdict"] == "CLOSED" and check["passed"] and (
            check.get("cmd") == outcome or check.get("kind") == "outcome"),
            "missing verified outcome in handoff")


CASES = {"design-reference": design_reference, "bug-fix-evidence": bug_evidence, "resume-task": resume_task,
         "smoke-only-needs-outcome": smoke_only, "marketing-skill-discovery": marketing_discovery}


def evaluate(hub, tmp, template):
    installs = {}
    marketplace = json.loads((hub / ".claude-plugin/marketplace.json").read_text())
    for name in ("george-core", "engineering", "growth"):
        entry = next(plugin for plugin in marketplace["plugins"] if plugin["name"] == name)
        dest = tmp / "plugin cache" / "skills-hub" / name / "local"
        shutil.copytree(hub / entry["source"], dest)
        installs[name] = dest
    rows = []
    for case, check in CASES.items():
        project = tmp / case
        if template:
            run(["git", "clone", "--quiet", "--no-local", str(template.resolve()), str(project)], tmp)
            settings = json.loads((project / ".claude/settings.json").read_text())
            require(all(settings["enabledPlugins"].get(f"{p}@skills-hub") for p in installs),
                    "template does not enable the pilot plugins")
        else:
            project.mkdir()
            run(["git", "init", "--quiet"], project)
        try:
            check(project, installs["george-core"], installs["engineering"])
            passed = True
        except (ValueError, KeyError, OSError, subprocess.TimeoutExpired) as exc:
            print(f"{hub.name}/{case}: {exc}", file=sys.stderr)
            passed = False
        rows.append({"case_id": case, "trial": 1, "critical": True, "passed": passed})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--candidate", type=Path, default=ROOT)
    parser.add_argument("--template", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="hub-pilot-") as directory:
        tmp = Path(directory).resolve()
        results = {}
        for label, hub in (("baseline", args.baseline), ("candidate", args.candidate)):
            if hub is None:
                continue
            rows = evaluate(hub.resolve(), tmp / label, args.template)
            results[label] = {r["case_id"]: "PASS" if r["passed"] else "FAIL" for r in rows}
            (tmp / (label + ".jsonl")).write_text("".join(json.dumps(r) + "\n" for r in rows))
        report = ["### Consumer pilot", "", "| Scenario | Baseline | Candidate |", "|---|---|---|"]
        for case in CASES:
            report.append(f"| {case} | {results.get('baseline', {}).get(case, '—')} | {results['candidate'][case]} |")
        rc = 0
        if args.baseline:
            gate = args.candidate.resolve() / "plugins/engineering/skills/agent-regression-evals/scripts/regression_gate.py"
            rc = subprocess.run([sys.executable, gate, "--baseline", tmp / "baseline.jsonl",
                                 "--candidate", tmp / "candidate.jsonl"], stdout=sys.stderr, timeout=30).returncode
            report += ["", f"Paired regression gate exit code: {rc}."]
        body = "\n".join(report) + "\n"
        print(body, end="")
        if args.report:
            args.report.write_text(body)
        return rc or int("FAIL" in results["candidate"].values())


if __name__ == "__main__":
    sys.exit(main())
