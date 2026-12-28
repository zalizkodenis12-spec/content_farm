from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

Platform = Literal["tiktok", "instagram", "youtube"]
AllPlatform = Literal["tiktok", "instagram", "youtube", "whatsapp", "facebook"]
VideoStyle = Literal["cartoon_story", "mindful_motion", "clip_montage", "veo_ai", "minimal_cards"]
MusicMode = Literal["replace_builtin", "replace_custom", "keep_with_music", "voice_only", "muted_for_platform"]
SubtitleStyle = Literal["capcut_pop", "minimal_mint", "classic_card", "none"]
ResolutionMode = Literal["hd_720", "fhd_1080"]


class AccountCreate(BaseModel):
    platform: AllPlatform
    handle: str = Field(..., min_length=1)
    display_name: str = Field(..., min_length=1)
    profile_url: str = Field(default="")
    niche: str = "Психология и духовные практики"
    bio: str = ""
    chrome_profile: str = "default"
    status: Literal["ready", "connected", "needs_auth", "limited", "suspended"] = "connected"
    followers: int = Field(default=0, ge=0)
    is_active: bool = True


class AccountUpdate(BaseModel):
    handle: Optional[str] = None
    display_name: Optional[str] = None
    profile_url: Optional[str] = None
    niche: Optional[str] = None
    bio: Optional[str] = None
    chrome_profile: Optional[str] = None
    status: Optional[Literal["ready", "connected", "needs_auth", "limited", "suspended"]] = None
    health_status: Optional[Literal["active", "warning", "limited_reach", "blocked", "unchecked"]] = None
    restriction_note: Optional[str] = None
    followers: Optional[int] = None
    baseline_followers: Optional[int] = None
    is_active: Optional[bool] = None


class InterimReportCreate(BaseModel):
    report_type: Literal["started", "checkpoint_2h", "finished"] = "checkpoint_2h"
    done_summary: str = Field(..., min_length=2)
    result_summary: str = ""
    in_progress: str = ""
    drive_sheet_url: str = ""


class OutreachEntryCreate(BaseModel):
    channel: Literal["whatsapp", "facebook", "real_estate"]
    name: str = Field(..., min_length=1)
    contact_or_url: str = ""
    status: str = "В работе"
    reply_or_proof: str = ""
    reason_if_not_sent: str = ""


class WorkspaceStateUpdate(BaseModel):
    state: dict[str, Any]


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


class LiveScrapeRequest(BaseModel):
    query: str = Field(default="психология тревожность осознанность", min_length=2)
    platforms: list[Platform] = Field(default_factory=lambda: ["youtube", "tiktok"])
    max_per_platform: int = Field(default=12, ge=3, le=40)
    headless: bool = False


class BoostSettings(BaseModel):
    allow_comments: bool = True
    allow_duet: bool = True
    allow_stitch: bool = True
    allow_download: bool = True
    tiktok_boost_tag: str = "#CreatorSearchInsights"
    instagram_boost_tag: str = "#reels"
    youtube_boost_tag: str = "#shorts"
    stop_before_publish: bool = True


class CreateCustomVideoRequest(BaseModel):
    title: Optional[str] = None
    topic: str = Field(default="Психология и осознанность", min_length=2)
    custom_prompt: str = Field(default="", max_length=2500)
    style: VideoStyle = "cartoon_story"
    voice: str = "ru-RU-DmitryNeural"
    music_mode: MusicMode = "replace_builtin"
    music_track: str = "calm_432hz"
    custom_music_file: Optional[str] = None
    music_volume: float = Field(default=0.22, ge=0.0, le=1.0)
    subtitle_style: SubtitleStyle = "capcut_pop"
    resolution: ResolutionMode = "hd_720"
    duration_sec: int = Field(default=20, ge=8, le=60)
    source_clips: list[str] = Field(default_factory=list)
    hashtags_4: list[str] = Field(default_factory=list)
    boost: BoostSettings = Field(default_factory=BoostSettings)
    render_mp4: bool = True
    use_llm: bool = True


