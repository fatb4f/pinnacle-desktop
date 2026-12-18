"""Conformance of the projected client using in-memory D-Bus frames only."""

import asyncio
import json
import unittest
from io import BytesIO
from pathlib import Path

import desktop as api
from dbus_fast import DBusError, Message, MessageFlag, MessageType
from dbus_fast._private.marshaller import Marshaller
from dbus_fast._private.unmarshaller import Unmarshaller
from dbus_fast.introspection import Node

ROOT = Path(__file__).parent
REFERENCE = json.loads((ROOT / "reference.json").read_text())
BINDINGS = json.loads((ROOT / "bindings.json").read_text())
PATH = "/org/host/Desktop"
INTERFACE = "org.host.Desktop"
OWNER = ":1.42"
MAX = 2**64 - 1
STATUS = [MAX, "ready", "navigate", "default", True]
METHODS = {"GetStatus": ["", "tsssb"], "ListBindings": ["", "a(ssss)"], "DispatchAction": ["s", "t"]}


def frame(message, sender=None):
    # dbus-fast encodes outgoing messages. The bus assigns the sender.
    received = Unmarshaller(stream=BytesIO(message._marshall(False))).unmarshall()
    received.sender = sender
    return received


class Bus:
    serial = 0
    sender = OWNER
    before_resume = None

    async def call(self, request):
        self.serial += 1
        request.serial = self.serial
        self.request = frame(request)
        response = self.reply(self.request)
        response.serial = self.serial
        reply = frame(response, self.sender)
        if self.before_resume:
            await self.before_resume(reply)
        return reply


def signal(ticket, action, outcome, sender=OWNER, signature="tss"):
    message = Message.new_signal(PATH, INTERFACE, "ActionCompleted", signature, [ticket, action, outcome])
    message.serial = 1
    return frame(message, sender)


