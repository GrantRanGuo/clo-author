"""Behavioral regressions for advisory manuscript tools in disposable projects."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import paper_coherence as coherence
import style_metrics as style
import framework_package as package


class ManuscriptToolsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="clo manuscript checks ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.put("manuscript/main.tex", "\\begin{document}\nText.\n\\end{document}\n")

    def put(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def manuscript(self, prose, cells="Effect & -0.017 \\\\\n", table_env="tabular"):
        self.put("manuscript/main.tex", "\\begin{document}\n" + prose + "\n\n\\begin{table}\n\\caption{Estimates}\\label{tab:main}\n\\input{tables/results}\n\\end{table}\n\\end{document}\n")
        self.put("manuscript/tables/results.tex", "\\begin{" + table_env + "}{lr}\nVariable & Model \\\\\n" + cells + "\\end{" + table_env + "}\n")

    def scan(self, **kwargs):
        return coherence.scan(self.root, self.root / "manuscript/main.tex", **kwargs)

    def cli(self, script, *args):
        return subprocess.run([sys.executable, str(ROOT / "scripts" / script), "--root", str(self.root), *args], capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))

    def test_signed_values_and_rounding(self):
        self.manuscript(r"Table \ref{tab:main} reports 0.017 and -0.017.")
        nums = self.scan()["coverage"]["numerical"]
        self.assertEqual((2, 1, 1), (nums["compared"], nums["candidate_matches"], nums["unmatched"]))
        self.assertFalse(coherence.rounded_match("0.017", "-0.017"))
        self.assertTrue(coherence.rounded_match("-0.02", "-0.017"))
        self.assertTrue(coherence.rounded_match("1.24", "1.235"))
        self.assertFalse(coherence.rounded_match("-0.01", "-0.017"))

    def test_scaling_requires_explicit_table_declaration_and_percent_prose(self):
        self.manuscript(r"Table \ref{tab:main} reports -1.7 percentage points and -1.7.")
        self.assertEqual(0, self.scan()["coverage"]["numerical"]["candidate_matches"])
        nums = self.scan(proportion_labels=["tab:main"])["coverage"]["numerical"]
        self.assertEqual((1, 1), (nums["candidate_matches"], nums["unmatched"]))
        self.assertEqual(100, nums["claims"][0]["candidates"][0]["scale"])
        self.manuscript(r"Table \ref{tab:main} reports -1.7\%.")
        self.assertEqual(1, self.scan(proportion_labels=["tab:main"])["coverage"]["numerical"]["candidate_matches"])
        with self.assertRaisesRegex(ValueError, "labels not found"):
            self.scan(proportion_labels=["missing"])

    def test_kind_matching_does_not_use_standard_error_as_estimate(self):
        self.manuscript(r"Table \ref{tab:main} reports 0.017; standard error 0.017.", "Effect & 0.200 \\\\\n & (0.017) \\\\\n")
        nums = self.scan()["coverage"]["numerical"]
        self.assertEqual(["unmatched", "candidate_match"], [x["status"] for x in nums["claims"]])

    def test_spaced_minus_and_standard_error_labels_preserve_semantics(self):
        self.manuscript(r"Table \ref{tab:main} reports − 0.12.", "Effect & 0.12 \\\\\n")
        nums = self.scan()["coverage"]["numerical"]
        self.assertEqual("− 0.12", nums["claims"][0]["raw"])
        self.assertEqual(1, nums["unmatched"])
        self.manuscript(r"Table \ref{tab:main} reports 0.017; Std. Error 0.017.", "Std. Error & 0.017 \\\\\n")
        nums = self.scan()["coverage"]["numerical"]
        self.assertEqual(["unmatched", "candidate_match"], [x["status"] for x in nums["claims"]])
        self.manuscript(r"Table \ref{tab:main} reports \text{-}0.017.", "Effect & 0.017 \\\\\n")
        self.assertEqual("not_checked", self.scan()["coverage"]["numerical"]["claims"][0]["status"])
        self.manuscript(r"Table \ref{tab:main} reports $-$0.017.", "Effect & 0.017 \\\\\n")
        self.assertEqual("not_checked", self.scan()["coverage"]["numerical"]["claims"][0]["status"])

    def test_observation_counts_and_r_squared_are_not_estimates(self):
        self.manuscript(r"Table \ref{tab:main} reports 12,345 observations and R-squared 0.517; the effect is 0.517.", "Observations & 12,345 \\\\\nR-squared & 0.517 \\\\\n")
        claims = self.scan()["coverage"]["numerical"]["claims"]
        self.assertEqual(["count", "stat", "estimate"], [c["kind"] for c in claims])
        self.assertEqual(["candidate_match", "candidate_match", "unmatched"], [c["status"] for c in claims])

    def test_percent_cell_cannot_be_declared_a_proportion(self):
        self.manuscript(r"Table \ref{tab:main} reports 1.7 percent.", "Effect & 0.017\\% \\\\\n")
        with self.assertRaisesRegex(ValueError, "contradicts explicit percent"):
            self.scan(proportion_labels=["tab:main"])

    def test_unparsed_tables_and_missing_reference_are_explicit(self):
        self.manuscript(r"Table \ref{tab:main} reports 0.017.", table_env="tblr")
        report = self.scan()
        self.assertEqual(1, report["coverage"]["tables"]["unparsed"])
        self.assertEqual("not_checked", report["coverage"]["numerical"]["status"])
        self.assertEqual(1, report["coverage"]["numerical"]["not_checked"])
        self.manuscript("The estimate is 0.017.")
        self.assertIn("no explicit reference", self.scan()["coverage"]["numerical"]["claims"][0]["reason"])

    def test_partial_numeric_table_syntax(self):
        self.manuscript(r"Table \ref{tab:main} reports 0.017.", "A & 0.200 \\\\\nB & \\num{0.017} \\\\\n")
        report = self.scan()
        self.assertEqual(1, report["coverage"]["tables"]["partial"])
        self.assertEqual("partial", report["coverage"]["numerical"]["status"])
        self.assertEqual("not_checked", report["coverage"]["numerical"]["claims"][0]["status"])
        self.assertFalse(any(f["check"] == "numbers" for f in report["findings"]))

    def test_standalone_talltblr_reports_real_source_and_excludes_cells_in_both_tools(self):
        self.resources()
        source = "manuscript/main.tex"
        path = self.put(source, r"""\begin{document}
