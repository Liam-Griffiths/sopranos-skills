#!/usr/bin/env python3
"""Check that SKILL.md, scene casts and character files agree."""
import pathlib
import re
import subprocess
import sys

root = pathlib.Path(__file__).resolve().parent.parent / "skills/sopranos"
text = (root / "SKILL.md").read_text()
chars = {p.stem for p in (root / "references/characters").glob("*.md")} - {"_template"}
scenes = {p.stem for p in (root / "references/scenes").glob("*.md")}
errors = []


def compare(label, listed, files):
    for name in sorted(listed - files):
        errors.append(f"{label} '{name}' is in SKILL.md but has no file")
    for name in sorted(files - listed):
        errors.append(f"{label} '{name}' has a file but is not in SKILL.md")


compare("scene", set(re.findall(r"^\| `([\w-]+)` \|", text, re.M)), scenes)
cast = text.split("### Cast")[1].split("For a character")[0]
compare("character", set(re.findall(r"`([\w-]+)`", cast)), chars)
for scene in sorted(scenes):
    body = (root / f"references/scenes/{scene}.md").read_text()
    for names in re.findall(r"^(?:cast|optional): \[(.*)\]$", body, re.M):
        for name in filter(None, (n.strip() for n in names.split(","))):
            if name not in chars:
                errors.append(f"scene '{scene}' casts unknown character '{name}'")
readme = (root.parent.parent / "README.md").read_text()
for art in sorted((root / "assets/braille-small").glob("*.txt")):
    if art.stem not in chars:
        errors.append(f"headshot '{art.stem}' has no character file")
    if max(map(len, art.read_text().splitlines())) > 28:
        errors.append(f"headshot '{art.stem}' is wider than 28 columns")
    if art.read_text() not in readme:
        errors.append(f"headshot '{art.stem}' in README is out of date (run scripts/portraits.py)")
for name, block in re.findall(r"<!-- portrait:([\w-]+) -->\n(.*?)<!-- /portrait -->", readme, re.S):
    art = root / f"assets/braille-small/{name}.txt"
    if not art.exists() or art.read_text() not in block:
        errors.append(f"README section portrait '{name}' is out of date (run scripts/portraits.py)")
for ref in set(re.findall(r"`(references/[\w/-]+\.md)`", text)):
    if not (root / ref).exists():
        errors.append(f"SKILL.md points to missing {ref}")
desc = re.search(r"^description: (.*)$", text, re.M).group(1)
if len(desc) > 1024:
    errors.append(f"description is {len(desc)} chars (max 1024)")
if re.search(r":\s", desc):
    errors.append("description contains ': ', which breaks unquoted YAML")

build = subprocess.run([sys.executable, str(root.parent.parent / "scripts/build.py"), "--check"],
                       capture_output=True, text=True)
if build.returncode:
    errors.append((build.stdout + build.stderr).strip())

print("\n".join(errors) or f"ok: {len(chars)} characters, {len(scenes)} scenes")
sys.exit(bool(errors))