class Conformance(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.bus = Bus()
        self.client = api.Client(self.bus, OWNER)

    def check_call(self, member, *args):
        msg = self.bus.request
        self.assertEqual(msg.message_type, MessageType.METHOD_CALL)
        self.assertEqual((msg.destination, msg.path, msg.interface), (OWNER, PATH, INTERFACE))
        self.assertEqual((msg.member, msg.signature, msg.body), (member, METHODS[member][0], list(args)))
        self.assertTrue(msg.flags & MessageFlag.NO_AUTOSTART)

    def test_projection(self):
        node = Node.parse((ROOT / "org.host.Desktop.xml").read_text())
        interface, = node.interfaces
        self.assertEqual((node.name, interface.name), (PATH, INTERFACE))
        methods = {m.name: [m.in_signature, m.out_signature] for m in interface.methods}
        self.assertEqual(methods, METHODS)
        self.assertEqual(api.METHODS, METHODS)
        by_name = {m.name: m for m in interface.methods}
        dispatch = by_name["DispatchAction"]
        self.assertEqual([arg.name for arg in by_name["GetStatus"].out_args], list(api.Status.model_fields))
        self.assertEqual([arg.name for arg in dispatch.in_args], list(api.DispatchRequest.model_fields))
        self.assertEqual([arg.name for arg in dispatch.out_args], list(api.Receipt.model_fields))
        completed, = interface.signals
        self.assertEqual((completed.name, completed.signature), ("ActionCompleted", "tss"))
        self.assertEqual([arg.name for arg in completed.args], list(api.Completion.model_fields))
        expected = {r["id"]: [r["direction"], r["native"]] for r in REFERENCE["mapping"]}
        self.assertEqual(api.FOCUS, expected)
        self.assertEqual(set(expected), {name for name, result in REFERENCE["cases"].items() if result == "enqueue"})

    async def test_observation(self):
        self.bus.reply = lambda msg: Message.new_method_return(msg, "tsssb", STATUS)
        status = await self.client.get_status()
        self.check_call("GetStatus")
        self.assertEqual((status.epoch, status.phase, status.requested_layer, status.confirmed_layer,
                          status.observation_fresh), tuple(STATUS))
        self.bus.reply = lambda msg: Message.new_method_return(msg, "a(ssss)", [BINDINGS])
        rows = await self.client.list_bindings()
        self.check_call("ListBindings")
        self.assertEqual([[b.id, b.layer, b.group, b.description] for b in rows], BINDINGS)
        self.assertEqual(len(rows), 29)
        self.bus.reply = lambda msg: Message.new_method_return(msg, "tsssb", [MAX, "healthy", *STATUS[2:]])
        with self.assertRaises(ValueError):
            await self.client.get_status()

    async def test_dispatch(self):
        for ticket, action in enumerate(api.FOCUS, 1):
            self.bus.reply = lambda msg, ticket=ticket: Message.new_method_return(msg, "t", [ticket])
            receipt = await self.client.dispatch_action(api.DispatchRequest(action_id=action))
            self.check_call("DispatchAction", action)
            self.assertEqual(receipt.ticket, ticket)
        for ticket, action in reversed(list(enumerate(api.FOCUS, 1))):
            outcome = ["applied", "noop", "denied", "failed"][ticket - 1]
            event = signal(ticket, action, outcome)
            self.assertEqual((await self.client.completion(event)).outcome, outcome)
            with self.assertRaises(ValueError):
                await self.client.completion(event)

    async def test_before_receipt(self):
        request = api.DispatchRequest(action_id="focus_left")
        self.bus.reply = lambda msg: Message.new_method_return(msg, "t", [msg.serial * 10])
        await self.client.dispatch_action(request)
        early = signal(20, "focus_left", "applied")

        async def deliver(reply):
            # Another dispatch has the same action. Only its own ticket can
            # resolve this signal, even when unrelated traffic arrives first.
            self.unknown = self.client.completion(signal(21, "focus_left", "failed"))
            for invalid in [signal(20, "focus_up", "applied"),
                            signal(20, "focus_left", "applied", sender=":1.8")]:
                with self.assertRaises(ValueError):
                    self.client.completion(invalid)
            self.result = self.client.completion(early)
            self.assertFalse(self.result.done())
            self.assertFalse(self.unknown.done())
            with self.assertRaises(ValueError):
                self.client.completion(early)
            older = self.client.completion(signal(10, "focus_left", "denied"))
            self.assertEqual(older.result().outcome, "denied")

        self.bus.before_resume = deliver
        receipt = await self.client.dispatch_action(request)
        self.assertTrue(self.result.done())
        event = await self.result
        self.assertEqual((event.ticket, event.action_id, event.outcome),
                         (receipt.ticket, request.action_id, "applied"))
        with self.assertRaises(ValueError):
            await self.unknown
        with self.assertRaises(ValueError):
            await self.client.completion(early)

    async def test_cancelled_dispatch(self):
        request = api.DispatchRequest(action_id="focus_down")
        self.bus.reply = lambda msg: Message.new_method_return(msg, "t", [msg.serial])

        async def pause(reply):
            self.result = self.client.completion(signal(1, "focus_down", "failed"))
            await asyncio.Future()

        self.bus.before_resume = pause
        first = asyncio.create_task(self.client.dispatch_action(request))
        await asyncio.sleep(0)
        self.assertFalse(first.done())
        self.bus.before_resume = None
        second = asyncio.create_task(self.client.dispatch_action(request))
        await asyncio.sleep(0)
        self.assertEqual(self.bus.serial, 1)
        first.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await first
        self.assertTrue(self.result.done())
        with self.assertRaises(ValueError):
            await self.result
        self.assertEqual((await second).ticket, 2)
        with self.assertRaises(ValueError):
            await self.client.completion(signal(1, "focus_down", "failed"))
        self.assertEqual((await self.client.completion(signal(2, "focus_down", "noop"))).ticket, 2)

    async def test_bounded_retention(self):
        request = api.DispatchRequest(action_id="focus_right")
        self.bus.reply = lambda msg: Message.new_method_return(msg, "t", [msg.serial])

        async def deliver(reply):
            self.result = self.client.completion(signal(reply.body[0], "focus_right", "applied"))

        for ticket in range(1, 10_001):
            self.bus.before_resume = deliver if ticket % 2 else None
            await self.client.dispatch_action(request)
            if not self.bus.before_resume:
                self.result = self.client.completion(signal(ticket, "focus_right", "applied"))
            self.assertEqual((await self.result).ticket, ticket)
            if ticket % 100 == 0:
                await asyncio.sleep(0)
        self.assertEqual(self.client._last_ticket, 10_000)
        self.assertFalse(self.client._early)
        self.assertFalse(self.client._pending)
        self.bus.reply = lambda msg: Message.new_method_return(msg, "t", [1])
        with self.assertRaises(ValueError):
            await self.client.dispatch_action(request)
        with self.assertRaises(ValueError):
            await self.client.completion(signal(1, "focus_right", "applied"))

    async def test_foreign_signal_fills_buffer(self):
        client = api.Client(self.bus, OWNER, max_pending=1)
        request = api.DispatchRequest(action_id="focus_up")
        self.bus.reply = lambda msg: Message.new_method_return(msg, "t", [msg.serial + 1])

        async def deliver(reply):
            self.foreign = client.completion(signal(1, "focus_up", "noop"))
            with self.assertRaises(ValueError):
                client.completion(signal(2, "focus_up", "applied"))

        self.bus.before_resume = deliver
        with self.assertRaises(api.CompletionOverflow) as error:
            await client.dispatch_action(request)
        with self.assertRaises(ValueError):
            await self.foreign
        self.assertEqual(error.exception.receipt.ticket, 2)
        self.assertFalse(client._pending)
        self.assertFalse(client._early)
        with self.assertRaises(ValueError):
            client.completion(signal(2, "focus_up", "applied"))
        self.bus.before_resume = None
        self.assertEqual((await client.dispatch_action(request)).ticket, 3)
        self.assertEqual((await client.completion(signal(3, "focus_up", "noop"))).ticket, 3)

    async def test_limits(self):
        client = api.Client(self.bus, OWNER, max_pending=1)
        request = api.DispatchRequest(action_id="focus_up")
        self.bus.reply = lambda msg: Message.new_method_return(msg, "t", [1])
        await client.dispatch_action(request)
        with self.assertRaises(ValueError):
            await client.dispatch_action(request)
        self.assertEqual(self.bus.serial, 1)
        await client.completion(signal(1, "focus_up", "noop"))

        async def deliver(reply):
            self.result = client.completion(signal(MAX, "focus_up", "failed"))
            with self.assertRaises(ValueError):
                client.completion(signal(MAX - 1, "focus_up", "failed"))

        self.bus.before_resume = deliver
        self.bus.reply = lambda msg: Message.new_method_return(msg, "t", [MAX])
        await client.dispatch_action(request)
        self.assertEqual((await self.result).ticket, MAX)
        with self.assertRaises(ValueError):
            await client.dispatch_action(request)
        self.assertEqual(self.bus.serial, 2)

    async def test_rejections(self):
        self.assertEqual(api.Status.decode([0, *STATUS[1:]]).epoch, 0)
        for invalid in [0, -1, 2**64, True, 1.5, "7"]:
            with self.assertRaises(ValueError):
                api.Receipt(ticket=invalid)
            with self.assertRaises(ValueError):
                api.Completion(ticket=invalid, action_id="focus_left", outcome="applied")
        for bad in [{"action_id": "quit"}, {"action_id": "output_down"},
                    {"action_id": "focus_left", "authorized": True}] + list(REFERENCE["requests"].values()):
            with self.assertRaises(ValueError):
                await self.client.dispatch_action(bad)
        self.assertEqual(self.bus.serial, 0)
        request = api.DispatchRequest(action_id="focus_left")
        self.bus.reply = lambda msg: Message.new_error(msg, INTERFACE + ".Busy", "busy")
        with self.assertRaises(DBusError):
            await self.client.dispatch_action(request)
        self.bus.reply = lambda msg: Message.new_method_return(msg, "u", [1])
        with self.assertRaises(ValueError):
            await self.client.dispatch_action(request)
        self.bus.reply = lambda msg: Message(message_type=MessageType.METHOD_RETURN,
                                             reply_serial=msg.serial + 1, signature="t", body=[1])
        with self.assertRaises(ValueError):
            await self.client.dispatch_action(request)
        self.bus.sender = ":1.43"
        self.bus.reply = lambda msg: Message.new_method_return(msg, "t", [1])

        async def deliver(reply):
            self.result = self.client.completion(signal(1, "focus_left", "applied"))

        self.bus.before_resume = deliver
        with self.assertRaises(ValueError):
            await self.client.dispatch_action(request)
        self.assertTrue(self.result.done())
        with self.assertRaises(ValueError):
            await self.result
        with self.assertRaises(ValueError):
            await self.client.completion(signal(1, "focus_left", "applied"))

    async def test_ambiguous_ticket(self):
        self.bus.reply = lambda msg: Message.new_method_return(msg, "t", [1])
        await self.client.dispatch_action(api.DispatchRequest(action_id="focus_left"))
        with self.assertRaises(ValueError):
            await self.client.dispatch_action(api.DispatchRequest(action_id="focus_down"))
        for action in ("focus_left", "focus_down"):
            with self.assertRaises(ValueError):
                await self.client.dispatch_action(api.DispatchRequest(action_id=action))
            with self.assertRaises(ValueError):
                await self.client.completion(signal(1, action, "applied"))

    async def test_reuse_after_completion(self):
        self.bus.reply = lambda msg: Message.new_method_return(msg, "t", [42])
        request = api.DispatchRequest(action_id="focus_left")
        await self.client.dispatch_action(request)
        old = signal(42, request.action_id, "applied")
        await self.client.completion(old)
        with self.assertRaises(ValueError):
            await self.client.dispatch_action(request)
        with self.assertRaises(ValueError):
            await self.client.completion(old)
        self.bus.reply = lambda msg: Message.new_method_return(msg, "t", [41])
        with self.assertRaises(ValueError):
            await self.client.dispatch_action(request)

    async def test_correlation(self):
        self.bus.reply = lambda msg: Message.new_method_return(msg, "t", [MAX])
        await self.client.dispatch_action(api.DispatchRequest(action_id="focus_up"))
        for bad in [signal(1, "focus_up", "applied"), signal(MAX, "focus_right", "applied"),
                    signal(MAX, "focus_up", "queued"), signal(MAX, "focus_up", "applied", sender=":1.8"),
                    signal(str(MAX), "focus_up", "applied", signature="sss")]:
            with self.assertRaises(ValueError):
                await self.client.completion(bad)
        event = await self.client.completion(signal(MAX, "focus_up", "uncertain"))
        self.assertEqual((event.ticket, event.action_id, event.outcome), (MAX, "focus_up", "uncertain"))


if __name__ == "__main__":
    if not unittest.main(exit=False).result.wasSuccessful():
        raise SystemExit(1)

    # The Rust verifier compares zvariant bytes with these dbus-fast bodies.
    examples = {
        "dispatch": ("s", ["focus_left"]),
        "ticket": ("t", [MAX]),
        "status": ("tsssb", STATUS),
        "bindings": ("a(ssss)", [BINDINGS]),
        "completed": ("tss", [MAX, "focus_left", "applied"]),
    }
    bodies = {name: list(Marshaller(*args).marshall()) for name, args in examples.items()}
    (ROOT / "wire.json").write_text(json.dumps(bodies))
