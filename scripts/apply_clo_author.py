#!/usr/bin/env python3
"""Plan, install, migrate, inspect, or update a local clo-author project.

Python 3.9+, standard library, POSIX. No network, Git writes, or host invocation.
"""

import argparse
from datetime import date
import difflib
import json
from pathlib import Path
import re
import sys
import tempfile

# Running status from the installed project must leave even an uncached
# checkout unchanged. Set this before importing any of the project's modules.
if __name__ == "__main__":
    sys.dont_write_bytecode = True

import claude_hook_overlaps as claude_hooks
import framework_package as pkg
import project_integration as integration
import upgrade_project as upgrade
from framework import research_scaffold as research
from framework import research_transaction as research_tx
from framework.project_layout import Layout, decode

HOST_CONFIGS = (".claude/settings.json", ".codex/hooks.json")


def merge_hooks(local, incoming):
    """Add missing declarations; preserve unrelated keys and disabled commands."""
    value = pkg.strict_json(local)
    pkg.validate_hook_shape(value)
    wanted = pkg.validate_hook_shape(pkg.strict_json(incoming))
    events = value.setdefault("hooks", {})
    if not isinstance(events, dict):
        raise pkg.PackageError("Existing hooks must be an object; prepare a configuration merge")
    for event, additions in wanted.items():
        entries = events.setdefault(event, [])
        if not isinstance(entries, list):
            raise pkg.PackageError("Existing hook event must contain a list: " + event)
        for entry in entries:
            if (not isinstance(entry, dict) or not isinstance(entry.get("hooks"), list)
                    or any(not isinstance(command, dict) for command in entry["hooks"])):
                raise pkg.PackageError("Unsupported existing hook declaration: " + event)
        for addition in additions:
            context = {k: v for k, v in addition.items() if k != "hooks"}
            matching = [e for e in entries if {k: v for k, v in e.items() if k != "hooks"} == context]
            # A changed matcher or entry/command disabled flag is local intent.
            # Do not reactivate the command by adding it under a broader matcher.
            commands = [c for e in entries for c in e["hooks"]]
            missing = [c for c in addition["hooks"] if not any(
                c.get("type") == old.get("type") and c.get("command") == old.get("command")
                for old in commands) and not claude_hooks.replaces_disabled_wrapper(event, c, entries)]
            if missing:
                if matching:
                    matching[0]["hooks"].extend(missing)
                else:
                    entries.append(dict(context, hooks=missing))
    # Preserve exact bytes when no semantic addition is necessary.
    return local if value == pkg.strict_json(local) else pkg.json_bytes(value)


def identity(path):
    if not path.exists():
        return None
    stat = path.stat()
    return {"device": stat.st_dev, "inode": stat.st_ino, "mode": stat.st_mode & 0o777}


def legacy_layout(project):
    anchors = ("CLAUDE.md", ".claude/rules/workflow.md", ".claude/rules/agents.md",
               ".claude/skills/new-project/SKILL.md")
    return all(pkg.safe(project, p).is_file() for p in anchors)


def legacy_provenance(project):
    """Recognize historical provenance without treating it as a file baseline."""
    path = pkg.safe(project, ".clo-author.json")
    if not path.exists():
        return None
    raw = path.read_bytes()
    record = pkg.strict_json(raw)
    required = {"scaffolded_from", "clo_author_commit", "clo_author_commit_date",
                "scaffolded_on", "project_name"}
    if not required <= record.keys() or record.keys() - required - {"note"}:
        return None
    for field, value in record.items():
        if not isinstance(value, str):
            return None
        pkg.text_field(value, "Legacy provenance " + field)
    if not re.fullmatch(r"[0-9a-fA-F]{7,40}", record["clo_author_commit"]):
        return None
    for field in ("clo_author_commit_date", "scaffolded_on"):
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", record[field]):
            return None
        try:
            date.fromisoformat(record[field])
        except ValueError:
            return None
    return {"record": record, "sha256": pkg.digest(raw), "verified_baseline": False}


def shared_layout(project):
    path = pkg.safe(project, "framework/manifest.json")
    if not path.is_file():
        return False
    try:
        value = pkg.strict_json(path.read_bytes())
    except (ValueError, pkg.PackageError):
        return False
    return (isinstance(value.get("template_version"), str)
            and isinstance(value.get("skills"), list)
            and isinstance(value.get("agents"), list))


