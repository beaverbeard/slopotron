"""Static checks of the shipped skill package. No model or network calls.

Run from the repository root:

    python3 -B -m unittest discover -s tests -v

The checks cover what installation and invocation depend on: plugin
discovery, the command/skill contract, the report format, local links and
images in the guides, and the downloadable archive. They do not measure the
quality of the model's edits.
"""
import hashlib
import io
import json
import re
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / ".claude/skills/slopotron"


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


MANIFEST = json.loads(read(".claude-plugin/plugin.json"))
SKILL = read(".claude/skills/slopotron/SKILL.md")
COMMAND = read(".claude/commands/slopotron.md")
GUIDES = ("README.md", "README.en.md", "docs/OTHER-APPS.ru.md", "docs/OTHER-APPS.en.md")

LINK = re.compile(r"\]\(([^)\s]+)\)|(?:src|srcset|href)=\"([^\"]+)\"")


def slug(heading):
    """GitHub-style anchor for a Markdown heading."""
    text = re.sub(r"[^\w\- ]", "", heading.strip().lower())
    return text.replace(" ", "-")


def anchors(path):
    return {slug(line.lstrip("#")) for line in read(path).splitlines() if line.startswith("#")}


class PackageTests(unittest.TestCase):
    def test_discovery(self):
        self.assertEqual(MANIFEST["name"], "slopotron")
        self.assertEqual(MANIFEST["skills"], ["./.claude/skills/"])
        self.assertTrue((ROOT / MANIFEST["icon"]).is_file())
        frontmatter = SKILL.split("---", 2)[1].splitlines()
        self.assertIn("name: slopotron", frontmatter)
        for icon in re.findall(r'icon_\w+: "([^"]+)"', read(".claude/skills/slopotron/agents/openai.yaml")):
            self.assertTrue((SKILL_DIR / icon).is_file(), icon)

    def test_command_forwards_to_skill(self):
        self.assertIn("`slopotron`", COMMAND)
        self.assertEqual(COMMAND.splitlines().count("$ARGUMENTS"), 1)

    def test_detect_triggers_match(self):
        self.assertIn("**Fix** (default)", SKILL)
        for trigger in ("«только флаги»", "«detect»"):
            self.assertIn(trigger, COMMAND)
            self.assertIn(trigger, SKILL)

    def test_report_format(self):
        report = SKILL.split("## Формат вывода", 1)[1].split("```", 2)[1]
        self.assertIn("| # | Серьёзность | Категория | Нарушение | Цитата | Правка |", report)
        self.assertIn("только в Fix-режиме", report)
        self.assertIn("X/7", report)
        checklist = SKILL.split("### Живой текст (диагностика)", 1)[1].split("---", 1)[0]
        self.assertEqual(checklist.count("- [ ]"), 7)

    def test_local_links_resolve(self):
        for guide in GUIDES:
            base = (ROOT / guide).parent
            for match in LINK.finditer(read(guide)):
                for target in (match.group(1) or match.group(2)).split(","):
                    target = target.strip().split(" ")[0]
                    if not target or re.match(r"[a-z]+:", target):
                        continue
                    path, _, fragment = target.partition("#")
                    file = (base / path).resolve() if path else ROOT / guide
                    with self.subTest(guide=guide, target=target):
                        self.assertTrue(file.is_file())
                        if fragment and file.suffix == ".md":
                            self.assertIn(fragment, anchors(file.relative_to(ROOT)))

    def test_download_matches_sources(self):
        manifest = json.loads(read("docs/downloads/source-manifest.json"))
        archive = ROOT / "docs/downloads/slopotron.zip"
        entry = next(s for s in manifest["skills"] if s["slug"] == "slopotron")
        self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(), entry["sha256"])
        with zipfile.ZipFile(archive) as package:
            names = [n for n in package.namelist() if not n.endswith("/")]
            shipped = {"slopotron/" + p.relative_to(SKILL_DIR).as_posix()
                       for p in SKILL_DIR.rglob("*") if p.is_file()}
            self.assertEqual(shipped - set(names), set())
            for name in names:
                relative = name.split("/", 1)[1]
                source = ROOT / "LICENSE" if relative == "LICENSE" else SKILL_DIR / relative
                with self.subTest(file=name):
                    self.assertEqual(package.read(name), source.read_bytes())

    def test_collection_contains_the_same_slopotron_download(self):
        downloads = ROOT / "docs/downloads"
        manifest_bytes = (downloads / "source-manifest.json").read_bytes()
        manifest = json.loads(manifest_bytes)
        with zipfile.ZipFile(downloads / "editorial-skill-sources.zip") as collection:
            self.assertEqual(collection.read("source-manifest.json"), manifest_bytes)
            self.assertEqual(collection.read("slopotron.zip"), (downloads / "slopotron.zip").read_bytes())
            with zipfile.ZipFile(io.BytesIO(collection.read("slopotron.zip"))) as skill:
                entries = [item for item in manifest["files"] if item["skill"] == "slopotron"]
                self.assertEqual({item["package_path"] for item in entries}, set(skill.namelist()) - {"slopotron/LICENSE"})
                for item in entries:
                    self.assertEqual(hashlib.sha256(skill.read(item["package_path"])).hexdigest(), item["sha256"])


if __name__ == "__main__":
    unittest.main()
