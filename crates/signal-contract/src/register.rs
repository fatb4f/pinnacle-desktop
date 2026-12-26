//! Register CUE-validated bindings inside a connected Pinnacle configuration.
use super::Action;
use pinnacle_api::{
    input::{Bind, BindLayer, Keysym, Mod, MouseButton, ToKeysym},
    pinnacle::Backend,
    window,
};

/// Clear the layer stack on startup or when leaving a modal layer.
pub fn reset() {
    BindLayer::DEFAULT.enter();
}

fn modifiers(mods: &str, backend: Backend) -> Result<Mod, &'static str> {
    let primary = match backend {
        Backend::Tty => Mod::SUPER,
        Backend::Window => Mod::ALT,
    };
    match mods {
        "none" => Ok(Mod::empty()),
        "mod" => Ok(primary),
        "mod+shift" => Ok(primary | Mod::SHIFT),
        "mod+ctrl" => Ok(primary | Mod::CTRL),
        "shift" => Ok(Mod::SHIFT),
        _ => Err("unknown modifiers"),
    }
}

/// Call once per binding. Dispatch runs on the press callback and must return promptly.
pub fn register(
    action: Action,
    layer: &str,
    mods: &str,
    key: &str,
    target: Option<&str>,
    backend: Backend,
    mut dispatch: impl FnMut(Action) + Send + 'static,
) -> Result<(), &'static str> {
    let mods = modifiers(mods, backend)?;
    let layer = match layer {
        "default" => BindLayer::DEFAULT,
        "" => return Err("missing layer"),
        name => BindLayer::get(name),
    };
    let destination = match (action, target) {
        (Action::EnterLayer, Some(name)) if !matches!(name, "" | "default") => {
            Some(BindLayer::get(name))
        }
        (Action::EnterLayer, _) => return Err("missing modal target"),
        (_, Some(_)) => return Err("unexpected layer target"),
        _ => None,
    };

    let (group, description) = action.metadata();
    let grab = match (action, key) {
        (Action::MoveGrab, "btn_left") => Some((MouseButton::Left, window::begin_move as fn(_))),
        (Action::ResizeGrab, "btn_right") => {
            Some((MouseButton::Right, window::begin_resize as fn(_)))
        }
        (Action::MoveGrab | Action::ResizeGrab, _) => return Err("wrong button for grab"),
        _ => None,
    };
    if let Some((button, begin)) = grab {
        layer
            .mousebind(mods, button)
            .group(group)
            .description(description)
            .on_press(move || begin(button));
        return Ok(());
    }

    if key.contains('\0') {
        return Err("invalid XKB name");
    }
    let symbol = key.to_keysym();
    if symbol == Keysym::NoSymbol {
        return Err("unknown XKB symbol");
    }
    let mut bind = layer.keybind(mods, symbol);
    bind.group(group).description(description);
    match (action, destination) {
        (Action::Reload, _) => bind.set_as_reload_config(),
        (Action::Quit, _) => bind.set_as_quit(),
        (Action::ExitLayer, _) => bind.on_press(reset),
        (_, Some(next)) => bind.on_press(move || next.enter()),
        _ => bind.on_press(move || dispatch(action)),
    };
    Ok(())
}
