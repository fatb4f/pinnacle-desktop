"""Prepare verified CI inputs. Cache entries never contain a gate decision."""

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory

CONTRACT = Path(__file__).parent / "assets" / "assets.cue"
# Bootstrap pin is checked against the exported CUE plan before consuming it.
BOOTSTRAP = {
    "archive": {
        "url": "https://github.com/cue-lang/cue/releases/download/v0.18.0/cue_v0.18.0_linux_amd64.tar.gz",
        "sha256": "6f763cc20c42174344fbead70737714d63a50c3fa7ec71179e67974c4f9c5f81",
    },
    "member": "cue",
    "sha256": "602b58e9e6573f5b0523dd7584027341ce70c6d397b75cb8b50913f4c008e296",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def valid(path, expected):
    return not path.is_symlink() and path.is_file() and digest(path) == expected


def fetch(url, target):
    subprocess.run(
        [
            "curl",
            "-q",
            "--fail",
            "--silent",
            "--show-error",
            "--location",
            "--proto",
            "=https",
            "--retry",
            "3",
            "--max-time",
            "180",
            "-o",
            target,
            url,
        ],
        check=True,
    )


def obtain(folder, expected, produce, offline):
    """Trusted pins are outside this content-addressed store. Replace atomically."""
    dest = folder / expected
    if valid(dest, expected):
        return dest, "hit"
    require(not offline, f"offline cache missing or corrupt: {expected}")
    with TemporaryDirectory(dir=folder) as tmp:
        new = Path(tmp) / "asset"
        produce(new)
        require(valid(new, expected), f"unexpected asset SHA-256: {expected}")
        new.replace(dest)
    return dest, "filled"


def unpack(archive, entry, out):
    with tarfile.open(archive) as tar:
        info = tar.getmember(entry["member"])
        require(info.isfile(), "expected a regular executable")
        with tar.extractfile(info) as src, out.open("xb") as dst:
            shutil.copyfileobj(src, dst)
    require(valid(out, entry["sha256"]), "invalid extracted executable")
    out.chmod(0o755)


def command(*args, **kw):
    return subprocess.run(args, capture_output=True, check=True, text=True, **kw).stdout


def verify_python(archive, spec):
    """Probe only the pinned regular member. Never extract tar paths or links."""
    require(valid(archive, spec["archive"]["sha256"]), "invalid Python archive")
    member = "python/bin/python" + spec["version"].rsplit(".", 1)[0]
    with TemporaryDirectory() as tmp:
        binary = Path(tmp) / "python"
        with tarfile.open(archive, "r:gz") as tar:
            matches = [m for m in tar if m.name == member]
            require(
                len(matches) == 1 and matches[0].isfile(), "invalid Python executable"
            )
            with tar.extractfile(matches[0]) as src, binary.open("xb") as dst:
                shutil.copyfileobj(src, dst)
        binary.chmod(0o700)
        version = command(
            binary, "-ISB", "--version", cwd=tmp, env={"LC_ALL": "C"}, timeout=20
        )
        require(version.strip() == "Python " + spec["version"], "wrong Python version")


def policy(cue):
    require(valid(cue, BOOTSTRAP["sha256"]), "wrong policy compiler")
    require(
        command(cue, "version").splitlines()[0] == "cue version v0.18.0",
        "wrong bootstrap",
    )
    command(cue, "vet", "-c", CONTRACT)
    contract = json.loads(command(cue, "export", CONTRACT))
    plan, runner = contract["assets"], contract["runnerAssets"]
    require(plan["compiler"] == BOOTSTRAP, "bootstrap disagrees with CUE")
    return plan, runner


def compile_edge(source, out, go):
    env = dict(
        os.environ,
        GOTOOLCHAIN="local",
        GOOS="linux",
        GOARCH="amd64",
        GOAMD64="v1",
        GOFLAGS="",
        GOENV="off",
        GOWORK="off",
        CGO_ENABLED="0",
        GOEXPERIMENT="",
    )
    require(
        command("go", "env", "GOVERSION", env=env).strip() == "go" + go,
        "wrong Go version",
    )
    subprocess.run(
        [
            "go",
            "build",
            "-trimpath",
            "-buildvcs=false",
            "-mod=readonly",
            "-o",
            out,
            "./cmd/cue",
        ],
        env=env,
        cwd=source,
        check=True,
    )


def check_runner(cache, out, runner, records, exact_store):
    """Compare the observed objects and unpacked bytes to the CUE projection."""
    expected = runner["cache"]
    require(set(records) == set(expected), "runner asset set mismatch")
    for name, spec in expected.items():
        record = records[name]
        require(
            record["verified"] is True and record["sha256"] == spec["sha256"],
            f"runner digest mismatch: {name}",
        )
    for path, sha in runner["replay"].items():
        require(valid(out / path, sha), f"runner output mismatch: {path}")
    if exact_store:
        keys = {item["sha256"] for item in expected.values()}
        require({p.name for p in cache.iterdir()} == keys, "unexpected cache contents")
        for key in keys:
            require(valid(cache / key, key), f"invalid cache object: {key}")


def prepare(cache, out, offline, exact_store=False):
    require(
        platform.system() == "Linux" and platform.machine() == "x86_64",
        "expected linux-amd64",
    )
    require(not cache.is_symlink(), "unexpected cache symlink")
    cache.mkdir(parents=True, exist_ok=True)
    require(
        not out.is_relative_to(cache) and not cache.is_relative_to(out),
        "overlapping directories",
    )
    out.mkdir(parents=True, exist_ok=False)
    records = {}

    def archive(name, a):
        file, status = obtain(cache, a["sha256"], lambda p: fetch(a["url"], p), offline)
        records[name] = {"sha256": a["sha256"], "cache": status, "verified": True}
        return file

    cue = out / "cue"
    unpack(archive("stable", BOOTSTRAP["archive"]), BOOTSTRAP, cue)
    plan, runner = policy(cue)
    inputs = runner["cache"]
    build = inputs["edgeBinary"]
    require(
        build["action"] == "go-build" and build["source"] == "edge", "unknown build"
    )
    for name in ("stable", "collector", "edge", "pinnacle", "python"):
        require(inputs[name]["action"] == "fetch", f"unexpected action for {name}")
    python = out / "python.tar.gz"
    shutil.copyfile(archive("python", inputs["python"]), python)
    verify_python(python, plan["python"])
    collector = plan["collector"]
    unpack(
        archive("collector", inputs["collector"]), collector, out / "otelcol-contrib"
    )
    subprocess.run([out / "otelcol-contrib", "--version"], check=True)
    for name, project, lock in (
        ("edge", "cue", "go.sum"),
        ("pinnacle", "pinnacle", "Cargo.lock"),
    ):
        item = plan[name]
        with tarfile.open(archive(name, inputs[name])) as tar:
            tar.extractall(out, filter="data")
        source = out / (project + "-" + item["revision"])
        require(
            valid(source / lock, item["lock" if name == "pinnacle" else "sum"]),
            "source lock mismatch",
        )
        if name == "pinnacle":
            manifest = tomllib.loads((source / "Cargo.toml").read_text())
            require(
                manifest["workspace"]["package"]["version"] == item["version"],
                "wrong Pinnacle version",
            )
            source.rename(out / "pinnacle")
            continue
        binary, status = obtain(
            cache,
            build["sha256"],
            lambda p, src=source: compile_edge(src, p, build["go"]),
            offline,
        )
        edge = out / "cue-edge"
        shutil.copyfile(binary, edge)
        require(valid(edge, item["sha256"]), "invalid restored edge binary")
        edge.chmod(0o755)
        subprocess.run([edge, "vet", "-c", CONTRACT], check=True)
        records["edgeBinary"] = {
            "sha256": item["sha256"],
            "cache": status,
            "verified": True,
        }
        shutil.rmtree(source)
    check_runner(cache, out, runner, records, exact_store)
    receipt = {
        "kind": "build-inputs",
        "plan": plan,
        "runnerAssets": runner,
        "assets": records,
    }
    (out / "build-inputs.json").write_text(
        json.dumps(receipt, sort_keys=True, indent=2) + "\n"
    )
    return records


def fingerprint(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def recipe(runner):
    build = runner["freshBuild"]["pinnacle"]
    rust = command("rustc", "-vV").splitlines()
    require("release: " + build["rust"] in rust, "unexpected Rust version")
    require("host: " + build["target"] in rust, "unexpected Rust target")
    require(
        platform.system() == "Linux" and platform.machine() == "x86_64", "wrong host"
    )
    # Hash the installed native package inventory, never its paths or log data.
    distro = platform.freedesktop_os_release()["ID"]
    packages = (
        command("pacman", "-Q")
        if distro == "arch"
        else command("dpkg-query", "-W", "-f=${binary:Package}=${Version}\\n")
    )
    require(packages.strip(), "empty native inventory")
    return {
        "build": build,
        "platform": runner["platform"],
        "runner": runner["runner"],
        "os": distro,
        "image": os.environ.get("ImageVersion", "local"),
        "nativeSHA256": fingerprint(sorted(packages.splitlines())),
        "rustc": rust,
        "cargo": command("cargo", "-V").strip(),
        "adapterSHA256": digest(Path(__file__)),
    }


def binary_pin(identity, pin):
    require(re.fullmatch(r"[a-f0-9]{64}-[a-f0-9]{64}", pin), "invalid nested pin")
    recipe_hash, expected = pin.split("-")
    require(recipe_hash == fingerprint(identity), "build recipe mismatch")
    require(expected != "0" * 64, "empty executable digest")
    return expected


def verify_version(path, build):
    with TemporaryDirectory() as state:
        info = command(
            path, "--version", env=dict(os.environ, XDG_STATE_HOME=state), timeout=20
        ).splitlines()
    require(
        info and info[0] == "pinnacle " + build["version"], "wrong Pinnacle version"
    )
    require("Build profile: debug" in [s.strip() for s in info], "wrong build profile")
    require(
        "rustc version: " + build["rust"] in [s.strip() for s in info], "wrong compiler"
    )


def stage_binary(source, folder, expected):
    # Do not preserve permissions or follow a cached link. Verify the new copy
    # before making it executable, even if the provider reported an exact hit.
    require(valid(source, expected), "invalid Pinnacle executable")
    folder.mkdir(mode=0o700, exist_ok=False)
    dest = folder / "pinnacle"
    with source.open("rb") as src, dest.open("xb") as output:
        shutil.copyfileobj(src, output)
    require(valid(dest, expected), "staged executable mismatch")
    dest.chmod(0o700)
    return dest


def fresh_artifact(log, binary):
    matches = []
    with log.open() as stream:
        for line in stream:
            msg = json.loads(line)
            if (
                msg.get("reason") == "compiler-artifact"
                and msg["target"]["kind"] == ["bin"]
                and msg["target"]["name"] == "pinnacle"
            ):
                matches.append((msg["fresh"], msg["executable"]))
    require(matches == [(False, str(binary))], "missing or reused Pinnacle build")


def compile_pinnacle(tools, store, identity):
    build = identity["build"]
    source = tools / "pinnacle"
    target = tools / "fresh-target"
    target.mkdir(exist_ok=False)
    env = dict(
        {k: v for k, v in os.environ.items() if not k.startswith("CARGO_PROFILE_DEV_")},
        CARGO_TARGET_DIR=str(target),
        CARGO_INCREMENTAL="0",
        CARGO_PROFILE_DEV_DEBUG=str(build["debug"]),
    )
    for name in (
        "RUSTFLAGS",
        "CARGO_ENCODED_RUSTFLAGS",
        "RUSTC_WRAPPER",
        "RUSTC_WORKSPACE_WRAPPER",
        "CARGO_BUILD_TARGET",
    ):
        env.pop(name, None)
    subprocess.run(
        ["cargo", "fetch", "--locked"],
        cwd=source,
        env=env,
        stdout=sys.stderr,
        check=True,
    )
    log = tools / "cargo.jsonl"
    with log.open("x") as out:
        subprocess.run(
            [
                "cargo",
                "build",
                "--frozen",
                "--profile",
                build["profile"],
                "-p",
                "pinnacle",
                "--bin",
                "pinnacle",
                "--no-default-features",
                "--message-format=json-render-diagnostics",
            ],
            cwd=source,
            env=env,
            stdout=out,
            check=True,
        )
    binary = target / "debug/pinnacle"
    fresh_artifact(log, binary)
    require(valid(source / "Cargo.lock", build["cargoLock"]), "build lock drift")
    sha = digest(binary)
    verify_version(stage_binary(binary, store, sha), build)
    pin = fingerprint(identity) + "-" + sha
    (tools / "pinnacle.sha256").write_text(sha + "  fresh-target/debug/pinnacle\n")
    (tools / "rustc.txt").write_text("\n".join(identity["rustc"]) + "\n")
    (tools / "pinnacle-build.json").write_text(
        json.dumps({"recipe": identity, "pin": pin}, indent=2) + "\n"
    )
    return pin


def nested_input(store, dest, identity, pin, run, attempt):
    expected = binary_pin(identity, pin)
    require(not store.is_symlink() and store.is_dir(), "invalid nested store")
    require(
        {p.name for p in store.iterdir()} == {"pinnacle"}, "unexpected nested payload"
    )
    require(run > 0 and attempt > 0, "missing run identity")
    binary = stage_binary(store / "pinnacle", dest, expected)
    verify_version(binary, identity["build"])
    return {
        "kind": "nested-input",
        "profile": "nested",
        "recipeSHA256": fingerprint(identity),
        "executableSHA256": expected,
        "run": run,
        "attempt": attempt,
        "compiledThisStep": False,
        "evidence": "pending",
        "decision": "hold",
    }


def pinnacle_cli(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["compile", "lookup", "restore"])
    parser.add_argument("--tools", type=Path, required=True)
    parser.add_argument("--pin")
    args = parser.parse_args(argv)
    tools = args.tools.absolute()
    store = tools.parent / "pinnacle-bin"
    cue = tools / "cue"
    require(valid(cue, BOOTSTRAP["sha256"]), "wrong policy compiler")
    runner = json.loads(command(cue, "export", CONTRACT, "-e", "runnerAssets"))
    identity = recipe(runner)
    require(
        valid(tools / "pinnacle/Cargo.lock", identity["build"]["cargoLock"]),
        "lock drift",
    )
    policy = runner["nestedCache"]
    if args.mode == "compile":
        require(args.pin is None, "compilation cannot use a cache pin")
        pin = compile_pinnacle(tools, store, identity)
    else:
        pin = args.pin or ""
        binary_pin(identity, pin)
    if args.mode == "restore":
        note = nested_input(
            store,
            tools.parent / "nested",
            identity,
            pin,
            int(os.environ["GITHUB_RUN_ID"]),
            int(os.environ["GITHUB_RUN_ATTEMPT"]),
        )
        data = json.dumps(note)
        command(
            cue, "vet", "-c", CONTRACT, "-d", "#NestedInput", "json:", "-", input=data
        )
        (tools / "nested-input.json").write_text(data + "\n")
    print("pin=" + pin)
    print("key=" + policy["namespace"] + "-" + pin)


def bundle(tools, pin, out):
    """Recheck both sides of the push handoff. Publish only the allowlisted bytes."""
    require(os.environ.get("GITHUB_EVENT_NAME") == "push", "expected a push")
    run = int(os.environ["GITHUB_RUN_ID"])
    attempt = int(os.environ["GITHUB_RUN_ATTEMPT"])
    revision = os.environ["GITHUB_SHA"]
    require(run > 0 and attempt > 0, "missing run identity")
    require(
        re.fullmatch("[0-9a-f]{40}", revision)
        and revision != "0" * 40
        and revision
        == command("git", "rev-parse", "HEAD", cwd=CONTRACT.parent).strip(),
        "wrong candidate revision",
    )
    require(not tools.is_symlink() and tools.is_dir(), "invalid tools directory")
    require(not out.is_symlink() and not out.exists(), "bundle destination exists")
    cue = tools / "cue"
    plan, runner = policy(cue)
    inputs = json.loads((tools / "build-inputs.json").read_text())
    require(
        fingerprint(inputs["plan"]) == fingerprint(plan)
        and fingerprint(inputs["runnerAssets"]) == fingerprint(runner),
        "asset plan drift",
    )
    identity = recipe(runner)
    expected = binary_pin(identity, pin)
    require(
        valid(tools / "pinnacle/Cargo.lock", identity["build"]["cargoLock"]),
        "lock drift",
    )
    producer = json.loads((tools / "pinnacle-build.json").read_text())
    require(
        fingerprint(producer) == fingerprint({"recipe": identity, "pin": pin}),
        "producer mismatch",
    )
    binary = tools / "fresh-target/debug/pinnacle"
    fresh_artifact(tools / "cargo.jsonl", binary)
    require(valid(binary, expected), "producer binary mismatch")

    with TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "bundle"
        note = nested_input(tools.parent / "nested", stage, identity, pin, run, attempt)
        restored = json.loads((tools / "nested-input.json").read_text())
        require(fingerprint(restored) == fingerprint(note), "restore mismatch")
        files = {"pinnacle": expected}
        for name in ("cue", "cue-edge", "python.tar.gz"):
            sha = runner["replay"][name]
            require(valid(tools / name, sha), f"invalid bundle input: {name}")
            dest = stage / name
            shutil.copyfile(tools / name, dest)
            require(valid(dest, sha), f"invalid bundle copy: {name}")
            if name != "python.tar.gz":
                dest.chmod(0o700)
            files[name] = sha
        verify_python(stage / "python.tar.gz", plan["python"])
        command(stage / "cue-edge", "vet", "-c", CONTRACT)
        manifest = {
            "kind": "host-tools-v1",
            "platform": runner["platform"],
            "revision": revision,
            "run": run,
            "attempt": attempt,
            "pin": pin,
            "files": files,
            "qualificationEvidence": False,
        }
        data = json.dumps(manifest, sort_keys=True, indent=2) + "\n"
        command(
            stage / "cue",
            "vet",
            "-c",
            CONTRACT,
            "-d",
            "#HostBundle",
            "json:",
            "-",
            input=data,
        )
        require(
            {p.name for p in stage.iterdir()} == set(files)
            and all(valid(stage / name, sha) for name, sha in files.items()),
            "unexpected bundle contents",
        )
        with (stage / "manifest.json").open("x") as stream:
            stream.write(data)
        stage.rename(out)


def bundle_cli(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--tools", type=Path, required=True)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    bundle(args.tools.absolute(), args.pin, args.out.absolute())


if __name__ == "__main__":
    if sys.argv[1:2] == ["pinnacle"]:
        sys.exit(pinnacle_cli(sys.argv[2:]))
    if sys.argv[1:2] == ["bundle"]:
        sys.exit(bundle_cli(sys.argv[2:]))
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--offline", action="store_true")
    p.add_argument(
        "--exact-store",
        action="store_true",
        help="reject any unverified or additional object before cache publication",
    )
    args = p.parse_args()
    print(
        json.dumps(
            prepare(
                args.cache.absolute(),
                args.out.absolute(),
                args.offline,
                args.exact_store,
            ),
            sort_keys=True,
        )
    )
