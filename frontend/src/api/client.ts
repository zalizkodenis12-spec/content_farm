import type {
  AccountItem,
  BrowserStatusResponse,
  CompetitorsResponse,
  MetricsSummaryResponse,
  MusicMode,
  OverviewResponse,
  Platform,
  PublicationItem,
  ResolutionMode,
  SettingsResponse,
  StudioOptionsResponse,
  SubtitleStyle,
  UploadedAsset,
  VideoItem,
  VideoStyle,
} from '../types/api';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  });
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const data = await resp.json();
      if (data?.detail) detail = String(data.detail);
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return resp.json() as Promise<T>;
}

export const api = {
  getOverview: () => request<OverviewResponse>('/api/overview'),

  runFullCycle: (renderMp4 = true, useTts = true) =>
    request<{ videos_count: number; publications_count: number; verified_count: number }>(
      `/api/agent/run-full-cycle?render_mp4=${renderMp4}&use_tts=${useTts}`,
      { method: 'POST' },
    ),

  // Live Browser / Playwright CDP
  getBrowserStatus: () => request<BrowserStatusResponse>('/api/browser/status'),

  launchChrome: (start_url = 'https://www.tiktok.com/tiktokstudio/upload', port = 9222) =>
    request<{ ok: boolean; error?: string; cdp_url?: string }>('/api/browser/launch', {
      method: 'POST',
      body: JSON.stringify({ start_url, port }),
    }),

  navigateChrome: (url: string) =>
    request<{ ok: boolean; title?: string; url?: string; screenshot_url?: string; error?: string }>(
      '/api/browser/navigate',
      { method: 'POST', body: JSON.stringify({ url }) },
    ),

  screenshotChrome: () =>
    request<{ ok: boolean; title?: string; url?: string; screenshot_url?: string; error?: string }>(
      '/api/browser/screenshot',
      { method: 'POST' },
    ),

  launchGoogleFlow: (prompt: string, aspect_ratio = '9:16') =>
    request<{ ok: boolean; message?: string; screenshot_url?: string; error?: string }>(
      '/api/browser/google-flow',
      { method: 'POST', body: JSON.stringify({ prompt, aspect_ratio }) },
    ),

  // Accounts
  updateAccount: (platform: Platform, patch: Partial<AccountItem>) =>
    request<AccountItem>(`/api/accounts/${platform}`, {
      method: 'PUT',
      body: JSON.stringify(patch),
    }),

  // Competitors & Live Playwright Scraper
  getCompetitors: (params: {
    platform?: string;
    topic?: string;
    outliers_only?: boolean;
    search?: string;
    sort?: string;
  } = {}) => {
    const sp = new URLSearchParams();
    if (params.platform && params.platform !== 'all') sp.set('platform', params.platform);
    if (params.topic && params.topic !== 'all') sp.set('topic', params.topic);
    if (params.outliers_only) sp.set('outliers_only', 'true');
    if (params.search) sp.set('search', params.search);
    if (params.sort) sp.set('sort', params.sort);
    const qs = sp.toString();
    return request<CompetitorsResponse>(`/api/competitors${qs ? `?${qs}` : ''}`);
  },

  collectCompetitors: (payload: {
    target_authors?: number;
    youtube_channel_ids?: string[];
    reset_existing?: boolean;
  }) =>
    request<{ summary: { authors_collected: number; posts_collected: number; outliers_detected: number } }>(
      '/api/competitors/collect',
      { method: 'POST', body: JSON.stringify(payload) },
    ),

  scrapeLive: (payload: {
    query: string;
    platforms: Platform[];
    max_per_platform: number;
    headless: boolean;
  }) =>
    request<{ ok: boolean; scraped_count: number; outliers_total: number; screenshots: string[]; errors: string[] }>(
      '/api/competitors/scrape-live',
      { method: 'POST', body: JSON.stringify(payload) },
    ),

  // Studio & Custom Video Production
  getStudioOptions: () => request<StudioOptionsResponse>('/api/studio/options'),

  uploadAsset: async (kind: 'clip' | 'music', file: File): Promise<UploadedAsset> => {
    const fd = new FormData();
    fd.append('kind', kind);
    fd.append('file', file);
    const resp = await fetch('/api/assets/upload', { method: 'POST', body: fd });
    if (!resp.ok) throw new Error(`Upload HTTP ${resp.status}`);
    return resp.json() as Promise<UploadedAsset>;
  },

  getVideos: () => request<VideoItem[]>('/api/videos'),

  generateVideos: (payload: {
    count?: number;
    style?: VideoStyle;
    voice?: string;
    music_mode?: MusicMode;
    music_track?: string;
    music_volume?: number;
    subtitle_style?: SubtitleStyle;
    resolution?: ResolutionMode;
    duration_sec?: number;
    render_mp4?: boolean;
  }) =>
    request<{ videos: VideoItem[]; count: number }>('/api/videos/generate', {
      method: 'POST',
      body: JSON.stringify({ count: 3, render_mp4: true, use_llm: true, use_tts: true, ...payload }),
    }),

  createCustomVideo: (payload: {
    title?: string;
    topic: string;
    custom_prompt: string;
    style: VideoStyle;
    voice: string;
    music_mode: MusicMode;
    music_track: string;
    custom_music_file?: string;
    music_volume: number;
    subtitle_style: SubtitleStyle;
    resolution: ResolutionMode;
    duration_sec: number;
    source_clips: string[];
    hashtags_4: string[];
    boost: {
      allow_comments: boolean;
      allow_duet: boolean;
      allow_stitch: boolean;
      allow_download: boolean;
      tiktok_boost_tag: string;
      instagram_boost_tag: string;
      youtube_boost_tag: string;
      stop_before_publish: boolean;
    };
    render_mp4: boolean;
  }) =>
    request<VideoItem>('/api/videos/custom', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateVideo: (videoId: string, patch: Partial<VideoItem>) =>
    request<VideoItem>(`/api/videos/${videoId}`, {
      method: 'PUT',
      body: JSON.stringify(patch),
    }),

  rerenderVideo: (videoId: string) =>
    request<VideoItem>(`/api/videos/${videoId}/render`, { method: 'POST' }),

  deleteVideo: (videoId: string) =>
    request<{ deleted: boolean }>(`/api/videos/${videoId}`, { method: 'DELETE' }),

  // Publications
  getPublications: () => request<PublicationItem[]>('/api/publications'),

  publishVideos: (payload: {
    video_ids?: string[];
    platforms?: Platform[];
    mode: 'auto' | 'playwright_live' | 'sandbox' | 'live_api' | 'webhook';
    stop_before_publish?: boolean;
    allow_comments?: boolean;
    allow_duet?: boolean;
    allow_stitch?: boolean;
    tiktok_boost_tag?: string;
  }) =>
    request<{ publications: PublicationItem[]; count: number }>('/api/publications/publish', {
      method: 'POST',
      body: JSON.stringify({
        video_ids: payload.video_ids || [],
        platforms: payload.platforms || ['tiktok', 'instagram', 'youtube'],
        mode: payload.mode,
        stop_before_publish: payload.stop_before_publish,
        allow_comments: payload.allow_comments ?? true,
        allow_duet: payload.allow_duet ?? true,
        allow_stitch: payload.allow_stitch ?? true,
        tiktok_boost_tag: payload.tiktok_boost_tag,
      }),
    }),

  verifyPublications: (liveHttpCheck = false) =>
    request<{ publications: PublicationItem[]; verified_count: number }>(
      `/api/publications/verify?live_http_check=${liveHttpCheck}`,
      { method: 'POST' },
    ),

  updatePublication: (
    pubId: string,
    patch: { public_url?: string; status?: string; visibility?: string; restrictions?: string },
  ) =>
    request<PublicationItem>(`/api/publications/${pubId}`, {
      method: 'PUT',
      body: JSON.stringify(patch),
    }),

  updatePublicationMetrics: (
    pubId: string,
    payload: {
      views: number;
      likes: number;
      comments: number;
      shares: number;
      saves: number;
      follower_delta: number;
      completion_rate: number;
      window_hours: number;
    },
  ) =>
    request<PublicationItem>(`/api/publications/${pubId}/metrics`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  getMetricsSummary: () => request<MetricsSummaryResponse>('/api/metrics/summary'),

  getSettings: () => request<SettingsResponse>('/api/settings'),

  updateSettings: (patch: Partial<SettingsResponse>) =>
    request<SettingsResponse>('/api/settings', {
      method: 'PUT',
      body: JSON.stringify(patch),
    }),
};
