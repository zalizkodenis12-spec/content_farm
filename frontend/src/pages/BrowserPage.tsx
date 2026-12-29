import React, { useCallback, useEffect, useState } from 'react';
import {
  Camera,
  CheckCircle2,
  Copy,
  Download,
  ExternalLink,
  Film,
  Globe,
  Layers,
  Loader2,
  Monitor,
  Play,
  RefreshCw,
  Send,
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

interface FlowScene {
  scene_number: number;
  start_sec: number;
  end_sec: number;
  duration_sec: number;
  role: string;
  ru_summary: string;
  prompt: string;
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

  // 4-Second Sequential Google Flow / Veo Planner
  const [flowIdea, setFlowIdea] = usePersistedState(
    'browser_flow_idea_v5',
    'Дыхание 4-7-8 для мгновенного снятия тревоги: от внутреннего зажима к глубокому спокойствию в утреннем лесу',
  );
  const [flowDuration, setFlowDuration] = usePersistedState<number>('browser_flow_dur_v5', 20);
  const [flowStyle, setFlowStyle] = usePersistedState<'cinematic_nature' | 'pixar_3d' | 'minimal_studio' | 'ethereal_zen'>(
    'browser_flow_style_v5',
    'cinematic_nature',
  );
  const [flowDelay, setFlowDelay] = usePersistedState<number>('browser_flow_delay_v5', 10);
  const [flowScenes, setFlowScenes] = usePersistedState<FlowScene[]>('browser_flow_scenes_v5', []);
  const [activeSceneIdx, setActiveSceneIdx] = useState<number | null>(null);
  const [showFlowTool, setShowFlowTool] = useState(false);

  const isLocalHost =
    typeof window !== 'undefined' &&
    (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1');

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
          'Войдите один раз в Google / TikTok / Instagram / YouTube — агент будет работать прямо в этом окне.',
          'success',
        );
        window.setTimeout(() => {
          loadStatus();
          onReloadOverview();
        }, 1800);
      } else {
        onNotify('Запустите Chrome-Мост на ПК', res.error || 'Скачайте Chrome-Мост (.zip) и запустите Запустити_Chrome_Міст.bat', 'warning');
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
        onNotify('Страница открыта в Chrome', res.title || url, 'success');
      } else {
        onNotify('Chrome-Мост не подключён', res.error || '', 'warning');
      }
    } catch (e) {
      onNotify('Ошибка перехода', e instanceof Error ? e.message : '', 'warning');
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
        onNotify('Снимок недоступен', res.error || 'Сначала запустите Запустити_Chrome_Міст.bat на ПК', 'warning');
      }
    } catch (e) {
      onNotify('Ошибка снимка', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setBusyAction(null);
    }
  };

  const handlePlanFlowScenes = async () => {
    if (!flowIdea.trim()) {
      onNotify('Опишите идею ролика', 'Введите тему или сценарий, чтобы разбить видео на 4-секундные сцены.', 'warning');
      return;
    }
    setBusyAction('plan');
    try {
      const res = await api.planGoogleFlow({
        idea: flowIdea.trim(),
        topic: flowIdea.trim().split(' ').slice(0, 4).join(' '),
        total_duration_sec: flowDuration,
        clip_duration_sec: 4,
        visual_style: flowStyle,
      });
      setFlowScenes(res.scenes);
      onNotify(
        `Готово: ${res.clip_count} сцен по ${res.clip_duration_sec} сек`,
        `Итого ${res.total_duration_sec}с. Каждый промпт детализирован для Google Flow / Veo (9:16).`,
        'success',
      );
    } catch (e) {
      onNotify('Ошибка раскадровки', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setBusyAction(null);
    }
  };

  const handleUpdateScenePrompt = (sceneNumber: number, nextPrompt: string) => {
    setFlowScenes((prev) =>
      prev.map((s) => (s.scene_number === sceneNumber ? { ...s, prompt: nextPrompt } : s)),
    );
  };

  const handleCopyPrompt = async (prompt: string, sceneNumber: number) => {
    try {
      await navigator.clipboard.writeText(prompt);
      onNotify(`Промпт сцены #${sceneNumber} скопирован`, 'Можно сразу вставлять в Google Flow.', 'success');
    } catch {
      onNotify('Выделите и скопируйте текст вручную', '', 'info');
    }
  };

  const handleSendSingleScene = async (scene: FlowScene) => {
    setBusyAction(`scene-${scene.scene_number}`);
    setActiveSceneIdx(scene.scene_number);
    try {
      const res = await api.launchGoogleFlow(scene.prompt, '9:16');
      if (res.ok) {
        if (res.screenshot_url) setLiveShot(`${res.screenshot_url}?t=${Date.now()}`);
        await loadStatus();
        onNotify(`Сцена #${scene.scene_number} (${scene.start_sec}–${scene.end_sec}с) отправлена в Flow`, res.message, 'success');
      } else {
        onNotify('Chrome-Мост не подключён', res.error || '', 'warning');
      }
    } catch (e) {
      onNotify('Ошибка отправки сцены', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setBusyAction(null);
      setActiveSceneIdx(null);
    }
  };

  const handleRunSequenceInChrome = async () => {
    if (flowScenes.length === 0) {
      onNotify('Сначала разбейте ролик на сцены по 4с', '', 'warning');
      return;
    }
    setBusyAction('sequence');
    onNotify(
      `Запущена поочерёдная генерация (${flowScenes.length} × 4с)`,
      `Агент отправит каждую сцену по очереди в Google Flow с паузой ${flowDelay}с.`,
      'info',
    );
    try {
      const res = await api.runGoogleFlowSequence({
        prompts: flowScenes.map((s) => s.prompt),
        auto_submit: true,
        delay_sec: flowDelay,
      });
      if (res.ok) {
        if (res.screenshot_url) setLiveShot(`${res.screenshot_url}?t=${Date.now()}`);
        await loadStatus();
        onNotify('Поочерёдная генерация завершена!', res.message || `Отправлено ${res.completed_count} сцен по 4с.`, 'success');
      } else {
        onNotify('Chrome-Мост не подключён', res.error || '', 'warning');
      }
    } catch (e) {
      onNotify('Ошибка последовательности', e instanceof Error ? e.message : '', 'warning');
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
              <span>Живой Chrome · Управление через расширение Chrome (Manifest V3)</span>
            </div>
            <h1 className="font-display text-lg sm:text-2xl font-extrabold text-[#0F3B24]">
              Браузер LIVE и расширение MindSpaseAi для Chrome
            </h1>
            <p className="text-xs sm:text-sm text-[#4B7A60] max-w-2xl">
              Установите расширение MindSpaseAi через «Режим разработчика» в Chrome — сайт подключится к вашему браузеру и будет сам генерировать 4-секундные сцены в Google Flow, парсить TikTok/Instagram и заливать видео.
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
                : 'Chrome-Мост не подключён'}
            </span>
          </div>
        </div>

        {/* Clear 3-Step Chrome Extension Developer Mode Install Guide */}
        {!status?.connected && (
          <div className="rounded-2xl bg-[#F4FBF6] border border-[#C2EED5] p-4 space-y-2.5">
            <div className="text-xs font-extrabold text-[#0F3B24]">
              Установка расширения MindSpaseAi в Google Chrome (Режим разработчика · 30 секунд):
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5 text-xs text-[#3A6A50]">
              <div className="rounded-xl bg-white border border-[#DCF2E4] p-3">
                <span className="font-extrabold text-[#157E46]">1. Скачайте расширение (.zip)</span>
                <p className="mt-1">Нажмите зелёную кнопку «Расширение Chrome (.zip)» ниже и распакуйте папку на ПК.</p>
              </div>
              <div className="rounded-xl bg-white border border-[#DCF2E4] p-3">
                <span className="font-extrabold text-[#157E46]">2. Загрузите в chrome://extensions</span>
                <p className="mt-1">Включите «Режим разработчика» (справа сверху) → «Загрузить распакованное расширение» → выберите папку.</p>
              </div>
              <div className="rounded-xl bg-white border border-[#DCF2E4] p-3">
                <span className="font-extrabold text-[#157E46]">3. Появится значок ON</span>
                <p className="mt-1">Статус выше станет зелёным «Подключён» — работают Google Flow по 4с, парсинг TikTok/IG, заливка и скриншоты.</p>
              </div>
            </div>
          </div>
        )}

        {/* Action Buttons Row */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
          <a
            href="/api/browser/extension.zip"
            download="MindSpaseAi_Chrome_Extension.zip"
            className="gk-btn gk-btn-primary w-full"
          >
            <Download className="w-4 h-4" />
            <span>Расширение Chrome (.zip)</span>
          </a>

          {isLocalHost && (
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={handleLaunchChrome}
              className="gk-btn gk-btn-tint w-full"
            >
              {busyAction === 'launch' ? <Loader2 className="w-4 h-4 animate-spin" /> : <Monitor className="w-4 h-4" />}
              <span>Открыть Chrome (9222)</span>
            </button>
          )}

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

          {!isLocalHost && (
            <a
              href="https://labs.google/fx/tools/flow"
              target="_blank"
              rel="noreferrer"
              className="gk-btn gk-btn-white w-full"
            >
              <ExternalLink className="w-4 h-4 text-[#22A861]" />
              <span>Открыть Google Flow</span>
            </a>
          )}
        </div>

        {/* Quick Platform Launchers */}
        <div className="pt-2 border-t border-[#E6F5EC] space-y-2.5">
          <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#4E7E64]">
            Быстрый переход в подключённом Chrome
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

      {/* Live Screenshot Mirror + Open Tabs (Clean Primary View) */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 gk-card p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-display text-base font-extrabold text-[#0F3B24]">
              Зеркало экрана Chrome LIVE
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
                  Здесь отображается живой снимок экрана вашего Chrome при публикации и действиях агента.
                </p>
              </div>
            )}
          </div>
        </div>

        <div className="lg:col-span-5 gk-card p-5 space-y-3">
          <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#4E7E64]">
            Открытые вкладки Chrome ({tabs.length})
          </div>
          {loading ? (
            <p className="text-xs text-[#5A856D]">Проверка вкладок...</p>
          ) : tabs.length === 0 ? (
            <p className="text-xs text-[#5A856D]">
              Вкладки появятся сразу после подключения расширения Chrome (значок ON).
            </p>
          ) : (
            <div className="space-y-1.5 max-h-72 overflow-y-auto">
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
      </section>

      {/* Optional Collapsible Google Flow / Veo 4-Second Planner */}
      <section className="gk-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="inline-flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-wider text-[#17874C]">
              <Layers className="w-3.5 h-3.5" />
              <span>Дополнительно · Google Flow / Veo (отрывки по 4с)</span>
            </div>
            <h2 className="font-display text-base font-extrabold text-[#0F3B24] mt-0.5">
              Генератор 4-секундных промптов для Google Flow
            </h2>
          </div>
          <button
            type="button"
            onClick={() => setShowFlowTool((v) => !v)}
            className="gk-btn gk-btn-sm gk-btn-tint"
          >
            <span>{showFlowTool ? 'Скрыть' : 'Открыть инструмент Flow'}</span>
          </button>
        </div>

        {showFlowTool && (
          <div className="space-y-4 pt-2 border-t border-[#E6F5EC]">
            <textarea
              rows={3}
              value={flowIdea}
              onChange={(e) => setFlowIdea(e.target.value)}
              className="gk-textarea"
              placeholder="Опишите тему или сюжет вашего короткого видео (до 30 секунд)..."
            />

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              <label className="block space-y-1">
                <span className="text-[11px] font-extrabold text-[#2A5D41]">Длина ролика (отрывки по 4с)</span>
                <select
                  value={flowDuration}
                  onChange={(e) => setFlowDuration(Number(e.target.value))}
                  className="gk-select"
                >
                  <option value={12}>12 сек → 3 сцены × 4с</option>
                  <option value={16}>16 сек → 4 сцены × 4с</option>
                  <option value={20}>20 сек → 5 сцен × 4с</option>
                  <option value={24}>24 сек → 6 сцен × 4с</option>
                  <option value={28}>28 сек → 7 сцен × 4с</option>
                </select>
              </label>

              <label className="block space-y-1">
                <span className="text-[11px] font-extrabold text-[#2A5D41]">Визуальный стиль Flow</span>
                <select
                  value={flowStyle}
                  onChange={(e) =>
                    setFlowStyle(e.target.value as 'cinematic_nature' | 'pixar_3d' | 'minimal_studio' | 'ethereal_zen')
                  }
                  className="gk-select"
                >
                  <option value="cinematic_nature">Кинематографичный реализм</option>
                  <option value="pixar_3d">3D-мультфильм (Pixar)</option>
                  <option value="minimal_studio">Рекламная студия (товары)</option>
                  <option value="ethereal_zen">Атмосферный неон</option>
                </select>
              </label>

              <label className="block space-y-1">
                <span className="text-[11px] font-extrabold text-[#2A5D41]">Пауза между сценами</span>
                <select
                  value={flowDelay}
                  onChange={(e) => setFlowDelay(Number(e.target.value))}
                  className="gk-select"
                >
                  <option value={6}>6 сек (быстрая очередь)</option>
                  <option value={10}>10 сек (рекомендуется)</option>
                  <option value={18}>18 сек (спокойно)</option>
                  <option value={30}>30 сек (ждать рендер)</option>
                </select>
              </label>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={handlePlanFlowScenes}
                className="gk-btn gk-btn-primary w-full"
              >
                {busyAction === 'plan' ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
                <span>Разбить на сцены по 4с</span>
              </button>

              <button
                type="button"
                disabled={busyAction !== null || flowScenes.length === 0}
                onClick={handleRunSequenceInChrome}
                className="gk-btn gk-btn-tint w-full"
              >
                {busyAction === 'sequence' ? <Loader2 className="w-4 h-4 animate-spin" /> : <Film className="w-4 h-4" />}
                <span>
                  {busyAction === 'sequence'
                    ? 'Отправляю по очереди...'
                    : `Запустить все ${flowScenes.length || Math.round(flowDuration / 4)} сцен по очереди`}
                </span>
              </button>
            </div>

            {flowScenes.length > 0 && (
              <div className="space-y-2.5 pt-2 border-t border-[#E6F5EC]">
                <div className="flex items-center justify-between text-xs font-extrabold text-[#136B3D]">
                  <span>Последовательность отрывков ({flowScenes.length} × 4 сек = {flowScenes.length * 4}с)</span>
                  <span className="text-[11px] font-semibold text-[#5A856D]">Все промпты можно редактировать</span>
                </div>
                <div className="space-y-2.5 max-h-[420px] overflow-y-auto pr-1">
                  {flowScenes.map((scene) => (
                    <div
                      key={scene.scene_number}
                      className={`rounded-2xl p-3.5 border space-y-2 transition-all ${
                        activeSceneIdx === scene.scene_number
                          ? 'bg-[#E8F9EF] border-[#32C374]'
                          : 'bg-[#F5FCF7] border-[#D4EFE0]'
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2 min-w-0">
                          <span className="h-6 px-2.5 rounded-lg bg-[#34C77B] text-white text-[11px] font-extrabold inline-flex items-center shrink-0 tabular-nums">
                            #{scene.scene_number} · {scene.start_sec}–{scene.end_sec}с
                          </span>
                          <span className="text-xs font-extrabold text-[#0F3B24] truncate">{scene.role}</span>
                        </div>
                        <div className="flex items-center gap-1.5 shrink-0">
                          <button
                            type="button"
                            onClick={() => handleCopyPrompt(scene.prompt, scene.scene_number)}
                            className="gk-btn gk-btn-sm gk-btn-white"
                          >
                            <Copy className="w-3.5 h-3.5 text-[#22A861]" />
                            <span>Копировать</span>
                          </button>
                          <button
                            type="button"
                            disabled={busyAction !== null}
                            onClick={() => handleSendSingleScene(scene)}
                            className="gk-btn gk-btn-sm gk-btn-tint"
                          >
                            {busyAction === `scene-${scene.scene_number}` ? (
                              <Loader2 className="w-3.5 h-3.5 animate-spin" />
                            ) : (
                              <Send className="w-3.5 h-3.5" />
                            )}
                            <span>В Flow</span>
                          </button>
                        </div>
                      </div>
                      <p className="text-[11.5px] font-semibold text-[#3A6A50]">{scene.ru_summary}</p>
                      <textarea
                        rows={3}
                        value={scene.prompt}
                        onChange={(e) => handleUpdateScenePrompt(scene.scene_number, e.target.value)}
                        className="gk-textarea bg-white text-[11.5px] leading-relaxed"
                      />
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </section>

      {/* Logs */}
      <section className="gk-card p-5 space-y-3.5">
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-display text-base font-extrabold text-[#0F3B24] flex items-center gap-2">
            <Terminal className="w-4.5 h-4.5 text-[#27AE67]" />
            <span>Журнал действий агента</span>
          </h2>
          <span className="text-xs font-bold text-[#4E7E64] tabular-nums">
            {status?.logs?.length ?? 0} записей
          </span>
        </div>

        <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
          {(status?.logs || []).length === 0 ? (
            <p className="text-xs text-[#5A856D]">Записей пока нет.</p>
          ) : (
            (status?.logs || []).map((log) => (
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
            ))
          )}
        </div>
      </section>
    </div>
  );
};
