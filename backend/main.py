from __future__ import annotations

import json
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from .config import FRONTEND_DIST, MEDIA_DIR
from .database import Database, utc_now_iso
from .models import (
    AccountUpdate,
    CollectRequest,
    CompetitorAuthorCreate,
    CompetitorPostCreate,
    GenerateVideosRequest,
    MetricsUpdateRequest,
    PublicationUpdateRequest,
    PublishRequest,
    SettingsUpdateRequest,
    VideoUpdateRequest,
)
from .services.analytics import compute_metrics_summary, export_markdown_report
from .services.analyzer import analyze_competitors
from .services.collector import collect_competitors, recompute_author_outliers
from .services.publisher import (
    publish_videos,
    serialize_publication_row,
    verify_publications_visibility,
)
from .services.video_factory import (
    build_platform_adaptations,
    generate_three_videos,
    render_vertical_short_mp4,
    serialize_video_row,
)


def create_app(db_instance: Database | None = None) -> FastAPI:
    db = db_instance or Database()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        # Bootstrap 52 competitors on fresh DB so the dashboard opens immediately populated
        with db.connect() as conn:
            cnt = conn.execute("SELECT COUNT(*) FROM competitor_authors").fetchone()[0]
        if cnt == 0:
            collect_competitors(db, target_authors=52)
        yield

    app = FastAPI(
        title="MindSpace AI — Social Content Agent (TikTok, Instagram, YouTube)",
        version="1.0.0",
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
        return {"status": "ok", "service": "mindspace-ai-agent", "time": utc_now_iso()}

    @app.get("/api/overview")
    def get_overview() -> dict[str, Any]:
        settings = db.get_settings()
        analysis = analyze_competitors(db)
        metrics = compute_metrics_summary(db)
        with db.connect() as conn:
            accounts = [dict(r) for r in conn.execute("SELECT * FROM accounts ORDER BY platform ASC").fetchall()]
            videos_count = conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0]
            pubs_count = conn.execute("SELECT COUNT(*) FROM publications").fetchone()[0]
            verified_count = conn.execute("SELECT COUNT(*) FROM publications WHERE visibility = 'public'").fetchone()[0]

        safe_settings = {
            "niche": settings["niche"],
            "dry_run": settings["dry_run"],
            "outlier_threshold": settings["outlier_threshold"],
            "comparison_window_hours": settings["comparison_window_hours"],
            "has_openai_key": bool(settings.get("openai_api_key")),
            "has_gemini_key": bool(settings.get("gemini_api_key")),
            "has_youtube_token": bool(settings.get("youtube_access_token")),
            "has_tiktok_token": bool(settings.get("tiktok_access_token")),
            "has_instagram_token": bool(settings.get("instagram_access_token")),
            "has_webhook": bool(settings.get("publish_webhook_url")),
        }

        return {
            "niche": settings["niche"],
            "dry_run": settings["dry_run"],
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
            "logs": db.get_logs(15),
        }

    # ---- ACCOUNTS ----
    @app.get("/api/accounts")
    def list_accounts() -> list[dict[str, Any]]:
        with db.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM accounts ORDER BY platform ASC").fetchall()]

    @app.put("/api/accounts/{platform}")
    def update_account(platform: str, payload: AccountUpdate) -> dict[str, Any]:
        if platform not in ("tiktok", "instagram", "youtube"):
            raise HTTPException(status_code=400, detail="Unsupported platform")
        patch = {k: v for k, v in payload.model_dump().items() if v is not None}
        if not patch:
            raise HTTPException(status_code=400, detail="No fields to update")
        patch["updated_at"] = utc_now_iso()
        cols = ", ".join(f"{k} = ?" for k in patch)
        with db.connect() as conn:
            conn.execute(f"UPDATE accounts SET {cols} WHERE platform = ?", (*patch.values(), platform))
            row = conn.execute("SELECT * FROM accounts WHERE platform = ?", (platform,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Account not found")
        db.log("accounts", f"Обновлён аккаунт {platform.upper()}: {row['handle']}", "info")
        return dict(row)

    # ---- COMPETITORS & OUTLIERS ----
    @app.post("/api/competitors/collect")
    def run_collect(payload: CollectRequest) -> dict[str, Any]:
        summary = collect_competitors(
            db,
            target_authors=payload.target_authors,
            youtube_channel_ids=payload.youtube_channel_ids,
            reset_existing=payload.reset_existing,
        )
        return {"summary": summary, "analysis": analyze_competitors(db)}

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

        return {
            "authors": authors,
            "posts": posts,
            "analysis": analyze_competitors(db),
        }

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
                    author_id,
                    payload.platform,
                    payload.handle,
                    payload.display_name,
                    payload.profile_url,
                    payload.niche_subtopic,
                    payload.followers,
                    payload.avg_views,
                    payload.median_views,
                    payload.source,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM competitor_authors WHERE id = ?", (author_id,)).fetchone()
        db.log("collector", f"Добавлен автор {payload.handle} ({payload.platform.upper()}).", "info")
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
                    post_id,
                    payload.author_id,
                    payload.platform,
                    payload.title,
                    payload.url,
                    payload.topic,
                    payload.format,
                    payload.hook_text,
                    "Добавлено вручную из открытого источника",
                    payload.duration_sec,
                    payload.views,
                    payload.likes,
                    payload.comments,
                    payload.shares,
                    payload.saves,
                    er,
                    med,
                    ratio,
                    1 if ratio >= 2.5 else 0,
                    now,
                ),
            )
        recompute_author_outliers(db)
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM competitor_posts WHERE id = ?", (post_id,)).fetchone()
        return dict(row)

    @app.get("/api/competitors/analysis")
    def get_competitor_analysis() -> dict[str, Any]:
        return analyze_competitors(db)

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
        )
        return {"videos": videos, "count": len(videos)}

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
            hashtags = payload.hashtags if payload.hashtags is not None else cur["hashtags"]
            adaptations = payload.adaptations if payload.adaptations is not None else build_platform_adaptations(title, description, hashtags, dur)

            conn.execute(
                """
                UPDATE videos
                SET title=?, topic=?, hook=?, script=?, description=?, subtitles_srt=?,
                    duration_sec=?, hashtags_json=?, adaptations_json=?, updated_at=?
                WHERE id=?
                """,
                (
                    title,
                    topic,
                    hook,
                    script,
                    description,
                    srt,
                    dur,
                    json.dumps(hashtags, ensure_ascii=False),
                    json.dumps(adaptations, ensure_ascii=False),
                    utc_now_iso(),
                    video_id,
                ),
            )
            fresh = conn.execute("SELECT * FROM videos WHERE id = ?", (video_id,)).fetchone()
        db.log("studio", f"Обновлён сценарий видео #{cur['slot_number']}: «{title}».", "info")
        return serialize_video_row(fresh)

    @app.post("/api/videos/{video_id}/render")
    def rerender_video(video_id: str) -> dict[str, Any]:
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM videos WHERE id = ?", (video_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Video not found")
            v = serialize_video_row(row)
        mp4_name, srt_name = render_vertical_short_mp4(
            video_id=v["id"],
            title=v["title"],
            topic=v["topic"],
            hook=v["hook"],
            srt_text=v["subtitles_srt"],
            duration_sec=v["duration_sec"],
            slot_number=v["slot_number"],
        )
        with db.connect() as conn:
            conn.execute(
                "UPDATE videos SET video_file=?, srt_file=?, updated_at=? WHERE id=?",
                (mp4_name, srt_name, utc_now_iso(), video_id),
            )
            fresh = conn.execute("SELECT * FROM videos WHERE id = ?", (video_id,)).fetchone()
        db.log("studio", f"Перерендерен MP4-ролик для «{v['title']}».", "success")
        return serialize_video_row(fresh)

    # ---- PUBLICATIONS ----
    @app.get("/api/publications")
    def list_publications() -> list[dict[str, Any]]:
        with db.connect() as conn:
            rows = conn.execute(
                """
                SELECT p.*, v.title AS video_title, v.slot_number AS video_slot
                FROM publications p
                JOIN videos v ON v.id = p.video_id
                ORDER BY v.slot_number ASC, p.platform ASC
                """
            ).fetchall()
        return [serialize_publication_row(r) for r in rows]

    @app.post("/api/publications/publish")
    def run_publish(payload: PublishRequest) -> dict[str, Any]:
        with db.connect() as conn:
            v_count = conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0]
        if v_count == 0:
            generate_three_videos(db, count=3, render_mp4=True, use_llm=False)
        pubs = publish_videos(
            db,
            video_ids=payload.video_ids or None,
            platforms=payload.platforms,
            mode=payload.mode,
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
                    payload.views,
                    payload.likes,
                    payload.comments,
                    payload.shares,
                    payload.saves,
                    payload.follower_delta,
                    payload.completion_rate,
                    payload.window_hours,
                    now,
                    pub_id,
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
                    f"snap-{uuid.uuid4().hex[:10]}",
                    pub_id,
                    existing["platform"],
                    existing["video_id"],
                    payload.window_hours,
                    payload.views,
                    payload.likes,
                    payload.comments,
                    payload.shares,
                    payload.saves,
                    payload.follower_delta,
                    payload.completion_rate,
                    now,
                ),
            )
            total_gain = conn.execute(
                "SELECT COALESCE(SUM(follower_delta), 0) FROM publications WHERE platform = ?",
                (existing["platform"],),
            ).fetchone()[0]
            conn.execute(
                "UPDATE accounts SET followers = baseline_followers + ?, updated_at = ? WHERE platform = ?",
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
        db.log("metrics", f"Обновлены метрики {pub_id}: {payload.views} просмотров, +{payload.follower_delta} подписчиков.", "info")
        return serialize_publication_row(row)

    # ---- ONE-CLICK FULL AUTOPILOT ----
    @app.post("/api/agent/run-full-cycle")
    def run_full_agent_cycle(render_mp4: bool = Query(default=True)) -> dict[str, Any]:
        """Run the entire Task #4 pipeline end-to-end: 52 competitors -> outlier analysis -> 3 videos -> 9 publications -> visibility check -> metrics."""
        col = collect_competitors(db, target_authors=52)
        vids = generate_three_videos(db, count=3, render_mp4=render_mp4, use_llm=True)
        pubs = publish_videos(db, platforms=["tiktok", "instagram", "youtube"], mode="auto")
        verified = verify_publications_visibility(db, live_http_check=False)
        metrics = compute_metrics_summary(db)
        db.log("autopilot", "Полный цикл AI-агента завершён: 52 автора → 3 видео → 9 публикаций → проверка видимости → суперрезультат.", "success")
        return {
            "collected": col,
            "videos_count": len(vids),
            "publications_count": len(pubs),
            "verified_count": len(verified),
            "super_result": metrics["super_result"],
        }

    # ---- METRICS & EXPORT ----
    @app.get("/api/metrics/summary")
    def get_metrics_summary() -> dict[str, Any]:
        return compute_metrics_summary(db)

    @app.get("/api/export/report.md")
    def download_markdown_report() -> PlainTextResponse:
        md = export_markdown_report(db)
        return PlainTextResponse(
            content=md,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="mindspace_ai_report.md"'},
        )

    @app.get("/api/export/report.json")
    def download_json_report() -> dict[str, Any]:
        return {
            "generated_at": utc_now_iso(),
            "overview": get_overview(),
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
        db.log("settings", "Настройки AI-агента и API сохранены.", "info")
        return get_settings_api()

    # ---- MEDIA FILES (MP4 & SRT) ----
    @app.get("/api/media/{filename}")
    def serve_media(filename: str) -> FileResponse:
        safe = Path(filename).name
        target = MEDIA_DIR / safe
        if not target.exists() or not target.is_file():
            raise HTTPException(status_code=404, detail="Media file not found")
        media_type = "video/mp4" if safe.endswith(".mp4") else "text/plain; charset=utf-8"
        return FileResponse(str(target), media_type=media_type, filename=safe)

    # ---- STATIC FRONTEND SPA (FOR RENDER / PRODUCTION) ----
    if FRONTEND_DIST.exists():
        assets_dir = FRONTEND_DIST / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str):
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="Not found")
            candidate = FRONTEND_DIST / full_path
            if full_path and candidate.exists() and candidate.is_file():
                return FileResponse(str(candidate))
            index_file = FRONTEND_DIST / "index.html"
            if index_file.exists():
                return FileResponse(str(index_file))
            raise HTTPException(status_code=404, detail="Frontend not built")

    return app


app = create_app()
