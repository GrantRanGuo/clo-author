"""Exercise shared deliverable formats and their consumers in disposable projects."""
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from framework.project_layout import DEFAULT
from framework.review_records import review_metadata
import generate_dashboard as dashboard
import generate_html_report as reports


def read(name):
    return (ROOT / "framework" / name).read_text(encoding="utf-8")


def explain_workflows():
    for path in ("framework/skills/explain/workflow.md", ".claude/skills/explain/SKILL.md",
                 ".agents/skills/explain/SKILL.md"):
        yield path, (ROOT / path).read_text(encoding="utf-8")


class DeliverableTests(unittest.TestCase):
    def test_bibliography_handoff_to_both_readers(self):
        registry = read("rules/permissions.md")
        path = "quality_reports/literature/{project}/annotated_bibliography.md"
        for source in (registry, read("skills/strategize/workflow.md"),
                       read("skills/review/templates/literature-review-6-categories.md")):
            self.assertIn(path, source)
        for source in (read("agents/librarian.md"), read("skills/discover/workflow.md")):
            self.assertIn("quality_reports/literature/{project}/", source)
            self.assertIn("annotated_bibliography.md", source)
            self.assertIn("templates/lit-review-entry.md", source)

        template = read("skills/discover/templates/lit-review-entry.md")
        header, entry = template.split("### ", 1)
        annotation = header.replace("[Category]", "Methods Papers")
        cases = (("A (2001)", "1 — Direct competitor", "CORE pending"),
                 ("B (2002)", "4 — Background", "UNVERIFIED"))
        for author, rank, status in cases:
            item = entry.replace("[Author (Year)]", author).replace("[number — named category]", rank)
            item = item.replace("[verification tier and status]", status)
            annotation += "### " + item.replace("[Short title]", "Synthetic study")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report = root / path.format(project="fixture")
            report.parent.mkdir(parents=True)
            report.write_text(annotation, encoding="utf-8")
            details = reports.parse_literature(annotation)
            panel = dashboard.scan_literature(root)
            self.assertEqual(panel["dir"], "quality_reports/literature/fixture")
            self.assertEqual(details["papers"], panel["papers"])
            self.assertEqual([("A (2001)", 1), ("B (2002)", 4)],
                             [(p["author_year"], p["proximity"]) for p in panel["papers"]])
            self.assertEqual({"Methods Papers"}, {p["category"] for p in panel["papers"]})

            html = reports.build_literature_html(details)
            for _, _, status in cases:
                self.assertIn(status, html)

    def test_strategy_coverage_and_remaining_issues_round_trip(self):
        template = read("skills/review/templates/causal-audit-4-phases.md")
        body = template.split("## Report Format", 1)[1].split("```markdown\n")[1].split("```")[0]
        body = re.sub(r"\*\*Overall assessment:\*\* .*", "**Overall assessment:** SOUND", body)
        body = re.sub(r"\*\*Pending or N/A:\*\* .*", "**Pending or N/A:** Awaiting sample roster", body)
        report = body.replace("[final / provisional]", "provisional")
        data = reports.parse_strategy_review(report)
        self.assertEqual(["2.1", "3.1", "4.1"],
                         [issue["id"] for phase in data["phases"] for issue in phase["issues"]])
        self.assertTrue(data["provisional"])
        self.assertEqual("SOUND", data["assessment"])
        html = reports.build_strategy_review_html(data)
        self.assertIn("SOUND (provisional)", html)
        self.assertNotIn('pill-pass">SOUND', html)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "quality_reports/strategy/fixture/strategy_review.md"
            path.parent.mkdir(parents=True)
            path.write_text(report)
            record, = dashboard.scan_quality_reports(root)[0]
            self.assertEqual(("strategy-review", "SOUND", True),
                             (record["type"], record["verdict"], record["provisional"]))

    def test_desk_review_does_not_supply_an_editorial_decision(self):
        template = read("skills/review/templates/disposition-pool.md")
        desk = template.split("## Desk assessment", 1)[1].split("```markdown\n")[1].split("```")[0]
        desk = desk.replace("[assessment and scope]", "Consider rejection")
        self.assertFalse(reports.parse_editorial_decision(desk)["decision"])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "quality_reports/reviews/desk_review.md"
            path.parent.mkdir(parents=True)
            path.write_text(desk)
            record, = dashboard.scan_quality_reports(root)[0]
            self.assertNotEqual("editorial", record["type"])

    def test_revision_tracker_covers_each_class_once(self):
        expected = ["NEW ANALYSIS", "CLARIFICATION", "REWRITE", "DISAGREE", "MINOR"]
        protocol = read("rules/revision.md")
        tracker = read("skills/revise/templates/response-tracker.md")
        self.assertCountEqual(expected, re.findall(r"^\| \*\*([A-Z ]+)\*\* \|", protocol, re.M))
        self.assertCountEqual(expected, re.findall(r"^\| ([A-Z ]+) \|", tracker, re.M))
        self.assertIn("framework/rules/revision.md", read("skills/revise/workflow.md"))

    def test_talk_has_one_fallback_matrix_and_six_review_categories(self):
        matrix = "skills/talk/templates/format-constraints.md"
        checklist = "skills/review/templates/talk-review-6-categories.md"
        self.assertEqual(["Job Market", "Seminar", "Short", "Lightning"],
                         re.findall(r"^\| ([^|]+) \| \d[^|]*min \|", read(matrix), re.M))
        for source in ("skills/talk/workflow.md", "agents/storyteller.md",
                       "agents/storyteller-critic.md", checklist):
            self.assertIn(matrix, read(source))
            self.assertNotRegex(read(source), r"(?im)^\| seminar \|")
        self.assertIn(checklist, read("skills/talk/workflow.md"))
        self.assertEqual(list("123456"), re.findall(r"^## (\d)\. ", read(checklist), re.M))
        self.assertIn("## 6. Paper-Type Coherence", read(checklist))

    def test_submission_uses_one_numbered_audit(self):
        path = "skills/submit/templates/audit-10-checks.md"
        checks = read(path)
        self.assertEqual(list(range(1, 11)), [int(n) for n in re.findall(r"^### (\d+)\. ", checks, re.M)])
        self.assertIn("python3 scripts/promote.py verify --strict", checks)
        for source in ("agents/verifier.md", "skills/submit/workflow.md"):
            self.assertIn(path, read(source))
            self.assertNotRegex(read(source), r"(?m)^(?:### )?10\. ")

    def test_exploration_reporting_depends_on_estimates_and_candidates_separately(self):
        rule = read("rules/explorations.md")
        lifecycle = rule.split("## 5.", 1)[1].split("## 6.", 1)[0]
        index = (ROOT / "scaffold/explorations/README.md").read_text(encoding="utf-8")
        for source in (lifecycle, index, read("skills/analyze/workflow.md")):
            with self.subTest(source=source[:45]):
                self.assertRegex(source, r"(?i)inspection or cleaning[^\n]*diagnostics[^\n]*reproduc")
                self.assertRegex(source, r"(?i)produces estimates[^\n]*results_summary\.md")
                self.assertRegex(source, r"Promotion Request table only for manuscript candidates")
                self.assertNotIn("**and a Promotion Request table**", source)
        self.assertIn("Result Sanity Checks", lifecycle)
        self.assertIn("without estimation", lifecycle)

    def test_exploration_templates_keep_proposals_separate_from_pi_authorization(self):
        template = (ROOT / "templates/exploration-readme.md").read_text(encoding="utf-8")
        for source in (template, read("skills/analyze/templates/results-summary.md")):
            with self.subTest(source=source[:45]):
                self.assertIn("only for manuscript candidates", source)
                self.assertIn("PI's specific authorization", source)
                self.assertIn("framework/rules/explorations.md", source)
                for column in ("Candidate", "Proposed target", "Producing script", "Why"):
                    self.assertIn("| " + column, source)
        self.assertNotIn("until the PI runs", template)

    def test_stata_promotion_reminder_reaches_both_proposal_forms_and_hosts(self):
        rule = read("rules/explorations.md").split("### Stata reminder at promotion", 1)[1].split("---", 1)[0]
        for term in ("actual sample keys", "full covariance", "column order", "advisory",
                     "**not run**", "**incomplete**", "**different**", "**match**"):
            self.assertIn(term, rule)
        proposals = [(ROOT / "templates/exploration-readme.md").read_text(),
                     read("skills/analyze/templates/results-summary.md")]
        workflows = [read("skills/promote/workflow.md")]
        for host in (".agents", ".claude"):
            skills = ROOT / host / "skills"
            proposals.append((skills / "analyze/templates/results-summary.md").read_text())
            workflows.append((skills / "promote/SKILL.md").read_text())
        for proposal in proposals:
            section = proposal.split("## Promotion ", 1)[1].split("\n## ", 1)[0]
            self.assertIn("clean up a separate replication copy", section)
            self.assertIn("request B1", section)
            self.assertIn("only on explicit request", section)
        for workflow in workflows:
            self.assertIn("tools stata-reproduce", workflow)
            self.assertIn("Run B1 only on explicit request", workflow)
            self.assertIn("wrapper", workflow)
            self.assertIn("Do not delay an authorized copy", workflow)

    def test_pipeline_examples_follow_the_language_policy(self):
        layout = read("rules/explorations.md")
        governance = (ROOT / "templates/constitutional-governance.md").read_text()
        for doc in (layout, governance):
            self.assertIn("stata/", doc)
            self.assertIn("python/", doc)
            self.assertIn("language-policy.md", doc)
        self.assertIn("scripts/stata/05_robustness.do", layout)
        self.assertIn("scripts/stata/", read("skills/write/templates/claim-source-map.md"))
        steps = read("skills/submit/templates/replication-readme.md")
        self.assertLess(steps.index("scripts/python/01_clean.py"), steps.index("scripts/stata/02_estimate.do"))
        scripts = "skills/analyze/templates/"
        python = read(scripts + "python-script-structure.py")
        stata = read(scripts + "stata-script-structure.do")
        supplement = read(scripts + "r-script-structure.R")
        self.assertIn("analysis_panel.dta", python)
        self.assertIn('use "data/cleaned/analysis_panel.dta"', stata)
        self.assertIn("figure_data.csv", supplement)
        self.assertIn("figure_data.csv", python)
        self.assertNotIn("library(fixest)", supplement)
        self.assertNotIn("reg_main.tex", supplement)

    def test_manual_lint_examples_match_actual_coverage(self):
        tools = read("skills/tools/workflow.md")
        examples = re.findall(r"`/tools lint (scripts/[\w/]+\.\w+)`", tools)
        self.assertIn("scripts/python/01_clean.py", examples)
        self.assertIn("scripts/stata/02_estimate.do", examples)
        self.assertIn("absolute paths", tools.split("### `/tools lint", 1)[1])
        with tempfile.TemporaryDirectory() as folder:
            for name in examples:
                path = Path(folder) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('"/home/example/input.csv"\n')
            result = subprocess.run(["bash", str(ROOT / "framework/runtime/lint-scripts.sh"), "scripts/"],
                                    cwd=folder, text=True, capture_output=True, check=True)
            for name in examples:
                self.assertIn(name, result.stdout)
            self.assertEqual(len(examples), result.stdout.count("Absolute path detected"))

    def test_tools_refusals_preserve_progress_without_workarounds(self):
        # A changed condition or an added exception can reverse an otherwise intact rule.
        expected = (
            "If the user declines an action or the host denies permission, stop that action "
            "and any steps that depend on it. Do not retry it, delegate it or use another route. "
            "Do not suggest changing permissions or completing the action manually, "
            "including running commands or pasting edits. "
            "Preserve completed work and continue independent authorized steps. "
            "Report verified results and what remains pending. "
            "Identify the denied action and target without inferring broader restrictions. "
            "If saving is denied, return the full requested draft in chat when permitted and label it unsaved."
        )
        for path in ("framework/skills/tools/workflow.md", ".claude/skills/tools/SKILL.md",
                     ".agents/skills/tools/SKILL.md"):
            with self.subTest(path=path):
                body = (ROOT / path).read_text(encoding="utf-8")
                intro, heading, _ = body.partition("## Subcommands")
                self.assertTrue(heading)
                refusal = intro.partition("## Permission refusals")[2].split("\n## ", 1)[0]
                self.assertEqual(expected, " ".join(refusal.split()))

    def test_tools_journal_preserves_per_event_score_evidence(self):
        for path, command in (("framework/skills/tools/workflow.md", "/tools"),
                              (".claude/skills/tools/SKILL.md", "/tools"),
                              (".agents/skills/tools/SKILL.md", "$tools")):
            with self.subTest(path=path):
                body = (ROOT / path).read_text(encoding="utf-8")
                heading = f"### `{command} journal`"
                self.assertIn(heading, body)
                journal = body.split(heading, 1)[1].split("\n### ", 1)[0]
                self.assertIn("saved timeline, any unsaved draft and the chat summary", journal)
                self.assertIn("“score unreported” when the source is silent", journal)
                self.assertIn("“no score issued” only when the source explicitly says so", journal)
                self.assertIn("Preserve narrower statements such as “no numerical score issued”", journal)
                self.assertIn("Copy reported scores and their scales exactly, including zero", journal)
                self.assertIn("pending decisions separately", journal)
                self.assertIn("every event it covers", journal)

    def test_cleanup_and_coherence_preserve_context(self):
        cleanup = read("skills/write/templates/cleanup-patterns.md")
        for term in ("book leverage", "may reflect", "mathematical definitions", "citations",
                     "author", "venue", "counting convention"):
            self.assertIn(term, cleanup.lower())
        self.assertNotIn("15--25 words", cleanup)
        workflow = read("skills/coherence/workflow.md")
        for field in ("hits.ai_vocabulary", "off_by", "null", "{}"):
            self.assertIn("`" + field + "`", workflow)
        self.assertIn("authorship", workflow)

    def test_coherence_guidance_distinguishes_chat_and_saved_report_details(self):
        for path in ("framework/skills/coherence/workflow.md", ".claude/skills/coherence/SKILL.md",
                     ".agents/skills/coherence/SKILL.md"):
            with self.subTest(path=path):
                body = (ROOT / path).read_text(encoding="utf-8")
                self.assertIn("`Read`", body)
                self.assertIn("`coverage.numerical.claims`", body)
                self.assertIn("`python3 scripts/paper_coherence.py --json`", body)
                self.assertIn("--json quality_reports/coherence.json --markdown quality_reports/coherence.md", body)

    def test_explain_checks_run_standalone_without_a_write_or_dispatch(self):
        command = "python3 scripts/explainer_status.py check <record> --script <path> --json"
        for path, body in explain_workflows():
            with self.subTest(path=path):
                routing, _, check = body.partition("## Check an existing record")
                self.assertIn("Do not delegate, write a draft or refresh", routing)
                self.assertEqual([command], re.findall(r"`(python3 [^`]+)`", check))
                self.assertIn("single standalone command", check)
                self.assertIn("exit status from the tool result", check)
                self.assertIn("Do not append `echo`", check)
                self.assertIn("report the check as pending", check)

    def test_explain_saves_wait_for_confirmation_and_report_partial_work(self):
        for path, body in explain_workflows():
            with self.subTest(path=path):
                routing, _, steps = body.partition("## Produce the explanation")
                self.assertIn("dispatch the installed `explainer` in the foreground", routing)
                self.assertIn("Honor a user request to work directly", routing)
                self.assertIn("coordinating session, including any spot-check", routing)
                self.assertIn("`Read`, `Glob` and `Grep`", routing)
                self.assertIn("Wait for a successful write result", routing)
                self.assertIn("request capture in a later message", routing)
                self.assertIn("If writing fails or is denied, stop before capture", routing)
                self.assertIn("keep the draft and report its path and the pending step", routing)
                self.assertIn("Do not retry a denied operation", routing)
                self.assertIn("contribution unknown in both the report and the reply", steps)
                self.assertIn("two complete project-relative paths on separate lines", steps)
                self.assertIn("`record` path for `evidence.json`", steps)
                self.assertIn("use its directory for `explanation.md`", steps)

    def test_writer_deductions_require_evidence_and_keep_optional_advice_separate(self):
        rubric = read("skills/review/config/scoring-rubrics.md").split("## Writer-Critic", 1)[1].split("\n## ", 1)[0]
        rows = [line for line in rubric.splitlines() if line.startswith("|") and "| -" in line]
        self.assertFalse(any(re.search(r"leverage|vocabulary|em dash|sentence length|word frequency|off_by",
                                       row, re.I) for row in rows))
        for issue, cost in (("Substantive tone mismatch", "-10"), ("Unsupported promotion", "-3"),
                            ("Filler or imprecise language", "-2"), ("abstract limit", "-3")):
            self.assertTrue(any(issue in row and "| " + cost in row for row in rows), issue)
        review = read("skills/review/templates/manuscript-review-8-categories.md")
        voice = review.split("## 7. Voice Fidelity", 1)[1].split("\n## ", 1)[0]
        for term in ("Journal of Finance", "N/A", "pending", "examples from both"):
            self.assertIn(term, voice)
        report = review.split("## Report Format", 1)[1].split("```markdown")[1].split("```")[0]
        writing = report.split("## Writing Quality", 1)[1].split("\n## ", 1)[0].lower()
        for field in ("location", "quote", "effect", "unscored"):
            self.assertIn(field, writing)

    def test_templates_do_not_attest_to_unverified_facts(self):
        path = "skills/write/templates/claim-source-map.md"
        self.assertIn(path, (ROOT / "templates/claim-source-map.md").read_text())
        self.assertNotIn("Verified by:** writer-critic", read(path))
        self.assertIn("verification pending", read(path))
        self.assertIn("Promotion record", read(path))
        self.assertIn("prior literature", read(path))
        letter = read("skills/submit/templates/cover-letter.tex")
        self.assertIn("Unconfirmed", letter)
        self.assertNotIn("is not under consideration", letter)

    def test_headline_appearances_extend_the_existing_claim_map(self):
        template = "skills/write/templates/claim-source-map.md"
        ordinary, detail = read(template).split("## Headline findings", 1)
        self.assertIn("| Claim | Manuscript location | Source and locator | Output locator | Promotion record |",
                      ordinary)
        self.assertIn("prior literature", ordinary)
        for field in ("ID and source revision", "Outcome, direction and reference group",
                      "Artifact revision and location", "Unit and conversion", "Decimal places",
                      "Expected from source", "As displayed"):
            self.assertIn(field, detail)
        for source in ("skills/review/templates/manuscript-review-8-categories.md",
                       "skills/review/templates/talk-review-6-categories.md"):
            self.assertIn(template, read(source))
            self.assertIn("Leave the source map unchanged", read(source))
        self.assertIn(template, read("skills/talk/workflow.md"))
        self.assertIn(template, read("agents/storyteller.md"))
        self.assertIn("templates/claim-source-map.md", read("skills/write/workflow.md"))
        self.assertIn("Every numerical claim", read("rules/content-invariants.md"))

        # Verify the worked example against the original proportion at each scale.
        example = next(line for line in detail.splitlines() if "half-up rounding" in line)
        exact, table, abstract, slide = map(Decimal, re.findall(r"\b\d+\.\d+\b", example))
        for actual, scale, digits in ((table, 1, 3), (abstract, 1, 2), (slide, 100, 2)):
            self.assertEqual(actual, (exact * scale).quantize(Decimal(1).scaleb(-digits),
                                                              rounding=ROUND_HALF_UP))
        self.assertNotEqual(abstract, table.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    def test_manuscript_and_talk_review_fields_round_trip(self):
        for name in ("talk-review-6-categories", "manuscript-review-8-categories"):
            template = read("skills/review/templates/" + name + ".md")
            report = template.split("## Report Format", 1)[1].split("```markdown")[1].split("```")[0]
            for status in ("final", "provisional"):
                with self.subTest(name=name, status=status):
                    filled = report
                    for label, value in (("Artifact / revision", "draft-v2"), ("Score", "92/100"),
                                         ("Score status", status), ("Pending or N/A", "None")):
                        field = "**" + label + ":** "
                        filled = re.sub("^" + re.escape(field) + r"\[.*?\]", field + value, filled, flags=re.M)
                    data = review_metadata(filled)
                    self.assertEqual(("draft-v2", 92, status == "provisional"),
                                     (data["revision"], data["score"], data["provisional"]))

    def require_tex(self, tools, resources):
        for name in ("pdflatex", "kpsewhich", *tools):
            if not shutil.which(name):
                self.skipTest("TeX integration requires " + name)
        for name in resources:
            if subprocess.run(["kpsewhich", name], stdout=subprocess.DEVNULL).returncode:
                self.skipTest("TeX integration requires " + name)

    def compile_fixture(self, directory, name, body):
        path = Path(directory) / (name + ".tex")
        path.write_text(body, encoding="utf-8")
        run = subprocess.run(["pdflatex", "-no-shell-escape", "-halt-on-error", "-interaction=nonstopmode",
                              path.name], cwd=directory, capture_output=True, text=True, timeout=60)
        self.assertEqual(0, run.returncode, run.stdout + run.stderr)
        return path.with_suffix(".pdf")

    def test_letter_templates_compile_with_unconfirmed_fields(self):
        self.require_tex((), ("letter.cls", "geometry.sty", "setspace.sty", "xcolor.sty", "hyperref.sty"))
        with tempfile.TemporaryDirectory() as directory:
            for mode, name in (("submit", "cover-letter"), ("revise", "response-letter")):
                with self.subTest(mode=mode):
                    body = read(f"skills/{mode}/templates/{name}.tex")
                    result = self.compile_fixture(directory, name, body)
                    self.assertGreater(result.stat().st_size, 0)

    def test_house_table_columns_render_only_the_cell_values(self):
        self.require_tex(("pdftotext",), ("array.sty",))
        rules = read("rules/working-paper-format.md")
        columns = "\n".join(line for line in rules.splitlines() if line.startswith(r"\newcolumntype"))
        body = (r"\documentclass{article}\usepackage{array}\pagestyle{empty}" + "\n" + columns + "\n"
                r"\begin{document}\begin{tabular}{L{2cm} C{2cm} R{2cm}}"
                r"Left & Center & Right \\\end{tabular}\end{document}")
        with tempfile.TemporaryDirectory() as directory:
            result = self.compile_fixture(directory, "columns", body)
            text = subprocess.check_output(["pdftotext", str(result), "-"], text=True)
            self.assertCountEqual(["Left", "Center", "Right"], text.split())

    def test_custom_bibliography_build(self):
        self.require_tex(("latexmk", "bibtex"), ("natbib.sty", "plainnat.bst"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            layout = dict(DEFAULT["manuscript"], directory="draft", main="article.tex",
                          bibliography="sources/journal.bib")
            (root / "project-layout.json").write_text(json.dumps(dict(DEFAULT, manuscript=layout)))
            source = root / layout["bibliography"]
            source.parent.mkdir()
            source.write_text("@article{fixture,author={Example, A.},title={Synthetic entry},"
                              "journal={Test venue},year={2000}}\n")
            draft = root / layout["directory"]
            draft.mkdir()
            (draft / "latexmkrc").write_text("$pdf_mode = 1;\n")
            (draft / "article.tex").write_text(
                r"\documentclass{article}\usepackage{natbib}\begin{document}"
                r"\citep{fixture}\bibliographystyle{plainnat}"
                r"\bibliography{../sources/journal}\end{document}" + "\n")
            cmd = [sys.executable, str(ROOT / "scripts/project_layout.py"), "--root", str(root)]
            paths = json.loads(subprocess.check_output(cmd + ["show"]))["paths"]
            self.assertEqual("sources/journal.bib", paths["bibliography"])
            run = subprocess.run(cmd + ["compile"], cwd=root, capture_output=True, text=True, timeout=60)
            self.assertEqual(0, run.returncode, run.stdout + run.stderr)
            self.assertGreater((draft / "article.pdf").stat().st_size, 0)
            self.assertIn("Synthetic entry", (draft / "article.bbl").read_text())
            self.assertNotRegex((draft / "article.log").read_text(), r"(?i)warning:.*undefined")
