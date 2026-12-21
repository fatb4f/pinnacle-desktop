//! Pinnacle 0.2.4 configuration process for the desktop profile.
//!
//! The binary reads the CUE-validated `desktop.json` projection, registers its bindings
//! through the reviewed `register` adapter and dispatches actions. Policy lives in CUE;
//! this file only turns validated data into compositor calls.
#![allow(dead_code)]

use std::{
    collections::{BTreeMap, HashMap, HashSet},
    error::Error,
    ffi::OsString,
    path::{Path, PathBuf},
    process::Stdio,
    sync::Arc,
    time::Duration,
};

use pinnacle_api::{
    layout::{self, LayoutGenerator, LayoutNode, LayoutResponse, generators::MasterStack},
    output::{self, OutputHandle},
    pinnacle, process, tag,
    util::Direction,
    window::{self, WindowHandle},
};
use serde::{Deserialize, Deserializer, de::Error as _};

include!("../../../generated/pinnacle.rs");

#[path = "../../signal-contract/src/register.rs"]
mod register;

impl<'de> Deserialize<'de> for Action {
    fn deserialize<D: Deserializer<'de>>(de: D) -> Result<Self, D::Error> {
        String::deserialize(de)?.parse().map_err(D::Error::custom)
    }
}

const WEZTERM: &str = "/usr/bin/wezterm";
const WEZTERM_APP_ID: &str = "org.wezfurlong.wezterm";
const PROFILE_ENV: &str = "PINNACLE_DESKTOP_PROFILE";
const APP_STATE_ENV: &str = "PINNACLE_APP_STATE";
const SOCKET_ENV: &str = "PINNACLE_GRPC_SOCKET";

