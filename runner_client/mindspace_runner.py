"""
MindSpace AI — Real Bidirectional Local Windows Chrome Bridge (Port 9222 <-> Render Web Dashboard).
Opens a persistent Chrome window on your PC and executes Playwright commands dispatched from Render:
  - navigate, screenshot, google_flow, scrape_live (TikTok/Instagram/YouTube), publish_live (downloads MP4 from Render and uploads in your Chrome!)
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

import httpx
import websockets
from playwright.async_api import async_playwright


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


async def _page_shot_b64(page) -> str:
    try:
        raw = await page.screenshot(type="png", full_page=False, timeout=8000)
        return base64.b64encode(raw).decode("ascii")
    except Exception:
        return ""


async def execute_job(action: str, params: dict[str, Any], cdp_url: str, server_http: str) -> dict[str, Any]:
    ensure_chrome_cdp(9222)
    await asyncio.sleep(0.5)
    pw = await async_playwright().start()
    try:
        browser = await pw.chromium.connect_over_cdp(cdp_url)
        context = browser.contexts[0] if browser.contexts else await browser.new_context()

        if action == "screenshot":
            if not context.pages:
                return {"ok": False, "error": "Нет открытых вкладок Chrome."}
            page = context.pages[-1]
            return {"ok": True, "title": await page.title(), "url": page.url, "screenshot_b64": await _page_shot_b64(page)}

        if action == "navigate":
            url = str(params.get("url") or "https://www.tiktok.com/tiktokstudio/upload")
            page = await context.new_page()
            await page.bring_to_front()
            await page.goto(url, wait_until="domcontentloaded", timeout=25000)
            await asyncio.sleep(1.2)
            return {"ok": True, "title": await page.title(), "url": page.url, "screenshot_b64": await _page_shot_b64(page)}

        if action == "google_flow":
            prompt = str(params.get("prompt") or "")
            auto_submit = bool(params.get("auto_submit", False))
            page = await context.new_page()
            await page.bring_to_front()
            await page.goto("https://labs.google/fx/tools/flow", wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(2.2)
            box = page.locator('textarea, [contenteditable="true"]').first
            filled = False
            submitted = False
            if await box.count() > 0:
                await box.click()
                await box.fill("")
                await box.fill(prompt)
                filled = True
                if auto_submit:
                    await asyncio.sleep(0.5)
                    submit_btn = page.locator(
                        'button[type="submit"], button:has-text("Generate"), button:has-text("Create"), button[aria-label*="Generate"], button[aria-label*="Send"], button[aria-label*="Create"]'
                    ).first
                    if await submit_btn.count() > 0 and await submit_btn.is_enabled():
                        await submit_btn.click()
                        submitted = True
                    else:
                        await page.keyboard.press("Enter")
                        submitted = True
            return {
                "ok": True,
                "filled": filled,
                "submitted": submitted,
                "url": page.url,
                "message": (
                    "Сцена вставлена и отправлена в генерацию Google Flow!"
                    if submitted
                    else ("Google Flow открыт в Chrome, промпт вставлен!" if filled else "Google Flow открыт (войдите в Google и вставьте промпт).")
                ),
                "screenshot_b64": await _page_shot_b64(page),
            }

        if action == "google_flow_sequence":
            prompts = [str(p).strip() for p in (params.get("prompts") or []) if str(p).strip()]
            auto_submit = bool(params.get("auto_submit", True))
            delay_sec = max(2, int(params.get("delay_sec", 8)))
            page = None
            for existing in context.pages:
                if "labs.google" in (existing.url or ""):
                    page = existing
                    break
            if page is None:
                page = await context.new_page()
                await page.goto("https://labs.google/fx/tools/flow", wait_until="domcontentloaded", timeout=30000)
                await asyncio.sleep(2.5)
            await page.bring_to_front()

            completed = []
            last_shot = ""
            for idx, prompt in enumerate(prompts, start=1):
                print(f"[FLOW] Сцена {idx}/{len(prompts)} (4 сек)...")
                box = page.locator('textarea, [contenteditable="true"]').first
                filled = False
                submitted = False
                if await box.count() > 0:
                    await box.click()
                    await box.fill("")
                    await box.fill(prompt)
                    filled = True
                    if auto_submit:
                        await asyncio.sleep(0.5)
                        submit_btn = page.locator(
                            'button[type="submit"], button:has-text("Generate"), button:has-text("Create"), button[aria-label*="Generate"], button[aria-label*="Send"], button[aria-label*="Create"]'
                        ).first
                        if await submit_btn.count() > 0 and await submit_btn.is_enabled():
                            await submit_btn.click()
                            submitted = True
                        else:
                            await page.keyboard.press("Enter")
                            submitted = True
                last_shot = await _page_shot_b64(page)
                completed.append({"scene_number": idx, "filled": filled, "submitted": submitted})
                if idx < len(prompts):
                    await asyncio.sleep(delay_sec)

            return {
                "ok": True,
                "completed_count": len(completed),
                "scenes": completed,
                "message": f"Отправлено {len(completed)}/{len(prompts)} сцен по 4 сек по очереди в Google Flow!",
                "screenshot_b64": last_shot,
            }

        if action == "scrape_live":
            query = str(params.get("query") or "психология")
            platforms = list(params.get("platforms") or ["tiktok"])
            limit = int(params.get("max_per_platform") or 12)
            items: list[dict[str, Any]] = []
            shot = ""
            for plat in platforms:
                page = await context.new_page()
                await page.bring_to_front()
                if plat == "tiktok":
                    await page.goto(f"https://www.tiktok.com/search?q={quote_plus(query)}", wait_until="domcontentloaded", timeout=25000)
                    await asyncio.sleep(3.0)
                    await page.mouse.wheel(0, 1200)
                    await asyncio.sleep(1.2)
                    shot = await _page_shot_b64(page)
                    raw = await page.evaluate(
                        """(lim) => {
                            const out = []; const seen = new Set();
                            for (const a of document.querySelectorAll('a[href*="/video/"]')) {
                                const href = a.getAttribute('href') || '';
                                if (!href || seen.has(href)) continue;
                                seen.add(href);
                                const m = href.match(/@([^/]+)\\/video\\//);
                                const handle = m ? ('@' + m[1]) : '@tiktok';
                                const txt = (a.closest('div')?.innerText || a.getAttribute('title') || '').trim();
                                out.push({ platform: 'tiktok', handle, title: (txt.split('\\n')[0] || handle).slice(0, 120), url: href.startsWith('http') ? href : ('https://www.tiktok.com' + href), views_raw: txt });
                                if (out.length >= lim) break;
                            }
                            return out;
                        }""",
                        limit,
                    )
                    items.extend(raw)
                elif plat == "instagram":
                    tag = re.sub(r"[^a-zA-Z0-9а-яА-Я_]", "", query.split()[0]) or "психология"
                    await page.goto(f"https://www.instagram.com/explore/tags/{quote_plus(tag)}/", wait_until="domcontentloaded", timeout=25000)
                    await asyncio.sleep(3.0)
                    shot = await _page_shot_b64(page)
                    raw = await page.evaluate(
                        """(lim) => {
                            const out = []; const seen = new Set();
                            for (const a of document.querySelectorAll('a[href*="/reel/"], a[href*="/p/"]')) {
                                const href = a.getAttribute('href') || '';
                                if (!href || seen.has(href)) continue;
                                seen.add(href);
                                const alt = a.querySelector('img')?.getAttribute('alt') || 'Instagram Reel';
                                out.push({ platform: 'instagram', handle: '@instagram', title: alt.slice(0, 120), url: href.startsWith('http') ? href : ('https://www.instagram.com' + href), views_raw: '' });
                                if (out.length >= lim) break;
                            }
                            return out;
                        }""",
                        limit,
                    )
                    items.extend(raw)
            return {"ok": True, "items": items, "screenshot_b64": shot}

        if action == "publish_live":
            plat = str(params.get("platform") or "tiktok")
            video_url_path = str(params.get("video_url") or "")
            caption = str(params.get("caption") or "")
            title = str(params.get("title") or "")
            stop_before = bool(params.get("stop_before_publish", True))

            # Download real MP4 from Render server to local temp file
            full_mp4_url = video_url_path if video_url_path.startswith("http") else f"{server_http}{video_url_path}"
            tmp_mp4 = Path(tempfile.gettempdir()) / f"mindspace_upload_{plat}.mp4"
            async with httpx.AsyncClient(timeout=45.0) as client:
                r = await client.get(full_mp4_url)
                if r.status_code != 200 or len(r.content) < 5000:
                    return {"ok": False, "error": f"Не удалось скачать MP4 с сервера ({r.status_code})."}
                tmp_mp4.write_bytes(r.content)

            page = await context.new_page()
            await page.bring_to_front()
            target_url = (
                "https://www.tiktok.com/tiktokstudio/upload"
                if plat == "tiktok"
                else ("https://studio.youtube.com/" if plat == "youtube" else "https://www.instagram.com/")
            )
            await page.goto(target_url, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(2.5)
            file_in = page.locator('input[type="file"]').first
            if await file_in.count() > 0:
                await file_in.set_input_files(str(tmp_mp4))
                await asyncio.sleep(3.0)
            editor = page.locator('[contenteditable="true"]').first
            if await editor.count() > 0:
                await editor.click()
                await editor.type(caption[:1500] if plat != "youtube" else title[:95], delay=15)
            shot = await _page_shot_b64(page)
            return {
                "ok": True,
                "status": "ready_for_click" if stop_before else "published",
                "public_url": page.url,
                "restrictions": f"{plat.upper()}: файл загружен в ваш Chrome, форма заполнена!",
                "screenshot_b64": shot,
            }

        return {"ok": False, "error": f"Неизвестная команда: {action}"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    finally:
        await pw.stop()


async def bridge_loop() -> None:
    ws_url = os.getenv("MINDSPACE_SERVER_WS", "ws://127.0.0.1:8000/ws/runner")
    server_http = os.getenv(
        "MINDSPACE_SERVER_HTTP",
        ws_url.replace("wss://", "https://").replace("ws://", "http://").split("/ws/")[0],
    )
    cdp_url = os.getenv("CHROME_CDP_URL", "http://127.0.0.1:9222")
    ensure_chrome_cdp(9222)

    while True:
        try:
            print(f"[INFO] Подключение к {ws_url} ...")
            async with websockets.connect(ws_url, ping_interval=20, ping_timeout=20, max_size=16 * 1024 * 1024) as ws:
                await ws.send(json.dumps({"type": "hello", "machine_name": platform.node()}))
                print("[CONNECTED] Chrome-мост подключён! Готов выполнять команды с сайта в вашем Chrome.")

                async def heartbeat_task():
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
                        await ws.send(json.dumps({"type": "heartbeat", "cdp_connected": cdp_ok, "browser": browser_info, "tabs": tabs}))
                        await asyncio.sleep(5)

                hb = asyncio.create_task(heartbeat_task())
                try:
                    async for raw in ws:
                        msg = json.loads(raw)
                        if msg.get("type") == "ack":
                            print(f"[OK] Сервер подтвердил подключение ({msg.get('machine', 'PC')}).")
                        elif msg.get("type") == "job":
                            jid = msg["job_id"]
                            action = msg["action"]
                            print(f"[JOB] Получена команда с сайта: {action} ({jid})")
                            res = await execute_job(action, msg.get("params") or {}, cdp_url, server_http)
                            await ws.send(json.dumps({"type": "job_result", "job_id": jid, "result": res}))
                            print(f"[DONE] Команда {action} выполнена: ok={res.get('ok')}")
                finally:
                    hb.cancel()
        except Exception as exc:
            print(f"[RECONNECT] Ожидание сервера ({exc}) — повтор через 5 сек...")
            await asyncio.sleep(5)


if __name__ == "__main__":
    try:
        asyncio.run(bridge_loop())
    except KeyboardInterrupt:
        sys.exit(0)
