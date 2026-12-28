import React, { useCallback, useEffect, useState } from 'react';
import {
  Camera,
  CheckCircle2,
  Download,
  ExternalLink,
  Globe,
  Loader2,
  Monitor,
  Play,
  RefreshCw,
  Sparkles,
  Terminal,
} from 'lucide-react';
import { api } from '../api/client';
import { usePersistedState } from '../hooks/usePersistedState';
import type { BrowserStatusResponse } from '../types/api';
import { formatDateShort } from '../utils/format';

interface BrowserPageProps {
  onReloadOverview: () => void;
  onNotify: (title: string, message?: string, variant?: 'info' | 'success' | 'warning') => void;
}

const QUICK_SITES = [
  { label: 'TikTok Studio (Загрузка)', url: 'https://www.tiktok.com/tiktokstudio/upload' },
  { label: 'YouTube Studio (Shorts)', url: 'https://studio.youtube.com/' },
  { label: 'Instagram Reels', url: 'https://www.instagram.com/' },
  { label: 'Google Flow / Veo', url: 'https://labs.google/fx/tools/flow' },
];

export const BrowserPage: React.FC<BrowserPageProps> = ({ onReloadOverview, onNotify }) => {
  const [status, setStatus] = useState<BrowserStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [liveShot, setLiveShot] = usePersistedState<string | null>('browser_last_shot', null);
  const [customUrl, setCustomUrl] = usePersistedState('browser_custom_url', 'https://www.tiktok.com/tiktokstudio/upload');
  const [flowPrompt, setFlowPrompt] = usePersistedState(
    'browser_flow_prompt',
    'Спокойный анимационный стиль, мягкий утренний свет, светло-зелёные тона природы, плавное движение камеры, 9:16 вертикальное видео про снятие тревоги за 20 секунд',
  );

  const loadStatus = useCallback(async () => {
    try {
      const res = await api.getBrowserStatus();
      setStatus(res);
    } catch {
      // silent
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadStatus();
    const timer = window.setInterval(loadStatus, 6000);
    return () => window.clearInterval(timer);
  }, [loadStatus]);

  const handleLaunchChrome = async () => {
    setBusyAction('launch');
    try {
      const res = await api.launchChrome(customUrl, 9222);
      if (res.ok) {
        onNotify(
          'Рабочий Chrome открыт (порт 9222)!',
          'Войдите один раз в TikTok / Instagram / YouTube в этом окне — агент будет работать прямо в нём.',
          'success',
        );
        window.setTimeout(() => {
          loadStatus();
          onReloadOverview();
        }, 1800);
      } else {
        onNotify('Не удалось открыть локальный Chrome', res.error || 'Скачайте Chrome-мост ниже.', 'warning');
      }
    } catch (e) {
      onNotify('Ошибка запуска Chrome', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setBusyAction(null);
    }
  };

  const handleNavigate = async (url: string) => {
    setBusyAction('nav');
    try {
      const res = await api.navigateChrome(url);
      if (res.ok) {
        if (res.screenshot_url) setLiveShot(`${res.screenshot_url}?t=${Date.now()}`);
        await loadStatus();
        onNotify('Страница открыта в живом Chrome', res.title || url, 'success');
      } else {
        onNotify('Ошибка перехода', res.error || '', 'warning');
      }
    } catch (e) {
      onNotify('Ошибка Playwright', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setBusyAction(null);
    }
  };

  const handleScreenshot = async () => {
    setBusyAction('shot');
    try {
      const res = await api.screenshotChrome();
      if (res.ok && res.screenshot_url) {
        setLiveShot(`${res.screenshot_url}?t=${Date.now()}`);
        onNotify('Снимок экрана обновлён', res.title || res.url, 'success');
      } else {
        onNotify('Снимок недоступен', res.error || 'Сначала подключите Chrome (9222) или Chrome-Мост', 'warning');
      }
    } catch (e) {
      onNotify('Ошибка снимка', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setBusyAction(null);
    }
  };

  const handleGoogleFlow = async () => {
    setBusyAction('flow');
    try {
      const res = await api.launchGoogleFlow(flowPrompt, '9:16');
      if (res.ok) {
        if (res.screenshot_url) setLiveShot(`${res.screenshot_url}?t=${Date.now()}`);
        await loadStatus();
        onNotify('Google Flow открыт в Chrome', res.message, 'success');
      } else {
        onNotify('Ошибка Google Flow', res.error || 'Сначала подключите Chrome (9222) или Chrome-Мост', 'warning');
      }
    } catch (e) {
      onNotify('Ошибка Google Flow', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setBusyAction(null);
    }
  };

  const tabs = status?.local_cdp?.tabs?.length
    ? status.local_cdp.tabs
    : status?.remote_runner?.tabs || [];

  return (
    <div className="space-y-5">
      {/* Hero Control Card */}
      <section className="gk-card p-5 sm:p-6 space-y-5">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="inline-flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-wider text-[#17874C]">
              <Globe className="w-3.5 h-3.5" />
              <span>Playwright LIVE · Реальное управление в одном окне Chrome</span>
            </div>
            <h1 className="font-display text-lg sm:text-2xl font-extrabold text-[#0F3B24]">
              Живой браузер агента (Chrome CDP · порт 9222)
            </h1>
            <p className="text-xs sm:text-sm text-[#4B7A60] max-w-2xl">
              Вы видите каждое действие агента прямо в открытом окне Chrome: скрейпинг конкурентов, заливку видео, выбор хештегов и генерацию клипов в Google Flow. Все ошибки и скриншоты сохраняются автоматически.
            </p>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <span
              className={`inline-flex items-center gap-2 h-10 px-4 rounded-2xl text-xs font-extrabold border ${
                status?.connected
                  ? 'bg-[#E8F9EF] text-[#136B3D] border-[#9AE6BC]'
                  : 'bg-[#F6FCF8] text-[#4E7E64] border-[#D4EFE0]'
              }`}
            >
              <span
                className={`w-2.5 h-2.5 rounded-full ${
                  status?.connected ? 'bg-[#32C374]' : 'bg-[#B6E5C9]'
                }`}
              />
              {status?.connected
                ? `Подключён (${status.local_cdp.browser || status.remote_runner.machine_name})`
                : 'Chrome не подключён'}
            </span>
          </div>
        </div>

        {/* Perfectly Aligned Action Buttons Grid (Desktop Row / Mobile Stack) */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
          <button
            type="button"
            disabled={busyAction !== null}
            onClick={handleLaunchChrome}
            className="gk-btn gk-btn-primary w-full"
          >
            {busyAction === 'launch' ? <Loader2 className="w-4 h-4 animate-spin" /> : <Monitor className="w-4 h-4" />}
            <span>Открыть Chrome (9222)</span>
          </button>

          <button
            type="button"
            disabled={busyAction !== null}
            onClick={handleScreenshot}
            className="gk-btn gk-btn-white w-full"
          >
            {busyAction === 'shot' ? <Loader2 className="w-4 h-4 animate-spin" /> : <Camera className="w-4 h-4 text-[#22A861]" />}
            <span>Снимок экрана LIVE</span>
          </button>

          <button
            type="button"
            onClick={loadStatus}
            className="gk-btn gk-btn-white w-full"
          >
            <RefreshCw className="w-4 h-4 text-[#22A861]" />
            <span>Обновить статус</span>
          </button>

          <a
            href="/api/browser/connector.zip"
            download="MindSpace_Chrome_Bridge.zip"
            className="gk-btn gk-btn-tint w-full"
          >
            <Download className="w-4 h-4 text-[#17874C]" />
            <span>Chrome-Мост (.zip для Render)</span>
          </a>
        </div>

        {/* Quick Platform Launchers */}
        <div className="pt-2 border-t border-[#E6F5EC] space-y-2.5">
          <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#4E7E64]">
            Быстрый переход в живом Chrome (откроется вкладка в вашем окне)
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2">
            {QUICK_SITES.map((site) => (
              <button
                key={site.url}
                type="button"
                disabled={busyAction !== null}
                onClick={() => handleNavigate(site.url)}
                className="gk-btn gk-btn-white gk-btn-sm w-full justify-between"
              >
                <span className="truncate">{site.label}</span>
                <ExternalLink className="w-3.5 h-3.5 text-[#27AE67] shrink-0" />
              </button>
            ))}
          </div>

          <div className="flex flex-col sm:flex-row gap-2 pt-1">
            <input
              value={customUrl}
              onChange={(e) => setCustomUrl(e.target.value)}
              placeholder="Любой URL для открытия в Chrome..."
              className="gk-input flex-1"
            />
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => handleNavigate(customUrl)}
              className="gk-btn gk-btn-primary sm:w-auto w-full"
            >
              <Play className="w-4 h-4" />
              <span>Открыть URL</span>
            </button>
          </div>
        </div>
      </section>

      {/* Google Flow / Veo Live Bridge + Live Screenshot Preview */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-6 gk-card p-5 space-y-3.5">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-display text-base font-extrabold text-[#0F3B24] flex items-center gap-2">
              <Sparkles className="w-4.5 h-4.5 text-[#27AE67]" />
              <span>Google Flow / Veo (Генерация клипов в Chrome)</span>
            </h2>
          </div>
          <p className="text-xs text-[#4B7A60] leading-relaxed">
            Агент откроет <strong>labs.google/fx/tools/flow</strong> прямо в вашем Chrome, вставит готовый кинематографичный 9:16 промпт, а скачанные отрезки вы сможете склеить с озвучкой и субтитрами во вкладке «Студия».
          </p>
          <textarea
            rows={4}
            value={flowPrompt}
            onChange={(e) => setFlowPrompt(e.target.value)}
            className="gk-textarea"
            placeholder="Опишите сцену для Google Flow / Veo..."
          />
          <button
            type="button"
            disabled={busyAction !== null}
            onClick={handleGoogleFlow}
            className="gk-btn gk-btn-primary w-full"
          >
            {busyAction === 'flow' ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
            <span>Открыть Google Flow и вставить промпт в Chrome</span>
          </button>

          {/* Open Chrome Tabs */}
          <div className="pt-3 border-t border-[#E6F5EC] space-y-2">
            <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#4E7E64]">
              Открытые вкладки Chrome ({tabs.length})
            </div>
            {loading ? (
              <p className="text-xs text-[#5A856D]">Проверка вкладок...</p>
            ) : tabs.length === 0 ? (
              <p className="text-xs text-[#5A856D]">
                Вкладки появятся после нажатия «Открыть Chrome (9222)» или запуска «Запустити_Chrome_Міст.bat».
              </p>
            ) : (
              <div className="space-y-1.5 max-h-44 overflow-y-auto">
                {tabs.map((t, i) => (
                  <div
                    key={`${t.url}-${i}`}
                    className="flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-[#F4FBF6] border border-[#DCF2E4] text-xs"
                  >
                    <span className="font-bold text-[#0F3B24] truncate">{t.title}</span>
                    <span className="text-[11px] text-[#4E7E64] truncate max-w-[45%]">{t.url}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Live Screenshot Mirror */}
        <div className="lg:col-span-6 gk-card p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-display text-base font-extrabold text-[#0F3B24]">
              Зеркало экрана Playwright LIVE
            </h2>
            <span className="text-[11px] font-bold px-2.5 py-1 rounded-full bg-[#E8F9EF] text-[#136B3D] border border-[#B8EED0]">
              Реальные скриншоты
            </span>
          </div>
          <div className="aspect-video w-full rounded-2xl bg-[#F3FBF6] border border-[#D4EFE0] overflow-hidden flex items-center justify-center">
            {liveShot ? (
              <img src={liveShot} alt="Live Chrome Screenshot" className="w-full h-full object-contain" />
            ) : (
              <div className="p-6 text-center space-y-2">
                <Camera className="w-8 h-8 text-[#7ADFA7] mx-auto" />
                <p className="text-xs font-semibold text-[#4B7A60]">
                  Здесь отображается живой снимок экрана из вашего Chrome при скрейпинге, публикации и ошибках.
                </p>
              </div>
            )}
          </div>
        </div>
      </section>

      {/* Runs & Error Logs with Screenshots */}
      <section className="gk-card p-5 space-y-3.5">
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-display text-base font-extrabold text-[#0F3B24] flex items-center gap-2">
            <Terminal className="w-4.5 h-4.5 text-[#27AE67]" />
            <span>Логи выполнения и диагностика ошибок Playwright</span>
          </h2>
          <span className="text-xs font-bold text-[#4E7E64] tabular-nums">
            {status?.logs?.length ?? 0} записей
          </span>
        </div>

        <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
          {(status?.logs || []).map((log) => (
            <div
              key={log.id}
              className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 px-3.5 py-2.5 rounded-2xl bg-[#F5FCF7] border border-[#DCF2E4]"
            >
              <div className="flex items-center gap-2 min-w-0">
                <CheckCircle2 className="w-4 h-4 text-[#27AE67] shrink-0" />
                <span className="text-[10px] font-extrabold uppercase px-2 py-0.5 rounded-md bg-white border border-[#B8EED0] text-[#136B3D] shrink-0">
                  {log.stage}
                </span>
                <span className="text-xs font-semibold text-[#0F3B24] break-words">{log.message}</span>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                {log.screenshot_url && (
                  <button
                    type="button"
                    onClick={() => setLiveShot(`${log.screenshot_url}?t=${Date.now()}`)}
                    className="gk-btn gk-btn-sm gk-btn-tint"
                  >
                    Скриншот
                  </button>
                )}
                <span className="text-[10.5px] font-semibold text-[#66917A] tabular-nums">
                  {formatDateShort(log.created_at)}
                </span>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
