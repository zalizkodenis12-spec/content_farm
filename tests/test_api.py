from __future__ import annotations

import base64
import io
import threading
import zipfile
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from backend.automation.playwright_agent import parse_human_count
from backend.config import MEDIA_DIR, SHOTS_DIR


# 1x1 light-green PNG for WebSocket bridge screenshot roundtrip test
TINY_PNG_B64 = base64.b64encode(
    bytes.fromhex(
        "89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de"
        "0000000c49444154789c6360f8cf0000020101007f4c9a1d0000000049454e44ae426082"
    )
).decode("ascii")


def test_clean_zero_fake_initial_bootstrap(client: TestClient):
    """Verify v4 starts 100% clean with zero fabricated accounts, competitors, or views."""
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    ov = client.get("/api/overview")
    assert ov.status_code == 200
    data = ov.json()
    assert data["niche"] == "Психология и духовные практики"
    assert data["accounts"] == []
    assert data["pipeline"]["competitors_collected"] == 0
    assert data["pipeline"]["competitor_posts"] == 0
    assert data["pipeline"]["outliers_detected"] == 0
    assert data["pipeline"]["videos_created"] == 0
    assert data["pipeline"]["publications_count"] == 0
    assert data["metrics_totals"]["views"] == 0
    assert data["super_result"]["achieved"] is False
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


def test_unlimited_social_accounts_and_validation(client: TestClient):
    # Connect two TikTok accounts + 1 YouTube + 1 Instagram
    tt1 = client.post(
        "/api/accounts",
        json={"platform": "tiktok", "handle": "@real.zen.one", "display_name": "TikTok #1", "is_active": True},
    )
    assert tt1.status_code == 200
    tt1_id = tt1.json()["id"]

    tt2 = client.post(
        "/api/accounts",
        json={
            "platform": "tiktok",
            "handle": "@real.zen.two",
            "display_name": "TikTok #2",
            "chrome_profile": "profile_2",
            "is_active": True,
        },
    )
    assert tt2.status_code == 200
    tt2_id = tt2.json()["id"]
    assert tt2.json()["is_active"] == 1

    yt = client.post(
        "/api/accounts",
        json={"platform": "youtube", "handle": "@RealZenShorts", "display_name": "YouTube Shorts"},
    )
    assert yt.status_code == 200

    # Reject non-social platforms (WhatsApp / Facebook removed in v4)
    bad = client.post(
        "/api/accounts",
        json={"platform": "whatsapp", "handle": "+380991112233", "display_name": "Should Reject"},
    )
    assert bad.status_code == 422

    # Health audit stamps all 3 accounts
    hc = client.post("/api/accounts/check-health")
    assert hc.status_code == 200
    accs = hc.json()["accounts"]
    assert len(accs) == 3
    assert all(a["last_checked_at"] for a in accs)

    # Ensure only 1 active TikTok account (tt2)
    active_tt = [a for a in accs if a["platform"] == "tiktok" and a["is_active"] == 1]
    assert len(active_tt) == 1
    assert active_tt[0]["id"] == tt2_id

    # Activate tt1 back & update it
    act = client.post(f"/api/accounts/{tt1_id}/activate")
    assert act.status_code == 200 and act.json()["is_active"] == 1

    upd = client.put(
        f"/api/accounts/{tt1_id}",
        json={"handle": "@updated.zen.one", "status": "connected"},
    )
    assert upd.status_code == 200
    assert upd.json()["handle"] == "@updated.zen.one"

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


