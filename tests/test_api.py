from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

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


def test_account_update_persists(client: TestClient):
    r = client.put(
        "/api/accounts/tiktok",
        json={"handle": "@new.mind.tiktok", "profile_url": "https://www.tiktok.com/@new.mind.tiktok", "status": "connected"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["handle"] == "@new.mind.tiktok"
    assert body["status"] == "connected"


def test_competitor_outlier_detection_and_filtering(client: TestClient):
    res = client.get("/api/competitors?outliers_only=true&sort=outlier_desc")
    assert res.status_code == 200
    data = res.json()
    assert len(data["authors"]) >= 50
    assert len(data["posts"]) >= 15
    for p in data["posts"]:
        assert p["is_outlier"] == 1
        assert p["outlier_ratio"] >= 2.5

    analysis = data["analysis"]
    assert len(analysis["top_topics"]) >= 3
    assert len(analysis["top_hooks"]) >= 3
    assert len(analysis["top_formats"]) >= 3
    assert len(analysis["delivery_insights"]) >= 4

    # Add custom author & strong outlier post -> recomputes accurately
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


def test_generate_three_original_videos_with_real_mp4_and_srt(client: TestClient):
    r = client.post("/api/videos/generate", json={"count": 3, "render_mp4": True, "use_llm": False})
    assert r.status_code == 200
    payload = r.json()
    assert payload["count"] == 3
    videos = payload["videos"]
    assert len(videos) == 3

    for v in videos:
        assert v["title"]
        assert v["hook"]
        assert v["script"]
        assert "-->" in v["subtitles_srt"]
        assert set(v["adaptations"].keys()) == {"tiktok", "instagram", "youtube"}
        assert v["compliance"]["copyright_free_audio"] is True
        assert v["video_file"] and v["video_file"].endswith(".mp4")
        mp4_path = Path(MEDIA_DIR) / v["video_file"]
        assert mp4_path.exists() and mp4_path.stat().st_size > 10_000

        # Verify media endpoint serves real MP4 bytes
        m = client.get(v["video_url"])
        assert m.status_code == 200
        assert m.headers["content-type"].startswith("video/mp4")
        assert len(m.content) > 10_000


def test_nine_publications_visibility_metrics_and_super_result(client: TestClient):
    # Run full end-to-end autopilot (skip MP4 re-encode here for speed since MP4 test above verifies rendering)
    full = client.post("/api/agent/run-full-cycle?render_mp4=false")
    assert full.status_code == 200
    f_data = full.json()
    assert f_data["videos_count"] == 3
    assert f_data["publications_count"] == 9
    assert f_data["verified_count"] == 9
    assert f_data["super_result"]["achieved"] is True

    pubs = client.get("/api/publications").json()
    assert len(pubs) == 9
    platforms_seen = {p["platform"] for p in pubs}
    assert platforms_seen == {"tiktok", "instagram", "youtube"}
    for p in pubs:
        assert p["visibility"] == "public"
        assert p["public_url"].startswith("https://")
        assert p["compliance_ok"] is True

    # Update metrics on one publication & check same-window comparison recalculation
    first_id = pubs[0]["id"]
    upd = client.put(
        f"/api/publications/{first_id}/metrics",
        json={
            "views": 42000,
            "likes": 3900,
            "comments": 260,
            "shares": 910,
            "saves": 1450,
            "follower_delta": 380,
            "completion_rate": 84.5,
            "window_hours": 48,
        },
    )
    assert upd.status_code == 200
    assert upd.json()["views"] == 42000

    summary = client.get("/api/metrics/summary").json()
    assert summary["total_publications"] == 9
    assert summary["super_result"]["achieved"] is True
    assert summary["super_result"]["winner"]["views"] >= 42000
    assert summary["measured_at"]

    # Export Markdown & JSON reports
    md = client.get("/api/export/report.md")
    assert md.status_code == 200
    assert "# Отчёт AI-агента" in md.text
    assert "Суперрезультат" in md.text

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
            "openai_api_key": "sk-test-secret-1234",
        },
    )
    assert r.status_code == 200
    s = r.json()
    assert s["outlier_threshold"] == 3.0
    assert s["comparison_window_hours"] == 72
    assert s["openai_api_key"] == "••••1234"
