"""Pinnacle session adapter. One Rust engine for all selected streams."""
import asyncio
import os
import signal
import stat
import grpc
from desktop_native import TelemetryEngine
from .listener import events, api, ROUTES

async def main():
    path = os.environ["PINNACLE_GRPC_SOCKET"]
    st = os.stat(path)
    if not os.path.isabs(path) or not stat.S_ISSOCK(st.st_mode) or st.st_uid != os.getuid():
        raise RuntimeError("Expected own Pinnacle session socket")
    stop = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        asyncio.get_running_loop().add_signal_handler(sig, stop.set)
    engine = await asyncio.to_thread(TelemetryEngine)
    try:
        # grpcio's percent-encoded Unix path is not a valid HTTP/2 authority for Pinnacle 0.2.4.
        async with grpc.aio.insecure_channel(
            "unix:" + path, options=(("grpc.default_authority", "localhost"),)
        ) as channel:
            stub = api.SignalServiceStub(channel)
            async def pump(method):
                async for event in events(stub, method):
                    engine.record_signal(event.model_dump_json().encode())
                raise ConnectionError("Pinnacle stream ended")
            async with asyncio.TaskGroup() as group:
                tasks = [group.create_task(pump(method)) for method in ROUTES]
                await stop.wait()
                for task in tasks:
                    task.cancel()
    finally:
        await asyncio.to_thread(engine.shutdown)

if __name__ == "__main__":
    asyncio.run(main())
