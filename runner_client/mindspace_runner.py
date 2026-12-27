"""
MindSpace AI — Local Windows Chrome Bridge (Port 9222 -> Render / Local Server).
Opens a persistent Chrome window so you stay logged into TikTok, Instagram, YouTube & Google Flow
and streams live CDP status + executes commands from the Web Dashboard.
"""
from __future__ import annotations

import asyncio
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

import httpx
import websockets


def find_chrome() -> str | None:
    for p in [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]:
        if p and Path(p).is_file():
            return p
    return None


def ensure_chrome_cdp(port: int = 9222) -> None:
    try:
        r = httpx.get(f"http://127.0.0.1:{port}/json/version", timeout=1.5)
        if r.status_code == 200:
            print(f"[OK] Chrome CDP уже запущен на порту {port}.")
            return
    except Exception:
        pass

    exe = find_chrome()
    if not exe:
        print("[WARN] Chrome/Edge не найден — запустите Chrome вручную с --remote-debugging-port=9222")
        return
    prof = Path(os.path.expandvars(r"%LOCALAPPDATA%\MindSpaceAI\ChromeProfile"))
    prof.mkdir(parents=True, exist_ok=True)
    subprocess.Popen(
        [
            exe,
            f"--remote-debugging-port={port}",
            "--remote-debugging-address=127.0.0.1",
            f"--user-data-dir={prof}",
            "--new-window",
            "--no-first-run",
            "--disable-blink-features=AutomationControlled",
            "https://www.tiktok.com/tiktokstudio/upload",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print(f"[OK] Запущен рабочий Chrome (порт {port}, профиль: {prof})")


async def bridge_loop() -> None:
    ws_url = os.getenv("MINDSPACE_SERVER_WS", "ws://127.0.0.1:8000/ws/runner")
    cdp_url = os.getenv("CHROME_CDP_URL", "http://127.0.0.1:9222")
    ensure_chrome_cdp(9222)

    while True:
        try:
            print(f"[INFO] Подключение к {ws_url} ...")
            async with websockets.connect(ws_url, ping_interval=20, ping_timeout=20) as ws:
                await ws.send(json.dumps({"type": "hello", "machine_name": platform.node()}))
                print("[CONNECTED] Chrome-мост подключён к веб-панели MindSpace AI!")
                while True:
                    cdp_ok = False
                    browser_info = ""
                    tabs = []
                    try:
                        async with httpx.AsyncClient(timeout=2.0) as client:
                            v = await client.get(f"{cdp_url}/json/version")
                            if v.status_code == 200:
                                cdp_ok = True
                                browser_info = v.json().get("Browser", "Chrome")
                                t = await client.get(f"{cdp_url}/json/list")
                                if t.status_code == 200:
                                    tabs = [
                                        {"title": x.get("title", "")[:70], "url": x.get("url", "")}
                                        for x in t.json()
                                        if x.get("type") == "page"
                                    ][:10]
                    except Exception:
                        pass
                    await ws.send(
                        json.dumps(
                            {
                                "type": "heartbeat",
                                "cdp_connected": cdp_ok,
                                "browser": browser_info,
                                "tabs": tabs,
                            }
                        )
                    )
                    await asyncio.sleep(5)
        except Exception as exc:
            print(f"[RECONNECT] Ожидание сервера ({exc}) — повтор через 5 сек...")
            await asyncio.sleep(5)


if __name__ == "__main__":
    try:
        asyncio.run(bridge_loop())
    except KeyboardInterrupt:
        sys.exit(0)
