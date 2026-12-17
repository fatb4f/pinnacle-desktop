"""Prepare verified CI inputs. Cache entries never contain a gate decision."""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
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


def prepare(cache, out, offline):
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

    def archive(name, item):
        a = item["archive"]
        file, status = obtain(cache, a["sha256"], lambda p: fetch(a["url"], p), offline)
        records[name] = {"sha256": a["sha256"], "cache": status, "verified": True}
        return file

    cue = out / "cue"
    unpack(archive("stable", BOOTSTRAP), BOOTSTRAP, cue)
    require(
        command(cue, "version").splitlines()[0] == "cue version v0.18.0",
        "wrong bootstrap",
    )
    subprocess.run([cue, "vet", "-c", CONTRACT], check=True)
    plan = json.loads(command(cue, "export", CONTRACT, "-e", "assets"))
    require(plan["compiler"] == BOOTSTRAP, "bootstrap disagrees with CUE")
    collector = plan["collector"]
    unpack(archive("collector", collector), collector, out / "otelcol-contrib")
    subprocess.run([out / "otelcol-contrib", "--version"], check=True)
    for name, project, lock in (
        ("edge", "cue", "go.sum"),
        ("pinnacle", "pinnacle", "Cargo.lock"),
    ):
        item = plan[name]
        with tarfile.open(archive(name, item)) as tar:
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
            item["sha256"],
            lambda p, src=source, go=item["go"]: compile_edge(src, p, go),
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
    receipt = {"kind": "build-inputs", "plan": plan, "assets": records}
    (out / "build-inputs.json").write_text(
        json.dumps(receipt, sort_keys=True, indent=2) + "\n"
    )
    return records


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--offline", action="store_true")
    args = p.parse_args()
    print(
        json.dumps(
            prepare(args.cache.absolute(), args.out.absolute(), args.offline),
            sort_keys=True,
        )
    )