Table \ref{tab:main} reports 0.125.

\begin{talltblr}[
  caption = {Additionally, costs rose by 8.5 percent},
  label = {tab:main},
  note{*} = {Standard errors in parentheses.},
]{colspec = {lr}, rowsep = 4pt}
贷款 & 0.125\\
\end{talltblr}

Costs vary.
\end{document}
""")
        original = path.read_bytes()
        run = self.cli("paper_coherence.py", "--json", "--markdown", "quality_reports/check.md",
                       "--table1-treated-control", "--proportion-table", "tab:main")
        self.assertEqual(0, run.returncode, run.stderr)
        report = json.loads(run.stdout)
        coverage = report["coverage"]
        self.assertEqual("completed_advisory", report["status"])
        self.assertEqual("partial", coverage["source_graph"])
        self.assertEqual(dict(total=1, parsed=0, partial=0, unparsed=1), coverage["tables"])
        table, = report["tables"]
        self.assertEqual((source, 4, ["tab:main"], []),
                         (table["file"], table["line"], table["labels"], table["numbers"]))
        self.assertIsNone(table["unsupported_numeric_cells"])
        nums = coverage["numerical"]
        self.assertEqual(("not_checked", 0, 1), (nums["status"], nums["compared"], nums["not_checked"]))
        claim, = nums["claims"]
        self.assertEqual(("0.125", 2, "not_checked"), (claim["raw"], claim["line"], claim["status"]))
        self.assertIn("unparsed", claim["reason"])
        self.assertFalse(report["findings"])
        markdown = (self.root / "quality_reports/check.md").read_text()
        for term in ("manuscript/main.tex:4", "talltblr", "1 unparsed", "Table 1 convention not checked",
                     "manuscript/main.tex:2", "[not_checked]", "1 unchecked", claim["reason"]):
            self.assertIn(term, markdown)
        metrics = self.cli("style_metrics.py", source, "--json")
        self.assertEqual(0, metrics.returncode, metrics.stderr)
        style_report = json.loads(metrics.stdout)
        self.assertEqual(5, style_report["metrics"]["words"])
        self.assertEqual(2, style_report["metrics"]["sentences"])
        self.assertEqual({}, style_report["metrics"]["hits"]["ai_vocabulary"])
        for output in ("\n".join(style_report["gaps"]), self.cli("style_metrics.py", source).stdout):
            self.assertIn("manuscript/main.tex:4", output)
            self.assertIn("talltblr", output)
        self.assertEqual(original, path.read_bytes())

    def test_independent_tables_and_joint_references_in_scoped_prose(self):
        self.put("manuscript/main.tex", r"""\begin{document}
