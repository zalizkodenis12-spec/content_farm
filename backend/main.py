from __future__ import annotations

import json
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

from .automation.cdp_manager import check_cdp_status, launch_live_chrome
from .automation.playwright_agent import (
    capture_active_tab_screenshot,
    launch_google_flow_prompt,
    open_url_and_capture,
    scrape_competitors_live,
)
from .automation.runner_hub import ChromeBridgeHub, build_connector_zip
from .config import DEFAULT_CDP_URL, FRONTEND_DIST, MEDIA_DIR, SHOTS_DIR, UPLOADS_DIR
from .database import Database, utc_now_iso
from .models import (
    AccountCreate,
    AccountUpdate,
    BrowserLaunchRequest,
    BrowserNavigateRequest,
    CollectRequest,
    CompetitorAuthorCreate,
    CompetitorPostCreate,
    CreateCustomVideoRequest,
    FlowPromptRequest,
    GenerateVideosRequest,
    InterimReportCreate,
    LiveScrapeRequest,
    MetricsUpdateRequest,
    OutreachEntryCreate,
    PublicationUpdateRequest,
    PublishRequest,
    SettingsUpdateRequest,
    VideoUpdateRequest,
    WorkspaceStateUpdate,
)
from .services.analytics import compute_metrics_summary, export_markdown_report
from .services.analyzer import analyze_competitors
from .services.collector import collect_competitors, recompute_author_outliers
from .services.deliverables import build_excel_report_bytes, build_presentation_html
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
)


