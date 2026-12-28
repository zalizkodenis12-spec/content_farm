export type Platform = 'tiktok' | 'instagram' | 'youtube';
export type AllPlatform = 'tiktok' | 'instagram' | 'youtube' | 'whatsapp' | 'facebook';

export type TabKey = 'overview' | 'browser' | 'competitors' | 'studio' | 'publish' | 'metrics';

export type VideoStyle = 'cartoon_story' | 'mindful_motion' | 'clip_montage' | 'veo_ai' | 'minimal_cards';
export type MusicMode = 'replace_builtin' | 'replace_custom' | 'keep_with_music' | 'voice_only' | 'muted_for_platform';
export type SubtitleStyle = 'capcut_pop' | 'minimal_mint' | 'classic_card' | 'none';
export type ResolutionMode = 'hd_720' | 'fhd_1080';

export interface ToastItem {
  id: string;
  title: string;
  message?: string;
  variant: 'info' | 'success' | 'warning';
}

export interface AccountItem {
  id: string;
  platform: AllPlatform;
  handle: string;
  display_name: string;
  profile_url: string;
  niche: string;
  bio: string;
  chrome_profile?: string;
  status: 'ready' | 'connected' | 'needs_auth' | 'limited' | 'suspended';
  health_status?: string;
  restriction_note?: string;
  last_checked_at?: string | null;
  is_active?: number;
  followers: number;
  baseline_followers: number;
  created_at: string;
  updated_at: string;
}

export interface InterimReportItem {
  id: string;
  report_type: 'started' | 'checkpoint_2h' | 'finished';
  done_summary: string;
  result_summary: string;
  in_progress: string;
  drive_sheet_url: string;
  created_at: string;
}

export interface OutreachEntryItem {
  id: string;
  channel: 'whatsapp' | 'facebook' | 'real_estate';
  name: string;
  contact_or_url: string;
  status: string;
  sent_at?: string | null;
  reply_or_proof: string;
  reason_if_not_sent: string;
  created_at: string;
}

export interface AgentLog {
  id: number;
  stage: string;
  level: string;
  message: string;
  screenshot_url?: string | null;
  created_at: string;
}

export interface AutomationRun {
  id: string;
  action: string;
  platform: string;
  status: string;
  summary: string;
  error_detail: string;
  screenshot_url?: string | null;
  started_at: string;
  finished_at?: string;
}

export interface BrowserTabInfo {
  id?: string;
  title: string;
  url: string;
}

export interface BrowserStatusResponse {
  connected: boolean;
  local_cdp: {
    connected: boolean;
    cdp_url: string;
    browser: string;
    tabs: BrowserTabInfo[];
    tabs_count: number;
  };
  remote_runner: {
    remote_runner_connected: boolean;
    machine_name: string;
    cdp_connected: boolean;
    browser?: string;
    tabs: BrowserTabInfo[];
  };
  runs: AutomationRun[];
  logs: AgentLog[];
}

export interface SuperResultWinner {
  platform: Platform;
  publication_id: string;
  video_id: string;
  video_title: string;
  public_url: string;
  views: number;
  peer_median_views: number;
  lift_ratio: number;
  follower_delta: number;
  measured_at: string;
  window_hours: number;
}

export interface SuperResultSummary {
  achieved: boolean;
  headline: string;
  winner: SuperResultWinner | null;
  all_winners: SuperResultWinner[];
  measured_at: string;
}

export interface OverviewResponse {
  niche: string;
  dry_run: boolean;
  browser: {
    cdp_connected: boolean;
    local_cdp: {
      connected: boolean;
      browser: string;
      tabs_count: number;
    };
    remote_runner: {
      remote_runner_connected: boolean;
      machine_name: string;
      cdp_connected: boolean;
    };
  };
  accounts: AccountItem[];
  pipeline: {
    accounts_ready: number;
    competitors_collected: number;
    competitor_posts: number;
    outliers_detected: number;
    videos_created: number;
    publications_count: number;
    publications_verified: number;
    super_result_achieved: boolean;
  };
  metrics_totals: {
    views: number;
    reactions: number;
    follower_delta: number;
    measured_at: string;
  };
  super_result: SuperResultSummary;
  settings: {
    niche: string;
    dry_run: boolean;
    outlier_threshold: number;
    comparison_window_hours: number;
    cdp_url: string;
    stop_before_publish: boolean;
    tiktok_boost_tag: string;
    has_openai_key: boolean;
    has_gemini_key: boolean;
    has_webhook: boolean;
  };
  logs: AgentLog[];
  runs: AutomationRun[];
}

export interface CompetitorAuthor {
  id: string;
  platform: Platform;
  handle: string;
  display_name: string;
  profile_url: string;
  niche_subtopic: string;
  followers: number;
  avg_views: number;
  median_views: number;
  source: string;
  collected_at: string;
}

export interface CompetitorPost {
  id: string;
  author_id: string;
  platform: Platform;
  title: string;
  url: string;
  topic: string;
  format: string;
  hook_text: string;
  delivery_style: string;
  duration_sec: number;
  views: number;
  likes: number;
  comments: number;
  shares: number;
  saves: number;
  engagement_rate: number;
  author_median_views: number;
  outlier_ratio: number;
  is_outlier: number;
  published_at: string;
  author_handle: string;
  author_name: string;
  author_followers: number;
  author_profile_url: string;
  niche_subtopic: string;
}

