package architecture

import (
	"encoding/json"
	"list"
)

// The caller supplies the authenticated unique owner of org.host.Desktop.
// This projection neither opens a bus nor resolves or starts a service.
artifacts: "desktop.py": {
	let bus = architecture.projections.bus
	let ticket = architecture.projections.types.ticket
	let phases = list.SortStrings([for phase, _ in architecture.control.transitions {phase}])
	let layers = list.SortStrings([for layer, _ in architecture.pinnacle.preview.layers {layer}])
	let methods = {for name in list.SortStrings([for k, _ in bus.methods {k}]) {
		let m = bus.methods[name]
		(name): [m.in, m.out]
	}}
	let mapping = {for row in architecture.projections.focus {(row.id): [row.direction, row.native]}}
	"""
		from typing import Annotated, Literal, Self

		from dbus_fast import DBusError, Message, MessageFlag, MessageType
		from dbus_fast.aio import MessageBus
		from pydantic import BaseModel, ConfigDict, Field

		INTERFACE = "\(bus.interface)"
		PATH = "\(bus.path)"
		METHODS = \(json.Marshal(methods))
		FOCUS = \(json.Marshal(mapping))
		ActionId = Literal\(json.Marshal(bus.allow))
		Phase = Literal\(json.Marshal(phases))
		Layer = Literal\(json.Marshal(layers))
		Outcome = Literal\(json.Marshal(architecture.control.outcomes))
		U64 = Annotated[int, Field(ge=\(ticket.min), le=\(ticket.max))]
		Text = Annotated[str, Field(pattern=r"\\S")]


		class Model(BaseModel):
		    model_config = ConfigDict(strict=True, extra="forbid", frozen=True, revalidate_instances="always")

		    @classmethod
		    def decode(cls, fields: list | tuple) -> Self:
		        if not isinstance(fields, (list, tuple)):
		            raise TypeError("Expected a sequence of D-Bus fields")
		        return cls.model_validate(dict(zip(cls.model_fields, fields, strict=True)))


		class Status(Model):
		    epoch: U64
		    phase: Phase
		    requested_layer: Layer
		    confirmed_layer: Layer
		    observation_fresh: bool


		class Binding(Model):
		    id: Text
		    layer: Layer
		    group: Text
		    description: Text


		class DispatchRequest(Model):
		    action_id: ActionId


		class Receipt(Model):
		    ticket: U64


		class Completion(Model):
		    ticket: U64
		    action_id: ActionId
		    outcome: Outcome


		class Client:
		    def __init__(self, bus: MessageBus, owner: str) -> None:
		        if not owner.startswith(":"):
		            raise ValueError("Expected the unique name of the desktop service")
		        self._bus = bus
		        self._owner = owner
		        # Retire tickets for this owner even after completion. An old
		        # signal carries no epoch to distinguish a reused ticket.
		        self._tickets: dict[int, ActionId | None] = {}

		    async def _call(self, member: str, *args: str) -> list:
		        signature, expected = METHODS[member]
		        request = Message(destination=self._owner, path=PATH, interface=INTERFACE,
		                          flags=MessageFlag.NO_AUTOSTART, member=member,
		                          signature=signature, body=list(args))
		        reply = await self._bus.call(request)
		        if (not reply or reply.sender != self._owner or not request.serial
		                or reply.reply_serial != request.serial):
		            raise ValueError("Uncorrelated reply")
		        if reply.message_type == MessageType.ERROR:
		            raise DBusError(reply.error_name, reply.body[0] if reply.body else "", reply)
		        if reply.message_type != MessageType.METHOD_RETURN or reply.signature != expected:
		            raise ValueError("Unexpected reply type or signature")
		        return reply.body

		    async def get_status(self) -> Status:
		        return Status.decode(await self._call("GetStatus"))

		    async def list_bindings(self) -> list[Binding]:
		        rows, = await self._call("ListBindings")
		        return [Binding.decode(row) for row in rows]

		    async def dispatch_action(self, request: DispatchRequest) -> Receipt:
		        action = DispatchRequest.model_validate(request).action_id
		        receipt = Receipt.decode(await self._call("DispatchAction", action))
		        if receipt.ticket in self._tickets:
		            self._tickets[receipt.ticket] = None
		            raise ValueError("Ambiguous ticket")
		        self._tickets[receipt.ticket] = action
		        return receipt

		    def completion(self, signal: Message) -> Completion:
		        if (signal.message_type != MessageType.SIGNAL or signal.sender != self._owner
		                or signal.path != PATH or signal.interface != INTERFACE
		                or signal.member != "ActionCompleted"
		                or signal.signature != "\(bus.signals.ActionCompleted.signature)"):
		            raise ValueError("Unexpected completion signal")
		        event = Completion.decode(signal.body)
		        if self._tickets.get(event.ticket) != event.action_id:
		            raise ValueError("Unknown ticket or mismatched action")
		        self._tickets[event.ticket] = None
		        return event

		"""
}
