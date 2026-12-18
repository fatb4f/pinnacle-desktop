local P = require("pinnacle")
local I = require("pinnacle.input")
local O = require("pinnacle.output")
local T = require("pinnacle.tag")
local W = require("pinnacle.window")
local L = require("pinnacle.layout")
local Proc = require("pinnacle.process")
P.setup(function()
    local mod = P.backend() == "window" and "alt" or "super"
    I.enter_bind_layer(nil)

    -- Apply before mapping so neither launch path splits the current tile.
    W.add_window_rule(function(win)
        if win:app_id() == "org.wezfurlong.wezterm" then
            win:set_maximized(true)
        end
    end)

    local function visible_output(win)
        if not win or not win:loc() or not win:is_on_active_tag() then return end
        local out = win:output()
        if out and out:enabled() then return out end
    end

    local positions = {
        ["HDMI-A-1"] = {x=1920, y=0},
        ["eDP-1"] = {x=0, y=0},
    }
    -- Pinnacle 0.2.4 focuses an output without moving the pointer.
    -- Only the dedicated session can use the existing keyd virtual mouse.
    local pointer_fd, pointer_output
    if P.backend() == "tty" then
        local px = require("posix")
        O.connect_signal({pointer_enter=function(out) pointer_output = out end})
        require("pinnacle.input.libinput").for_each_device(function(dev)
            if not dev.sysname:match("^event%d+$") or dev:name() ~= "keyd virtual pointer" then return end
            local link = px.readlink("/sys/class/input/" .. dev.sysname)
            if not link or not link:find("/devices/virtual/input/", 1, true) then return end
            local caps = dev:capabilities()
            if not caps.pointer or caps.keyboard or dev:vendor_id() ~= 4012
                    or dev:product_id() ~= 6878 then return end
            local fd = px.open("/dev/input/" .. dev.sysname, px.O_WRONLY | px.O_NONBLOCK | px.O_CLOEXEC)
            if not fd then return end
            dev:set_accel_profile("flat")
            if pointer_fd then px.close(pointer_fd) end
            pointer_fd = fd
        end)
    end

    local function focus_output(dest)
        local from = pointer_output or O.get_focused()
        dest:focus()
        if not pointer_fd or not from or from.name == dest.name or not dest:focused() then return end
        if not positions[from.name] or not positions[dest.name] then return end
        local a, b = from:loc(), dest:loc()
        local src, dst = from:logical_size(), dest:logical_size()
        if not a or not b or not src or not dst or a.y ~= b.y or src.height ~= dst.height
                or src.width ~= dst.width or math.abs(b.x - a.x) ~= src.width then return end
        -- Linux input_event: one relative horizontal displacement and SYN_REPORT.
        local events = string.pack("llHHi", 0, 0, 2, 0, b.x - a.x)
            .. string.pack("llHHi", 0, 0, 0, 0, 0)
        if require("posix").write(pointer_fd, events) == #events then pointer_output = dest end
    end

    local function focus(win, expected_output, follow)
        local out = visible_output(win)
        if not out or out.name ~= expected_output then return false end
        if follow then focus_output(out) end
        win:raise()
        win:set_focused(true)
        return true
    end

    local function overview()
        local rows, choices = {}, {}
        for _, win in ipairs(W.get_all()) do
            local out = visible_output(win)
            if out then
                local title = win:title()
                if title == "" then title = win:app_id() end
                rows[#rows + 1] = string.format("%s   #%d", title:gsub("%c", " "), win.id)
                choices[#rows] = {win=win, output=out.name}
            end
        end
        if #rows == 0 then return end

        -- Keep titles in a private pipe. Yield while Fuzzel owns the keyboard.
        local px, cq = require("posix"), require("cqueues")
        local job = px.popen_pipeline({
            function() io.write(table.concat(rows, "\n"), "\n") end,
            {"fuzzel", "--dmenu", "--index", "--only-match",
             "--cache=/dev/null", "--log-level=none", "--no-icons", "--minimal-lines",
             "--width=68", "--prompt=Windows  ", "--placeholder=Window title"},
        }, "r")
        cq.poll({pollfd=job.fd, events="r"})
        cq.cancel(job.fd)
        local line = px.read(job.fd, 64)
        local reason, status = px.pclose(job)
        if reason ~= "exited" or status ~= 0 or not line then return end

        -- Recheck the original handle and output after the picker closes.
        local index = tonumber(line:match("^(%d+)%s*$") or "")
        local choice = index and choices[index + 1]
        if choice then focus(choice.win, choice.output, true) end
    end

    O.for_each_output(function(out)
        local pos = positions[out.name]
        if pos and out:enabled() then
            local mode, current = out:preferred_mode(), out:current_mode()
            if mode and (not current or mode.width ~= current.width or mode.height ~= current.height
                    or mode.refresh_rate_mhz ~= current.refresh_rate_mhz) then
                out:set_mode(mode.width, mode.height, mode.refresh_rate_mhz)
            end
            if out:scale() ~= 1 then out:set_scale(1) end
            local loc = out:loc()
            if not loc or loc.x ~= pos.x or loc.y ~= pos.y then out:set_loc(pos.x, pos.y) end
        end
        local tag = T.add(out, {"main"})[1]
        if tag then tag:set_active(true) end
    end)
    local layout = L.builtin.master_stack()
    L.manage(function(args)
        if not args.tags[1] then return {root_node={}, tree_id=0} end
        return {root_node=layout:layout(args.window_count), tree_id=1}
    end)

    local function focused(run)
        return function()
            local win = W.get_focused()
            if win then run(win) end
        end
    end

    local function directional(direction)
        return focused(function(win)
            local out = visible_output(win)
            if not out then return end
            for _, next_win in ipairs(win:in_direction(direction)) do
                if next_win.id ~= win.id and focus(next_win, out.name, false) then return end
            end
        end)
    end

    local function monitor(direction)
        return function()
            -- The focused output can be empty.
            local out = O.get_focused()
            if not out or not out:enabled() then return end
            for _, dest in ipairs(out:in_direction(direction)) do
                if dest.name ~= out.name and dest:enabled() then
                    focus_output(dest)
                    return
                end
            end
        end
    end

    local function transfer_fullscreen(win, next_win, name)
        -- Keyboard focus settles on the next compositor loop.
        for attempt = 1, 10 do
            if next_win:focused() then
                local dest = visible_output(next_win)
                if not dest or dest.name ~= name then return end
                if win:fullscreen() then win:set_fullscreen(false) end
                next_win:set_fullscreen(true)
                return
            end
            if attempt < 10 then require("cqueues").sleep(0.01) end
        end
    end

    local function cycle(step)
        return focused(function(win)
            local out = visible_output(win)
            if not out then return end
            -- Layout order survives raising a window. Focus history would toggle a pair.
            local windows, start = W.get_all()
            for i, candidate in ipairs(windows) do
                if candidate.id == win.id then start = i; break end
            end
            if not start then return end
            for distance = 1, #windows - 1 do
                local index = (start - 1 + step * distance) % #windows + 1
                local next_win = windows[index]
                if focus(next_win, out.name, false) then
                    return transfer_fullscreen(win, next_win, out.name)
                end
            end
        end)
    end

    local function move_to(name)
        return focused(function(win)
            local from, dest = visible_output(win), O.get_by_name(name)
            if not from or from.name == name or not dest or not dest:enabled() then return end
            win:move_to_output(dest)
            -- MoveToOutput has no success flag. Follow only on verified arrival.
            focus(win, name, true)
        end)
    end

    local function osd(action)
        return function()
            local home = os.getenv("HOME")
            if home then
                Proc.spawn({home .. "/" .. ".local/bin/session", "osd", action})
            end
        end
    end

    local actions = {
        BrightnessUp = osd("brightness-up"),
        BrightnessDown = osd("brightness-down"),
        VolumeUp = osd("volume-up"),
        VolumeDown = osd("volume-down"),
        Mute = osd("volume-toggle"),
        Terminal = function() Proc.spawn({"wezterm", "--config", "enable_tab_bar=false", "start", "--always-new-process"}) end,
        Launcher = function() Proc.spawn({"fuzzel"}) end,
        Overview = overview,
        Close = focused(function(win) win:close() end),
        Float = focused(function(win) win:toggle_floating() end),
        Maximize = focused(function(win)
            win:toggle_maximized()
            win:raise()
        end),
        Fullscreen = focused(function(win)
            win:toggle_fullscreen()
            win:raise()
        end),
        MonitorLeft = monitor("left"), MonitorRight = monitor("right"),
        CycleNext = cycle(1), CyclePrev = cycle(-1),
        MoveInternal = move_to("eDP-1"),
        MoveExternal = move_to("HDMI-A-1"),
        MoveGrab = W.begin_move,
        ResizeGrab = W.begin_resize,
        FocusLeft = directional("left"), FocusRight = directional("right"),
        FocusUp = directional("up"), FocusDown = directional("down"),
        EnterLayer = I.enter_bind_layer,
        ExitLayer = function() I.enter_bind_layer(nil) end,
    }

    local function bind(key, mods, layer, action, group, description, target)
        local b = {mods=mods, group=group, description=description}
        if layer ~= "default" then b.bind_layer = layer end
        if key == "btn_left" or key == "btn_right" then
            b.button = key
            b.on_press = function() actions[action](key) end
            I.mousebind(b)
            return
        end
        b.key = key
        if action == "Quit" then b.quit = true
        elseif action == "Reload" then b.reload_config = true
        elseif action == "EnterLayer" then b.on_press = function() actions.EnterLayer(target) end
        else b.on_press = assert(actions[action], action) end
        I.keybind(b)
    end
    bind("Return", {mod}, "default", "Terminal", "Apps", "Open WezTerm")
    bind("space", {mod}, "default", "Launcher", "Apps", "Launch an application")
    bind("o", {mod}, "default", "Overview", "Apps", "Pick a visible window")
    bind("q", {mod}, "default", "Close", "Window", "Close focused window")
    bind("v", {mod}, "default", "Float", "Window", "Toggle floating")
    bind("f", {mod}, "default", "Maximize", "Window", "Toggle maximized")
    bind("f", {mod, "shift"}, "default", "Fullscreen", "Window", "Toggle fullscreen")
    bind("Left", {mod}, "default", "FocusLeft", "Focus", "Focus Left")
    bind("Right", {mod}, "default", "FocusRight", "Focus", "Focus Right")
    bind("Up", {mod}, "default", "FocusUp", "Focus", "Focus Up")
    bind("Down", {mod}, "default", "FocusDown", "Focus", "Focus Down")
    bind("Tab", {mod}, "default", "CycleNext", "Focus", "Fullscreen next window on monitor")
    bind("Tab", {mod, "shift"}, "default", "CyclePrev", "Focus", "Fullscreen previous window on monitor")
    bind("h", {mod}, "default", "MonitorLeft", "Output", "Focus monitor to the left")
    bind("l", {mod}, "default", "MonitorRight", "Output", "Focus monitor to the right")
    bind("h", {mod, "shift"}, "default", "MoveInternal", "Output", "Move and follow to internal display")
    bind("l", {mod, "shift"}, "default", "MoveExternal", "Output", "Move and follow to external display")
    bind("btn_left", {mod}, "default", "MoveGrab", "Window", "Drag window")
    bind("btn_right", {mod}, "default", "ResizeGrab", "Window", "Resize window")
    bind("XF86MonBrightnessUp", {}, "default", "BrightnessUp", "Hardware", "Increase brightness")
    bind("XF86MonBrightnessDown", {}, "default", "BrightnessDown", "Hardware", "Decrease brightness")
    bind("XF86AudioRaiseVolume", {}, "default", "VolumeUp", "Hardware", "Increase volume")
    bind("XF86AudioLowerVolume", {}, "default", "VolumeDown", "Hardware", "Decrease volume")
    bind("XF86AudioMute", {}, "default", "Mute", "Hardware", "Toggle mute")
    bind("r", {mod, "ctrl"}, "default", "Reload", "Session", "Reload configuration")
    bind("e", {mod, "shift"}, "default", "Quit", "Session", "Quit Pinnacle")
end)
