"""Compare release and audit descriptors with the existing desktop IPC probe."""

import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tests"))
from check_pinnacle_wire import check, check_mutations, signatures


def verify(source, pin, profile, wire):
    workspace = tomllib.loads((source / "Cargo.toml").read_text())["workspace"]["package"]
    api = tomllib.loads((source / "api/rust/Cargo.toml").read_text())["package"]
    if (workspace["version"] != pin["version"] or api["name"] != "pinnacle-api"
            or api["version"] != wire["rustApi"]):
        raise ValueError(f"Wrong Pinnacle source for {pin['revision']}")
    digest, methods = signatures(source)
    if digest != pin["descriptorSha256"] or len(methods) != wire["sharedOperations"]:
        raise ValueError(f"Unexpected descriptor set for {pin['revision']}: {digest}")
    check(profile["ipc"], methods)
    check_mutations(profile["ipc"], methods)
    for name in ("signal", "util", "window"):
        relative = Path("pinnacle") / name / "v1" / f"{name}.proto"
        local = ROOT / "src/proto" / relative
        upstream = source / "api/protobuf" / relative
        if local.read_bytes() != upstream.read_bytes():
            raise ValueError(f"Vendored protobuf differs at {local.name}")
    print(f"Pinnacle {pin['version']}, {len(methods)} selected RPCs, SHA-256 {digest}")


if __name__ == "__main__":
    wire = json.loads(Path("pins.json").read_text())
    profile = json.loads((ROOT / "generated/desktop.json").read_text())
    if (wire["release"]["descriptorSha256"] != profile["ipc"]["descriptorSha256"]
            or wire["release"]["version"] != profile["version"]
            or wire["rustApi"] != profile["rustApi"]):
        raise ValueError("The deployed profile must retain the release pins")
    for label, source in zip(("release", "reviewed"), sys.argv[1:], strict=True):
        verify(Path(source), wire[label], profile, wire)
