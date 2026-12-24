"""Validated project-owned manuscript paths. Standard library, Python 3.9+."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat

CONFIG = "project-layout.json"
DEFAULT = {"schema_version": 1, "manuscript": {
    "directory": "manuscript", "main": "main.tex", "tables": "tables",
    "figures": "figures", "talks": "talks", "bibliography": "Bibliography_base.bib"}}
RESERVED = {"data", "explorations", "scripts", "framework", "templates", "quality_reports",
            "reference", "master_supporting_docs", "coauthor_meetings", "tests", "guide"}


class LayoutError(ValueError):
    """Missing schema support, unsafe paths or malformed project configuration."""


def relative(value):
    if (not isinstance(value, str) or not value or len(value) > 400
            or any(not (c.isalnum() or c in " /_.-") for c in value)
            or any(not p or p in {".", ".."} or p.startswith((".", "-"))
                   or p != p.strip() for p in value.split("/"))):
        raise LayoutError("Layout paths must be ordinary relative paths without traversal or hidden components")
    return value


def checked_path(root, value):
    path = Path(root) / relative(value)
    for part in (path, *path.parents):
        if part == Path(root).parent:
            break
        if part.is_symlink():
            raise LayoutError("Layout paths cannot traverse symlinks: " + value)
        if part != path and part.exists() and not part.is_dir():
            raise LayoutError("Layout parent is not a directory: " + value)
    return path


class Layout:
    def __init__(self, root, config, *, validate_locations=True):
        self.root = Path(root)
        if (not isinstance(config, dict) or set(config) != {"schema_version", "manuscript"}
                or type(config["schema_version"]) is not int or config["schema_version"] != 1):
            raise LayoutError("project-layout.json requires schema_version 1 and manuscript settings")
        fields = config["manuscript"]
        if not isinstance(fields, dict) or set(fields) != set(DEFAULT["manuscript"]):
            raise LayoutError("Manuscript layout requires directory, main, tables, figures, talks and bibliography")
        self.values = {key: relative(value) for key, value in fields.items()}
        self.directory = fields["directory"]
        if self.directory.split("/")[0].casefold() in RESERVED:
            raise LayoutError("Manuscript directory overlaps a reserved project area")
        self.main = fields["main"]
        if not self.main.endswith(".tex"):
            raise LayoutError("Main manuscript file must end in .tex")
        self.tables, self.figures, self.talks = (fields[k] for k in ("tables", "figures", "talks"))
        for actual, other in ((self.tables, "figures"), (self.figures, "tables")):
            if actual.casefold() == other or actual.casefold().startswith(other + "/"):
                raise LayoutError("Result directories cannot overlap the opposite logical target alias")
        dirs = [self.tables.casefold(), self.figures.casefold(), self.talks.casefold()]
        if any(a == b or a.startswith(b + "/") or b.startswith(a + "/")
               for i, a in enumerate(dirs) for b in dirs[i + 1:]):
            raise LayoutError("Table, figure and talk directories must be disjoint")
        prefix = self.directory.casefold()
        if any(d == prefix or d.startswith(prefix + "/") or prefix.startswith(d + "/") for d in dirs[:2]):
            raise LayoutError("Result directory names must not overlap the manuscript path prefix")
        if any(self.main.casefold() == d or self.main.casefold().startswith(d + "/") for d in dirs):
            raise LayoutError("Main manuscript cannot be inside a result or talk directory")
        self.bibliography = fields["bibliography"]
        if (not self.bibliography.endswith(".bib")
                or self.bibliography.split("/")[0].casefold() in RESERVED):
            raise LayoutError("Bibliography must be a .bib file outside reserved project areas")
        files = (self.path(self.main), self.bibliography, self.path("PROMOTIONS.md"), self.path("latexmkrc"))
        for index, first in enumerate(files):
            for second in files[index + 1:]:
                a, b = first.casefold(), second.casefold()
                if a == b or a.startswith(b + "/") or b.startswith(a + "/"):
                    raise LayoutError("Configured file paths must not overlap")
        for directory in (self.directory, self.path(self.tables), self.path(self.figures), self.path(self.talks)):
            for filename in files:
                if (directory.casefold() == filename.casefold()
                        or directory.casefold().startswith(filename.casefold() + "/")):
                    raise LayoutError("Configured directory overlaps a configured file")
        if any(self.bibliography.casefold().startswith(self.path(d).casefold() + "/")
               for d in (self.tables, self.figures, self.talks)):
            raise LayoutError("Bibliography cannot be inside a result or talk directory")
        if validate_locations:
            for name in self.paths().values():
                checked_path(self.root, name)
            for name in files:
                p = checked_path(self.root, name)
                if p.exists() and not p.is_file():
                    raise LayoutError("Configured file is not a regular file: " + name)
            for name in (self.directory, self.path(self.tables), self.path(self.figures), self.path(self.talks)):
                p = checked_path(self.root, name)
                if p.exists() and not p.is_dir():
                    raise LayoutError("Configured directory is not a directory: " + name)
        self.config = {"schema_version": 1, "manuscript": dict(self.values)}

    def path(self, relative_path):
        return self.directory + "/" + relative_path

    def paths(self):
        return {"directory": self.directory, "main": self.path(self.main),
                "tables": self.path(self.tables), "figures": self.path(self.figures),
                "talks": self.path(self.talks), "bibliography": self.bibliography,
                "ledger": self.path("PROMOTIONS.md"), "latexmkrc": self.path("latexmkrc")}

    @property
    def fingerprint(self):
        return hashlib.sha256(json.dumps(self.config, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def result_target(self, value):
        if (not isinstance(value, str) or not value or "\\" in value
                or any(c in value for c in "\n\r\x00|")
                or any(p in {"", ".", ".."} for p in value.split("/"))):
            raise LayoutError("Promotion target must be an ordinary relative path")
        if value.startswith(self.directory + "/"):
            value = value[len(self.directory) + 1:]
        if any(value.startswith(name + "/") for name in (self.tables, self.figures)):
            return value
        for alias, actual in (("tables", self.tables), ("figures", self.figures)):
            if value.startswith(alias + "/"):
                value = actual + value[len(alias):]
                break
        if not any(value.startswith(name + "/") for name in (self.tables, self.figures)):
            raise LayoutError("Promotion target must be within the configured tables or figures directory")
        return value

    def source_allowed(self, value):
        parts, prefix = PurePosixPath(value).parts, PurePosixPath(self.directory).parts
        if value == self.bibliography or len(parts) == 1 and value.endswith(".bib"):
            return True
        if parts[:len(prefix)] != prefix or len(parts) <= len(prefix):
            return False
        child = "/".join(parts[len(prefix):]).casefold()
        excluded = {"talks", "quarto", "replication", self.talks.casefold()}
        return not any(child == name or child.startswith(name + "/") for name in excluded)


def decode(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise LayoutError("Duplicate layout field: " + key)
            result[key] = value
        return result
    try:
        return json.loads(raw, object_pairs_hook=unique)
    except (ValueError, UnicodeError) as exc:
        raise LayoutError("Invalid project-layout.json: " + str(exc)) from exc


def load_layout(root, *, validate_locations=True):
    """Validate config; read-only inventories may skip locations they independently refuse to follow."""
    root = Path(root).absolute()
    path = checked_path(root, CONFIG)
    if not path.exists():
        return Layout(root, DEFAULT, validate_locations=validate_locations)
    def identity(meta):
        return (meta.st_dev, meta.st_ino, meta.st_mode, meta.st_nlink, meta.st_size, meta.st_mtime_ns, meta.st_ctime_ns)

    try:
        meta = path.lstat()
        parent = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            descriptor = os.open(CONFIG, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
            with os.fdopen(descriptor, "rb") as stream:
                opened = os.fstat(stream.fileno())
                if (not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1 or opened.st_size > 16384
                        or identity(meta) != identity(opened)):
                    raise LayoutError("project-layout.json must be an unchanged regular single-link file under 16 KiB")
                data = stream.read(16385)
                if (identity(opened) != identity(os.fstat(stream.fileno()))
                        or identity(opened) != identity(path.lstat())):
                    raise LayoutError("project-layout.json changed while reading")
        finally:
            os.close(parent)
    except OSError as exc:
        raise LayoutError("Cannot safely read project-layout.json: " + str(exc)) from exc
    if len(data) > 16384:
        raise LayoutError("project-layout.json exceeds 16 KiB")
    return Layout(root, decode(data), validate_locations=validate_locations)
