from __future__ import annotations

import io
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from backend.automation.playwright_agent import parse_human_count
from backend.config import MEDIA_DIR


def test_health_and_initial_bootstrap(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    ov = client.get("/api/overview")
    assert ov.status_code == 200
    data = ov.json()
    assert data["niche"] == "Психология и духовные практики"
    assert len(data["accounts"]) == 3
    assert {a["platform"] for a in data["accounts"]} == {"tiktok", "instagram", "youtube"}
    assert data["pipeline"]["competitors_collected"] >= 50
    assert data["pipeline"]["outliers_detected"] >= 15
    assert "browser" in data


def test_parse_human_count_variants():
    assert parse_human_count("12.4K views") == 12400
    assert parse_human_count("1.8M") == 1800000
    assert parse_human_count("45 тыс. просмотров") == 45000
    assert parse_human_count("1,2 млн") == 1200000
    assert parse_human_count("987") == 987
    assert parse_human_count("") == 0


def test_account_update_persists(client: TestClient):
    r = client.put(
        "/api/accounts/tiktok",
        json={"handle": "@new.mind.tiktok", "profile_url": "https://www.tiktok.com/@new.mind.tiktok", "status": "connected"},
    )
    assert r.status_code == 200
    assert r.json()["handle"] == "@new.mind.tiktok"
    assert r.json()["status"] == "connected"


def test_competitor_outlier_detection_and_filtering(client: TestClient):
    res = client.get("/api/competitors?outliers_only=true&sort=outlier_desc")
    assert res.status_code == 200
    data = res.json()
    assert len(data["authors"]) >= 50
    assert len(data["posts"]) >= 15
    for p in data["posts"]:
        assert p["is_outlier"] == 1
        assert p["outlier_ratio"] >= 2.5

    a_resp = client.post(
        "/api/competitors/authors",
        json={
            "platform": "instagram",
            "handle": "@custom.zen.test",
            "display_name": "Тест Автор",
            "profile_url": "https://www.instagram.com/custom.zen.test/",
            "median_views": 5000,
        },
    )
    assert a_resp.status_code == 200
    author_id = a_resp.json()["id"]

    p_resp = client.post(
        "/api/competitors/posts",
        json={
            "author_id": author_id,
            "platform": "instagram",
            "title": "Тестовый аутлайер дыхания",
            "url": "https://www.instagram.com/reel/TEST123/",
            "topic": "Тревожность",
            "format": "Дыхательная микро-практика",
            "hook_text": "Сделай вдох прямо сейчас",
            "duration_sec": 30,
            "views": 25000,
            "likes": 2100,
            "comments": 140,
            "shares": 320,
            "saves": 650,
        },
    )
    assert p_resp.status_code == 200
    assert p_resp.json()["is_outlier"] == 1
    assert p_resp.json()["outlier_ratio"] >= 5.0


def test_custom_video_cartoon_story_with_tts_and_boost_tags(client: TestClient):
    r = client.post(
        "/api/videos/custom",
        json={
            "title": "Тихий ум за 15 секунд",
            "topic": "Медитация",
            "custom_prompt": "Почему мозг прокручивает мысли ночью и как один мягкий выдох возвращает тишину.",
            "style": "cartoon_story",
            "voice": "ru-RU-DmitryNeural",
            "music_mode": "replace_builtin",
            "music_track": "lofi_pulse",
            "music_volume": 0.25,
            "subtitle_style": "capcut_pop",
            "resolution": "hd_720",
            "duration_sec": 12,
            "hashtags_4": ["#медитация", "#тишина", "#сон", "#психология", "#лишний5й"],
            "boost": {
                "allow_comments": True,
                "allow_duet": True,
                "allow_stitch": True,
                "allow_download": True,
                "tiktok_boost_tag": "#CreatorSearchInsights",
                "instagram_boost_tag": "#reels",
                "youtube_boost_tag": "#shorts",
                "stop_before_publish": True,
            },
            "render_mp4": True,
        },
    )
    assert r.status_code == 200
    v = r.json()
    assert len(v["hashtags"]) == 4
    assert "#CreatorSearchInsights" in v["adaptations"]["tiktok"]["description"]
    assert "#shorts" in v["adaptations"]["youtube"]["title"]
    assert v["style"] == "cartoon_story"
    assert v["video_file"].endswith(".mp4")
    mp4_path = Path(MEDIA_DIR) / v["video_file"]
    assert mp4_path.exists() and mp4_path.stat().st_size > 15_000

    media_resp = client.get(v["video_url"])
    assert media_resp.status_code == 200
    assert media_resp.headers["content-type"].startswith("video/mp4")


def test_custom_video_muted_and_minimal_cards_and_clip_montage_upload(client: TestClient):
    # 1. Create a muted mindful_motion video (to use as a real clip source!)
    r1 = client.post(
        "/api/videos/custom",
        json={
            "title": "Сброс зажима плеч",
            "topic": "Стресс",
            "custom_prompt": "Опусти плечи и сделай плавный выдох.",
            "style": "mindful_motion",
            "voice": "none",
            "music_mode": "muted_for_platform",
            "music_track": "calm_432hz",
            "subtitle_style": "minimal_mint",
            "resolution": "hd_720",
            "duration_sec": 10,
            "render_mp4": True,
        },
    )
    assert r1.status_code == 200
    v1 = r1.json()
    mp4_bytes = (Path(MEDIA_DIR) / v1["video_file"]).read_bytes()
    assert len(mp4_bytes) > 10_000

    # 2. Upload that real MP4 as a user clip asset!
    up_clip = client.post(
        "/api/assets/upload",
        data={"kind": "clip"},
        files={"file": ("veo_clip_1.mp4", mp4_bytes, "video/mp4")},
    )
    assert up_clip.status_code == 200
    clip_stored = up_clip.json()["stored_name"]

    # 3. Render a clip_montage video slicing & stitching the uploaded clip with warm_piano music!
    r2 = client.post(
        "/api/videos/custom",
        json={
            "title": "Склейка из клипов Veo",
            "topic": "Осознанность",
            "custom_prompt": "Монтаж клипов с новой музыкой и чистыми титрами.",
            "style": "clip_montage",
            "voice": "none",
            "music_mode": "replace_builtin",
            "music_track": "warm_piano",
            "music_volume": 0.3,
            "subtitle_style": "capcut_pop",
            "resolution": "hd_720",
            "duration_sec": 10,
            "source_clips": [clip_stored],
            "render_mp4": True,
        },
    )
    assert r2.status_code == 200
    v2 = r2.json()
    assert v2["style"] == "clip_montage"
    assert (Path(MEDIA_DIR) / v2["video_file"]).stat().st_size > 10_000

    # 4. Test minimal_cards style + delete endpoint
    r3 = client.post(
        "/api/videos/custom",
        json={
            "title": "3 шага против выгорания",
            "topic": "Выгорание",
            "style": "minimal_cards",
            "voice": "none",
            "music_mode": "voice_only",
            "duration_sec": 10,
            "render_mp4": True,
        },
    )
    assert r3.status_code == 200
    del_resp = client.delete(f"/api/videos/{r3.json()['id']}")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True


def test_chrome_bridge_zip_and_browser_status(client: TestClient):
    st = client.get("/api/browser/status")
    assert st.status_code == 200
    assert "local_cdp" in st.json()
    assert "remote_runner" in st.json()

    z = client.get("/api/browser/connector.zip")
    assert z.status_code == 200
    assert z.headers["content-type"] == "application/zip"
    zf = zipfile.ZipFile(io.BytesIO(z.content))
    names = zf.namelist()
    assert "MindSpace_Chrome_Bridge/mindspace_runner.py" in names
    assert "MindSpace_Chrome_Bridge/Запустити_Chrome_Міст.bat" in names


def test_real_playwright_headless_youtube_scrape(client: TestClient):
    """Real live Playwright browser scrape against YouTube public search!"""
    r = client.post(
        "/api/competitors/scrape-live",
        json={
            "query": "психология тревожность",
            "platforms": ["youtube"],
            "max_per_platform": 5,
            "headless": True,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["scraped_count"] >= 1
    assert len(body["screenshots"]) >= 1


def test_nine_publications_boost_visibility_metrics_and_exports(client: TestClient):
    full = client.post("/api/agent/run-full-cycle?render_mp4=false&use_tts=false")
    assert full.status_code == 200
    f_data = full.json()
    assert f_data["videos_count"] == 3
    assert f_data["publications_count"] == 9
    assert f_data["verified_count"] == 9
    assert f_data["super_result"]["achieved"] is True

    pubs = client.get("/api/publications").json()
    assert len(pubs) == 9
    tt_pubs = [p for p in pubs if p["platform"] == "tiktok"]
    assert len(tt_pubs) == 3
    for p in tt_pubs:
        assert "#CreatorSearchInsights" in p["adapted_description"]

    # Update metrics & verify super-result recalculation
    first_id = pubs[0]["id"]
    upd = client.put(
        f"/api/publications/{first_id}/metrics",
        json={
            "views": 48500,
            "likes": 4300,
            "comments": 290,
            "shares": 980,
            "saves": 1620,
            "follower_delta": 410,
            "completion_rate": 86.0,
            "window_hours": 48,
        },
    )
    assert upd.status_code == 200
    assert upd.json()["views"] == 48500

    summary = client.get("/api/metrics/summary").json()
    assert summary["super_result"]["achieved"] is True
    assert summary["super_result"]["winner"]["views"] >= 48500

    md = client.get("/api/export/report.md")
    assert md.status_code == 200
    assert "# Отчёт AI-агента" in md.text

    js = client.get("/api/export/report.json")
    assert js.status_code == 200
    assert len(js.json()["publications"]) == 9


def test_settings_update_and_secret_masking(client: TestClient):
    r = client.put(
        "/api/settings",
        json={
            "dry_run": True,
            "outlier_threshold": 3.0,
            "comparison_window_hours": 72,
            "tiktok_boost_tag": "#CreatorSearchInsights",
            "gemini_api_key": "AIza-secret-test-9999",
        },
    )
    assert r.status_code == 200
    s = r.json()
    assert s["outlier_threshold"] == 3.0
    assert s["comparison_window_hours"] == 72
    assert s["gemini_api_key"] == "••••9999"
