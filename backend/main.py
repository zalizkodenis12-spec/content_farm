from __future__ import annotations

import json
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

from .automation.cdp_manager import check_cdp_status, launch_live_chrome
from .automation.playwright_agent import (
    capture_active_tab_screenshot,
    launch_google_flow_prompt,
    open_url_and_capture,
    parse_human_count,
    run_google_flow_sequence,
    scrape_competitors_live,
)
from .automation.runner_hub import ChromeBridgeHub, build_chrome_extension_zip, build_connector_zip
from .config import DEFAULT_CDP_URL, FRONTEND_DIST, MEDIA_DIR, SHOTS_DIR, UPLOADS_DIR
from .database import Database, utc_now_iso
from .models import (
    AccountCreate,
    AccountUpdate,
    BrowserLaunchRequest,
    BrowserNavigateRequest,
    CompetitorAuthorCreate,
    CompetitorPostCreate,
    CreateCustomVideoRequest,
    FlowPlanRequest,
    FlowPromptRequest,
    FlowSequenceRequest,
    GenerateVideosRequest,
    ImportUrlRequest,
    LiveScrapeRequest,
    MetricsUpdateRequest,
    PublicationUpdateRequest,
    PublishRequest,
    SettingsUpdateRequest,
    VideoUpdateRequest,
    WorkspaceStateUpdate,
)
from .services.analytics import compute_metrics_summary, export_markdown_report
from .services.analyzer import analyze_competitors
from .services.collector import recompute_author_outliers
from .services.flow_planner import VISUAL_STYLES, generate_flow_scenes
from .services.live_scraper import import_real_url_via_oembed, scrape_youtube_live_http
from .services.publisher import (
    publish_videos_async,
    serialize_publication_row,
    verify_publications_visibility,
)
from .services.video_factory import (
    AVAILABLE_MUSIC_TRACKS,
    AVAILABLE_VOICES,
    build_platform_adaptations,
    create_custom_video,
    generate_three_videos,
    normalize_four_hashtags,
    render_vertical_short_mp4,
    serialize_video_row,
    synthesize_voice_preview_bytes,
)


