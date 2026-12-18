"""Compare the desktop IPC contract with an offline Pinnacle source tree."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from google.protobuf.descriptor_pb2 import FileDescriptorSet
from grpc_tools import protoc


# Pin the reviewed subset independently so a dropped or redirected RPC fails.
SERVICES = {
    "pinnacle.v1.PinnacleService": "Backend Keepalive Quit ReloadConfig",
    "pinnacle.input.v1.InputService": (
        "Bind SetBindProperties GetBindInfos EnterBindLayer GetBindLayerStack "
        "KeybindStream MousebindStream KeybindOnPress MousebindOnPress "
        "GetDevices GetDeviceInfo GetDeviceCapabilities SetDeviceLibinputSetting"
    ),
    "pinnacle.window.v1.WindowService": (
        "GetWindows GetFocused GetWindowsInDir GetLayoutMode GetLoc GetSize GetTagIds GetTitle GetAppId "
        "SetFocused SetMaximized SetFullscreen SetFloating Close Raise "
        "MoveToOutput MoveGrab ResizeGrab MoveToTag WindowRule"
    ),
    "pinnacle.output.v1.OutputService": (
        "GetOutputs GetEnabled Focus GetOutputFocused GetOutputsInDir GetModes SetMode "
        "GetScale SetScale GetOutputLoc SetLoc GetLogicalSize"
    ),
    "pinnacle.process.v1.ProcessService": "Spawn WaitOnSpawn",
    "pinnacle.tag.v1.TagService": "Add SetActive GetOutputName GetActive",
    "pinnacle.layout.v1.LayoutService": "Layout",
    "pinnacle.signal.v1.SignalService": "OutputConnect OutputPointerEnter InputDeviceAdded",
}
METHODS = {
    "GetWindows": "Get", "GetOutputs": "Get",
    "GetOutputFocused": "GetFocused", "GetOutputLoc": "GetLoc",
}
PATHS = {
    name: f"/{service}/{METHODS.get(name, name)}"
    for service, names in SERVICES.items()
    for name in names.split()
}


def signatures(source):
    root = source.resolve() / "api/protobuf"
    files = sorted((root / "pinnacle").rglob("*.proto"))
    if not files:
        raise ValueError(f"No Pinnacle protos under {root}")
    with TemporaryDirectory() as tmp:
        output = Path(tmp) / "wire.pb"
        if protoc.main(["protoc", f"-I{root}", f"--descriptor_set_out={output}", *map(str, files)]):
            raise ValueError(f"Could not compile {root}")
        descriptors = FileDescriptorSet.FromString(output.read_bytes())

    # Pin message fields, enum values, optional presence and oneof membership,
    # even if method names and request/response type names stay unchanged.
    packages = {service.rsplit(".", 1)[0] for service in SERVICES} | {"pinnacle.util.v1"}
    selected = FileDescriptorSet()
    for file in sorted(descriptors.file, key=lambda f: f.name):
        if file.package in packages:
            selected.file.add().CopyFrom(file)
    digest = hashlib.sha256(selected.SerializeToString(deterministic=True)).hexdigest()
    methods = {
        f"/{file.package}.{service.name}/{method.name}": method
        for file in descriptors.file
        for service in file.service
        for method in service.method
    }
    missing = set(PATHS.values()) - methods.keys()
    if missing:
        raise ValueError(f"Upstream RPCs missing: {sorted(missing)}")
    return digest, {
        name: {
            "path": path,
            "request": methods[path].input_type.removeprefix("."),
            "response": methods[path].output_type.removeprefix("."),
            "clientStreaming": methods[path].client_streaming,
            "serverStreaming": methods[path].server_streaming,
        }
        for name, path in PATHS.items()
    }


def check(ipc, expected):
    if ipc.get("transport") != "unix":
        raise ValueError("Expected Unix socket transport")
    ops = ipc.get("operations")
    if not isinstance(ops, dict):
        raise ValueError("Expected an operations object")
    missing, extra = expected.keys() - ops.keys(), ops.keys() - expected.keys()
    if missing or extra:
        raise ValueError(f"Missing operations {sorted(missing)}, unexpected {sorted(extra)}")
    for name, signature in expected.items():
        # Python equality alone treats 0 and 1 as booleans.
        if ops[name] != signature or any(
            type(ops[name][field]) is not bool for field in ("clientStreaming", "serverStreaming")
        ):
            raise ValueError(f"{name}: expected {signature}, got {ops[name]}")


def check_mutations(ipc, expected):
    def reject(label, **changes):
        try:
            check(ipc | changes, expected)
        except ValueError:
            return
        raise AssertionError(f"Accepted an invalid IPC contract ({label})")

    ops = ipc["operations"]
    stream = ops["KeybindStream"]
    missing = ops.copy()
    del missing["Bind"]
    reject("transport", transport="tcp")
    reject("missing", operations=missing)
    reject("extra", operations=ops | {"Unknown": ops["Bind"]})
    reject("service", operations=ops | {"GetWindows": ops["GetOutputs"]})
    for field, value in [
        ("path", "/pinnacle.input.v1.InputService/Unknown"),
        ("request", "google.protobuf.Empty"),
        ("response", "google.protobuf.Empty"),
        ("clientStreaming", not stream["clientStreaming"]),
        ("serverStreaming", not stream["serverStreaming"]),
        ("serverStreaming", int(stream["serverStreaming"])),
    ]:
        reject(field, operations=ops | {"KeybindStream": stream | {field: value}})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Pinnacle checkout containing api/protobuf")
    default = Path(__file__).resolve().parents[1] / "generated/desktop.json"
    parser.add_argument("--contract", type=Path, default=default)
    args = parser.parse_args()
    contract = json.loads(args.contract.read_text())["ipc"]
    digest, wire = signatures(args.source)
    check(contract, wire)
    if contract.get("descriptorSha256") != digest:
        raise ValueError(f"Protobuf descriptor mismatch, upstream digest {digest}")
    check_mutations(contract, wire)
    print(f"{args.source.name}: {len(wire)} RPC signatures verified, invalid contracts rejected")