def classify(project, baseline=None, intent=None):
    if not project.exists():
        return "new"
    if not project.is_dir():
        raise pkg.PackageError("Project destination must be a directory")
    if not any(project.iterdir()):
        return "new"
    research_tx.mirror_path(project)
    journals = pkg.safe(project, ".clo-author/upgrades")
    rolled_back_new = False
    if journals.exists():
        for path in journals.glob("*/journal.json"):
            state = pkg.adapters.read_json(pkg.safe(project, path.relative_to(project).as_posix()))
            if state.get("status") in ("prepared", "recovery-required", "rolling-back"):
                raise pkg.PackageError("Inspect/roll back the unfinished transaction: " + path.parent.name)
            rolled_back_new |= state.get("operation") == "new" and state.get("status") == "rolled-back"
    baseline_path = pkg.safe(project, ".clo-author/baseline")
    baseline_content = baseline_path.exists() and (
        not baseline_path.is_dir() or any(baseline_path.iterdir()))
    if (pkg.safe(project, ".clo-author.json").exists() and baseline is None
            and not baseline_content
            and not pkg.safe(project, "framework/manifest.json").exists()
            and not pkg.safe(project, "framework/generated-manifest.json").exists()
            and legacy_provenance(project) is not None and legacy_layout(project)):
        return "migrate"
    if (pkg.safe(project, ".clo-author.json").exists() or baseline_content
            or shared_layout(project) or baseline is not None):
        upgrade.read_metadata(project, baseline)
        return "upgrade"
    # Transaction setup may fail before it can record a journal. With no user
    # files left, recovery artifacts/empty directories still describe creation.
    # Never search a populated research tree for installation debris. Only a
    # failed creation or a directory containing just recovery state needs it.
    if (rolled_back_new or all(p.name == ".clo-author" for p in project.iterdir())) and empty_except_recovery(project):
        return "new"
    if rolled_back_new:
        if intent != "adopt":
            raise pkg.PackageError("Rolled-back new project now contains user files; inspect them and use --mode adopt only if adopting this existing project is intended")
    return "migrate" if legacy_layout(project) else "adopt"


def release_observation(source, seeds=False):
    files = pkg.load_release(source)
    if seeds:
        name = "scripts/scaffold_manifest.txt"
        files[name] = pkg.read_file(source, name, single_link=True)
        for origin in pkg.scaffold_sources(source).values():
            files[origin] = pkg.read_file(source, origin, single_link=True)
    return {p: upgrade.describe(v) for p, v in sorted(files.items())}


def validate_roots(source, project, stage):
    if source == project or source in project.parents or project in source.parents:
        raise pkg.PackageError("Source and project must be separate, non-nested directories")
    if not project.parent.is_dir():
        raise pkg.PackageError("Destination parent must exist")
    if stage is not None and (stage.exists() or any(
            stage == p or p in stage.parents or stage in p.parents for p in (source, project))):
        raise pkg.PackageError("Choose a new stage outside both source and project")


def check_case_paths(project, names):
    listings = {}
    for name in names:
        pkg.safe(project, name)
        parent = project
        for part in name.split("/"):
            if parent not in listings:
                listings[parent] = [p.name for p in parent.iterdir()] if parent.is_dir() else []
            if any(other != part and research.key(other) == research.key(part) for other in listings[parent]):
                raise pkg.PackageError("Case-colliding project path: " + name)
            parent = parent / part


def project_facts(item, name, field, institution):
    text = item["data"].decode()
    for key, value in (("Project", name), ("Field", field), ("Institution", institution)):
        if value is not None:
            pkg.text_field(value, key)
            text, count = re.subn(r"^\*\*" + key + r":\*\* .*$",
                                 lambda _: "**{}:** {}".format(key, value), text, flags=re.M)
            if count != 1:
                raise pkg.PackageError("Project facts require exactly one " + key + " field")
    return dict(item, data=text.encode())