\input{sections/results}
\begin{table}\label{tab:ok}
\begin{tabular}{lr}Effect & 0.250\\\end{tabular}
\end{table}
\input{tables/other}
\end{document}""")
        self.put("manuscript/tables/other.tex", r"""% Included table
\begin {talltblr}[label=tab:other]{colspec={lr}}
Other & 0.725\\
\end {talltblr}""")
        section = "manuscript/sections/results.tex"
        self.put(section, r"""Table \ref{tab:ok} reports 0.250 and 0.850.

Table \ref{tab:other} reports 0.725.

Tables \cref{tab:ok,tab:other} report 0.250 and 0.725.
""")
        report = self.scan(scope=[section])
        coverage = report["coverage"]
        self.assertEqual(dict(total=2, parsed=1, partial=0, unparsed=1), coverage["tables"])
        self.assertEqual([], coverage["scoped_gaps"])
        gap, = coverage["global_gaps"]
        self.assertEqual(("manuscript/tables/other.tex", 2), (gap["file"], gap["line"]))
        self.assertIn("talltblr", gap["reason"])
        nums = coverage["numerical"]
        self.assertEqual(("partial", 2, 3), (nums["status"], nums["compared"], nums["not_checked"]))
        self.assertEqual(["candidate_match", "unmatched"] + ["not_checked"] * 3,
                         [c["status"] for c in nums["claims"]])
        self.assertEqual(["0.850"], [f["claim"] for f in report["findings"]])
        self.assertTrue(all(not c["candidates"] for c in nums["claims"][2:]))

    def test_mixed_panels_inside_one_float_withhold_claims_and_optional_table_check(self):
        self.put("manuscript/main.tex", r"""\begin{document}
Table \ref{main} reports 0.250 and 0.725.

\begin{table*}\label{main}
\begin{tabular}{lr}First & 0.250\\\end{tabular}
\input{tables/panel}
\end{table*}
\end{document}""")
        self.put("manuscript/tables/panel.tex", r"""% Another panel
\begin{talltblr}{lr}
Second & 0.725\\
\end{talltblr}""")
        report = self.scan(table1_treated_control=True)
        coverage = report["coverage"]
        self.assertEqual(dict(total=1, parsed=0, partial=1, unparsed=0), coverage["tables"])
        self.assertEqual(["0.250"], [n["raw"] for n in report["tables"][0]["numbers"]])
        self.assertEqual(0, coverage["numerical"]["compared"])
        self.assertEqual(2, coverage["numerical"]["not_checked"])
        self.assertFalse(report["findings"])
        markdown = coherence.markdown(report)
        for term in ("manuscript/tables/panel.tex:2", "talltblr", "partial", "Table 1 convention not checked"):
            self.assertIn(term, markdown)

    def test_table_family_boundaries_and_literal_label_options(self):
        for env in ("tblr", "longtblr", "talltblr"):
            with self.subTest(env=env):
                text = r"""\begin{document}
See \ref{real} and \ref{fake} for 0.200.

\begin{ENV}[caption={Sentence, label={fake}, [detail]},label={real}]{colspec={lr}}
Hidden & \begin{tabular}{lr}Inner & 0.200\\\end{tabular}\\
\end{ENV}

After.
\end{document}""".replace("ENV", env)
                self.put("manuscript/main.tex", text)
                report = self.scan()
                table, = report["tables"]
                self.assertEqual(("unparsed", ["real"], []), (table["status"], table["labels"], table["numbers"]))
                finding, = report["findings"]
                self.assertIn("fake", finding["message"])
                self.assertEqual(["See", "and", "for", "0.200", "After"], style.WORD.findall(style.prose_from_tex(text)))

    def test_unsupported_cells_cannot_supply_an_abstract_or_leak_past_an_unclosed_table(self):
        text = r"""\begin{document}
\begin{abstract}One sentence.
\begin{talltblr}{lr}More words here & 0.125\\\end{talltblr}
\end{abstract}
\begin{talltblr}{lr}Additional words & 0.225\\
\end{document}"""
        path = self.put("manuscript/main.tex", text)
        report = self.scan(abstract_limit=2)
        self.assertFalse(report["findings"])
        self.assertEqual(0, report["coverage"]["numerical"]["detected_candidates"])
        self.assertTrue(any("unclosed" in g["reason"] and "talltblr" in g["reason"]
                            for g in report["coverage"]["global_gaps"]))
        measured = style.measure([path], self.root)
        self.assertEqual(2, measured["metrics"]["words"])
        self.assertTrue(any("unclosed" in g and "talltblr" in g for g in measured["gaps"]))

    def test_table_examples_do_not_create_labels_or_coverage_gaps(self):
        text = r"""\begin{document}
