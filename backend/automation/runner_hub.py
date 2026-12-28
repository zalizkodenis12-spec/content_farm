from __future__ import annotations

import asyncio
import base64
import io
import time
import uuid
import zipfile
from dataclasses import dataclass, field
from typing import Any

from fastapi import WebSocket

from ..config import BASE_DIR, SHOTS_DIR


@dataclass
class RemoteRunnerState:
    websocket: WebSocket
    machine_name: str
    connected_at: float = field(default_factory=time.time)
    last_heartbeat: float = field(default_factory=time.time)
    cdp_connected: bool = False
    browser_info: str = ""
    open_tabs: list[dict[str, Any]] = field(default_factory=list)
    pending_jobs: dict[str, asyncio.Future] = field(default_factory=dict)


class ChromeBridgeHub:
    """
    Real bidirectional WebSocket bridge:
    Allows the cloud Render site to dispatch Playwright commands (navigate, screenshot,
    scrape_live, publish_live, google_flow) directly to the user's real visible Chrome on Windows PC!
    """

    def __init__(self) -> None:
        self._runner: RemoteRunnerState | None = None
        self._lock = asyncio.Lock()

    async def register(self, ws: WebSocket, machine_name: str = "Local PC") -> RemoteRunnerState:
        async with self._lock:
            if self._runner:
                for fut in self._runner.pending_jobs.values():
                    if not fut.done():
                        fut.set_exception(RuntimeError("Chrome-мост переподключился."))
            self._runner = RemoteRunnerState(websocket=ws, machine_name=machine_name)
            return self._runner

    async def unregister(self, ws: WebSocket) -> None:
        async with self._lock:
            if self._runner and self._runner.websocket is ws:
                for fut in self._runner.pending_jobs.values():
                    if not fut.done():
                        fut.set_exception(RuntimeError("Chrome-мост отключился."))
                self._runner = None

    def update_heartbeat(self, cdp_connected: bool, browser_info: str, tabs: list[dict[str, Any]]) -> None:
        if self._runner:
            self._runner.last_heartbeat = time.time()
            self._runner.cdp_connected = cdp_connected
            self._runner.browser_info = browser_info
            self._runner.open_tabs = tabs[:12]

    def resolve_job(self, job_id: str, result: dict[str, Any]) -> None:
        if self._runner and job_id in self._runner.pending_jobs:
            fut = self._runner.pending_jobs.pop(job_id)
            if not fut.done():
                # Save base64 screenshot if runner attached one
                shot_b64 = result.pop("screenshot_b64", None)
                if shot_b64:
                    try:
                        SHOTS_DIR.mkdir(parents=True, exist_ok=True)
                        fname = f"remote_{uuid.uuid4().hex[:8]}.png"
                        (SHOTS_DIR / fname).write_bytes(base64.b64decode(shot_b64))
                        result["screenshot_file"] = fname
                        result["screenshot_url"] = f"/api/shots/{fname}"
                    except Exception:
                        pass
                fut.set_result(result)

    def is_connected(self) -> bool:
        return bool(self._runner and (time.time() - self._runner.last_heartbeat) <= 60)

    async def dispatch_job(self, action: str, params: dict[str, Any], timeout: float = 75.0) -> dict[str, Any]:
        if not self.is_connected() or not self._runner:
            return {"ok": False, "error": "Локальный Chrome-мост не подключён."}
        job_id = f"job-{uuid.uuid4().hex[:10]}"
        loop = asyncio.get_running_loop()
        fut: asyncio.Future = loop.create_future()
        self._runner.pending_jobs[job_id] = fut
        try:
            await self._runner.websocket.send_json({"type": "job", "job_id": job_id, "action": action, "params": params})
            return await asyncio.wait_for(fut, timeout=timeout)
        except asyncio.TimeoutError:
            self._runner.pending_jobs.pop(job_id, None)
            return {"ok": False, "error": f"Таймаут выполнения «{action}» на ПК ({int(timeout)}с)."}
        except Exception as exc:
            self._runner.pending_jobs.pop(job_id, None)
            return {"ok": False, "error": f"Ошибка связи с Chrome-мостом: {exc}"}

    def status(self) -> dict[str, Any]:
        if not self.is_connected() or not self._runner:
            return {"remote_runner_connected": False, "machine_name": "", "cdp_connected": False, "tabs": []}
        return {
            "remote_runner_connected": True,
            "machine_name": self._runner.machine_name,
            "cdp_connected": self._runner.cdp_connected,
            "browser": self._runner.browser_info,
            "tabs": self._runner.open_tabs,
        }


