"""Reuse the template's registry validator and project the reviewed README."""
import argparse
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = runpy.run_path(str(ROOT.parent / "template/scripts/project.py"))


def project(write=False):
    cue = TEMPLATE["cue"]
    cue("vet", "-c", "./modules", cwd=ROOT)
    TEMPLATE["project"](ROOT, write)
    cue("vet", "-c", "./...", cwd=ROOT)
    document = cue("export", ".", "-e", "proposal", "--out", "text", cwd=ROOT)
    TEMPLATE["emit"](ROOT / "README.md", document, write)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="regenerate main.cue and README.md")
    project(parser.parse_args().write)
