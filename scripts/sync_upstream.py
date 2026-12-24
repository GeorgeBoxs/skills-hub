#!/usr/bin/env python3
"""Refresh vendored upstream skills according to sources.lock.

For every source: shallow-clone its branch, copy each mapped skill directory
over the local copy (full replace), and record the new commit SHA in
sources.lock. A mapping whose upstream directory disappeared is kept locally
and reported as a warning. Skills added upstream since the previous sync that
have no mapping yet are listed with their descriptions as candidates to
vendor. Results are summarized in SYNC_NOTES.md so the sync PR diff carries
its own review notes. Stdlib only; requires git.
"""
import argparse
import errno
import json
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path, PurePosixPath

from skill_policy import checked_path, refresh_reviewed

ROOT = Path(__file__).resolve().parent.parent
LOCK_PATH = ROOT / "sources.lock"


def run(*args: str, cwd: str | None = None) -> str:
    res = subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True)
    return res.stdout.strip()


@contextmanager
def temporary_clone() -> Iterator[str]:
    directory = tempfile.TemporaryDirectory(prefix="skills-hub-sync-")
    try:
        yield directory.name
    finally:
        for attempt in range(3):
            try:
                directory.cleanup()
                break
            except OSError as err:
                if err.errno != errno.ENOTEMPTY or attempt == 2:
                    raise
                print(f"Temporary clone still not empty; retrying cleanup: {err}", file=sys.stderr)
                time.sleep(0.25 * (attempt + 1))


def skill_dirs(files: str, root: str) -> list[str]:
    """Keep canonical skill files within the source's discovery root, skipping hidden mirrors."""
    directories = []
    for path in map(PurePosixPath, filter(None, files.split("\0"))):
        if path.name != "SKILL.md" or not path.parent.parts or not path.is_relative_to(root):
            continue
        if not any(part.startswith(".") for part in path.relative_to(root).parts):
            directories.append(str(path.parent))
    return sorted(directories)


def added_skill_dirs(clone: str, old_sha: str, root: str = ".") -> list[str]:
    """Directories whose SKILL.md appeared between old_sha and HEAD.

    Hidden trees are skipped: upstreams mirror their skills there for other
    tools (e.g. `.gemini/`).
    """
    run("git", "-C", clone, "fetch", "--depth", "1", "origin", old_sha)
    added = run(
        "git", "-C", clone, "diff", "-z", "--name-only", "--no-renames",
        "--diff-filter=A", old_sha, "HEAD",
    )
    return skill_dirs(added, root)


def describe(skill_md: Path, *, full: bool = False) -> str:
    """Read the skill description from its frontmatter."""
    try:
        lines = skill_md.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError:
        return "(unreadable SKILL.md)"
    if not lines or lines[0].strip() != "---":
        return "(no frontmatter)"
    parts: list[str] = []
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if parts:  # inside the description: indented lines continue it
            if not line[:1].isspace():
                break
            parts.append(line.strip())
        elif line.startswith("description:"):
            value = line.removeprefix("description:").strip()
            parts.append("" if value[:1] in (">", "|") else value)  # block scalar
    text = " ".join(filter(None, parts))
    if len(text) > 1 and text[0] in "\"'" and text[-1] == text[0]:
        text = text[1:-1]
    text = text or "(no description)"
    return text if full else textwrap.shorten(text, 200, placeholder="…")


