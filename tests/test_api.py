from __future__ import annotations

import io
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from backend.automation.playwright_agent import parse_human_count
from backend.config import BASE_DIR, MEDIA_DIR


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


def test_workspace_persistent_memory_roundtrip(client: TestClient):
    r1 = client.put(
        "/api/workspace/state",
        json={"state": {"active_tab": "studio", "studio_title": "Сохранится после F5", "studio_style": "mindful_motion"}},
    )
    assert r1.status_code == 200
    r2 = client.get("/api/workspace/state")
    assert r2.status_code == 200
    st = r2.json()["state"]
    assert st["active_tab"] == "studio"
    assert st["studio_title"] == "Сохранится после F5"
    assert st["studio_style"] == "mindful_motion"


def test_unlimited_multi_accounts_activation_and_health_audit(client: TestClient):
    # Connect a 2nd TikTok account + WhatsApp + Facebook accounts (unlimited!)
    tt2 = client.post(
        "/api/accounts",
        json={
            "platform": "tiktok",
            "handle": "@second.zen.account",
            "display_name": "Второй TikTok",
            "chrome_profile": "profile_2",
            "is_active": True,
        },
    )
    assert tt2.status_code == 200
    tt2_id = tt2.json()["id"]
    assert tt2.json()["is_active"] == 1

    wa = client.post(
        "/api/accounts",
        json={"platform": "whatsapp", "handle": "+380991112233", "display_name": "Рабочий WhatsApp"},
    )
    assert wa.status_code == 200

    fb = client.post(
        "/api/accounts",
        json={"platform": "facebook", "handle": "mindspace.fb", "display_name": "Рабочий Facebook"},
    )
    assert fb.status_code == 200

    # Verify health audit stamps all 6 accounts
    hc = client.post("/api/accounts/check-health")
    assert hc.status_code == 200
    accs = hc.json()["accounts"]
    assert len(accs) == 6
    assert all(a["last_checked_at"] for a in accs)

    # Ensure only 1 active TikTok account
    active_tt = [a for a in accs if a["platform"] == "tiktok" and a["is_active"] == 1]
    assert len(active_tt) == 1
    assert active_tt[0]["id"] == tt2_id

    # Delete added account cleanly
    d = client.delete(f"/api/accounts/{tt2_id}")
    assert d.status_code == 200 and d.json()["deleted"] is True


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


def test_custom_video_synced_tts_karaoke_and_boost_tags(client: TestClient):
    r = client.post(
        "/api/videos/custom",
        json={
            "title": "Тихий ум за 15 секунд",
            "topic": "Медитация",
            "custom_prompt": "Почему мозг прокручивает мысли ночью. Один мягкий выдох возвращает тишину.",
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
            "use_llm": False,
        },
    )
    assert r.status_code == 200
    v = r.json()
    assert len(v["hashtags"]) == 4
    assert "#CreatorSearchInsights" in v["adaptations"]["tiktok"]["description"]
    assert "#shorts" in v["adaptations"]["youtube"]["title"]
    assert v["video_file"].endswith(".mp4")
    mp4_path = Path(MEDIA_DIR) / v["video_file"]
    assert mp4_path.exists() and mp4_path.stat().st_size > 20_000


def test_custom_video_muted_clip_montage_with_subtitles_and_delete(client: TestClient):
    r1 = client.post(
        "/api/videos/custom",
        json={
            "title": "Сброс зажима плеч",
            "topic": "Стресс",
            "custom_prompt": "Опусти плечи и сделай плавный выдох.",
            "style": "mindful_motion",
            "voice": "none",
            "music_mode": "muted_for_platform",
            "subtitle_style": "minimal_mint",
            "resolution": "hd_720",
            "duration_sec": 10,
            "render_mp4": True,
            "use_llm": False,
        },
    )
    assert r1.status_code == 200
    mp4_bytes = (Path(MEDIA_DIR) / r1.json()["video_file"]).read_bytes()
    assert len(mp4_bytes) > 10_000

    up_clip = client.post(
        "/api/assets/upload",
        data={"kind": "clip"},
        files={"file": ("veo_clip_1.mp4", mp4_bytes, "video/mp4")},
    )
    assert up_clip.status_code == 200
    clip_stored = up_clip.json()["stored_name"]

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
            "use_llm": False,
        },
    )
    assert r2.status_code == 200
    assert (Path(MEDIA_DIR) / r2.json()["video_file"]).stat().st_size > 10_000

    del_resp = client.delete(f"/api/videos/{r2.json()['id']}")
    assert del_resp.status_code == 200 and del_resp.json()["deleted"] is True