def build_connector_zip(server_base_url: str) -> bytes:
    """Package a 1-click self-installing Windows Chrome Bridge ZIP pre-configured for the deployed Render URL."""
    runner_py = (BASE_DIR / "runner_client" / "mindspace_runner.py").read_text(encoding="utf-8")
    ws_url = server_base_url.rstrip("/").replace("https://", "wss://").replace("http://", "ws://") + "/ws/runner"
    bat_content = (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        "title MindSpaseAi - Chrome Bridge\r\n"
        "cd /d \"%~dp0\"\r\n"
        f"set MINDSPACE_SERVER_WS={ws_url}\r\n"
        f"set MINDSPACE_SERVER_HTTP={server_base_url.rstrip('/')}\r\n"
        "echo ======================================================\r\n"
        "echo   MindSpaseAi - Live Chrome Bridge (Port 9222)\r\n"
        "echo   Расширение в браузер устанавливать НЕ нужно!\r\n"
        "echo ======================================================\r\n"
        "set PY_CMD=python\r\n"
        "where python >nul 2>nul || set PY_CMD=py\r\n"
        "%PY_CMD% --version >nul 2>nul\r\n"
        "if errorlevel 1 (\r\n"
        "  echo [ERROR] Python не найден. Установите Python 3.10+ с python.org\r\n"
        "  pause\r\n"
        "  exit /b 1\r\n"
        ")\r\n"
        "echo [1/2] Проверка пакетов (httpx, websockets, playwright)...\r\n"
        "%PY_CMD% -c \"import httpx, websockets, playwright\" >nul 2>nul\r\n"
        "if errorlevel 1 (\r\n"
        "  echo [INFO] Первый запуск — автоматически устанавливаю пакеты...\r\n"
        "  %PY_CMD% -m pip install --upgrade --quiet httpx websockets playwright\r\n"
        ")\r\n"
        "echo [2/2] Запуск рабочего Chrome (порт 9222) и подключение к сайту...\r\n"
        "%PY_CMD% -u mindspace_runner.py\r\n"
        "pause\r\n"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("MindSpaseAi_Chrome_Bridge/mindspace_runner.py", runner_py)
        zf.writestr("MindSpaseAi_Chrome_Bridge/Запустити_Chrome_Міст.bat", bat_content)
        zf.writestr(
            "MindSpaseAi_Chrome_Bridge/README.txt",
            f"1. Распакуйте архив и запустите Запустити_Chrome_Міст.bat.\n"
            f"2. Подключится к {server_base_url}.\n",
        )
    return buf.getvalue()


def build_chrome_extension_zip(server_base_url: str) -> bytes:
    """Package the Manifest V3 Chrome Extension pre-configured for the live MindSpaseAi server URL."""
    ext_dir = BASE_DIR / "chrome_extension"
    clean_base = server_base_url.rstrip("/")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(ext_dir.rglob("*")):
            if not file_path.is_file():
                continue
            rel = file_path.relative_to(ext_dir).as_posix()
            arc_name = f"MindSpaseAi_Chrome_Extension/{rel}"
            if rel == "default_server.js":
                zf.writestr(
                    arc_name,
                    f'// Auto-configured default MindSpaseAi server URL\nconst DEFAULT_SERVER_URL = "{clean_base}";\n',
                )
            else:
                zf.write(file_path, arc_name)
        zf.writestr(
            "MindSpaseAi_Chrome_Extension/ИНСТРУКЦИЯ.txt",
            f"Установка расширения MindSpaseAi в Google Chrome (Режим разработчика):\n\n"
            f"1. Распакуйте эту папку в удобное место (не удаляйте её после установки).\n"
            f"2. Откройте в Chrome адрес: chrome://extensions\n"
            f"3. В правом верхнем углу включите переключатель «Режим разработчика».\n"
            f"4. Нажмите «Загрузить распакованное расширение» и выберите папку MindSpaseAi_Chrome_Extension.\n"
            f"5. На иконке расширения появится зелёный значок ON — ваш Chrome автоматически подключён к {clean_base}!\n",
        )
    return buf.getvalue()