def candidate_lines(clone, directories, mappings, domains, only_domain=None):
    mapped = {m["from"] for m in mappings}
    # Some sources ship identical skills inside both a standalone and a domain plugin.
    # Compare git tree IDs so a genuinely different skill with the same name stays visible.
    trees = {}
    if directories and mapped:
        for record in run("git", "-C", clone, "ls-tree", "-rdz", "HEAD").split("\0"):
            if record:
                header, path = record.split("\t", 1)
                trees[path] = header.split()[-1]
    mapped_trees = {trees[path] for path in mapped if path in trees}
    lines = []
    for directory in directories:
        path = PurePosixPath(directory)
        if trees.get(directory) in mapped_trees or any(str(parent) in mapped for parent in (path, *path.parents)):
            continue
        description = describe(Path(clone) / directory / "SKILL.md", full=True)
        tokens = re.findall(r"[^\W_]+", (directory + " " + description).casefold())
        words = f" {' '.join(tokens)} "
        matches = [domain for domain, terms in domains.items()
                   if any(f" {term.casefold()} " in words for term in terms)]
        if only_domain and only_domain not in matches:
            continue
        label = " ".join(f"**[{domain}]**" for domain in matches)
        short = textwrap.shorten(description, 200, placeholder="…")
        lines.append(f"{label} `{directory}` — {short}".lstrip())
    return lines


def sync_design_catalog(clone: Path, repo: str, source_name: str, new_sha: str) -> int:
    """Build a stable catalog from actual designs, including README-unlisted ones."""
    designs = sorted((clone / "design-md").glob("*/DESIGN.md"))
    if not designs:
        raise ValueError(f"No DESIGN.md files found in {repo}")
    rows = {}
    category = "Other designs"
    for line in (clone / "README.md").read_text().splitlines():
        if line.startswith("### "):
            category = line[4:]
        match = re.match(r"- \[\*\*(.*?)\*\*\]\(https://getdesign.md/([^/]+)/design-md\)\s*-\s*(.*)", line)
        if match:
            name, slug, style = match.groups()
            rows[slug] = (category, name, style)
    groups = {}
    for design in designs:
        slug = design.parent.name
        group, name, style = rows.get(slug, ("Other designs", slug, describe(design)))
        legacy = " *legacy*" if not design.read_text().startswith("---") else ""
        groups.setdefault(group, []).append(
            f"| {name.replace('|', '&#124;')} | `{slug}`{legacy} | {style.replace('|', '&#124;')} |"
        )
    catalog = ["# Design reference catalog", "",
        f"Synced from [{source_name}]({repo.removesuffix('.git')}) at `{new_sha[:7]}`: {len(designs)} designs. Updated by the weekly upstream sync. MIT © 2026 VoltAgent.", "",
        "Read a brief with `python scripts/design_brief.py <slug>`. DESIGN.md files are fetched on demand; *legacy* marks files without token front matter.", ""]
    for group, entries in groups.items():
        catalog += [f"## {group}", "", "| Design | Slug | Style |", "|---|---|---|", *entries, ""]
    (ROOT / "plugins/george-core/skills/design-references/references/catalog.md").write_text("\n".join(catalog))
    return len(designs)


