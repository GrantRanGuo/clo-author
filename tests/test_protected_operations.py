"""Behavior tests for PI promotion and registered append-only raw ingestion."""
import contextlib
import hashlib
import importlib.util
import io
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, REPO / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PROMOTE = load("promote")
INGEST = load("ingest_raw")
RAW_ARGS = ["--source-id", "source-A", "--source-url", "https://example.org/source",
            "--description", "Original observations", "--license", "Research use"]


class ProtectedOperationsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="clo operations ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / "project with spaces"
        self.root.mkdir()
        self.source = self.put("explorations/run/output/tables/result.tex", b"verified result\n")
        self.put("scripts/produce.py", b"# evidence producer\n")
        self.promotions = self.put("manuscript/PROMOTIONS.md", PROMOTE.HEADER.encode() + b"\nPI annotation stays here.\n")
        self.sources = self.put("data/SOURCES.md", b"# Existing registry\n\nKeep this project-specific note.\n")
        (self.root / "data/raw").mkdir()
        (self.root / "data/mirror").mkdir()
        self.incoming = Path(self.temp.name).resolve() / "incoming data.csv"
        self.incoming.write_bytes(b"id,value\n1,\n2,0\n")

    def put(self, name, content):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)
        return p

    def invoke(self, module, args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return module.main(args, root=self.root)

    def add(self, *extra):
        return self.invoke(PROMOTE, ["add", str(self.source), "--reason", "PI selected result", "--script", "scripts/produce.py", *extra])

    def ingest(self, target="new/input.csv", *extra):
        return self.invoke(INGEST, ["add", str(self.incoming), target, *RAW_ARGS, *extra])

    def assert_no_staging(self):
        self.assertFalse([p for p in self.root.rglob("*") if p.name.startswith((".clo-artifact-", ".clo-ledger-", ".clo-backup-"))])

    def test_add_verify_list_revoke_preserves_source_and_ledger(self):
        old_ledger = self.promotions.read_bytes()
        source = self.source.read_bytes()
        self.assertEqual(self.add(), 0)
        target = self.root / "manuscript/tables/result.tex"
        self.assertEqual(target.read_bytes(), source)
        self.assertIn(hashlib.sha256(source).hexdigest(), self.promotions.read_text())
        self.assertTrue(self.promotions.read_bytes().startswith(old_ledger))
        self.assertEqual(self.invoke(PROMOTE, ["verify", "--strict"]), 0)
        self.assertEqual(self.invoke(PROMOTE, ["list"]), 0)
        self.assertEqual(self.invoke(PROMOTE, ["revoke", "tables/result.tex", "--reason", "PI withdrawal"]), 0)
        self.assertFalse(target.exists())
        self.assertEqual(self.source.read_bytes(), source)
        self.assertEqual(self.invoke(PROMOTE, ["verify"]), 0)
        self.assert_no_staging()

    def test_identical_add_is_idempotent_and_does_not_accept_incorrect_ledger_hash(self):
        self.assertEqual(self.add(), 0)
        after = self.promotions.read_bytes()
        self.assertEqual(self.add(), 0)
        self.assertEqual(self.promotions.read_bytes(), after)
        self.promotions.write_text(self.promotions.read_text().replace(hashlib.sha256(self.source.read_bytes()).hexdigest(), "0" * 64))
        self.assertEqual(self.add(), 1)
        self.assertEqual(self.invoke(PROMOTE, ["verify"]), 1)

    def test_force_replaces_only_named_target_even_when_hardlinked_to_raw(self):
        raw = self.put("data/raw/original.csv", b"immutable raw\n")
        target = self.root / "manuscript/tables/result.tex"
        target.parent.mkdir(parents=True)
        os.link(raw, target)
        unrelated = self.put("manuscript/tables/other.tex", b"unrelated\n")
        self.assertEqual(self.add(), 1)
        self.assertEqual(self.add("--force"), 0)
        self.assertEqual(raw.read_bytes(), b"immutable raw\n")
        self.assertEqual(unrelated.read_bytes(), b"unrelated\n")
        self.assertEqual(target.read_bytes(), self.source.read_bytes())

    def test_targets_reject_absolute_traversal_and_empty_components(self):
        for target in ("../tables/x.tex", "tables/../../data/raw/x", "tables/../x.tex", "/tables/x.tex",
                       "./tables/x.tex", "tables//x.tex", "tables/", "tables/x|y.tex", "figures"):
            with self.subTest(target=target):
                self.assertEqual(self.add("--as", target), 1)
        self.assertEqual(self.add("--as", "manuscript/tables/safe.tex"), 0)

    def test_source_must_be_in_explorations_and_no_traversal(self):
        for source in (str(self.incoming), "explorations/../data/raw/x.tex", "scripts/produce.py"):
            self.assertEqual(self.invoke(PROMOTE, ["add", source, "--reason", "PI", "--as", "tables/x.tex"]), 1)

    def test_promotion_rejects_source_and_source_parent_symlinks(self):
        linked = self.root / "explorations/linked.tex"
        linked.symlink_to(self.source)
        self.assertEqual(self.invoke(PROMOTE, ["add", str(linked), "--reason", "PI"]), 1)
        linked.unlink()
        linked = self.root / "explorations/linked-dir"
        linked.symlink_to(self.source.parent, target_is_directory=True)
        self.assertEqual(self.invoke(PROMOTE, ["add", "explorations/linked-dir/result.tex", "--reason", "PI"]), 1)

    def test_promotion_rejects_target_and_target_parent_symlink(self):
        target = self.root / "manuscript/tables"
        target.symlink_to(self.root / "data/raw", target_is_directory=True)
        self.assertEqual(self.add("--force"), 1)
        self.assertFalse((self.root / "data/raw/result.tex").exists())
        target.unlink()
        target.mkdir()
        (target / "result.tex").symlink_to(self.incoming)
        self.assertEqual(self.add("--force"), 1)
        self.assertEqual(self.incoming.read_bytes(), b"id,value\n1,\n2,0\n")

    def test_promotion_rejects_ledger_or_manuscript_parent_symlink(self):
        original = self.promotions.read_bytes()
        self.promotions.unlink()
        self.promotions.symlink_to(self.incoming)
        self.assertEqual(self.add(), 1)
        self.promotions.unlink()
        self.promotions.write_bytes(original)
        moved = self.root / "safe-manuscript"
        (self.root / "manuscript").rename(moved)
        (self.root / "manuscript").symlink_to(moved, target_is_directory=True)
        self.assertEqual(self.add(), 1)

    def test_verify_rejects_all_invalid_ledger_paths_before_hashing_any(self):
        self.assertEqual(self.add(), 0)
        good = self.promotions.read_bytes()
        validrow = {"date": "2026-09-08", "status": "active", "target": "tables/bad.tex",
                    "source": "explorations/run/output/tables/result.tex", "sha256": "0" * 64}
        for column, invalid in (("target", "../../data/raw/input.csv"),
                                ("source", "explorations/../../outside.csv"),
                                ("source", str(self.incoming)), ("script", "../../outside.py")):
            with self.subTest(column=column, invalid=invalid):
                self.promotions.write_bytes(PROMOTE.append_text(good, dict(validrow, **{column: invalid})))
                with mock.patch.object(PROMOTE, "sha256", side_effect=AssertionError("read before validating all rows")):
                    self.assertEqual(self.invoke(PROMOTE, ["verify"]), 1)
        self.promotions.write_bytes(good)
        self.source.unlink()
        self.source.symlink_to(self.incoming)
        self.assertEqual(self.invoke(PROMOTE, ["verify"]), 1)

    def test_verify_rejects_unledgered_directory_symlink(self):
        (self.root / "manuscript/figures").mkdir()
        (self.root / "manuscript/figures/escape").symlink_to(self.root / "data/raw", target_is_directory=True)
        self.assertEqual(self.invoke(PROMOTE, ["verify"]), 1)

    def test_ingestion_preserves_exact_source_and_appends_provenance_hash(self):
        original_source = self.incoming.read_bytes()
        original_ledger = self.sources.read_bytes()
        self.assertEqual(self.ingest(), 0)
        target = self.root / "data/raw/new/input.csv"
        self.assertEqual(target.read_bytes(), original_source)
        self.assertEqual(self.incoming.read_bytes(), original_source)
        text = self.sources.read_text()
        self.assertTrue(text.encode().startswith(original_ledger))
        for value in ("source-A", "https://example.org/source", "data/raw/new/input.csv", "Research use", hashlib.sha256(original_source).hexdigest()):
            self.assertIn(value, text)
        self.assert_no_staging()

    def test_copy_and_ledger_update_do_not_broaden_read_permissions(self):
        self.incoming.chmod(0o600)
        self.sources.chmod(0o600)
        self.source.chmod(0o600)
        self.promotions.chmod(0o600)
        self.assertEqual(self.ingest(), 0)
        self.assertEqual(self.add(), 0)
        for path in (self.root / "data/raw/new/input.csv", self.sources,
                     self.root / "manuscript/tables/result.tex", self.promotions):
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_ingestion_requires_registration_and_existing_ledger(self):
        with self.assertRaises(SystemExit) as error:
            self.invoke(INGEST, ["add", str(self.incoming), "input.csv"])
        self.assertEqual(error.exception.code, 2)
        for field in ("--source-id", "--source-url", "--description", "--license"):
            args = list(RAW_ARGS)
            args[args.index(field) + 1] = " "
            with self.assertRaises(SystemExit):
                self.invoke(INGEST, ["add", str(self.incoming), "input.csv", *args])
        self.sources.unlink()
        self.assertEqual(self.ingest(), 1)
        self.assertFalse((self.root / "data/raw/new").exists())

    def test_ingestion_refuses_existing_regular_symlink_and_hardlink_targets(self):
        raw = self.put("data/raw/input.csv", b"old\n")
        self.assertEqual(self.ingest("input.csv"), 1)
        self.assertEqual(raw.read_bytes(), b"old\n")
        raw.unlink()
        raw.symlink_to(self.incoming)
        self.assertEqual(self.ingest("input.csv"), 1)
        raw.unlink()
        os.link(self.incoming, raw)
        self.assertEqual(self.ingest("input.csv"), 1)
        self.assertEqual(self.incoming.read_bytes(), b"id,value\n1,\n2,0\n")

    def test_ingestion_refuses_traversal_absolute_and_symlink_raw_parent(self):
        for target in ("../mirror/input.csv", "../../x", "/tmp/x", "./input.csv", "a//b"):
            self.assertEqual(self.ingest(target), 1)
        (self.root / "data/raw").rmdir()
        (self.root / "data/raw").symlink_to(self.root / "data/mirror", target_is_directory=True)
        self.assertEqual(self.ingest(), 1)
        self.assertFalse(list((self.root / "data/mirror").iterdir()))

    def test_ingestion_refuses_source_ledger_and_lock_symlinks(self):
        linked_source = self.incoming.with_name("linked.csv")
        linked_source.symlink_to(self.incoming)
        self.assertEqual(self.invoke(INGEST, ["add", str(linked_source), "new.csv", *RAW_ARGS]), 1)
        (self.root / "data/.ingest-raw.lock").symlink_to(self.incoming)
        self.assertEqual(self.ingest(), 1)
        (self.root / "data/.ingest-raw.lock").unlink()
        self.sources.unlink()
        self.sources.symlink_to(self.incoming)
        self.assertEqual(self.ingest(), 1)

    def test_operation_descriptors_are_read_only_and_report_exact_scope(self):
        before = {str(p): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        desc = PROMOTE.describe_operation(["add", str(self.source), "--reason", "PI"], self.root)
        self.assertEqual(desc["writes"], [str(self.root / "manuscript/tables/result.tex"), str(self.promotions), str(self.root / "manuscript/.promote.lock")])
        self.assertEqual(PROMOTE.describe_operation(["verify"], self.root)["writes"], [])
        desc = INGEST.describe_operation(["add", str(self.incoming), "new.csv", *RAW_ARGS], self.root)
        self.assertEqual(desc["writes"], [str(self.root / "data/raw/new.csv"), str(self.sources), str(self.root / "data/.ingest-raw.lock")])
        after = {str(p): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_ledger_failure_rolls_back_new_promoted_target(self):
        original = self.promotions.read_bytes()
        replace = os.replace
        def fail_ledger(src, dst, **kwargs):
            if dst == "PROMOTIONS.md":
                raise OSError("injected ledger failure")
            return replace(src, dst, **kwargs)
        with mock.patch.object(PROMOTE.os, "replace", side_effect=fail_ledger):
            self.assertEqual(self.add(), 1)
        self.assertFalse((self.root / "manuscript/tables/result.tex").exists())
        self.assertEqual(self.promotions.read_bytes(), original)
        self.assert_no_staging()

    def test_ledger_failure_rolls_back_force_and_revoke(self):
        self.assertEqual(self.add(), 0)
        target = self.root / "manuscript/tables/result.tex"
        original_target, original_ledger = target.read_bytes(), self.promotions.read_bytes()
        self.source.write_bytes(b"new result")
        replace = os.replace
        def fail_ledger(src, dst, **kwargs):
            if dst == "PROMOTIONS.md":
                raise OSError("injected ledger failure")
            return replace(src, dst, **kwargs)
        with mock.patch.object(PROMOTE.os, "replace", side_effect=fail_ledger):
            self.assertEqual(self.add("--force"), 1)
            self.assertEqual(self.invoke(PROMOTE, ["revoke", "tables/result.tex"]), 1)
        self.assertEqual(target.read_bytes(), original_target)
        self.assertEqual(self.promotions.read_bytes(), original_ledger)
        self.assert_no_staging()

    def test_ingestion_ledger_failure_rolls_back_only_new_raw_target(self):
        original = self.sources.read_bytes()
        replace = os.replace
        def fail_ledger(src, dst, **kwargs):
            if dst == "SOURCES.md":
                raise OSError("injected ledger failure")
            return replace(src, dst, **kwargs)
        with mock.patch.object(INGEST._ops.os, "replace", side_effect=fail_ledger):
            self.assertEqual(self.ingest(), 1)
        self.assertFalse((self.root / "data/raw/new/input.csv").exists())
        self.assertEqual(self.sources.read_bytes(), original)
        self.assert_no_staging()

    def test_failed_ledger_never_rolls_back_another_writers_replacement(self):
        original = self.sources.read_bytes()
        target = self.root / "data/raw/new/input.csv"
        other = self.put("other-writer.csv", b"other writer's work")
        replace = os.replace
        def fail_after_concurrent_replacement(src, dst, **kwargs):
            if dst == "SOURCES.md":
                replace(other, target)
                raise OSError("injected ledger failure after external replacement")
            return replace(src, dst, **kwargs)
        with mock.patch.object(INGEST._ops.os, "replace", side_effect=fail_after_concurrent_replacement):
            self.assertEqual(self.ingest(), 1)
        self.assertEqual(target.read_bytes(), b"other writer's work")
        self.assertEqual(self.sources.read_bytes(), original)

    def test_staging_failure_never_changes_existing_target_or_ledger(self):
        target = self.put("manuscript/tables/result.tex", b"old result")
        old_ledger = self.promotions.read_bytes()
        with mock.patch.object(PROMOTE, "stage_bytes", side_effect=OSError("disk full")):
            self.assertEqual(self.add("--force"), 1)
        self.assertEqual(target.read_bytes(), b"old result")
        self.assertEqual(self.promotions.read_bytes(), old_ledger)
        self.assert_no_staging()

    def test_relocated_cli_and_concurrent_ingestion_serialize_ledger(self):
        scripts = self.root / "scripts"
        for name in ("promote.py", "ingest_raw.py"):
            shutil.copyfile(REPO / "scripts" / name, scripts / name)
        (self.root / "framework").mkdir()
        shutil.copyfile(REPO / "framework/project_layout.py", self.root / "framework/project_layout.py")
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        processes = [subprocess.Popen([sys.executable, str(scripts / "ingest_raw.py"), "add", str(self.incoming),
                                      target, *RAW_ARGS], cwd=self.root, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                     for target in ("one.csv", "two.csv")]
        results = []
        try:
            for process in processes:
                stdout, stderr = process.communicate(timeout=15)
                results.append((process.returncode, stderr.decode()))
        finally:
            for process in processes:
                if process.poll() is None:
                    process.kill()
                process.communicate()
        for status, stderr in results:
            self.assertEqual(status, 0, stderr)
        self.assertIn("data/raw/one.csv", self.sources.read_text())
        self.assertIn("data/raw/two.csv", self.sources.read_text())
        result = subprocess.run([sys.executable, str(scripts / "promote.py"), "add", str(self.source), "--reason", "PI"],
                                cwd=self.root, env=env, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.assertTrue((self.root / "manuscript/tables/result.tex").is_file())
        self.assert_no_staging()


if __name__ == "__main__":
    unittest.main()
