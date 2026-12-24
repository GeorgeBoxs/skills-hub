#!/usr/bin/env python3
"""Statically inspect changed marketplace skills before running their code."""
import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import subprocess
import tempfile

from skill_policy import REVIEWS, ROOT, review_dir, validate


def changed_skills(base):
    paths = subprocess.check_output(
        ["git", "diff", "--no-renames", "--name-only", "-z", base, "--", "plugins",
         "scripts/security-reviews"])
    roots = set()
    for entry in paths.split(b"\0"):
        parts = Path(os.fsdecode(entry)).parts
        if len(parts) >= 4 and parts[0] == "plugins" and parts[2] == "skills":
            root = Path(*parts[:4])
        elif len(parts) >= 5 and parts[:2] == ("scripts", "security-reviews"):
            root = Path("plugins", parts[2], "skills", parts[3])
        else:
            continue
        if root.exists() or root.is_symlink():
            roots.add(root)
    return sorted(roots)


def policies(base):
    """Check all standing reviews even when the only change is the source lock."""
    imports = {}
    seen = set()
    for source in json.loads((ROOT / "sources.lock").read_text())["sources"]:
        for mapping in source.get("mappings", []) + source.get("reviewed_imports", []):
            path = Path(mapping["to"])
            if (len(path.parts) != 4 or path.parts[::2] != ("plugins", "skills")
                    or ".." in path.parts or path in seen):
                raise ValueError(f"Invalid or duplicate skill: {path}")
            seen.add(path)
        for mapping in source.get("reviewed_imports", []):
            imports[Path(mapping["to"])] = mapping
    registered = {Path("plugins", path.parent.parent.name, "skills", path.parent.name)
                  for path in REVIEWS.glob("*/*/review.json")}
    # Removing a review must not implicitly downgrade a skill to automatic.
    old = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", "-z", base,
                                   "--", "scripts/security-reviews"])
    for filename in old.split(b"\0"):
        path = Path(os.fsdecode(filename))
        if path.name in ("review.json", "files.json"):
            skill = Path("plugins", path.parent.parent.name, "skills", path.parent.name)
            if skill.exists():
                registered.add(skill)
    result = {}
    for skill in sorted(registered | imports.keys()):
        try:
            result[skill] = validate(skill, review_dir(skill), imports.get(skill))
        except (OSError, KeyError, TypeError, ValueError) as exc:
            result[skill] = f"BLOCKED ({exc})"
    return result


def allowed(recommendation, category):
    if category == "auto":
        return recommendation == "SAFE"
    return category in ("manual", "confirm") and recommendation in ("SAFE", "CAUTION")


def scan(scanner, root, reports, label, category="auto"):
    path = root.absolute()
    if path != path.resolve() or not (path / "SKILL.md").is_file():
        return label, "INVALID SKILL ROOT", False
    try:
        baseline = None
        # Only policies() can grant these categories after checking the whole bundle.
        if category in ("manual", "confirm"):
            candidate = review_dir(root) / "baseline.json"
            if candidate.is_file():
                baseline = candidate
        flags = ["--baseline", baseline] if baseline else []
        # Keep the scanner's working directory outside the submitted skill.
        result = subprocess.run(
            [scanner, "scan", "--no-llm", "--fail-on-incomplete", "--format", "json", *flags, "--", path],
            cwd=reports, capture_output=True, timeout=300)
        report = json.loads(result.stdout)
        (reports / "report.json").write_bytes(result.stdout)
        risk = report["risk_assessment"]["recommendation"]
        complete = report["analysis_completeness"]["is_complete"] is True
        static = report["metadata"]["llm_requested"] is False
        ok = (result.returncode == 0 and report["execution_successful"] is True
              and static and complete and allowed(risk, category))
        if category == "auto" and risk == "CAUTION":
            risk += " / manual review required"
        if not complete:
            risk += " / INCOMPLETE"
        if baseline:
            risk += f" / {report['suppressed_count']} reviewed findings (see JSON)"
            if report["suppressed_count"] != len(json.loads(baseline.read_text())["fingerprints"]):
                risk += " / stale baseline"
                ok = False
        return label, risk, ok
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        print(f"{label}: {type(exc).__name__} while reading SkillSpector results", flush=True)
        return label, "SCANNER ERROR", False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, help="Diff base; includes staged sync output")
    parser.add_argument("--scanner", required=True, type=Path)
    parser.add_argument("--reports", required=True, type=Path)
    args = parser.parse_args()
    scanner = args.scanner.resolve(strict=True)
    reports = args.reports.resolve()
    reports.mkdir(parents=True, exist_ok=True)
    decisions = policies(args.base)
    roots = sorted(set(changed_skills(args.base)) |
                   {p for p, status in decisions.items() if status.startswith("BLOCKED")})
    with tempfile.TemporaryDirectory() as tmp:
        if roots:
            targets = [(root, root.as_posix()) for root in roots]
        else:
            # Exercise the installed scanner even on a CI-only PR or an empty weekly sync.
            fixture = Path(tmp).resolve() / "smoke"
            fixture.mkdir()
            (fixture / "SKILL.md").write_text("---\nname: smoke\ndescription: Summarize meeting notes.\n---\n# Notes\nList the decisions.\n")
            targets = [(fixture, "Scanner smoke test (no changed skills)")]
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            jobs = []
            for index, (root, label) in enumerate(targets):
                dest = reports / str(index)
                dest.mkdir()
                jobs.append(pool.submit(scan, scanner, root, dest, label, decisions.get(root, "auto")))
            results = [job.result() for job in jobs]
    summary = ["### NVIDIA SkillSpector", "", f"Changed skills: {len(roots)}.", ""]
    for index, (label, verdict, passed) in enumerate(results):
        # Escape untrusted paths for the Markdown job summary and PR.
        safe_label = json.dumps(label, ensure_ascii=True).replace('`', '\\u0060')
        category = decisions.get(targets[index][0], "auto")
        summary.append(f"- {'PASS' if passed else 'REVIEW'} · `{safe_label}` · {category} · {verdict} · report {index}")
    text = "\n".join(summary) + "\n"
    (reports / "summary.md").write_text(text)
    print(text)
    return int(any(not passed for _, _, passed in results))


if __name__ == "__main__":
    raise SystemExit(main())