% \begin{talltblr}[label={fake}]{lr}Comment & 0.225\\
\verb|\begin{talltblr}|
\begin{verbatim}
\begin{talltblr}[label={fake}]{lr}Sample & 0.250\\\end{talltblr}
\end{verbatim}
See \ref{fake}.
\end{document}"""
        self.put("manuscript/main.tex", text)
        report = self.scan()
        self.assertEqual([], report["tables"])
        self.assertEqual([], report["coverage"]["global_gaps"])
        self.assertEqual(["references"], [f["check"] for f in report["findings"]])
        self.assertEqual(["See"], style.WORD.findall(style.prose_from_tex(text)))

    def test_duplicate_option_label_reports_its_line_and_cannot_supply_a_match(self):
        self.put("manuscript/main.tex", r"""\begin{document}
Table \ref{tab:key} reports 0.125.

\begin{table}\label{tab:key}\begin{tabular}{lr}A & 0.125\\\end{tabular}\end{table}
\input{tables/other}
\end{document}""")
        self.put("manuscript/tables/other.tex", r"""\begin{talltblr}[
caption = {Other results},
label = {tab:key}
]{colspec = {lr}}
B & 0.150\\
\end{talltblr}""")
        report = self.scan()
        finding, = report["findings"]
        self.assertEqual(("labels", "manuscript/tables/other.tex", 3),
                         (finding["check"], finding["file"], finding["line"]))
        claim, = report["coverage"]["numerical"]["claims"]
        self.assertEqual("not_checked", claim["status"])
        self.assertIn("ambiguous", claim["reason"])

    def test_inline_tables_and_leading_decimal(self):
        self.put("manuscript/main.tex", r"\begin{document}Table \ref{t} reports -.017." + "\n\n" + r"\begin{table}\label{t}\begin{tabular}{lr}Effect & -.017\\\end{tabular}\end{table}\end{document}")
        self.assertEqual(1, self.scan()["coverage"]["numerical"]["candidate_matches"])

    def test_claims_in_scalar_math_but_not_equations(self):
        self.manuscript(r"Table \ref{tab:main} reports $-0.017$ and \(-0.017\). Formula $x = 2.34$." + "\n" + r"\begin{equation}x = 3.45\end{equation}")
        nums = self.scan()["coverage"]["numerical"]
        self.assertEqual((2, 2), (nums["detected_candidates"], nums["candidate_matches"]))

    def test_derived_and_threshold_claims_not_comparisons(self):
        self.manuscript(r"Table \ref{tab:main} reports about 0.017 and values above 0.020.")
        nums = self.scan()["coverage"]["numerical"]
        self.assertEqual((0, 2), (nums["compared"], nums["not_checked"]))

    def test_broken_links_citations_and_inputs(self):
        self.put("manuscript/main.tex", r"\begin{document}\ref{missing}\cite{present,absent}\input{lost}\includegraphics{lost}\bibliography{references}\end{document}")
        self.put("manuscript/references.bib", "@article{present, title={Present}}\n")
        report = self.scan()
        checks = [f["check"] for f in report["findings"]]
        for check in ("references", "citations", "input", "graphics"):
            self.assertIn(check, checks)
        self.assertEqual(1, checks.count("citations"))
        result = self.cli("paper_coherence.py", "--json")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("completed_advisory", json.loads(result.stdout)["status"])

    def test_unrelated_bibliography_cannot_fill_missing_declared_keys(self):
        self.put("manuscript/main.tex", r"\begin{document}\cite{orphan}\bibliography{missing}\end{document}")
        self.put("unrelated.bib", "@article{orphan, title={Not declared}}")
        report = self.scan()
        self.assertTrue(any(f["check"] == "citations" for f in report["findings"]))
        self.assertNotIn("unrelated.bib", report["sources"])

    def test_comments_verbatim_definitions_do_not_create_phantom_refs(self):
        self.put("manuscript/main.tex", "\\newcommand{\\fake}{\\ref{phantom}}\n\\begin{document}\n% \\ref{comment}\n\\begin{verbatim}\\ref{example}\\end{verbatim}\nReal text.\\end{document}")
        report = self.scan()
        self.assertFalse(report["findings"])
        self.assertEqual("partial", report["coverage"]["source_graph"])

    def test_percent_comments_and_verbatim_follow_source_order(self):
        self.put("manuscript/main.tex", "\\begin{document}\n5\\%. % \\input{commented}\\ref{phantom}\n\\verb|100%| Real prose.\n% \\begin{verbatim}\n\\ref{real_missing}\n\\end{document}\n")
        report = self.scan()
        self.assertEqual(["references"], [f["check"] for f in report["findings"]])
        self.assertIn("real_missing", report["findings"][0]["message"])
        self.assertIn("Real prose.", style.prose_from_tex((self.root / "manuscript/main.tex").read_text()))
        self.assertNotIn("phantom", coherence.source_text("5\\%. % \\ref{phantom}"))
        self.assertNotIn("comment", coherence.strip_comments("\\\\% comment"))

    def test_malformed_and_nested_inputs_have_explicit_gaps(self):
        for command in (r"\input{missing", r"\input{\jobname{suffix}}", r"\input missing"):
            self.put("manuscript/main.tex", "\\begin{document}\n" + command + "\n\\end{document}")
            report = self.scan()
            self.assertEqual("partial", report["coverage"]["source_graph"])
            self.assertTrue(any("include" in g["reason"] for g in report["coverage"]["global_gaps"]))

    def test_fraction_interval_multicolumn_cells_reduce_coverage(self):
        for cells in ("Effect & 0.200 \\\\\nB & 1/2 \\\\\n", "Effect & 0.200 \\\\\nB & [0.3, 0.6] \\\\\n", "Effect & 0.200 \\\\\n\\multicolumn{2}{c}{0.300} \\\\\n"):
            self.manuscript(r"Table \ref{tab:main} reports 0.200.", cells)
            report = self.scan()
            self.assertEqual(1, report["coverage"]["tables"]["partial"])
            self.assertEqual("partial", report["coverage"]["numerical"]["status"])

    def test_end_document_and_unclosed_verbatim_coverage(self):
        self.put("manuscript/main.tex", r"\begin{document}Real prose.\end{document}\ref{unused}\input{unused}")
        self.assertFalse(self.scan()["findings"])
        self.assertEqual("Real prose.", style.prose_from_tex((self.root / "manuscript/main.tex").read_text()))
        self.put("manuscript/main.tex", "\\begin{document}\n\\verb|unfinished\nReal prose.\\end{document}")
        self.assertTrue(any("unclosed inline" in g["reason"] for g in self.scan()["coverage"]["global_gaps"]))

    def test_cycles_dynamic_inputs_and_unbalanced_environments(self):
        self.put("manuscript/main.tex", r"\begin{document}\input{main}\input{\generated}\begin{table}\end{document}")
        gaps = self.scan()["coverage"]["global_gaps"]
        self.assertTrue(any("cyclic" in g["reason"] for g in gaps))
        self.assertTrue(any("dynamic" in g["reason"] for g in gaps))
        self.assertTrue(any("unclosed" in g["reason"] for g in gaps))

    def test_scope_is_reachable_and_global_definitions_remain_available(self):
        self.put("manuscript/main.tex", r"\begin{document}\label{global}\input{sections/a}\input{sections/b}\end{document}")
        self.put("manuscript/sections/a.tex", "\\ref{global}\n\\ref{missing_a}")
        self.put("manuscript/sections/b.tex", "\\ref{missing_b}")
        report = self.scan(scope=["manuscript/sections/a.tex"])
        self.assertEqual(1, len(report["findings"]))
        self.assertEqual(2, report["findings"][0]["line"])
        self.assertIn("missing_a", report["findings"][0]["message"])
        with self.assertRaisesRegex(ValueError, "not a reachable"):
            self.scan(scope=["missing.tex"])

    def test_duplicate_table_labels_are_not_candidates(self):
        self.manuscript(r"Table \ref{tab:main} reports -0.017.")
        path = self.root / "manuscript/main.tex"
        path.write_text(path.read_text().replace(r"\end{document}", r"\begin{table}\label{tab:main}\begin{tabular}{lr}A & -0.017\\\end{tabular}\end{table}\end{document}"))
        report = self.scan()
        self.assertTrue(any(f["check"] == "labels" for f in report["findings"]))
        self.assertEqual("not_checked", report["coverage"]["numerical"]["status"])

    def test_house_style_is_opt_in_and_abstract_limit_configurable(self):
        self.manuscript("\\begin{abstract}One two three four.\\end{abstract}", "Variable & 0.017 & 0.02 \\\\\n")
        self.assertFalse(any(f["check"] == "optional_table1" for f in self.scan()["findings"]))
        report = self.scan(table1_treated_control=True, abstract_limit=3)
        self.assertIn("optional_table1", [f["check"] for f in report["findings"]])
        self.assertIn("abstract_length", [f["check"] for f in report["findings"]])
        self.assertNotIn("abstract_length", [f["check"] for f in self.scan(abstract_limit=0)["findings"]])

    def test_missing_empty_invalid_encoding_and_unsupported_flags_fail_explicitly(self):
        for args in (("--main", "missing.tex"), ("--strict",), ("--fix",), ("--abstract-limit", "-1")):
            self.assertEqual(2, self.cli("paper_coherence.py", *args).returncode)
        self.put("manuscript/main.tex", "")
        self.assertEqual(2, self.cli("paper_coherence.py").returncode)
        (self.root / "manuscript/main.tex").write_bytes(b"\xff")
        self.assertEqual(2, self.cli("paper_coherence.py").returncode)

    def test_saved_json_preserves_chat_claim_values_locations_and_status(self):
        source = "manuscript/main.tex"
        self.put(source, r"""\begin{document}