def test_chrome_bridge_zip_and_browser_status(client: TestClient):
    st = client.get("/api/browser/status")
    assert st.status_code == 200
    assert "local_cdp" in st.json()

    z = client.get("/api/browser/connector.zip")
    assert z.status_code == 200
    zf = zipfile.ZipFile(io.BytesIO(z.content))
    assert "MindSpace_Chrome_Bridge/mindspace_runner.py" in zf.namelist()
    assert "MindSpace_Chrome_Bridge/Запустити_Chrome_Міст.bat" in zf.namelist()


def test_real_playwright_headless_youtube_scrape(client: TestClient):
    r = client.post(
        "/api/competitors/scrape-live",
        json={"query": "психология тревожность", "platforms": ["youtube"], "max_per_platform": 5, "headless": True},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["scraped_count"] >= 1
    assert len(body["screenshots"]) >= 1


def test_interim_reports_outreach_excel_and_presentation(client: TestClient):
    # Ensure full cycle populated
    full = client.post("/api/agent/run-full-cycle?render_mp4=false&use_tts=false")
    assert full.status_code == 200
    assert full.json()["publications_count"] == 9

    # Add 2-hour interim report
    rep = client.post(
        "/api/reports/interim",
        json={
            "report_type": "checkpoint_2h",
            "done_summary": "Собрано 52 конкурента, создано 3 видео и 9 публикаций.",
            "result_summary": "Суперрезультат подтверждён (×3.2 на YouTube).",
            "in_progress": "Проверка видимости и финальная сдача.",
            "drive_sheet_url": "https://docs.google.com/spreadsheets/d/demo-sheet",
        },
    )
    assert rep.status_code == 200

    # Add WhatsApp, Facebook, Real Estate rows for unified Excel
    for ch, name in [("whatsapp", "Агентство Киев Дом"), ("facebook", "Недвижимость Киев Группа"), ("real_estate", "OLX Недвижимость")]:
        o = client.post(
            "/api/reports/outreach",
            json={"channel": ch, "name": name, "contact_or_url": "https://example.com", "status": "Отправлено", "reply_or_proof": "OK"},
        )
        assert o.status_code == 200

    # Download real .xlsx and verify ALL 6 required tabs!
    xlsx = client.get("/api/export/report.xlsx")
    assert xlsx.status_code == 200
    assert "spreadsheetml" in xlsx.headers["content-type"]
    wb = load_workbook(io.BytesIO(xlsx.content))
    expected_tabs = [
        "Сводка и Отчёты 2ч",
        "WhatsApp",
        "Facebook",
        "Сайты недвижимости",
        "Социальные сети",
        "Конкуренты (52+)",
    ]
    assert wb.sheetnames == expected_tabs
    assert wb["Социальные сети"].max_row >= 11
    assert wb["Конкуренты (52+)"].max_row >= 150
    assert wb["WhatsApp"].max_row >= 2

    # Download Executive Presentation HTML & verify file saved in docs/
    pres = client.get("/api/export/presentation.html")
    assert pres.status_code == 200
    assert "MindSpace AI" in pres.text
    assert "Слайд 07" in pres.text
    assert (BASE_DIR / "docs" / "MindSpace_AI_Presentation.html").exists()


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
