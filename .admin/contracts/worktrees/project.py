"""Check projections by default. Use --write after reviewing the contract."""

import argparse
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
parser = argparse.ArgumentParser()
parser.add_argument("--write", action="store_true")
args = parser.parse_args()
subprocess.run(["cue", "vet", "-c", "."], cwd=HERE, check=True)


def export(field):
    return (
        subprocess.check_output(
            ["cue", "export", ".", "-e", field, "--out", "text"],
            cwd=HERE,
            text=True,
        ).rstrip()
        + "\n"
    )


adapter = ROOT / ".admin/worktrees.py"
before, rest = adapter.read_text().split("# Begin CUE policy\n")
_, after = rest.split("# End CUE policy\n")
files = {
    adapter: before
    + "# Begin CUE policy\n"
    + export("python")
    + "\n\n# End CUE policy\n"
    + after,
    ROOT / "AGENTS.md": export("instructions.repository"),
    HERE / "DESKTOP.md": export("desktop"),
}
for path, value in files.items():
    if args.write:
        path.write_text(value)
    elif not path.is_file() or path.read_bytes() != value.encode():
        raise SystemExit(f"Projection drift in {path.name}")
