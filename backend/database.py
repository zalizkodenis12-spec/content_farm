from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .config import DB_PATH, DEFAULT_SETTINGS


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class Database:
    def __init__(self, db_path: Path | str = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self._migrate_columns()
        self._ensure_defaults()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS accounts (
                    id TEXT PRIMARY KEY,
                    platform TEXT NOT NULL UNIQUE,
                    handle TEXT NOT NULL,
                    display_name TEXT NOT NULL,
                    profile_url TEXT NOT NULL,
                    niche TEXT NOT NULL,
                    bio TEXT NOT NULL,
                    status TEXT NOT NULL,
                    followers INTEGER NOT NULL DEFAULT 0,
                    baseline_followers INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS competitor_authors (
                    id TEXT PRIMARY KEY,
                    platform TEXT NOT NULL,
                    handle TEXT NOT NULL,
                    display_name TEXT NOT NULL,
                    profile_url TEXT NOT NULL,
                    niche_subtopic TEXT NOT NULL,
                    followers INTEGER NOT NULL DEFAULT 0,
                    avg_views INTEGER NOT NULL DEFAULT 0,
                    median_views INTEGER NOT NULL DEFAULT 0,
                    source TEXT NOT NULL DEFAULT 'open_public',
                    collected_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS competitor_posts (
                    id TEXT PRIMARY KEY,
                    author_id TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    title TEXT NOT NULL,
                    url TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    format TEXT NOT NULL,
                    hook_text TEXT NOT NULL,
                    delivery_style TEXT NOT NULL,
                    duration_sec INTEGER NOT NULL,
                    views INTEGER NOT NULL,
                    likes INTEGER NOT NULL,
                    comments INTEGER NOT NULL,
                    shares INTEGER NOT NULL,
                    saves INTEGER NOT NULL,
                    engagement_rate REAL NOT NULL,
                    author_median_views INTEGER NOT NULL,
                    outlier_ratio REAL NOT NULL,
                    is_outlier INTEGER NOT NULL DEFAULT 0,
                    published_at TEXT NOT NULL,
                    FOREIGN KEY (author_id) REFERENCES competitor_authors(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS videos (
                    id TEXT PRIMARY KEY,
                    slot_number INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    format TEXT NOT NULL,
                    hook TEXT NOT NULL,
                    script TEXT NOT NULL,
                    description TEXT NOT NULL,
                    hashtags_json TEXT NOT NULL,
                    subtitles_srt TEXT NOT NULL,
                    duration_sec INTEGER NOT NULL,
                    audio_track TEXT NOT NULL,
                    compliance_json TEXT NOT NULL,
                    adaptations_json TEXT NOT NULL,
                    inspired_by_json TEXT NOT NULL,
                    video_file TEXT,
                    srt_file TEXT,
                    status TEXT NOT NULL,
                    style TEXT NOT NULL DEFAULT 'cartoon_story',
                    voice TEXT NOT NULL DEFAULT 'ru-RU-DmitryNeural',
                    music_mode TEXT NOT NULL DEFAULT 'replace_builtin',
                    music_track TEXT NOT NULL DEFAULT 'calm_432hz',
                    custom_music_file TEXT NOT NULL DEFAULT '',
                    music_volume REAL NOT NULL DEFAULT 0.22,
                    subtitle_style TEXT NOT NULL DEFAULT 'capcut_pop',
                    resolution TEXT NOT NULL DEFAULT 'hd_720',
                    custom_prompt TEXT NOT NULL DEFAULT '',
                    source_clips_json TEXT NOT NULL DEFAULT '[]',
                    boost_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS publications (
                    id TEXT PRIMARY KEY,
                    video_id TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    account_handle TEXT NOT NULL,
                    adapted_title TEXT NOT NULL,
                    adapted_description TEXT NOT NULL,
                    hashtags_json TEXT NOT NULL,
                    publish_mode TEXT NOT NULL,
                    status TEXT NOT NULL,
                    visibility TEXT NOT NULL,
                    restrictions TEXT NOT NULL DEFAULT '',
                    public_url TEXT NOT NULL DEFAULT '',
                    external_post_id TEXT NOT NULL DEFAULT '',
                    screenshot_file TEXT NOT NULL DEFAULT '',
                    boost_json TEXT NOT NULL DEFAULT '{}',
                    compliance_ok INTEGER NOT NULL DEFAULT 1,
                    published_at TEXT,
                    verified_at TEXT,
                    views INTEGER NOT NULL DEFAULT 0,
                    likes INTEGER NOT NULL DEFAULT 0,
                    comments INTEGER NOT NULL DEFAULT 0,
                    shares INTEGER NOT NULL DEFAULT 0,
                    saves INTEGER NOT NULL DEFAULT 0,
                    follower_delta INTEGER NOT NULL DEFAULT 0,
                    completion_rate REAL NOT NULL DEFAULT 0.0,
                    window_hours INTEGER NOT NULL DEFAULT 48,
                    measured_at TEXT,
                    UNIQUE(video_id, platform),
                    FOREIGN KEY (video_id) REFERENCES videos(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS metric_snapshots (
                    id TEXT PRIMARY KEY,
                    publication_id TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    video_id TEXT NOT NULL,
                    window_hours INTEGER NOT NULL,
                    views INTEGER NOT NULL,
                    likes INTEGER NOT NULL,
                    comments INTEGER NOT NULL,
                    shares INTEGER NOT NULL,
                    saves INTEGER NOT NULL,
                    follower_delta INTEGER NOT NULL,
                    completion_rate REAL NOT NULL,
                    measured_at TEXT NOT NULL,
                    FOREIGN KEY (publication_id) REFERENCES publications(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS uploaded_assets (
                    id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    original_name TEXT NOT NULL,
                    stored_name TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS automation_runs (
                    id TEXT PRIMARY KEY,
                    action TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    status TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    error_detail TEXT NOT NULL DEFAULT '',
                    screenshot_file TEXT NOT NULL DEFAULT '',
                    started_at TEXT NOT NULL,
                    finished_at TEXT
                );

                CREATE TABLE IF NOT EXISTS agent_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    stage TEXT NOT NULL,
                    level TEXT NOT NULL,
                    message TEXT NOT NULL,
                    screenshot_file TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                """
            )

    def _migrate_columns(self) -> None:
        """Safely add new columns if upgrading an existing local SQLite DB."""
        migrations = {
            "videos": [
                ("style", "TEXT NOT NULL DEFAULT 'cartoon_story'"),
                ("voice", "TEXT NOT NULL DEFAULT 'ru-RU-DmitryNeural'"),
                ("music_mode", "TEXT NOT NULL DEFAULT 'replace_builtin'"),
                ("music_track", "TEXT NOT NULL DEFAULT 'calm_432hz'"),
                ("custom_music_file", "TEXT NOT NULL DEFAULT ''"),
                ("music_volume", "REAL NOT NULL DEFAULT 0.22"),
                ("subtitle_style", "TEXT NOT NULL DEFAULT 'capcut_pop'"),
                ("resolution", "TEXT NOT NULL DEFAULT 'hd_720'"),
                ("custom_prompt", "TEXT NOT NULL DEFAULT ''"),
                ("source_clips_json", "TEXT NOT NULL DEFAULT '[]'"),
                ("boost_json", "TEXT NOT NULL DEFAULT '{}'"),
            ],
            "publications": [
                ("screenshot_file", "TEXT NOT NULL DEFAULT ''"),
                ("boost_json", "TEXT NOT NULL DEFAULT '{}'"),
            ],
            "agent_logs": [
                ("screenshot_file", "TEXT NOT NULL DEFAULT ''"),
            ],
        }
        with self.connect() as conn:
            for table, cols in migrations.items():
                existing = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
                for col, decl in cols:
                    if col not in existing:
                        conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")

    def _ensure_defaults(self) -> None:
        now = utc_now_iso()
        with self.connect() as conn:
            for k, v in DEFAULT_SETTINGS.items():
                conn.execute(
                    "INSERT OR IGNORE INTO settings (key, value_json, updated_at) VALUES (?, ?, ?)",
                    (k, json.dumps(v, ensure_ascii=False), now),
                )

            existing_accounts = conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
            if existing_accounts == 0:
                default_accounts = [
                    (
                        "acc-tiktok",
                        "tiktok",
                        "@mindspace.zen",
                        "MindSpace · Психология и Осознанность",
                        "https://www.tiktok.com/@mindspace.zen",
                        "Психология и духовные практики",
                        "Спокойный ум за 30 секунд · психология тревоги, дыхание и практики осознанности",
                        "ready",
                        142,
                        0,
                        now,
                        now,
                    ),
                    (
                        "acc-instagram",
                        "instagram",
                        "@mindspace.zen",
                        "MindSpace | Психология & Практики",
                        "https://www.instagram.com/mindspace.zen/",
                        "Психология и духовные практики",
                        "Короткие практики против тревоги и выгорания · мягкая психология на каждый день",
                        "ready",
                        118,
                        0,
                        now,
                        now,
                    ),
                    (
                        "acc-youtube",
                        "youtube",
                        "@MindSpaceZenShorts",
                        "MindSpace — Психология и Осознанность",
                        "https://www.youtube.com/@MindSpaceZenShorts",
                        "Психология и духовные практики",
                        "Shorts о психологии, внутреннем балансе, дыхательных практиках и осознанности",
                        "ready",
                        96,
                        0,
                        now,
                        now,
                    ),
                ]
                conn.executemany(
                    """
                    INSERT INTO accounts (
                        id, platform, handle, display_name, profile_url, niche, bio,
                        status, followers, baseline_followers, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    default_accounts,
                )

    def get_settings(self) -> dict[str, Any]:
        with self.connect() as conn:
            rows = conn.execute("SELECT key, value_json FROM settings").fetchall()
        result = dict(DEFAULT_SETTINGS)
        for row in rows:
            try:
                result[row["key"]] = json.loads(row["value_json"])
            except json.JSONDecodeError:
                result[row["key"]] = row["value_json"]
        return result

    def update_settings(self, patch: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        with self.connect() as conn:
            for k, v in patch.items():
                if v is not None:
                    conn.execute(
                        """
                        INSERT INTO settings (key, value_json, updated_at)
                        VALUES (?, ?, ?)
                        ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at
                        """,
                        (k, json.dumps(v, ensure_ascii=False), now),
                    )
        return self.get_settings()

    def log(self, stage: str, message: str, level: str = "info", screenshot_file: str = "") -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO agent_logs (stage, level, message, screenshot_file, created_at) VALUES (?, ?, ?, ?, ?)",
                (stage, level, message, screenshot_file, utc_now_iso()),
            )
            conn.execute(
                "DELETE FROM agent_logs WHERE id NOT IN (SELECT id FROM agent_logs ORDER BY id DESC LIMIT 200)"
            )

    def get_logs(self, limit: int = 40) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT id, stage, level, message, screenshot_file, created_at FROM agent_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["screenshot_url"] = f"/api/shots/{d['screenshot_file']}" if d.get("screenshot_file") else None
            out.append(d)
        return out

    def record_run(
        self,
        run_id: str,
        action: str,
        platform: str,
        status: str,
        summary: str,
        error_detail: str = "",
        screenshot_file: str = "",
    ) -> None:
        now = utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO automation_runs (
                    id, action, platform, status, summary, error_detail, screenshot_file, started_at, finished_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    status=excluded.status,
                    summary=excluded.summary,
                    error_detail=excluded.error_detail,
                    screenshot_file=excluded.screenshot_file,
                    finished_at=excluded.finished_at
                """,
                (run_id, action, platform, status, summary, error_detail, screenshot_file, now, now),
            )

    def get_runs(self, limit: int = 25) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM automation_runs ORDER BY started_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["screenshot_url"] = f"/api/shots/{d['screenshot_file']}" if d.get("screenshot_file") else None
            out.append(d)
        return out
