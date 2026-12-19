"""Synthetic, offline cache regression fixtures."""

import hashlib
import importlib.util
import io
import json
import os
import subprocess
import tarfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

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


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.store = self.root / "cache"
        self.store.mkdir()
        self.out = self.root / "tools"
        self.out.mkdir()
        self.runner = {"cache": {}, "replay": {}}
        self.records = {}
        for name in ("stable", "collector", "edge", "edgeBinary", "pinnacle", "python"):
            data = name.encode()
            sha = hashlib.sha256(data).hexdigest()
            (self.store / sha).write_bytes(data)
            self.runner["cache"][name] = {"sha256": sha}
            self.records[name] = {"sha256": sha, "verified": True, "cache": "hit"}
        lock = self.out / "pinnacle/Cargo.lock"
        lock.parent.mkdir()
        lock.write_bytes(b"reviewed lock")
        self.runner["replay"]["pinnacle/Cargo.lock"] = cache.digest(lock)
        archive = self.out / "python.tar.gz"
        archive.write_bytes(b"python")
        self.runner["replay"][archive.name] = self.records["python"]["sha256"]

    def check(self):
        cache.check_runner(self.store, self.out, self.runner, self.records, True)

    def test_exact_store(self):
        self.check()

    def test_missing_compiler(self):
        del self.records["edgeBinary"]
        with self.assertRaisesRegex(ValueError, "asset set"):
            self.check()

    def test_wrong_platform_before_fetch(self):
        with (
            patch.object(cache.platform, "machine", return_value="aarch64"),
            self.assertRaisesRegex(ValueError, "linux-amd64"),
        ):
            cache.prepare(self.store, self.root / "unused", False)

    def test_cache_hit_with_wrong_digest(self):
        self.records["edgeBinary"]["sha256"] = self.records["edge"]["sha256"]
        with self.assertRaisesRegex(ValueError, "runner digest"):
            self.check()

    def test_lock_drift(self):
        (self.out / "pinnacle/Cargo.lock").write_bytes(b"drift")
        with self.assertRaisesRegex(ValueError, "runner output"):
            self.check()

    def test_python_replay_drift(self):
        (self.out / "python.tar.gz").write_bytes(b"substituted")
        with self.assertRaisesRegex(ValueError, "runner output"):
            self.check()

    def test_unlisted_file_blocks_save_without_deletion(self):
        extra = self.store / "receipt.json"
        extra.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "unexpected cache"):
            self.check()
        self.assertEqual(extra.read_bytes(), b"{}")

    def test_corrupted_after_restore(self):
        (self.store / self.records["stable"]["sha256"]).write_bytes(b"partial")
        with self.assertRaisesRegex(ValueError, "invalid cache object"):
            self.check()


def python_archive(path, names=("python/bin/python3.15",)):
    data = b"#!/bin/sh\necho 'Python 3.15.3'\n"
    with tarfile.open(path, "w:gz") as tar:
        for name in names:
            member = tarfile.TarInfo(name)
            member.size = len(data)
            tar.addfile(member, io.BytesIO(data))
    return {"version": "3.15.3", "archive": {"sha256": cache.digest(path)}}


class PythonTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.root / "python.tar.gz"

    def test_version_and_pinned_bytes(self):
        spec = python_archive(self.path)
        cache.verify_python(self.path, spec)
        with self.assertRaisesRegex(ValueError, "version"):
            cache.verify_python(self.path, spec | {"version": "3.15.4"})
        self.path.write_bytes(b"corrupt")
        with (
            self.assertRaisesRegex(ValueError, "archive"),
            patch.object(cache, "command") as run,
        ):
            cache.verify_python(self.path, spec)
        run.assert_not_called()

    def test_only_one_regular_member(self):
        name = "python/bin/python3.15"
        for names in (("../python",), ("/" + name,), (name, name)):
            spec = python_archive(self.path, names)
            with (
                self.subTest(names=names),
                self.assertRaisesRegex(ValueError, "executable"),
            ):
                cache.verify_python(self.path, spec)
        with tarfile.open(self.path, "w:gz") as tar:
            symlink = tarfile.TarInfo(name)
            symlink.type, symlink.linkname = tarfile.SYMTYPE, "/usr/bin/python"
            tar.addfile(symlink)
        spec["archive"]["sha256"] = cache.digest(self.path)
        with self.assertRaisesRegex(ValueError, "executable"):
            cache.verify_python(self.path, spec)


class NestedTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.store = self.root / "pinnacle-bin"
        self.store.mkdir()
        self.binary = self.store / "pinnacle"
        self.binary.write_bytes(b"verified fixture")
        self.identity = {
            "build": {"cargoLock": "reviewed", "defaultFeatures": False},
            "nativeSHA256": "ubuntu",
        }
        self.pin = cache.fingerprint(self.identity) + "-" + cache.digest(self.binary)
        self.probe = self.enterContext(patch.object(cache, "verify_version"))

    def restore(self, run=70, attempt=1, pin=None):
        return cache.nested_input(
            self.store,
            self.root / f"nested-{run}-{attempt}",
            self.identity,
            pin or self.pin,
            run,
            attempt,
        )

    def test_reuse_only_stages_fresh_input(self):
        first, retry, later = (
            self.restore(),
            self.restore(attempt=2),
            self.restore(run=71),
        )
        for note in (first, retry, later):
            self.assertEqual(note["decision"], "hold")
            self.assertEqual(note["evidence"], "pending")
            self.assertFalse(note["compiledThisStep"])
            self.assertNotIn("spans", note)
            self.assertEqual(note["executableSHA256"], cache.digest(self.binary))
        self.assertEqual(retry["attempt"], 2)
        self.assertEqual(later["run"], 71)
        self.assertEqual(list(self.store.iterdir()), [self.binary])
        self.assertEqual(self.probe.call_count, 3)
        with self.assertRaises(FileExistsError):
            self.restore()

    def test_no_cache_owned_pin_or_receipts(self):
        for extra in ("pin", "Cargo.lock", "otel.json", "target"):
            path = self.store / extra
            path.write_text(self.pin)
            with (
                self.subTest(extra=extra),
                self.assertRaisesRegex(ValueError, "payload"),
            ):
                self.restore()
            path.unlink()
        self.probe.assert_not_called()

    def test_changed_recipe_rejected_before_execution(self):
        for field, value in (
            ("nativeSHA256", "changed"),
            ("build", {"cargoLock": "other"}),
        ):
            with (
                patch.dict(self.identity, {field: value}),
                self.assertRaisesRegex(ValueError, "recipe"),
            ):
                self.restore()
        self.probe.assert_not_called()

    def test_corrupt_or_substituted_binary(self):
        self.binary.write_bytes(b"different")
        with self.assertRaisesRegex(ValueError, "invalid Pinnacle"):
            self.restore()
        self.probe.assert_not_called()

    def test_symlink_with_matching_digest(self):
        external = self.binary.rename(self.root / "external")
        self.binary.symlink_to(external)
        with self.assertRaisesRegex(ValueError, "invalid Pinnacle"):
            self.restore()
        self.probe.assert_not_called()

    def test_missing_run_or_invalid_pin(self):
        for bad in ("unknown", self.pin + "\n", self.pin[:65] + "0" * 64):
            with self.assertRaises(ValueError):
                self.restore(pin=bad)
        with self.assertRaises(ValueError):
            self.restore(attempt=0)
        self.probe.assert_not_called()

    def test_missing_compiler_result_cache_hit_and_duplicate_all_hold(self):
        log = self.root / "cargo.jsonl"
        record = {
            "reason": "compiler-artifact",
            "target": {"kind": ["bin"], "name": "pinnacle"},
            "fresh": False,
            "executable": str(self.binary),
        }
        log.write_text(json.dumps(record) + "\n")
        cache.fresh_artifact(log, self.binary)
        for messages in (
            [],
            [record, record],
            [dict(record, fresh=True)],
            [dict(record, executable="other")],
        ):
            log.write_text("".join(json.dumps(item) + "\n" for item in messages))
            with self.assertRaisesRegex(ValueError, "reused"):
                cache.fresh_artifact(log, self.binary)

    def test_existing_cargo_target_cannot_qualify(self):
        (self.root / "fresh-target").mkdir()
        with self.assertRaises(FileExistsError):
            cache.compile_pinnacle(self.root, self.store, self.identity)


class BundleTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.tools = self.root / "tools"
        self.out = self.root / "host-tools"
        self.revision = "a" * 40
        self.enterContext(
            patch.dict(
                os.environ,
                {
                    "GITHUB_EVENT_NAME": "push",
                    "GITHUB_SHA": self.revision,
                    "GITHUB_RUN_ID": "70",
                    "GITHUB_RUN_ATTEMPT": "2",
                },
            )
        )
        self.lock = self.tools / "pinnacle/Cargo.lock"
        self.lock.parent.mkdir(parents=True)
        self.lock.write_bytes(b"lock")
        self.producer = self.tools / "fresh-target/debug/pinnacle"
        self.producer.parent.mkdir(parents=True)
        self.restored = self.root / "nested/pinnacle"
        self.restored.parent.mkdir()
        for binary in (self.producer, self.restored):
            binary.write_bytes(b"pinnacle")
        self.identity = {"build": {"cargoLock": cache.digest(self.lock)}}
        self.enterContext(patch.object(cache, "recipe", return_value=self.identity))
        self.probe = self.enterContext(patch.object(cache, "verify_version"))
        self.pin = cache.fingerprint(self.identity) + "-" + cache.digest(self.producer)
        self.write("pinnacle-build.json", {"recipe": self.identity, "pin": self.pin})
        self.write(
            "cargo.jsonl",
            {
                "reason": "compiler-artifact",
                "fresh": False,
                "target": {"kind": ["bin"], "name": "pinnacle"},
                "executable": str(self.producer),
            },
        )
        self.write(
            "nested-input.json",
            cache.nested_input(
                self.restored.parent,
                self.root / "unused",
                self.identity,
                self.pin,
                70,
                2,
            ),
        )
        self.probe.reset_mock()
        for name in ("cue", "cue-edge"):
            (self.tools / name).write_bytes(name.encode())
        spec = python_archive(self.tools / "python.tar.gz")
        replay = {
            name: cache.digest(self.tools / name)
            for name in ("cue", "cue-edge", "python.tar.gz")
        }
        self.enterContext(patch.dict(cache.BOOTSTRAP, {"sha256": replay["cue"]}))
        self.plan = {"compiler": cache.BOOTSTRAP, "python": spec}
        self.runner = {"replay": replay, "platform": "linux-amd64"}
        self.write(
            "build-inputs.json", {"plan": self.plan, "runnerAssets": self.runner}
        )
        self.command = self.enterContext(
            patch.object(cache, "command", side_effect=self.run_command)
        )

    def write(self, name, data):
        (self.tools / name).write_text(json.dumps(data) + "\n")

    def run_command(self, _program, mode, *args, **kwargs):
        if mode == "rev-parse":
            return self.revision
        if mode == "version":
            return "cue version v0.18.0"
        if mode == "export":
            return json.dumps({"assets": self.plan, "runnerAssets": self.runner})
        if mode == "-ISB":
            return "Python 3.15.3"
        self.assertEqual(mode, "vet")
        return ""

    def bundle(self):
        cache.bundle_cli(
            ["--tools", str(self.tools), "--pin", self.pin, "--out", str(self.out)]
        )

    def test_exact_contents_and_binding(self):
        (self.tools / "raw.log").write_text("private")
        self.bundle()
        manifest = (self.out / "manifest.json").read_text()
        expected = {"cue", "cue-edge", "pinnacle", "python.tar.gz"}
        self.assertEqual(
            {f.name for f in self.out.iterdir()}, expected | {"manifest.json"}
        )
        self.assertTrue(
            all(f.is_file() and not f.is_symlink() for f in self.out.iterdir())
        )
        self.assertEqual(
            json.loads(manifest),
            {
                "kind": "host-tools-v1",
                "platform": "linux-amd64",
                "revision": self.revision,
                "run": 70,
                "attempt": 2,
                "pin": self.pin,
                "files": {name: cache.digest(self.out / name) for name in expected},
                "qualificationEvidence": False,
            },
        )
        self.assertNotIn(str(self.root), manifest)
        self.probe.assert_called_once()
        self.assertIn("#HostBundle", self.command.call_args.args)
        self.assertEqual(self.command.call_args.kwargs["input"], manifest)
        with self.assertRaisesRegex(ValueError, "destination"):
            self.bundle()

    def test_changed_payload_or_lock(self):
        for path in (
            self.lock,
            self.producer,
            self.restored,
            *(self.tools / name for name in self.runner["replay"]),
        ):
            data = path.read_bytes()
            path.write_bytes(b"changed")
            with self.subTest(name=path.name), self.assertRaises(ValueError):
                self.bundle()
            self.assertFalse(self.out.exists())
            path.write_bytes(data)

    def test_wrong_run_or_revision(self):
        for key, value in (
            ("GITHUB_SHA", "b" * 40),
            ("GITHUB_RUN_ID", "0"),
            ("GITHUB_RUN_ATTEMPT", "3"),
            ("GITHUB_EVENT_NAME", "pull_request"),
        ):
            with patch.dict(os.environ, {key: value}), self.assertRaises(ValueError):
                self.bundle()
            self.assertFalse(self.out.exists())

    def test_substituted_recipe_and_source(self):
        with (
            patch.dict(self.identity, {"rustc": "changed"}),
            self.assertRaisesRegex(ValueError, "recipe"),
        ):
            self.bundle()
        self.write("pinnacle-build.json", {"recipe": {}, "pin": self.pin})
        with self.assertRaisesRegex(ValueError, "producer"):
            self.bundle()
        self.write("build-inputs.json", {"plan": {}, "runnerAssets": self.runner})
        with self.assertRaisesRegex(ValueError, "asset plan"):
            self.bundle()
        self.assertFalse(self.out.exists())

    def test_failed_manifest_validation_never_publishes(self):
        def reject_manifest(*args, **kwargs):
            if "#HostBundle" in args:
                raise subprocess.CalledProcessError(1, "cue")
            return self.run_command(*args, **kwargs)

        self.command.side_effect = reject_manifest
        with self.assertRaises(subprocess.CalledProcessError):
            self.bundle()
        self.assertFalse(self.out.exists())


class DecoderTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.store, self.dest = self.root / "store", self.root / "restored"
        self.store.mkdir()
        self.payload = ["decoder_probe", "validator.zip"]
        for name in self.payload:
            (self.store / name).write_bytes(name.encode())
        self.recipe = "a" * 64
        self.pin = "-".join(
            [self.recipe, *(cache.digest(self.store / n) for n in self.payload)]
        )

    def restore(self, pin=None):
        cache.restore_decoder(
            self.store, self.dest, self.payload, self.recipe, pin or self.pin
        )

    def test_verified_copy_and_no_overwrite(self):
        self.restore()
        for name in self.payload:
            self.assertEqual((self.dest / name).read_bytes(), name.encode())
        self.assertTrue(os.access(self.dest / "decoder_probe", os.X_OK))
        self.assertFalse(os.access(self.dest / "validator.zip", os.X_OK))
        with self.assertRaisesRegex(ValueError, "destination"):
            self.restore()

    def test_external_pin_and_recipe(self):
        for pin in ("missing", self.pin[:-1], "b" + self.pin[1:], self.pin.upper()):
            with self.subTest(pin=pin), self.assertRaises(ValueError):
                self.restore(pin)
            self.assertFalse(self.dest.exists())

    def test_tampered_or_missing_part_does_not_stage(self):
        for name in self.payload:
            path = self.store / name
            path.unlink()
            with self.assertRaises(ValueError):
                self.restore()
            path.write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "cache object"):
                self.restore()
            self.assertFalse(self.dest.exists())
            path.write_bytes(name.encode())

    def test_unexpected_file_or_link(self):
        extra = self.store / "verdict.json"
        extra.touch()
        with self.assertRaisesRegex(ValueError, "payload"):
            self.restore()
        extra.unlink()
        path = self.store / "validator.zip"
        path.rename(self.root / "copy")
        path.symlink_to(self.root / "copy")
        with self.assertRaisesRegex(ValueError, "cache object"):
            self.restore()
        self.assertFalse(self.dest.exists())

    def test_interrupted_copy(self):
        with (
            patch.object(cache.shutil, "copyfile", side_effect=OSError),
            self.assertRaises(OSError),
        ):
            self.restore()
        self.assertFalse(self.dest.exists())
        self.assertEqual(list(self.root.iterdir()), [self.store])

    def test_refuse_bad_crate_archive(self):
        file = self.root / "archive"
        with tarfile.open(file, "w") as tar:
            tar.addfile(tarfile.TarInfo("alien-1.0/lib.rs"))
        for sha in ("0" * 64, cache.digest(file)):
            with self.assertRaises(ValueError):
                cache.vendor_crate(file, self.root, "probe-1.0", sha)
        self.assertFalse((self.root / "alien-1.0").exists())


if __name__ == "__main__":
    unittest.main()
