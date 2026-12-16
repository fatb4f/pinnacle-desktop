"""Offline WezTerm contract checks. No terminal or Collector is contacted."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "template/scripts"))
from project import REPO, cue, project, require
from promotion import decide


def export(expr):
    return json.loads(cue("export", ".", "-e", expr, cwd=ROOT))


def reject(expr, hint):
    result = subprocess.run(["cue", "export", ".", "-e", expr], cwd=ROOT,
                            text=True, capture_output=True)
    require(result.returncode > 0 and hint in result.stderr and "panic:" not in result.stderr,
            f"expected {hint!r} evaluating {expr}: {result.stderr}")


def check_profile():
    profile = export("profile")
    desired = json.loads((REPO / "generated/desired.json").read_text())
    pc = desired["pinnacle"]
    require(profile["launch"] == pc["processes"]["terminal"], "launch drift")
    require(profile["binding"] in pc["binds"]["keys"], "binding drift")
    require(profile["privacy"] == desired["privacy"], "privacy drift")
    desktop_lua = (REPO / "generated/desktop.lua").read_text()
    argv = ", ".join(map(json.dumps, profile["launch"]["argv"]))
    require("Terminal = function() Proc.spawn({" + argv + "}) end" in desktop_lua,
            "generated desktop launcher drift")
    lua = export("#Render(profile.config)")
    require(lua.splitlines() == [
        "local wezterm = require 'wezterm'",
        "local config = wezterm.config_builder()",
        "config.enable_wayland = true",
        "config.enable_tab_bar = false",
        "return config",
    ], "Lua projection drift")
    reject("#Render({enable_wayland:false})", "conflicting")
    reject("#Render({enable_tab_bar:true})", "conflicting")
    reject('#Render({default_prog:["sh"]})', "field not allowed")
    reject('profile & {launch: {owner: "systemd"}}', "conflicting")
    reject("profile & {privacy: {persist:true}}", "conflicting")
    print("PASS  profile, Lua projection and five invalid overrides")


def expected(matched, stages):
    if not matched or "unavailable" in stages:
        return "inconclusive"
    seen = [v == "present" for v in stages]
    if seen != sorted(seen, reverse=True):
        return "inconclusive"
    return ["input-miss", "pane-miss", "presentation-stall", "healthy"][sum(seen)]


def check_observations():
    samples, want = [], []
    for matched in (True, False):
        for stages in product(("present", "absent", "unavailable"), repeat=3):
            samples.append(dict(matched=matched, input=stages[0], pane=stages[1], frame=stages[2]))
            want.append(expected(matched, stages))
    got = export(f"[for s in {json.dumps(samples)} {{#Assess(s)}}]")
    require(got == want, "observation classification mismatch")
    # Both runs have the same action and window lifetime. No readback is
    # recoverable from the allowed lifecycle fields alone.
    schema = json.loads((REPO / "generated/event.schema.json").read_text())
    props = schema["properties"]
    require(set(props["kind"]["enum"]) ==
            {"window.created", "window.focused", "window.destroyed"}, "revisit signal coverage")
    require(set(props) == {"kind", "window_id"} and not schema["additionalProperties"]
            and props["window_id"]["type"] == "integer", "revisit signal attributes")
    require(got[:2] == ["healthy", "presentation-stall"], "paired control mismatch")
    for key in ("text", "title", "app_id", "window_id", "keystrokes", "screenshot", "passed"):
        bad = {**samples[0], key: "synthetic"}
        reject(f"#Assess({json.dumps(bad)})", "field not allowed")
    reject("#Assess({matched:false})", "required field missing")
    reject('#Assess({matched:true,input:"ok",pane:"present",frame:"present"})', "disjunction")
    print(f"PASS  {len(got)} probes {dict(Counter(got))}, lifecycle limits and nine invalid inputs")


def check_gates():
    spec = export("#Architecture")
    # Exercise policy resolution with synthetic normalized spans only.
    for symbol, checks in {
        "#Render": ["config-load", "wayland-launch", "tab-bar-hidden"],
        "#Assess": ["healthy", "input-miss", "pane-miss", "presentation-stall",
                    "inconclusive", "privacy"],
    }.items():
        digests = dict(contractDigest="sha256:" + "a"*64, artifactDigest="sha256:" + "b"*64)
        binding = dict(packageName="wezterm", symbol=symbol, runId="offline", **digests)
        spans = [dict(binding=binding, check=name, status=1, passed=True,
                      traceId="1"*32, spanId=f"{i:016x}", startNs=1, endNs=2)
                 for i, name in enumerate(checks, 1)]
        review = dict(target=binding, measured=digests, spans=spans, nowNs=3)
        require(decide(spec, review)["decision"] == "eligible", "complete fixture rejected")
        for change, reason in [
            (dict(spans=spans[:-1]), "missing:" + checks[-1]),
            (dict(spans=[*spans, spans[0]]), "duplicate-check"),
            (dict(nowNs=300_000_000_002), "stale:" + checks[0]),
            (dict(spans=[dict(spans[0], passed=False), *spans[1:]]), "failed:" + checks[0]),
        ]:
            verdict = decide(spec, {**review, **change})
            require(verdict["decision"] == "hold" and reason in verdict["reasons"], reason)
    print("PASS  two synthetic gate controls and eight holds")


if __name__ == "__main__":
    cue("fmt", "--check", "--files", ".", cwd=ROOT)
    cue("vet", "-c", "./...", cwd=ROOT)
    project(ROOT)
    check_profile()
    check_observations()
    check_gates()
