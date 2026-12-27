import type {
  AccountItem,
  CompetitorsResponse,
  MetricsSummaryResponse,
  OverviewResponse,
  Platform,
  PublicationItem,
  SettingsResponse,
  VideoItem,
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

  runFullCycle: (renderMp4 = true) =>
    request<{
      videos_count: number;
      publications_count: number;
      verified_count: number;
    }>(`/api/agent/run-full-cycle?render_mp4=${renderMp4}`, { method: 'POST' }),

  updateAccount: (platform: Platform, patch: Partial<AccountItem>) =>
    request<AccountItem>(`/api/accounts/${platform}`, {
      method: 'PUT',
      body: JSON.stringify(patch),
    }),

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

  getVideos: () => request<VideoItem[]>('/api/videos'),

  generateVideos: (count = 3, render_mp4 = true) =>
    request<{ videos: VideoItem[]; count: number }>('/api/videos/generate', {
      method: 'POST',
      body: JSON.stringify({ count, render_mp4, use_llm: true }),
    }),

  updateVideo: (videoId: string, patch: Partial<VideoItem>) =>
    request<VideoItem>(`/api/videos/${videoId}`, {
      method: 'PUT',
      body: JSON.stringify(patch),
    }),

  rerenderVideo: (videoId: string) =>
    request<VideoItem>(`/api/videos/${videoId}/render`, { method: 'POST' }),

  getPublications: () => request<PublicationItem[]>('/api/publications'),

  publishAll: (mode: 'auto' | 'sandbox' | 'live' | 'webhook' = 'auto', videoIds: string[] = []) =>
    request<{ publications: PublicationItem[]; count: number }>('/api/publications/publish', {
      method: 'POST',
      body: JSON.stringify({
        video_ids: videoIds,
        platforms: ['tiktok', 'instagram', 'youtube'],
        mode,
      }),
    }),

  verifyPublications: (liveHttpCheck = false) =>
    request<{ publications: PublicationItem[]; verified_count: number }>(
      `/api/publications/verify?live_http_check=${liveHttpCheck}`,
      { method: 'POST' },
    ),

  updatePublication: (
    pubId: string,
    patch: {
      public_url?: string;
      status?: string;
      visibility?: string;
      restrictions?: string;
    },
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
