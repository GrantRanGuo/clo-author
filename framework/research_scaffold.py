"""Read-only coverage of research paths. Never add these to package ownership."""

from contextlib import ExitStack
import os
from pathlib import Path
import stat
import unicodedata

from .project_layout import DEFAULT

GROUPS = {
    "data": ("data", ("raw", "cleaned", "docs"), "SOURCES.md"),
    "explorations": ("explorations", ("ARCHIVE",), "README.md"),
    "reference": ("reference", ("papers", "slides", "own-work"), "VERIFICATION.md"),
    "manuscript": ("manuscript", (), None),  # Resolved from the effective layout.
    "scripts": ("scripts", ("python", "R", "stata"), None),
    "meetings": ("coauthor_meetings", ("reports", "minutes"), "README.md"),
    "reports": ("quality_reports", ("plans", "session_logs", "merges"), None),
}

# Names are signals to pause a group, never instructions to redirect a write.
ALTERNATIVES = {
    "data": ("inputs", "datasets"),
    "data/raw": ("original", "raw_data"),
    "data/cleaned": ("clean", "processed"),
    "explorations": ("exploration",),
    "reference": ("references", "literature"),
    "reference/papers": ("pdfs",),
    "manuscript": ("paper", "draft"),
    "scripts": ("code",),
    "coauthor_meetings": ("meetings",),
}

# A custom manuscript path must never turn a project file into a directory.
ROOT_FILES = {"agents.md", "claude.md", "project.md", "project-layout.json", "memory.md",
              "readme.md", "session_report.md", "bibliography_base.bib"}

# Use the actual writer pair, including the helper that appends a record.
# A December preview carried the November version label with the newer writer.
WRITERS = {
    ("f1d4ea170f237c18b0e288493b282d552c0eec8518c1b0d701041b5cf60c12d6",
     "b8c29959cd247b62b99a99a336291f0cbaf20cb0f5106b56590d7530dfbbb639"): 7,
    ("651bbfeea3e9c38cd08c8ea35f5a7f542a9d9d166c6d06f81f30b6da9cef6c97",
     "143c9986e8e8739cdab1637658673b3189509c049859642ad6eaf56fa3543521"): 8,
    # The Stata reminder changes only the promotion command's user feedback.
    ("651bbfeea3e9c38cd08c8ea35f5a7f542a9d9d166c6d06f81f30b6da9cef6c97",
     "61298d1999437ef3c85c0040dd50bed33059addac1c192091b9461f98a43a615"): 8,
}


def selection(value):
    if value is None:
        return list(GROUPS)
    names = [s.strip() for s in value.split(",")]
    if len(set(names)) != len(names) or any(n not in GROUPS for n in names):
        raise ValueError("Choose unique scaffold groups from " + ", ".join(GROUPS))
    return [name for name in GROUPS if name in names]


def key(name):
    return unicodedata.normalize("NFC", name.casefold())


class Held(Exception):
    """An unsafe or ambiguous location stops this group only."""

    def __init__(self, path, reason):
        super().__init__(reason)
        self.path = path


def identity(info):
    result = {"device": info.st_dev, "inode": info.st_ino, "mode": stat.S_IMODE(info.st_mode)}
    if stat.S_ISREG(info.st_mode):
        result.update(kind="file", changed_ns=info.st_ctime_ns)
    else:
        result.update(kind="directory")
    return result


class Locations:
    """Inspect bounded names through directory descriptors, never through links."""

    def __init__(self, root, stack, mirror):
        self.root = root
        self.stack = stack
        self.parents = {}
        self.identities = {}
        self.mirror = mirror

    def directory(self, name):
        if name not in self.parents:
            flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
            if name:
                parent, _, child = name.rpartition("/")
                descriptor = os.open(child, flags, dir_fd=self.directory(parent)[0])
            else:
                descriptor = os.open(self.root, flags)
            self.stack.callback(os.close, descriptor)
            if name and self.identities.get(name) != identity(os.fstat(descriptor)):
                raise Held(name, "Parent changed during inspection")
            names = {}
            for actual in sorted(os.listdir(descriptor)):
                names.setdefault(key(actual), []).append(actual)
            self.parents[name] = descriptor, names
        return self.parents[name]

    def exists(self, name, kind):
        """Check all components, including ambiguous ancestors of a missing path."""
        if self.mirror and (key(name) == self.mirror or key(name).startswith(self.mirror + "/")):
            raise Held(name, "Configured data mirror is excluded")
        # A custom layout cannot turn the stock result trees into general
        # research directories. Only their directory entries may be observed.
        if key(name).startswith(("manuscript/tables/", "manuscript/figures/")):
            raise Held(name, "Inside a protected result tree")
        if not self.root.exists():
            return False
        parent = ""
        for part in name.split("/"):
            path = parent + "/" + part if parent else part
            descriptor, names = self.directory(parent)
            matches = names.get(key(part))
            if not matches:
                alternatives = [a for a in ALTERNATIVES.get(path, ()) if key(a) in names]
                if path == "manuscript":
                    alternatives.extend(n for n in names if n.endswith(".tex"))
                if alternatives:
                    actual = names[key(alternatives[0])][0]
                    raise Held(path, "Possible alternative: " + (parent + "/" if parent else "") + actual)
                return False
            if matches != [part]:
                raise Held(path, "Case or Unicode collision: " + ", ".join(matches))
            info = os.stat(part, dir_fd=descriptor, follow_symlinks=False)
            if stat.S_ISLNK(info.st_mode):
                raise Held(path, "Symbolic link")
            if path == name and kind == "file":
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise Held(path, "Expected a regular single-link file")
            elif not stat.S_ISDIR(info.st_mode):
                raise Held(path, "Expected a directory")
            self.identities[path] = identity(info)
            parent = path
        return True


