from __future__ import annotations

import json
import threading
import zipfile
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .database import get_asset_path

BRIDGE_HOST = "127.0.0.1"
BRIDGE_PORT = 18492


class _ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class SenecaBridgeServer:
    """Servidor HTTP local en 127.0.0.1 para comunicar Cuaderno de Zambrano con Chrome y Firefox."""

    def __init__(self, host: str = BRIDGE_HOST, port: int = BRIDGE_PORT):
        self.host = host
        self.port = port
        self._lock = threading.Lock()
        self._payload: dict[str, Any] = {}
        self._meta: dict[str, Any] = {}
        self._server: _ReusableThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.last_error: str = ""

    @property
    def is_running(self) -> bool:
        return self._server is not None and self._thread is not None and self._thread.is_alive()

    @property
    def actual_port(self) -> int:
        if self._server is not None:
            return int(self._server.server_address[1])
        return self.port

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.actual_port}"

    def update_payload(self, payload: dict[str, Any], meta: dict[str, Any] | None = None) -> None:
        meta_copy = dict(meta or {})
        meta_copy["updatedAt"] = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            self._payload = dict(payload)
            self._meta = meta_copy

    def get_snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "ok": True,
                "app": "Cuaderno de Zambrano",
                "port": self.actual_port,
                "meta": dict(self._meta),
                "payload": dict(self._payload),
            }

    def get_status_snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "ok": True,
                "app": "Cuaderno de Zambrano",
                "port": self.actual_port,
                "meta": dict(self._meta),
            }

    def start(self) -> bool:
        if self.is_running:
            return True

        bridge = self

        class BridgeHandler(BaseHTTPRequestHandler):
            def _send_cors_headers(self) -> None:
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
                self.send_header("Access-Control-Allow-Private-Network", "true")
                self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")

            def _send_json(self, status_code: int, data: dict[str, Any]) -> None:
                body = json.dumps(data, ensure_ascii=False).encode("utf-8")
                self.send_response(status_code)
                self._send_cors_headers()
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_OPTIONS(self) -> None:  # noqa: N802
                self.send_response(204)
                self._send_cors_headers()
                self.send_header("Content-Length", "0")
                self.end_headers()

            def do_GET(self) -> None:  # noqa: N802
                path = self.path.split("?", 1)[0].rstrip("/") or "/"
                if path in ("/", "/status"):
                    self._send_json(200, bridge.get_status_snapshot())
                elif path in ("/payload", "/payload.json"):
                    self._send_json(200, bridge.get_snapshot())
                else:
                    self._send_json(404, {"ok": False, "error": "Ruta no encontrada"})

            def log_message(self, format: str, *args: object) -> None:  # noqa: A002
                return

        try:
            self._server = _ReusableThreadingHTTPServer((self.host, self.port), BridgeHandler)
            self._thread = threading.Thread(
                target=self._server.serve_forever,
                name="SenecaBridgeServer",
                daemon=True,
            )
            self._thread.start()
            self.last_error = ""
            return True
        except OSError as exc:
            self._server = None
            self._thread = None
            self.last_error = str(exc)
            return False

    def stop(self) -> None:
        srv = self._server
        thr = self._thread
        self._server = None
        self._thread = None
        if srv is not None:
            try:
                srv.shutdown()
            except Exception:
                pass
            try:
                srv.server_close()
            except Exception:
                pass
        if thr is not None and thr.is_alive():
            thr.join(timeout=1.5)


def get_extension_source_dir() -> Path:
    return get_asset_path("browser_extension")


def exportar_extension_zip(destino: Path | str) -> Path:
    src_dir = get_extension_source_dir()
    if not src_dir.is_dir():
        raise FileNotFoundError(f"No se encontró la extensión en {src_dir}")

    dest_path = Path(destino)
    dest_path.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(dest_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(src_dir.rglob("*")):
            if file_path.is_file():
                zf.write(file_path, arcname=file_path.relative_to(src_dir).as_posix())
    return dest_path
