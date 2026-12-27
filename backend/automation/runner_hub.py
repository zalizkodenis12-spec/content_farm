from __future__ import annotations

import asyncio
import io
import time
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fastapi import WebSocket

from ..config import BASE_DIR


@dataclass
class RemoteRunnerState:
    websocket: WebSocket
    machine_name: str
    connected_at: float = field(default_factory=time.time)
    last_heartbeat: float = field(default_factory=time.time)
    cdp_connected: bool = False
    browser_info: str = ""
    open_tabs: list[dict[str, Any]] = field(default_factory=list)


class ChromeBridgeHub:
    """Allows a cloud-hosted Render dashboard to control the user's real local Windows Chrome over WebSocket."""

    def __init__(self) -> None:
        self._runner: RemoteRunnerState | None = None
        self._lock = asyncio.Lock()

    async def register(self, ws: WebSocket, machine_name: str = "Local PC") -> RemoteRunnerState:
        async with self._lock:
            self._runner = RemoteRunnerState(websocket=ws, machine_name=machine_name)
            return self._runner

    async def unregister(self, ws: WebSocket) -> None:
        async with self._lock:
            if self._runner and self._runner.websocket is ws:
                self._runner = None

    def update_heartbeat(self, cdp_connected: bool, browser_info: str, tabs: list[dict[str, Any]]) -> None:
        if self._runner:
            self._runner.last_heartbeat = time.time()
            self._runner.cdp_connected = cdp_connected
            self._runner.browser_info = browser_info
            self._runner.open_tabs = tabs[:12]

    def status(self) -> dict[str, Any]:
        if not self._runner or (time.time() - self._runner.last_heartbeat) > 60:
            return {"remote_runner_connected": False, "machine_name": "", "cdp_connected": False, "tabs": []}
        return {
            "remote_runner_connected": True,
            "machine_name": self._runner.machine_name,
            "cdp_connected": self._runner.cdp_connected,
            "browser": self._runner.browser_info,
            "tabs": self._runner.open_tabs,
        }


def build_connector_zip(server_base_url: str) -> bytes:
    """Package a 1-click Windows Chrome Bridge ZIP pre-configured for the deployed Render URL."""
    runner_py = (BASE_DIR / "runner_client" / "mindspace_runner.py").read_text(encoding="utf-8")
    ws_url = server_base_url.rstrip("/").replace("https://", "wss://").replace("http://", "ws://") + "/ws/runner"
    bat_content = (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        "title MindSpace AI - Chrome Bridge\r\n"
        "cd /d \"%~dp0\"\r\n"
        f"set MINDSPACE_SERVER_WS={ws_url}\r\n"
        "echo ======================================================\r\n"
        "echo   MindSpace AI - Live Chrome Bridge (Port 9222)\r\n"
        "echo ======================================================\r\n"
        "python -u mindspace_runner.py\r\n"
        "pause\r\n"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("MindSpace_Chrome_Bridge/mindspace_runner.py", runner_py)
        zf.writestr("MindSpace_Chrome_Bridge/Запустити_Chrome_Міст.bat", bat_content)
        zf.writestr(
            "MindSpace_Chrome_Bridge/README.txt",
            f"1. Установите зависимости: pip install httpx websockets playwright\n"
            f"2. Запустите Запустити_Chrome_Міст.bat\n"
            f"3. Откроется ваш рабочий Chrome (порт 9222) и подключится к {server_base_url}\n",
        )
    return buf.getvalue()