def test_real_live_youtube_http_scraper_oembed_and_clear(client: TestClient):
    """Real zero-Chromium HTTP scrape from live YouTube search + Channel RSS + oEmbed import."""
    r = client.post(
        "/api/competitors/scrape-live",
        json={"query": "психология тревожность дыхание", "platforms": ["youtube"], "max_per_platform": 8, "headless": True},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["scraped_count"] >= 3, f"Expected real YouTube results, got: {body}"

    comp = client.get("/api/competitors?sort=views_desc")
    assert comp.status_code == 200
    cdata = comp.json()
    assert len(cdata["authors"]) >= 2
    assert len(cdata["posts"]) >= 3

    first_post = cdata["posts"][0]
    assert first_post["platform"] == "youtube"
    assert first_post["url"].startswith("https://www.youtube.com/shorts/")
    assert first_post["views"] > 0
    # STRICTLY SHORTS ONLY (<= 60s) and ZERO raw percent-encoded Cyrillic handles!
    for p in cdata["posts"]:
        assert p["duration_sec"] <= 60, f"Long video leaked into Shorts scraper: {p['title']} ({p['duration_sec']}s)"
        assert "%D0" not in p["author_handle"] and "%d0" not in p["author_handle"] and "%" not in p["author_handle"], (
            f"Raw percent-encoded handle leaked: {p['author_handle']}"
        )

    # Verify the scraped YouTube video URL actually resolves live (HTTP 200)
    with httpx.Client(timeout=10.0, follow_redirects=True) as hc:
        check = hc.get(first_post["url"])
        assert check.status_code == 200

    # Test real oEmbed import with that real YouTube URL
    imp = client.post(
        "/api/competitors/import-url",
        json={"url": first_post["url"], "topic": "Тревожность", "views": 15000},
    )
    assert imp.status_code == 200
    assert imp.json()["ok"] is True
    assert imp.json()["platform"] == "youtube"
    assert imp.json()["title"]

    # Test manual author + outlier post addition
    a_resp = client.post(
        "/api/competitors/authors",
        json={
            "platform": "instagram",
            "handle": "@manual.zen.creator",
            "display_name": "Manual Creator",
            "profile_url": "https://www.instagram.com/manual.zen.creator/",
            "median_views": 4000,
        },
    )
    assert a_resp.status_code == 200
    author_id = a_resp.json()["id"]

    p_resp = client.post(
        "/api/competitors/posts",
        json={
            "author_id": author_id,
            "platform": "instagram",
            "title": "Реальный аутлайер дыхания",
            "url": "https://www.instagram.com/reel/REAL_TEST_123/",
            "topic": "Тревожность",
            "format": "Дыхательная микро-практика",
            "hook_text": "Сделай вдох прямо сейчас",
            "duration_sec": 30,
            "views": 24000,
            "likes": 2000,
            "comments": 120,
            "shares": 300,
            "saves": 600,
        },
    )
    assert p_resp.status_code == 200
    assert p_resp.json()["is_outlier"] == 1
    assert p_resp.json()["outlier_ratio"] >= 5.0

    # Clear all competitors cleanly
    clr = client.delete("/api/competitors")
    assert clr.status_code == 200 and clr.json()["cleared"] is True
    assert client.get("/api/competitors").json()["posts"] == []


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


def test_story_2d_product_ad_video_render(client: TestClient):
    """Render a real 2D motion-graphics story (like test.mp4) for a product ad."""
    r = client.post(
        "/api/videos/custom",
        json={
            "title": "Наушники за 1990₴ со скидкой -40%",
            "topic": "Реклама товара гаджеты",
            "custom_prompt": "В 2 часа ночи ты заказываешь наушники со скидкой -40%. Через секунду приходит уведомление. Таймер акции уже пошёл.",
            "style": "story_2d",
            "voice": "none",
            "music_mode": "replace_builtin",
            "music_track": "lofi_pulse",
            "music_volume": 0.25,
            "subtitle_style": "capcut_pop",
            "resolution": "hd_720",
            "duration_sec": 12,
            "render_mp4": True,
            "use_llm": False,
        },
    )
    assert r.status_code == 200
    v = r.json()
    assert v["style"] == "story_2d"
    assert v["video_file"].endswith(".mp4")
    mp4_path = Path(MEDIA_DIR) / v["video_file"]
    assert mp4_path.exists() and mp4_path.stat().st_size > 25_000


def test_clip_montage_keep_with_music_regression_and_upload_validation(client: TestClient):
    # Invalid file extension must be rejected (400)
    bad_up = client.post(
        "/api/assets/upload",
        data={"kind": "clip"},
        files={"file": ("malware.exe", b"MZ1234", "application/octet-stream")},
    )
    assert bad_up.status_code == 400

    # Render a quick muted video to use as a real clip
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
            "duration_sec": 8,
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

    # Regression test: clip_montage + keep_with_music must succeed without missing 0:a FFmpeg crash
    r2 = client.post(
        "/api/videos/custom",
        json={
            "title": "Склейка из клипов Veo",
            "topic": "Осознанность",
            "custom_prompt": "Монтаж клипов с новой музыкой и чистыми титрами.",
            "style": "clip_montage",
            "voice": "none",
            "music_mode": "keep_with_music",
            "music_track": "warm_piano",
            "music_volume": 0.3,
            "subtitle_style": "capcut_pop",
            "resolution": "hd_720",
            "duration_sec": 8,
            "source_clips": [clip_stored],
            "render_mp4": True,
            "use_llm": False,
        },
    )
    assert r2.status_code == 200
    assert (Path(MEDIA_DIR) / r2.json()["video_file"]).stat().st_size > 10_000

    del_resp = client.delete(f"/api/videos/{r2.json()['id']}")
    assert del_resp.status_code == 200 and del_resp.json()["deleted"] is True


def test_real_publish_zero_fake_views_metrics_and_exports(client: TestClient):
    # Generate 3 videos (fast no-MP4 mode for quick test)
    gen = client.post(
        "/api/videos/generate",
        json={"count": 3, "render_mp4": False, "use_llm": False, "use_tts": False},
    )
    assert gen.status_code == 200
    vids = gen.json()["videos"]
    assert len(vids) == 3

    # Publish in draft/sandbox mode -> MUST have 0 fake views and empty public_url!
    pub_res = client.post(
        "/api/publications/publish",
        json={"video_ids": [v["id"] for v in vids], "platforms": ["tiktok", "instagram", "youtube"], "mode": "sandbox"},
    )
    assert pub_res.status_code == 200
    pubs = pub_res.json()["publications"]
    assert len(pubs) == 9
    assert all(p["views"] == 0 for p in pubs)
    assert all(p["public_url"] == "" for p in pubs)

    # Metrics summary at 0 views must NOT claim a fake super-result
    m0 = client.get("/api/metrics/summary").json()
    assert m0["total_views"] == 0
    assert m0["super_result"]["achieved"] is False

    # Enter real measured views on YouTube videos -> super-result should trigger accurately
    yt_pubs = [p for p in pubs if p["platform"] == "youtube"]
    assert len(yt_pubs) == 3
    client.put(
        f"/api/publications/{yt_pubs[0]['id']}/metrics",
        json={"views": 12000, "likes": 900, "comments": 45, "shares": 120, "saves": 210, "follower_delta": 140, "completion_rate": 68.0, "window_hours": 48},
    )
    client.put(
        f"/api/publications/{yt_pubs[1]['id']}/metrics",
        json={"views": 2500, "likes": 150, "comments": 8, "shares": 15, "saves": 30, "follower_delta": 12, "completion_rate": 42.0, "window_hours": 48},
    )
    client.put(
        f"/api/publications/{yt_pubs[2]['id']}/metrics",
        json={"views": 3000, "likes": 180, "comments": 10, "shares": 20, "saves": 35, "follower_delta": 18, "completion_rate": 45.0, "window_hours": 48},
    )

    m1 = client.get("/api/metrics/summary").json()
    assert m1["total_views"] == 17500
    assert m1["super_result"]["achieved"] is True
    assert m1["super_result"]["winner"]["publication_id"] == yt_pubs[0]["id"]
    assert m1["super_result"]["winner"]["lift_ratio"] >= 4.0

    # Export Markdown & JSON reports
    md = client.get("/api/export/report.md")
    assert md.status_code == 200 and "Отчёт AI-агента" in md.text

    js = client.get("/api/export/report.json")
    assert js.status_code == 200 and js.json()["metrics"]["total_views"] == 17500


def test_google_flow_4sec_sequential_scene_planner(client: TestClient):
    """Test 4-second sequential Google Flow / Veo storyboard splitter."""
    r = client.post(
        "/api/flow/plan",
        json={
            "idea": "Дыхание 4-7-8 от тревоги: от напряжения к утренней тишине.",
            "topic": "Тревожность",
            "total_duration_sec": 20,
            "clip_duration_sec": 4,
            "visual_style": "cinematic_nature",
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["clip_count"] == 5
    assert body["clip_duration_sec"] == 4
    assert body["total_duration_sec"] == 20
    scenes = body["scenes"]
    assert len(scenes) == 5
    for idx, sc in enumerate(scenes):
        assert sc["scene_number"] == idx + 1
        assert sc["start_sec"] == idx * 4
        assert sc["end_sec"] == (idx + 1) * 4
        assert len(sc["prompt"]) >= 250
        assert "9:16" in sc["prompt"]
        assert "no on-screen text" in sc["prompt"].lower()


def test_chrome_extension_zip_manifest_and_files(client: TestClient):
    """Verify Manifest V3 Chrome Extension ZIP builds cleanly with valid manifest & icons."""
    import json

    z = client.get("/api/browser/extension.zip")
    assert z.status_code == 200
    zf = zipfile.ZipFile(io.BytesIO(z.content))
    names = set(zf.namelist())
    required = {
        "MindSpaseAi_Chrome_Extension/manifest.json",
        "MindSpaseAi_Chrome_Extension/background.js",
        "MindSpaseAi_Chrome_Extension/default_server.js",
        "MindSpaseAi_Chrome_Extension/popup.html",
        "MindSpaseAi_Chrome_Extension/popup.css",
        "MindSpaseAi_Chrome_Extension/popup.js",
        "MindSpaseAi_Chrome_Extension/icons/icon16.png",
        "MindSpaseAi_Chrome_Extension/icons/icon48.png",
        "MindSpaseAi_Chrome_Extension/icons/icon128.png",
    }
    assert required.issubset(names)
    manifest = json.loads(zf.read("MindSpaseAi_Chrome_Extension/manifest.json").decode("utf-8"))
    assert manifest["manifest_version"] == 3
    assert manifest["background"]["service_worker"] == "background.js"


def test_chrome_bridge_zip_and_bidirectional_ws_job_dispatch(client: TestClient):
    """Test real Render <-> PC Chrome Bridge WebSocket job relay end-to-end."""
    z = client.get("/api/browser/connector.zip")
    assert z.status_code == 200
    zf = zipfile.ZipFile(io.BytesIO(z.content))
    assert "MindSpaseAi_Chrome_Bridge/mindspace_runner.py" in zf.namelist()
    assert "MindSpaseAi_Chrome_Bridge/Запустити_Chrome_Міст.bat" in zf.namelist()
    bat_text = zf.read("MindSpaseAi_Chrome_Bridge/Запустити_Chrome_Міст.bat").decode("utf-8")
    assert "pip install" in bat_text

    result_holder: dict = {}

    with client.websocket_connect("/ws/runner") as ws:
        ws.send_json(
            {
                "type": "hello",
                "machine": "TEST-WINDOWS-PC",
                "cdp_connected": True,
                "browser": "Chrome/Test",
                "tabs": [{"title": "TikTok Studio", "url": "https://www.tiktok.com/tiktokstudio/upload"}],
            }
        )
        ack = ws.receive_json()
        assert ack["type"] == "ack"

        # Status must now show remote runner connected
        st = client.get("/api/browser/status").json()
        assert st["connected"] is True
        assert st["remote_runner"]["remote_runner_connected"] is True
        assert st["remote_runner"]["machine_name"] == "TEST-WINDOWS-PC"

        # Trigger /api/browser/screenshot in a thread while answering the WS job from our mock runner
        def _call_shot():
            resp = client.post("/api/browser/screenshot")
            result_holder["status"] = resp.status_code
            result_holder["json"] = resp.json()

        t = threading.Thread(target=_call_shot)
        t.start()

        job_msg = ws.receive_json()
        assert job_msg["type"] == "job"
        assert job_msg["action"] == "screenshot"
        ws.send_json(
            {
                "type": "job_result",
                "job_id": job_msg["job_id"],
                "result": {
                    "ok": True,
                    "title": "TikTok Studio",
                    "url": "https://www.tiktok.com/tiktokstudio/upload",
                    "screenshot_b64": TINY_PNG_B64,
                },
            }
        )
        t.join(timeout=10)

    assert result_holder.get("status") == 200
    j = result_holder["json"]
    assert j["ok"] is True
    assert j["screenshot_url"].startswith("/api/shots/remote_")
    shot_file = SHOTS_DIR / Path(j["screenshot_url"]).name
    assert shot_file.exists() and shot_file.stat().st_size > 20


def test_settings_update_secret_masking_and_security(client: TestClient):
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

    # Path traversal check on SPA catch-all must never leak backend files
    trav = client.get("/..%2Fbackend/config.py")
    assert "SECRET" not in trav.text and "DEFAULT_CDP_URL" not in trav.text


def test_cloud_snapshot_backup_and_restore_survives_wipe(client: TestClient):
    """Simulate a Render ephemeral DB wipe and verify /api/state/snapshot + /api/state/restore brings accounts back."""
    acc = client.post(
        "/api/accounts",
        json={"platform": "tiktok", "handle": "@denis_nfc", "display_name": "Denis NFC", "is_active": True},
    )
    assert acc.status_code == 200
    acc_id = acc.json()["id"]

    snap_resp = client.get("/api/state/snapshot")
    assert snap_resp.status_code == 200
    snap = snap_resp.json()
    assert any(a["handle"] == "@denis_nfc" for a in snap["accounts"])

    # Simulate Render restart wiping accounts
    del_r = client.delete(f"/api/accounts/{acc_id}")
    assert del_r.status_code == 200
    assert client.get("/api/accounts").json() == []

    # Restore from saved browser snapshot
    rest = client.post("/api/state/restore", json=snap)
    assert rest.status_code == 200
    assert rest.json()["ok"] is True
    accs_after = client.get("/api/accounts").json()
    assert len(accs_after) == 1
    assert accs_after[0]["handle"] == "@denis_nfc"


def test_studio_voice_preview_multilingual_hd(client: TestClient):
    """Verify free Multilingual HD voice preview streams real MP3 audio."""
    r = client.post(
        "/api/studio/voice-preview",
        json={"voice": "en-US-BrianMultilingualNeural", "text": "Тест живого голоса для видео."},
    )
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("audio/mpeg")
    assert len(r.content) > 4000
