from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR / "data")))
MEDIA_DIR = DATA_DIR / "media"
UPLOADS_DIR = DATA_DIR / "uploads"
SHOTS_DIR = DATA_DIR / "shots"
CHROME_PROFILE_DIR = Path(os.getenv("CHROME_PROFILE_DIR", str(DATA_DIR / "chrome_agent_profile")))
DB_PATH = Path(os.getenv("DB_PATH", str(DATA_DIR / "app.db")))
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
DEFAULT_CDP_URL = os.getenv("CHROME_CDP_URL", "http://127.0.0.1:9222")

for _d in (DATA_DIR, MEDIA_DIR, UPLOADS_DIR, SHOTS_DIR, CHROME_PROFILE_DIR):
    _d.mkdir(parents=True, exist_ok=True)

DEFAULT_SETTINGS = {
    "niche": "Психология и духовные практики",
    "dry_run": os.getenv("DRY_RUN", "true").lower() != "false",
    "outlier_threshold": 2.5,
    "comparison_window_hours": 48,
    "cdp_url": DEFAULT_CDP_URL,
    "stop_before_publish": True,
    "tiktok_boost_tag": "#CreatorSearchInsights",
    "instagram_boost_tag": "#reels",
    "youtube_boost_tag": "#shorts",
    "openai_api_key": os.getenv("OPENAI_API_KEY", ""),
    "gemini_api_key": os.getenv("GEMINI_API_KEY", ""),
    "youtube_api_key": os.getenv("YOUTUBE_API_KEY", ""),
    "youtube_access_token": os.getenv("YOUTUBE_ACCESS_TOKEN", ""),
    "tiktok_access_token": os.getenv("TIKTOK_ACCESS_TOKEN", ""),
    "instagram_access_token": os.getenv("INSTAGRAM_ACCESS_TOKEN", ""),
    "instagram_user_id": os.getenv("INSTAGRAM_USER_ID", ""),
    "publish_webhook_url": os.getenv("PUBLISH_WEBHOOK_URL", ""),
}