def installation_files(source, project, mode, resolutions, name, field, institution, hooks, paper_ci, roles="check"):
    incoming = pkg.load_release(source)
    selected, actions, conflicts, triples, notices, used = {}, [], [], {}, [], set()
    policy = {"origin": mode, "entrypoints": sorted(integration.ENTRYPOINTS),
              "omitted": [] if paper_ci else [integration.PAPER_CI]}
    for path, newer in sorted(incoming.items()):
        local = upgrade.current(project, path)
        decision = "add-package"
        chosen = newer
        try:
            if path in policy["omitted"]:
                chosen, decision = local, "preserve-excluded-feature"
            elif path in pkg.CUSTOM:
                if path in HOST_CONFIGS and hooks == "preserve":
                    chosen, decision = local, "preserve-native-configuration"
                    if local is not None:
                        try:
                            pkg.validate_hook_shape(pkg.strict_json(local["data"]))
                        except (ValueError, pkg.PackageError) as error:
                            notices.append({"path": path, "status": "preserved-configuration-error",
                                            "reason": str(error)})
                elif path in ("PROJECT.md", "project-layout.json") and path in resolutions:
                    if resolutions[path][0] != "file":
                        raise pkg.PackageError("Use --resolve PATH=REVIEWED_MERGE to reconcile project configuration")
                    chosen, decision = upgrade.choose(path, None, local, newer, resolutions)
                    used.add(path)
                elif local is None:
                    if path == "PROJECT.md":
                        chosen = project_facts(newer, name or project.name, field, institution)
                    decision = "add-project-default"
                elif path in HOST_CONFIGS:
                    chosen = dict(local, data=merge_hooks(local["data"], newer["data"]))
                    decision = "merge-missing-hooks" if not upgrade.same(local, chosen) else "preserve-project"
                    if decision == "merge-missing-hooks":
                        notices.append({"path": path, "status": "reviewed-additive-hooks"})
                else:
                    chosen, decision = local, "preserve-project"
                    if path == "PROJECT.md" and any(v is not None for v in (name, field, institution)):
                        if project_facts(local, name, field, institution)["data"] != local["data"]:
                            raise pkg.PackageError("Supplied facts differ from existing PROJECT.md; prepare --resolve PROJECT.md=MERGE")
            elif path in resolutions:
                chosen, decision = upgrade.choose(path, None, local, newer, resolutions)
                used.add(path)
                if chosen is None:
                    raise pkg.PackageError("A required package input cannot be omitted during installation")
            elif local is not None:
                chosen, decision = (local, "same") if upgrade.same(local, newer) else (local, "conflict")
        except (ValueError, pkg.PackageError) as error:
            chosen, decision = local, "conflict"
            notices.append({"path": path, "status": "configuration-conflict", "reason": str(error)})
        if chosen is not None and local is not None:
            chosen = dict(chosen, mode=chosen["mode"] & local["mode"])
        selected[path] = chosen
        actions.append({"path": path, "decision": decision, "local": upgrade.describe(local),
                        "incoming": upgrade.describe(newer)})
        if decision == "conflict":
            conflicts.append(path)
        if decision == "conflict" or (local is not None and not upgrade.same(local, chosen)):
            triples[path] = {"local": local, "incoming": newer, "proposed": chosen}
    cleanup = upgrade.review_claude_hooks(project, selected, incoming, hooks, actions, conflicts, notices, triples)
    meta = pkg.metadata(incoming, pkg.provenance(source, incoming), name or project.name)
    meta["integration"] = policy
    with tempfile.TemporaryDirectory(prefix="clo-install-render-") as temporary:
        candidate = Path(temporary)
        # Local canonical extensions are inputs, never swept away by installation.
        for path in upgrade.inventory(project):
            if path.startswith("framework/") and path != "framework/generated-manifest.json" and path not in selected:
                local = upgrade.current(project, path)
                if local is not None:
                    pkg.put(candidate, path, local)
        for path, item in selected.items():
            if item is not None:
                pkg.put(candidate, path, item)
        pkg.put(candidate, ".clo-author.json", {"data": pkg.json_bytes(meta), "mode": 0o600})
        for path in policy["entrypoints"]:
            local = upgrade.current(project, path)
            data = local["data"] if local else b""
            resolution = resolutions.get(path, (None, None))
            if resolution[0] == "file":
                data = pkg.root_path(resolution[1]).read_bytes()
                used.add(path)
            elif resolution[0] == "local":
                used.add(path)
            elif mode == "migrate" and local is not None and resolution[0] is None:
                conflicts.append(path)
                notices.append({"path": path, "status": "legacy-instructions-review",
                                "reason": "Use --keep-local to retain this guidance or --resolve PATH=MERGE to reconcile old package instructions."})
            if b"<!-- clo-author:" in data:
                if resolutions.get(path, (None,))[0] == "incoming":
                    used.add(path)
                else:
                    conflicts.append(path)
                    notices.append({"path": path, "status": "unverified-existing-block"})
            try:
                seed = integration.compose(data, b"", initialize=True)
                pkg.put(candidate, path, {"data": seed, "mode": local["mode"] if local else 0o644})
            except ValueError as error:
                conflicts.append(path)
                notices.append({"path": path, "status": "instruction-conflict", "reason": str(error)})
        try:
            generated = pkg.render(candidate)
            meta["project_name"] = re.search(r"^\*\*Project:\*\* (.*)$",
                                             (candidate / "PROJECT.md").read_text(), re.M).group(1)
        except (pkg.PackageError, pkg.adapters.AdapterError, ValueError, AttributeError) as error:
            conflicts.append("[render] " + str(error))
            generated = {}
    for path, desired in sorted(generated.items()):
        local = upgrade.current(project, path)
        decision = "add-adapter"
        if local is not None:
            desired = dict(desired, mode=desired["mode"] & local["mode"])
            if path in integration.ENTRYPOINTS:
                decision = "compose-instructions"
            elif upgrade.same(local, desired):
                decision = "same"
            elif resolutions.get(path, (None,))[0] == "incoming":
                used.add(path)
                decision = "resolved-generated"
            else:
                decision = "native-conflict"
                conflicts.append(path)
            if not upgrade.same(local, desired):
                triples[path] = {"local": local, "incoming": desired}
        selected[path] = desired
        actions.append({"path": path, "decision": decision, "local": upgrade.describe(local),
                        "incoming": upgrade.describe(desired)})
    known_roles = {Path(p).stem for p in generated if p.startswith(".claude/agents/")}
    role_removals = []
    for path in upgrade.inventory(project):
        if path.startswith(".codex/agents/") and path not in generated and upgrade.current(project, path):
            stem = Path(path).stem
            if stem in known_roles or stem.startswith("clo-"):
                local = upgrade.current(project, path)
                finding = upgrade.codex_role_finding(project, path, selected, {})
                if stem in known_roles and resolutions.get(path, (None,))[0] == "incoming":
                    selected[path] = None
                    used.add(path)
                    decision = "retire-selected-native-alias"
                    finding.update(status="codex-role-retirement", reason="The explicit file choice retires this role.")
                elif roles == "deduplicate" and finding["fixable"]:
                    selected[path] = None
                    role_removals.append(path)
                    decision = "deduplicate-codex-role"
                    finding.update(status="codex-role-removal", reason="The original role is included in the transaction backup.")
                else:
                    conflicts.append(path)
                    decision = "unmanaged-reserved-role"
                triples[path] = {"local": local}
                if "replacement" in finding:
                    triples[path]["replacement"] = selected.get(finding["replacement"])
                actions.append({"path": path, "decision": decision})
                notices.append(finding)
    unused = set(resolutions) - used
    if unused:
        raise pkg.PackageError("Unused or unsupported resolution: " + ", ".join(sorted(unused)))
    for path, record in meta["files"].items():
        item = selected.get(path)
        record["installed_sha256"] = pkg.digest(item["data"]) if item else None
        record["installed_mode"] = item["mode"] if item else None
    selected.update(pkg.baseline_files(incoming))
    selected[".clo-author.json"] = {"data": pkg.json_bytes(meta), "mode": 0o600, "kind": "metadata"}
    return selected, actions, conflicts, triples, notices, cleanup, role_removals