export interface CompetitorAnalysis {
  threshold: number;
  total_authors: number;
  total_posts: number;
  outlier_count: number;
  avg_outlier_ratio: number;
  avg_outlier_duration_sec: number;
  avg_baseline_duration_sec: number;
  platform_breakdown: Record<
    Platform,
    {
      authors: number;
      posts: number;
      outliers: number;
      avg_outlier_ratio: number;
      avg_duration_outliers: number;
    }
  >;
  top_topics: {
    topic: string;
    outlier_count: number;
    avg_outlier_ratio: number;
    avg_er: number;
    avg_duration_sec: number;
    why_it_works: string;
  }[];
  top_formats: {
    format: string;
    outlier_count: number;
    avg_outlier_ratio: number;
    avg_duration_sec: number;
    save_rate_pct: number;
  }[];
  top_hooks: {
    pattern: string;
    example: string;
    avg_lift: string;
    recommendation: string;
  }[];
  delivery_insights: {
    dimension: string;
    finding: string;
    action: string;
  }[];
  top_outliers: CompetitorPost[];
}

export interface CompetitorsResponse {
  authors: CompetitorAuthor[];
  posts: CompetitorPost[];
  analysis: CompetitorAnalysis;
}

export interface PlatformAdaptation {
  platform: Platform;
  title: string;
  description: string;
  hashtags: string[];
  aspect_ratio: string;
  safe_zone: string;
  audio_note: string;
  boost_notes?: string;
  duration_sec: number;
}

export interface UploadedAsset {
  id: string;
  kind: 'clip' | 'music';
  original_name: string;
  stored_name: string;
  size_bytes: number;
  created_at: string;
}

export interface StudioOptionsResponse {
  voices: { id: string; label: string }[];
  music_tracks: { id: string; label: string }[];
  styles: { id: VideoStyle; label: string }[];
  uploaded_assets: UploadedAsset[];
}

export interface VideoItem {
  id: string;
  slot_number: number;
  title: string;
  topic: string;
  format: string;
  hook: string;
  script: string;
  description: string;
  hashtags: string[];
  subtitles_srt: string;
  duration_sec: number;
  audio_track: string;
  compliance: {
    copyright_free_audio: boolean;
    no_medical_claims: boolean;
    vertical_9_16: boolean;
    subtitles_included: boolean;
    platform_rules_checked: boolean;
    note: string;
  };
  adaptations: Record<Platform, PlatformAdaptation>;
  inspired_by: {
    post_id?: string;
    handle: string;
    ratio: number;
    reason: string;
  }[];
  video_file: string | null;
  video_url: string | null;
  srt_url: string | null;
  status: string;
  style: VideoStyle;
  voice: string;
  music_mode: MusicMode;
  music_track: string;
  custom_music_file: string;
  music_volume: number;
  subtitle_style: SubtitleStyle;
  resolution: ResolutionMode;
  custom_prompt: string;
  source_clips: string[];
  boost: {
    allow_comments?: boolean;
    allow_duet?: boolean;
    allow_stitch?: boolean;
    allow_download?: boolean;
    tiktok_boost_tag?: string;
    instagram_boost_tag?: string;
    youtube_boost_tag?: string;
    stop_before_publish?: boolean;
  };
  created_at: string;
  updated_at: string;
}

export interface PublicationItem {
  id: string;
  video_id: string;
  video_title: string;
  video_slot: number;
  platform: Platform;
  account_handle: string;
  adapted_title: string;
  adapted_description: string;
  hashtags: string[];
  publish_mode: string;
  status: string;
  visibility: string;
  restrictions: string;
  public_url: string;
  external_post_id: string;
  screenshot_url?: string | null;
  boost?: Record<string, unknown>;
  compliance_ok: boolean;
  published_at: string | null;
  verified_at: string | null;
  views: number;
  likes: number;
  comments: number;
  shares: number;
  saves: number;
  follower_delta: number;
  completion_rate: number;
  window_hours: number;
  measured_at: string | null;
  reactions?: number;
  engagement_rate?: number;
  is_platform_winner?: boolean;
  relative_score?: number;
}

export interface PlatformComparison {
  platform: Platform;
  window_hours: number;
  total_views: number;
  total_reactions: number;
  total_follower_delta: number;
  winner_video_id: string | null;
  winner_video_title?: string;
  winner_lift_vs_peers: number;
  items: PublicationItem[];
}

export interface MetricsSummaryResponse {
  window_hours: number;
  measured_at: string;
  total_publications: number;
  total_views: number;
  total_reactions: number;
  total_likes: number;
  total_comments: number;
  total_shares: number;
  total_saves: number;
  total_follower_delta: number;
  accounts: AccountItem[];
  platform_comparisons: PlatformComparison[];
  super_result: SuperResultSummary;
}

export interface SettingsResponse {
  niche: string;
  dry_run: boolean;
  outlier_threshold: number;
  comparison_window_hours: number;
  cdp_url: string;
  stop_before_publish: boolean;
  tiktok_boost_tag: string;
  instagram_boost_tag: string;
  youtube_boost_tag: string;
  openai_api_key: string;
  gemini_api_key: string;
  youtube_api_key: string;
  youtube_access_token: string;
  tiktok_access_token: string;
  instagram_access_token: string;
  instagram_user_id: string;
  publish_webhook_url: string;
}
