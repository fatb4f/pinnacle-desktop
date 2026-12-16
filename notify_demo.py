"""Opt-in silent sink. No content storage. Default bus name is private."""
import argparse
import asyncio
import os
import signal
import socket
from dbus_fast import DBusError
from dbus_fast.aio import MessageBus
from dbus_fast.constants import NameFlag, RequestNameReply
from dbus_fast.service import ServiceInterface, dbus_method, dbus_signal

from generated.bus import NAME, PATH
DEMO = "org.example.DesktopNotifyDemo"
SD = "org.freedesktop.systemd1"


def notify(state):
    address = os.getenv("NOTIFY_SOCKET")
    if not address:
        return
    if address.startswith("@"):
        address = "\0" + address[1:]
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
        sock.setblocking(False)
        sock.sendto(state.encode(), address)


async def unit_state(bus, unit):
    async def interface(path, name):
        info = await bus.introspect(SD, path)
        return bus.get_proxy_object(SD, path, info).get_interface(SD + "." + name)
    async with asyncio.timeout(4):
        manager = await interface("/org/freedesktop/systemd1", "Manager")
        target = await interface(await manager.call_get_unit(unit), "Unit")
        return await target.get_active_state()


class Sink(ServiceInterface):
    def __init__(self, emit):
        super().__init__(NAME)
        self.emit = emit
        self.active = {}
        self.counter = 0

    @dbus_method()
    def GetServerInformation(self) -> "ssss":
        return ["desktop-notify-demo", "local", "0.1", "1.2"]

    @dbus_method()
    def GetCapabilities(self) -> "as":
        return []

    @dbus_method()
    def Notify(self, app_name: "s", replaces_id: "u", app_icon: "s", summary: "s",
               body: "s", actions: "as", hints: "a{sv}", expire_timeout: "i") -> "u":
        loop = asyncio.get_running_loop()
        if replaces_id not in self.active and len(self.active) >= 1024:
            raise DBusError("org.freedesktop.DBus.Error.LimitsExceeded", "Active limit")
        nid = replaces_id
        if not nid:
            while True:
                self.counter = self.counter % 0xffffffff + 1
                if self.counter not in self.active:
                    nid = self.counter
                    break
        old = self.active.pop(nid, None)
        if old:
            old.cancel()
        urgency = getattr(hints.get("urgency"), "value", 1)
        if type(urgency) is not int or urgency not in (0, 1, 2):
            urgency = 1
        ms = (0 if urgency == 2 else 8000) if expire_timeout < 0 else expire_timeout
        self.active[nid] = loop.call_later(ms / 1000, self.close, nid, 1) if ms else None
        self.emit("replaced" if replaces_id else "received", nid, urgency)
        return nid

    def close(self, nid, reason):
        if nid not in self.active:
            raise DBusError("org.freedesktop.DBus.Error.InvalidArgs", "Unknown ID")
        timer = self.active.pop(nid)
        if timer:
            timer.cancel()
        self.NotificationClosed(nid, reason)
        self.emit("closed", nid, reason)

    @dbus_method()
    def CloseNotification(self, nid: "u"):
        self.close(nid, 3)

    @dbus_signal()
    def NotificationClosed(self, nid, reason) -> "uu":
        return [nid, reason]


async def run(args):
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    bus = await MessageBus().connect()
    engine = None
    tasks = []
    try:
        state = await unit_state(bus, args.unit)
        if args.native:
            from desktop_native import TelemetryEngine
            engine = await asyncio.to_thread(TelemetryEngine)
        def emit(kind, nid, value):
            if engine:
                try:
                    engine.record_event(kind, nid, value)
                except Exception:
                    print("OTel emission failed", flush=True)
            else:
                print(kind, nid, value, flush=True)
        bus.export(PATH, Sink(emit))
        name = NAME if args.claim else DEMO
        if await bus.request_name(name, NameFlag.DO_NOT_QUEUE) != RequestNameReply.PRIMARY_OWNER:
            raise RuntimeError("Name unavailable. Existing owner left in place.")
        tasks = [asyncio.create_task(stop.wait()), asyncio.create_task(bus.wait_for_disconnect())]
        period = int(os.getenv("WATCHDOG_USEC", "0")) / 2_000_000
        if int(os.getenv("WATCHDOG_PID", str(os.getpid()))) != os.getpid():
            period = 0
        notify(f"READY=1\nSTATUS={name} ready, {args.unit} {state}")
        while True:
            done, _ = await asyncio.wait(tasks, timeout=period or None,
                                         return_when=asyncio.FIRST_COMPLETED)
            if tasks[1] in done:
                tasks[1].result()
                raise ConnectionError("Session bus disconnected")
            if done:
                break
            notify("WATCHDOG=1")
    finally:
        bus.disconnect()
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if engine:
            await asyncio.to_thread(engine.shutdown)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--claim", action="store_true", help="Take the real name only if free")
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--unit", default="default.target")
    asyncio.run(run(parser.parse_args()))
