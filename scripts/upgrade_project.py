#!/usr/bin/env python3
"""Plan, stage, apply, and roll back a versioned clo-author framework update.

Planning without --stage writes nothing to the project. Python 3.9+, POSIX.
The lock coordinates this tool's writers; arbitrary external edits still need
hash checks and cannot be made race-free without filesystem-level isolation.
"""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import uuid

import framework_package as pkg


def describe(item):
    return None if item is None else {"sha256": pkg.digest(item["data"]), "mode": item["mode"]}


def current(root, path):
    p = pkg.safe(root, path)
    return pkg.read_file(root, path) if p.exists() else None


def same(a, b):
    return describe(a) == describe(b)


def inventory(project):
    """Only package-relevant files; raw data, research results, and session state are excluded."""
    paths = set(pkg.CUSTOM) | {".clo-author.json"}
    for directory in ("framework", "templates", ".claude/agents", ".claude/skills",
                      ".claude/rules", ".claude/references", ".claude/hooks", ".agents/skills",
                      ".codex/agents", ".codex/hooks", ".clo-author/baseline"):
        if pkg.safe(project, directory).exists():
            paths.update(pkg.walk_files(project, directory, preserve_symlinks=
                                        directory in (".claude/skills", ".agents/skills")))
    paths.update("scripts/" + p for p in pkg.SCRIPTS)
    paths.update(("CLAUDE.md", "AGENTS.md", ".github/workflows/compile-paper.yml"))
    observed = {}
    for name in sorted(paths):
        path = project / name
        if path.is_symlink() and name.startswith((".claude/skills/", ".agents/skills/")):
            pkg.safe(project, path.parent.relative_to(project).as_posix())
            observed[name] = {"symlink": os.readlink(path), "mode": path.lstat().st_mode & 0o777}
        else:
            observed[name] = describe(current(project, name))
    return observed


def read_metadata(project, baseline=None):
    path = pkg.safe(project, ".clo-author.json")
    record = pkg.adapters.read_json(path) if path.exists() else {}
    if not isinstance(record, dict):
        raise pkg.PackageError("Malformed project metadata")
    if record.get("schema_version") not in (None, 1, 2, pkg.SCHEMA):
        raise pkg.PackageError("Unsupported project metadata schema")
    pkg.adapters.integration_policy(project)
    if not pkg.safe(project, "framework/manifest.json").is_file():
        raise pkg.PackageError("Pre-shared-source projects require a separately reviewed migration; no files changed")
    if record.get("schema_version") not in (2, pkg.SCHEMA):
        if baseline is None:
            raise pkg.PackageError("No verified upgrade baseline. Supply --baseline OLD_DISTRIBUTION "
                                   "with a supported distribution manifest; a commit label alone is insufficient")
        files = pkg.load_release(baseline, baseline=True)
        return record, files
    files = {}
    if not isinstance(record.get("files"), dict) or not record["files"]:
        raise pkg.PackageError("Malformed or empty project baseline")
    for name, info in record["files"].items():
        if not pkg.permitted(name) or not isinstance(info, dict):
            raise pkg.PackageError("Unsafe baseline ownership: " + name)
        if info.get("kind") not in ("managed", "preserve") or (name in pkg.CUSTOM) != (info["kind"] == "preserve"):
            raise pkg.PackageError("Invalid baseline ownership policy: " + name)
        sha = info.get("baseline_sha256", "")
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
            raise pkg.PackageError("Invalid baseline hash: " + name)
        item = pkg.read_file(project, ".clo-author/baseline/" + sha, info["kind"])
        if pkg.digest(item["data"]) != sha:
            raise pkg.PackageError("Corrupt baseline bytes: " + name)
        mode = info.get("mode")
        if not isinstance(mode, int) or mode < 0 or mode > 0o777:
            raise pkg.PackageError("Invalid baseline mode: " + name)
        item["mode"] = mode
        files[name] = item
    return record, files


