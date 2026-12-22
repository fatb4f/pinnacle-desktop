"""Exercise real CUE, filesystem and Git checks in disposable repositories."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CHECK = HERE.relative_to(ROOT) / "check.py"


class TreeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.git("init", "-q")
        # Mirror names only. Keep the module and checker usable in isolation.
        paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        for name in paths.decode().split("\0"):
            if not name:
                continue
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if name == "cue.mod/module.cue" or path.parent == self.root / CHECK.parent:
                shutil.copyfile(ROOT / name, path)
            else:
                path.touch()
        self.git("add", "-f", ".")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True)

    def check(self, *, index=False, error=None):
        result = subprocess.run(
            [sys.executable, "-I", self.root / CHECK, *(["--index"] if index else [])],
            cwd=self.root / "docs", capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, int(error is not None), result.stderr)
        if error:
            self.assertIn(error, result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_clean_and_extensible(self):
        (self.root / "src/pinnacle_desktop/extra.py").touch()
        (self.root / "tests/another.py").touch()
        self.check()
        self.git("add", ".")
        self.check(index=True)

    def test_root_files_and_hidden_names(self):
        for name in ("stray.py", ".scratch", "_private", "#shadow", "plan.json",
                     ".agents/private.log"):
            with self.subTest(name=name):
                path = self.root / name
                path.touch()
                self.check(error=path.name)
                path.unlink()

    def test_empty_and_misplaced_directories(self):
        for name in ("junk", "src/misc", "crates/other"):
            with self.subTest(name=name):
                path = self.root / name
                path.mkdir()
                self.check(error=path.name)
                path.rmdir()

    def test_missing_and_wrong_kind(self):
        for name in ("README.md", "AGENTS.md", ".agents/AGENTS.md", ".agents/environment.json",
                     "uv.lock", "src/cue/app.cue", "crates/signal-contract/Cargo.toml"):
            with self.subTest(name=name):
                path = self.root / name
                path.unlink()
                self.check(error=path.name)
                path.mkdir()
                self.check(error=path.name)
                path.rmdir()
                path.touch()

    def test_link_never_counts_as_a_file(self):
        path = self.root / "README.md"
        path.unlink()
        path.symlink_to("AGENTS.md")
        self.check(error="symlink")
        self.git("add", "README.md")
        self.check(index=True, error="120000")

    def test_local_collector_link_only(self):
        folder = self.root / "bin"
        folder.mkdir()
        link = folder / "otelcol"
        link.symlink_to("/unused/collector")
        self.check()
        self.git("add", "-f", "bin")
        self.check(index=True, error="120000")
        (folder / "extra").touch()
        self.check(error="extra")
        (folder / "extra").unlink()
        link.unlink()
        link.touch()
        self.check(error="otelcol")

    def test_gitlink(self):
        self.git("update-index", "--add", "--cacheinfo", "160000," + "1" * 40 + ",docs/vendor")
        self.check(index=True, error="160000")

    def test_local_artifacts_cannot_be_staged(self):
        for name in (".venv", "crates/desktop-native/target", "tests/__pycache__"):
            (self.root / name).mkdir()
            (self.root / name / "local").touch()
        self.check()
        self.git("add", "-f", ".")
        self.check(index=True, error="tracked local artifact")

    def test_index_independent_of_unstaged_files(self):
        path = self.root / "extra\tname\n.txt"
        path.touch()
        self.check(index=True)
        self.git("add", path.name)
        path.unlink()
        self.check()
        self.check(index=True, error="field not allowed")

    def test_staged_deletion(self):
        self.git("rm", "--cached", "-q", "-f", "pyproject.toml")
        self.check()
        self.check(index=True, error="pyproject.toml")


if __name__ == "__main__":
    unittest.main()
