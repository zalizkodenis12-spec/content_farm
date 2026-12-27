import type { Platform } from '../types/api';

export function formatNum(n: number | null | undefined): string {
  const val = Number(n ?? 0);
  if (val >= 1_000_000) return `${(val / 1_000_000).toFixed(1)}M`;
  if (val >= 10_000) return `${(val / 1_000).toFixed(1)}K`;
  return val.toLocaleString('ru-RU');
}

export function formatDateShort(iso: string | null | undefined): string {
  if (!iso) return '—';
  try {
    const d = new Date(iso);
    return d.toLocaleString('ru-RU', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return iso;
  }
}

export function platformLabel(p: Platform | string): string {
  if (p === 'tiktok') return 'TikTok';
  if (p === 'instagram') return 'Instagram Reels';
  if (p === 'youtube') return 'YouTube Shorts';
  return String(p);
}

export function platformShort(p: Platform | string): string {
  if (p === 'tiktok') return 'TikTok';
  if (p === 'instagram') return 'Instagram';
  if (p === 'youtube') return 'YouTube';
  return String(p);
}

export function statusLabel(status: string): string {
  const map: Record<string, string> = {
    ready: 'Готов',
    connected: 'Подключён',
    needs_auth: 'Нужен токен',
    published: 'Опубликовано',
    sandbox_published: 'Sandbox · Опубликовано',
    draft: 'Черновик',
    scheduled: 'Запланировано',
    limited: 'Ограничено',
    failed: 'Ошибка',
    public: 'Публично',
    pending: 'Проверка',
    unlisted: 'По ссылке',
  };
  return map[status] || status;
}