def write_diffs(stage, project, changes, blobs):
    if stage is None:
        return
    for change in changes:
        path = change["path"]
        if path.startswith(".clo-author/baseline/"):
            continue
        local = upgrade.current(project, path)
        if upgrade.describe(local) != change["before"]:
            raise pkg.PackageError("Project changed while writing review diff: " + path)
        old = local["data"] if local else b""
        new = blobs[change["after"]["sha256"]] if change["after"] else b""
        try:
            diff = "".join(difflib.unified_diff(old.decode().splitlines(True), new.decode().splitlines(True),
                                               fromfile="before/" + path, tofile="after/" + path))
        except UnicodeError:
            diff = "Binary content: compare before/after hashes in plan.json.\n"
        if not diff:
            diff = "Content unchanged; review file modes in plan.json.\n"
        pkg.put(stage, "diffs/" + path + ".diff", {"data": diff.encode(), "mode": 0o600})


def verify_style_input(plan):
    if "style_profile_file" not in plan:
        return
    if plan.get("operation") != "new":
        raise pkg.PackageError("Style selection requires a new project")
    actual = pkg.read_style_profile(plan["style_profile_file"])
    if pkg.digest(actual["data"]) != plan["style_profile"]["sha256"]:
        raise pkg.PackageError("Selected style profile changed after planning")


def research_report(project, groups, *, source=None, selected=None, layout=None, contents=None):
    """Derive exact additions separately from framework ownership and changes."""
    mode = "preview" if source is not None else "report-only"
    if not groups:
        mode = "framework-only"
    if layout is None:
        if selected is not None and selected.get("project-layout.json"):
            layout = Layout(project, decode(selected["project-layout.json"]["data"]), validate_locations=False)
        else:
            layout = pkg.adapters.load_layout(project, validate_locations=False)
    hashes = {}
    if "data" in groups:
        for script in ("scripts/ingest_raw.py", "scripts/promote.py"):
            if selected is not None:
                item = selected.get(script)
            else:
                try:
                    item = upgrade.current(project, script)
                except (OSError, pkg.PackageError):
                    # Unknown or linked writer. Never follow a link or run destination code.
                    item = None
            hashes[script] = pkg.digest(item["data"]) if item else None
    writer = {"scope": "proposed" if selected is not None else "local",
              "sha256": hashes, "columns": research.WRITERS.get(tuple(hashes.values()))}
    report = research.inspect(project, layout, groups, mode=mode, writer=writer,
                              mirror=research_tx.mirror_path(project) if groups else None)
    if source is not None:
        proposed = report["proposed"]
        # The framework itself supplies scripts/. Count only the language
        # subdirectories in a combined preview.
        if selected is not None and "scripts" in proposed["directories"]:
            proposed["directories"].remove("scripts")
            report["provided_by_framework"] = ["scripts"]
        manifest = pkg.read_file(source, "scripts/scaffold_manifest.txt", single_link=True)
        report["bindings"]["manifest"] = upgrade.describe(manifest)
        proposed["files"] = pkg.research_templates(source, proposed["files"], writer["columns"],
                                                   contents=contents)
    return report


def installed_observation(project):
    """Check ancestry without inventorying unrelated local framework edits."""
    upgrade.read_metadata(project)
    return {p: upgrade.describe(upgrade.current(project, p))
            for p in (".clo-author.json", "project-layout.json")}


def prepare_research(plan, stage, groups, selected, blobs):
    source, project = Path(plan["source"]), Path(plan["project"])
    contents = {}
    report = research_report(project, groups, source=source, selected=selected, contents=contents)
    if report["status"] == "blocked" and not plan["conflicts"]:
        plan["status"] = "blocked"
    report["apply_enabled"] = stage is not None and plan["status"] == "ready"
    plan.update(schema_version=3, research_scaffold=report)
    if stage is not None:
        if research_report(project, groups, source=source, selected=selected) != dict(report, apply_enabled=False):
            raise pkg.PackageError("Research inputs changed during staging. Prepare a new plan.")
        blobs.update({pkg.digest(data): data for data in contents.values()})


