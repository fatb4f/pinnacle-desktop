from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class Event(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True)
    kind: Literal['window.focused', 'window.created', 'window.destroyed']
    window_id: int = Field(ge=0, le=4294967295)

ROUTES = {
    'WindowFocused': 'window.focused',
    'WindowCreated': 'window.created',
    'WindowDestroyed': 'window.destroyed',
}

def project(method, message):
    if message.DESCRIPTOR.full_name != f'pinnacle.signal.v1.{method}Response':
        raise ValueError('unexpected wire message')
    return Event(kind=ROUTES[method], window_id=message.window_id)

