"""One read-only signal subscription. No polling or automatic storage."""
import asyncio, os, sys
import grpc
from generated.events import project, ROUTES
from pinnacle.signal.v1 import signal_pb2 as pb, signal_pb2_grpc as api

async def events(stub, method):
    if method not in ROUTES:
        raise ValueError(method)
    call = getattr(stub, method)()
    try:
        while True:
            await call.write(getattr(pb, method+"Request")(control=pb.STREAM_CONTROL_READY))
            msg = await call.read()
            if msg is grpc.aio.EOF:
                break
            yield project(method, msg)
    finally:
        call.cancel()

async def main():
    path = os.environ["PINNACLE_GRPC_SOCKET"]
    if not os.path.isabs(path):
        raise ValueError("Expected a local absolute socket path")
    async with grpc.aio.insecure_channel("unix:"+path) as channel:
        async for event in events(api.SignalServiceStub(channel), sys.argv[1]):
            print(event.model_dump_json(),flush=True)

if __name__ == "__main__":
    asyncio.run(main())
