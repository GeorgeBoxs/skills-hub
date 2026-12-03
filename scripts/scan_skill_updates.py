#!/usr/bin/env python3
"""Statically inspect changed marketplace skills before running their code."""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile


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


def reviewed_baseline(root, reviews):
    """Use a review only for the complete, unchanged bundle on which it was made."""
    if len(root.parts) != 4 or root.parts[0] != "plugins" or root.parts[2] != "skills":
        return None
    review = reviews / root.parts[1] / root.name
    if not review.is_dir():
        return None
    expected = json.loads((review / "files.json").read_text())
    actual = {}
    for path in root.rglob("*"):
        if path.is_symlink():
            return None
        if path.is_dir():
            continue
        name = path.relative_to(root).as_posix()
        if name not in expected or not path.is_file() or path.stat().st_mode & 0o111:
            return None
        actual[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return review / "baseline.json" if actual == expected else None


def scan(scanner, root, reports, label):
    path = root.absolute()
    if path != path.resolve() or not (path / "SKILL.md").is_file():
        return label, "INVALID SKILL ROOT", False
    try:
        baseline = reviewed_baseline(root, Path(__file__).resolve().parent / "security-reviews")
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
              and static and complete and risk in ("SAFE", "CAUTION"))
        if not complete:
            risk += " / INCOMPLETE"
        if baseline:
            risk += f" / {report['suppressed_count']} reviewed findings (see JSON)"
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
    roots = changed_skills(args.base)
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
                jobs.append(pool.submit(scan, scanner, root, dest, label))
            results = [job.result() for job in jobs]
    summary = ["### NVIDIA SkillSpector", "", f"Changed skills: {len(roots)}.", ""]
    for index, (label, verdict, passed) in enumerate(results):
        # Escape untrusted paths for the Markdown job summary and PR.
        safe_label = json.dumps(label, ensure_ascii=True).replace('`', '\\u0060')
        summary.append(f"- {'PASS' if passed else 'REVIEW'} · `{safe_label}` · {verdict} · report {index}")
    text = "\n".join(summary) + "\n"
    (reports / "summary.md").write_text(text)
    print(text)
    return int(any(not passed for _, _, passed in results))


if __name__ == "__main__":
    raise SystemExit(main())