def choose(name, base, local, incoming, resolutions):
    """Conservative three-way decision; divergent changes need an explicit file choice."""
    if name in resolutions:
        action, value = resolutions[name]
        if action == "local":
            return local, "resolved-local"
        if action == "incoming":
            return incoming, "resolved-incoming"
        if action == "file":
            p = pkg.root_path(value)
            if not p.is_file():
                raise pkg.PackageError("Resolution must be a regular file: " + str(p))
            return {"data": p.read_bytes(), "mode": (local or incoming or base)["mode"],
                    "kind": "managed"}, "resolved-file"
    if same(local, incoming):
        return local, "same"
    if same(local, base):
        return incoming, "upstream-change"
    if same(incoming, base):
        return local, "local-change"
    return local, "conflict"


def hooks(data):
    try:
        return json.loads(data)["hooks"]
    except (ValueError, KeyError, TypeError):
        return None


def make_plan(source, project, stage=None, baseline=None, resolutions=None):
    source, project = pkg.root_path(source), pkg.root_path(project)
    if source == project or source in project.parents or project in source.parents:
        raise pkg.PackageError("Source and project must be separate, non-nested directories")
    if not project.is_dir():
        raise pkg.PackageError("Project does not exist")
    if (project / "scripts/new_research_project.sh").exists() and not (project / ".clo-author.json").exists():
        raise pkg.PackageError("This upgrader targets research projects, not the authoring checkout")
    stage = pkg.root_path(stage) if stage is not None else None
    if stage is not None:
        if stage.exists() or any(stage == p or p in stage.parents or stage in p.parents for p in (source, project)):
            raise pkg.PackageError("Choose a new stage outside both source and project")
    resolutions = resolutions or {}
    observed = inventory(project)
    incoming = pkg.load_release(source)
    old_meta, base = read_metadata(project, baseline)
    integration = pkg.adapters.integration_policy(project)
    actions, selected, conflicts, notices, triples = [], {}, [], [], {}
    next_base = dict(incoming)
    used = set()
    for name in sorted(set(base) | set(incoming)):
        local, older, newer = current(project, name), base.get(name), incoming.get(name)
        if name in integration.get("omitted", []):
            if name in resolutions:
                raise pkg.PackageError("This project excluded the optional package feature: " + name)
            chosen, action = local, "preserve-excluded-feature"
        elif name in pkg.CUSTOM:
            if name in resolutions:
                raise pkg.PackageError("Edit project configuration directly; it is never replaced by an upgrade: " + name)
            if local is not None:
                chosen, action = local, "preserve-project"
            elif older is not None:
                chosen, action = None, "preserve-deletion"
            else:
                chosen, action = newer, "add-default"
            if older is not None:
                next_base[name] = older
            if name in (".claude/settings.json", ".codex/hooks.json") and newer is not None:
                if local is None and older is not None:
                    notices.append({"path": name, "status": "configuration-absent-preserved",
                                    "reason": "Existing configuration was deleted locally; it has not been re-enabled"})
                elif local is not None and hooks(newer["data"]) != hooks(local["data"]) and hooks(newer["data"]) != hooks((older or local)["data"]):
                    notices.append({"path": name, "status": "configuration-review-required",
                                    "reason": "Upstream hook definitions changed; existing native configuration preserved"})
        else:
            chosen, action = choose(name, older, local, newer, resolutions)
            if name in resolutions:
                used.add(name)
        selected[name] = chosen
        actions.append({"path": name, "decision": action, "base": describe(older),
                        "local": describe(local), "incoming": describe(newer)})
        if action == "conflict":
            conflicts.append(name)
        if action == "conflict" or any(n["path"] == name for n in notices):
            triples[name] = {"base": older, "local": local, "incoming": newer}
    with tempfile.TemporaryDirectory(prefix="clo-upgrade-render-") as temporary:
        candidate = Path(temporary)
        # Preserve project-local canonical extensions in the rendering inputs.
        for name in observed:
            if name.startswith("framework/") and name != "framework/generated-manifest.json":
                item = current(project, name)
                if item is not None and name not in selected:
                    pkg.put(candidate, name, item)
        for name, item in selected.items():
            if item is not None:
                pkg.put(candidate, name, item)
        if integration:
            pkg.put(candidate, ".clo-author.json", {"data": pkg.json_bytes(old_meta), "mode": 0o600})
            for name in integration["entrypoints"]:
                item = current(project, name)
                if item is not None:
                    pkg.put(candidate, name, item)
        try:
            generated = pkg.render(candidate)
        except (pkg.adapters.AdapterError, pkg.PackageError, ValueError) as error:
            conflicts.append("[render] " + str(error))
            generated = {}
    registry_path = pkg.safe(project, "framework/generated-manifest.json")
    registry = pkg.adapters.read_hash_registry(project, "framework/generated-manifest.json") if registry_path.exists() else {"files": {}}
    if registry_path.exists() and registry.get("schema_version") not in (1, 2):
        raise pkg.PackageError("Unsupported generated baseline schema")
    for name, record in registry["files"].items():
        try:
            # Generated ancestry can own only renderer outputs, never utility code,
            # canonical sources, native hooks/configuration, or research files.
            pkg.adapters.output_path(project, name)
        except pkg.adapters.AdapterError as error:
            raise pkg.PackageError("Unsafe generated ownership record: " + name) from error
    for name in sorted(set(registry["files"]) | set(generated)):
        local, desired = current(project, name), generated.get(name)
        if local is not None and desired is not None:
            desired = dict(desired, mode=desired["mode"] & local["mode"])
        known = registry["files"].get(name)
        old_hash = known["sha256"] if known else None
        customized = local is not None and pkg.adapters.customized(project, name, local["data"], known)
        if name == "framework/generated-manifest.json":
            customized = False
        if customized and not same(local, desired):
            if resolutions.get(name, (None,))[0] == "incoming":
                used.add(name)
            else:
                conflicts.append(name)
                triples[name] = {"base": None, "local": local, "incoming": desired}
                actions.append({"path": name, "decision": "customized-generated-conflict",
                                "base_sha256": old_hash, "local": describe(local), "incoming": describe(desired)})
        selected[name] = desired
    # Keep arbitrary native extensions. Reserved role collisions need a reviewed migration.
    known_roles = {Path(p).stem for p in generated if p.startswith(".claude/agents/")}
    for name in observed:
        if name.startswith(".codex/agents/") and name not in generated and name not in registry["files"]:
            stem = Path(name).stem
            if stem.startswith("clo-") or stem in known_roles:
                conflicts.append(name)
                actions.append({"path": name, "decision": "unmanaged-reserved-role"})
    unused = set(resolutions) - used
    if unused:
        raise pkg.PackageError("Unused or unsupported resolution: " + ", ".join(sorted(unused)))
    source_info = pkg.provenance(source, incoming)
    # Baseline means accepted upstream ancestry. Installed hashes separately record local variants.
    new_meta = pkg.metadata(next_base, source_info, old_meta.get("project_name", project.name))
    if integration:
        new_meta["integration"] = integration
    new_meta["scaffolded_on"] = old_meta.get("scaffolded_on", new_meta["scaffolded_on"])
    for name, record in new_meta["files"].items():
        item = selected.get(name)
        record["installed_sha256"] = pkg.digest(item["data"]) if item is not None else None
        record["installed_mode"] = item["mode"] if item is not None else None
    selected.update(pkg.baseline_files(next_base))
    metadata_mode = (current(project, ".clo-author.json") or {"mode": 0o644})["mode"]
    selected[".clo-author.json"] = {"data": pkg.json_bytes(new_meta), "mode": metadata_mode, "kind": "metadata"}
    changes, blobs = make_changes(project, selected)
    if inventory(project) != observed or pkg.fingerprint(pkg.load_release(source)) != pkg.fingerprint(incoming):
        raise pkg.PackageError("Source or project changed while planning; retry without applying")
    plan = {"schema_version": 1, "source": str(source), "project": str(project),
            "source_fingerprint": pkg.fingerprint(incoming), "observed": observed,
            "actions": actions, "changes": changes, "conflicts": sorted(set(conflicts)),
            "configuration_actions": notices, "status": "conflicts" if conflicts else "ready",
            "host_verification": "Not performed; existing configuration is preserved. Review host trust after update."}
    stage_plan(plan, stage, blobs, triples)
    return plan


