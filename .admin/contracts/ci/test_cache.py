"""Synthetic, offline cache regression fixtures."""

import hashlib
import importlib.util
import tarfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

SPEC = importlib.util.spec_from_file_location(
    "asset_cache", Path(__file__).with_name("cache.py")
)
cache = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cache)


class CacheTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.expected = hashlib.sha256(b"ok").hexdigest()

    def obtain(self, data=None, offline=False):
        def producer(p):
            if data is None:
                self.fail("producer executed on hit/offline")
            p.write_bytes(data)

        return cache.obtain(self.root, self.expected, producer, offline)

    def test_cold_warm(self):
        file, status = self.obtain(b"ok")
        self.assertEqual(status, "filled")
        self.assertEqual(self.obtain(offline=True), (file, "hit"))

    def test_rebuild_on_damage(self):
        file, _ = self.obtain(b"ok")
        file.write_bytes(b"bad")
        with self.assertRaises(ValueError):
            self.obtain(offline=True)
        self.assertEqual(self.obtain(b"ok")[1], "filled")
        self.assertEqual(file.read_bytes(), b"ok")

    def test_bad_fetch_not_persisted(self):
        with self.assertRaises(ValueError):
            self.obtain(b"bad")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_symlink_rejected(self):
        original = self.root / "original"
        original.write_bytes(b"ok")
        (self.root / self.expected).symlink_to(original)
        with self.assertRaises(ValueError):
            self.obtain(offline=True)
        file, _ = self.obtain(b"ok")
        self.assertFalse(file.is_symlink())
        self.assertEqual(original.read_bytes(), b"ok")

    def test_empty_offline_fails(self):
        with self.assertRaises(ValueError):
            self.obtain(offline=True)

    def test_wrong_binary_digest(self):
        src = self.root / "bin"
        src.write_bytes(b"bad")
        archive = self.root / "bundle.tar"
        with tarfile.open(archive, "w") as tar:
            tar.add(src, "bin")
        with self.assertRaises(ValueError):
            cache.unpack(
                archive, {"member": "bin", "sha256": self.expected}, self.root / "out"
            )
        self.assertEqual((self.root / "out").stat().st_mode & 0o111, 0)


if __name__ == "__main__":
    unittest.main()
