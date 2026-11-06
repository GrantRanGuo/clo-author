#!/usr/bin/env python3
"""Compatibility wrapper for the shared clo-author runtime."""
import runpy
import sys
from pathlib import Path
sys.argv = [str(Path(__file__).resolve().parents[2] / "scripts/run_hook.py"), "--host", "claude", "--handler", "lifecycle"]
runpy.run_path(sys.argv[0], run_name="__main__")
