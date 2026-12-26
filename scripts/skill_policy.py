"""Reviewed imports are bound to an upstream tree, transformation and delivered bundle."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REVIEWS = ROOT / "scripts/security-reviews"


def review_dir(skill):
    return REVIEWS / skill.parent.parent.name / skill.name


def files(skill):
    """Manifest of regular, non-executable files. A symlink anywhere invalidates review."""
    if skill.absolute() != skill.resolve() or not (skill / "SKILL.md").is_file():
        raise ValueError(f"Invalid skill path: {skill}")
    result = {}
    for path in sorted(skill.rglob("*")):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError(f"Invalid review input: {path}")
        if path.is_file():
            if path.stat().st_mode & 0o111:
                raise ValueError(f"Executable in reviewed bundle: {path}")
            result[path.relative_to(skill).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def import_digest(mapping, review):
    spec = json.dumps(mapping, sort_keys=True).encode()
    return hashlib.sha256(spec + b"\0" + (review / "changes.patch").read_bytes()).hexdigest()


def reviewed_findings(review, record, manifest):
    """Only allow exact SkillSpector fingerprints bound to the reviewed bundle."""
    path = review / "baseline.json"
    if "baseline_sha256" not in record and not path.exists() and not path.is_symlink():
        return
    if path.is_symlink() or not path.is_file():
        raise ValueError("Invalid baseline path")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != record.get("baseline_sha256"):
        raise ValueError("Unreviewed baseline")
    baseline = json.loads(data)
    if (not isinstance(baseline, dict)
            or set(baseline) != {"version", "scanner_version", "rules", "fingerprints"}
            or baseline["version"] != 2 or baseline["scanner_version"] != "2.13.8"
            or baseline["rules"] != [] or not isinstance(baseline["fingerprints"], list)
            or not baseline["fingerprints"]):
        raise ValueError("Only exact versioned findings may be reviewed")
    seen = set()
    for item in baseline["fingerprints"]:
        if (not isinstance(item, dict) or set(item) != {"hash", "file", "rule_id", "reason"}
                or not all(isinstance(s, str) and s.strip() for s in item.values())
                or not re.fullmatch(r"sha256:[0-9a-f]{64}", item["hash"])
                or item["hash"] in seen or item["file"] not in manifest):
            raise ValueError("Invalid reviewed finding")
        seen.add(item["hash"])


def validate(skill, review, mapping=None):
    if review.is_symlink():
        raise ValueError("Invalid review directory")
    record = json.loads((review / "review.json").read_text())
    category = record["category"]
    if category not in ("manual", "confirm") or not record["reason"].strip():
        raise ValueError("Missing review decision")
    manifest = files(skill)
    if manifest != json.loads((review / "files.json").read_text()):
        raise ValueError("Bundle changed since review")
    reviewed_findings(review, record, manifest)
    if mapping is not None:
        if mapping.get("pending"):
            raise ValueError(f"Upstream review pending for {mapping['pending']}")
        if record.get("import_sha256") != import_digest(mapping, review):
            raise ValueError("Reviewed inputs or transformation changed")
    elif "import_sha256" in record:
        raise ValueError("Missing reviewed import mapping")
    if category == "confirm":
        instructions = (skill / "SKILL.md").read_text()
        if "## Approval required" not in instructions or "Wait for explicit user confirmation" not in instructions:
            raise ValueError("Missing confirmation instructions")
    return category


def checked_path(parent, name):
    parent = parent.resolve()
    path = parent / name
    if not name or Path(name).is_absolute() or ".." in Path(name).parts or path.resolve() != path.absolute():
        raise ValueError(f"Invalid import path: {name}")
    return path


def refresh_reviewed(clone, mapping, warnings, *, verify=False):
    """Never install an unreviewed tree, even if an old patch still happens to apply."""
    src = checked_path(clone, mapping["from"])
    dest = checked_path(ROOT, mapping["to"])
    review = review_dir(dest)
    tree = subprocess.run(["git", "-C", clone, "rev-parse", "--verify", "--quiet",
                           "HEAD:" + mapping["from"]], capture_output=True, text=True, check=True).stdout.strip() if src.is_dir() else "missing"
    if tree != mapping["tree"]:
        if verify:
            raise ValueError(f"Unreviewed upstream tree for {dest.name}")
        mapping["pending"] = tree
        warnings.append(f"Review required for `{dest.name}` at tree `{tree}`. Kept the approved bundle.")
        return
    if not verify:
        mapping.pop("pending", None)
    if not src.is_dir() or any(p.is_symlink() for p in src.rglob("*")):
        raise ValueError(f"Invalid source tree for {dest.name}")
    with tempfile.TemporaryDirectory(prefix="skill-review-") as directory:
        stage = Path(directory).resolve()
        for item in mapping["include"]:
            origin = checked_path(src, item)
            target = checked_path(stage, item)
            target.parent.mkdir(exist_ok=True, parents=True)
            if origin.is_dir():
                shutil.copytree(origin, target)
            else:
                shutil.copyfile(origin, target)
        for path in stage.rglob("*"):
            if path.is_file():
                path.chmod(0o644)
        subprocess.run(["git", "apply", "--no-index", "--whitespace=nowarn", review / "changes.patch"],
                       cwd=stage, check=True)
        validate(stage, review, mapping)
        if verify:
            validate(dest, review, mapping)
        else:
            if dest.exists():
                shutil.rmtree(dest)
            shutil.copytree(stage, dest)
