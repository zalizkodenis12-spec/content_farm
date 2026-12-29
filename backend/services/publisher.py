from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

import httpx

from ..automation.playwright_agent import publish_video_via_playwright
from ..automation.runner_hub import ChromeBridgeHub
from ..config import DEFAULT_CDP_URL, MEDIA_DIR
from ..database import Database, utc_now_iso
from .video_factory import serialize_video_row


def serialize_publication_row(row: Any) -> dict[str, Any]:
    d = dict(row)
    return {
        "id": d["id"],
        "video_id": d["video_id"],
        "video_title": d.get("video_title", d["adapted_title"]),
        "video_slot": d.get("video_slot", 1),
        "platform": d["platform"],
        "account_handle": d["account_handle"],
        "adapted_title": d["adapted_title"],
        "adapted_description": d["adapted_description"],
        "hashtags": json.loads(d["hashtags_json"] or "[]"),
        "publish_mode": d["publish_mode"],
        "status": d["status"],
        "visibility": d["visibility"],
        "restrictions": d["restrictions"] or "",
        "public_url": d["public_url"] or "",
        "external_post_id": d["external_post_id"] or "",
        "screenshot_url": f"/api/shots/{d['screenshot_file']}" if d.get("screenshot_file") else None,
        "boost": json.loads(d.get("boost_json") or "{}"),
        "compliance_ok": bool(d["compliance_ok"]),
        "published_at": d["published_at"],
        "verified_at": d["verified_at"],
        "views": int(d["views"] or 0),
        "likes": int(d["likes"] or 0),
        "comments": int(d["comments"] or 0),
        "shares": int(d["shares"] or 0),
        "saves": int(d["saves"] or 0),
        "follower_delta": int(d["follower_delta"] or 0),
        "completion_rate": float(d["completion_rate"] or 0.0),
        "window_hours": int(d["window_hours"] or 48),
        "measured_at": d["measured_at"],
    }


def _publish_via_webhook(webhook_url: str, payload: dict[str, Any]) -> tuple[bool, str, str]:
    try:
        with httpx.Client(timeout=12.0) as client:
            resp = client.post(webhook_url, json=payload)
            if 200 <= resp.status_code < 300:
                body = resp.json() if "application/json" in resp.headers.get("content-type", "") else {}
                return True, body.get("public_url", ""), str(body.get("id", f"wh-{uuid.uuid4().hex[:8]}"))
            return False, "", f"Webhook HTTP {resp.status_code}"
    except Exception as exc:
        return False, "", f"Webhook error: {exc}"


def _publish_to_youtube_api(token: str, video_path: Path, title: str, description: str) -> tuple[bool, str, str]:
    if not video_path.is_file():
        return False, "", "MP4 файл не найден"
    try:
        meta = {
            "snippet": {"title": title[:95], "description": description[:4500], "categoryId": "22"},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
        }
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4",
            "X-Upload-Content-Length": str(video_path.stat().st_size),
        }
        with httpx.Client(timeout=30.0) as client:
            init = client.post(
                "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                headers=headers,
                json=meta,
            )
            if init.status_code not in (200, 201) or "location" not in init.headers:
                return False, "", f"YouTube init HTTP {init.status_code}"
            up = client.put(init.headers["location"], headers={"Content-Type": "video/mp4"}, content=video_path.read_bytes())
            if up.status_code in (200, 201):
                vid = up.json().get("id", "")
                return True, f"https://www.youtube.com/shorts/{vid}", vid
            return False, "", f"YouTube upload HTTP {up.status_code}"
    except Exception as exc:
        return False, "", f"YouTube API error: {exc}"


