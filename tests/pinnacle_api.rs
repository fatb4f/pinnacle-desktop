//! Compile-only signature checks against Pinnacle's Rust library and generated gRPC client.
//! Probe arguments are placeholders. This example never installs a profile or opens a socket.
#![allow(dead_code)]

include!("../generated/pinnacle.rs");
#[path = "../crates/signal-contract/src/register.rs"]
mod register;

use pinnacle_api::{
    input::{
        self, Bind, BindInfoKind, Keysym, Mod, MouseButton,
        libinput::{self, AccelProfile, Capability},
    },
    layout::{self, LayoutGenerator, LayoutResponse, generators::MasterStack},
    output,
    pinnacle::{self, Backend},
    process::{Child, Command, ExitInfo},
    signal::OutputSignal,
    tag,
    util::{Direction, Point, Size},
    window,
};
use pinnacle_api_defs::pinnacle::input::v1::{
    GetBindInfosRequest, GetBindInfosResponse, GetBindLayerStackRequest, GetBindLayerStackResponse,
    input_service_client::InputServiceClient,
};

fn main() {}

async fn session(internal_tag: &'static str) -> Result<(), Box<dyn std::error::Error>> {
    pinnacle_api::connect().await?;
    register::reset();
    match pinnacle::backend() {
        Backend::Tty | Backend::Window => {}
    }
    output::for_each_output(move |out| {
        if let Some(tag) = tag::add(out, [internal_tag]).next() {
            tag.set_active(true);
        }
    });
    let _requester = layout::manage(|args| LayoutResponse {
        root_node: MasterStack::default().layout(args.window_count),
        tree_id: 1,
    });
    pinnacle_api::block().await;
    Ok(())
}

fn input_configuration() {
    input::set_xkb_config(
        input::XkbConfig::new()
            .with_model("chromebook")
            .with_layout("us"),
    );
    input::set_repeat_rate(25, 400);
    libinput::for_each_device(|dev| {
        if dev.device_type().is_touchpad() {
            dev.set_natural_scroll(true);
        }
        let _: (String, u32, u32, Capability) =
            (dev.name(), dev.vendor_id(), dev.product_id(), dev.capabilities());
        if dev.capabilities().contains(Capability::POINTER)
            && !dev.capabilities().contains(Capability::KEYBOARD)
        {
            dev.set_accel_profile(AccelProfile::Flat);
            dev.set_accel_speed(0.0);
        }
    });
    let _enter = output::connect_signal(OutputSignal::PointerEnter(Box::new(|out| {
        let _: (bool, Option<Point>, Option<Size>) = (out.focused(), out.loc(), out.logical_size());
    })));
    // Probe the opt-in API independently. The profile opts no callback into locked operation.
    input::keybind(Mod::empty(), Keysym::XF86_AudioMute)
        .allow_when_locked()
        .on_release(|| {});
}

fn binding(
    action: &str,
    layer: &str,
    mods: &str,
    key: &str,
    target: Option<&str>,
) -> Result<(), &'static str> {
    register::register(
        action.parse()?,
        layer,
        mods,
        key,
        target,
        pinnacle::backend(),
        |_| {},
    )
}

fn visible_output(win: &window::WindowHandle) -> Option<output::OutputHandle> {
    win.loc()?;
    win.output()
        .filter(|out| out.enabled() && win.is_on_active_tag())
}

fn navigation(direction: Direction) {
    let Some(win) = window::get_focused() else {
        return;
    };
    let Some(out) = visible_output(&win) else {
        return;
    };
    if let Some(next) = win
        .in_direction(direction)
        .find(|next| next != &win && visible_output(next).as_ref() == Some(&out))
    {
        next.raise();
        next.set_focused(true);
    }
}

fn move_to(name: &str) {
    let Some(win) = window::get_focused() else {
        return;
    };
    let Some(from) = visible_output(&win) else {
        return;
    };
    let Some(out) = output::get_by_name(name).filter(|out| out != &from && out.enabled()) else {
        return;
    };
    win.move_to_output(&out);
    if visible_output(&win).as_ref() == Some(&out) {
        out.focus();
        win.raise();
        win.set_focused(true);
    }
}

fn window_action(action: Action) {
    let Some(win) = window::get_focused() else {
        return;
    };
    match action {
        Action::Maximize => win.toggle_maximized(),
        Action::Fullscreen => win.toggle_fullscreen(),
        Action::Float => win.toggle_floating(),
        Action::Close => win.close(),
        _ => {}
    }
}

fn inventory() {
    for bind in input::bind_infos() {
        let _: (String, String, Option<String>, Mod) =
            (bind.group, bind.description, bind.layer.name(), bind.mods);
        let _: (bool, bool, bool) = (bind.quit, bind.reload_config, bind.allow_when_locked);
        match bind.kind {
            BindInfoKind::Key { key_code, xkb_name } => {
                let _: (u32, String) = (key_code, xkb_name);
            }
            BindInfoKind::Mouse { button } => {
                let _: MouseButton = button;
            }
        }
    }
}

async fn ipc(
    mut client: InputServiceClient<tonic::transport::Channel>,
) -> Result<tonic::Response<GetBindInfosResponse>, tonic::Status> {
    let _: tonic::Response<GetBindLayerStackResponse> = client
        .get_bind_layer_stack(GetBindLayerStackRequest {})
        .await?;
    client.get_bind_infos(GetBindInfosRequest {}).await
}

async fn process(program: &str, argv: &[String], once: bool) -> Option<ExitInfo> {
    let mut command = Command::new(program);
    command.args(argv);
    if once {
        command.once();
    } else {
        command.unique();
    }
    let child: Child = command.spawn()?;
    Some(child.wait_async().await)
}
