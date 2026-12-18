"""Exercise CUE independently of the chosen app.cue profile and check projections."""
import copy
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def validate(profile):
    # Comparing the normalized export also detects fields that CUE could
    # reconstruct from a concrete default in an incomplete JSON artifact.
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "candidate.json"
        path.write_text(json.dumps(profile))
        result = subprocess.run(
            ["cue", "export", "./src/cue/platform/pinnacle", "-d", "#Contract", str(path)],
            capture_output=True, text=True, cwd=ROOT,
        )
    if "panic:" in result.stderr or result.returncode not in (0, 1):
        raise RuntimeError(result.stderr)
    if result.returncode:
        return result.stderr
    if json.loads(result.stdout) != profile:
        return "incomplete projection"
    return ""


def check():
    pc = json.loads((ROOT / "generated/desktop.json").read_text())
    desired = json.loads((ROOT / "generated/desired.json").read_text())
    if pc != desired["pinnacle"]:
        raise AssertionError("Pinnacle projection diverged from desired state")

    modal = copy.deepcopy(pc)
    modal["binds"]["layers"].append("move")
    modal["binds"]["keys"].extend([
        dict(layer="default", mods="mod", key="m", action="EnterLayer", target="move"),
        dict(layer="move", mods="none", key="Escape", action="ExitLayer"),
        # The same non-global chord may be bound differently on another layer.
        dict(layer="move", mods="mod", key="o", action="Maximize"),
    ])
    for valid in (pc, modal):
        error = validate(valid)
        if error:
            raise AssertionError(error)

    cases = {
        "same chord": ("binds.keys.Overview.key", "v"),
        "same mouse button": ("binds.keys.ResizeGrab", dict(layer="default", mods="mod", key="btn_left", action="MoveGrab")),
        "unknown action": ("binds.keys.Terminal.action", "LaunchAnything"),
        "unknown capability": ("actions.Maximize.capability", "unknown"),
        "unknown group": ("actions.Close.group", "unknown"),
        "undefined layer": ("binds.keys.Close.layer", "ghost"),
        "unknown target": ("binds.keys.EnterLayer.target", "ghost"),
        "modal without entry": ("binds.keys.EnterLayer", dict(layer="default", mods="mod", key="m", action="Close")),
        "modal without exit": ("binds.keys.ExitLayer.action", "Close"),
        "shifted exit": ("binds.keys.ExitLayer.mods", "mod+shift"),
        "builtin shadow": ("binds.keys.Maximize", dict(layer="move", mods="mod+shift", key="e", action="Close")),
        "unknown modifiers": ("binds.keys.Overview.mods", "ignore_shift"),
        "shifted keysym": ("binds.keys.Overview.key", "O"),
        "unmodified default letter": ("binds.keys.Overview.mods", "none"),
        "numbered navigation": ("binds.keys.Overview.key", "2"),
        "visible tag names": ("windows.showTagNames", True),
        "broad maximize rule": ("windows.maximizeOnOpen", "*"),
        "one-way window rule": ("ipc.operations.WindowRule.serverStreaming", False),
        "cross-output search": ("focus.directional", "all"),
        "monitor wrap": ("focus.monitor", "wrap"),
        "pointer in nested session": ("focus.pointer.backend", "window"),
        "unrestricted pointer": ("focus.pointer.device.name", "*"),
        "wrong pointer product": ("focus.pointer.device.product", 0),
        "accelerated displacement": ("focus.pointer.device.acceleration", "adaptive"),
        "one-way pointer signal": ("ipc.operations.OutputPointerEnter.clientStreaming", False),
        "cross-output cycle": ("windows.cycle.scope", "all"),
        "cycle without wrap": ("windows.cycle.wrap", False),
        "cycle without fullscreen": ("windows.cycle.fullscreen", False),
        "cycle chord collision": ("binds.keys.CyclePrev.mods", "mod"),
        "monitor chord collision": ("binds.keys.MonitorRight.mods", "mod+shift"),
        "output focus routed to window": ("ipc.operations.GetOutputFocused.path", pc["ipc"]["operations"]["GetFocused"]["path"]),
        "invalid external position": ("windows.outputs.position.external.x", 0),
        "unsupported output mode": ("windows.outputs.mode", "custom"),
        "unmapped candidate": ("windows.navigation.mapped", False),
        "ambiguous output": ("windows.outputs.internal", pc["windows"]["outputs"]["external"]),
        "changed service owner": ("processes.mako.owner", "pinnacle"),
        "second launch path": ("processes.signals.argv", ["signals.py"]),
        "wrong request": ("ipc.operations.GetWindows.request", "pinnacle.output.v1.GetRequest"),
        "wrong cardinality": ("ipc.operations.Layout.clientStreaming", False),
        "wrong transport": ("ipc.transport", "tcp"),
        "blocking exporter": ("telemetry.inCallback", "send"),
        "retry on overflow": ("telemetry.overflow", "retry"),
        "unbounded queue": ("telemetry.capacity", 0),
        "title in telemetry": ("telemetry.payload", "title"),
        "other release": ("version", "0.2.0"),
    }
    for name, (path, bad) in cases.items():
        invalid = copy.deepcopy(modal)
        obj = invalid
        *steps, field = path.split(".")
        for step in steps:
            if isinstance(obj, list):
                obj = next(b for b in obj if b["action"] == step)
            else:
                obj = obj[step]
        if isinstance(obj, list):
            # Target the modal override when both layers use the action.
            field = max(i for i, b in enumerate(obj) if b["action"] == field)
        obj[field] = bad
        if not validate(invalid):
            raise AssertionError(f"Accepted {name}")

    for section, name in [("actions", "Close"), ("processes", "mako"), ("ipc", "operations")]:
        incomplete = copy.deepcopy(pc)
        del incomplete[section][name]
        if not validate(incomplete):
            raise AssertionError(f"Accepted missing {section}.{name}")
    print(f"Two profiles accepted, {len(cases)+3} invalid projections rejected")


if __name__ == "__main__":
    check()