def group_paths(group, layout):
    """Produce exact candidates and the subset eligible for empty placeholders."""
    root, children, document = GROUPS[group]
    if group == "manuscript":
        root = layout.directory
        children = (layout.tables, layout.figures, layout.talks)
        if layout.config == DEFAULT:
            children += ("sections", "preambles", "replication", "supplementary")
    leaves = {root + "/" + child for child in children}
    directories = {root} | leaves
    for name in list(directories):
        directories.update(str(p) for p in Path(name).parents if str(p) != ".")
    if group == "manuscript" and layout.config != DEFAULT:
        leaves = set()  # Custom layout has no corresponding curated placeholders.
    leaves -= {"data/raw", layout.path(layout.tables), layout.path(layout.figures)}
    return sorted(directories), leaves, root + "/" + document if document else None


def inspect(project, layout, groups, *, mode, writer, mirror=None):
    """Separate observed paths from eligibility. Never open research files."""
    report = {
        "mode": mode, "apply_enabled": False, "groups": groups,
        "out_of_scope": [g for g in GROUPS if g not in groups],
        "layout": layout.paths(), "writer": writer, "warnings": [], "blocked": [],
        "missing": {"directories": [], "files": []}, "preserved": [],
    }
    if not groups:
        report["status"] = "excluded"
        return report
    missing, issues, warnings = report["missing"], report["blocked"], report["warnings"]
    with ExitStack() as stack:
        probe = Locations(project, stack, mirror)
        for group in groups:
            dirs, placeholders, document = group_paths(group, layout)
            absent, files = [], []
            try:
                if group == "manuscript" and key(layout.directory.split("/")[0]) in ROOT_FILES:
                    raise Held(layout.directory, "Manuscript directory overlaps a reserved project file")
                if len({key(p) for p in dirs}) != len(dirs):
                    raise Held(layout.directory, "Configured directories have case or Unicode aliases")
                for path in dirs:
                    if probe.exists(path, "directory"):
                        report["preserved"].append(path)
                    else:
                        absent.append(path)
                        if path in placeholders:
                            if mirror == key(path + "/.gitkeep"):
                                raise Held(path, "Configured data mirror is excluded")
                            files.append(path + "/.gitkeep")
                if document:
                    path = document
                    if probe.exists(document, "file"):
                        report["preserved"].append(document)
                    else:
                        files.append(document)
                if group == "manuscript" and layout.directory not in absent:
                    path = layout.path("PROMOTIONS.md")
                    if not probe.exists(path, "file"):
                        warnings.append("No " + path + ". Review prior outputs separately. "
                                        "Only the promotion tool maintains this ledger.")
            except Held as error:
                issues.append({"group": group, "path": error.path, "reason": str(error)})
                continue
            except OSError as error:
                issues.append({"group": group, "path": path, "reason": error.strerror})
                continue
            missing["directories"].extend(absent)
            missing["files"].extend(files)
            if group == "data":
                if document in files:
                    warnings.append("Data ingestion requires data/SOURCES.md. An empty ledger cannot "
                                    "establish prior registrations.")
                    if writer["columns"] is None:
                        issues.append({"group": group, "path": document,
                                       "reason": "Unknown writer pair. Review before initializing a ledger."})
                elif writer["columns"] is None:
                    warnings.append("Existing ledger preserved. The local writer is unrecognized.")
                else:
                    warnings.append("Existing source ledger preserved. Reader compatibility is unverified.")
            if group == "explorations" and document in files and "explorations" not in absent:
                warnings.append("Existing exploration history is unknown. No prior work was indexed.")
    held = {issue["path"] for issue in issues}
    eligible = [name for name in missing["files"] if name not in held]
    gaps = bool(eligible or missing["directories"])
    if issues:
        report["status"] = "partial" if gaps else "blocked"
    else:
        report["status"] = "missing" if gaps else "complete"
    if mode == "preview":
        report["proposed"] = {"directories": list(missing["directories"]), "files": eligible}
        report["bindings"] = {"existing": probe.identities, "mirror": mirror, "layout": layout.config,
                              "directory_mode": 0o700}
    return report


def summary(report):
    """Keep paths requiring a decision visible without printing the full plan."""
    result = {k: report[k] for k in ("status", "mode", "apply_enabled", "out_of_scope", "blocked", "warnings")}
    result["missing_directories"] = report["missing"]["directories"]
    result["missing_files"] = report["missing"]["files"]
    result["preserved_count"] = len(report["preserved"])
    result["writer_columns"] = report["writer"].get("columns")
    if "proposed" in report:
        paths = report["proposed"]
        result.update(proposed_directories=len(paths["directories"]), proposed_files=len(paths["files"]),
                      notice="Create missing paths only. Review blocked paths separately." if report["apply_enabled"]
                      else "Read-only preview. Apply requires a reviewed, conflict-free external stage.")
    return result
