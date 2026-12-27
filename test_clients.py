import json
import re
import tomllib
import unittest
from pathlib import Path
from urllib.parse import urlsplit

import yaml

import check_spec
from clients.setup_client import PLACEHOLDER, TEMPLATES, render

ROOT = Path(__file__).resolve().parent
FORMATS = {
    "stdio": "mcpServers",
    "vscode": "mcpServers",
    "vscode-local": "servers",
    "copilot-cli": "mcpServers",
    "openclaw": "mcp.servers",
    "opencode-v2": "mcp.servers",
    "zed": "context_servers",
    "hermes": "mcp_servers",
    "codex": "mcp_servers",
}


class ClientTests(unittest.TestCase):
    def test_templates(self):
        self.assertEqual(set(TEMPLATES), set(FORMATS))
        for name, template in TEMPLATES.items():
            parse = {
                ".json": json.loads,
                ".toml": tomllib.loads,
                ".yaml": yaml.safe_load,
            }[template.suffix]
            for path in [
                PLACEHOLDER,
                "/opt/Мои моды/bin/thunderstore-mcp",
                r"C:\Program Files\Моды\Scripts\thunderstore-mcp.exe",
            ]:
                with self.subTest(template=name, path=path):
                    text = render(name, path)
                    self.assertNotIn("THUNDERSTORE_PRIVATE_DIR", text)
                    config = parse(text)
                    for part in FORMATS[name].split("."):
                        config = config[part]
                    self.assertEqual(list(config), ["thunderstore"])
                    entry = config["thunderstore"]
                    if name == "opencode-v2":
                        self.assertEqual(entry["type"], "local")
                        self.assertEqual(entry["protocol"], "legacy")
                        self.assertEqual(entry["command"], [path, "--public"])
                    else:
                        self.assertEqual(entry["command"], path)
                        self.assertEqual(entry["args"], ["--public"])
                    if name.startswith("vscode"):
                        self.assertEqual(entry["type"], "stdio")

    def test_bilingual_coverage(self):
        schema = json.loads(check_spec.SPEC.read_text(encoding="utf-8"))
        for lang, path in [("en", check_spec.DOC), ("ru", check_spec.DOC_RU)]:
            self.assertEqual(
                check_spec.verify(schema, lang), path.read_text(encoding="utf-8")
            )

    def test_guides_match(self):
        def contents(suffix):
            return (ROOT / "clients" / f"README{suffix}.md").read_text(encoding="utf-8")

        en, ru = contents(""), contents(".ru")
        rows = r"^\| \[([^\]]+)\]\((https://[^)]+)\) \| \[([^\]]+)\]\(([^)]+)\)"
        entries = re.findall(rows, en, re.MULTILINE)
        self.assertEqual(len(entries), 15)
        self.assertEqual(entries, re.findall(rows, ru, re.MULTILINE))
        for template in TEMPLATES.values():
            for guide in (en, ru):
                self.assertIn(f"]({template.name})", guide)
        inline = r"(?<!`)`([^`\n]+)`(?!`)"
        self.assertCountEqual(re.findall(inline, en), re.findall(inline, ru))
        self.assertEqual(re.findall(r"```[^`]+```", en), re.findall(r"```[^`]+```", ru))
        self.assertCountEqual(
            *[
                re.findall(inline, (ROOT / name).read_text(encoding="utf-8"))
                for name in ("README.md", "README.ru.md")
            ]
        )

    def test_links_and_examples(self):
        for base in ("README", "COVERAGE", "clients/README"):
            links = []
            for lang in ("", ".ru"):
                path = ROOT / f"{base}{lang}.md"
                text = path.read_text(encoding="utf-8")
                for block in re.findall(r"```json\n(.*?)\n```", text, re.DOTALL):
                    json.loads(block)
                external = []
                for target in re.findall(r"\]\(([^)]+)\)", text):
                    url = urlsplit(target)
                    if url.scheme:
                        self.assertEqual(url.scheme, "https")
                        external.append(target)
                        continue
                    file = path.parent / url.path
                    self.assertTrue(file.exists(), target)
                    if url.fragment:
                        self.assertIn(
                            "## " + url.fragment,
                            file.read_text(encoding="utf-8").lower(),
                        )
                links.append(external)
                self.assertIn(f"[English]({Path(base).name}.md)", text)
                self.assertIn(f"[Русский]({Path(base).name}.ru.md)", text)
            self.assertEqual(*links)
