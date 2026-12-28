from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import httpx

from ..config import CHROME_PROFILE_DIR, DEFAULT_CDP_URL


def find_chrome_executable() -> str | None:
    env_override = os.getenv("MINDSPACE_CHROME_PATH", "").strip()
    if env_override and Path(env_override).is_file():
        return env_override

    candidates: list[Path] = []
    if sys.platform == "win32":
        for root in filter(
            None,
            [
                os.environ.get("PROGRAMFILES", r"C:\Program Files"),
                os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
                os.environ.get("LOCALAPPDATA", ""),
            ],
        ):
            base = Path(root)
            candidates.extend(
                [
                    base / "Google" / "Chrome" / "Application" / "chrome.exe",
                    base / "Chromium" / "Application" / "chrome.exe",
                    base / "BraveSoftware" / "Brave-Browser" / "Application" / "brave.exe",
                    base / "Microsoft" / "Edge" / "Application" / "msedge.exe",
                ]
            )
    for cand in candidates:
        if cand.is_file():
            return str(cand)

    for bin_name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge"):
        found = shutil.which(bin_name)
        if found:
            return found
    return None


def launch_live_chrome(
    port: int = 9222,
    profile_dir: Path = CHROME_PROFILE_DIR,
    start_url: str = "https://www.tiktok.com/tiktokstudio/upload",
) -> dict[str, Any]:
    """Launch a real visible Chrome/Edge window with persistent profile & CDP port 9222."""
    exe = find_chrome_executable()
    if not exe:
        return {
            "ok": False,
            "error": "Chrome / Edge не найден на сервере. Если сайт на Render — скачайте и запустите Chrome-мост на вашем ПК.",
            "cdp_url": f"http://127.0.0.1:{port}",
        }

    prof = Path(profile_dir).resolve()
    prof.mkdir(parents=True, exist_ok=True)
    args = [
        exe,
        f"--remote-debugging-port={int(port)}",
        "--remote-debugging-address=127.0.0.1",
        f"--user-data-dir={prof}",
        "--new-window",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-blink-features=AutomationControlled",
    ]
    if start_url and start_url.strip():
        clean_url = start_url.strip()
        if clean_url.startswith(("http://", "https://")):
            args.append(clean_url)

    popen_kwargs: dict[str, Any] = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if sys.platform == "win32":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 1
        popen_kwargs["startupinfo"] = si
        popen_kwargs["creationflags"] = (
            getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
        )
    else:
        popen_kwargs["start_new_session"] = True

    try:
        proc = subprocess.Popen(args, **popen_kwargs)
        return {
            "ok": True,
            "pid": proc.pid,
            "executable": exe,
            "port": int(port),
            "cdp_url": f"http://127.0.0.1:{int(port)}",
            "profile_dir": str(prof),
            "start_url": start_url,
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": f"Ошибка запуска Chrome: {exc}",
            "cdp_url": f"http://127.0.0.1:{int(port)}",
        }


async def check_cdp_status(cdp_url: str = DEFAULT_CDP_URL) -> dict[str, Any]:
    base = (cdp_url or DEFAULT_CDP_URL).rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=2.2) as client:
            ver = await client.get(f"{base}/json/version")
            if ver.status_code != 200:
                return {"connected": False, "cdp_url": base, "browser": "", "tabs": [], "tabs_count": 0}
            ver_data = ver.json()
            tabs_resp = await client.get(f"{base}/json/list")
            raw_tabs = tabs_resp.json() if tabs_resp.status_code == 200 else []
            tabs = [
                {
                    "id": t.get("id", ""),
                    "title": (t.get("title") or "Без названия")[:80],
                    "url": t.get("url", ""),
                    "type": t.get("type", "page"),
                }
                for t in raw_tabs
                if t.get("type") == "page" and not str(t.get("url", "")).startswith("devtools://")
            ]
            return {
                "connected": True,
                "cdp_url": base,
                "browser": ver_data.get("Browser", "Chrome CDP"),
                "tabs": tabs[:12],
                "tabs_count": len(tabs),
            }
    except Exception:
        return {"connected": False, "cdp_url": base, "browser": "", "tabs": [], "tabs_count": 0}