async def publish_videos_async(
    db: Database,
    video_ids: list[str] | None = None,
    platforms: list[str] | None = None,
    mode: str = "playwright_live",
    boost_override: dict[str, Any] | None = None,
    account_ids: dict[str, str] | None = None,
    bridge_hub: ChromeBridgeHub | None = None,
) -> list[dict[str, Any]]:
    """
    Publish real videos — ZERO fabricated view numbers, ZERO fake URLs.
    Supports:
      - Remote PC Chrome Bridge over WebSocket (when deployed on Render!)
      - Local visible Chrome CDP via Playwright
      - Official API / Webhook / Sandbox Draft
    """
    settings = db.get_settings()
    cdp_url = str(settings.get("cdp_url") or DEFAULT_CDP_URL)
    target_platforms = platforms or ["tiktok", "instagram", "youtube"]
    acc_overrides = account_ids or {}
    now = utc_now_iso()

    with db.connect() as conn:
        all_accounts = [dict(r) for r in conn.execute("SELECT * FROM accounts ORDER BY is_active DESC, updated_at DESC").fetchall()]
        accounts_by_id = {a["id"]: a for a in all_accounts}
        active_by_platform: dict[str, dict[str, Any]] = {}
        for a in all_accounts:
            if a["platform"] not in active_by_platform:
                active_by_platform[a["platform"]] = a

        if video_ids:
            placeholders = ",".join("?" for _ in video_ids)
            video_rows = conn.execute(
                f"SELECT * FROM videos WHERE id IN ({placeholders}) ORDER BY slot_number ASC",
                video_ids,
            ).fetchall()
        else:
            video_rows = conn.execute("SELECT * FROM videos ORDER BY slot_number ASC").fetchall()

    videos = [serialize_video_row(r) for r in video_rows]
    results: list[dict[str, Any]] = []

    for vid in videos:
        for plat in target_platforms:
            acc = accounts_by_id.get(acc_overrides.get(plat, "")) or active_by_platform.get(plat) or {"id": "", "handle": "(аккаунт не указан)"}
            adapt = vid["adaptations"].get(plat, {})
            adapted_title = adapt.get("title") or vid["title"]
            adapted_desc = adapt.get("description") or vid["description"]
            hashtags = list(adapt.get("hashtags") or vid["hashtags"])

            boost = {
                "allow_comments": True,
                "allow_duet": True,
                "allow_stitch": True,
                "stop_before_publish": bool(settings.get("stop_before_publish", True)),
                "tiktok_boost_tag": settings.get("tiktok_boost_tag", "#CreatorSearchInsights"),
                **(vid.get("boost") or {}),
                **(boost_override or {}),
            }

            if plat == "tiktok" and boost.get("tiktok_boost_tag"):
                tag = str(boost["tiktok_boost_tag"]).strip()
                if tag and tag not in hashtags:
                    hashtags.append(tag)
                if tag and tag not in adapted_desc:
                    adapted_desc = f"{adapted_desc} {tag}".strip()

            effective_mode = mode
            if mode == "auto":
                if bridge_hub and bridge_hub.is_connected():
                    effective_mode = "playwright_live"
                elif settings.get("publish_webhook_url"):
                    effective_mode = "webhook"
                elif not bool(settings.get("dry_run", True)):
                    effective_mode = "playwright_live"
                else:
                    effective_mode = "sandbox"

            pub_id = f"pub-{vid['id']}-{plat}"
            status = "draft"
            visibility = "pending"
            restrictions = ""
            screenshot_file = ""
            public_url = ""
            ext_id = ""

            if effective_mode == "playwright_live":
                # Prefer connected PC Chrome Bridge when deployed on Render!
                if bridge_hub and bridge_hub.is_connected():
                    pw_res = await bridge_hub.dispatch_job(
                        "publish_live",
                        {
                            "platform": plat,
                            "video_url": vid.get("video_url") or "",
                            "title": adapted_title,
                            "caption": adapted_desc,
                            "hashtags": hashtags,
                            "allow_comments": bool(boost.get("allow_comments", True)),
                            "allow_duet": bool(boost.get("allow_duet", True)),
                            "allow_stitch": bool(boost.get("allow_stitch", True)),
                            "stop_before_publish": bool(boost.get("stop_before_publish", True)),
                        },
                        timeout=120.0,
                    )
                else:
                    pw_res = await publish_video_via_playwright(
                        db=db,
                        video=vid,
                        platform=plat,
                        caption=adapted_desc,
                        title=adapted_title,
                        boost_settings=boost,
                        cdp_url=cdp_url,
                    )

                screenshot_file = pw_res.get("screenshot_file", "")
                if pw_res.get("ok"):
                    status = pw_res.get("status", "ready_for_click")
                    public_url = pw_res.get("public_url") or ""
                    restrictions = pw_res.get("restrictions", "")
                    visibility = "public" if status == "published" else "pending"
                else:
                    status = "failed"
                    visibility = "pending"
                    err_txt = pw_res.get("error", "Ошибка Playwright")
                    if "Executable doesn't exist" in err_txt or "chrome-linux" in err_txt:
                        err_txt = "Установите расширение MindSpaseAi для Chrome (вкладка «Браузер LIVE» → Расширение Chrome .zip) и откройте сайт, чтобы значок стал ON."
                    restrictions = err_txt

            elif effective_mode == "live_api":
                vfile = str(vid.get("video_file") or "").strip()
                mp4_path = MEDIA_DIR / Path(vfile).name if vfile else Path("")
                if plat == "youtube" and settings.get("youtube_access_token"):
                    ok, url, ext = _publish_to_youtube_api(settings["youtube_access_token"], mp4_path, adapted_title, adapted_desc)
                    if ok:
                        status, visibility, public_url, ext_id = "published", "public", url, ext
                    else:
                        status, restrictions = "failed", ext
                else:
                    status = "draft"
                    restrictions = "API-токен площадки не задан — переключитесь на Playwright LIVE (Chrome-Мост)."

            elif effective_mode == "webhook" and settings.get("publish_webhook_url"):
                ok, url, ext = _publish_via_webhook(
                    settings["publish_webhook_url"],
                    {
                        "video_id": vid["id"],
                        "platform": plat,
                        "account_handle": acc["handle"],
                        "title": adapted_title,
                        "description": adapted_desc,
                        "hashtags": hashtags,
                        "boost": boost,
                        "video_file": vid["video_file"],
                    },
                )
                if ok:
                    status, visibility, public_url, ext_id = "published", "public", url, ext
                else:
                    status, restrictions = "failed", ext

            else:  # sandbox / draft preparation (honest 0 views, ready for user to upload or link)
                status = "draft"
                visibility = "pending"
                restrictions = "Подготовлен черновик с текстом и хештегами. Подключите Chrome-Мост для автозаливки или вставьте ссылку после публикации."

            with db.connect() as conn:
                existing = conn.execute(
                    "SELECT views, likes, comments, shares, saves, follower_delta, completion_rate, measured_at, public_url FROM publications WHERE id = ?",
                    (pub_id,),
                ).fetchone()
                # Preserve real user-entered metrics if already recorded; NEVER fabricate fake views!
                views = int(existing["views"]) if existing else 0
                likes = int(existing["likes"]) if existing else 0
                comments = int(existing["comments"]) if existing else 0
                shares = int(existing["shares"]) if existing else 0
                saves = int(existing["saves"]) if existing else 0
                f_delta = int(existing["follower_delta"]) if existing else 0
                comp_rate = float(existing["completion_rate"]) if existing else 0.0
                measured_at = existing["measured_at"] if existing else None
                if not public_url and existing and existing["public_url"]:
                    public_url = existing["public_url"]

                conn.execute(
                    """
                    INSERT INTO publications (
                        id, video_id, platform, account_handle, adapted_title, adapted_description,
                        hashtags_json, publish_mode, status, visibility, restrictions,
                        public_url, external_post_id, screenshot_file, boost_json, compliance_ok,
                        published_at, verified_at, views, likes, comments, shares, saves,
                        follower_delta, completion_rate, window_hours, measured_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(video_id, platform) DO UPDATE SET
                        account_handle=excluded.account_handle,
                        adapted_title=excluded.adapted_title,
                        adapted_description=excluded.adapted_description,
                        hashtags_json=excluded.hashtags_json,
                        publish_mode=excluded.publish_mode,
                        status=excluded.status,
                        visibility=excluded.visibility,
                        restrictions=excluded.restrictions,
                        public_url=excluded.public_url,
                        external_post_id=excluded.external_post_id,
                        screenshot_file=excluded.screenshot_file,
                        boost_json=excluded.boost_json,
                        published_at=excluded.published_at
                    """,
                    (
                        pub_id, vid["id"], plat, acc["handle"], adapted_title, adapted_desc,
                        json.dumps(hashtags, ensure_ascii=False), effective_mode, status, visibility,
                        restrictions, public_url, ext_id, screenshot_file, json.dumps(boost, ensure_ascii=False),
                        1, now, now if visibility == "public" else None,
                        views, likes, comments, shares, saves, f_delta, comp_rate,
                        int(settings.get("comparison_window_hours", 48)), measured_at,
                    ),
                )
                row = conn.execute(
                    """
                    SELECT p.*, v.title AS video_title, v.slot_number AS video_slot
                    FROM publications p JOIN videos v ON v.id = p.video_id
                    WHERE p.id = ?
                    """,
                    (pub_id,),
                ).fetchone()
                results.append(serialize_publication_row(row))

    db.log("publisher", f"Обработано {len(results)} публикаций (режим: {mode}).", "info")
    return results