def research_diffs(plan, stage, blobs):
    if stage is None or plan["schema_version"] != 3:
        return
    proposed = plan["research_scaffold"]["proposed"]
    for name, item in proposed["files"].items():
        contents = blobs[item["sha256"]].decode().splitlines(True)
        diff = "".join(difflib.unified_diff([], contents, fromfile="/dev/null", tofile="after/" + name))
        pkg.put(stage, "diffs/" + name + ".diff",
                {"data": (diff or "Create an empty placeholder (0600).\n").encode(), "mode": 0o600})


def scaffold_plan(source, project, groups, stage):
    """Use the external release for starter inputs without constructing an upgrade."""
    plan = {"operation": "scaffold-only", "status": "preview-only" if stage is None else "ready",
            "source": str(source), "project": str(project), "source_files": release_observation(source),
            "root_identity": identity(project), "parent_identity": identity(project.parent),
            "observed": installed_observation(project), "changes": [],
            "conflicts": [], "configuration_actions": [], "excluded_extras": [],
            "host_verification": "Not performed. No framework installation or upgrade is staged."}
    blobs = {}
    prepare_research(plan, stage, groups, None, blobs)
    upgrade.stage_plan(plan, stage, blobs, {})
    research_diffs(plan, stage, blobs)
    return plan


def make_plan(source, project, stage=None, mode="auto", baseline=None, resolutions=None,
              name=None, field=None, institution=None, hooks="merge", paper_ci=False, roles="check",
              style_profile=None, *, framework_only=False, scaffold_only=False, scaffold_groups=None):
    source, project = pkg.root_path(source), pkg.root_path(project)
    stage = pkg.root_path(stage) if stage is not None else None
    validate_roots(source, project, stage)
    if scaffold_only and (framework_only or baseline is not None or resolutions or paper_ci
                          or hooks != "merge" or roles != "check"
                          or any(v is not None for v in (name, field, institution, style_profile))):
        raise pkg.PackageError("Scaffold-only plans cannot include framework options or resolutions")
    detected = classify(project, baseline, mode)
    if mode not in ("auto", "new", "adopt", "migrate", "upgrade") or (mode != "auto" and mode != detected):
        raise pkg.PackageError("Requested mode does not match destination; detected " + detected)
    if hooks not in ("merge", "preserve", "deduplicate"):
        raise pkg.PackageError("Unsupported hooks option")
    if roles not in ("check", "deduplicate"):
        raise pkg.PackageError("Unsupported roles option")
    if framework_only and (detected != "adopt" or scaffold_groups is not None):
        raise pkg.PackageError("--framework-only requires adoption without a group selector")
    if scaffold_groups is not None and not scaffold_only and detected != "adopt":
        raise pkg.PackageError("--scaffold-groups requires adoption or --scaffold-only")
    groups = [] if framework_only else research.selection(scaffold_groups)
    if scaffold_only:
        if detected != "upgrade":
            raise pkg.PackageError("--scaffold-only requires an installed project with a verified baseline")
        return scaffold_plan(source, project, groups, stage)
    if style_profile is not None:
        if detected != "new":
            raise pkg.PackageError("Style selection requires a new project. Existing profiles are preserved.")
        style_profile = pkg.root_path(style_profile)
    resolutions = resolutions or {}
    if detected == "upgrade":
        if any(v is not None for v in (name, field, institution)) or paper_ci:
            raise pkg.PackageError("Existing project configuration is preserved during upgrades; edit it separately")
        plan = upgrade.make_plan(source, project, stage, baseline, resolutions, hooks, roles)
        if stage is not None:
            blobs = {change["after"]["sha256"]: upgrade.staged_blob(stage, change["after"])["data"]
                     for change in plan["changes"] if change["after"] is not None}
            write_diffs(stage, project, plan["changes"], blobs)
        else:
            plan["research_scaffold"] = research_report(project, groups)
        # Preserve the existing plan format and reviewed digest for compatibility.
        return plan
    observed = upgrade.inventory(project)
    provenance = legacy_provenance(project) if detected == "migrate" else None
    root_identity, parent_identity = identity(project), identity(project.parent)
    source_files = release_observation(source, detected == "new")
    if detected == "new":
        if resolutions or hooks != "merge":
            raise pkg.PackageError("New projects use clean defaults; resolutions/hooks preservation need an existing project")
        selected, report = pkg.scaffold_files(source, name or project.name, field, institution, style_profile)
        actions = [{"path": p, "decision": "create"} for p in sorted(selected)]
        conflicts, triples, notices, cleanup, role_removals = [], {}, [], False, []
    else:
        selected, actions, conflicts, triples, notices, cleanup, role_removals = installation_files(
            source, project, detected, resolutions, name, field, institution, hooks, paper_ci, roles)
    check_case_paths(project, selected)
    changes, blobs = upgrade.make_changes(project, selected)
    for change in changes:
        upgrade.validate_change(change, detected)
    if (upgrade.inventory(project) != observed or identity(project) != root_identity
            or release_observation(source, detected == "new") != source_files):
        raise pkg.PackageError("Source or project changed while planning")
    plan = {"schema_version": 2, "operation": detected, "source": str(source), "project": str(project),
            "excluded_extras": report["excluded_extras"] if detected == "new" else pkg.excluded_extras(source, source_files),
            "source_files": source_files, "observed": observed, "root_identity": root_identity,
            "parent_identity": parent_identity, "actions": actions, "changes": changes,
            "conflicts": sorted(set(conflicts)), "configuration_actions": notices,
            "status": "conflicts" if conflicts else "ready",
            "host_verification": "Not performed; project/hook trust and actual native execution remain host checks."}
    if detected == "new":
        plan["style_profile"] = report["style_profile"]
        if style_profile is not None:
            # Keep the local path in the private review plan only.
            plan["style_profile_file"] = str(style_profile)
            verify_style_input(plan)
    if provenance is not None:
        plan["legacy_provenance"] = provenance
    if detected == "adopt" and not framework_only:
        prepare_research(plan, stage, groups, selected, blobs)
    elif stage is None and detected in ("adopt", "migrate"):
        plan["research_scaffold"] = research_report(project, groups, selected=selected)
    if cleanup:
        plan["deduplicate_claude_hooks"] = True
    if role_removals:
        plan["deduplicate_codex_roles"] = role_removals
    upgrade.stage_plan(plan, stage, blobs, triples)
    write_diffs(stage, project, changes, blobs)
    research_diffs(plan, stage, blobs)
    return plan


