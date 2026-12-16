"""Run the template's projection and drift checks for this sibling package."""
import argparse
from pathlib import Path
from runpy import run_path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT.parent / "template/scripts/project.py"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="regenerate main.cue")
    run_path(str(TEMPLATE))["project"](ROOT, parser.parse_args().write)