def main() -> int:
    lock = json.loads(LOCK_PATH.read_text())
    domains = lock.get("discovery", {})
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--discover", choices=sorted(domains), metavar="DOMAIN",
                        help="list existing unmapped skills matching a watched domain, without updating the hub")
    parser.add_argument("--verify-reviewed", action="store_true",
                        help="rebuild reviewed imports at locked revisions and verify delivered files without writes")
    args = parser.parse_args()
    discover = args.discover
    if discover and args.verify_reviewed:
        parser.error("Choose either discovery or verification")
    notes: list[str] = []
    warnings: list[str] = []
    candidates: dict[str, list[str]] = {}

    for source in lock["sources"]:
        repo = source["repo"]
        branch = source.get("branch", "main")
        root = source.get("discovery_root", ".")
        reviewed = source.get("reviewed_imports", [])
        if args.verify_reviewed and not reviewed:
            continue
        mappings = source.get("mappings", []) + reviewed
        if discover and source.get("kind") == "design-catalog":
            continue
        with temporary_clone() as tmp:
            if args.verify_reviewed:
                if not re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+\.git", repo):
                    raise ValueError(f"Unexpected reviewed source: {repo}")
                run("git", "init", "-q", tmp)
                run("git", "-C", tmp, "remote", "add", "origin", repo)
                run("git", "-C", tmp, "sparse-checkout", "set", "--", *[m["from"] for m in reviewed])
                run("git", "-C", tmp, "fetch", "--depth=1", "--filter=blob:none", "origin", source["sha"])
                run("git", "-C", tmp, "checkout", "--detach", "FETCH_HEAD")
                for mapping in reviewed:
                    refresh_reviewed(Path(tmp), mapping, warnings, verify=True)
                    print(f"Verified {mapping['to']} at {source['sha'][:8]}")
                continue
            # A disposable clone does not need maintenance that can outlive fetch.
            run("git", "clone", "-c", "maintenance.auto=false",
                "--depth", "1", "--branch", branch, repo, tmp)
            new_sha = run("git", "-C", tmp, "rev-parse", "HEAD")
            old_sha = source.get("sha", "")

            if discover:
                files = run("git", "-C", tmp, "ls-files", "-z", "--", "*/SKILL.md")
                directories = skill_dirs(files, root)
                entries = candidate_lines(tmp, directories, mappings, domains, discover)
                print(f"\n{repo} @ {new_sha[:7]} ({len(entries)} candidates)")
                for entry in entries:
                    print(f"- {entry}")
                continue

            if source.get("kind") == "design-catalog":
                count = sync_design_catalog(Path(tmp), repo, source["name"], new_sha)
                source["sha"] = new_sha
                notes.append(f"{repo}: `{old_sha[:7] or 'none'}` → `{new_sha[:7]}` ({count} design references)")
                continue

            for mapping in reviewed:
                refresh_reviewed(Path(tmp), mapping, warnings)

            for mapping in source["mappings"]:
                src = checked_path(Path(tmp), mapping["from"])
                dest = checked_path(ROOT, mapping["to"])
                if not (src / "SKILL.md").is_file():
                    warnings.append(
                        f"`{mapping['from']}` is gone from {repo} @ {new_sha[:7]} — "
                        f"local copy `{mapping['to']}` kept as-is; fix the mapping or drop it"
                    )
                    continue
                if any(p.is_symlink() for p in src.rglob("*")):
                    raise ValueError(f"Symlink in upstream skill: {src}")
                if dest.exists():
                    shutil.rmtree(dest)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(src, dest)

            if old_sha and old_sha != new_sha:
                try:
                    added = added_skill_dirs(tmp, old_sha, root)
                except subprocess.CalledProcessError as err:
                    print(err.stderr, file=sys.stderr)
                    warnings.append(
                        f"could not fetch the previous {repo} @ {old_sha[:7]} — "
                        f"new-skill check skipped"
                    )
                    added = []
                fresh = candidate_lines(tmp, added, mappings, domains)
                if fresh:
                    candidates[repo] = fresh

            source["sha"] = new_sha
            notes.append(
                f"{repo}: `{old_sha[:7] or 'none'}` → `{new_sha[:7]}` "
                f"({len(mappings)} mappings, {len(reviewed)} reviewed)"
            )

    if discover or args.verify_reviewed:
        return 0
    LOCK_PATH.write_text(json.dumps(lock, indent=2) + "\n")

    lines = ["# Last upstream sync", ""]
    lines += [f"- {n}" for n in notes]
    if warnings:
        lines += ["", "## Warnings", ""] + [f"- ⚠️ {w}" for w in warnings]
    if candidates:
        lines += [
            "",
            "## New upstream skills (not vendored)",
            "",
            "Added upstream since the previous sync. To vendor one, add its mapping to",
            "`sources.lock` and re-run `scripts/sync_upstream.py`.",
            "",
        ]
        for repo, entries in candidates.items():
            lines += [f"- {repo}"] + [f"  - {e}" for e in entries]
    text = "\n".join(lines) + "\n"
    (ROOT / "SYNC_NOTES.md").write_text(text)

    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