def empty_except_recovery(project):
    # Opaque directories count as existing work. Never inspect their contents.
    if any(p.name != ".clo-author" for p in project.iterdir()):
        return False
    internal = pkg.safe(project, ".clo-author")
    return not internal.exists() or (internal.is_dir() and all(
        p.name == "upgrades" and not p.is_symlink() and p.is_dir() for p in internal.iterdir()))


def verify_research(plan, stage, source, project, prepared):
    """Reconstruct targets and bytes. A reviewed digest alone cannot authorize arbitrary paths."""
    report = plan["research_scaffold"]
    groups = report.get("groups")
    if not isinstance(groups, list) or not groups or groups != [g for g in research.GROUPS if g in groups]:
        raise pkg.PackageError("Invalid scaffold group selection")
    selected = None
    if plan["operation"] == "adopt":
        incoming = {c["path"]: item for c, item in prepared}
        selected = {p: incoming[p] if p in incoming else upgrade.current(project, p)
                    for p in ("project-layout.json", "scripts/ingest_raw.py", "scripts/promote.py")}
    contents = {}
    expected = research_report(project, groups, source=source, selected=selected, contents=contents)
    expected["apply_enabled"] = True
    if expected["status"] == "blocked" or pkg.json_bytes(expected) != pkg.json_bytes(report):
        raise pkg.PackageError("Research inputs or planned additions changed. Prepare a new preview.")
    for name, descriptor in expected["proposed"]["files"].items():
        if upgrade.staged_blob(stage, descriptor)["data"] != contents[name]:
            raise pkg.PackageError("Unexpected research bytes: " + name)
    return contents


def apply_plan(plan_path, expected_sha256):
    plan_path = pkg.root_path(plan_path)
    data = plan_path.read_bytes()
    if pkg.digest(data) != expected_sha256:
        raise pkg.PackageError("Reviewed plan hash mismatch; prepare and review a new plan")
    plan = pkg.strict_json(data)
    additive = plan.get("schema_version") == 3
    report = plan.get("research_scaffold")
    if ("research_scaffold" in plan or additive) and not (
            additive and isinstance(report, dict) and report.get("apply_enabled") is True):
        raise pkg.PackageError("A read-only research preview cannot be applied")
    if plan.get("schema_version") == 1:
        return upgrade.apply_plan(plan_path, expected_sha256)
    operation = plan.get("operation")
    supported = ("adopt", "scaffold-only") if additive else ("new", "adopt", "migrate")
    if (plan.get("schema_version") not in (2, 3) or operation not in supported
            or plan.get("status") != "ready" or plan.get("conflicts")):
        raise pkg.PackageError("Only a conflict-free supported installation plan can be applied")
    source, project = pkg.root_path(plan["source"]), pkg.root_path(plan["project"])
    validate_roots(source, project, None)
    if plan_path.parent == project or project in plan_path.parents or source in plan_path.parents:
        raise pkg.PackageError("Installation stage must be outside source and project")
    changes = plan.get("changes")
    if not isinstance(changes, list) or any(not isinstance(c, dict) for c in changes):
        raise pkg.PackageError("Malformed planned changes")
    if len({c.get("path") for c in changes}) != len(changes):
        raise pkg.PackageError("Duplicate planned changes")
    standalone = operation == "scaffold-only"
    if additive:
        if classify(project, intent=operation) != ("upgrade" if standalone else "adopt"):
            raise pkg.PackageError("Installation type changed. Prepare a new plan.")
        if standalone and (changes or plan.get("configuration_actions") or plan.get("deduplicate_codex_roles")
                           or plan.get("deduplicate_claude_hooks")):
            raise pkg.PackageError("Scaffold-only cannot include framework changes")
        if not standalone and not any(c.get("path") == ".clo-author.json" and c.get("after") for c in changes):
            raise pkg.PackageError("Combined adoption requires a framework installation")
    prepared = []
    for change in changes:
        upgrade.validate_change(change, operation)
        item = upgrade.staged_blob(plan_path.parent, change["after"])
        prepared.append((change, item))
    for change, item in prepared:
        # Reconstruct permitted native changes independently of the staged blob.
        if change["path"] in HOST_CONFIGS and change["before"] is not None:
            local = upgrade.current(project, change["path"])
            incoming = pkg.load_release(source)[change["path"]]
            if item is None or local is None or item["mode"] != local["mode"]:
                raise pkg.PackageError("Staged configuration must retain the original file and its permissions")
            expected = merge_hooks(local["data"], incoming["data"])
            if change["path"] == ".claude/settings.json" and plan.get("deduplicate_claude_hooks") is True:
                expected = upgrade.expected_claude_cleanup(project, expected, incoming["data"], prepared)
            if item["data"] != expected:
                raise pkg.PackageError("Staged configuration is not the reviewed additive hook merge")
    if release_observation(source, operation == "new") != plan.get("source_files"):
        raise pkg.PackageError("Source changed after planning; prepare a new plan")
    verify_style_input(plan)
    if identity(project) != plan.get("root_identity") or identity(project.parent) != plan.get("parent_identity"):
        raise pkg.PackageError("Project destination changed after planning")
    observe = installed_observation if standalone else upgrade.inventory
    if observe(project) != plan.get("observed"):
        raise pkg.PackageError("Project changed after planning")
    upgrade.validate_codex_role_removals(plan, prepared)
    if operation == "new" and project.exists() and not empty_except_recovery(project):
        raise pkg.PackageError("New-project destination is no longer empty")
    created = False
    if not project.exists():
        if operation != "new":
            raise pkg.PackageError("Existing project disappeared")
        project.mkdir(mode=0o700)
        created = True
    expected_identity = identity(project)
    contents = {} if additive else None

    def verify():
        if (identity(project) != expected_identity or identity(project.parent) != plan["parent_identity"]
                or observe(project) != plan["observed"] or (operation == "new" and not empty_except_recovery(project))):
            return False
        if additive:
            if release_observation(source) != plan["source_files"]:
                raise pkg.PackageError("Source changed during apply")
            check_case_paths(project, (c["path"] for c in changes))
            contents.update(verify_research(plan, plan_path.parent, source, project, prepared))
        return True
    try:
        return upgrade.apply_prepared(plan, prepared, expected_sha256, verify, operation,
                                      research_contents=contents)
    except Exception:
        if created and project.exists() and not any(project.iterdir()):
            project.rmdir()
        raise