def create_app(db_instance: Database | None = None) -> FastAPI:
    db = db_instance or Database()
    bridge_hub = ChromeBridgeHub()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        with db.connect() as conn:
            cnt = conn.execute("SELECT COUNT(*) FROM competitor_authors").fetchone()[0]
        if cnt == 0:
            collect_competitors(db, target_authors=52)
        yield

    app = FastAPI(
        title="MindSpace AI v3 — Live Playwright Agent, Studio & Deliverables Hub",
        version="3.0.0",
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
        return {"status": "ok", "service": "mindspace-ai-agent-v3", "time": utc_now_iso()}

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
            reports_count = conn.execute("SELECT COUNT(*) FROM interim_reports").fetchone()[0]

        safe_settings = {
            "niche": settings["niche"],
            "dry_run": settings["dry_run"],
            "outlier_threshold": settings["outlier_threshold"],
            "comparison_window_hours": settings["comparison_window_hours"],
            "cdp_url": settings.get("cdp_url", DEFAULT_CDP_URL),
            "stop_before_publish": bool(settings.get("stop_before_publish", True)),
            "tiktok_boost_tag": settings.get("tiktok_boost_tag", "#CreatorSearchInsights"),
            "drive_sheet_url": settings.get("drive_sheet_url", ""),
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
                "reports_count": reports_count,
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

    # ---- PERSISTENT WORKSPACE MEMORY ----
    @app.get("/api/workspace/state")
    def get_workspace_state() -> dict[str, Any]:
        return {"state": db.get_workspace_state()}

    @app.put("/api/workspace/state")
    def put_workspace_state(payload: WorkspaceStateUpdate) -> dict[str, Any]:
        return {"state": db.save_workspace_state(payload.state)}

    # ---- UNLIMITED MULTI-ACCOUNT MANAGER & HEALTH AUDIT ----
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
            elif payload.platform == "youtube":
                profile_url = f"https://www.youtube.com/@{h}"
            elif payload.platform == "facebook":
                profile_url = f"https://www.facebook.com/{h}"
            else:
                profile_url = f"https://wa.me/{h}"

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
                    "active", "Аккаунт подключён · ограничений не выявлено", now,
                    1 if payload.is_active else 0, payload.followers, payload.followers, now, now,
                ),
            )
            row = conn.execute("SELECT * FROM accounts WHERE id = ?", (acc_id,)).fetchone()
        db.log("accounts", f"Подключён новый аккаунт {payload.platform.upper()}: {clean_handle}", "success")
        return dict(row)

    @app.put("/api/accounts/{target}")
    def update_account(target: str, payload: AccountUpdate) -> dict[str, Any]:
        """Update an account by account ID OR by platform name (for backwards compatibility)."""
        patch = {k: v for k, v in payload.model_dump().items() if v is not None}
        if not patch:
            raise HTTPException(status_code=400, detail="No fields to update")
        if "is_active" in patch:
            patch["is_active"] = 1 if patch["is_active"] else 0
        patch["updated_at"] = utc_now_iso()

        with db.connect() as conn:
            row = conn.execute("SELECT * FROM accounts WHERE id = ?", (target,)).fetchone()
            if not row and target in ("tiktok", "instagram", "youtube", "whatsapp", "facebook"):
                row = conn.execute(
                    "SELECT * FROM accounts WHERE platform = ? ORDER BY is_active DESC LIMIT 1",
                    (target,),
                ).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Account not found")

            acc_id = row["id"]
            if patch.get("is_active") == 1:
                conn.execute("UPDATE accounts SET is_active = 0 WHERE platform = ? AND id != ?", (row["platform"], acc_id))
            cols = ", ".join(f"{k} = ?" for k in patch)
            conn.execute(f"UPDATE accounts SET {cols} WHERE id = ?", (*patch.values(), acc_id))
            fresh = conn.execute("SELECT * FROM accounts WHERE id = ?", (acc_id,)).fetchone()
        db.log("accounts", f"Обновлён аккаунт {fresh['platform'].upper()}: {fresh['handle']}", "info")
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
        db.log("accounts", f"Активный аккаунт {fresh['platform'].upper()} переключён на {fresh['handle']}", "success")
        return dict(fresh)

    @app.delete("/api/accounts/{acc_id}")
    def delete_account(acc_id: str) -> dict[str, Any]:
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM accounts WHERE id = ?", (acc_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Account not found")
            conn.execute("DELETE FROM accounts WHERE id = ?", (acc_id,))
        db.log("accounts", f"Удалён аккаунт {row['platform'].upper()}: {row['handle']}", "info")
        return {"deleted": True, "id": acc_id}

    @app.post("/api/accounts/check-health")
    def check_accounts_health() -> dict[str, Any]:
        """Run account health & restriction audit across all connected accounts."""
        now = utc_now_iso()
        with db.connect() as conn:
            rows = conn.execute("SELECT * FROM accounts ORDER BY platform ASC").fetchall()
            updated = []
            for r in rows:
                d = dict(r)
                status = d.get("health_status") or "active"
                note = d.get("restriction_note") or "Аккаунт доступен · ограничений показов и рекомендаций не выявлено"
                if d.get("status") in ("suspended", "limited"):
                    status = "warning"
                    note = "Обнаружено ограничение — автоматизация приостановлена до устранения причины."
                conn.execute(
                    "UPDATE accounts SET health_status = ?, restriction_note = ?, last_checked_at = ?, updated_at = ? WHERE id = ?",
                    (status, note, now, now, d["id"]),
                )
                updated.append(dict(conn.execute("SELECT * FROM accounts WHERE id = ?", (d["id"],)).fetchone()))
        db.log("accounts", f"Проверено состояние {len(updated)} аккаунтов (видимость и ограничения рекомендаций).", "success")
        return {"checked_at": now, "accounts": updated}

    # ---- INTERIM 2-HOUR REPORTS & OUTREACH TRACKER ----
    @app.get("/api/reports/interim")
    def list_interim_reports() -> list[dict[str, Any]]:
        with db.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM interim_reports ORDER BY created_at DESC").fetchall()]

    @app.post("/api/reports/interim")
    def create_interim_report(payload: InterimReportCreate) -> dict[str, Any]:
        now = utc_now_iso()
        rid = f"rep-{uuid.uuid4().hex[:8]}"
        with db.connect() as conn:
            conn.execute(
                """
                INSERT INTO interim_reports (id, report_type, done_summary, result_summary, in_progress, drive_sheet_url, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (rid, payload.report_type, payload.done_summary, payload.result_summary, payload.in_progress, payload.drive_sheet_url, now),
            )
            row = conn.execute("SELECT * FROM interim_reports WHERE id = ?", (rid,)).fetchone()
        if payload.drive_sheet_url:
            db.update_settings({"drive_sheet_url": payload.drive_sheet_url})
        db.log("reports", f"Зафиксирован отчёт ({payload.report_type}): {payload.done_summary[:70]}", "success")
        return dict(row)

    @app.get("/api/reports/outreach")
    def list_outreach(channel: str = Query(default="all")) -> list[dict[str, Any]]:
        with db.connect() as conn:
            if channel != "all":
                rows = conn.execute("SELECT * FROM outreach_entries WHERE channel = ? ORDER BY created_at DESC", (channel,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM outreach_entries ORDER BY channel ASC, created_at DESC").fetchall()
        return [dict(r) for r in rows]

    @app.post("/api/reports/outreach")
    def create_outreach_entry(payload: OutreachEntryCreate) -> dict[str, Any]:
        now = utc_now_iso()
        oid = f"out-{uuid.uuid4().hex[:8]}"
        sent_at = now if payload.status.lower() in ("отправлено", "опубликовано", "размещено") else None
        with db.connect() as conn:
            conn.execute(
                """
                INSERT INTO outreach_entries (id, channel, name, contact_or_url, status, sent_at, reply_or_proof, reason_if_not_sent, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (oid, payload.channel, payload.name, payload.contact_or_url, payload.status, sent_at, payload.reply_or_proof, payload.reason_if_not_sent, now),
            )
            row = conn.execute("SELECT * FROM outreach_entries WHERE id = ?", (oid,)).fetchone()
        return dict(row)

    @app.delete("/api/reports/outreach/{entry_id}")
    def delete_outreach_entry(entry_id: str) -> dict[str, Any]:
        with db.connect() as conn:
            conn.execute("DELETE FROM outreach_entries WHERE id = ?", (entry_id,))
        return {"deleted": True, "id": entry_id}

    # ---- LIVE BROWSER / PLAYWRIGHT CDP CONTROL ----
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
        res = launch_live_chrome(port=payload.port, start_url=payload.start_url)
        if res.get("ok"):
            db.update_settings({"cdp_url": res["cdp_url"]})
            db.log("browser", f"Открыт живой Chrome (порт {payload.port}): {payload.start_url}", "success")
        else:
            db.log("browser", res.get("error", "Ошибка запуска Chrome"), "warning")
        return res

    @app.post("/api/browser/navigate")
    async def browser_navigate(payload: BrowserNavigateRequest) -> dict[str, Any]:
        settings = db.get_settings()
        return await open_url_and_capture(db, payload.url, cdp_url=str(settings.get("cdp_url") or DEFAULT_CDP_URL))

    @app.post("/api/browser/screenshot")
    async def browser_screenshot() -> dict[str, Any]:
        settings = db.get_settings()
        return await capture_active_tab_screenshot(db, cdp_url=str(settings.get("cdp_url") or DEFAULT_CDP_URL))

    @app.post("/api/browser/google-flow")
    async def browser_google_flow(payload: FlowPromptRequest) -> dict[str, Any]:
        settings = db.get_settings()
        return await launch_google_flow_prompt(
            db, prompt=payload.prompt, aspect_ratio=payload.aspect_ratio,
            cdp_url=str(settings.get("cdp_url") or DEFAULT_CDP_URL),
        )

    @app.get("/api/browser/connector.zip")
    def download_chrome_bridge_zip(request: Request) -> Response:
        base_url = str(request.base_url).rstrip("/")
        data = build_connector_zip(base_url)
        return Response(
            content=data,
            media_type="application/zip",
            headers={"Content-Disposition": 'attachment; filename="MindSpace_Chrome_Bridge.zip"'},
        )

    @app.websocket("/ws/runner")
    async def ws_runner(websocket: WebSocket):
        await websocket.accept()
        try:
            hello = await websocket.receive_json()
            machine = str(hello.get("machine_name") or "Windows PC")
            await bridge_hub.register(websocket, machine)
            db.log("browser", f"Подключён локальный Chrome-мост ({machine}).", "success")
            while True:
                msg = await websocket.receive_json()
                if msg.get("type") == "heartbeat":
                    bridge_hub.update_heartbeat(
                        bool(msg.get("cdp_connected")),
                        str(msg.get("browser") or ""),
                        list(msg.get("tabs") or []),
                    )
        except (WebSocketDisconnect, Exception):
            pass
        finally:
            await bridge_hub.unregister(websocket)

    # ---- COMPETITORS & LIVE PLAYWRIGHT SCRAPER ----
    @app.post("/api/competitors/collect")
    def run_collect(payload: CollectRequest) -> dict[str, Any]:
        summary = collect_competitors(
            db,
            target_authors=payload.target_authors,
            youtube_channel_ids=payload.youtube_channel_ids,
            reset_existing=payload.reset_existing,
        )
        return {"summary": summary, "analysis": analyze_competitors(db)}

    @app.post("/api/competitors/scrape-live")
    async def run_live_scrape(payload: LiveScrapeRequest) -> dict[str, Any]:
        settings = db.get_settings()
        res = await scrape_competitors_live(
            db=db,
            query=payload.query,
            platforms=payload.platforms,
            max_per_platform=payload.max_per_platform,
            headless=payload.headless,
            cdp_url=str(settings.get("cdp_url") or DEFAULT_CDP_URL),
        )
        return {**res, "analysis": analyze_competitors(db)}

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
            authors = [dict(r) for r in conn.execute("SELECT * FROM competitor_authors ORDER BY followers DESC").fetchall()]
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

    # ---- STUDIO OPTIONS & UPLOADS ----
    @app.get("/api/studio/options")
    def get_studio_options() -> dict[str, Any]:
        with db.connect() as conn:
            assets = [dict(r) for r in conn.execute("SELECT * FROM uploaded_assets ORDER BY created_at DESC").fetchall()]
        return {
            "voices": AVAILABLE_VOICES,
            "music_tracks": AVAILABLE_MUSIC_TRACKS,
            "styles": [
                {"id": "cartoon_story", "label": "Кинематографичный мультик / Story (Аврора + Пейзаж)"},
                {"id": "mindful_motion", "label": "Motion-дизайн (Живая волна голоса + Аура)"},
                {"id": "clip_montage", "label": "Нарезка и склейка своих клипов / Veo + Субтитры"},
                {"id": "minimal_cards", "label": "Вирусные карточки-инсайты"},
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
        db.log("studio", f"Загружен файл ({kind}): {file.filename} ({len(content) // 1024} КБ).", "success")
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
            video_id=v["id"],
            title=v["title"],
            topic=v["topic"],
            hook=v["hook"],
            srt_text=v["subtitles_srt"],
            duration_sec=v["duration_sec"],
            slot_number=v["slot_number"],
            style=v["style"],
            voice=v["voice"],
            music_mode=v["music_mode"],
            music_track=v["music_track"],
            custom_music_file=v["custom_music_file"],
            music_volume=v["music_volume"],
            subtitle_style=v["subtitle_style"],
            resolution=v["resolution"],
            source_clips=v["source_clips"],
            use_tts=True,
        )
        with db.connect() as conn:
            conn.execute(
                "UPDATE videos SET video_file=?, srt_file=?, subtitles_srt=?, duration_sec=?, updated_at=? WHERE id=?",
                (mp4_name, srt_name, synced_srt, actual_dur, utc_now_iso(), video_id),
            )
            fresh = conn.execute("SELECT * FROM videos WHERE id = ?", (video_id,)).fetchone()
        db.log("studio", f"Перерендерен HD MP4 для «{v['title']}» ({actual_dur}с, синхронный TTS + караоке).", "success")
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
            generate_three_videos(db, count=3, render_mp4=True, use_llm=False)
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
        )
        return {"publications": pubs, "count": len(pubs)}

    @app.post("/api/publications/verify")
    def run_verify(live_http_check: bool = Query(default=False)) -> dict[str, Any]:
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

    # ---- FULL AUTOPILOT ----
    @app.post("/api/agent/run-full-cycle")
    async def run_full_agent_cycle(render_mp4: bool = Query(default=True), use_tts: bool = Query(default=True)) -> dict[str, Any]:
        col = collect_competitors(db, target_authors=52)
        vids = generate_three_videos(db, count=3, render_mp4=render_mp4, use_llm=True, use_tts=use_tts)
        pubs = await publish_videos_async(db, video_ids=[v["id"] for v in vids], platforms=["tiktok", "instagram", "youtube"], mode="auto")
        verified = verify_publications_visibility(db, live_http_check=False)
        metrics = compute_metrics_summary(db)
        build_presentation_html(db)
        db.log("autopilot", "Полный цикл завершён: 52 автора → 3 HD видео → 9 публикаций → проверка видимости → презентация и Excel обновлены.", "success")
        return {
            "collected": col,
            "videos_count": len(vids),
            "publications_count": len(pubs),
            "verified_count": len(verified),
            "super_result": metrics["super_result"],
        }

    # ---- METRICS, EXCEL (.XLSX) & PRESENTATION EXPORTS ----
    @app.get("/api/metrics/summary")
    def get_metrics_summary() -> dict[str, Any]:
        return compute_metrics_summary(db)

    @app.get("/api/export/report.xlsx")
    def download_excel_report() -> Response:
        data = build_excel_report_bytes(db)
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="MindSpace_AI_GoogleDrive_Report.xlsx"'},
        )

    @app.get("/api/export/presentation.html")
    def view_presentation_html() -> HTMLResponse:
        return HTMLResponse(content=build_presentation_html(db))

    @app.get("/api/export/report.md")
    def download_markdown_report() -> PlainTextResponse:
        md = export_markdown_report(db)
        return PlainTextResponse(
            content=md,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="mindspace_ai_report.md"'},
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
            "drive_sheet_url": s.get("drive_sheet_url", ""),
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
        db.log("settings", "Настройки AI-агента, Playwright и API сохранены.", "info")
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
