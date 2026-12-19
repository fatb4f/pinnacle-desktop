"""Compatibility entry point for the original worker graph check."""

import runpy
from pathlib import Path

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).with_name("check_issues.py")), run_name="__main__")