def status(project):
    project = pkg.root_path(project)
    mode = classify(project)
    result = {"project": str(project), "detected_mode": mode, "installed": mode == "upgrade",
              "native_execution": "not_observed", "native_trust": "not_assessed"}
    if mode == "migrate":
        result["migration_required"] = True
        provenance = legacy_provenance(project)
        if provenance is not None:
            result["legacy_provenance"] = provenance
    if mode == "upgrade":
        meta, baseline = upgrade.read_metadata(project)
        result["source"] = meta.get("source")
        result["metadata_schema"] = meta["schema_version"]
        result["integration"] = meta.get("integration", {})
        result["codex_role_conflicts"] = []
        result["changes_since_install"] = []
        for p, record in meta["files"].items():
            current = upgrade.describe(upgrade.current(project, p)) or {}
            if (current.get("sha256") != record.get("installed_sha256") or
                    ("installed_mode" in record and current.get("mode") != record["installed_mode"])):
                result["changes_since_install"].append(p)
        try:
            result["adapter_drift"] = pkg.adapters.synchronize(project)
            manifest = pkg.adapters.read_json(pkg.safe(project, "framework/manifest.json"))
            names = {a["name"] for a in pkg.adapters.validate_entries(manifest, "agents")}
            expected_roles = {".codex/agents/clo-" + name + ".toml" for name in names}
            registry_path = "framework/generated-manifest.json"
            registry = pkg.adapters.read_hash_registry(project, registry_path) if pkg.safe(project, registry_path).exists() else {}
            for path in sorted(pkg.safe(project, ".codex/agents").glob("*.toml")):
                name = path.relative_to(project).as_posix()
                if name not in expected_roles and (path.stem in names or path.stem.startswith("clo-")):
                    result["codex_role_conflicts"].append(upgrade.codex_role_finding(project, name, {}, registry))
        except (ValueError, pkg.adapters.AdapterError, pkg.PackageError) as error:
            result["adapter_error"] = str(error)
        result["native_configuration"] = {}
        result["configuration_errors"] = {}
        for path in HOST_CONFIGS:
            item = upgrade.current(project, path)
            try:
                value = pkg.strict_json(item["data"]) if item else {}
                events = pkg.validate_hook_shape(value)
                result["native_configuration"][path] = {
                    "present": item is not None, "declared_events": sorted(events),
                    "disableAllHooks": value.get("disableAllHooks"), "execution": "not_observed"}
                if path == claude_hooks.SETTINGS and item is not None and path in baseline:
                    wrappers = {name: upgrade.current(project, name) for name in claude_hooks.WRAPPER_PATHS}
                    _, findings = claude_hooks.inspect(item["data"], baseline[path]["data"], wrappers)
                    result["native_configuration"][path]["overlaps"] = findings
            except (ValueError, pkg.PackageError) as error:
                result["configuration_errors"][path] = str(error)
                result["native_configuration"][path] = {
                    "present": item is not None, "configuration_error": str(error), "execution": "not_observed"}
    try:
        layout = pkg.adapters.load_layout(project, validate_locations=False)
        result["project_layout"] = layout.paths()
        coverage = research_report(project, list(research.GROUPS), layout=layout)
        result["research_scaffold"] = coverage
        result["default_workflow_paths"] = {}
        for p in ("PROJECT.md", layout.path(layout.main), layout.path("PROMOTIONS.md"), "data/raw", "data/SOURCES.md"):
            if p in coverage["missing"]["files"] or p in coverage["missing"]["directories"]:
                result["default_workflow_paths"][p] = False
                continue
            if any(p == b["path"] or p.startswith(b["path"] + "/") for b in coverage["blocked"]):
                result["default_workflow_paths"][p] = None
                continue
            try:
                result["default_workflow_paths"][p] = pkg.safe(project, p).exists()
            except pkg.PackageError as error:
                result["default_workflow_paths"][p] = None
                result.setdefault("workflow_path_errors", {})[p] = str(error)
        result["layout_notice"] = "Paths follow project-layout.json, or historical defaults when absent. Existing research is never moved."
    except ValueError as error:
        result["layout_error"] = str(error)
        result["default_workflow_paths"] = {}
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    planning = commands.add_parser("plan", allow_abbrev=False,
                                   help="Read-only unless an external --stage is requested")
    planning.add_argument("--source", required=True)
    planning.add_argument("--project", required=True)
    planning.add_argument("--stage")
    planning.add_argument("--mode", default="auto", choices=("auto", "new", "adopt", "migrate", "upgrade"))
    planning.add_argument("--baseline")
    planning.add_argument("--name")
    planning.add_argument("--field")
    planning.add_argument("--institution")
    planning.add_argument("--style-profile", metavar="FILE",
                          help="New projects only. Copy an explicitly reviewed Markdown style guide")
    planning.add_argument("--hooks", choices=("merge", "preserve", "deduplicate"),
                          help="Check project Claude hook overlaps, preserve them, or stage verified removals")
    planning.add_argument("--roles", choices=("check", "deduplicate"),
                          help="Check reserved Codex roles or stage removal of verified duplicates")
    planning.add_argument("--paper-ci", action="store_true", help="Explicitly include the package paper workflow on adoption")
    planning.add_argument("--keep-local", action="append", default=[])
    planning.add_argument("--take-upstream", action="append", default=[])
    planning.add_argument("--resolve", action="append", default=[], metavar="PATH=FILE")
    scope = planning.add_mutually_exclusive_group()
    scope.add_argument("--framework-only", action="store_true",
                       help="Install only the framework during first adoption")
    scope.add_argument("--scaffold-only", action="store_true",
                       help="Add only missing research paths in an installed project.")
    planning.add_argument("--scaffold-groups", metavar="GROUPS",
                          help="Select groups during adoption or --scaffold-only: " +
                          ",".join(research.GROUPS))
    planning.add_argument("--json", action="store_true", help="Print the complete plan instead of its summary")
    applying = commands.add_parser("apply")
    applying.add_argument("--plan", required=True)
    applying.add_argument("--expect-sha256", required=True)
    checking = commands.add_parser("status")
    checking.add_argument("--project", required=True)
    undo = commands.add_parser("rollback")
    undo.add_argument("--project", required=True)
    undo.add_argument("--backup", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "plan":
            if args.scaffold_only and (args.hooks or args.roles):
                raise pkg.PackageError("--scaffold-only cannot include hook or role options")
            plan = make_plan(args.source, args.project, args.stage, args.mode, args.baseline,
                             upgrade.parse_resolutions(args), args.name, args.field, args.institution,
                             args.hooks or "merge", args.paper_ci, args.roles or "check", args.style_profile,
                             framework_only=args.framework_only, scaffold_only=args.scaffold_only,
                             scaffold_groups=args.scaffold_groups)
            output = plan if args.json else {
                "operation": plan.get("operation", "upgrade"), "status": plan["status"],
                "project": plan["project"], "changed_files": len(plan["changes"]),
                "excluded_extras": plan["excluded_extras"],
                "conflicts": plan["conflicts"], "configuration_actions": plan["configuration_actions"],
                "host_verification": plan["host_verification"]}
            if "style_profile" in plan:
                output["style_profile"] = plan["style_profile"]
            report = plan.get("research_scaffold")
            if report and not args.json:
                output["research_scaffold"] = research.summary(report)
            if args.stage:
                staged = pkg.root_path(args.stage) / "plan.json"
                output = dict(output, plan=str(staged), plan_sha256=pkg.digest(staged.read_bytes()))
                if plan.get("operation") == "adopt" and not report:
                    output["notice"] = "Only the framework is staged."
            print(json.dumps(output, indent=2))
            blocked = report and report["mode"] == "preview" and report["status"] == "blocked"
            return 1 if plan["conflicts"] or blocked else 0
        if args.command == "apply":
            output = apply_plan(args.plan, args.expect_sha256)
        elif args.command == "rollback":
            output = upgrade.rollback(args.project, args.backup)
        else:
            output = status(args.project)
        print(json.dumps(output, indent=2))
        return 0
    except (pkg.PackageError, pkg.adapters.AdapterError, OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
