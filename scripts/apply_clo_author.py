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

import claude_hook_overlaps as claude_hooks
import framework_package as pkg
import project_integration as integration
import upgrade_project as upgrade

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
    journals = pkg.safe(project, ".clo-author/upgrades")
    rolled_back_new = False
    if journals.exists():
        for path in journals.glob("*/journal.json"):
            state = pkg.adapters.read_json(pkg.safe(project, path.relative_to(project).as_posix()))
            if state.get("status") in ("prepared", "recovery-required"):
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
    if empty_except_recovery(project):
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
        parent = project
        for part in name.split("/"):
            if parent not in listings:
                listings[parent] = [p.name for p in parent.iterdir()] if parent.is_dir() else []
            if any(other != part and other.casefold() == part.casefold() for other in listings[parent]):
                raise pkg.PackageError("Case-colliding project path: " + name)
            parent = parent / part
        pkg.safe(project, name)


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


def make_plan(source, project, stage=None, mode="auto", baseline=None, resolutions=None,
              name=None, field=None, institution=None, hooks="merge", paper_ci=False, roles="check",
              style_profile=None):
    source, project = pkg.root_path(source), pkg.root_path(project)
    stage = pkg.root_path(stage) if stage is not None else None
    validate_roots(source, project, stage)
    detected = classify(project, baseline, mode)
    if mode not in ("auto", "new", "adopt", "migrate", "upgrade") or (mode != "auto" and mode != detected):
        raise pkg.PackageError("Requested mode does not match destination; detected " + detected)
    if hooks not in ("merge", "preserve", "deduplicate"):
        raise pkg.PackageError("Unsupported hooks option")
    if roles not in ("check", "deduplicate"):
        raise pkg.PackageError("Unsupported roles option")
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
    if cleanup:
        plan["deduplicate_claude_hooks"] = True
    if role_removals:
        plan["deduplicate_codex_roles"] = role_removals
    upgrade.stage_plan(plan, stage, blobs, triples)
    write_diffs(stage, project, changes, blobs)
    return plan


def empty_except_recovery(project):
    # Failed setup or rollback can retain recovery artifacts and empty directories.
    for path in project.rglob("*"):
        relative = path.relative_to(project).as_posix()
        if relative == ".clo-author/upgrades" or relative.startswith(".clo-author/upgrades/"):
            continue
        if path.is_symlink() or not path.is_dir():
            return False
    return True


def apply_plan(plan_path, expected_sha256):
    plan_path = pkg.root_path(plan_path)
    data = plan_path.read_bytes()
    if pkg.digest(data) != expected_sha256:
        raise pkg.PackageError("Reviewed plan hash mismatch; prepare and review a new plan")
    plan = pkg.strict_json(data)
    if plan.get("schema_version") == 1:
        return upgrade.apply_plan(plan_path, expected_sha256)
    operation = plan.get("operation")
    if (plan.get("schema_version") != 2 or operation not in ("new", "adopt", "migrate")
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
    if upgrade.inventory(project) != plan.get("observed"):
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
    def verify():
        return (identity(project) == expected_identity and upgrade.inventory(project) == plan["observed"]
                and (operation != "new" or empty_except_recovery(project)))
    try:
        return upgrade.apply_prepared(plan, prepared, expected_sha256, verify, operation)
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
        layout = pkg.adapters.load_layout(project)
        result["project_layout"] = layout.paths()
        result["default_workflow_paths"] = {p: pkg.safe(project, p).exists()
            for p in ("PROJECT.md", layout.path(layout.main), layout.path("PROMOTIONS.md"), "data/raw", "data/SOURCES.md")}
        result["layout_notice"] = "Paths follow project-layout.json, or historical defaults when absent. Existing research is never moved."
    except ValueError as error:
        result["layout_error"] = str(error)
        result["default_workflow_paths"] = {}
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    planning = commands.add_parser("plan", help="Read-only unless an external --stage is requested")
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
    planning.add_argument("--hooks", default="merge", choices=("merge", "preserve", "deduplicate"),
                          help="Check project Claude hook overlaps, preserve them, or stage verified removals")
    planning.add_argument("--roles", default="check", choices=("check", "deduplicate"),
                          help="Check reserved Codex roles or stage removal of verified duplicates")
    planning.add_argument("--paper-ci", action="store_true", help="Explicitly include the package paper workflow on adoption")
    planning.add_argument("--keep-local", action="append", default=[])
    planning.add_argument("--take-upstream", action="append", default=[])
    planning.add_argument("--resolve", action="append", default=[], metavar="PATH=FILE")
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
            plan = make_plan(args.source, args.project, args.stage, args.mode, args.baseline,
                             upgrade.parse_resolutions(args), args.name, args.field, args.institution,
                             args.hooks, args.paper_ci, args.roles, args.style_profile)
            output = plan if args.json else {
                "operation": plan.get("operation", "upgrade"), "status": plan["status"],
                "project": plan["project"], "changed_files": len(plan["changes"]),
                "excluded_extras": plan["excluded_extras"],
                "conflicts": plan["conflicts"], "configuration_actions": plan["configuration_actions"],
                "host_verification": plan["host_verification"]}
            if "style_profile" in plan:
                output["style_profile"] = plan["style_profile"]
            if args.stage:
                staged = pkg.root_path(args.stage) / "plan.json"
                output = dict(output, plan=str(staged), plan_sha256=pkg.digest(staged.read_bytes()))
            print(json.dumps(output, indent=2))
            return 1 if plan["conflicts"] else 0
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
