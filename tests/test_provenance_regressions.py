"""B2. Promotion and source-registration contracts, entirely in disposable roots."""
import contextlib
import hashlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import ingest_raw
import promote


def invoke(module, root, *args):
    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        status = module.main(list(args), root=root)
    return status, output.getvalue()


class ProducerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.source = "explorations/a/output/tables/example.tex"
        self.producer = "scripts/produce.py"
        self.target = self.root / "manuscript/tables/example.tex"
        self.write(self.source, "result A\n")
        self.write(self.producer, "# Producer A\n")
        self.ledger = self.write("manuscript/PROMOTIONS.md", promote.HEADER + "\nExisting annotation.\n")

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def add(self, producer=None, *, source=None, force=False):
        args = ["add", source or self.source, "--reason", "Synthetic selection"]
        if producer:
            args.extend(["--script", producer])
        if force:
            args.append("--force")
        return invoke(promote, self.root, *args)

    def active(self):
        rows = promote.load_rows(self.root, self.ledger.read_bytes())
        return promote.active_by_target(rows)["tables/example.tex"]

    def verify(self, strict=True):
        return invoke(promote, self.root, "verify", *(["--strict"] if strict else []))

    def correction(self, source=None, script=None):
        return ["correct", "tables/example.tex", "--source", source or self.source,
                "--script", script or self.producer, "--reason", "Synthetic provenance correction"]

    def test_stata_reminder_preserves_receipt_original_and_strict_verification(self):
        script = "scripts/stata/04_estimation.DO"
        producer = self.write(script, "* Original estimation\n")
        original = producer.read_bytes()
        receipt, advice = io.StringIO(), io.StringIO()
        args = ["add", self.source, "--script", script, "--reason", "PI selection"]
        with mock.patch.object(promote, "git_commit", return_value="fixture"), \
                mock.patch.object(promote.subprocess, "run") as external, \
                contextlib.redirect_stdout(receipt), contextlib.redirect_stderr(advice):
            self.assertEqual(0, promote.main(args, root=self.root))
            external.assert_not_called()
        result = (self.root / self.source).read_bytes()
        self.assertEqual(result, self.target.read_bytes())
        self.assertEqual(original, producer.read_bytes())
        self.assertEqual([f"promoted {self.source} -> manuscript/tables/example.tex",
                          "sha256 " + hashlib.sha256(result).hexdigest()], receipt.getvalue().splitlines())
        self.assertIn("separate replication copy", advice.getvalue())
        self.assertIn("tools stata-reproduce", advice.getvalue())
        self.assertIn("did not run B1", advice.getvalue())
        self.assertEqual(script, self.active()["script"])
        self.assertEqual(hashlib.sha256(original).hexdigest(), self.active()["script_sha256"])
        self.assertEqual("PI selection", self.active()["reason"])
        self.assertNotIn("B1", self.ledger.read_text())
        status, output = self.verify()
        self.assertEqual(0, status)
        self.assertNotIn("B1", output)

    def test_stata_reminder_only_after_new_or_replacement_copy(self):
        script = "explorations/a/stata/main.do"
        self.write(script, "* Full model run\n")
        self.assertNotIn("B1", self.add(self.producer)[1])
        self.assertNotIn("B1", invoke(promote, self.root, *self.correction(script=script))[1])
        self.assertNotIn("B1", self.add(script)[1])  # Identical retry.
        self.write(self.source, "result B\n")
        status, refused = self.add(script)
        self.assertEqual(1, status)
        self.assertNotIn("B1", refused)
        status, copied = self.add(script, force=True)
        self.assertEqual(0, status)
        self.assertEqual(1, copied.count("tools stata-reproduce"))
        self.assertEqual("result B\n", self.target.read_text())
        self.assertNotIn("B1", invoke(promote, self.root, "list")[1])
        self.assertNotIn("B1", invoke(promote, self.root, "revoke", "tables/example.tex")[1])

    def test_conditional_reminder_does_not_infer_a_missing_producer(self):
        status, output = self.add()
        self.assertEqual(0, status)
        self.assertIn("If Stata produced this result", output)
        self.assertEqual("", self.active()["script"])
        self.assertEqual("", self.active()["script_sha256"])
        status, verification = self.verify()
        self.assertEqual(1, status)
        self.assertIn("NO-SCRIPT", verification)

    def test_unavailable_advice_stream_does_not_change_promotion_success(self):
        script = "scripts/stata/export.ado"
        self.write(script, "* Table export\n")
        broken = mock.Mock()
        broken.write.side_effect = BrokenPipeError()
        closed = io.StringIO()
        closed.close()
        for i, stream in enumerate((broken, closed, None)):
            self.write(self.source, f"revision {i}\n")
            args = ["add", self.source, "--reason", "PI selection", "--script", script, "--force"]
            with contextlib.redirect_stdout(io.StringIO()) as receipt, contextlib.redirect_stderr(stream):
                self.assertEqual(0, promote.main(args, root=self.root))
            self.assertNotIn("B1", receipt.getvalue())
            self.assertEqual(f"revision {i}\n", self.target.read_text())
            self.assertEqual(0, self.verify()[0])
        broken.write.assert_called_once()

    def test_closed_diagnostic_pipe_cannot_turn_a_commit_into_a_failed_process(self):
        script = "scripts/stata/fit.do"
        self.write(script, "* Original producer\n")
        reader, writer = os.pipe()
        os.close(reader)
        try:
            code = "import promote, sys; sys.exit(promote.main(sys.argv[1:], root='.'))"
            env = dict(os.environ, PYTHONPATH=str(Path(promote.__file__).parent))
            process = subprocess.run([sys.executable, "-B", "-c", code, "add", self.source,
                                      "--reason", "PI selection", "--script", script],
                                     cwd=self.root, env=env, stdout=subprocess.PIPE, stderr=writer)
        finally:
            os.close(writer)
        self.assertEqual(0, process.returncode)
        self.assertEqual(self.target.read_bytes(), (self.root / self.source).read_bytes())
        self.assertEqual(0, self.verify()[0])

    def test_explicit_correction_is_ledger_only_and_idempotent(self):
        self.assertEqual(0, self.add()[0])
        self.ledger.chmod(0o600)
        previous = self.ledger.read_bytes()
        before = self.target.stat()
        args = self.correction()
        description = promote.describe_operation(args, self.root)
        self.assertEqual([str(self.ledger), str(self.ledger.parent / ".promote.lock")], description["writes"])
        self.assertEqual(previous, self.ledger.read_bytes())
        self.assertEqual(0, invoke(promote, self.root, *args)[0])
        updated = self.ledger.read_bytes()
        self.assertTrue(updated.startswith(previous))
        self.assertEqual(0o600, self.ledger.stat().st_mode & 0o777)
        self.assertIn(b"Provenance correction", updated[len(previous):])
        self.assertEqual(hashlib.sha256((self.root / self.producer).read_bytes()).hexdigest(),
                         self.active()["script_sha256"])
        self.assertEqual(0, self.verify()[0])
        self.assertEqual(0, invoke(promote, self.root, *args)[0])
        self.assertEqual(updated, self.ledger.read_bytes())
        self.assertEqual((before.st_ino, before.st_mtime_ns), (self.target.stat().st_ino, self.target.stat().st_mtime_ns))

    def test_correction_cannot_replace_results_or_resurrect_revoked_rows(self):
        self.assertEqual(0, self.add()[0])
        previous = self.ledger.read_bytes()
        self.write("explorations/b/output/other.tex", "different\n")
        for args in [self.correction("explorations/b/output/other.tex"),
                     self.correction(script="scripts/absent.py"), self.correction(script=self.source)]:
            self.assertEqual(1, invoke(promote, self.root, *args)[0])
            self.assertEqual(previous, self.ledger.read_bytes())
        self.target.write_text("edited\n")
        self.assertEqual(1, invoke(promote, self.root, *self.correction())[0])
        self.assertEqual("edited\n", self.target.read_text())
        self.assertEqual(previous, self.ledger.read_bytes())
        self.assertEqual(0, invoke(promote, self.root, "revoke", "tables/example.tex")[0])
        self.target.write_text("result A\n")
        previous = self.ledger.read_bytes()
        self.assertEqual(1, invoke(promote, self.root, *self.correction())[0])
        self.assertEqual(previous, self.ledger.read_bytes())

    def test_unchanged_bytes_and_changed_attribution_require_explicit_correction(self):
        self.assertEqual(0, self.add(self.producer)[0])
        previous = self.ledger.read_bytes()
        new_source = "explorations/b/output/example.tex"
        self.write(new_source, "result A\n")
        self.write(self.producer, "# Corrected program\n")
        self.assertIn("CHANGED-SCRIPT", self.verify()[1])
        self.assertEqual(1, self.add(self.producer, force=True)[0])
        self.assertEqual(1, self.add(self.producer, source=new_source, force=True)[0])
        self.assertEqual(previous, self.ledger.read_bytes())
        self.assertEqual(0, invoke(promote, self.root, *self.correction(new_source))[0])
        self.assertEqual(new_source, self.active()["source"])
        self.assertEqual(0, self.verify()[0])

    def test_failed_correction_preserves_both_files(self):
        self.assertEqual(0, self.add()[0])
        previous = self.ledger.read_bytes()
        with mock.patch.object(promote.os, "replace", side_effect=OSError("disk full")):
            self.assertEqual(1, invoke(promote, self.root, *self.correction())[0])
        self.assertEqual(previous, self.ledger.read_bytes())
        self.assertEqual("result A\n", self.target.read_text())
        self.assertFalse(list(self.ledger.parent.glob(".clo-ledger-*")))

    def test_outside_script_areas_and_symlinks_are_refused(self):
        self.write("notes/unrelated.py", "arbitrary\n")
        self.write("scripts/produce.py ", "ambiguous\n")
        (self.root / "scripts/link.py").symlink_to(self.root / self.producer)
        for script in ("notes/unrelated.py", "scripts/link.py", "scripts/produce.py "):
            self.assertEqual(1, self.add(script)[0])
            self.assertFalse(self.target.exists())

    def test_existing_result_alias_cannot_become_another_active_target(self):
        self.assertEqual(0, self.add(self.producer)[0])
        alias = self.target.with_name("EXAMPLE.tex")
        if not alias.exists():  # Exercise equivalent file identity on case-sensitive volumes too.
            os.link(self.target, alias)
        previous = self.ledger.read_bytes()
        self.assertEqual(1, invoke(promote, self.root, "add", self.source, "--as", "tables/EXAMPLE.tex",
                                   "--script", self.producer, "--reason", "Synthetic alias", "--force")[0])
        self.assertEqual(previous, self.ledger.read_bytes())
        duplicate = dict(self.active(), target="tables/EXAMPLE.tex")
        self.ledger.write_bytes(promote.append_text(previous, duplicate))
        self.assertEqual(1, self.verify()[0])

    def test_script_cannot_be_a_hardlink_to_its_result(self):
        self.assertEqual(0, self.add(self.producer)[0])
        os.link(self.target, self.root / "scripts/link.py")
        self.assertEqual(1, invoke(promote, self.root, *self.correction(script="scripts/link.py"))[0])
        row = dict(self.active(), script="scripts/link.py", script_sha256=self.active()["sha256"])
        self.ledger.write_bytes(promote.append_text(self.ledger.read_bytes(), row))
        self.assertEqual(1, self.verify()[0])
        self.assertIn("SELF-PRODUCER", self.verify()[1])

    def test_missing_active_target_checks_aliases_before_publishing_ledger(self):
        self.assertEqual(0, self.add(self.producer)[0])
        alias = self.target.with_name("EXAMPLE.tex")
        case_insensitive = alias.exists()
        self.target.rename(self.root / "withheld.tex")
        previous = self.ledger.read_bytes()
        result = invoke(promote, self.root, "add", self.source, "--as", "tables/EXAMPLE.tex",
                        "--script", self.producer, "--reason", "Synthetic alias")
        if case_insensitive:
            self.assertEqual(1, result[0])
            self.assertFalse(alias.exists())
            self.assertEqual(previous, self.ledger.read_bytes())
        else:
            self.assertEqual(0, result[0])  # Distinct artifacts on this volume
            self.assertIn("MISSING", self.verify()[1])

    def test_producer_change_during_correction_does_not_publish_stale_row(self):
        self.assertEqual(0, self.add()[0])
        previous = self.ledger.read_bytes()
        stage = promote.stage_bytes

        def edit_during_stage(*args, **kwargs):
            staged = stage(*args, **kwargs)
            self.write(self.producer, "# newer program\n")
            return staged

        with mock.patch.object(promote, "stage_bytes", side_effect=edit_during_stage):
            self.assertEqual(1, invoke(promote, self.root, *self.correction())[0])
        self.assertEqual(previous, self.ledger.read_bytes())
        self.assertFalse(list(self.ledger.parent.glob(".clo-ledger-*")))

    def test_unchanged_producer_and_source_are_idempotent(self):
        self.assertEqual(0, self.add(self.producer)[0])
        prior = self.ledger.read_bytes()
        self.assertEqual(0, self.add(self.producer)[0])
        self.assertEqual(0, self.verify()[0])
        self.assertEqual(self.producer, self.active()["script"])
        self.assertEqual(prior, self.ledger.read_bytes())

    def test_legacy_promotion_is_readable_without_rewriting_it(self):
        digest = hashlib.sha256((self.root / self.source).read_bytes()).hexdigest()
        self.write("manuscript/tables/example.tex", "result A\n")
        self.ledger.write_text(
            "| date | status | target | source | script | commit | sha256 | reason |\n"
            "|---|---|---|---|---|---|---|---|\n"
            f"| 2020-01-01 | active | tables/example.tex | {self.source} | {self.producer} | "
            f"abc1234 | {digest} | Legacy fixture |\n"
        )
        prior = self.ledger.read_bytes()
        status, listing = invoke(promote, self.root, "list")
        self.assertEqual(0, status)
        self.assertIn("example.tex", listing)
        self.assertEqual(0, self.verify(strict=False)[0])
        status, message = self.verify()
        self.assertEqual(1, status)
        self.assertIn("NO-SCRIPT-HASH", message)
        self.assertEqual(prior, self.ledger.read_bytes())
        self.assertEqual(0, invoke(promote, self.root, *self.correction())[0])
        self.assertTrue(self.ledger.read_bytes().startswith(prior))
        self.assertEqual(0, self.verify()[0])

    def test_omitted_producer_blocks_strict_on_unchanged_bytes(self):
        self.assertEqual(0, self.add()[0])
        self.assertEqual(0, self.verify(strict=False)[0])
        status, output = self.verify()
        self.assertEqual(1, status)
        self.assertIn("NO-SCRIPT", output)

    def test_stale_source_blocks_strict_with_real_producer(self):
        self.assertEqual(0, self.add(self.producer)[0])
        prior = self.ledger.read_bytes()
        self.write(self.source, "later output\n")
        self.assertEqual(0, self.verify(strict=False)[0])
        status, output = self.verify()
        self.assertEqual(1, status)
        self.assertNotIn("NO-SCRIPT", output)
        self.assertIn("STALE", output)
        self.assertEqual(prior, self.ledger.read_bytes())
        self.assertEqual("result A\n", self.target.read_text())

    def test_replacement_with_explicit_new_producer_retains_history(self):
        self.assertEqual(0, self.add(self.producer)[0])
        prior = self.ledger.read_bytes()
        source = "explorations/b/output/tables/example.tex"
        self.write(source, "result B\n")
        self.write("scripts/new.py", "# Producer B\n")
        self.assertEqual(0, self.add("scripts/new.py", source=source, force=True)[0])
        self.assertTrue(self.ledger.read_bytes().startswith(prior))
        self.assertEqual("scripts/new.py", self.active()["script"])
        self.assertEqual(source, self.active()["source"])
        self.assertEqual(0, self.verify()[0])

    def test_out_of_scope_producer_path_is_refused_before_copy(self):
        prior = self.ledger.read_bytes()
        self.assertEqual(1, self.add("../outside.py")[0])
        self.assertEqual(prior, self.ledger.read_bytes())
        self.assertFalse(self.target.exists())

    def test_named_nonexistent_producer_cannot_pass_strict(self):
        status, _ = self.add("scripts/absent.py")
        if status == 1:  # Rejecting the operation at entry is also safe.
            self.assertFalse(self.target.exists())
            return
        self.assertEqual(0, status)
        self.assertEqual(1, self.verify()[0])

    def test_producer_removed_since_promotion_blocks_strict(self):
        self.assertEqual(0, self.add(self.producer)[0])
        prior = self.ledger.read_bytes()
        (self.root / self.producer).rename(self.root / "scripts/renamed.py")
        self.assertEqual(1, self.verify()[0])
        self.assertEqual(prior, self.ledger.read_bytes())

    def test_changed_producer_bytes_require_fresh_evidence(self):
        self.assertEqual(0, self.add(self.producer)[0])
        self.write(self.producer, "# Different program at the same path\n")
        self.assertEqual(1, self.verify()[0])

    def test_exploratory_producer_is_valid_for_work_but_not_submission(self):
        producer = "explorations/a/python/run.py"
        self.write(producer, "# Exploratory producer\n")
        self.assertEqual(0, self.add(producer)[0])
        self.assertEqual(0, self.verify(strict=False)[0])
        self.assertEqual(1, self.verify()[0])

    def test_identical_bytes_cannot_silently_discard_new_provenance(self):
        self.assertEqual(0, self.add()[0])
        prior = self.ledger.read_bytes()
        status, _ = self.add(self.producer)
        self.assertEqual("result A\n", self.target.read_text())
        if status == 1:  # A separate, explicit correction command may be required.
            self.assertEqual(prior, self.ledger.read_bytes())
            return
        self.assertEqual(0, status)
        self.assertTrue(self.ledger.read_bytes().startswith(prior))
        self.assertEqual(self.producer, self.active()["script"])

    def test_force_cannot_inherit_an_unrelated_producer(self):
        self.assertEqual(0, self.add(self.producer)[0])
        prior = self.ledger.read_bytes()
        source = "explorations/b/output/tables/example.tex"
        self.write(source, "result B\n")
        status, _ = self.add(source=source, force=True)
        if status == 1:
            self.assertEqual(prior, self.ledger.read_bytes())
            self.assertEqual("result A\n", self.target.read_text())
            return
        self.assertEqual(0, status)
        self.assertTrue(self.ledger.read_bytes().startswith(prior))
        self.assertEqual(source, self.active()["source"])
        self.assertFalse(self.active()["script"])
        self.assertEqual(1, self.verify()[0])


class SourceRegistrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "project"
        (self.root / "data/raw").mkdir(parents=True)
        self.ledger = self.root / "data/SOURCES.md"
        self.old = ("| source | origin | path / URL | acquired | sha256 (raw files) | license / access | note |\n"
                    "|---|---|---|---|---|---|---|\n"
                    "| previous | https://example.org/old | data/raw/old.csv | 2020-01-01 | "
                    + "a" * 64 + " | public | Legacy URL in origin |\n")
        self.ledger.write_text(self.old)
        self.source = self.root.parent / "incoming.csv"
        self.source.write_text("id,x\n1,0\n2,\n")
        self.url = "https://example.org/sample"
        self.args = ["add", str(self.source), "sample.csv", "--source-id", "sample",
                     "--source-url", self.url, "--license", "public", "--description", "origin=download. Test data"]
        status, output = invoke(ingest_raw, self.root, *self.args)
        self.assertEqual(0, status, output)

    def test_legacy_rows_and_hash_are_preserved_on_retry(self):
        ledger = self.ledger.read_text()
        self.assertTrue(ledger.startswith(self.old))
        self.assertIn(hashlib.sha256(self.source.read_bytes()).hexdigest(), ledger)
        self.assertIn(self.url, ledger)
        self.assertIn("data/raw/sample.csv", ledger)
        self.assertEqual(1, invoke(ingest_raw, self.root, *self.args)[0])
        self.assertEqual(ledger, self.ledger.read_text())
        self.assertEqual(self.source.read_bytes(), (self.root / "data/raw/sample.csv").read_bytes())

    def test_origin_category_and_locator_are_distinct(self):
        row = self.ledger.read_text().splitlines()[-1]
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        self.assertEqual("sample", cells[0])
        self.assertEqual("download", cells[1])
        self.assertIn(self.url, " ".join(cells[2:]))

    def test_origin_is_explicit_or_unknown_independent_of_url(self):
        for origin in ("restricted", "manual", None):
            args = self.args.copy()
            args[2] = f"{origin}.csv"
            args[-1] = "Private | sample"
            if origin:
                args.extend(["--origin", origin])
            self.assertEqual(0, invoke(ingest_raw, self.root, *args)[0])
            cells = [c.strip() for c in self.ledger.read_text().splitlines()[-1].strip("|").split("|")]
            self.assertEqual(len(ingest_raw.COLUMNS), len(cells))
            self.assertEqual((origin or "unknown", f"data/raw/{args[2]}", self.url), (cells[1], cells[2], cells[-1]))
        self.assertEqual(1, self.ledger.read_text().count("| source URL |"))

    def test_conflicting_origin_is_rejected_before_writing(self):
        args = self.args.copy()
        args[2] = "contradiction.csv"
        prior = self.ledger.read_bytes()
        with self.assertRaises(SystemExit):
            invoke(ingest_raw, self.root, *args, "--origin", "restricted")
        self.assertEqual(prior, self.ledger.read_bytes())
        self.assertFalse((self.root / "data/raw/contradiction.csv").exists())