def make_changes(project, selected):
    changes, blobs = [], {}
    for name, item in sorted(selected.items()):
        previous = current(project, name)
        if not same(previous, item):
            changes.append({"path": name, "before": describe(previous), "after": describe(item)})
            if item is not None:
                blobs[pkg.digest(item["data"])] = item["data"]
    changes.sort(key=lambda x: (x["path"] == ".clo-author.json", x["path"] == "framework/generated-manifest.json", x["path"]))
    return changes, blobs


def stage_plan(plan, stage, blobs, triples):
    if stage is not None:
        stage.mkdir(mode=0o700, parents=False)
        for sha, data in blobs.items():
            pkg.put(stage, "files/" + sha, {"data": data, "mode": 0o600})
        for name, versions in triples.items():
            for side, item in versions.items():
                if item is not None:
                    pkg.put(stage, "comparisons/" + name + "/" + side,
                            {"data": item["data"], "mode": 0o600})
        pkg.put(stage, "plan.json", {"data": pkg.json_bytes(plan), "mode": 0o600})


def validate_change(change, operation="upgrade"):
    if not isinstance(change, dict) or not isinstance(change.get("path"), str):
        raise pkg.PackageError("Malformed planned change")
    name = change["path"]
    if operation not in ("upgrade", "new", "adopt", "migrate"):
        raise pkg.PackageError("Unsupported transaction operation")
    if operation == "new":
        parts = name.split("/")
        if (change.get("before") is not None or not name or name.startswith("/") or "\\" in name
                or any(p in ("", ".", "..", ".git", "state") for p in parts)
                or name.startswith(".clo-author/upgrades/")):
            raise pkg.PackageError("Unsafe new-project change: " + name)
    elif not pkg.permitted(name, generated=True, internal=True):
        raise pkg.PackageError("Change outside upgrade ownership: " + name)
    editable_config = operation in ("adopt", "migrate") and name in (
        "PROJECT.md", ".claude/settings.json", ".codex/hooks.json")
    if name in pkg.CUSTOM and change.get("before") is not None and not editable_config:
        raise pkg.PackageError("Cannot replace existing project configuration: " + name)
    for key in ("before", "after"):
        item = change.get(key)
        if item is not None and (not isinstance(item, dict) or
                not isinstance(item.get("sha256"), str) or
                not re.fullmatch(r"[0-9a-f]{64}", item["sha256"]) or
                not isinstance(item.get("mode"), int) or not 0 <= item["mode"] <= 0o777):
            raise pkg.PackageError("Invalid change descriptor: " + name)


