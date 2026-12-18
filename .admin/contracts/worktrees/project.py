"""Check projections by default. Use --write after reviewing the contract."""

import argparse
from pathlib import Path
import subprocess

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
guide = ROOT / ".agents/AGENTS.md"
if export("instructions.guide").strip() != guide.relative_to(ROOT).as_posix():
    raise SystemExit("Instruction path does not match the repository tree contract")
if guide.parent.is_symlink() or adapter.is_symlink():
    raise SystemExit("Refusing a symlink in the projection paths")
before, rest = adapter.read_text().split("# Begin CUE policy\n")
_, after = rest.split("# End CUE policy\n")
files = {
    adapter: before
    + "# Begin CUE policy\n"
    + export("python")
    + "\n\n# End CUE policy\n"
    + after,
    guide: export("instructions.repository"),
    ROOT / "AGENTS.md": export("instructions.root"),
    HERE / "DESKTOP.md": export("desktop"),
}
for path in files:
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise SystemExit(f"Expected a regular file at {path.relative_to(ROOT)}")
if args.write:
    guide.parent.mkdir(exist_ok=True)
for path, value in files.items():
    if path.is_file() and path.read_bytes() == value.encode("utf-8"):
        continue
    if args.write:
        path.write_text(value, encoding="utf-8")
    else:
        raise SystemExit(f"Projection drift in {path.relative_to(ROOT)}")
