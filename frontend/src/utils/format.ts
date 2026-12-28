import type { AllPlatform, Platform } from '../types/api';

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

export function platformLabel(p: Platform | AllPlatform | string): string {
  if (p === 'tiktok') return 'TikTok';
  if (p === 'instagram') return 'Instagram Reels';
  if (p === 'youtube') return 'YouTube Shorts';
  if (p === 'whatsapp') return 'WhatsApp';
  if (p === 'facebook') return 'Facebook';
  return String(p);
}

export function platformShort(p: Platform | AllPlatform | string): string {
  if (p === 'tiktok') return 'TikTok';
  if (p === 'instagram') return 'Instagram';
  if (p === 'youtube') return 'YouTube';
  if (p === 'whatsapp') return 'WhatsApp';
  if (p === 'facebook') return 'Facebook';
  return String(p);
}

export function statusLabel(status: string): string {
  const map: Record<string, string> = {
    ready: 'Готов',
    connected: 'Подключён',
    needs_auth: 'Нужен вход',
    needs_login: 'Нужен вход в Chrome',
    active: 'Активен · Без ограничений',
    warning: 'Внимание',
    limited_reach: 'Ограничение показов',
    blocked: 'Заблокирован',
    suspended: 'Приостановлен',
    published: 'Опубликовано',
    sandbox_published: 'Sandbox · Опубликовано',
    ready_for_click: 'Готово в Chrome (нажмите Post)',
    draft: 'Черновик',
    scheduled: 'Запланировано',
    limited: 'Ограничено',
    failed: 'Ошибка',
    public: 'Публично',
    pending: 'На проверке',
    unlisted: 'По ссылке',
    started: 'Приступил к работе',
    checkpoint_2h: 'Отчёт за 2 часа',
    finished: 'Закончил задание',
  };
  return map[status] || status;
}