def staged_blob(stage, description, folder="files"):
    if description is None:
        return None
    item = pkg.read_file(stage, folder + "/" + description["sha256"])
    if pkg.digest(item["data"]) != description["sha256"]:
        raise pkg.PackageError("Staged content hash mismatch")
    item["mode"] = description["mode"]
    return item


@contextmanager
def lock(project):
    path = pkg.safe(project, ".clo-author/upgrades/upgrade.lock")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    ignore = pkg.safe(project, ".clo-author/upgrades/.gitignore")
    if not ignore.exists():
        pkg.put(project, ".clo-author/upgrades/.gitignore", {"data": b"*\n", "mode": 0o600})
    fd = os.open(path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise pkg.PackageError("Another upgrade/rollback holds the project lock") from error
        yield
    finally:
        os.close(fd)


def write_state(backup, state):
    pkg.put(backup, "journal.json", {"data": pkg.json_bytes(state), "mode": 0o600})


def restore(project, backup, state):
    # Validate every current file and every backup before restoring any file.
    restore_items = []
    for change in state["changes"]:
        validate_change(change, state.get("operation", "upgrade"))
        now = describe(current(project, change["path"]))
        if now not in (change["before"], change["after"]):
            raise pkg.PackageError("Concurrent edit preserved; manual recovery needed: " + change["path"])
        item = staged_blob(backup, change["before"], "before")
        if now != change["before"]:
            restore_items.append((change, item))
    for change, item in reversed(restore_items):
        path = pkg.safe(project, change["path"])
        if describe(current(project, change["path"])) != change["after"]:
            raise pkg.PackageError("File changed during rollback: " + change["path"])
        if item is None:
            path.unlink()
        else:
            pkg.put(project, change["path"], item)
    state["status"] = "rolled-back"
    write_state(backup, state)


def apply_plan(plan_path, expected_sha256):
    plan_path = pkg.root_path(plan_path)
    stage = plan_path.parent
    plan_bytes = plan_path.read_bytes()
    if not isinstance(expected_sha256, str) or pkg.digest(plan_bytes) != expected_sha256:
        raise pkg.PackageError("Reviewed plan hash mismatch; inspect a newly prepared plan before applying")
    plan = json.loads(plan_bytes)
    if not isinstance(plan, dict) or plan.get("schema_version") != 1 or plan.get("status") != "ready" or plan.get("conflicts"):
        raise pkg.PackageError("Only a conflict-free supported plan can be applied")
    project, source = pkg.root_path(plan["project"]), pkg.root_path(plan["source"])
    changes = plan.get("changes")
    if not isinstance(changes, list) or len({c.get("path") for c in changes}) != len(changes):
        raise pkg.PackageError("Malformed or duplicate planned changes")
    prepared = []
    for change in changes:
        validate_change(change)
        prepared.append((change, staged_blob(stage, change["after"])))
    if pkg.fingerprint(pkg.load_release(source)) != plan.get("source_fingerprint"):
        raise pkg.PackageError("Source changed after planning; prepare a new plan")
    if inventory(project) != plan.get("observed"):
        raise pkg.PackageError("Project changed after planning; prepare a new plan")
    return apply_prepared(plan, prepared, expected_sha256,
                          lambda: inventory(project) == plan["observed"])


def apply_prepared(plan, prepared, expected_sha256, verify, operation="upgrade"):
    """One backup/lock/recovery implementation for validated install and update plans."""
    project = pkg.root_path(plan["project"])
    changes = plan["changes"]
    for change, _ in prepared:
        validate_change(change, operation)
    if not verify():
        raise pkg.PackageError("Project changed before apply")
    if not changes:
        return {"status": "unchanged", "configuration_actions": plan.get("configuration_actions", [])}
    with lock(project):
        if not verify():
            raise pkg.PackageError("Project changed before apply")
        for change, _ in prepared:
            if describe(current(project, change["path"])) != change["before"]:
                raise pkg.PackageError("Stale planned target: " + change["path"])
        transaction = {"schema_version": 1, "project": str(project), "nonce": uuid.uuid4().hex,
                       "changes": changes, "reviewed_plan_sha256": expected_sha256}
        if operation != "upgrade":
            # Older rollback implementations must not misinterpret broader install ownership.
            transaction.update(schema_version=2, operation=operation)
        transaction_bytes = pkg.json_bytes(transaction)
        backup_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + pkg.digest(transaction_bytes)
        backup = pkg.safe(project, ".clo-author/upgrades/" + backup_id)
        backup.mkdir(mode=0o700, parents=True)
        for change, _ in prepared:
            if change["before"] is not None:
                item = current(project, change["path"])
                pkg.put(backup, "before/" + change["before"]["sha256"], dict(item, mode=0o600))
        pkg.put(backup, "transaction.json", {"data": transaction_bytes, "mode": 0o600})
        state = dict(transaction, status="prepared")
        write_state(backup, state)
        try:
            for change, item in prepared:
                if describe(current(project, change["path"])) != change["before"]:
                    raise pkg.PackageError("Concurrent change before write: " + change["path"])
                if item is None:
                    pkg.safe(project, change["path"]).unlink()
                else:
                    pkg.put(project, change["path"], item)
            state["status"] = "applied"
            write_state(backup, state)
        except Exception:
            try:
                restore(project, backup, state)
            except (OSError, pkg.PackageError) as recovery:
                state["status"] = "recovery-required"
                state["recovery_error"] = str(recovery)
                write_state(backup, state)
            raise
    return {"status": "applied", "backup": backup_id, "changed_files": len(changes),
            "configuration_actions": plan.get("configuration_actions", []),
            "host_verification": plan["host_verification"]}


def rollback(project, backup_id):
    project = pkg.root_path(project)
    if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-[0-9a-f]{64}", backup_id):
        raise pkg.PackageError("Invalid backup ID")
    backup = pkg.safe(project, ".clo-author/upgrades/" + backup_id)
    transaction_bytes = pkg.safe(backup, "transaction.json").read_bytes()
    if pkg.digest(transaction_bytes) != backup_id.split("-", 1)[1]:
        raise pkg.PackageError("Backup transaction hash mismatch")
    transaction = json.loads(transaction_bytes)
    state = pkg.adapters.read_json(pkg.safe(backup, "journal.json"))
    if state.get("schema_version") not in (1, 2) or not isinstance(state.get("changes"), list):
        raise pkg.PackageError("Unsupported backup journal")
    if any(state.get(k) != v for k, v in transaction.items()):
        raise pkg.PackageError("Backup journal differs from the immutable transaction")
    if state.get("status") == "rolled-back":
        return {"status": "already-rolled-back", "backup": backup_id}
    with lock(project):
        restore(project, backup, state)
    return {"status": "rolled-back", "backup": backup_id}


def parse_resolutions(args):
    result = {}
    for action, values in (("local", args.keep_local), ("incoming", args.take_upstream), ("file", args.resolve)):
        for value in values:
            if action == "file":
                if "=" not in value:
                    raise pkg.PackageError("--resolve requires RELATIVE_PATH=RESOLVED_FILE")
                name, value = value.split("=", 1)
            else:
                name, value = value, None
            if name in result:
                raise pkg.PackageError("Duplicate resolution: " + name)
            result[name] = (action, value)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    plan = modes.add_parser("plan", help="Read-only by default; optional external stage saves a reviewable candidate")
    plan.add_argument("--source", required=True)
    plan.add_argument("--project", required=True)
    plan.add_argument("--stage", help="New directory outside source/project; creates plan.json and comparison files")
    plan.add_argument("--baseline", help="Explicit supported old distribution when project baseline is absent")
    plan.add_argument("--keep-local", action="append", default=[], metavar="PATH")
    plan.add_argument("--take-upstream", action="append", default=[], metavar="PATH")
    plan.add_argument("--resolve", action="append", default=[], metavar="PATH=FILE")
    apply = modes.add_parser("apply", help="Revalidate and apply one staged plan with recovery backups")
    apply.add_argument("--plan", required=True)
    apply.add_argument("--expect-sha256", required=True, help="Digest recorded when the staged plan was reviewed")
    undo = modes.add_parser("rollback", help="Restore a recorded update; refuse to overwrite later edits")
    undo.add_argument("--project", required=True)
    undo.add_argument("--backup", required=True)
    args = parser.parse_args()
    try:
        if args.mode == "plan":
            result = make_plan(args.source, args.project, args.stage, args.baseline, parse_resolutions(args))
            print(json.dumps({"status": result["status"], "changes": len(result["changes"]),
                              "conflicts": result["conflicts"], "configuration_actions": result["configuration_actions"],
                              "plan": str(Path(args.stage) / "plan.json") if args.stage else None,
                              "plan_sha256": pkg.digest(pkg.json_bytes(result)),
                              "actions": result["actions"]}, indent=2))
            return 1 if result["conflicts"] else 0
        result = apply_plan(args.plan, args.expect_sha256) if args.mode == "apply" else rollback(args.project, args.backup)
        print(json.dumps(result, indent=2))
        return 0
    except (pkg.PackageError, pkg.adapters.AdapterError, OSError, ValueError, KeyError, TypeError) as error:
        print("clo-author: " + str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
