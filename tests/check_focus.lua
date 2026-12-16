-- Exercise the generated callbacks without a compositor or a notification bus.
local function check(backend, primary)
    local binds, focused, raised, followed, current, moved, candidates = {}
    local function output(name)
        return {
            name=name, on=true,
            enabled=function(self) return self.on end,
            focus=function(self) followed=self end,
        }
    end
    local a, b = output("eDP-1"), output("HDMI-A-1")
    local function window(id, out)
        return {
            id=id, out=out, active=true, mapped=true,
            loc=function(self) if self.mapped then return {x=0, y=0} end end,
            output=function(self) return self.out end,
            is_on_active_tag=function(self) return self.active end,
            in_direction=function(_, dir) assert(dir=="left"); return candidates end,
            raise=function(self) raised=self end,
            set_focused=function(self, yes) assert(yes); focused=self end,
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
        binds[bind.key or bind.button]=bind
    end
    local reset, index, poll
    package.loaded["pinnacle"]={backend=function() return backend end, setup=function(run) run() end}
    package.loaded["pinnacle.input"]={
        keybind=register, mousebind=register,
        enter_bind_layer=function(layer) assert(layer==nil); reset=true end,
    }
    package.loaded["pinnacle.window"]={
        get_focused=function() return current end,
        get_all=function() return candidates end,
    }
    package.loaded["pinnacle.output"]={
        for_each_output=function(cb) cb(a); cb(b) end,
        get_by_name=function(name) if name==b.name then return b end end,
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
    package.loaded["cqueues"]={poll=function() if poll then poll() end end, cancel=function() end}
    dofile("generated/desktop.lua")
    assert(reset and a.active and b.active and binds.o.mods[1]==primary)
    assert(binds.e.quit and binds.r.reload_config)
    local left, move, pick = binds.Left.on_press, binds.l.on_press, binds.o.on_press
    left()
    assert(not focused)
    current=first
    left()
    assert(focused==last and raised==last and not followed)
    focused, raised, b.on = nil, nil, false
    move()
    assert(not moved and not followed)
    b.on, first.fail = true, true
    move()
    assert(moved==b and not followed and not raised and not focused)
    first.fail=false
    move()
    assert(followed==b and raised==first and focused==first)
    first.out, followed, raised, focused = a, nil, nil, nil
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
