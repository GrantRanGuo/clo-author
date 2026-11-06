"""Build hook test fixtures from framework sources without following local data links."""
from pathlib import Path
import shutil


def copy_test_framework(project, destination):
    source = Path(project) / "framework"
    if source.is_symlink():
        raise ValueError("The test framework root must be a real directory")

    def skip(directory, names):
        return [n for n in names if n in {"data", "mirror", "__pycache__"} or (Path(directory) / n).is_symlink()]

    shutil.copytree(source, destination, symlinks=True, ignore=skip)
