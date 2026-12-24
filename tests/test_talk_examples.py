"""Render the distributed talk examples in temporary projects, using only fixture inputs."""
import base64
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote

from metadata_parsers import frontmatter


ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "framework/skills/talk/templates"
LAYOUT = ROOT / "scripts/project_layout.py"
# Synthetic 32 x 16 PNG. No manuscript assets or image libraries required.
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAACAAAAAQCAIAAAD4YuoOAAAAHUlEQVR4nGNIK++gKWIYtWDU"
                       "glELRi0YtWAoWAAAkNzKH0urewwAAAAASUVORK5CYII=")
BIB = '@book{example, author={Example, Anna}, title={Synthetic Finance Handbook}, year={2024}, publisher={Demo}}\n'


class TalkExamples(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="clo talk project ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.cli = [sys.executable, "-B", str(LAYOUT), "--root", str(self.root)]

    def command(self, args, cwd=None, env=None):
        run = subprocess.run(args, cwd=cwd or self.root, env=env, timeout=90, text=True,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(0, run.returncode, run.stdout[-2400:])
        return run.stdout

    def deck(self, engine, assets=False, custom=False):
        if custom:
            layout = json.loads((ROOT / "framework/distribution/project-layout-defaults.json").read_text())
            layout["manuscript"].update(directory="writing/Finance draft", figures="exhibits/Chart files",
                                        talks="slides/Beamer talks", bibliography="sources/Paper list.bib")
            (self.root / "project-layout.json").write_text(json.dumps(layout))
        paths = json.loads(self.command(self.cli + ["show"]))["paths"]
        quarto = engine == "quarto"
        directory = self.root / paths["talks"]
        if quarto:
            directory = self.root / paths["directory"] / ("slides/HTML talks" if custom else "quarto")
        directory.mkdir(parents=True)
        source = directory / ("Talk draft.qmd" if quarto else "Talk draft.tex")
        if not quarto:
            shutil.copy2(ROOT / "scaffold/manuscript/talks/latexmkrc", directory)
        text = (TEMPLATES / (engine + "-scaffold" + source.suffix)).read_text()
        if assets:
            bib = self.root / paths["bibliography"]
            bib.parent.mkdir(parents=True, exist_ok=True)
            bib.write_text(BIB)
            figure = self.root / paths["figures"] / ("Chart one.png" if custom else "figure.png")
            figure.parent.mkdir(parents=True)
            figure.write_bytes(PNG)
            relative = json.loads(self.command(self.cli + ["show", "--relative-to",
                                                            str(directory.relative_to(self.root))]))["paths"]
            # Activate the literal optional examples. Only custom layouts need different asset paths.
            if custom:
                text = text.replace("../../Bibliography_base.bib", relative["bibliography"])
                text = text.replace("../figures/figure.png", relative["figures"] + "/" + figure.name)
            if quarto:
                css = (ROOT / "scaffold/manuscript/quarto/custom.scss").read_text()
                (directory / "custom.scss").write_text(css + "\n:root { --fixture-theme: visible; }\n")
                text = text.replace("theme: default", 'theme: [default, "custom.scss"]')
                text = text.replace("# bibliography:", "bibliography:")
                text = re.sub(r"^<!-- (.*) -->$", r"\1", text, flags=re.M)
            else:
                text = re.sub(r"^% (\\.*)$", r"\1", text, flags=re.M)
        source.write_text(text)
        return source

    def test_quarto_defaults_need_no_external_inputs(self):
        source = self.deck("quarto")
        header = frontmatter(source)
        self.assertEqual("default", header["format"]["revealjs"]["theme"])
        self.assertNotIn("csl", header)
        self.assertNotIn("bibliography", header)
        active = re.sub(r"<!--.*?-->", "", source.read_text(), flags=re.S)
        self.assertNotRegex(active, r"!\[.*?\]\(")

    def check_beamer(self, assets=False, custom=False):
        required = ["latexmk", "xelatex", "kpsewhich", "pdftotext"]
        if assets:
            required.append("biber")
        for tool in required:
            if not shutil.which(tool):
                self.skipTest("Beamer build pending, missing " + tool)
        if assets and subprocess.run(["biber", "--version"], capture_output=True, timeout=60).returncode:
            self.skipTest("Beamer bibliography pending, installed biber cannot start (--version failed)")
        for name in ["beamer.cls", "booktabs.sty", "tikz.sty"] + (["biblatex.sty"] if assets else []):
            if subprocess.run(["kpsewhich", name], capture_output=True).returncode:
                self.skipTest("Beamer build pending, missing " + name)
        source = self.deck("beamer", assets, custom)
        self.command(self.cli + ["compile", "--talks", "--file", source.name])
        log = source.with_suffix(".log").read_text(errors="replace")
        self.assertNotRegex(log, r"(?i)undefined (?:references|citations)|(?:citation|reference).*undefined|Overfull \\[hv]box")
        slides = self.command(["pdftotext", str(source.with_suffix(".pdf")), "-"])
        self.assertIn("Research Question", slides)
        if assets:
            self.assertIn("Synthetic Finance Handbook", slides)
            self.assertIn("2024", slides)
            self.assertIn("Chart one.png" if custom else "figure.png", source.with_suffix(".fls").read_text())

    def check_quarto(self, assets=False, custom=False):
        if not shutil.which("quarto"):
            self.skipTest("RevealJS build pending, missing quarto")
        source = self.deck("quarto", assets, custom)
        env = dict(os.environ, HOME=str(self.root), XDG_CACHE_HOME=str(self.root / "cache"),
                   XDG_DATA_HOME=str(self.root / "data"), QUARTO_CACHE_DIR=str(self.root / "cache"))
        output = self.command(["quarto", "render", source.name], source.parent, env)
        self.assertNotRegex(output, r"(?i)not found|could not fetch|missing resource")
        html = source.with_suffix(".html").read_text()
        self.assertIn("Research Question", html)
        self.assertIn('class="reveal"', html)
        if assets:
            self.assertIn("Synthetic Finance Handbook", html)
            self.assertIn('data-cites="example"', html)
            images = re.findall(r'<img [^>]*?(?:data-)?src="([^"]+)"', html)
            self.assertEqual(1, len(images))
            self.assertEqual(PNG, (source.parent / unquote(images[0])).read_bytes())
            styles = re.findall(r'<link [^>]*?href="([^"]+\.css)"', html)
            self.assertTrue(any("--fixture-theme" in (source.parent / unquote(href)).read_text()
                                for href in styles if "://" not in href), styles)

    def test_beamer_standalone(self):
        self.check_beamer()

    def test_beamer_default_assets(self):
        self.check_beamer(assets=True)

    def test_beamer_custom_assets(self):
        self.check_beamer(assets=True, custom=True)

    def test_quarto_standalone(self):
        self.check_quarto()

    def test_quarto_default_assets(self):
        self.check_quarto(assets=True)

    def test_quarto_custom_assets(self):
        self.check_quarto(assets=True, custom=True)
