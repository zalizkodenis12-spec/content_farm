from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

Platform = Literal["tiktok", "instagram", "youtube"]


class AccountUpdate(BaseModel):
    handle: Optional[str] = None
    display_name: Optional[str] = None
    profile_url: Optional[str] = None
    niche: Optional[str] = None
    bio: Optional[str] = None
    status: Optional[Literal["ready", "connected", "needs_auth"]] = None
    followers: Optional[int] = None
    baseline_followers: Optional[int] = None


class CompetitorAuthorCreate(BaseModel):
    platform: Platform
    handle: str = Field(..., min_length=1)
    display_name: str = Field(..., min_length=1)
    profile_url: str = Field(..., min_length=4)
    niche_subtopic: str = "Осознанность"
    followers: int = 15000
    avg_views: int = 8000
    median_views: int = 6500
    source: str = "manual_public"


class CompetitorPostCreate(BaseModel):
    author_id: str
    platform: Platform
    title: str
    url: str
    topic: str
    format: str
    hook_text: str
    duration_sec: int = Field(default=32, ge=5, le=180)
    views: int = Field(default=0, ge=0)
    likes: int = Field(default=0, ge=0)
    comments: int = Field(default=0, ge=0)
    shares: int = Field(default=0, ge=0)
    saves: int = Field(default=0, ge=0)
    published_at: Optional[str] = None


class CollectRequest(BaseModel):
    target_authors: int = Field(default=52, ge=10, le=100)
    youtube_channel_ids: list[str] = Field(default_factory=list)
    reset_existing: bool = False


class GenerateVideosRequest(BaseModel):
    count: int = Field(default=3, ge=1, le=5)
    render_mp4: bool = True
    use_llm: bool = True
    seed_post_ids: list[str] = Field(default_factory=list)


class VideoUpdateRequest(BaseModel):
    title: Optional[str] = None
    topic: Optional[str] = None
    hook: Optional[str] = None
    script: Optional[str] = None
    description: Optional[str] = None
    subtitles_srt: Optional[str] = None
    duration_sec: Optional[int] = None
    hashtags: Optional[list[str]] = None
    adaptations: Optional[dict[str, Any]] = None


class PublishRequest(BaseModel):
    video_ids: list[str] = Field(default_factory=list)
    platforms: list[Platform] = Field(default_factory=lambda: ["tiktok", "instagram", "youtube"])
    mode: Literal["auto", "sandbox", "live", "webhook"] = "auto"


class PublicationUpdateRequest(BaseModel):
    public_url: Optional[str] = None
    status: Optional[Literal["draft", "scheduled", "published", "sandbox_published", "limited", "failed"]] = None
    visibility: Optional[Literal["pending", "public", "unlisted", "limited", "removed"]] = None
    restrictions: Optional[str] = None
    adapted_title: Optional[str] = None
    adapted_description: Optional[str] = None


class MetricsUpdateRequest(BaseModel):
    views: int = Field(..., ge=0)
    likes: int = Field(default=0, ge=0)
    comments: int = Field(default=0, ge=0)
    shares: int = Field(default=0, ge=0)
    saves: int = Field(default=0, ge=0)
    follower_delta: int = Field(default=0)
    completion_rate: float = Field(default=0.0, ge=0.0, le=100.0)
    window_hours: int = Field(default=48, ge=1, le=720)


class SettingsUpdateRequest(BaseModel):
    niche: Optional[str] = None
    dry_run: Optional[bool] = None
    outlier_threshold: Optional[float] = Field(default=None, ge=1.2, le=10.0)
    comparison_window_hours: Optional[int] = Field(default=None, ge=6, le=720)
    openai_api_key: Optional[str] = None
    gemini_api_key: Optional[str] = None
    youtube_api_key: Optional[str] = None
    youtube_access_token: Optional[str] = None
    tiktok_access_token: Optional[str] = None
    instagram_access_token: Optional[str] = None
    instagram_user_id: Optional[str] = None
    publish_webhook_url: Optional[str] = None
