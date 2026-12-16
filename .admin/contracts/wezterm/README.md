# WezTerm on Pinnacle

The [profile](modules/profile.cue) reads the terminal provider, default binding
and privacy policy from [the desktop](../../../src/cue/app.cue). It checks that
Super+Return starts WezTerm on demand in a fresh process with the tab bar hidden.
The Lua projection requests Wayland and a hidden tab bar. It leaves renderer
selection and local preferences alone. Nothing here installs a configuration,
changes the launch command or starts a session.

## Verify and export

Run from this directory with CUE v0.18.0 and Python 3.12. After editing
[the registry](modules/architecture.cue), run `python3 -IB scripts/project.py --write`
to regenerate [main.cue](main.cue) with the shared template generator.

```sh
python3 -IB scripts/check.py
cue export . -e contract.exports
cue export . -e profile
cue export . -e '#Render(profile.config)' --out text
cue export . -e '#Assess({matched:true,input:"present",pane:"present",frame:"absent"})'
```

The last command returns `presentation-stall`. Consumers import
`example.org/desktop/.admin/contracts/wezterm` with `@experiment(functions)`.
See the upstream [launch flags](https://wezterm.org/cli/start.html),
[configuration builder](https://wezterm.org/config/lua/wezterm/config_builder.html)
and [Wayland selection](https://wezterm.org/config/lua/config/enable_wayland.html).

## Presentation fixture for [#6](https://github.com/fatb4f/pinnacle-desktop/issues/6)

In a disposable session, send a fresh synthetic challenge to a fixture process
with local echo disabled. The process acknowledges receipt independently and
writes a unique response. Compare the response in the target
[pane](https://wezterm.org/cli/cli/get-text.html) and in a separately observed
visible frame. Use the same predeclared deadline for the healthy control and
the injected stall. Keep text, input, images and identifiers inside the fixture.

Set `matched` only when the observers refer to the same challenge, target and
time window. Report `absent` only if a functioning observer confirmed absence
through the deadline. Use `unavailable` if it could not check. A hidden or
occluded surface cannot establish a stall.

| Input receipt | Pane response | Visible response | Matched outcome |
| --- | --- | --- | --- |
| present | present | present | healthy |
| present | present | absent | presentation-stall |
| present | absent | absent | pane-miss |
| absent | absent | absent | input-miss |

Every other combination is inconclusive. These outcomes describe observations
and do not attribute a root cause. Identical window creation, focus and
destruction events are possible in all four cases. They cannot replace any
readback. The current desktop event policy remains unchanged.

## Evidence boundary

The [registry](modules/architecture.cue) declares separate 300-second policies
for rendering and assessment. For rendering, verify the candidate loads, the
new process actually uses Wayland and the tab bar is hidden. For assessment,
compare the implementation with healthy and injected cases, verify abstention
on inconclusive evidence and reject extra fields. A correctly classified
injected fault passes its check. An unavailable observer cannot pass a required
positive check.

Use the [template gate](../template/modules/promotion.cue) with this package's
`#Architecture` and one fresh, bound summary span per check. The offline suite
uses synthetic spans only. The template demo verifier is scoped to packages
inside the template. A trusted verifier for this sibling must include
`cue.mod/module.cue` and the CUE sources under `template/`, `wezterm/` and
`src/cue/` in its contract digest, and separately pin the implementation
artifact and run. No live observation or promotion is performed here.
