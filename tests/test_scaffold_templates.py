"""Curated seed boundaries, stale-plan binding and historical manifest compatibility."""
from pathlib import Path
import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import framework_package as pkg
import apply_clo_author as install


class ScaffoldTemplateTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="clo clean scaffold ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.source = self.root / "release"
        for name, item in pkg.load_release(ROOT).items():
            pkg.put(self.source, name, item)
        pkg.put(self.source, "scripts/scaffold_manifest.txt", pkg.read_file(ROOT, "scripts/scaffold_manifest.txt"))
        for origin in pkg.scaffold_sources(ROOT).values():
            pkg.put(self.source, origin, pkg.read_file(ROOT, origin))
        self.target = self.root / "Generic Research"
        self.manifest = self.source / "scripts/scaffold_manifest.txt"

    def write(self, name, text):
        path = self.source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def test_research_preview_uses_only_reviewed_curated_sources(self):
        self.write("explorations/README.md", "local exploration history")
        self.write("reference/VERIFICATION.md", "local citation history")
        paths = ["explorations/README.md", "reference/VERIFICATION.md", "data/SOURCES.md"]
        expected = pkg.research_templates(self.source, paths, 8)
        self.assertEqual("scaffold/explorations/README.md", expected[paths[0]]["template"])
        self.assertEqual(pkg.digest(pkg.source_ledger().encode()), expected[paths[2]]["sha256"])
        self.assertNotEqual(expected[paths[0]]["sha256"], expected[paths[0]]["source_sha256"])
        changed = self.write("scaffold/explorations/README.md", "private history")
        with self.assertRaisesRegex(pkg.PackageError, "Unreviewed"):
            pkg.research_templates(self.source, paths, 8)
        changed.unlink()
        with self.assertRaisesRegex(pkg.PackageError, "Missing"):
            pkg.research_templates(self.source, paths, 8)
        changed.symlink_to(self.source / paths[0])
        with self.assertRaisesRegex(pkg.PackageError, "Symlink"):
            pkg.research_templates(self.source, paths, 8)

    def test_research_preview_refuses_untrusted_manifest_and_placeholder(self):
        original = self.manifest.read_text()
        self.manifest.write_text("explorations/README.md\n")
        with self.assertRaisesRegex(pkg.PackageError, "curated"):
            pkg.research_templates(self.source, ["explorations/README.md"], None)
        self.manifest.write_text(original)
        self.write("scaffold/data/docs/.gitkeep", "unexpected")
        with self.assertRaisesRegex(pkg.PackageError, "Unreviewed"):
            pkg.research_templates(self.source, ["data/docs/.gitkeep"], 8)
        with self.assertRaises(pkg.PackageError):
            pkg.research_templates(self.source, ["Bibliography_base.bib"], None)

    def test_research_preview_does_not_expand_when_manifest_grows(self):
        self.target.mkdir()
        self.write("scaffold/reference/notes.txt", "extra")
        self.manifest.write_text(self.manifest.read_text() + "reference/notes.txt <- scaffold/reference/notes.txt\n")
        (self.target / "README.md").write_text("existing research")
        plan = install.make_plan(self.source, self.target)
        self.assertNotIn("reference/notes.txt", plan["research_scaffold"]["proposed"]["files"])
        self.assertNotIn("reference/notes.txt", {c["path"] for c in plan["changes"]})
        self.manifest.unlink()
        with self.assertRaisesRegex(pkg.PackageError, "Missing"):
            install.make_plan(self.source, self.target)
        framework = install.make_plan(self.source, self.target, framework_only=True)
        self.assertEqual("excluded", framework["research_scaffold"]["status"])
        self.assertEqual(plan["changes"], framework["changes"])

    def test_current_manifest_uses_only_curated_sources(self):
        inputs = pkg.scaffold_sources(ROOT)
        self.assertEqual(30, len(inputs))
        self.assertTrue(all(origin == "scaffold/" + dest for dest, origin in inputs.items()))
        self.assertIn("explorations/README.md", inputs)
        self.assertFalse(any(name.startswith(("scaffold/", "tests/", "quality_reports/", "data/", "explorations/"))
                             for name in pkg.load_release(ROOT)))

    def test_working_defaults_and_unlisted_assets_never_reach_payload_exports_or_baselines(self):
        extras = ("templates/local.md", "framework/skills/write/templates/local.md",
                  "framework/distribution/local.md", "framework/runtime/local.py",
                  "framework/rules/local.md", "framework/references/local.md")
        defaults = ("PROJECT.md", ".gitignore", "framework/references/domain-profile.md",
                    "framework/references/journal-profiles.md", "framework/references/personal-style-guide.md")
        for index, name in enumerate(extras + defaults):
            path = self.source / name
            previous = path.read_text() if path.is_file() else ""
            self.write(name, previous + "\nPRIVATE_FIXTURE_{}\n".format(index))
        approved = "templates/requirements-spec.md"
        self.write(approved, "PUBLIC_FIXTURE\n")
        payload, report = pkg.scaffold_files(self.source, self.target.name)
        self.assertEqual([], [name for name, item in payload.items() if b"PRIVATE_FIXTURE_" in item["data"]])
        self.assertEqual(sorted(extras), report["excluded_extras"])
        self.assertEqual("neutral", report["style_profile"]["source"])
        self.assertEqual("Journal of Finance", report["style_profile"]["prose_fallback"])
        public = payload[approved]["data"]
        self.assertEqual(b"PUBLIC_FIXTURE\n", public)
        self.assertEqual(public, payload[".clo-author/baseline/" + pkg.digest(public)]["data"])
        self.assertIn(".agents/skills/write/SKILL.md", payload)
        self.assertIn(".claude/references/personal-style-guide.md", payload)
        self.assertFalse(any(p in payload for p in extras))
        stage = self.root / "stage"
        plan = install.make_plan(self.source, self.target, stage)
        self.assertEqual(report["style_profile"], plan["style_profile"])
        self.assertEqual(sorted(extras), plan["excluded_extras"])
        self.assertFalse(set(extras).intersection(plan["source_files"]))
        self.write(extras[0], "Changed local content\n")
        self.write(defaults[-1], "PRIVATE_FIXTURE_NEW\n")
        install.apply_plan(stage / "plan.json", pkg.digest((stage / "plan.json").read_bytes()))
        self.assertFalse(any(b"PRIVATE_FIXTURE_" in p.read_bytes() for p in self.target.rglob("*") if p.is_file()))
        profile = self.target / pkg.STYLE_PROFILE
        self.assertIn("Journal of Finance", profile.read_text())
        self.assertEqual(report["style_profile"]["sha256"], pkg.digest(profile.read_bytes()))

    def test_preview_uses_the_source_release_prose_default(self):
        manifest = self.source / "framework/distribution.json"
        data = json.loads(manifest.read_text())
        data.pop("prose_fallback", None)
        manifest.write_text(json.dumps(data))
        _, report = pkg.scaffold_files(self.source, self.target.name)
        self.assertNotIn("prose_fallback", report["style_profile"])
        for invalid in ("", ["invalid"]):
            with self.subTest(invalid=invalid), self.assertRaises(pkg.PackageError):
                manifest.write_text(json.dumps(dict(data, prose_fallback=invalid)))
                pkg.scaffold_files(self.source, self.target.name)

    def test_declared_inputs_are_required_regular_files_and_defaults_cannot_fall_back(self):
        manifest = self.source / "framework/distribution.json"
        data = json.loads(manifest.read_text())
        self.assertTrue(all((self.source / path).is_file() for path in data["managed"]))
        profile = "framework/references/personal-style-guide.md"
        default = self.source / data["preserve"][profile]
        self.assertNotEqual(self.source / profile, default)
        self.write(profile, "Working voice\n")
        original = default.read_bytes()
        default.unlink()
        with self.assertRaises(pkg.PackageError):
            pkg.scaffold_files(self.source, self.target.name)
        default.symlink_to(self.source / profile)
        with self.assertRaises(pkg.PackageError):
            pkg.load_release(self.source)
        default.unlink()
        default.write_bytes(original)
        altered = json.loads(manifest.read_text())
        altered["preserve"][profile] = profile
        manifest.write_text(json.dumps(altered))
        with self.assertRaises(pkg.PackageError):
            pkg.load_release(self.source)
        for invalid in ("templates", "framework/skills", "templates/absent.md", "../outside", profile):
            with self.subTest(invalid=invalid), self.assertRaises(pkg.PackageError):
                manifest.write_text(json.dumps(dict(data, managed=data["managed"] + [invalid])))
                pkg.load_release(self.source)

    def test_explicit_voice_is_project_owned_and_excluded_from_portable_baseline(self):
        selected = self.root / "Reviewed voice.md"
        raw = b"# Reviewed voice\n\nSHARED_VOICE_FIXTURE\n"
        selected.write_bytes(raw)
        profile = "framework/references/personal-style-guide.md"
        payload, report = pkg.scaffold_files(self.source, self.target.name, style_profile=selected)
        self.assertEqual("selected", report["style_profile"]["source"])
        self.assertEqual("Journal of Finance", report["style_profile"]["prose_fallback"])
        self.assertEqual(raw, payload[profile]["data"])
        self.assertEqual(pkg.digest(raw), report["style_profile"]["sha256"])
        self.assertEqual({profile, ".claude/references/personal-style-guide.md"},
                         {p for p, item in payload.items() if b"SHARED_VOICE_FIXTURE" in item["data"]})
        meta = json.loads(payload[".clo-author.json"]["data"])
        self.assertNotIn(str(selected), str(meta))
        record = meta["files"][profile]
        self.assertEqual(pkg.digest(raw), record["installed_sha256"])
        self.assertEqual(0o600, record["installed_mode"])
        neutral = payload[".clo-author/baseline/" + record["baseline_sha256"]]["data"]
        self.assertEqual(pkg.load_release(self.source)[profile]["data"], neutral)
        self.assertIn(b"Journal of Finance", neutral)
        self.assertNotEqual(raw, neutral)
        stage = self.root / "stage"
        plan = install.make_plan(self.source, self.target, stage, style_profile=selected)
        self.assertEqual(report["style_profile"], plan["style_profile"])
        selected.write_bytes(raw.replace(b"SHARED", b"EDITED"))
        with self.assertRaisesRegex(pkg.PackageError, "profile"):
            install.apply_plan(stage / "plan.json", pkg.digest((stage / "plan.json").read_bytes()))
        self.assertFalse(self.target.exists())

    def test_curated_default_cannot_alias_a_working_profile(self):
        manifest = json.loads((self.source / "framework/distribution.json").read_text())
        name = "framework/references/personal-style-guide.md"
        default = self.source / manifest["preserve"][name]
        default.unlink()
        os.link(self.write(name, "PRIVATE_PROFILE_ALIAS"), default)
        with self.assertRaises(pkg.PackageError):
            install.make_plan(self.source, self.target)
        self.assertFalse(self.target.exists())

    def test_old_directory_manifests_only_reconstruct_baselines(self):
        path = self.source / "framework/distribution.json"
        data = json.loads(path.read_text())
        data.update(schema_version=2, exclude=[])
        data["managed"] = [n for n in data["managed"] if not n.startswith("templates/")] + ["templates"]
        path.write_bytes(pkg.json_bytes(data))
        self.write("templates/old.md", "Historical baseline\n")
        self.assertIn("templates/old.md", pkg.load_release(self.source, baseline=True))
        with self.assertRaisesRegex(pkg.PackageError, "Unsupported distribution schema"):
            pkg.scaffold_files(self.source, self.target.name)

    def test_unselected_links_are_reported_without_reading_their_targets(self):
        target = self.root / "outside"
        target.mkdir()
        (target / "hidden.md").write_text("PRIVATE_LINK_TARGET")
        link = self.source / "templates/unlisted"
        link.symlink_to(target, target_is_directory=True)
        payload, report = pkg.scaffold_files(self.source, self.target.name)
        self.assertEqual(["templates/unlisted"], report["excluded_extras"])
        self.assertFalse(any(b"PRIVATE_LINK_TARGET" in item["data"] for item in payload.values()))

    def test_profile_selection_requires_a_real_readable_markdown_input(self):
        plain = self.write("voice.txt", "Not Markdown")
        link = self.source / "voice.md"
        link.symlink_to(plain)
        for path in (plain, link, self.source, self.root / "missing.md", self.write("blank.md", "  \n")):
            with self.subTest(path=path), self.assertRaises(pkg.PackageError):
                pkg.scaffold(self.source, self.target.name, self.root, style_profile=path)
        self.assertFalse(self.target.exists())

    def test_scaffold_ignores_working_research_history_and_state(self):
        marker = "PRIVATE_LOCAL_RESEARCH_SENTINEL"
        local_files = ["Bibliography_base.bib", "explorations/README.md", "reference/VERIFICATION.md",
                       "coauthor_meetings/README.md", "manuscript/latexmkrc", "SESSION_REPORT.md",
                       "data/SOURCES.md", "quality_reports/PROJECT_HISTORY.md", "quality_reports/migrations/record.md",
                       ".clo-author/state/overleaf/config.json", ".claude/settings.local.json"]
        for name in local_files:
            self.write(name, marker)
        self.write("scaffold/explorations/unlisted-note.md", marker)
        payload, _ = pkg.scaffold_files(self.source, self.target.name)
        self.assertFalse(any(marker.encode() in item["data"] for item in payload.values()))
        self.assertFalse(any(name.startswith("scaffold/") for name in payload))
        self.assertNotIn("quality_reports/PROJECT_HISTORY.md", payload)
        self.assertNotIn("quality_reports/migrations/record.md", payload)
        self.assertIn(b"_(none yet)_", payload["explorations/README.md"]["data"])
        self.assertEqual((ROOT / "scaffold/explorations/README.md").read_bytes(), payload["explorations/README.md"]["data"])
        plan = install.make_plan(self.source, self.target, self.root / "stage")
        sha = pkg.digest((self.root / "stage/plan.json").read_bytes())
        self.assertEqual("ready", plan["status"])
        install.apply_plan(self.root / "stage/plan.json", sha)
        self.assertFalse((self.target / "quality_reports/PROJECT_HISTORY.md").exists())
        self.assertFalse((self.target / ".clo-author/state/overleaf/config.json").exists())
        self.assertEqual([], pkg.adapters.synchronize(self.target))
        self.assertTrue(all((self.source / name).read_text() == marker for name in local_files))

    def test_missing_template_never_falls_back_to_working_file(self):
        template = self.source / "scaffold/explorations/README.md"
        template.unlink()
        self.write("explorations/README.md", "local project history")
        with self.assertRaisesRegex(pkg.PackageError, "Missing regular package file"):
            install.make_plan(self.source, self.target)
        self.assertFalse(self.target.exists())

    def test_linked_template_is_refused(self):
        local = self.write("explorations/README.md", "local project history")
        template = self.source / "scaffold/explorations/README.md"
        template.unlink()
        template.symlink_to(local)
        with self.assertRaisesRegex(pkg.PackageError, "Symlink"):
            pkg.scaffold_files(self.source, self.target.name)
        self.assertFalse(self.target.exists())

    def test_unrelated_working_path_links_are_not_template_inputs(self):
        outside = self.root / "outside manuscript"
        outside.mkdir()
        (outside / "private.txt").write_text("private manuscript sentinel")
        (self.source / "manuscript").symlink_to(outside, target_is_directory=True)
        (self.source / "data").mkdir()
        (self.source / "data/raw").symlink_to(outside, target_is_directory=True)
        self.write("explorations", "a working file, not a template parent")
        inputs = pkg.scaffold_sources(self.source)
        self.assertEqual("scaffold/data/raw/.gitkeep", inputs["data/raw/.gitkeep"])
        payload, _ = pkg.scaffold_files(self.source, self.target.name)
        self.assertIn("manuscript/latexmkrc", payload)
        self.assertIn("explorations/README.md", payload)
        self.assertFalse(any(b"private manuscript sentinel" in item["data"] for item in payload.values()))

    def test_case_aliases_cannot_overwrite_managed_or_generated_outputs(self):
        original = self.manifest.read_text()
        for name in (".GIT/config", ".CLAUDE/private.txt", "project.md", "agents.md", "readme.md",
                     "data/sources.md", "manuscript/promotions.md", "scripts/INGEST_RAW.PY",
                     "README.md/child.txt", "scripts/ingest_raw.py/child.txt"):
            with self.subTest(name=name):
                artifact = self.write("scaffold/" + name, "injected seed")
                try:
                    self.manifest.write_text(original + name + " <- scaffold/" + name + "\n")
                    with self.assertRaises(pkg.PackageError):
                        pkg.scaffold_files(self.source, self.target.name)
                    with self.assertRaises(pkg.PackageError):
                        install.make_plan(self.source, self.target)
                    self.assertFalse(self.target.exists())
                finally:
                    artifact.unlink()

    def test_unsafe_mixed_and_duplicate_maps_are_refused(self):
        cases = ["../outside.md <- scaffold/../outside.md\n", "/tmp/out <- scaffold/tmp/out\n",
                 "explorations/README.md <- explorations/README.md\n",
                 "explorations/README.md <- scaffold/other.md\n",
                 "explorations/README.md <- scaffold/explorations/README.md\nBibliography_base.bib\n",
                 "a.md <- scaffold/a.md\nA.md <- scaffold/A.md\n",
                 ".clo-author/state/test <- scaffold/.clo-author/state/test\n",
                 "x <- scaffold/x <- another\n", "# empty\n"]
        for content in cases:
            with self.subTest(content=content):
                self.manifest.write_text(content)
                with self.assertRaises(pkg.PackageError):
                    pkg.scaffold_sources(self.source)

    def test_changed_curated_template_invalidates_staged_creation(self):
        folder = self.root / "stage"
        plan = install.make_plan(self.source, self.target, folder)
        self.assertIn("scaffold/explorations/README.md", plan["source_files"])
        self.assertNotIn("explorations/README.md", plan["source_files"])
        sha = pkg.digest((folder / "plan.json").read_bytes())
        template = self.source / "scaffold/explorations/README.md"
        template.write_text(template.read_text() + "\nUpdated template.\n")
        with self.assertRaisesRegex(pkg.PackageError, "Source changed"):
            install.apply_plan(folder / "plan.json", sha)
        self.assertFalse(self.target.exists())

    def test_working_index_changes_do_not_invalidate_clean_creation(self):
        folder = self.root / "stage"
        install.make_plan(self.source, self.target, folder)
        sha = pkg.digest((folder / "plan.json").read_bytes())
        self.write("explorations/README.md", "A new local research entry")
        result = install.apply_plan(folder / "plan.json", sha)
        self.assertEqual("applied", result["status"])
        self.assertNotIn("A new local research entry", (self.target / "explorations/README.md").read_text())

    def test_historical_path_only_manifest_remains_readable(self):
        inputs = pkg.scaffold_sources(self.source)
        for destination, origin in inputs.items():
            path = self.source / destination
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.source / origin, path)
        self.manifest.write_text("\n".join(inputs) + "\n")
        self.assertTrue(all(a == b for a, b in pkg.scaffold_sources(self.source).items()))
        payload, _ = pkg.scaffold_files(self.source, "Historical Generic Project")
        self.assertEqual((ROOT / "scaffold/explorations/README.md").read_bytes(), payload["explorations/README.md"]["data"])

    def test_seed_updates_never_replace_existing_project_content(self):
        pkg.scaffold(self.source, self.target.name, self.root)
        paths = ("explorations/README.md", "framework/references/domain-profile.md", "quality_reports/record.md")
        for name in paths:
            path = self.target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("Existing project content: " + name)
        before = {name: (self.target / name).read_bytes() for name in paths}
        self.write("scaffold/explorations/README.md", "New generic exploration template")
        plan = install.make_plan(self.source, self.target)
        self.assertEqual("ready", plan["status"])
        self.assertFalse(plan["conflicts"])
        self.assertFalse(any(c["path"] in paths for c in plan["changes"]))
        self.assertFalse(any(c["path"].startswith("scaffold/") for c in plan["changes"]))
        self.assertEqual(before, {name: (self.target / name).read_bytes() for name in paths})


if __name__ == "__main__":
    unittest.main()