def verify_publications_visibility(db: Database, live_http_check: bool = True) -> list[dict[str, Any]]:
    """Actually verify each publication's real public URL via HTTP HEAD/GET (no fake 'public' if URL is empty!)."""
    now = utc_now_iso()
    updated: list[dict[str, Any]] = []
    with db.connect() as conn:
        rows = conn.execute(
            """
            SELECT p.*, v.title AS video_title, v.slot_number AS video_slot
            FROM publications p JOIN videos v ON v.id = p.video_id
            ORDER BY v.slot_number ASC, p.platform ASC
            """
        ).fetchall()

        for row in rows:
            pub = dict(row)
            url = (pub.get("public_url") or "").strip()
            if not url.startswith(("http://", "https://")):
                vis = "pending"
                restrictions = "Публичная ссылка ещё не указана."
            elif live_http_check:
                try:
                    with httpx.Client(timeout=6.0, follow_redirects=True) as client:
                        r = client.get(url, headers={"User-Agent": "Mozilla/5.0"})
                        if r.status_code < 400:
                            vis = "public"
                            restrictions = f"Ссылка доступна (HTTP {r.status_code})."
                        else:
                            vis = "limited"
                            restrictions = f"Площадка вернула HTTP {r.status_code} — проверьте видимость."
                except Exception as exc:
                    vis = "pending"
                    restrictions = f"Не удалось проверить ссылку: {exc}"
            else:
                vis = "public"
                restrictions = "Ссылка сохранена."

            conn.execute(
                "UPDATE publications SET visibility = ?, restrictions = ?, verified_at = ? WHERE id = ?",
                (vis, restrictions, now, pub["id"]),
            )
            fresh = conn.execute(
                """
                SELECT p.*, v.title AS video_title, v.slot_number AS video_slot
                FROM publications p JOIN videos v ON v.id = p.video_id
                WHERE p.id = ?
                """,
                (pub["id"],),
            ).fetchone()
            updated.append(serialize_publication_row(fresh))

    db.log("verifier", f"Проверена реальная видимость {len(updated)} публикаций.", "success")
    return updated
