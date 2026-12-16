// Generated from src/cue/platform/pinnacle/binds.cue.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Action {
    Terminal,
    Launcher,
    Overview,
    Close,
    Float,
    Maximize,
    Fullscreen,
    MoveGrab,
    ResizeGrab,
    MoveInternal,
    MoveExternal,
    BrightnessUp,
    BrightnessDown,
    VolumeUp,
    VolumeDown,
    Mute,
    EnterLayer,
    ExitLayer,
    Reload,
    Quit,
    FocusLeft,
    FocusRight,
    FocusUp,
    FocusDown,
}

impl Action {
    pub fn metadata(self) -> (&'static str, &'static str) {
        match self {
            Self::Terminal => ("Apps", "Open WezTerm"),
            Self::Launcher => ("Apps", "Launch an application"),
            Self::Overview => ("Apps", "Pick a visible window"),
            Self::Close => ("Window", "Close focused window"),
            Self::Float => ("Window", "Toggle floating"),
            Self::Maximize => ("Window", "Toggle maximized"),
            Self::Fullscreen => ("Window", "Toggle fullscreen"),
            Self::MoveGrab => ("Window", "Drag window"),
            Self::ResizeGrab => ("Window", "Resize window"),
            Self::MoveInternal => ("Output", "Move and follow to internal display"),
            Self::MoveExternal => ("Output", "Move and follow to external display"),
            Self::BrightnessUp => ("Hardware", "Increase brightness"),
            Self::BrightnessDown => ("Hardware", "Decrease brightness"),
            Self::VolumeUp => ("Hardware", "Increase volume"),
            Self::VolumeDown => ("Hardware", "Decrease volume"),
            Self::Mute => ("Hardware", "Toggle mute"),
            Self::EnterLayer => ("Layer", "Enter bind layer"),
            Self::ExitLayer => ("Layer", "Return to default"),
            Self::Reload => ("Session", "Reload configuration"),
            Self::Quit => ("Session", "Quit Pinnacle"),
            Self::FocusLeft => ("Focus", "Focus Left"),
            Self::FocusRight => ("Focus", "Focus Right"),
            Self::FocusUp => ("Focus", "Focus Up"),
            Self::FocusDown => ("Focus", "Focus Down"),
        }
    }
}

impl std::str::FromStr for Action {
    type Err = &'static str;

    fn from_str(name: &str) -> Result<Self, Self::Err> {
        match name {
            "Terminal" => Ok(Self::Terminal),
            "Launcher" => Ok(Self::Launcher),
            "Overview" => Ok(Self::Overview),
            "Close" => Ok(Self::Close),
            "Float" => Ok(Self::Float),
            "Maximize" => Ok(Self::Maximize),
            "Fullscreen" => Ok(Self::Fullscreen),
            "MoveGrab" => Ok(Self::MoveGrab),
            "ResizeGrab" => Ok(Self::ResizeGrab),
            "MoveInternal" => Ok(Self::MoveInternal),
            "MoveExternal" => Ok(Self::MoveExternal),
            "BrightnessUp" => Ok(Self::BrightnessUp),
            "BrightnessDown" => Ok(Self::BrightnessDown),
            "VolumeUp" => Ok(Self::VolumeUp),
            "VolumeDown" => Ok(Self::VolumeDown),
            "Mute" => Ok(Self::Mute),
            "EnterLayer" => Ok(Self::EnterLayer),
            "ExitLayer" => Ok(Self::ExitLayer),
            "Reload" => Ok(Self::Reload),
            "Quit" => Ok(Self::Quit),
            "FocusLeft" => Ok(Self::FocusLeft),
            "FocusRight" => Ok(Self::FocusRight),
            "FocusUp" => Ok(Self::FocusUp),
            "FocusDown" => Ok(Self::FocusDown),
            _ => Err("unknown Pinnacle action"),
        }
    }
}