Table \ref{tab:main} reports 0.042.

Table \ref{tab:other} reports 0.186.

\begin{table}\label{tab:main}
\begin{tabular}{lr}Return & 0.042\\\end{tabular}
\end{table}
\begin{talltblr}[label=tab:other]{colspec={lr}}
Return & 0.186\\
\end{talltblr}
\end{document}""")
        chat = self.cli("paper_coherence.py", "--json")
        self.assertEqual(0, chat.returncode, chat.stderr)
        reports = self.root / "quality_reports"
        self.assertFalse(reports.exists())

        saved = self.cli("paper_coherence.py", "--json", "quality_reports/coherence.json",
                         "--markdown", "quality_reports/coherence.md")
        self.assertEqual(0, saved.returncode, saved.stderr)
        report = json.loads((reports / "coherence.json").read_text(encoding="utf-8"))
        self.assertEqual(json.loads(chat.stdout), report)
        self.assertTrue((reports / "coherence.md").is_file())
        claims = report["coverage"]["numerical"]["claims"]
        self.assertEqual([("0.042", source, 2, "candidate_match"), ("0.186", source, 4, "not_checked")],
                         [(c["raw"], c["file"], c["line"], c["status"]) for c in claims])

    def test_report_paths_cannot_overwrite_sources_or_escape_reports(self):
        original = (self.root / "manuscript/main.tex").read_bytes()
        for target in ("manuscript/main.tex", "../elsewhere.json", "quality_reports/../../elsewhere.json"):
            result = self.cli("paper_coherence.py", "--json", target)
            self.assertEqual(2, result.returncode, result.stdout)
        self.assertEqual(original, (self.root / "manuscript/main.tex").read_bytes())
        (self.root / "quality_reports").mkdir()
        (self.root / "quality_reports/link.json").symlink_to(self.root / "manuscript/main.tex")
        self.assertEqual(2, self.cli("paper_coherence.py", "--json", "quality_reports/link.json").returncode)
        # Validate every destination before writing the first one.
        self.assertEqual(2, self.cli("paper_coherence.py", "--json", "quality_reports/good.json", "--markdown", "README.md").returncode)
        self.assertFalse((self.root / "quality_reports/good.json").exists())
        self.assertEqual(0, self.cli("paper_coherence.py", "--json", "quality_reports/good.json", "--markdown", "quality_reports/good.md").returncode)
        self.assertEqual("completed_advisory", json.loads((self.root / "quality_reports/good.json").read_text())["status"])

    def test_external_symlink_sources_not_read(self):
        with tempfile.TemporaryDirectory() as outside:
            secret = Path(outside) / "external.tex"
            secret.write_text(r"\label{external}")
            (self.root / "manuscript/linked.tex").symlink_to(secret)
            self.put("manuscript/main.tex", r"\begin{document}\input{linked}\end{document}")
            report = self.scan()
            self.assertNotIn("manuscript/linked.tex", report["sources"])
            self.assertTrue(report["coverage"]["global_gaps"])
            self.assertEqual(2, self.cli("style_metrics.py", "manuscript").returncode)

    def test_alternate_manuscript_path_and_help(self):
        self.put("paper/draft.tex", r"\begin{document}Text.\end{document}")
        result = self.cli("paper_coherence.py", "--paper", "paper", "--main", "draft.tex", "--json")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("paper/draft.tex", json.loads(result.stdout)["main"])
        for script in ("paper_coherence.py", "style_metrics.py"):
            self.assertEqual(0, self.cli(script, "--help").returncode)

    def resources(self):
        for name in (style.PATTERNS, style.STYLE_GUIDE):
            self.put(name, (ROOT / name).read_text())

    def test_style_canonical_lists_short_sentences_and_missing_calibration(self):
        self.resources()
        self.put("manuscript/sections/a.tex", "We agree. Yes. Additionally, it is worth noting this result may change.")
        self.put(".claude/skills/write/templates/cleanup-patterns.md", "**AI vocabulary** -- changed")
        result = self.cli("style_metrics.py", "manuscript", "--json")
        self.assertEqual(0, result.returncode, result.stderr)
        report = json.loads(result.stdout)
        metrics = report["metrics"]
        self.assertEqual(12, metrics["words"])
        self.assertEqual(3, metrics["sentences"])
        self.assertEqual({"additionally": 1}, metrics["hits"]["ai_vocabulary"])
        self.assertIn("it is worth noting", metrics["hits"]["filler"])
        self.assertEqual({}, metrics["hits"]["stacked_hedging"])
        self.assertIsNone(metrics["sentence_length"]["style_guide_median"])
        self.assertEqual(["manuscript/sections/a.tex"], report["files"])

    def test_style_missing_resources_not_zero_counts(self):
        report = style.measure([self.root / "manuscript/main.tex"], self.root)
        self.assertTrue(all(value is None for value in report["metrics"]["hits"].values()))
        self.assertIsNone(report["metrics"]["sentence_length"]["off_by"])
        self.assertTrue(report["gaps"])
        self.put(style.PATTERNS, "**Excessive hedging** -- no quoted list\n")
        report = style.measure([self.root / "manuscript/main.tex"], self.root)
        self.assertIsNone(report["metrics"]["hits"]["stacked_hedging"])

    def test_style_technical_repetition_and_uncertainty_are_descriptive(self):
        self.resources()
        prose = ("Book leverage is debt divided by assets. Market leverage uses equity market value. "
                 "Higher leverage may limit investment.")
        source = self.put("manuscript/main.tex", prose)
        guide = self.put(style.STYLE_GUIDE, "| Median sentence length (words) | 18 | Corpus |\n")
        before = (source.read_bytes(), guide.read_bytes())
        result = self.cli("style_metrics.py", "manuscript", "--json")
        self.assertEqual(0, result.returncode, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual((1, "completed_advisory"), (report["schema_version"], report["status"]))
        self.assertNotIn("score", report)
        metrics = report["metrics"]
        self.assertEqual({"ai_vocabulary": {"leverage": 3}, "stacked_hedging": {}, "filler": {}},
                         metrics["hits"])
        lengths = metrics["sentence_length"]
        self.assertEqual((6, 18, -12), (lengths["median"], lengths["style_guide_median"], lengths["off_by"]))
        self.assertFalse(report["gaps"])
        rendered = self.cli("style_metrics.py", "manuscript").stdout
        self.assertIn("Vocabulary matches", rendered)
        self.assertIn("leverage", rendered)
        self.assertNotIn("ai_vocabulary", rendered)
        self.assertNotIn("off_by", rendered)
        self.assertIn("No automatic deductions", rendered)
        self.assertEqual(before, (source.read_bytes(), guide.read_bytes()))

    def test_style_phrases_stop_at_files_and_paragraphs_but_allow_line_wraps(self):
        self.resources()
        first = self.put("a.tex", "It is worth")
        second = self.put("b.tex", "noting the source.")
        for files in ([first, second], [self.put("c.tex", "It is worth\n \nnoting the source.")],
                      [self.put("split.tex", r"It is worth\par noting the source.")]):
            with self.subTest(files=files):
                metrics = style.measure(files, self.root)["metrics"]
                self.assertEqual({}, metrics["hits"]["filler"])
                self.assertEqual(2, metrics["sentences"])
        wrapped = self.put("d.tex", "It is worth\nnoting the source. It may potentially be the case that firms are leveraged.")
        hits = style.measure([wrapped], self.root)["metrics"]["hits"]
        self.assertEqual({"it is worth noting": 1}, hits["filler"])
        self.assertEqual({"it may potentially be the case that": 1}, hits["stacked_hedging"])
        self.assertEqual({}, hits["ai_vocabulary"])

    def test_style_partial_lists_are_unavailable_independently(self):
        self.resources()
        source = self.put("a.tex", "Leverage may change.")
        self.put(style.PATTERNS, '**AI vocabulary** -- \n## Filler Phrases\n- "arguably"\n'
                  '## More\n**Excessive hedging** -- "..."\n')
        report = style.measure([source], self.root)
        self.assertEqual({"ai_vocabulary": None, "stacked_hedging": None, "filler": {}},
                         report["metrics"]["hits"])
        self.assertEqual(2, len(report["gaps"]))
        self.put(style.PATTERNS, '**AI vocabulary** -- leverage\n**Meta-commentary** -- "We now turn to..."\n'
                  '**Excessive hedging** -- "it may potentially be the case that..."\n')
        report = style.measure([source], self.root)
        self.assertEqual({"ai_vocabulary": {"leverage": 1}, "stacked_hedging": {}, "filler": None},
                         report["metrics"]["hits"])
        self.assertIn("filler", " ".join(report["gaps"]).lower())
        self.assertIn("not checked", style.render(report))

    def test_style_guide_only_compares_an_active_unambiguous_median(self):
        self.resources()
        source = self.put("a.tex", "We agree.")
        row = "| Median sentence length (words) | {} | Corpus |\n"
        comment = "<!--\n" + row.format(18) + "-->\n"
        example = "```markdown\n" + row.format(18) + "```\n"
        for guide in (comment, example, "Use the first person.\n", row.format("[e.g., 18]"),
                      row.format(18) + row.format(23), row.format(0), row.format("9" * 400)):
            with self.subTest(guide=guide):
                self.put(style.STYLE_GUIDE, guide)
                report = style.measure([source], self.root)
                self.assertEqual("not_set", report["resources"][style.STYLE_GUIDE]["calibration"])
                lengths = report["metrics"]["sentence_length"]
                self.assertIsNone(lengths["style_guide_median"])
                self.assertIsNone(lengths["off_by"])
        self.put(style.STYLE_GUIDE, comment + row.format(18.5))
        report = style.measure([source], self.root)
        self.assertEqual("set", report["resources"][style.STYLE_GUIDE]["calibration"])
        self.assertEqual(-16.5, report["metrics"]["sentence_length"]["off_by"])

    def test_style_non_english_suppresses_metrics(self):
        self.resources()
        self.put("manuscript/zh.tex", "本文研究金融中介。This is mixed prose.")
        for language in ("auto", "en"):
            result = self.cli("style_metrics.py", "manuscript/zh.tex", "--language", language, "--json")
            self.assertEqual(0, result.returncode)
            report = json.loads(result.stdout)
            self.assertEqual("unsupported_or_mixed", report["language"])
            self.assertIsNone(report["metrics"])
        result = self.cli("style_metrics.py", "manuscript/main.tex", "--language", "other", "--json")
        self.assertIsNone(json.loads(result.stdout)["metrics"])

    def test_style_excludes_preamble_floats_math_and_citations(self):
        text = r"\documentclass{article}\title{Not prose}\begin{document}We agree.\cite{longkey}\begin{table}Not prose 42\end{table}$x=42$\end{document}"
        prose = style.prose_from_tex(text)
        self.assertEqual(["We", "agree"], style.WORD.findall(prose))

    def test_new_distribution_contains_tools_resources_and_workflow(self):
        files = package.load_release(ROOT)
        for name in ("scripts/paper_coherence.py", "scripts/style_metrics.py", style.PATTERNS, style.STYLE_GUIDE,
                     "framework/skills/coherence/workflow.md", "framework/third_party/clo-author/LICENSE"):
            self.assertIn(name, files)
        # Old schema-2 packages are still allowed to omit newly optional tools.
        for name, item in files.items():
            package.put(self.root, name, item)
        manifest_path = self.root / "framework/distribution.json"
        manifest = json.loads(manifest_path.read_text())
        for name in ("scripts/paper_coherence.py", "scripts/style_metrics.py"):
            manifest["managed"].remove(name)
            (self.root / name).unlink()
        manifest_path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(package.PackageError, "Required runtime dependency omitted"):
            package.load_release(self.root)
        # A real pre-coherence package has no workflow that promises these tools.
        (self.root / "framework/skills/coherence/workflow.md").unlink()
        manifest["managed"].remove("framework/skills/coherence/workflow.md")
        manifest.update(schema_version=2, exclude=[])
        manifest_path.write_text(json.dumps(manifest))
        registration = self.root / "framework/manifest.json"
        prior = json.loads(registration.read_text())
        prior["skills"] = [s for s in prior["skills"] if s["name"] != "coherence"]
        registration.write_text(json.dumps(prior))
        self.assertNotIn("scripts/paper_coherence.py", package.load_release(self.root, baseline=True))


if __name__ == "__main__":
    unittest.main()