// ---------------------------------------------------------------------------
// Profile (generated/desktop.json)
// ---------------------------------------------------------------------------

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
struct Exec {
    kind: String,
    slice: String,
    argv: Option<Vec<String>>,
    home_relative: Option<String>,
    args: Option<Vec<String>>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct ActionSpec {
    group: String,
    capability: String,
    description: String,
    command: Option<String>,
    exec: Option<Exec>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Binding {
    layer: String,
    mods: String,
    key: String,
    action: Action,
    target: Option<String>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Binds {
    groups: Vec<String>,
    layers: Vec<String>,
    keys: Vec<Binding>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
struct Process {
    owner: String,
    lifecycle: Option<String>,
    kind: Option<String>,
    slice: Option<String>,
    argv: Option<Vec<String>>,
    home_relative: Option<String>,
    args: Option<Vec<String>>,
    unit: Option<String>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Processes {
    osd: Process,
    terminal: Process,
    mako: Process,
    collector: Process,
    signals: Process,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct OutputNames {
    internal: String,
    external: String,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
struct Windows {
    layout: String,
    placement: String,
    numbered_navigation: bool,
    show_tag_names: bool,
    outputs: OutputNames,
    navigation: serde_json::Value,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
struct Profile {
    schema_version: u32,
    version: String,
    rust_api: String,
    actions: BTreeMap<String, ActionSpec>,
    binds: Binds,
    processes: Processes,
    windows: Windows,
    tags: Vec<String>,
    // Sections the controller does not interpret. They stay present so that unknown
    // top-level fields are still rejected.
    focus: serde_json::Value,
    input: serde_json::Value,
    ipc: serde_json::Value,
    session: serde_json::Value,
    telemetry: serde_json::Value,
    bar: bool,
    widgets: bool,
}

impl Profile {
    fn read(bytes: &[u8]) -> Result<Self, String> {
        let profile: Self = serde_json::from_slice(bytes).map_err(|e| e.to_string())?;
        if profile.schema_version != 1 || profile.version != "0.2.4" || profile.rust_api != "0.2.0"
        {
            return Err("unsupported Pinnacle contract version".into());
        }
        Ok(profile)
    }
}

fn profile_path(env: Option<OsString>, exe: &Path) -> PathBuf {
    match env {
        Some(path) if !path.is_empty() => PathBuf::from(path),
        _ => exe
            .parent()
            .unwrap_or_else(|| Path::new("."))
            .join("../generated/desktop.json"),
    }
}

fn load_profile() -> Result<Profile, Box<dyn Error>> {
    let exe = std::env::current_exe()?;
    let path = profile_path(std::env::var_os(PROFILE_ENV), &exe);
    let bytes = std::fs::read(&path).map_err(|e| format!("{}: {e}", path.display()))?;
    Ok(Profile::read(&bytes).map_err(|e| format!("{}: {e}", path.display()))?)
}

// ---------------------------------------------------------------------------
// Launch planning (pure)
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, PartialEq, Eq)]
enum Launch {
    /// Spawn this argv directly.
    Argv(Vec<String>),
    /// Run this argv in a WezTerm pane or a fresh WezTerm window.
    Tui { slice: String, argv: Vec<String> },
}

fn action_name(action: Action) -> String {
    format!("{action:?}")
}

fn app2unit_argv(home: &str, slice: &str, payload: &[String]) -> Vec<String> {
    let mut argv = vec![
        format!("{home}/.local/bin/app2unit"),
        "-s".to_owned(),
        slice.to_owned(),
        "--".to_owned(),
    ];
    argv.extend(payload.iter().cloned());
    argv
}

fn payload(
    home: &str,
    argv: &Option<Vec<String>>,
    home_relative: &Option<String>,
    args: &Option<Vec<String>>,
) -> Result<Vec<String>, String> {
    match (argv, home_relative) {
        (Some(argv), None) if args.is_none() && !argv.is_empty() => Ok(argv.clone()),
        (None, Some(rel)) => {
            let mut v = vec![format!("{home}/{rel}")];
            v.extend(args.clone().unwrap_or_default());
            Ok(v)
        }
        _ => Err("exec needs either argv or homeRelative with args".into()),
    }
}

fn resolve_exec(home: &str, exec: &Exec) -> Result<Launch, String> {
    match exec.kind.as_str() {
        "app2unit" => Ok(Launch::Argv(app2unit_argv(
            home,
            &exec.slice,
            &payload(home, &exec.argv, &exec.home_relative, &exec.args)?,
        ))),
        "wezterm-tui" => match (&exec.argv, &exec.home_relative) {
            (Some(argv), None) if !argv.is_empty() => Ok(Launch::Tui {
                slice: exec.slice.clone(),
                argv: argv.clone(),
            }),
            _ => Err("wezterm-tui needs argv".into()),
        },
        other => Err(format!("unknown exec kind {other:?}")),
    }
}

/// Resolve every launching action once at startup so malformed profiles fail early.
fn resolve_launches(home: &str, profile: &Profile) -> Result<HashMap<String, Launch>, String> {
    let mut launches = HashMap::new();
    for (name, spec) in &profile.actions {
        let launch = match (spec.capability.as_str(), &spec.exec) {
            ("osd", None) => {
                let command = spec.command.as_ref().ok_or(format!("{name}: missing command"))?;
                let osd = &profile.processes.osd;
                if osd.kind.as_deref() != Some("osd") {
                    return Err("processes.osd must have kind osd".into());
                }
                let mut argv = payload(home, &None, &osd.home_relative, &None)?;
                argv.extend(osd.args.clone().unwrap_or_default());
                argv.push(command.clone());
                Some(Launch::Argv(argv))
            }
            ("terminal", None) => {
                let term = &profile.processes.terminal;
                if term.kind.as_deref() != Some("app2unit") {
                    return Err("processes.terminal must have kind app2unit".into());
                }
                let slice = term.slice.as_ref().ok_or("terminal: missing slice")?;
                let argv = payload(home, &term.argv, &term.home_relative, &term.args)?;
                Some(Launch::Argv(app2unit_argv(home, slice, &argv)))
            }
            (_, Some(exec)) => Some(resolve_exec(home, exec).map_err(|e| format!("{name}: {e}"))?),
            (cap @ ("credentials" | "connectivity"), None) => {
                return Err(format!("{name}: capability {cap} needs exec"));
            }
            _ => None,
        };
        if let Some(launch) = launch {
            launches.insert(name.clone(), launch);
        }
    }
    Ok(launches)
}

// ---------------------------------------------------------------------------
// WezTerm helpers (pure)
// ---------------------------------------------------------------------------

/// Parse a trailing `[wez:<win_id>:<pane_id>:<1|n>]` title marker.
/// The flag is `1` when the WezTerm window holds a single pane.
fn parse_wezterm_marker(title: &str) -> Option<(u64, u64, bool)> {
    let body = title.strip_suffix(']')?;
    let start = body.rfind("[wez:")?;
    let mut parts = body[start + "[wez:".len()..].split(':');
    let (win, pane, flag) = (parts.next()?, parts.next()?, parts.next()?);
    if parts.next().is_some() {
        return None;
    }
    let number = |s: &str| {
        (!s.is_empty() && s.bytes().all(|b| b.is_ascii_digit()))
            .then(|| s.parse::<u64>().ok())
            .flatten()
    };
    let single = match flag {
        "1" => true,
        "n" => false,
        _ => return None,
    };
    Some((number(win)?, number(pane)?, single))
}

fn is_wezterm(app_id: &str) -> bool {
    app_id == WEZTERM_APP_ID
}

/// Command for a TUI launch given the focused window's `(app_id, title)`.
fn tui_argv(
    focused: Option<(String, String)>,
    home: &str,
    slice: &str,
    argv: &[String],
) -> Vec<String> {
    if let Some((app_id, title)) = &focused
        && is_wezterm(app_id)
        && let Some((_, pane_id, _)) = parse_wezterm_marker(title)
    {
        let mut v = vec![WEZTERM.to_owned()];
        v.extend(args(&["cli", "--no-auto-start", "split-pane", "--pane-id"]));
        v.push(pane_id.to_string());
        v.push("--".into());
        v.extend(argv.iter().cloned());
        return v;
    }
    let mut payload = vec![WEZTERM.to_owned(), "start".to_owned(), "--".to_owned()];
    payload.extend(argv.iter().cloned());
    app2unit_argv(home, slice, &payload)
}

#[derive(Debug, PartialEq, Eq)]
enum WezMove {
    /// Move the pane into a new tab of an existing WezTerm window on the destination.
    IntoWindow { pane_id: u64, dst_win_id: u64 },
    /// The window has one pane: move the whole compositor window.
    WholeWindow,
    /// Break the pane out into a new WezTerm window, then move that window.
    NewWindow { pane_id: u64 },
}

fn plan_wezterm_move(pane_id: u64, is_single: bool, dst_win_id: Option<u64>) -> WezMove {
    match (dst_win_id, is_single) {
        (Some(dst_win_id), _) => WezMove::IntoWindow { pane_id, dst_win_id },
        (None, true) => WezMove::WholeWindow,
        (None, false) => WezMove::NewWindow { pane_id },
    }
}

fn args(list: &[&str]) -> Vec<String> {
    list.iter().map(|s| (*s).to_owned()).collect()
}

fn move_pane_to_window_args(pane_id: u64, dst_win_id: u64) -> Vec<String> {
    let mut v = args(&["cli", "--no-auto-start", "move-pane-to-new-tab", "--pane-id"]);
    v.extend([
        pane_id.to_string(),
        "--window-id".to_owned(),
        dst_win_id.to_string(),
    ]);
    v
}

fn activate_pane_args(pane_id: u64) -> Vec<String> {
    let mut v = args(&["cli", "--no-auto-start", "activate-pane", "--pane-id"]);
    v.push(pane_id.to_string());
    v
}

fn move_pane_to_new_window_args(pane_id: u64) -> Vec<String> {
    let mut v = args(&["cli", "--no-auto-start", "move-pane-to-new-tab", "--pane-id"]);
    v.extend([pane_id.to_string(), "--new-window".to_owned()]);
    v
}

/// First window that is a WezTerm window and was not in the snapshot.
fn find_new_wezterm_window(
    snapshot: &HashSet<u32>,
    windows: impl IntoIterator<Item = (u32, bool)>,
) -> Option<u32> {
    windows
        .into_iter()
        .find(|(id, wez)| *wez && !snapshot.contains(id))
        .map(|(id, _)| id)
}

// ---------------------------------------------------------------------------
// Decision helpers (pure)
// ---------------------------------------------------------------------------

/// A window is visible only when it is mapped, on an active tag and its output is enabled.
fn is_visible(mapped: bool, on_active_tag: bool, output_enabled: bool) -> bool {
    mapped && on_active_tag && output_enabled
}

/// Move only between two distinct, enabled outputs.
fn should_move(from: &str, dest: &str, dest_enabled: bool) -> bool {
    dest_enabled && from != dest
}

/// Follow focus only after the window demonstrably arrived on the destination.
fn arrived(visible_output: Option<&str>, dest: &str) -> bool {
    visible_output == Some(dest)
}

// ---------------------------------------------------------------------------
// Environment for child processes (pure)
// ---------------------------------------------------------------------------

/// Pinnacle's own transport variables must not leak into applications. The app state
/// directory replaces XDG_STATE_HOME, which the compositor session may have redirected.
fn clean_env(vars: impl IntoIterator<Item = (String, String)>) -> BTreeMap<String, String> {
    let mut env: BTreeMap<String, String> = vars.into_iter().collect();
    if let Some(state) = env.get(APP_STATE_ENV).cloned() {
        env.insert("XDG_STATE_HOME".into(), state);
    }
    for name in [SOCKET_ENV, PROFILE_ENV, APP_STATE_ENV] {
        env.remove(name);
    }
    env
}

fn child_command(argv: &[String]) -> Option<tokio::process::Command> {
    let (program, rest) = argv.split_first()?;
    let mut cmd = tokio::process::Command::new(program);
    cmd.args(rest)
        .env_clear()
        .envs(clean_env(std::env::vars()))
        .stdin(Stdio::null())
        .process_group(0);
    Some(cmd)
}

/// Spawn a detached child and reap it in the background. Must run inside Tokio.
fn spawn_clean(argv: Vec<String>) {
    let Some(mut cmd) = child_command(&argv) else {
        return;
    };
    match cmd.spawn() {
        Ok(mut child) => {
            tokio::spawn(async move {
                let _ = child.wait().await;
            });
        }
        Err(error) => eprintln!("pinnacle-config: spawn {:?} failed: {error}", argv.first()),
    }
}

async fn run_wezterm(cli_args: Vec<String>) -> bool {
    let mut argv = vec![WEZTERM.to_owned()];
    argv.extend(cli_args);
    let Some(mut cmd) = child_command(&argv) else {
        return false;
    };
    cmd.stdout(Stdio::null()).stderr(Stdio::null());
    matches!(cmd.status().await, Ok(status) if status.success())
}

// ---------------------------------------------------------------------------
// Compositor operations
// ---------------------------------------------------------------------------

fn visible_output(win: &WindowHandle) -> Option<OutputHandle> {
    let mapped = win.loc().is_some();
    if !mapped {
        return None;
    }
    let out = win.output()?;
    is_visible(mapped, win.is_on_active_tag(), out.enabled()).then_some(out)
}

fn follow(win: &WindowHandle, dest: &OutputHandle) -> bool {
    let out = visible_output(win);
    if !arrived(out.as_ref().map(OutputHandle::name).as_deref(), &dest.name()) {
        return false;
    }
    dest.focus();
    win.raise();
    win.set_focused(true);
    true
}

fn navigate(direction: Direction) {
    let Some(win) = window::get_focused() else {
        return;
    };
    let Some(out) = visible_output(&win) else {
        return;
    };
    for next in win.in_direction(direction) {
        if next != win && visible_output(&next).as_ref() == Some(&out) {
            next.raise();
            next.set_focused(true);
            return;
        }
    }
}

fn window_action(action: Action) {
    let Some(win) = window::get_focused() else {
        return;
    };
    match action {
        Action::Close => win.close(),
        Action::Float => win.toggle_floating(),
        Action::Maximize => win.toggle_maximized(),
        Action::Fullscreen => win.toggle_fullscreen(),
        _ => {}
    }
}

fn wezterm_window_ids() -> HashSet<u32> {
    window::get_all()
        .filter(|w| is_wezterm(&w.app_id()))
        .map(|w| w.id())
        .collect()
}

async fn move_wezterm(win: WindowHandle, dest: OutputHandle, pane_id: u64, is_single: bool) {
    let dst = window::get_all().find_map(|w| {
        if visible_output(&w).as_ref() != Some(&dest) || !is_wezterm(&w.app_id()) {
            return None;
        }
        let (dst_win_id, _, _) = parse_wezterm_marker(&w.title())?;
        Some((w, dst_win_id))
    });
    match plan_wezterm_move(pane_id, is_single, dst.as_ref().map(|(_, id)| *id)) {
        WezMove::IntoWindow { pane_id, dst_win_id } => {
            let Some((dst_win, _)) = dst else { return };
            if !run_wezterm(move_pane_to_window_args(pane_id, dst_win_id)).await {
                return;
            }
            run_wezterm(activate_pane_args(pane_id)).await;
            follow(&dst_win, &dest);
        }
        WezMove::WholeWindow => {
            win.move_to_output(&dest);
            follow(&win, &dest);
        }
        WezMove::NewWindow { pane_id } => {
            let snapshot = wezterm_window_ids();
            if !run_wezterm(move_pane_to_new_window_args(pane_id)).await {
                return;
            }
            for _ in 0..25 {
                let found = find_new_wezterm_window(
                    &snapshot,
                    window::get_all().map(|w| (w.id(), is_wezterm(&w.app_id()))),
                );
                if let Some(id) = found {
                    let new_win = WindowHandle::from_id(id);
                    new_win.move_to_output(&dest);
                    follow(&new_win, &dest);
                    return;
                }
                tokio::time::sleep(Duration::from_millis(20)).await;
            }
        }
    }
}

async fn move_focused_to(dest_name: String) {
    let Some(win) = window::get_focused() else {
        return;
    };
    let Some(from) = visible_output(&win) else {
        return;
    };
    let dest = output::get_by_name(&dest_name);
    let enabled = dest.as_ref().is_some_and(OutputHandle::enabled);
    if !should_move(&from.name(), &dest_name, enabled) {
        return;
    }
    let Some(dest) = dest else { return };
    if is_wezterm(&win.app_id())
        && let Some((_, pane_id, is_single)) = parse_wezterm_marker(&win.title())
    {
        move_wezterm(win, dest, pane_id, is_single).await;
        return;
    }
    win.move_to_output(&dest);
    follow(&win, &dest);
}

// ---------------------------------------------------------------------------
// Dispatch
// ---------------------------------------------------------------------------

struct Context {
    home: String,
    launches: HashMap<String, Launch>,
    internal: String,
    external: String,
}

fn launch(ctx: &Context, launch: &Launch) {
    match launch {
        Launch::Argv(argv) => spawn_clean(argv.clone()),
        Launch::Tui { slice, argv } => {
            let focused = window::get_focused().map(|w| (w.app_id(), w.title()));
            spawn_clean(tui_argv(focused, &ctx.home, slice, argv));
        }
    }
}

fn dispatch(ctx: &Context, action: Action) {
    match action {
        Action::Close | Action::Float | Action::Maximize | Action::Fullscreen => {
            window_action(action)
        }
        Action::FocusLeft => navigate(Direction::Left),
        Action::FocusRight => navigate(Direction::Right),
        Action::FocusUp => navigate(Direction::Up),
        Action::FocusDown => navigate(Direction::Down),
        Action::MoveInternal => {
            tokio::spawn(move_focused_to(ctx.internal.clone()));
        }
        Action::MoveExternal => {
            tokio::spawn(move_focused_to(ctx.external.clone()));
        }
        Action::MoveGrab
        | Action::ResizeGrab
        | Action::EnterLayer
        | Action::ExitLayer
        | Action::Reload
        | Action::Quit => {}
        other => {
            if let Some(l) = ctx.launches.get(&action_name(other)) {
                launch(ctx, l);
            }
        }
    }
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn Error>> {
    let profile = load_profile()?;
    let home = std::env::var("HOME").map_err(|_| "HOME is not set")?;
    let launches = resolve_launches(&home, &profile)?;

    pinnacle_api::connect().await?;
    if let Ok(state) = std::env::var(APP_STATE_ENV) {
        process::set_env("XDG_STATE_HOME", &state);
    }
    register::reset();
    let backend = pinnacle::backend();

    let tags = profile.tags.clone();
    output::for_each_output(move |out| {
        if let Some(tag) = tag::add(out, tags.clone()).next() {
            tag.set_active(true);
        }
    });
    let _requester = layout::manage(|args| {
        if args.tags.first().is_none() {
            LayoutResponse {
                root_node: LayoutNode::new(),
                tree_id: 0,
            }
        } else {
            LayoutResponse {
                root_node: MasterStack::default().layout(args.window_count),
                tree_id: 1,
            }
        }
    });

    let ctx = Arc::new(Context {
        home,
        launches,
        internal: profile.windows.outputs.internal.clone(),
        external: profile.windows.outputs.external.clone(),
    });
    for b in &profile.binds.keys {
        let ctx = ctx.clone();
        // A launch from a modal layer returns to default. ExitLayer already resets.
        let leave_layer = b.layer != "default" && b.action != Action::ExitLayer;
        let registered = register::register(
            b.action,
            &b.layer,
            &b.mods,
            &b.key,
            b.target.as_deref(),
            backend,
            move |action| {
                if leave_layer {
                    register::reset();
                }
                dispatch(&ctx, action);
            },
        );
        if let Err(error) = registered {
            return Err(format!("binding {:?}: {error}", b.action).into());
        }
    }

    pinnacle_api::block().await;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::{Value, json};

    const DESKTOP: &[u8] = include_bytes!("../../../generated/desktop.json");

    fn value() -> Value {
        serde_json::from_slice(DESKTOP).unwrap()
    }

    fn read(v: &Value) -> Result<Profile, String> {
        Profile::read(&serde_json::to_vec(v).unwrap())
    }

    fn s(list: &[&str]) -> Vec<String> {
        list.iter().map(|x| (*x).to_owned()).collect()
    }

    #[test]
    fn marker_accepts_trailing_marker() {
        assert_eq!(parse_wezterm_marker("zsh [wez:3:17:1]"), Some((3, 17, true)));
        assert_eq!(parse_wezterm_marker("[wez:0:0:n]"), Some((0, 0, false)));
        assert_eq!(
            parse_wezterm_marker("a [wez:1:2:n] b [wez:10:20:1]"),
            Some((10, 20, true))
        );
        assert_eq!(
            parse_wezterm_marker("[wez:18446744073709551615:7:n]"),
            Some((u64::MAX, 7, false))
        );
    }

    #[test]
    fn marker_rejects_malformed_titles() {
        for title in [
            "",
            "zsh",
            "[wez:1:2:1] trailing",
            "[wez:1:2:1] ",
            "[wez:1:2:x]",
            "[wez:1:2:11]",
            "[wez:1:2:]",
            "[wez:1:2]",
            "[wez:1:2:1:4]",
            "[wez:-1:2:1]",
            "[wez:+1:2:1]",
            "[wez::2:1]",
            "[wez:1::1]",
            "[wez:a:2:1]",
            "[wez:18446744073709551616:2:1]",
            "[WEZ:1:2:1]",
            "wez:1:2:1]",
            "[wez:1:2:1",
        ] {
            assert_eq!(parse_wezterm_marker(title), None, "{title:?}");
        }
    }

    #[test]
    fn profile_reads_generated_projection() {
        let p = Profile::read(DESKTOP).unwrap();
        assert_eq!(p.tags, ["main"]);
        assert_eq!(p.windows.outputs.internal, "eDP-1");
        assert_eq!(p.binds.layers, ["default", "system"]);
        assert!(p.binds.keys.iter().any(|b| b.action == Action::WifiTui && b.mods == "shift"));
        assert_eq!(p.actions["Passage"].capability, "credentials");
        assert!(!p.actions.contains_key("Launcher") && !p.actions.contains_key("Overview"));
    }

    #[test]
    fn profile_rejects_versions_and_unknown_fields() {
        for (path, bad) in [
            ("/schemaVersion", json!(2)),
            ("/version", json!("0.2.0")),
            ("/rustApi", json!("0.2.4")),
            ("/binds/keys/0/action", json!("Launcher")),
        ] {
            let mut v = value();
            *v.pointer_mut(path).unwrap() = bad;
            assert!(read(&v).is_err(), "{path}");
        }
        for path in ["", "/binds", "/binds/keys/0", "/actions/Passage", "/actions/Passage/exec"] {
            let mut v = value();
            v.pointer_mut(path)
                .unwrap()
                .as_object_mut()
                .unwrap()
                .insert("surprise".into(), json!(1));
            assert!(read(&v).is_err(), "unknown field accepted at {path:?}");
        }
        let mut v = value();
        v["processes"]["terminal"]["shell"] = json!("sh -c");
        assert!(read(&v).is_err());
    }

    #[test]
    fn profile_path_prefers_environment() {
        let exe = Path::new("/opt/pd/bin/pinnacle-config");
        assert_eq!(
            profile_path(Some("/tmp/p.json".into()), exe),
            PathBuf::from("/tmp/p.json")
        );
        for env in [None, Some(OsString::new())] {
            assert_eq!(
                profile_path(env, exe),
                PathBuf::from("/opt/pd/bin/../generated/desktop.json")
            );
        }
    }

    #[test]
    fn clean_env_restores_state_and_strips_transport() {
        let env = clean_env([
            ("HOME".to_owned(), "/home/u".to_owned()),
            ("XDG_STATE_HOME".to_owned(), "/compositor/state".to_owned()),
            (APP_STATE_ENV.to_owned(), "/home/u/.local/state".to_owned()),
            (SOCKET_ENV.to_owned(), "/run/pinnacle.sock".to_owned()),
            (PROFILE_ENV.to_owned(), "/x/desktop.json".to_owned()),
        ]);
        assert_eq!(env.get("XDG_STATE_HOME").unwrap(), "/home/u/.local/state");
        assert_eq!(env.get("HOME").unwrap(), "/home/u");
        for name in [SOCKET_ENV, PROFILE_ENV, APP_STATE_ENV] {
            assert!(!env.contains_key(name), "{name}");
        }
        assert_eq!(env.len(), 2);
    }

    #[test]
    fn clean_env_keeps_state_home_without_app_state() {
        let env = clean_env([
            ("XDG_STATE_HOME".to_owned(), "/s".to_owned()),
            (SOCKET_ENV.to_owned(), "x".to_owned()),
        ]);
        assert_eq!(env.get("XDG_STATE_HOME").unwrap(), "/s");
        assert_eq!(env.len(), 1);
    }

    #[test]
    fn launches_cover_every_launching_action() {
        let p = Profile::read(DESKTOP).unwrap();
        let l = resolve_launches("/home/u", &p).unwrap();
        assert_eq!(
            l["Terminal"],
            Launch::Argv(s(&[
                "/home/u/.local/bin/app2unit", "-s", "a", "--", "/usr/bin/wezterm", "start"
            ]))
        );
        assert_eq!(
            l["Passage"],
            Launch::Argv(s(&[
                "/home/u/.local/bin/app2unit", "-s", "a", "--", "/home/u/.local/bin/passage-fuzzel"
            ]))
        );
        assert_eq!(
            l["WifiMenu"],
            Launch::Argv(s(&[
                "/home/u/.local/bin/app2unit", "-s", "a", "--", "/usr/bin/iwmenu", "-l", "fuzzel"
            ]))
        );
        assert_eq!(
            l["VpnTui"],
            Launch::Tui { slice: "a".into(), argv: s(&["/usr/bin/sudo", "/usr/bin/tui-wireguard"]) }
        );
        assert_eq!(
            l["Mute"],
            Launch::Argv(s(&["/home/u/.local/bin/session", "osd", "volume-toggle"]))
        );
        // Terminal, five OSD actions and eight external actions.
        assert_eq!(l.len(), 14);
        assert!(!l.contains_key("Close") && !l.contains_key("EnterLayer"));
    }

    #[test]
    fn launches_reject_incomplete_specs() {
        let mut v = value();
        v["actions"]["Passage"].as_object_mut().unwrap().remove("exec");
        assert!(resolve_launches("/h", &read(&v).unwrap()).is_err());
        let mut v = value();
        v["actions"]["WifiTui"]["exec"]["kind"] = json!("shell");
        assert!(resolve_launches("/h", &read(&v).unwrap()).is_err());
        let mut v = value();
        v["actions"]["WifiTui"]["exec"] =
            json!({"kind": "wezterm-tui", "slice": "a", "homeRelative": "x", "args": []});
        assert!(resolve_launches("/h", &read(&v).unwrap()).is_err());
        let mut v = value();
        v["actions"]["WifiMenu"]["exec"]["argv"] = json!([]);
        assert!(resolve_launches("/h", &read(&v).unwrap()).is_err());
    }

    #[test]
    fn tui_splits_a_wezterm_pane_otherwise_opens_a_window() {
        let argv = s(&["/usr/bin/impala"]);
        let wez = Some((WEZTERM_APP_ID.to_owned(), "zsh [wez:2:9:n]".to_owned()));
        assert_eq!(
            tui_argv(wez, "/h", "a", &argv),
            s(&[
                "/usr/bin/wezterm", "cli", "--no-auto-start", "split-pane", "--pane-id", "9", "--",
                "/usr/bin/impala"
            ])
        );
        let fresh = s(&[
            "/h/.local/bin/app2unit", "-s", "a", "--", "/usr/bin/wezterm", "start", "--",
            "/usr/bin/impala",
        ]);
        for focused in [
            None,
            Some(("firefox".to_owned(), "x [wez:2:9:n]".to_owned())),
            Some((WEZTERM_APP_ID.to_owned(), "no marker".to_owned())),
        ] {
            assert_eq!(tui_argv(focused, "/h", "a", &argv), fresh);
        }
    }

    #[test]
    fn wezterm_move_plans() {
        assert_eq!(
            plan_wezterm_move(5, false, Some(2)),
            WezMove::IntoWindow { pane_id: 5, dst_win_id: 2 }
        );
        assert_eq!(
            plan_wezterm_move(5, true, Some(2)),
            WezMove::IntoWindow { pane_id: 5, dst_win_id: 2 }
        );
        assert_eq!(plan_wezterm_move(5, true, None), WezMove::WholeWindow);
        assert_eq!(plan_wezterm_move(5, false, None), WezMove::NewWindow { pane_id: 5 });
    }

    #[test]
    fn wezterm_cli_arguments() {
        assert_eq!(
            move_pane_to_window_args(5, 2),
            s(&["cli", "--no-auto-start", "move-pane-to-new-tab", "--pane-id", "5", "--window-id", "2"])
        );
        assert_eq!(
            activate_pane_args(5),
            s(&["cli", "--no-auto-start", "activate-pane", "--pane-id", "5"])
        );
        assert_eq!(
            move_pane_to_new_window_args(5),
            s(&["cli", "--no-auto-start", "move-pane-to-new-tab", "--pane-id", "5", "--new-window"])
        );
    }

    #[test]
    fn new_window_detection_ignores_snapshot_and_other_apps() {
        let snapshot: HashSet<u32> = [1, 2].into();
        assert_eq!(
            find_new_wezterm_window(&snapshot, [(1, true), (2, true), (3, false)]),
            None
        );
        assert_eq!(
            find_new_wezterm_window(&snapshot, [(1, true), (3, false), (4, true), (5, true)]),
            Some(4)
        );
        assert_eq!(find_new_wezterm_window(&snapshot, []), None);
    }

    #[test]
    fn visibility_and_move_decisions() {
        assert!(is_visible(true, true, true));
        for (a, b, c) in [(false, true, true), (true, false, true), (true, true, false)] {
            assert!(!is_visible(a, b, c));
        }
        assert!(should_move("eDP-1", "HDMI-A-1", true));
        assert!(!should_move("eDP-1", "eDP-1", true));
        assert!(!should_move("eDP-1", "HDMI-A-1", false));
        assert!(arrived(Some("HDMI-A-1"), "HDMI-A-1"));
        assert!(!arrived(Some("eDP-1"), "HDMI-A-1"));
        assert!(!arrived(None, "HDMI-A-1"));
        assert!(is_wezterm("org.wezfurlong.wezterm") && !is_wezterm("wezterm"));
    }

    #[test]
    fn modal_bindings_are_wired_through_the_system_layer() {
        let p = Profile::read(DESKTOP).unwrap();
        assert!(p.binds.keys.iter().any(|b| b.layer == "system" && b.action == Action::ExitLayer));
        assert!(p
            .binds
            .keys
            .iter()
            .any(|b| b.action == Action::EnterLayer && b.target.as_deref() == Some("system")));
        let leaving: Vec<_> = p
            .binds
            .keys
            .iter()
            .filter(|b| b.layer != "default" && b.action != Action::ExitLayer)
            .collect();
        assert_eq!(leaving.len(), 7);
        assert!(leaving.iter().all(|b| b.layer == "system"));
    }
}