def create_app(db_instance: Database | None = None) -> FastAPI:
    db = db_instance or Database()
    bridge_hub = ChromeBridgeHub()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        # ZERO fake seed auto-bootstrap — database holds ONLY 100% real scraped/created data!
        yield

    app = FastAPI(
        title="MindSpace AI — Social Agent (TikTok, Instagram, YouTube)",
        version="4.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ---- HEALTH & OVERVIEW ----
    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "service": "mindspace-ai-agent-v4", "time": utc_now_iso()}

    @app.get("/api/overview")
    async def get_overview() -> dict[str, Any]:
        settings = db.get_settings()
        analysis = analyze_competitors(db)
        metrics = compute_metrics_summary(db)
        cdp = await check_cdp_status(str(settings.get("cdp_url") or DEFAULT_CDP_URL))
        remote = bridge_hub.status()

        with db.connect() as conn:
            accounts = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM accounts ORDER BY platform ASC, is_active DESC, created_at ASC"
                ).fetchall()
            ]
            videos_count = conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0]
            pubs_count = conn.execute("SELECT COUNT(*) FROM publications").fetchone()[0]
            verified_count = conn.execute("SELECT COUNT(*) FROM publications WHERE visibility = 'public'").fetchone()[0]

        safe_settings = {
            "niche": settings["niche"],
            "dry_run": settings["dry_run"],
            "outlier_threshold": settings["outlier_threshold"],
            "comparison_window_hours": settings["comparison_window_hours"],
            "cdp_url": settings.get("cdp_url", DEFAULT_CDP_URL),
            "stop_before_publish": bool(settings.get("stop_before_publish", True)),
            "tiktok_boost_tag": settings.get("tiktok_boost_tag", "#CreatorSearchInsights"),
            "has_openai_key": bool(settings.get("openai_api_key")),
            "has_gemini_key": bool(settings.get("gemini_api_key")),
            "has_webhook": bool(settings.get("publish_webhook_url")),
        }

        return {
            "niche": settings["niche"],
            "dry_run": settings["dry_run"],
            "browser": {
                "cdp_connected": cdp["connected"] or remote["cdp_connected"],
                "local_cdp": cdp,
                "remote_runner": remote,
            },
            "accounts": accounts,
            "pipeline": {
                "accounts_ready": len(accounts),
                "competitors_collected": analysis["total_authors"],
                "competitor_posts": analysis["total_posts"],
                "outliers_detected": analysis["outlier_count"],
                "videos_created": videos_count,
                "publications_count": pubs_count,
                "publications_verified": verified_count,
                "super_result_achieved": metrics["super_result"]["achieved"],
            },
            "metrics_totals": {
                "views": metrics["total_views"],
                "reactions": metrics["total_reactions"],
                "follower_delta": metrics["total_follower_delta"],
                "measured_at": metrics["measured_at"],
            },
            "super_result": metrics["super_result"],
            "settings": safe_settings,
            "logs": db.get_logs(25),
            "runs": db.get_runs(15),
        }

    # ---- PERSISTENT WORKSPACE MEMORY + CLOUD SNAPSHOT AUTO-RESTORE ----
    @app.get("/api/workspace/state")
    def get_workspace_state() -> dict[str, Any]:
        return {"state": db.get_workspace_state()}

    @app.put("/api/workspace/state")
    def put_workspace_state(payload: WorkspaceStateUpdate) -> dict[str, Any]:
        return {"state": db.save_workspace_state(payload.state)}

    @app.get("/api/state/snapshot")
    def get_state_snapshot() -> dict[str, Any]:
        """Export full non-secret workspace state so browser localStorage survives Render free-tier restarts."""
        with db.connect() as conn:
            accounts = [dict(r) for r in conn.execute("SELECT * FROM accounts").fetchall()]
            authors = [dict(r) for r in conn.execute("SELECT * FROM competitor_authors LIMIT 120").fetchall()]
            posts = [dict(r) for r in conn.execute("SELECT * FROM competitor_posts LIMIT 200").fetchall()]
            videos = [dict(r) for r in conn.execute("SELECT * FROM videos LIMIT 40").fetchall()]
            pubs = [dict(r) for r in conn.execute("SELECT * FROM publications LIMIT 120").fetchall()]
        safe_settings = {
            k: v
            for k, v in db.get_settings().items()
            if not any(s in k for s in ("key", "token"))
        }
        return {
            "version": 1,
            "saved_at": utc_now_iso(),
            "accounts": accounts,
            "competitor_authors": authors,
            "competitor_posts": posts,
            "videos": videos,
            "publications": pubs,
            "settings": safe_settings,
            "workspace_state": db.get_workspace_state(),
        }

    @app.post("/api/state/restore")
    def restore_state_snapshot(payload: dict[str, Any]) -> dict[str, Any]:
        """Restore saved browser snapshot into SQLite after Render ephemeral restart (idempotent)."""
        restored = {"accounts": 0, "authors": 0, "posts": 0, "videos": 0, "publications": 0}
        with db.connect() as conn:
            for a in payload.get("accounts") or []:
                if not isinstance(a, dict) or not a.get("id") or a.get("platform") not in ("tiktok", "instagram", "youtube"):
                    continue
                conn.execute(
                    """
                    INSERT OR IGNORE INTO accounts (
                        id, platform, handle, display_name, profile_url, niche, bio,
                        chrome_profile, status, health_status, restriction_note, last_checked_at,
                        is_active, followers, baseline_followers, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        a["id"], a["platform"], a.get("handle", ""), a.get("display_name", ""),
                        a.get("profile_url", ""), a.get("niche", ""), a.get("bio", ""),
                        a.get("chrome_profile", "default"), a.get("status", "connected"),
                        a.get("health_status", "active"), a.get("restriction_note", ""),
                        a.get("last_checked_at"), int(a.get("is_active", 0)),
                        int(a.get("followers", 0)), int(a.get("baseline_followers", 0)),
                        a.get("created_at") or utc_now_iso(), a.get("updated_at") or utc_now_iso(),
                    ),
                )
                restored["accounts"] += 1

            for au in payload.get("competitor_authors") or []:
                if not isinstance(au, dict) or not au.get("id") or au.get("source") == "open_public_index":
                    continue
                conn.execute(
                    """
                    INSERT OR IGNORE INTO competitor_authors (
                        id, platform, handle, display_name, profile_url, niche_subtopic,
                        followers, avg_views, median_views, source, collected_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        au["id"], au.get("platform", "youtube"), au.get("handle", "@creator"),
                        au.get("display_name", ""), au.get("profile_url", ""), au.get("niche_subtopic", ""),
                        int(au.get("followers", 0)), int(au.get("avg_views", 0)),
                        max(1, int(au.get("median_views", 1))), au.get("source", "restored"),
                        au.get("collected_at") or utc_now_iso(),
                    ),
                )
                restored["authors"] += 1

            for p in payload.get("competitor_posts") or []:
                if not isinstance(p, dict) or not p.get("id") or int(p.get("duration_sec", 30)) > 60:
                    continue
                conn.execute(
                    """
                    INSERT OR IGNORE INTO competitor_posts (
                        id, author_id, platform, title, url, topic, format, hook_text,
                        delivery_style, duration_sec, views, likes, comments, shares, saves,
                        engagement_rate, author_median_views, outlier_ratio, is_outlier, published_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        p["id"], p.get("author_id", ""), p.get("platform", "youtube"),
                        p.get("title", ""), p.get("url", ""), p.get("topic", ""), p.get("format", ""),
                        p.get("hook_text", ""), p.get("delivery_style", ""), int(p.get("duration_sec", 30)),
                        int(p.get("views", 0)), int(p.get("likes", 0)), int(p.get("comments", 0)),
                        int(p.get("shares", 0)), int(p.get("saves", 0)), float(p.get("engagement_rate", 0.0)),
                        max(1, int(p.get("author_median_views", 1))), float(p.get("outlier_ratio", 1.0)),
                        int(p.get("is_outlier", 0)), p.get("published_at") or utc_now_iso(),
                    ),
                )
                restored["posts"] += 1

            for v in payload.get("videos") or []:
                if not isinstance(v, dict) or not v.get("id"):
                    continue
                conn.execute(
                    """
                    INSERT OR IGNORE INTO videos (
                        id, slot_number, title, topic, format, hook, script, description,
                        hashtags_json, subtitles_srt, duration_sec, audio_track,
                        compliance_json, adaptations_json, inspired_by_json,
                        video_file, srt_file, status, style, voice, music_mode, music_track,
                        custom_music_file, music_volume, subtitle_style, resolution, custom_prompt,
                        source_clips_json, boost_json, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        v["id"], int(v.get("slot_number", 1)), v.get("title", ""), v.get("topic", ""),
                        v.get("format", ""), v.get("hook", ""), v.get("script", ""), v.get("description", ""),
                        v.get("hashtags_json", "[]"), v.get("subtitles_srt", ""), int(v.get("duration_sec", 20)),
                        v.get("audio_track", ""), v.get("compliance_json", "{}"), v.get("adaptations_json", "{}"),
                        v.get("inspired_by_json", "[]"), v.get("video_file"), v.get("srt_file"),
                        v.get("status", "ready"), v.get("style", "story_2d"), v.get("voice", "en-US-BrianMultilingualNeural"),
                        v.get("music_mode", "replace_builtin"), v.get("music_track", "calm_432hz"),
                        v.get("custom_music_file", ""), float(v.get("music_volume", 0.22)),
                        v.get("subtitle_style", "capcut_pop"), v.get("resolution", "hd_720"),
                        v.get("custom_prompt", ""), v.get("source_clips_json", "[]"), v.get("boost_json", "{}"),
                        v.get("created_at") or utc_now_iso(), v.get("updated_at") or utc_now_iso(),
                    ),
                )
                restored["videos"] += 1

            for pb in payload.get("publications") or []:
                if not isinstance(pb, dict) or not pb.get("id"):
                    continue
                conn.execute(
                    """
                    INSERT OR IGNORE INTO publications (
                        id, video_id, platform, account_handle, adapted_title, adapted_description,
                        hashtags_json, publish_mode, status, visibility, restrictions, public_url,
                        external_post_id, screenshot_file, boost_json, compliance_ok, published_at,
                        verified_at, views, likes, comments, shares, saves, follower_delta,
                        completion_rate, window_hours, measured_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pb["id"], pb.get("video_id", ""), pb.get("platform", "tiktok"),
                        pb.get("account_handle", ""), pb.get("adapted_title", ""), pb.get("adapted_description", ""),
                        pb.get("hashtags_json", "[]"), pb.get("publish_mode", "sandbox"), pb.get("status", "draft"),
                        pb.get("visibility", "pending"), pb.get("restrictions", ""), pb.get("public_url", ""),
                        pb.get("external_post_id", ""), pb.get("screenshot_file", ""), pb.get("boost_json", "{}"),
                        int(pb.get("compliance_ok", 1)), pb.get("published_at"), pb.get("verified_at"),
                        int(pb.get("views", 0)), int(pb.get("likes", 0)), int(pb.get("comments", 0)),
                        int(pb.get("shares", 0)), int(pb.get("saves", 0)), int(pb.get("follower_delta", 0)),
                        float(pb.get("completion_rate", 0.0)), int(pb.get("window_hours", 48)), pb.get("measured_at"),
                    ),
                )
                restored["publications"] += 1

        if isinstance(payload.get("workspace_state"), dict):
            db.save_workspace_state(payload["workspace_state"])
        if isinstance(payload.get("settings"), dict):
            safe_patch = {k: v for k, v in payload["settings"].items() if not any(s in k for s in ("key", "token"))}
            if safe_patch:
                db.update_settings(safe_patch)
        return {"ok": True, "restored": restored}

    # ---- ACCOUNTS (TikTok, Instagram, YouTube — unlimited real accounts) ----
    @app.get("/api/accounts")
    def list_accounts() -> list[dict[str, Any]]:
        with db.connect() as conn:
            return [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM accounts ORDER BY platform ASC, is_active DESC, created_at ASC"
                ).fetchall()
            ]

    @app.post("/api/accounts")
    def create_account(payload: AccountCreate) -> dict[str, Any]:
        now = utc_now_iso()
        acc_id = f"acc-{payload.platform}-{uuid.uuid4().hex[:6]}"
        clean_handle = payload.handle.strip()
        profile_url = payload.profile_url.strip()
        if not profile_url:
            h = clean_handle.lstrip("@")
            if payload.platform == "tiktok":
                profile_url = f"https://www.tiktok.com/@{h}"
            elif payload.platform == "instagram":
                profile_url = f"https://www.instagram.com/{h}/"
            else:
                profile_url = f"https://www.youtube.com/@{h}"

        with db.connect() as conn:
            if payload.is_active:
                conn.execute("UPDATE accounts SET is_active = 0 WHERE platform = ?", (payload.platform,))
            conn.execute(
                """
                INSERT INTO accounts (
                    id, platform, handle, display_name, profile_url, niche, bio,
                    chrome_profile, status, health_status, restriction_note, last_checked_at,
                    is_active, followers, baseline_followers, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    acc_id, payload.platform, clean_handle, payload.display_name.strip(), profile_url,
                    payload.niche, payload.bio, payload.chrome_profile, payload.status,
                    "active", "", now, 1 if payload.is_active else 0,
                    payload.followers, payload.followers, now, now,
                ),
            )
            row = conn.execute("SELECT * FROM accounts WHERE id = ?", (acc_id,)).fetchone()
        db.log("accounts", f"Подключён аккаунт {payload.platform.upper()}: {clean_handle}", "success")
        return dict(row)

    @app.put("/api/accounts/{target}")
    def update_account(target: str, payload: AccountUpdate) -> dict[str, Any]:
        patch = {k: v for k, v in payload.model_dump().items() if v is not None}
        if not patch:
            raise HTTPException(status_code=400, detail="No fields to update")
        if "is_active" in patch:
            patch["is_active"] = 1 if patch["is_active"] else 0
        patch["updated_at"] = utc_now_iso()

        with db.connect() as conn:
            row = conn.execute("SELECT * FROM accounts WHERE id = ?", (target,)).fetchone()
            if not row and target in ("tiktok", "instagram", "youtube"):
                row = conn.execute("SELECT * FROM accounts WHERE platform = ? ORDER BY is_active DESC LIMIT 1", (target,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Account not found")
            acc_id = row["id"]
            if patch.get("is_active") == 1:
                conn.execute("UPDATE accounts SET is_active = 0 WHERE platform = ? AND id != ?", (row["platform"], acc_id))
            cols = ", ".join(f"{k} = ?" for k in patch)
            conn.execute(f"UPDATE accounts SET {cols} WHERE id = ?", (*patch.values(), acc_id))
            fresh = conn.execute("SELECT * FROM accounts WHERE id = ?", (acc_id,)).fetchone()
        return dict(fresh)

    @app.post("/api/accounts/{acc_id}/activate")
    def activate_account(acc_id: str) -> dict[str, Any]:
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM accounts WHERE id = ?", (acc_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Account not found")
            conn.execute("UPDATE accounts SET is_active = 0 WHERE platform = ?", (row["platform"],))
            conn.execute("UPDATE accounts SET is_active = 1, updated_at = ? WHERE id = ?", (utc_now_iso(), acc_id))
            fresh = conn.execute("SELECT * FROM accounts WHERE id = ?", (acc_id,)).fetchone()
        return dict(fresh)

    @app.delete("/api/accounts/{acc_id}")
    def delete_account(acc_id: str) -> dict[str, Any]:
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM accounts WHERE id = ?", (acc_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Account not found")
            conn.execute("DELETE FROM accounts WHERE id = ?", (acc_id,))
        return {"deleted": True, "id": acc_id}

    @app.post("/api/accounts/check-health")
    def check_accounts_health() -> dict[str, Any]:
        now = utc_now_iso()
        with db.connect() as conn:
            rows = conn.execute("SELECT * FROM accounts ORDER BY platform ASC").fetchall()
            updated = []
            for r in rows:
                d = dict(r)
                url = (d.get("profile_url") or "").strip()
                status = "active"
                note = "Профиль проверен"
                if url.startswith(("http://", "https://")):
                    try:
                        import httpx
                        resp = httpx.get(url, timeout=5.0, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"})
                        if resp.status_code < 400:
                            note = f"Профиль доступен (HTTP {resp.status_code})"
                        else:
                            status = "warning"
                            note = f"Площадка вернула HTTP {resp.status_code}"
                    except Exception:
                        note = "Сетевая проверка не завершена — проверьте вручную в Chrome"
                conn.execute(
                    "UPDATE accounts SET health_status = ?, restriction_note = ?, last_checked_at = ?, updated_at = ? WHERE id = ?",
                    (status, note, now, now, d["id"]),
                )
                updated.append(dict(conn.execute("SELECT * FROM accounts WHERE id = ?", (d["id"],)).fetchone()))
        return {"checked_at": now, "accounts": updated}

    # ---- LIVE BROWSER / PLAYWRIGHT CDP + REMOTE PC CHROME BRIDGE ----
    @app.get("/api/browser/status")
    async def browser_status() -> dict[str, Any]:
        settings = db.get_settings()
        local_cdp = await check_cdp_status(str(settings.get("cdp_url") or DEFAULT_CDP_URL))
        remote = bridge_hub.status()
        return {
            "connected": local_cdp["connected"] or remote["cdp_connected"],
            "local_cdp": local_cdp,
            "remote_runner": remote,
            "runs": db.get_runs(20),
            "logs": db.get_logs(35),
        }

    @app.post("/api/browser/launch")
    def browser_launch(payload: BrowserLaunchRequest) -> dict[str, Any]:
        if bridge_hub.is_connected():
            return {"ok": True, "message": "Chrome-Мост на вашем ПК уже подключён и работает!"}
        res = launch_live_chrome(port=payload.port, start_url=payload.start_url)
        if res.get("ok"):
            db.update_settings({"cdp_url": res["cdp_url"]})
            db.log("browser", f"Открыт Chrome (порт {payload.port})", "success")
        else:
            db.log("browser", res.get("error", "Запустите Chrome-Мост на ПК"), "warning")
        return res

    @app.post("/api/browser/navigate")
    async def browser_navigate(payload: BrowserNavigateRequest) -> dict[str, Any]:
        if bridge_hub.is_connected():
            res = await bridge_hub.dispatch_job("navigate", {"url": payload.url}, timeout=40.0)
            if res.get("ok"):
                db.log("browser", f"Открыта страница в Chrome ПК: {res.get('url', payload.url)}", "success", screenshot_file=res.get("screenshot_file", ""))
            return res
        settings = db.get_settings()
        cdp_status = await check_cdp_status(str(settings.get("cdp_url") or DEFAULT_CDP_URL))
        if not cdp_status.get("connected"):
            return {
                "ok": False,
                "error": "Chrome-Мост не подключён. Скачайте Chrome-Мост (.zip) выше и запустите Запустити_Chrome_Міст.bat на вашем ПК (расширение в браузер не нужно).",
            }
        return await open_url_and_capture(db, payload.url, cdp_url=str(settings.get("cdp_url") or DEFAULT_CDP_URL))

    @app.post("/api/browser/screenshot")
    async def browser_screenshot() -> dict[str, Any]:
        if bridge_hub.is_connected():
            return await bridge_hub.dispatch_job("screenshot", {}, timeout=25.0)
        settings = db.get_settings()
        cdp_status = await check_cdp_status(str(settings.get("cdp_url") or DEFAULT_CDP_URL))
        if not cdp_status.get("connected"):
            return {
                "ok": False,
                "error": "Chrome-Мост не подключён. Запустите Запустити_Chrome_Міст.bat на вашем ПК.",
            }
        return await capture_active_tab_screenshot(db, cdp_url=str(settings.get("cdp_url") or DEFAULT_CDP_URL))

    @app.post("/api/flow/plan")
    def plan_google_flow_scenes(payload: FlowPlanRequest) -> dict[str, Any]:
        """Split a short video into sequential 4-second clips with detailed Google Flow / Veo prompts."""
        settings = db.get_settings()
        plan = generate_flow_scenes(
            idea=payload.idea,
            topic=payload.topic,
            total_duration_sec=payload.total_duration_sec,
            clip_duration_sec=payload.clip_duration_sec,
            visual_style=payload.visual_style,
            settings=settings,
        )
        db.log(
            "veo_flow",
            f"Создана раскадровка Google Flow: {plan['clip_count']} сцен по {plan['clip_duration_sec']}с (итого {plan['total_duration_sec']}с).",
            "success",
        )
        return {**plan, "available_styles": [{"id": k, "label": v["label"]} for k, v in VISUAL_STYLES.items()]}

    @app.post("/api/browser/google-flow-sequence")
    async def browser_google_flow_sequence(payload: FlowSequenceRequest) -> dict[str, Any]:
        """Execute sequential 4-second Google Flow prompts one by one in connected Chrome."""
        total_timeout = max(60.0, len(payload.prompts) * (payload.delay_sec + 12.0))
        if bridge_hub.is_connected():
            res = await bridge_hub.dispatch_job(
                "google_flow_sequence",
                {"prompts": payload.prompts, "auto_submit": payload.auto_submit, "delay_sec": payload.delay_sec},
                timeout=total_timeout,
            )
            if res.get("ok"):
                db.log(
                    "veo_flow",
                    res.get("message", f"Отправлено {len(payload.prompts)} сцен по 4с в Google Flow (Chrome ПК)"),
                    "success",
                    screenshot_file=res.get("screenshot_file", ""),
                )
            return res
        settings = db.get_settings()
        cdp_status = await check_cdp_status(str(settings.get("cdp_url") or DEFAULT_CDP_URL))
        if not cdp_status.get("connected"):
            return {
                "ok": False,
                "error": "Chrome-Мост не подключён. Скачайте Chrome-Мост (.zip) выше и запустите Запустити_Chrome_Міст.bat на вашем ПК (расширение в браузер не нужно) — либо скопируйте готовые 4-секундные промпты вручную.",
            }
        return await run_google_flow_sequence(
            db,
            prompts=payload.prompts,
            auto_submit=payload.auto_submit,
            delay_sec=payload.delay_sec,
            cdp_url=str(settings.get("cdp_url") or DEFAULT_CDP_URL),
        )

    @app.post("/api/browser/google-flow")
    async def browser_google_flow(payload: FlowPromptRequest) -> dict[str, Any]:
        full_prompt = payload.prompt.strip()
        if bridge_hub.is_connected():
            res = await bridge_hub.dispatch_job("google_flow", {"prompt": full_prompt, "auto_submit": True}, timeout=45.0)
            if res.get("ok"):
                db.log("veo_flow", res.get("message", "Google Flow открыт в Chrome ПК"), "success", screenshot_file=res.get("screenshot_file", ""))
            return res
        settings = db.get_settings()
        cdp_status = await check_cdp_status(str(settings.get("cdp_url") or DEFAULT_CDP_URL))
        if not cdp_status.get("connected"):
            return {
                "ok": False,
                "error": "Chrome-Мост не подключён. Скачайте Chrome-Мост (.zip) и запустите Запустити_Chrome_Міст.bat на вашем ПК — расширение в браузер устанавливать не нужно.",
            }
        return await launch_google_flow_prompt(
            db, prompt=full_prompt, aspect_ratio=payload.aspect_ratio,
            cdp_url=str(settings.get("cdp_url") or DEFAULT_CDP_URL),
        )

    @app.get("/api/browser/extension.zip")
    def download_chrome_extension_zip(request: Request) -> Response:
        base_url = str(request.base_url).rstrip("/")
        # Respect Render HTTPS reverse proxy header
        proto = request.headers.get("x-forwarded-proto")
        if proto == "https" and base_url.startswith("http://"):
            base_url = "https://" + base_url[len("http://"):]
        data = build_chrome_extension_zip(base_url)
        return Response(
            content=data,
            media_type="application/zip",
            headers={"Content-Disposition": 'attachment; filename="MindSpaseAi_Chrome_Extension.zip"'},
        )

    @app.get("/api/browser/connector.zip")
    def download_chrome_bridge_zip(request: Request) -> Response:
        base_url = str(request.base_url).rstrip("/")
        proto = request.headers.get("x-forwarded-proto")
        if proto == "https" and base_url.startswith("http://"):
            base_url = "https://" + base_url[len("http://"):]
        data = build_connector_zip(base_url)
        return Response(
            content=data,
            media_type="application/zip",
            headers={"Content-Disposition": 'attachment; filename="MindSpaseAi_Chrome_Bridge.zip"'},
        )

    @app.websocket("/ws/runner")
    async def ws_runner(websocket: WebSocket):
        await websocket.accept()
        try:
            hello = await websocket.receive_json()
            machine = str(hello.get("machine_name") or hello.get("machine") or "Windows PC")
            await bridge_hub.register(websocket, machine)
            if "cdp_connected" in hello or "tabs" in hello:
                bridge_hub.update_heartbeat(
                    bool(hello.get("cdp_connected", False)),
                    str(hello.get("browser") or ""),
                    list(hello.get("tabs") or []),
                )
            await websocket.send_json({"type": "ack", "machine": machine})
            db.log("browser", f"Подключён локальный Chrome-Мост ({machine}).", "success")
            while True:
                msg = await websocket.receive_json()
                mtype = msg.get("type")
                if mtype == "heartbeat":
                    bridge_hub.update_heartbeat(
                        bool(msg.get("cdp_connected")),
                        str(msg.get("browser") or ""),
                        list(msg.get("tabs") or []),
                    )
                elif mtype == "job_result":
                    bridge_hub.resolve_job(str(msg.get("job_id") or ""), dict(msg.get("result") or {}))
        except (WebSocketDisconnect, Exception):
            pass
        finally:
            await bridge_hub.unregister(websocket)

    # ---- 100% REAL COMPETITORS SCRAPER (ZERO FAKE DATA!) ----
    @app.post("/api/competitors/scrape-live")
    async def run_live_scrape(payload: LiveScrapeRequest) -> dict[str, Any]:
        """
        100% REAL competitor scraping:
        - YouTube: ALWAYS works on Render AND locally via pure HTTP (`ytInitialData` + real Channel RSS)!
        - TikTok / Instagram: executes LIVE via connected PC Chrome Bridge (if on Render) or local Chrome Playwright!
        """
        total_scraped = 0
        errors: list[str] = []
        screenshots: list[str] = []

        # 1. Real YouTube HTTP scraper (fast, zero Chromium needed — works on Render 100%!)
        if "youtube" in payload.platforms:
            yt_res = await scrape_youtube_live_http(
                db=db,
                query=payload.query,
                max_results=payload.max_per_platform,
                enrich_channel_rss=True,
            )
            if yt_res.get("ok"):
                total_scraped += int(yt_res.get("scraped_count", 0))
            elif yt_res.get("error"):
                errors.append(str(yt_res["error"]))

        # 2. Real TikTok / Instagram scraping via connected Chrome Bridge OR local Playwright
        browser_plats = [p for p in payload.platforms if p in ("tiktok", "instagram")]
        if browser_plats:
            if bridge_hub.is_connected():
                rem = await bridge_hub.dispatch_job(
                    "scrape_live",
                    {"query": payload.query, "platforms": browser_plats, "max_per_platform": payload.max_per_platform},
                    timeout=70.0,
                )
                if rem.get("screenshot_url"):
                    screenshots.append(rem["screenshot_url"])
                if rem.get("ok"):
                    import asyncio
                    import re
                    from statistics import median
                    from urllib.parse import quote_plus, unquote
                    import httpx

                    now = utc_now_iso()
                    topic_label = payload.query.split()[0].capitalize()
                    raw_items = list(rem.get("items") or [])

                    # Deduplicate by canonical video URL & enrich TikTok titles via official oEmbed!
                    deduped: list[dict[str, Any]] = []
                    seen_urls: set[str] = set()
                    for it in raw_items:
                        u = str(it.get("url") or "").split("?")[0].strip()
                        if not u or u in seen_urls:
                            continue
                        seen_urls.add(u)
                        deduped.append({**it, "url": u})

                    async def _enrich_tt(client: httpx.AsyncClient, item: dict[str, Any]) -> None:
                        if item.get("platform") != "tiktok":
                            return
                        cur_t = str(item.get("title") or "").strip()
                        h = str(item.get("handle") or "").strip()
                        if not cur_t or cur_t.lower() == h.lower() or cur_t.startswith("@") or cur_t.lower() == "топовое в поиске":
                            try:
                                r = await client.get(f"https://www.tiktok.com/oembed?url={quote_plus(item['url'])}", timeout=6.0)
                                if r.status_code == 200:
                                    d = r.json()
                                    if d.get("title"):
                                        item["title"] = str(d["title"]).strip()[:120]
                                    if d.get("author_name"):
                                        item["display_name"] = str(d["author_name"]).strip()[:48]
                            except Exception:
                                pass

                    if deduped:
                        async with httpx.AsyncClient(timeout=8.0, headers={"User-Agent": "Mozilla/5.0"}) as hc:
                            await asyncio.gather(*[_enrich_tt(hc, it) for it in deduped[:16]])

                    parsed_views = [parse_human_count(str(it.get("views_raw") or "")) for it in deduped]
                    nonzero_views = [v for v in parsed_views if v > 0]
                    niche_med = max(int(median(nonzero_views)) if nonzero_views else 1000, 1)

                    with db.connect() as conn:
                        for it, views in zip(deduped, parsed_views):
                            plat = str(it.get("platform") or "tiktok")
                            handle = unquote(str(it.get("handle") or "@creator")).strip()[:28]
                            disp = str(it.get("display_name") or handle).strip()[:48]
                            title = str(it.get("title") or "").strip()
                            if not title or title.lower() == handle.lower():
                                title = f"{topic_label} · ролик {handle}"
                            slug = re.sub(r"[^a-zA-Z0-9а-яА-Я_.-]", "", handle.lstrip("@"))[:20] or uuid.uuid4().hex[:6]
                            aid = f"auth-{plat[:2]}-{slug}"
                            vid_m = re.search(r"/(?:video|reel|p)/([A-Za-z0-9_-]+)", it["url"])
                            pid = f"post-{plat[:2]}-{vid_m.group(1)[:20] if vid_m else uuid.uuid4().hex[:8]}"
                            prof_url = f"https://www.tiktok.com/{handle}" if plat == "tiktok" else f"https://www.instagram.com/{handle.lstrip('@')}/"
                            ratio = round(views / niche_med, 2) if views > 0 else 1.0

                            conn.execute(
                                """
                                INSERT INTO competitor_authors (
                                    id, platform, handle, display_name, profile_url, niche_subtopic,
                                    followers, avg_views, median_views, source, collected_at
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                ON CONFLICT(id) DO UPDATE SET
                                    display_name=excluded.display_name,
                                    avg_views=MAX(competitor_authors.avg_views, excluded.avg_views),
                                    median_views=MAX(competitor_authors.median_views, excluded.median_views),
                                    collected_at=excluded.collected_at
                                """,
                                (aid, plat, handle, disp, prof_url, topic_label, 0, views, niche_med, "chrome_extension_live", now),
                            )
                            conn.execute(
                                """
                                INSERT OR REPLACE INTO competitor_posts (
                                    id, author_id, platform, title, url, topic, format, hook_text,
                                    delivery_style, duration_sec, views, likes, comments, shares, saves,
                                    engagement_rate, author_median_views, outlier_ratio, is_outlier, published_at
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                """,
                                (
                                    pid, aid, plat, title[:120], it["url"], topic_label, f"{plat.capitalize()} LIVE",
                                    title[:120], "Реальный ролик из Chrome", 28, views, 0, 0, 0, 0, 0.0,
                                    niche_med, ratio, 1 if ratio >= 2.5 else 0, now,
                                ),
                            )
                            total_scraped += 1
                    recompute_author_outliers(db)
                else:
                    errors.append(str(rem.get("error") or "Ошибка Chrome-Моста"))
            else:
                settings = db.get_settings()
                cdp_status = await check_cdp_status(str(settings.get("cdp_url") or DEFAULT_CDP_URL))
                if cdp_status.get("connected"):
                    pw_res = await scrape_competitors_live(
                        db=db, query=payload.query, platforms=browser_plats,
                        max_per_platform=payload.max_per_platform, headless=payload.headless,
                        cdp_url=str(settings.get("cdp_url") or DEFAULT_CDP_URL),
                    )
                    total_scraped += int(pw_res.get("scraped_count", 0))
                    screenshots.extend(pw_res.get("screenshots") or [])
                    errors.extend(pw_res.get("errors") or [])
                else:
                    errors.append(
                        f"Для живого парсинга {', '.join(p.upper() for p in browser_plats)} подключите Chrome-Мост (вкладка «Браузер LIVE» → скачать .zip → запустить Запустити_Chrome_Міст.bat на ПК). YouTube работает сразу без браузера."
                    )

        analysis = analyze_competitors(db)
        return {
            "ok": total_scraped > 0 or not errors,
            "scraped_count": total_scraped,
            "outliers_total": analysis["outlier_count"],
            "screenshots": screenshots,
            "errors": errors,
            "analysis": analysis,
        }

    @app.post("/api/competitors/import-url")
    async def import_competitor_url(payload: ImportUrlRequest) -> dict[str, Any]:
        return await import_real_url_via_oembed(db, payload.url, topic=payload.topic, views=payload.views)

    @app.delete("/api/competitors")
    def clear_competitors() -> dict[str, Any]:
        with db.connect() as conn:
            conn.execute("DELETE FROM competitor_posts")
            conn.execute("DELETE FROM competitor_authors")
        return {"cleared": True}

    @app.get("/api/competitors")
    def list_competitors(
        platform: str = Query(default="all"),
        topic: str = Query(default="all"),
        outliers_only: bool = Query(default=False),
        search: str = Query(default=""),
        sort: str = Query(default="outlier_desc"),
    ) -> dict[str, Any]:
        order_map = {
            "outlier_desc": "p.outlier_ratio DESC, p.views DESC",
            "views_desc": "p.views DESC",
            "er_desc": "p.engagement_rate DESC",
            "duration_asc": "p.duration_sec ASC",
        }
        order_sql = order_map.get(sort, order_map["outlier_desc"])
        where: list[str] = []
        params: list[Any] = []
        if platform != "all":
            where.append("p.platform = ?")
            params.append(platform)
        if topic != "all":
            where.append("p.topic = ?")
            params.append(topic)
        if outliers_only:
            where.append("p.is_outlier = 1")
        if search.strip():
            like = f"%{search.strip()}%"
            where.append("(a.handle LIKE ? OR a.display_name LIKE ? OR p.title LIKE ? OR p.hook_text LIKE ? OR p.topic LIKE ?)")
            params.extend([like, like, like, like, like])

        where_sql = f"WHERE {' AND '.join(where)}" if where else ""
        with db.connect() as conn:
            authors = [dict(r) for r in conn.execute("SELECT * FROM competitor_authors ORDER BY avg_views DESC").fetchall()]
            posts = [
                dict(r)
                for r in conn.execute(
                    f"""
                    SELECT p.*, a.handle AS author_handle, a.display_name AS author_name,
                           a.followers AS author_followers, a.profile_url AS author_profile_url,
                           a.niche_subtopic
                    FROM competitor_posts p
                    JOIN competitor_authors a ON a.id = p.author_id
                    {where_sql}
                    ORDER BY {order_sql}
                    """,
                    params,
                ).fetchall()
            ]
        return {"authors": authors, "posts": posts, "analysis": analyze_competitors(db)}

    @app.post("/api/competitors/authors")
    def add_competitor_author(payload: CompetitorAuthorCreate) -> dict[str, Any]:
        author_id = f"auth-custom-{uuid.uuid4().hex[:8]}"
        now = utc_now_iso()
        with db.connect() as conn:
            conn.execute(
                """
                INSERT INTO competitor_authors (
                    id, platform, handle, display_name, profile_url, niche_subtopic,
                    followers, avg_views, median_views, source, collected_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    author_id, payload.platform, payload.handle, payload.display_name, payload.profile_url,
                    payload.niche_subtopic, payload.followers, payload.avg_views, payload.median_views,
                    payload.source, now,
                ),
            )
            row = conn.execute("SELECT * FROM competitor_authors WHERE id = ?", (author_id,)).fetchone()
        return dict(row)

    @app.post("/api/competitors/posts")
    def add_competitor_post(payload: CompetitorPostCreate) -> dict[str, Any]:
        post_id = f"post-custom-{uuid.uuid4().hex[:8]}"
        now = payload.published_at or utc_now_iso()
        with db.connect() as conn:
            author = conn.execute("SELECT * FROM competitor_authors WHERE id = ?", (payload.author_id,)).fetchone()
            if not author:
                raise HTTPException(status_code=404, detail="Author not found")
            med = max(int(author["median_views"] or 1), 1)
            ratio = round(payload.views / med, 2)
            er = round(((payload.likes + payload.comments + payload.shares + payload.saves) / max(payload.views, 1)) * 100, 2)
            conn.execute(
                """
                INSERT INTO competitor_posts (
                    id, author_id, platform, title, url, topic, format, hook_text,
                    delivery_style, duration_sec, views, likes, comments, shares, saves,
                    engagement_rate, author_median_views, outlier_ratio, is_outlier, published_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    post_id, payload.author_id, payload.platform, payload.title, payload.url, payload.topic,
                    payload.format, payload.hook_text, "Добавлено вручную", payload.duration_sec,
                    payload.views, payload.likes, payload.comments, payload.shares, payload.saves,
                    er, med, ratio, 1 if ratio >= 2.5 else 0, now,
                ),
            )
        recompute_author_outliers(db)
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM competitor_posts WHERE id = ?", (post_id,)).fetchone()
        return dict(row)

    # ---- VOICE PREVIEW (LIVE AUDITION FREE VOICES) ----
    @app.post("/api/studio/voice-preview")
    async def preview_studio_voice(payload: dict[str, Any]) -> Response:
        voice = str(payload.get("voice") or "en-US-BrianMultilingualNeural")
        text = str(payload.get("text") or "")
        mp3_bytes = await synthesize_voice_preview_bytes(voice, text)
        if not mp3_bytes:
            raise HTTPException(status_code=400, detail="Голос не выбран или временно недоступен")
        return Response(content=mp3_bytes, media_type="audio/mpeg")

    # ---- STUDIO OPTIONS & UPLOADS ----
    @app.get("/api/studio/options")
    def get_studio_options() -> dict[str, Any]:
        with db.connect() as conn:
            assets = [dict(r) for r in conn.execute("SELECT * FROM uploaded_assets ORDER BY created_at DESC").fetchall()]
        return {
            "voices": AVAILABLE_VOICES,
            "music_tracks": AVAILABLE_MUSIC_TRACKS,
            "styles": [
                {"id": "story_2d", "label": "2D-история (как тест.mp4 · товары / сторителлинг)"},
                {"id": "cartoon_story", "label": "Анимационный Story (пейзаж + боке)"},
                {"id": "mindful_motion", "label": "Motion-дизайн (живая волна голоса)"},
                {"id": "clip_montage", "label": "Нарезка и склейка своих клипов / Veo"},
                {"id": "minimal_cards", "label": "Карточки-инсайты"},
                {"id": "veo_ai", "label": "Google Veo / Flow AI"},
            ],
            "uploaded_assets": assets,
        }

    @app.post("/api/assets/upload")
    async def upload_asset(kind: str = Form(default="clip"), file: UploadFile = File(...)) -> dict[str, Any]:
        if kind not in ("clip", "music"):
            raise HTTPException(status_code=400, detail="kind must be clip or music")
        allowed_exts = {".mp4", ".mov", ".webm", ".mkv"} if kind == "clip" else {".mp3", ".wav", ".m4a", ".ogg", ".aac"}
        ext = Path(file.filename or "asset.bin").suffix.lower() or (".mp4" if kind == "clip" else ".mp3")
        if ext not in allowed_exts:
            raise HTTPException(status_code=400, detail=f"Unsupported file extension: {ext}")
        stored = f"{kind}_{uuid.uuid4().hex[:10]}{ext}"
        dest = UPLOADS_DIR / stored
        content = await file.read(150 * 1024 * 1024 + 1)
        if len(content) == 0:
            raise HTTPException(status_code=400, detail="Empty file")
        if len(content) > 150 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="File too large (max 150 MB)")
        dest.write_bytes(content)
        asset_id = f"ast-{uuid.uuid4().hex[:8]}"
        now = utc_now_iso()
        with db.connect() as conn:
            conn.execute(
                "INSERT INTO uploaded_assets (id, kind, original_name, stored_name, size_bytes, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (asset_id, kind, file.filename or stored, stored, len(content), now),
            )
            row = conn.execute("SELECT * FROM uploaded_assets WHERE id = ?", (asset_id,)).fetchone()
        return dict(row)

    # ---- AI VIDEO STUDIO ----
    @app.get("/api/videos")
    def list_videos() -> list[dict[str, Any]]:
        with db.connect() as conn:
            rows = conn.execute("SELECT * FROM videos ORDER BY slot_number ASC").fetchall()
        return [serialize_video_row(r) for r in rows]

    @app.post("/api/videos/generate")
    def create_videos(payload: GenerateVideosRequest) -> dict[str, Any]:
        videos = generate_three_videos(
            db,
            count=payload.count,
            render_mp4=payload.render_mp4,
            use_llm=payload.use_llm,
            style=payload.style,
            voice=payload.voice,
            music_mode=payload.music_mode,
            music_track=payload.music_track,
            music_volume=payload.music_volume,
            subtitle_style=payload.subtitle_style,
            resolution=payload.resolution,
            duration_sec=payload.duration_sec,
            use_tts=payload.use_tts,
        )
        return {"videos": videos, "count": len(videos)}

    @app.post("/api/videos/custom")
    def create_custom_video_route(payload: CreateCustomVideoRequest) -> dict[str, Any]:
        return create_custom_video(
            db=db,
            topic=payload.topic,
            custom_prompt=payload.custom_prompt,
            title=payload.title,
            style=payload.style,
            voice=payload.voice,
            music_mode=payload.music_mode,
            music_track=payload.music_track,
            custom_music_file=payload.custom_music_file or "",
            music_volume=payload.music_volume,
            subtitle_style=payload.subtitle_style,
            resolution=payload.resolution,
            duration_sec=payload.duration_sec,
            source_clips=payload.source_clips,
            hashtags_4=payload.hashtags_4,
            boost=payload.boost.model_dump(),
            render_mp4=payload.render_mp4,
            use_tts=True,
            use_llm=payload.use_llm,
        )

    @app.put("/api/videos/{video_id}")
    def update_video(video_id: str, payload: VideoUpdateRequest) -> dict[str, Any]:
        with db.connect() as conn:
            existing = conn.execute("SELECT * FROM videos WHERE id = ?", (video_id,)).fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="Video not found")
            cur = serialize_video_row(existing)
            title = payload.title if payload.title is not None else cur["title"]
            topic = payload.topic if payload.topic is not None else cur["topic"]
            hook = payload.hook if payload.hook is not None else cur["hook"]
            script = payload.script if payload.script is not None else cur["script"]
            description = payload.description if payload.description is not None else cur["description"]
            srt = payload.subtitles_srt if payload.subtitles_srt is not None else cur["subtitles_srt"]
            dur = payload.duration_sec if payload.duration_sec is not None else cur["duration_sec"]
            hashtags = normalize_four_hashtags(payload.hashtags if payload.hashtags is not None else cur["hashtags"], topic)
            style = payload.style if payload.style is not None else cur["style"]
            voice = payload.voice if payload.voice is not None else cur["voice"]
            music_mode = payload.music_mode if payload.music_mode is not None else cur["music_mode"]
            music_track = payload.music_track if payload.music_track is not None else cur["music_track"]
            custom_music_file = payload.custom_music_file if payload.custom_music_file is not None else cur["custom_music_file"]
            music_volume = payload.music_volume if payload.music_volume is not None else cur["music_volume"]
            subtitle_style = payload.subtitle_style if payload.subtitle_style is not None else cur["subtitle_style"]
            resolution = payload.resolution if payload.resolution is not None else cur["resolution"]
            custom_prompt = payload.custom_prompt if payload.custom_prompt is not None else cur["custom_prompt"]
            source_clips = payload.source_clips if payload.source_clips is not None else cur["source_clips"]
            boost = payload.boost.model_dump() if payload.boost is not None else cur["boost"]
            adaptations = payload.adaptations if payload.adaptations is not None else build_platform_adaptations(title, description, hashtags, dur, boost)

            conn.execute(
                """
                UPDATE videos
                SET title=?, topic=?, hook=?, script=?, description=?, subtitles_srt=?,
                    duration_sec=?, hashtags_json=?, adaptations_json=?,
                    style=?, voice=?, music_mode=?, music_track=?, custom_music_file=?,
                    music_volume=?, subtitle_style=?, resolution=?, custom_prompt=?,
                    source_clips_json=?, boost_json=?, updated_at=?
                WHERE id=?
                """,
                (
                    title, topic, hook, script, description, srt, dur,
                    json.dumps(hashtags, ensure_ascii=False),
                    json.dumps(adaptations, ensure_ascii=False),
                    style, voice, music_mode, music_track, custom_music_file,
                    music_volume, subtitle_style, resolution, custom_prompt,
                    json.dumps(source_clips, ensure_ascii=False),
                    json.dumps(boost, ensure_ascii=False),
                    utc_now_iso(), video_id,
                ),
            )
            fresh = conn.execute("SELECT * FROM videos WHERE id = ?", (video_id,)).fetchone()
        return serialize_video_row(fresh)

    @app.post("/api/videos/{video_id}/render")
    def rerender_video(video_id: str) -> dict[str, Any]:
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM videos WHERE id = ?", (video_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Video not found")
            v = serialize_video_row(row)
        mp4_name, srt_name, synced_srt, actual_dur = render_vertical_short_mp4(
            video_id=v["id"], title=v["title"], topic=v["topic"], hook=v["hook"],
            srt_text=v["subtitles_srt"], duration_sec=v["duration_sec"], slot_number=v["slot_number"],
            style=v["style"], voice=v["voice"], music_mode=v["music_mode"], music_track=v["music_track"],
            custom_music_file=v["custom_music_file"], music_volume=v["music_volume"],
            subtitle_style=v["subtitle_style"], resolution=v["resolution"], source_clips=v["source_clips"],
            use_tts=True,
        )
        with db.connect() as conn:
            conn.execute(
                "UPDATE videos SET video_file=?, srt_file=?, subtitles_srt=?, duration_sec=?, updated_at=? WHERE id=?",
                (mp4_name, srt_name, synced_srt, actual_dur, utc_now_iso(), video_id),
            )
            fresh = conn.execute("SELECT * FROM videos WHERE id = ?", (video_id,)).fetchone()
        return serialize_video_row(fresh)

    @app.delete("/api/videos/{video_id}")
    def delete_video(video_id: str) -> dict[str, Any]:
        with db.connect() as conn:
            conn.execute("DELETE FROM publications WHERE video_id = ?", (video_id,))
            res = conn.execute("DELETE FROM videos WHERE id = ?", (video_id,))
            if res.rowcount == 0:
                raise HTTPException(status_code=404, detail="Video not found")
        return {"deleted": True, "id": video_id}

    # ---- PUBLICATIONS ----
    @app.get("/api/publications")
    def list_publications() -> list[dict[str, Any]]:
        with db.connect() as conn:
            rows = conn.execute(
                """
                SELECT p.*, v.title AS video_title, v.slot_number AS video_slot
                FROM publications p JOIN videos v ON v.id = p.video_id
                ORDER BY v.slot_number ASC, p.platform ASC
                """
            ).fetchall()
        return [serialize_publication_row(r) for r in rows]

    @app.post("/api/publications/publish")
    async def run_publish(payload: PublishRequest) -> dict[str, Any]:
        with db.connect() as conn:
            v_count = conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0]
        if v_count == 0:
            raise HTTPException(status_code=400, detail="Сначала создайте хотя бы одно видео во вкладке «Студия».")
        boost_override: dict[str, Any] = {
            "allow_comments": payload.allow_comments,
            "allow_duet": payload.allow_duet,
            "allow_stitch": payload.allow_stitch,
        }
        if payload.stop_before_publish is not None:
            boost_override["stop_before_publish"] = payload.stop_before_publish
        if payload.tiktok_boost_tag is not None:
            boost_override["tiktok_boost_tag"] = payload.tiktok_boost_tag

        pubs = await publish_videos_async(
            db,
            video_ids=payload.video_ids or None,
            platforms=payload.platforms,
            mode=payload.mode,
            boost_override=boost_override,
            account_ids=payload.account_ids or None,
            bridge_hub=bridge_hub,
        )
        return {"publications": pubs, "count": len(pubs)}

    @app.post("/api/publications/verify")
    def run_verify(live_http_check: bool = Query(default=True)) -> dict[str, Any]:
        pubs = verify_publications_visibility(db, live_http_check=live_http_check)
        return {"publications": pubs, "verified_count": len(pubs)}

    @app.put("/api/publications/{pub_id}")
    def update_publication(pub_id: str, payload: PublicationUpdateRequest) -> dict[str, Any]:
        patch = {k: v for k, v in payload.model_dump().items() if v is not None}
        if not patch:
            raise HTTPException(status_code=400, detail="Nothing to update")
        cols = ", ".join(f"{k} = ?" for k in patch)
        with db.connect() as conn:
            res = conn.execute(f"UPDATE publications SET {cols} WHERE id = ?", (*patch.values(), pub_id))
            if res.rowcount == 0:
                raise HTTPException(status_code=404, detail="Publication not found")
            row = conn.execute(
                """
                SELECT p.*, v.title AS video_title, v.slot_number AS video_slot
                FROM publications p JOIN videos v ON v.id = p.video_id
                WHERE p.id = ?
                """,
                (pub_id,),
            ).fetchone()
        return serialize_publication_row(row)

    @app.put("/api/publications/{pub_id}/metrics")
    def update_publication_metrics(pub_id: str, payload: MetricsUpdateRequest) -> dict[str, Any]:
        now = utc_now_iso()
        with db.connect() as conn:
            existing = conn.execute("SELECT * FROM publications WHERE id = ?", (pub_id,)).fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="Publication not found")
            conn.execute(
                """
                UPDATE publications
                SET views=?, likes=?, comments=?, shares=?, saves=?,
                    follower_delta=?, completion_rate=?, window_hours=?, measured_at=?
                WHERE id=?
                """,
                (
                    payload.views, payload.likes, payload.comments, payload.shares, payload.saves,
                    payload.follower_delta, payload.completion_rate, payload.window_hours, now, pub_id,
                ),
            )
            conn.execute(
                """
                INSERT INTO metric_snapshots (
                    id, publication_id, platform, video_id, window_hours,
                    views, likes, comments, shares, saves, follower_delta,
                    completion_rate, measured_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"snap-{uuid.uuid4().hex[:10]}", pub_id, existing["platform"], existing["video_id"],
                    payload.window_hours, payload.views, payload.likes, payload.comments, payload.shares,
                    payload.saves, payload.follower_delta, payload.completion_rate, now,
                ),
            )
            total_gain = conn.execute(
                "SELECT COALESCE(SUM(follower_delta), 0) FROM publications WHERE platform = ?",
                (existing["platform"],),
            ).fetchone()[0]
            conn.execute(
                "UPDATE accounts SET followers = baseline_followers + ?, updated_at = ? WHERE platform = ? AND is_active = 1",
                (int(total_gain), now, existing["platform"]),
            )
            row = conn.execute(
                """
                SELECT p.*, v.title AS video_title, v.slot_number AS video_slot
                FROM publications p JOIN videos v ON v.id = p.video_id
                WHERE p.id = ?
                """,
                (pub_id,),
            ).fetchone()
        return serialize_publication_row(row)

    # ---- REAL FULL CYCLE (REAL YOUTUBE SCRAPE -> 3 REAL HD VIDEOS -> REAL DRAFT/PUBLISH) ----
    @app.post("/api/agent/run-full-cycle")
    async def run_full_agent_cycle(render_mp4: bool = Query(default=True), use_tts: bool = Query(default=True)) -> dict[str, Any]:
        settings = db.get_settings()
        query = str(settings.get("niche") or "психология тревожность дыхание")
        yt_res = await scrape_youtube_live_http(db, query=query, max_results=16, enrich_channel_rss=True)
        vids = generate_three_videos(db, count=3, render_mp4=render_mp4, use_llm=True, use_tts=use_tts)
        pubs = await publish_videos_async(
            db,
            video_ids=[v["id"] for v in vids],
            platforms=["tiktok", "instagram", "youtube"],
            mode="auto",
            bridge_hub=bridge_hub,
        )
        metrics = compute_metrics_summary(db)
        db.log(
            "autopilot",
            f"Реальный цикл завершён: спарсено {yt_res.get('scraped_count', 0)} YouTube видео → создано {len(vids)} HD видео → подготовлено {len(pubs)} постов.",
            "success",
        )
        return {
            "collected": yt_res,
            "videos_count": len(vids),
            "publications_count": len(pubs),
            "super_result": metrics["super_result"],
        }

    # ---- METRICS & DATA EXPORT ----
    @app.get("/api/metrics/summary")
    def get_metrics_summary() -> dict[str, Any]:
        return compute_metrics_summary(db)

    @app.get("/api/export/report.md")
    def download_markdown_report() -> PlainTextResponse:
        md = export_markdown_report(db)
        return PlainTextResponse(
            content=md,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="mindspace_report.md"'},
        )

    @app.get("/api/export/report.json")
    async def download_json_report() -> dict[str, Any]:
        return {
            "generated_at": utc_now_iso(),
            "overview": await get_overview(),
            "analysis": analyze_competitors(db),
            "videos": list_videos(),
            "publications": list_publications(),
            "metrics": compute_metrics_summary(db),
        }

    # ---- SETTINGS ----
    @app.get("/api/settings")
    def get_settings_api() -> dict[str, Any]:
        s = db.get_settings()
        return {
            "niche": s["niche"],
            "dry_run": s["dry_run"],
            "outlier_threshold": s["outlier_threshold"],
            "comparison_window_hours": s["comparison_window_hours"],
            "cdp_url": s.get("cdp_url", DEFAULT_CDP_URL),
            "stop_before_publish": bool(s.get("stop_before_publish", True)),
            "tiktok_boost_tag": s.get("tiktok_boost_tag", "#CreatorSearchInsights"),
            "instagram_boost_tag": s.get("instagram_boost_tag", "#reels"),
            "youtube_boost_tag": s.get("youtube_boost_tag", "#shorts"),
            "openai_api_key": "••••" + s["openai_api_key"][-4:] if s.get("openai_api_key") else "",
            "gemini_api_key": "••••" + s["gemini_api_key"][-4:] if s.get("gemini_api_key") else "",
            "youtube_api_key": "••••" + s["youtube_api_key"][-4:] if s.get("youtube_api_key") else "",
            "youtube_access_token": "••••" + s["youtube_access_token"][-4:] if s.get("youtube_access_token") else "",
            "tiktok_access_token": "••••" + s["tiktok_access_token"][-4:] if s.get("tiktok_access_token") else "",
            "instagram_access_token": "••••" + s["instagram_access_token"][-4:] if s.get("instagram_access_token") else "",
            "instagram_user_id": s.get("instagram_user_id", ""),
            "publish_webhook_url": s.get("publish_webhook_url", ""),
        }

    @app.put("/api/settings")
    def put_settings_api(payload: SettingsUpdateRequest) -> dict[str, Any]:
        patch = {}
        for k, v in payload.model_dump().items():
            if v is None:
                continue
            if isinstance(v, str) and v.startswith("••••"):
                continue
            patch[k] = v
        db.update_settings(patch)
        if "outlier_threshold" in patch:
            recompute_author_outliers(db, threshold=float(patch["outlier_threshold"]))
        return get_settings_api()

    # ---- MEDIA & SCREENSHOT FILES ----
    @app.get("/api/media/{filename}")
    def serve_media(filename: str) -> FileResponse:
        safe = Path(filename).name
        target = MEDIA_DIR / safe
        if not target.exists() or not target.is_file():
            raise HTTPException(status_code=404, detail="Media file not found")
        media_type = "video/mp4" if safe.endswith(".mp4") else "text/plain; charset=utf-8"
        return FileResponse(str(target), media_type=media_type, filename=safe)

    @app.get("/api/shots/{filename}")
    def serve_shot(filename: str) -> FileResponse:
        safe = Path(filename).name
        target = SHOTS_DIR / safe
        if not target.exists() or not target.is_file():
            raise HTTPException(status_code=404, detail="Screenshot not found")
        return FileResponse(str(target), media_type="image/png", filename=safe)

    # ---- STATIC FRONTEND SPA ----
    if FRONTEND_DIST.exists():
        assets_dir = FRONTEND_DIST / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str):
            if full_path.startswith("api/") or full_path.startswith("ws/"):
                raise HTTPException(status_code=404, detail="Not found")
            dist_root = FRONTEND_DIST.resolve()
            if full_path:
                candidate = (dist_root / full_path).resolve()
                if candidate.is_relative_to(dist_root) and candidate.exists() and candidate.is_file():
                    return FileResponse(str(candidate))
            index_file = dist_root / "index.html"
            if index_file.exists():
                return FileResponse(str(index_file))
            raise HTTPException(status_code=404, detail="Frontend not built")

    return app


app = create_app()
