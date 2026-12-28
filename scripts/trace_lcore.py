import json
import runpy
import sys
import time
import traceback

import httpx
from anyio._backends._asyncio import AsyncIOBackend
from httpcore._backends.anyio import AnyIOStream


started = time.monotonic()
original_connect = AsyncIOBackend.connect_tcp
original_send = httpx.AsyncClient.send
original_tls = AnyIOStream.start_tls


def log(message):
    print(f"NETWORK_TRACE {time.monotonic() - started:.3f}s {message}", flush=True)


async def connect(*args, **kwargs):
    host = args[0] if args else kwargs.get("host")
    log(f"TCP start {host}")
    try:
        stream = await original_connect(*args, **kwargs)
        log(f"TCP connected {host}")
        return stream
    except BaseException as error:
        log(f"TCP ended {host}: {type(error).__name__}")
        raise


async def tls(self, *args, **kwargs):
    host = kwargs.get("server_hostname")
    log(f"TLS start {host}")
    try:
        stream = await original_tls(self, *args, **kwargs)
        log(f"TLS connected {host}")
        return stream
    except BaseException as error:
        log(f"TLS ended {host}: {type(error).__name__}")
        raise


async def send(self, request, *args, **kwargs):
    rpc = ""
    if request.url.path == "/mcp":
        try:
            rpc = json.loads(request.content).get("method", "")
        except (ValueError, httpx.RequestNotRead):
            pass
    target = f"{request.method} {request.url.host}{request.url.path} {rpc}"
    log(f"HTTP start {target}")
    try:
        response = await original_send(self, request, *args, **kwargs)
        log(f"HTTP response {target}: {response.status_code}")
        return response
    except BaseException as error:
        log(f"HTTP ended {target}: {type(error).__name__}")
        current = error
        while current is not None:
            log(f"CAUSE {type(current).__name__}")
            for frame in traceback.extract_tb(current.__traceback__):
                log(f"FRAME {frame.filename}:{frame.lineno} {frame.name}")
            current = current.__cause__
        raise


AsyncIOBackend.connect_tcp = staticmethod(connect)
AnyIOStream.start_tls = tls
httpx.AsyncClient.send = send
sys.path.insert(0, "/app-root/src")
sys.argv[0] = "/app-root/src/lightspeed_stack.py"
runpy.run_path(sys.argv[0], run_name="__main__")