class GenerateVideosRequest(BaseModel):
    count: int = Field(default=3, ge=1, le=5)
    style: VideoStyle = "cartoon_story"
    voice: str = "ru-RU-DmitryNeural"
    music_mode: MusicMode = "replace_builtin"
    music_track: str = "calm_432hz"
    music_volume: float = Field(default=0.22, ge=0.0, le=1.0)
    subtitle_style: SubtitleStyle = "capcut_pop"
    resolution: ResolutionMode = "hd_720"
    duration_sec: int = Field(default=20, ge=8, le=60)
    topic_override: Optional[str] = None
    custom_prompt: str = ""
    render_mp4: bool = True
    use_llm: bool = True
    use_tts: bool = True


class VideoUpdateRequest(BaseModel):
    title: Optional[str] = None
    topic: Optional[str] = None
    hook: Optional[str] = None
    script: Optional[str] = None
    description: Optional[str] = None
    subtitles_srt: Optional[str] = None
    duration_sec: Optional[int] = None
    hashtags: Optional[list[str]] = None
    style: Optional[VideoStyle] = None
    voice: Optional[str] = None
    music_mode: Optional[MusicMode] = None
    music_track: Optional[str] = None
    custom_music_file: Optional[str] = None
    music_volume: Optional[float] = None
    subtitle_style: Optional[SubtitleStyle] = None
    resolution: Optional[ResolutionMode] = None
    custom_prompt: Optional[str] = None
    source_clips: Optional[list[str]] = None
    boost: Optional[BoostSettings] = None
    adaptations: Optional[dict[str, Any]] = None


class PublishRequest(BaseModel):
    video_ids: list[str] = Field(default_factory=list)
    platforms: list[Platform] = Field(default_factory=lambda: ["tiktok", "instagram", "youtube"])
    account_ids: dict[str, str] = Field(default_factory=dict)
    mode: Literal["auto", "playwright_live", "sandbox", "live_api", "webhook"] = "auto"
    stop_before_publish: Optional[bool] = None
    allow_comments: bool = True
    allow_duet: bool = True
    allow_stitch: bool = True
    tiktok_boost_tag: Optional[str] = None


class PublicationUpdateRequest(BaseModel):
    public_url: Optional[str] = None
    status: Optional[Literal["draft", "scheduled", "published", "sandbox_published", "limited", "failed", "ready_for_click"]] = None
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


class BrowserLaunchRequest(BaseModel):
    start_url: str = "https://www.tiktok.com/tiktokstudio/upload"
    port: int = Field(default=9222, ge=1024, le=65535)


class BrowserNavigateRequest(BaseModel):
    url: str = Field(..., min_length=4)


class FlowPromptRequest(BaseModel):
    prompt: str = Field(..., min_length=5)
    aspect_ratio: str = "9:16"


class SettingsUpdateRequest(BaseModel):
    niche: Optional[str] = None
    dry_run: Optional[bool] = None
    outlier_threshold: Optional[float] = Field(default=None, ge=1.2, le=10.0)
    comparison_window_hours: Optional[int] = Field(default=None, ge=6, le=720)
    cdp_url: Optional[str] = None
    stop_before_publish: Optional[bool] = None
    tiktok_boost_tag: Optional[str] = None
    instagram_boost_tag: Optional[str] = None
    youtube_boost_tag: Optional[str] = None
    drive_sheet_url: Optional[str] = None
    openai_api_key: Optional[str] = None
    gemini_api_key: Optional[str] = None
    youtube_api_key: Optional[str] = None
    youtube_access_token: Optional[str] = None
    tiktok_access_token: Optional[str] = None
    instagram_access_token: Optional[str] = None
    instagram_user_id: Optional[str] = None
    publish_webhook_url: Optional[str] = None
