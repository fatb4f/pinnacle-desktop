package architecture

import (
	"encoding/json"
	"list"
)

// The caller supplies the authenticated unique owner of org.host.Desktop.
// This projection neither opens a bus nor resolves or starts a service.
artifacts: "desktop.py": {
	let bus = architecture.projections.bus
	let tickets = architecture.control.tickets
	let phases = list.SortStrings([for phase, _ in architecture.control.transitions {phase}])
	let layers = list.SortStrings([for layer, _ in architecture.pinnacle.preview.layers {layer}])
	let methods = {for name in list.SortStrings([for k, _ in bus.methods {k}]) {
		let m = bus.methods[name]
		(name): [m.in, m.out]
	}}
	let mapping = {for row in architecture.projections.focus {(row.id): [row.direction, row.native]}}
	"""
		import asyncio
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
		MAX_TICKET = \(tickets.last)
		U64 = Annotated[int, Field(ge=0, le=2**64 - 1)]
		Ticket = Annotated[int, Field(ge=\(tickets.first), le=MAX_TICKET)]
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
		    ticket: Ticket


		class CompletionOverflow(RuntimeError):
		    def __init__(self, receipt: Receipt) -> None:
		        super().__init__("Dispatch accepted but completion uncertain after overflow. Do not retry.")
		        self.receipt = receipt


		class Completion(Model):
		    ticket: Ticket
		    action_id: ActionId
		    outcome: Outcome


		class Client:
		    def __init__(self, bus: MessageBus, owner: str, *, max_pending: int = 256) -> None:
		        if not owner.startswith(":"):
		            raise ValueError("Expected the unique name of the desktop service")
		        if type(max_pending) is not int or max_pending < 1:
		            raise ValueError("Expected a positive pending limit")
		        self._bus = bus
		        self._owner = owner
		        self._limit = max_pending
		        self._dispatch = asyncio.Lock()
		        self._last_ticket = 0
		        self._pending: dict[int, ActionId] = {}
		        self._dispatching: ActionId | None = None
		        self._early: dict[int, tuple[Completion, asyncio.Future[Completion]]] = {}
		        self._overflow = False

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
		        # Serialize receipt waits so increasing tickets retire all older
		        # IDs except those still pending. Completions can arrive in any order.
		        async with self._dispatch:
		            if self._last_ticket == MAX_TICKET:
		                raise ValueError("Owner exhausted its ticket space")
		            if len(self._pending) >= self._limit:
		                raise ValueError("Too many pending dispatches")
		            self._dispatching = action
		            try:
		                receipt = Receipt.decode(await self._call("DispatchAction", action))
		                if receipt.ticket <= self._last_ticket:
		                    self._pending.pop(receipt.ticket, None)
		                    raise ValueError("Non-increasing ticket")
		                self._last_ticket = receipt.ticket
		                early = self._early.pop(receipt.ticket, None)
		                if early is None:
		                    # A discarded signal may be our only completion. Retire
		                    # this accepted ticket without waiting or replaying it.
		                    if self._overflow:
		                        raise CompletionOverflow(receipt)
		                    self._pending[receipt.ticket] = action
		                else:
		                    event, result = early
		                    if not result.done():
		                        result.set_result(event)
		                return receipt
		            finally:
		                # Unmatched signals cannot carry over to a later dispatch,
		                # including when the call fails or its caller is cancelled.
		                self._dispatching = None
		                self._overflow = False
		                for _, result in self._early.values():
		                    if not result.done():
		                        result.set_exception(ValueError("No matching receipt"))
		                self._early.clear()

		    def completion(self, signal: Message) -> asyncio.Future[Completion]:
		        "Submit a signal synchronously. Await its result outside the bus callback."
		        if (signal.message_type != MessageType.SIGNAL or signal.sender != self._owner
		                or signal.path != PATH or signal.interface != INTERFACE
		                or signal.member != "ActionCompleted"
		                or signal.signature != "\(bus.signals.ActionCompleted.signature)"):
		            raise ValueError("Unexpected completion signal")
		        event = Completion.decode(signal.body)
		        result = asyncio.get_running_loop().create_future()
		        if self._pending.get(event.ticket) == event.action_id:
		            del self._pending[event.ticket]
		            result.set_result(event)
		        elif event.ticket <= self._last_ticket or self._dispatching != event.action_id:
		            raise ValueError("Unknown ticket or mismatched action")
		        elif event.ticket in self._early:
		            raise ValueError("Duplicate early completion")
		        elif len(self._early) >= self._limit:
		            self._overflow = True
		            raise ValueError("Too many early completions")
		        else:
		            self._early[event.ticket] = event, result
		        return result

		"""
}
