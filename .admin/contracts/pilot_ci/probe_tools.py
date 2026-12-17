"""Measure the selected tool environment without loading candidate code."""

import hashlib
import importlib.metadata
import json
from pathlib import Path
import shutil
import subprocess
import sys


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def probe():
    packages = {}
    for name in ("pydantic", "pydantic-core", "annotated-types", "typing-extensions", "typing-inspection"):
        dist = importlib.metadata.distribution(name)
        # RECORD alone does not measure installed bytes. Hash the installed files.
        if not dist.files:
            raise ValueError("missing installed file inventory: " + name)
        files = {}
        for item in sorted(dist.files, key=str):
            path = Path(dist.locate_file(item))
            if ".pyc" in path.suffixes or "__pycache__" in path.parts:
                continue
            if not path.is_file() or path.is_symlink():
                raise ValueError("missing or linked installed file: " + name)
            if not path.resolve().is_relative_to(Path(sys.prefix).resolve()):
                raise ValueError("installed file escapes selected environment: " + name)
            files[str(item)] = sha(path)
        if not files:
            raise ValueError("empty installed file inventory: " + name)
        packages[name] = {"version": dist.version, "filesDigest": sha_json(files)}
    cue = shutil.which("cue")
    git = shutil.which("git")
    if not cue or not git:
        raise ValueError("CUE and Git are required")
    return {
        "python": {"version": ".".join(map(str, sys.version_info[:3])), "sha256": sha(Path(sys.executable).resolve())},
        "cue": {"version": subprocess.check_output([cue, "version"], text=True).splitlines()[0], "sha256": sha(cue)},
        "git": {"version": subprocess.check_output([git, "--version"], text=True).strip(), "sha256": sha(git)},
        "packages": packages,
    }


def sha_json(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


if __name__ == "__main__":
    print(json.dumps(probe(), sort_keys=True))
