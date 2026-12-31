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
    fs::{self, File, OpenOptions},
    io::Write,
    os::unix::fs::OpenOptionsExt,
    path::{Path, PathBuf},
    process::Stdio,
    sync::{Arc, Mutex, PoisonError},
    time::Duration,
};

use pinnacle_api::{
    input::libinput::{self, AccelProfile, Capability},
    layout::{self, LayoutGenerator, LayoutNode, LayoutResponse, generators::MasterStack},
    output::{self, OutputHandle},
    pinnacle::{self, Backend},
    process,
    signal::OutputSignal,
    tag,
    util::{Direction, Point, Size},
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
const FUZZEL: &str = "/usr/bin/fuzzel";
const TAG_TERMINAL: &str = "terminal";
const TAG_BROWSER: &str = "browser";
const PROFILE_ENV: &str = "PINNACLE_DESKTOP_PROFILE";
const APP_STATE_ENV: &str = "PINNACLE_APP_STATE";
const SOCKET_ENV: &str = "PINNACLE_GRPC_SOCKET";
// Rust stdlib OpenOptions always sets O_CLOEXEC on Unix.
const O_NONBLOCK: i32 = 0o4000;
const ENODEV: i32 = 19;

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

#[derive(Debug, Clone, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
struct PointerDevice {
    name: String,
    vendor: u32,
    product: u32,
    acceleration: String,
    accel_speed: f64,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
struct PointerPolicy {
    follow: String,
    motion: String,
    unavailable: String,
    backend: String,
    device: PointerDevice,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
struct Focus {
    source: String,
    missing_target: String,
    directional: String,
    monitor: String,
    pointer: PointerPolicy,
    overview: String,
    selection: String,
    #[serde(rename = "move")]
    move_policy: String,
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
    focus: Focus,
    // Sections the controller does not interpret. They stay present so that unknown
    // top-level fields are still rejected.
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
        let pointer = &profile.focus.pointer;
        if pointer.backend != "tty"
            || pointer.follow != "verified-output-focus"
            || pointer.device.acceleration != "flat"
            || pointer.device.accel_speed != 0.0
        {
            return Err("unsupported pointer-following policy".into());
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
// Virtual pointer helpers (pure)
// ---------------------------------------------------------------------------

fn is_virtual_event_sysname(name: &str) -> bool {
    name.strip_prefix("event")
        .is_some_and(|digits| !digits.is_empty() && digits.bytes().all(|b| b.is_ascii_digit()))
}

fn is_virtual_input_target(link: &str) -> bool {
    link.contains("/devices/virtual/input/")
}

fn matches_pointer_device(
    spec: &PointerDevice,
    name: &str,
    vendor: u32,
    product: u32,
    caps: Capability,
) -> bool {
    name == spec.name
        && vendor == spec.vendor
        && product == spec.product
        && caps.contains(Capability::POINTER)
        && !caps.contains(Capability::KEYBOARD)
}

fn find_virtual_pointer_event(sysfs_input: &Path, spec: &PointerDevice) -> Option<String> {
    let mut entries: Vec<_> = fs::read_dir(sysfs_input)
        .ok()?
        .filter_map(Result::ok)
        .collect();
    entries.sort_by_key(|entry| entry.file_name());
    for entry in entries {
        let Ok(sysname) = entry.file_name().into_string() else {
            continue;
        };
        if !is_virtual_event_sysname(&sysname) {
            continue;
        }
        let path = entry.path();
        let Ok(target) = fs::read_link(&path) else {
            continue;
        };
        if !is_virtual_input_target(&target.to_string_lossy()) {
            continue;
        }
        let device = path.join("device");
        let Ok(name) = fs::read_to_string(device.join("name")) else {
            continue;
        };
        if name.trim() != spec.name {
            continue;
        }
        let Ok(vendor_raw) = fs::read_to_string(device.join("id/vendor")) else {
            continue;
        };
        let Ok(product_raw) = fs::read_to_string(device.join("id/product")) else {
            continue;
        };
        let (Ok(vendor), Ok(product)) = (
            u32::from_str_radix(vendor_raw.trim(), 16),
            u32::from_str_radix(product_raw.trim(), 16),
        ) else {
            continue;
        };
        if vendor == spec.vendor && product == spec.product {
            return Some(sysname);
        }
    }
    None
}

#[allow(clippy::too_many_arguments)]
fn pointer_delta_x(
    from_name: &str,
    dest_name: &str,
    internal: &str,
    external: &str,
    from_loc: Point,
    dest_loc: Point,
    from_size: Size,
    dest_size: Size,
) -> Option<i32> {
    if from_name == dest_name {
        return None;
    }
    let known = |name: &str| name == internal || name == external;
    if !known(from_name) || !known(dest_name) {
        return None;
    }
    if from_loc.y != dest_loc.y {
        return None;
    }
    if from_size.w == 0 || from_size.h == 0 || from_size != dest_size {
        return None;
    }
    let dx = dest_loc.x.checked_sub(from_loc.x)?;
    (dx.unsigned_abs() == from_size.w).then_some(dx)
}

fn encode_rel_x_events(dx: i32) -> [u8; 48] {
    const EV_SYN: u16 = 0;
    const EV_REL: u16 = 2;
    const SYN_REPORT: u16 = 0;
    const REL_X: u16 = 0;

    fn write_event(buf: &mut [u8], kind: u16, code: u16, value: i32) {
        // Linux 64-bit struct input_event: i64 tv_sec, i64 tv_usec, u16 type, u16 code, i32 value.
        buf[0..8].copy_from_slice(&0i64.to_ne_bytes());
        buf[8..16].copy_from_slice(&0i64.to_ne_bytes());
        buf[16..18].copy_from_slice(&kind.to_ne_bytes());
        buf[18..20].copy_from_slice(&code.to_ne_bytes());
        buf[20..24].copy_from_slice(&value.to_ne_bytes());
    }

    let mut buf = [0u8; 48];
    write_event(&mut buf[0..24], EV_REL, REL_X, dx);
    write_event(&mut buf[24..48], EV_SYN, SYN_REPORT, 0);
    buf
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

fn focus_output(ctx: &Context, dest: &OutputHandle) {
    // Serialize focus+carry transitions. Signal callbacks never acquire focus_op.
    let _focus_guard = ctx
        .pointer
        .focus_op
        .lock()
        .unwrap_or_else(PoisonError::into_inner);
    let cached_from = ctx
        .pointer
        .pointer_output
        .lock()
        .unwrap_or_else(PoisonError::into_inner)
        .clone();
    let from_name = cached_from.or_else(|| output::get_focused().map(|o| o.name()));

    dest.focus();
    if !dest.focused() {
        return;
    }

    let dest_name = dest.name();
    let Some(from_name) = from_name else { return };
    if from_name == dest_name {
        return;
    }
    let Some(from) = output::get_by_name(&from_name) else {
        return;
    };
    let (Some(from_loc), Some(dest_loc), Some(from_size), Some(dest_size)) = (
        from.loc(),
        dest.loc(),
        from.logical_size(),
        dest.logical_size(),
    ) else {
        return;
    };
    let Some(dx) = pointer_delta_x(
        &from_name,
        &dest_name,
        &ctx.internal,
        &ctx.external,
        from_loc,
        dest_loc,
        from_size,
        dest_size,
    ) else {
        return;
    };

    let events = encode_rel_x_events(dx);
    let moved = {
        let mut fd_guard = ctx
            .pointer
            .pointer_fd
            .lock()
            .unwrap_or_else(PoisonError::into_inner);
        match fd_guard.as_mut() {
            Some(file) => match file.write(&events) {
                Ok(n) => n == events.len(),
                Err(err) => {
                    if err.raw_os_error() == Some(ENODEV) {
                        *fd_guard = None;
                    }
                    false
                }
            },
            None => false,
        }
    };
    if moved {
        *ctx.pointer
            .pointer_output
            .lock()
            .unwrap_or_else(PoisonError::into_inner) = Some(dest_name);
    }
}

async fn focus_display(ctx: Arc<Context>, dest_name: String) {
    let Some(dest) = output::get_by_name(&dest_name) else {
        return;
    };
    if !dest.enabled() {
        return;
    }
    focus_output(&ctx, &dest);
}

fn follow(ctx: &Context, win: &WindowHandle, dest: &OutputHandle) -> bool {
    let out = visible_output(win);
    if !arrived(out.as_ref().map(OutputHandle::name).as_deref(), &dest.name()) {
        return false;
    }
    focus_output(ctx, dest);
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

async fn move_wezterm(
    ctx: Arc<Context>,
    win: WindowHandle,
    dest: OutputHandle,
    pane_id: u64,
    is_single: bool,
) {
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
            follow(&ctx, &dst_win, &dest);
        }
        WezMove::WholeWindow => {
            win.move_to_output(&dest);
            follow(&ctx, &win, &dest);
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
                    follow(&ctx, &new_win, &dest);
                    return;
                }
                tokio::time::sleep(Duration::from_millis(20)).await;
            }
        }
    }
}

async fn move_focused_to(ctx: Arc<Context>, dest_name: String) {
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
        move_wezterm(ctx, win, dest, pane_id, is_single).await;
        return;
    }
    win.move_to_output(&dest);
    follow(&ctx, &win, &dest);
}

// ---------------------------------------------------------------------------
// Dispatch
// ---------------------------------------------------------------------------

struct PointerCarry {
    focus_op: Mutex<()>,
    pointer_output: Mutex<Option<String>>,
    pointer_fd: Mutex<Option<File>>,
}

impl PointerCarry {
    fn new() -> Self {
        Self {
            focus_op: Mutex::new(()),
            pointer_output: Mutex::new(None),
            pointer_fd: Mutex::new(None),
        }
    }
}

struct Context {
    home: String,
    launches: HashMap<String, Launch>,
    internal: String,
    external: String,
    pointer: Arc<PointerCarry>,
    prev_tag: Mutex<HashMap<String, String>>,
}

fn default_tag_for_app(app_id: &str) -> Option<&'static str> {
    if is_wezterm(app_id) {
        return Some(TAG_TERMINAL);
    }
    let lower = app_id.to_ascii_lowercase();
    if lower.contains("google-chrome") || lower.contains("chromium") || lower.contains("mullvad") {
        return Some(TAG_BROWSER);
    }
    None
}

fn format_window_entry(id: u32, output: &str, tag: &str, app_id: &str, title: &str) -> String {
    format!("{id}\t[{output} | {tag}] {app_id} — {title}")
}

fn parse_window_entry_id(line: &str) -> Option<u32> {
    line.split('\t').next()?.trim().parse::<u32>().ok()
}

fn find_tag_on_output(out: &OutputHandle, name: &str) -> Option<tag::TagHandle> {
    tag::get_all().find(|t| t.output() == *out && t.name() == name)
}

fn switch_tag_on_output(ctx: &Context, out: &OutputHandle, target_name: &str) {
    let out_name = out.name();
    let current = tag::get_all()
        .find(|t| t.output() == *out && t.active())
        .map(|t| t.name());
    let Some(target) = find_tag_on_output(out, target_name) else {
        return;
    };
    if let Some(cur) = current
        && cur != target_name
    {
        ctx.prev_tag
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .insert(out_name, cur);
    }
    target.switch_to();
}

fn switch_tag(ctx: &Context, target_name: &str) {
    let Some(out) = output::get_focused() else {
        return;
    };
    switch_tag_on_output(ctx, &out, target_name);
}

fn toggle_tag(target_name: &str) {
    let Some(out) = output::get_focused() else {
        return;
    };
    if let Some(target) = find_tag_on_output(&out, target_name) {
        target.toggle_active();
    }
}

fn move_focused_to_tag(target_name: &str) {
    let Some(win) = window::get_focused() else {
        return;
    };
    let Some(out) = visible_output(&win).or_else(output::get_focused) else {
        return;
    };
    if let Some(target) = find_tag_on_output(&out, target_name) {
        win.move_to_tag(&target);
    }
}

fn switch_previous_tag(ctx: &Context) {
    let Some(out) = output::get_focused() else {
        return;
    };
    let prev = ctx
        .prev_tag
        .lock()
        .unwrap_or_else(PoisonError::into_inner)
        .get(&out.name())
        .cloned();
    if let Some(prev_name) = prev {
        switch_tag_on_output(ctx, &out, &prev_name);
    }
}

async fn open_window_switcher(ctx: Arc<Context>) {
    let entries: Vec<String> = window::get_all()
        .map(|w| {
            let out_name = w
                .output()
                .map(|o| o.name())
                .unwrap_or_else(|| "?".to_owned());
            let tag_name = w
                .tags()
                .next()
                .map(|t| t.name())
                .unwrap_or_else(|| "-".to_owned());
            format_window_entry(w.id(), &out_name, &tag_name, &w.app_id(), &w.title())
        })
        .collect();
    if entries.is_empty() {
        return;
    }
    let input = entries.join("\n") + "\n";
    let selection = tokio::task::spawn_blocking(move || {
        let mut child = std::process::Command::new(FUZZEL)
            .args(["--dmenu", "--prompt", "window> "])
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()
            .ok()?;
        if let Some(mut stdin) = child.stdin.take() {
            let _ = stdin.write_all(input.as_bytes());
        }
        let output = child.wait_with_output().ok()?;
        if !output.status.success() {
            return None;
        }
        let line = String::from_utf8_lossy(&output.stdout).trim().to_owned();
        parse_window_entry_id(&line)
    })
    .await
    .ok()
    .flatten();
    let Some(win_id) = selection else {
        return;
    };
    let Some(win) = window::get_all().find(|w| w.id() == win_id) else {
        return;
    };
    let Some(out) = win.output() else {
        return;
    };
    if let Some(target_tag) = win.tags().next()
        && !target_tag.active()
    {
        switch_tag_on_output(&ctx, &out, &target_tag.name());
    }
    follow(&ctx, &win, &out);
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

fn dispatch(ctx: &Arc<Context>, action: Action) {
    match action {
        Action::Close | Action::Float | Action::Maximize | Action::Fullscreen => {
            window_action(action)
        }
        Action::FocusLeft => navigate(Direction::Left),
        Action::FocusRight => navigate(Direction::Right),
        Action::FocusUp => navigate(Direction::Up),
        Action::FocusDown => navigate(Direction::Down),
        Action::FocusInternal => {
            tokio::spawn(focus_display(ctx.clone(), ctx.internal.clone()));
        }
        Action::FocusExternal => {
            tokio::spawn(focus_display(ctx.clone(), ctx.external.clone()));
        }
        Action::MoveInternal => {
            tokio::spawn(move_focused_to(ctx.clone(), ctx.internal.clone()));
        }
        Action::MoveExternal => {
            tokio::spawn(move_focused_to(ctx.clone(), ctx.external.clone()));
        }
        Action::WindowSwitcher => {
            tokio::spawn(open_window_switcher(ctx.clone()));
        }
        Action::TagTerminal => switch_tag(ctx, TAG_TERMINAL),
        Action::TagBrowser => switch_tag(ctx, TAG_BROWSER),
        Action::ToggleTagTerminal => toggle_tag(TAG_TERMINAL),
        Action::ToggleTagBrowser => toggle_tag(TAG_BROWSER),
        Action::MoveToTagTerminal => move_focused_to_tag(TAG_TERMINAL),
        Action::MoveToTagBrowser => move_focused_to_tag(TAG_BROWSER),
        Action::TagPrevious => switch_previous_tag(ctx),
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
    window::add_window_rule(|win| {
        let Some(tag_name) = default_tag_for_app(&win.app_id()) else {
            return;
        };
        if let Some(out) = win.output().or_else(output::get_focused)
            && let Some(tag) = find_tag_on_output(&out, tag_name)
        {
            win.set_tags([tag]);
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
        pointer: Arc::new(PointerCarry::new()),
        prev_tag: Mutex::new(HashMap::new()),
    });
    let _pointer_enter = if backend == Backend::Tty {
        let pointer = ctx.pointer.clone();
        let enter_handle =
            output::connect_signal(OutputSignal::PointerEnter(Box::new(move |out| {
                *pointer
                    .pointer_output
                    .lock()
                    .unwrap_or_else(PoisonError::into_inner) = Some(out.name());
            })));
        let pointer = ctx.pointer.clone();
        let spec = profile.focus.pointer.device.clone();
        libinput::for_each_device(move |dev| {
            if !matches_pointer_device(
                &spec,
                &dev.name(),
                dev.vendor_id(),
                dev.product_id(),
                dev.capabilities(),
            ) {
                return;
            }
            let Some(sysname) = find_virtual_pointer_event(Path::new("/sys/class/input"), &spec)
            else {
                return;
            };
            let path = Path::new("/dev/input").join(&sysname);
            let file = match OpenOptions::new()
                .write(true)
                .custom_flags(O_NONBLOCK)
                .open(&path)
            {
                Ok(file) => file,
                Err(error) => {
                    eprintln!("pinnacle-config: open {} failed: {error}", path.display());
                    return;
                }
            };
            dev.set_accel_profile(AccelProfile::Flat);
            dev.set_accel_speed(spec.accel_speed);
            *pointer
                .pointer_fd
                .lock()
                .unwrap_or_else(PoisonError::into_inner) = Some(file);
        });
        Some(enter_handle)
    } else {
        None
    };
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
    fn default_tag_assigns_terminal_and_browser() {
        assert_eq!(default_tag_for_app(WEZTERM_APP_ID), Some(TAG_TERMINAL));
        assert_eq!(default_tag_for_app("Google-chrome"), Some(TAG_BROWSER));
        assert_eq!(default_tag_for_app("google-chrome"), Some(TAG_BROWSER));
        assert_eq!(default_tag_for_app("chromium"), Some(TAG_BROWSER));
        assert_eq!(default_tag_for_app("other-app"), None);
    }

    #[test]
    fn window_entry_round_trips_id() {
        let line = format_window_entry(42, "eDP-1", "terminal", WEZTERM_APP_ID, "shell");
        assert_eq!(parse_window_entry_id(&line), Some(42));
        assert_eq!(parse_window_entry_id("no-id"), None);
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
        assert_eq!(p.tags, ["terminal", "browser"]);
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

    fn pointer_spec() -> PointerDevice {
        PointerDevice {
            name: "keyd virtual pointer".into(),
            vendor: 0x0fac,
            product: 0x1ade,
            acceleration: "flat".into(),
            accel_speed: 0.0,
        }
    }

    #[test]
    fn profile_reads_and_validates_focus_pointer_policy() {
        let p = Profile::read(DESKTOP).unwrap();
        assert_eq!(p.focus.monitor, "explicit-output");
        assert_eq!(p.focus.pointer.backend, "tty");
        assert_eq!(p.focus.pointer.follow, "verified-output-focus");
        assert_eq!(p.focus.pointer.device.name, "keyd virtual pointer");
        assert_eq!(p.focus.pointer.device.vendor, 0x0fac);
        assert_eq!(p.focus.pointer.device.product, 0x1ade);
        assert_eq!(p.focus.pointer.device.acceleration, "flat");
        assert_eq!(p.focus.pointer.device.accel_speed, 0.0);

        for (path, bad) in [
            ("/focus/pointer/backend", json!("window")),
            ("/focus/pointer/follow", json!("always")),
            ("/focus/pointer/device/acceleration", json!("adaptive")),
            ("/focus/pointer/device/accelSpeed", json!(0.5)),
        ] {
            let mut v = value();
            *v.pointer_mut(path).unwrap() = bad;
            assert!(read(&v).is_err(), "{path}");
        }
        for path in ["/focus", "/focus/pointer", "/focus/pointer/device"] {
            let mut v = value();
            v.pointer_mut(path)
                .unwrap()
                .as_object_mut()
                .unwrap()
                .insert("surprise".into(), json!(1));
            assert!(read(&v).is_err(), "unknown field accepted at {path:?}");
        }
    }

    #[test]
    fn virtual_event_sysname_and_target_filters() {
        for good in ["event0", "event7", "event42"] {
            assert!(is_virtual_event_sysname(good), "{good}");
        }
        for bad in ["", "event", "eventa", "event1a", "mouse0", "js0", "Event1"] {
            assert!(!is_virtual_event_sysname(bad), "{bad}");
        }
        assert!(is_virtual_input_target("../../devices/virtual/input/input12/event15"));
        assert!(!is_virtual_input_target("../../devices/pci0000:00/input/input1/event1"));
        assert!(!is_virtual_input_target("../../devices/virtual/misc/uinput"));
    }

    #[test]
    fn pointer_device_matcher_requires_exact_pointer_only_match() {
        let spec = pointer_spec();
        assert!(matches_pointer_device(
            &spec,
            "keyd virtual pointer",
            0x0fac,
            0x1ade,
            Capability::POINTER
        ));
        assert!(!matches_pointer_device(
            &spec,
            "keyd virtual keyboard",
            0x0fac,
            0x1ade,
            Capability::POINTER
        ));
        assert!(!matches_pointer_device(
            &spec,
            "keyd virtual pointer",
            0x0fac,
            0x0ade,
            Capability::POINTER
        ));
        assert!(!matches_pointer_device(
            &spec,
            "keyd virtual pointer",
            0x0001,
            0x1ade,
            Capability::POINTER
        ));
        assert!(!matches_pointer_device(
            &spec,
            "keyd virtual pointer",
            0x0fac,
            0x1ade,
            Capability::POINTER | Capability::KEYBOARD
        ));
        assert!(!matches_pointer_device(
            &spec,
            "keyd virtual pointer",
            0x0fac,
            0x1ade,
            Capability::KEYBOARD
        ));
    }

    #[test]
    fn find_virtual_pointer_event_picks_virtual_pointer_from_sysfs() {
        let base = std::env::temp_dir().join(format!(
            "pinnacle-config-sysfs-test-{}-{}",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let sysfs_input = base.join("class/input");
        fs::create_dir_all(&sysfs_input).unwrap();

        let make_dev = |rel: &str, name: &str, vendor: &str, product: &str, event: &str| {
            let dev = base.join(rel);
            fs::create_dir_all(dev.join("device/id")).unwrap();
            fs::write(dev.join("device/name"), format!("{name}\n")).unwrap();
            fs::write(dev.join("device/id/vendor"), format!("{vendor}\n")).unwrap();
            fs::write(dev.join("device/id/product"), format!("{product}\n")).unwrap();
            std::os::unix::fs::symlink(&dev, sysfs_input.join(event)).unwrap();
        };

        // Physical PCI device with identical name/ids must be ignored.
        make_dev(
            "devices/pci0000:00/input/input1/event1",
            "keyd virtual pointer",
            "0fac",
            "1ade",
            "event1",
        );
        // Virtual keyboard (0ade) must be ignored.
        make_dev(
            "devices/virtual/input/input2/event2",
            "keyd virtual pointer",
            "0fac",
            "0ade",
            "event2",
        );
        // Matching virtual pointer must be chosen.
        make_dev(
            "devices/virtual/input/input3/event3",
            "keyd virtual pointer",
            "0fac",
            "1ade",
            "event3",
        );

        let found = find_virtual_pointer_event(&sysfs_input, &pointer_spec());
        let _ = fs::remove_dir_all(&base);
        assert_eq!(found.as_deref(), Some("event3"));
    }

    #[test]
    fn pointer_delta_x_checks_geometry_and_output_pair() {
        let p0 = Point { x: 0, y: 0 };
        let p1 = Point { x: 1920, y: 0 };
        let sz = Size { w: 1920, h: 1080 };
        assert_eq!(
            pointer_delta_x("eDP-1", "HDMI-A-1", "eDP-1", "HDMI-A-1", p0, p1, sz, sz),
            Some(1920)
        );
        assert_eq!(
            pointer_delta_x("HDMI-A-1", "eDP-1", "eDP-1", "HDMI-A-1", p1, p0, sz, sz),
            Some(-1920)
        );
        // Same output.
        assert_eq!(
            pointer_delta_x("eDP-1", "eDP-1", "eDP-1", "HDMI-A-1", p0, p0, sz, sz),
            None
        );
        // Third output.
        assert_eq!(
            pointer_delta_x("eDP-1", "DP-1", "eDP-1", "HDMI-A-1", p0, p1, sz, sz),
            None
        );
        // Vertical offset.
        assert_eq!(
            pointer_delta_x(
                "eDP-1",
                "HDMI-A-1",
                "eDP-1",
                "HDMI-A-1",
                p0,
                Point { x: 1920, y: 10 },
                sz,
                sz
            ),
            None
        );
        // Mismatched size.
        assert_eq!(
            pointer_delta_x(
                "eDP-1",
                "HDMI-A-1",
                "eDP-1",
                "HDMI-A-1",
                p0,
                p1,
                sz,
                Size { w: 2560, h: 1440 }
            ),
            None
        );
        // Gap between outputs.
        assert_eq!(
            pointer_delta_x(
                "eDP-1",
                "HDMI-A-1",
                "eDP-1",
                "HDMI-A-1",
                p0,
                Point { x: 2000, y: 0 },
                sz,
                sz
            ),
            None
        );
    }

    #[test]
    fn encode_rel_x_events_matches_64bit_input_event_layout() {
        let bytes = encode_rel_x_events(-1920);
        assert_eq!(bytes.len(), 48);
        assert_eq!(&bytes[0..16], &[0u8; 16]);
        assert_eq!(u16::from_ne_bytes(bytes[16..18].try_into().unwrap()), 2); // EV_REL
        assert_eq!(u16::from_ne_bytes(bytes[18..20].try_into().unwrap()), 0); // REL_X
        assert_eq!(i32::from_ne_bytes(bytes[20..24].try_into().unwrap()), -1920);
        assert_eq!(&bytes[24..40], &[0u8; 16]);
        assert_eq!(u16::from_ne_bytes(bytes[40..42].try_into().unwrap()), 0); // EV_SYN
        assert_eq!(u16::from_ne_bytes(bytes[42..44].try_into().unwrap()), 0); // SYN_REPORT
        assert_eq!(i32::from_ne_bytes(bytes[44..48].try_into().unwrap()), 0);
    }
}
