#!/usr/bin/env python3
"""Bump the neo4j-skills bundle version.

Usage:
  python scripts/bump-version.py patch             # 1.0.0 → 1.0.1
  python scripts/bump-version.py minor             # 1.0.0 → 1.1.0
  python scripts/bump-version.py major             # 1.0.0 → 2.0.0
  python scripts/bump-version.py --version 2.1.0
  python scripts/bump-version.py patch --dry-run   # preview changes, no writes

Updates:
  - .claude-plugin/plugin.json
  - .codex-plugin/plugin.json
  - .antigravity-plugin/plugin.json
  - plugin.json (Kiro)
  - gemini-extension.json

Per-skill `version:` fields in SKILL.md are NOT touched: each skill is
versioned on its own (bump the patch when that skill's content changes).

Then runs lint_skills.py and prints the git commands to review and run.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent

VERSION_FILES = [
    ROOT / ".claude-plugin" / "plugin.json",
    ROOT / ".codex-plugin" / "plugin.json",
    ROOT / "gemini-extension.json",
    ROOT / ".antigravity-plugin" / "plugin.json",
    ROOT / "plugin.json",  # Kiro power (Agent Plugins format)
]

VERSION_LINE_RE = re.compile(r'^(\s*"version":\s*")[^"]*(")', re.MULTILINE)
VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def read_current_version() -> str:
    data = json.loads(VERSION_FILES[0].read_text())
    return data["version"]


def bump(version: str, kind: str) -> str:
    m = VERSION_RE.match(version)
    if not m:
        sys.exit(f"Cannot parse current version: {version!r}")
    major, minor, patch = int(m[1]), int(m[2]), int(m[3])
    if kind == "major":
        return f"{major + 1}.0.0"
    if kind == "minor":
        return f"{major}.{minor + 1}.0"
    if kind == "patch":
        return f"{major}.{minor}.{patch + 1}"
    sys.exit(f"Unknown bump kind: {kind!r}")


def update_json_files(new_version: str, *, dry_run: bool = False) -> list[str]:
    updated = []
    for path in VERSION_FILES:
        text = path.read_text()
        old = json.loads(text).get("version", "<unset>")
        if not dry_run:
            # Edit only the version line so the manifest's formatting (inline
            # arrays, non-ASCII characters) is left exactly as authored.
            new_text, n = VERSION_LINE_RE.subn(rf'\g<1>{new_version}\g<2>', text, count=1)
            if n != 1:
                sys.exit(f"{path.relative_to(ROOT)}: no top-level \"version\" field to update")
            json.loads(new_text)  # still valid JSON
            path.write_text(new_text)
        updated.append(f"  {path.relative_to(ROOT)}  {old} → {new_version}")
    return updated


def check_plugin_json_sync() -> list[str]:
    """Warn if plugin.json skills list is out of sync with skill directories in the repo."""
    issues = []
    data = json.loads(VERSION_FILES[0].read_text())
    in_manifest = {Path(s).name for s in data.get("skills", [])}
    on_disk = {p.name for p in ROOT.glob("neo4j-*-skill") if p.is_dir()}
    for skill in sorted(on_disk - in_manifest):
        issues.append(f"  WARNING: {skill}/ exists in repo but is missing from plugin.json")
    for skill in sorted(in_manifest - on_disk):
        issues.append(f"  WARNING: {skill} is listed in plugin.json but not found on disk")
    return issues


def run_lint() -> bool:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "lint_skills.py")],
        cwd=ROOT,
    )
    return result.returncode == 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("kind", nargs="?", choices=["patch", "minor", "major"])
    group.add_argument("--version", metavar="X.Y.Z")
    parser.add_argument("--dry-run", action="store_true",
                        help="Preview changes without writing any files")
    args = parser.parse_args()

    current = read_current_version()
    new_version = args.version if args.version else bump(current, args.kind)

    if not VERSION_RE.match(new_version):
        sys.exit(f"Invalid version: {new_version!r}  (expected X.Y.Z)")

    dry_run = args.dry_run
    if dry_run:
        print(f"\n[DRY RUN] Would bump  {current}  →  {new_version}\n")
    else:
        print(f"\nBumping  {current}  →  {new_version}\n")

    # --- update files ---
    for line in update_json_files(new_version, dry_run=dry_run):
        print(line)
    print()

    if dry_run:
        print("[DRY RUN] No files written. Re-run without --dry-run to apply.")
        return

    # --- plugin.json sync check ---
    sync_issues = check_plugin_json_sync()
    if sync_issues:
        print("plugin.json sync warnings:")
        for line in sync_issues:
            print(line)
        print()

    # --- lint ---
    print("Running lint_skills.py …")
    if not run_lint():
        print("\nLint failed — fix errors above before committing.", file=sys.stderr)
        sys.exit(1)
    print()

    # --- print git commands for user to review and run ---
    tag = f"v{new_version}"
    print("=" * 60)
    print("Lint passed. Review the diff, then run:\n")
    print(f"  git add .claude-plugin/plugin.json .codex-plugin/plugin.json .antigravity-plugin/plugin.json plugin.json gemini-extension.json")
    print(f'  git commit -m "release: bump version to {tag}"')
    print(f"  git tag {tag}")
    print(f"  git push origin main")
    print(f"  git push origin {tag}")
    print()
    print("Pushing the tag triggers the GH release workflow.")
    print("=" * 60)


if __name__ == "__main__":
    main()
