from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR / "data")))
MEDIA_DIR = DATA_DIR / "media"
DB_PATH = Path(os.getenv("DB_PATH", str(DATA_DIR / "app.db")))
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"

DATA_DIR.mkdir(parents=True, exist_ok=True)
MEDIA_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_SETTINGS = {
    "niche": "Психология и духовные практики",
    "dry_run": os.getenv("DRY_RUN", "true").lower() != "false",
    "outlier_threshold": 2.5,
    "comparison_window_hours": 48,
    "openai_api_key": os.getenv("OPENAI_API_KEY", ""),
    "gemini_api_key": os.getenv("GEMINI_API_KEY", ""),
    "youtube_api_key": os.getenv("YOUTUBE_API_KEY", ""),
    "youtube_access_token": os.getenv("YOUTUBE_ACCESS_TOKEN", ""),
    "tiktok_access_token": os.getenv("TIKTOK_ACCESS_TOKEN", ""),
    "instagram_access_token": os.getenv("INSTAGRAM_ACCESS_TOKEN", ""),
    "instagram_user_id": os.getenv("INSTAGRAM_USER_ID", ""),
    "publish_webhook_url": os.getenv("PUBLISH_WEBHOOK_URL", ""),
}
