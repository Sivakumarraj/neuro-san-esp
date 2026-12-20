"""Run the two Studio servers in separate processes, without reload workers."""

import ipaddress
import multiprocessing
import os
import sys
import time
from pathlib import Path

HOST = "127.0.0.1"


def local_only(event, args):
    """Fail closed if a Python worker tries to listen or connect off loopback."""
    if event in {"socket.bind", "socket.connect", "socket.sendto"}:
        address = args[-1]
        if not isinstance(address, tuple):
            return
        host = address[0]
    elif event == "socket.getaddrinfo":
        host = args[0]
    else:
        return
    if host in ("localhost", b"localhost"):
        return
    try:
        if ipaddress.ip_address(host).is_loopback:
            return
    except ValueError:
        pass
    raise PermissionError("Studio is restricted to loopback")


def check_listener(listener):
    """Verify the actual bound interface, independent of configured host names."""
    host, port = listener.getsockname()[:2]
    if host != HOST:
        listener.close()
        raise PermissionError("Unexpected Studio listener")
    print(f"Studio bound {host}:{port}", flush=True)


def worker(role, directory, environment):
    os.environ.clear()
    os.environ.update(environment)
    os.chdir(directory)
    sys.addaudithook(local_only)
    sys.argv = [role]
    if role == "ui":
        import uvicorn

        config = uvicorn.Config("nsflow.backend.main:app", host=HOST, port=4173, loop="asyncio")
        with config.bind_socket() as listener:
            check_listener(listener)
            uvicorn.Server(config).run(sockets=[listener])
    else:
        # The pinned Neuro-SAN server omits the bind address. Its host setting
        # only tells clients where to connect. Scope this change to this worker.
        import tornado.netutil

        bind = tornado.netutil.bind_sockets

        def loopback(port, address=None, **kwargs):
            listeners = bind(port, address=HOST, **kwargs)
            for listener in listeners:
                check_listener(listener)
            return listeners

        tornado.netutil.bind_sockets = loopback
        from neuro_san.service.main_loop.server_main_loop import ServerMainLoop

        ServerMainLoop().main_loop()


def serve(directory, env):
    directory = Path(directory).resolve()
    env = dict(env)
    env.update(AGENT_MANIFEST_FILE=str(directory / "studio_manifest.hocon"),
               NSFLOW_HOST=HOST, NEURO_SAN_SERVER_HOST=HOST,
               AGENT_HEALTH_PROBE_PORT="0", AGENT_HTTP_PORT="8080",
               AGENT_ALLOW_CORS_HEADERS="1", NSFLOW_LOG_DIR=str(directory),
               HOME=str(directory), USERPROFILE=str(directory))
    ctx = multiprocessing.get_context("spawn")
    children = []
    try:
        for role in ("backend", "ui"):
            process = ctx.Process(target=worker, args=(role, directory, env))
            process.start()
            children.append(process)
        print(f"Studio http://{HOST}:4173 (offline inspection, Ctrl+C to stop)", flush=True)
        while all(child.is_alive() for child in children):
            time.sleep(0.2)
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        for child in children:
            if child.is_alive():
                child.terminate()
        for child in children:
            child.join(timeout=5)
            if child.is_alive():
                child.kill()
                child.join()
