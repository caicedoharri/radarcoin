"""Loopback server owned by the Windows application."""

import ctypes
import logging
import os
from pathlib import Path
from threading import Thread

from werkzeug.serving import make_server

from app import create_app
from app.config import load_env_file


def watch_parent(server, parent_id):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = (ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong)
    kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.WaitForSingleObject.argtypes = (ctypes.c_void_p, ctypes.c_ulong)
    kernel.CloseHandle.argtypes = (ctypes.c_void_p,)
    parent = kernel.OpenProcess(0x00100000, False, parent_id)
    if parent:
        try:
            kernel.WaitForSingleObject(parent, 0xFFFFFFFF)
        finally:
            kernel.CloseHandle(parent)
    server.shutdown()


def main():
    data = Path(os.environ["MEME_RADAR_DATA"])
    ready = Path(os.environ["MEME_RADAR_READY"])
    logging.basicConfig(filename=data / "servidor.log", level=logging.WARNING, encoding="utf-8")
    try:
        load_env_file(data / ".env")
        public_rpc = "public-solana-mainnet.rpcnode.dev"
        os.environ.setdefault("SOLANA_RPC_ALLOWED_HOSTS", public_rpc)
        os.environ.setdefault("SOLANA_RPC_URL", "https://" + public_rpc)
        app = create_app({"DATABASE": str(data / "meme-radar.sqlite3"), "DESKTOP_WINDOW": True})
        with make_server("127.0.0.1", 0, app, threaded=True) as server:
            worker = Thread(target=watch_parent, args=(server, int(os.environ["MEME_RADAR_PARENT"])), daemon=True)
            worker.start()
            staging = ready.with_suffix(".tmp")
            staging.write_text(str(server.server_port), encoding="ascii")
            staging.replace(ready)
            server.serve_forever()
    except Exception as error:
        logging.error("Error de arranque: %s", type(error).__name__)
        raise SystemExit(1) from None
    finally:
        ready.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
