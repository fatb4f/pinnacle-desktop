-- Exercise the generated callbacks without a compositor or a notification bus.
local function check(backend, primary)
    local binds, focused, raised, followed, current, moved, candidates = {}
    local monitor, connected, rule, on_sleep
    local function output(name)
        return {
            name=name, on=true, neighbors={},
            enabled=function(self) return self.on end,
            preferred_mode=function(self) return self.preferred end,
            current_mode=function(self) return self.mode end,
            set_mode=function(self, w, h, rate)
                self.mode={width=w, height=h, refresh_rate_mhz=rate}
            end,
            scale=function(self) return self.factor end,
            loc=function(self) return {x=self.x, y=self.y} end,
            set_scale=function(self, scale) self.factor=scale end,
            set_loc=function(self, x, y) self.x, self.y=x, y end,
            in_direction=function(self, dir) return self.neighbors[dir] or {} end,
            focus=function(self) followed=self end,
        }
    end
    local a, b = output("eDP-1"), output("HDMI-A-1")
    a.neighbors.right, b.neighbors.left = {b}, {a}
    b.preferred={width=1920, height=1080, refresh_rate_mhz=59940}
    local function window(id, out)
        return {
            id=id, out=out, active=true, mapped=true,
            loc=function(self) if self.mapped then return {x=0, y=0} end end,
            output=function(self) return self.out end,
            is_on_active_tag=function(self) return self.active end,
            in_direction=function(_, dir) assert(dir=="left"); return candidates end,
            raise=function(self) raised=self end,
            set_focused=function(self, yes)
                assert(yes)
                if self.slow then on_sleep=function() focused=self end
                elseif not self.refuse then focused=self end
            end,
            focused=function(self) return focused==self end,
            fullscreen=function(self) return self.full end,
            set_fullscreen=function(self, yes) self.full=yes end,
            move_to_output=function(self, dest)
                moved=dest
                if not self.fail then self.out=dest end
            end,
            title=function() return "duplicate\nname" end,
        }
    end
    local first, other, hidden, stale, last = window(1,a), window(2,b), window(3,a), window(4,a), window(5,a)
    hidden.active, stale.mapped = false, false
    candidates={first,other,hidden,stale,last}
    local function register(bind)
        assert(bind.group and bind.description and bind.bind_layer==nil)
        local key=table.concat(bind.mods, "+") .. "+" .. (bind.key or bind.button)
        assert(not binds[key], key)
        binds[key]=bind
    end
    local reset, index, poll
    package.loaded["pinnacle"]={backend=function() return backend end, setup=function(run) run() end}
    package.loaded["pinnacle.input"]={
        keybind=register, mousebind=register,
        enter_bind_layer=function(layer) assert(layer==nil); reset=true end,
    }
    package.loaded["pinnacle.window"]={
        add_window_rule=function(cb) rule=cb end,
        get_focused=function() return current end,
        get_all=function() return candidates end,
    }
    package.loaded["pinnacle.output"]={
        for_each_output=function(cb) connected=cb; cb(b); cb(a) end,
        get_focused=function() return monitor end,
        get_by_name=function(name)
            if name==a.name then return a end
            if name==b.name and not b.absent then return b end
        end,
    }
    package.loaded["pinnacle.tag"]={add=function(out, names)
        assert(#names==1)
        return {{set_active=function(_, active) out.active=active end}}
    end}
    package.loaded["pinnacle.layout"]={builtin={master_stack=function() return {} end}, manage=function() end}
    package.loaded["pinnacle.process"]={spawn=function() error("unexpected launch") end}
    package.loaded["posix"]={
        popen_pipeline=function(stages)
            local argv=table.concat(stages[2], " ")
            assert(argv:find("--cache=/dev/null",1,true) and not argv:find("duplicate"))
            return {fd=42}
        end,
        read=function() return index end,
        pclose=function() return "exited",0 end,
    }
    package.loaded["cqueues"]={
        poll=function() if poll then poll() end end, cancel=function() end,
        sleep=function(delay)
            assert(delay>0 and delay<=0.02)
            if on_sleep then on_sleep(); on_sleep=nil end
        end,
    }
    dofile("generated/desktop.lua")
    local function bind(chord) return assert(binds[primary.."+"..chord], chord) end
    assert(reset and a.active and b.active)
    for _, id in ipairs({"org.wezfurlong.wezterm", "org.wezfurlong.wezterm.other", ""}) do
        local maximized=false
        rule({app_id=function() return id end, set_maximized=function(_, yes) maximized=yes end})
        assert(maximized==(id=="org.wezfurlong.wezterm"))
    end
    assert(bind("shift+e").quit and bind("ctrl+r").reload_config)
    assert(a.factor==1 and a.x==0 and a.y==0 and not a.mode)
    assert(b.factor==1 and b.x==1920 and b.y==0)
    assert(b.mode.width==1920 and b.mode.height==1080 and b.mode.refresh_rate_mhz==59940)
    local function unexpected() error("already configured monitor changed") end
    b.set_mode, b.set_loc, b.set_scale=unexpected, unexpected, unexpected
    connected(b)
    local extra=output("DP-2")
    connected(extra)
    assert(extra.active and not extra.factor and not extra.x)
    local hdmi=output("HDMI-A-1")
    connected(hdmi)
    assert(hdmi.active and hdmi.factor==1 and hdmi.x==1920)

    local left, move, pick = bind("Left").on_press, bind("shift+l").on_press, bind("o").on_press
    local previous, next_window = bind("shift+Tab").on_press, bind("Tab").on_press
    local west, east = bind("h").on_press, bind("l").on_press
    east()
    next_window()
    move()
    assert(not followed and not focused and not moved)
    monitor=a
    west()
    b.on=false
    east()
    assert(not followed)
    b.on=true
    east()
    assert(followed==b and not focused and not moved)
    monitor=b
    west()
    assert(followed==a and not focused and not moved)
    monitor, followed=a, nil
    left()
    assert(not focused)
    current=first
    left()
    assert(focused==last and raised==last and not followed)
    focused, raised, b.absent = nil, nil, true
    move()
    assert(not moved and not followed)
    b.absent, b.on = false, false
    move()
    assert(not moved and not followed)
    b.on, first.fail = true, true
    move()
    assert(moved==b and not followed and not raised and not focused)
    first.fail=false
    move()
    assert(followed==b and raised==first and focused==first)
    followed, moved=nil, nil
    move()
    assert(not moved and not followed)
    bind("shift+h").on_press()
    assert(moved==a and followed==a and first.out==a and raised==first and focused==first)
    followed, raised, focused = nil, nil, nil

    -- Use three eligible windows so forward and backward cannot both toggle a pair.
    local third=window(6,a)
    table.insert(candidates, third)
    next_window()
    assert(focused==last and raised==last and last.full and not followed)
    current, third.slow=last, true
    next_window()
    assert(focused==third and third.full and not last.full)
    current, third.slow=third, false
    next_window()
    assert(focused==first and first.full and not third.full)
    current=first
    previous()
    assert(focused==third and third.full and not first.full and not followed)
    current, focused, raised, first.refuse=third, nil, nil, true
    next_window()
    assert(third.full and not first.full and not focused)
    first.refuse, first.active, last.active, raised=false, false, false, nil
    previous()
    assert(third.full and not raised and not focused and not followed)
    first.active, last.active=true, true
    -- A picker index refers to the original row even if titles are identical.
    index="1\n"
    poll=function() other.mapped=false end
    pick()
    assert(not followed and not focused)
    other.mapped=true
    poll=function() other.out=a end
    pick()
    assert(not followed and not focused)
    other.out, poll = b, nil
    pick()
    assert(followed==b and raised==other and focused==other)
end

check("tty", "super")
check("window", "alt")
print("Generated Lua focus guards passed on both backends")
