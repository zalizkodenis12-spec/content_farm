import React, { useCallback, useEffect, useState } from 'react';
import { BarChart3, Download, Loader2, Save, SlidersHorizontal } from 'lucide-react';
import { api } from '../api/client';
import { ComparisonChart } from '../components/ComparisonChart';
import type { MetricsSummaryResponse, PublicationItem, SettingsResponse } from '../types/api';
import { formatDateShort, formatNum, platformShort } from '../utils/format';

interface MetricsSettingsPageProps {
  onReloadOverview: () => void;
  onNotify: (title: string, message?: string, variant?: 'info' | 'success' | 'warning') => void;
}

export const MetricsSettingsPage: React.FC<MetricsSettingsPageProps> = ({
  onReloadOverview,
  onNotify,
}) => {
  const [metrics, setMetrics] = useState<MetricsSummaryResponse | null>(null);
  const [settings, setSettings] = useState<SettingsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [savingSettings, setSavingSettings] = useState(false);

  const [editingPub, setEditingPub] = useState<PublicationItem | null>(null);
  const [mViews, setMViews] = useState(0);
  const [mLikes, setMLikes] = useState(0);
  const [mComments, setMComments] = useState(0);
  const [mShares, setMShares] = useState(0);
  const [mSaves, setMSaves] = useState(0);
  const [mFollowers, setMFollowers] = useState(0);
  const [mComp, setMComp] = useState(0);
  const [savingMetric, setSavingMetric] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [m, s] = await Promise.all([api.getMetricsSummary(), api.getSettings()]);
      setMetrics(m);
      setSettings(s);
    } catch (e) {
      onNotify('Ошибка загрузки метрик', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setLoading(false);
    }
  }, [onNotify]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const openMetricEditor = (p: PublicationItem) => {
    setEditingPub(p);
    setMViews(p.views);
    setMLikes(p.likes);
    setMComments(p.comments);
    setMShares(p.shares);
    setMSaves(p.saves);
    setMFollowers(p.follower_delta);
    setMComp(p.completion_rate);
  };

  const saveMetrics = async () => {
    if (!editingPub) return;
    setSavingMetric(true);
    try {
      await api.updatePublicationMetrics(editingPub.id, {
        views: Number(mViews) || 0,
        likes: Number(mLikes) || 0,
        comments: Number(mComments) || 0,
        shares: Number(mShares) || 0,
        saves: Number(mSaves) || 0,
        follower_delta: Number(mFollowers) || 0,
        completion_rate: Number(mComp) || 0,
        window_hours: metrics?.window_hours || 48,
      });
      setEditingPub(null);
      await loadAll();
      onReloadOverview();
      onNotify('Метрики сохранены', 'Данные сравнения пересчитаны.', 'success');
    } catch (e) {
      onNotify('Ошибка сохранения', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setSavingMetric(false);
    }
  };

  const saveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!settings) return;
    setSavingSettings(true);
    try {
      const saved = await api.updateSettings(settings);
      setSettings(saved);
      await loadAll();
      onReloadOverview();
      onNotify('Настройки сохранены', 'Параметры обновлены.', 'success');
    } catch (err) {
      onNotify('Ошибка настроек', err instanceof Error ? err.message : '', 'warning');
    } finally {
      setSavingSettings(false);
    }
  };

  if (loading) {
    return (
      <div className="gk-card p-10 flex items-center justify-center gap-2 text-sm font-bold text-[#3A6A50]">
        <Loader2 className="w-4 h-4 animate-spin text-[#32C374]" />
        <span>Загружаем метрики и настройки...</span>
      </div>
    );
  }

  const allItems = metrics?.platform_comparisons.flatMap((pc) => pc.items) || [];

  return (
    <div className="space-y-5">
      {/* Clean Metrics Overview Banner (Zero Clutter) */}
      <section className="gk-hero rounded-3xl p-5 sm:p-7 text-white space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <h1 className="font-display text-xl sm:text-2xl font-extrabold leading-snug">
            Статистика публикаций
          </h1>
          <div className="flex items-center gap-2">
            <a
              href="/api/export/report.md"
              download="mindspace_report.md"
              className="gk-btn gk-btn-sm bg-white/20 hover:bg-white/30 border border-white/40 text-white"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Markdown</span>
            </a>
            <a
              href="/api/export/report.json"
              download="mindspace_report.json"
              className="gk-btn gk-btn-sm bg-white/20 hover:bg-white/30 border border-white/40 text-white"
            >
              <Download className="w-3.5 h-3.5" />
              <span>JSON</span>
            </a>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {[
            { label: 'Просмотры', val: formatNum(metrics?.total_views) },
            { label: 'Реакции', val: formatNum(metrics?.total_reactions) },
            { label: 'Подписчики', val: `+${formatNum(metrics?.total_follower_delta)}` },
            { label: 'Публикации', val: `${metrics?.total_publications ?? 0}` },
          ].map((k) => (
            <div key={k.label} className="rounded-2xl bg-white/18 backdrop-blur-xs border border-white/25 p-3.5">
              <div className="text-[11px] font-bold text-white/90">{k.label}</div>
              <div className="font-display text-xl font-extrabold tabular-nums mt-0.5">{k.val}</div>
            </div>
          ))}
        </div>
      </section>

      {/* Platform Comparison Charts */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {(metrics?.platform_comparisons || []).map((comp) => (
          <ComparisonChart key={comp.platform} comparison={comp} />
        ))}
      </section>

      {/* Metrics Table */}
      <section className="gk-card p-5 space-y-3.5">
        <div>
          <h2 className="font-display text-base font-extrabold text-[#0F3B24] flex items-center gap-2">
            <BarChart3 className="w-4.5 h-4.5 text-[#22A861]" />
            <span>Замеры по публикациям</span>
          </h2>
          <p className="text-xs text-[#4B7A60]">
            Вносите фактические просмотры, реакции и прирост подписчиков по каждому опубликованному ролику.
          </p>
        </div>

        {allItems.length === 0 ? (
          <p className="text-xs text-[#5A856D] py-4 text-center">
            Публикаций пока нет — создайте видео в «Студии» и опубликуйте во вкладке «Публикатор».
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#D4EFE0] text-[10.5px] uppercase text-[#5A856D]">
                  <th className="py-2.5 pr-3 font-extrabold">Площадка</th>
                  <th className="py-2.5 pr-3 font-extrabold">Видео</th>
                  <th className="py-2.5 pr-3 font-extrabold text-right">Просмотры</th>
                  <th className="py-2.5 pr-3 font-extrabold text-right">Реакции</th>
                  <th className="py-2.5 pr-3 font-extrabold text-right">Подп.</th>
                  <th className="py-2.5 pr-3 font-extrabold text-right">Дата</th>
                  <th className="py-2.5 text-right font-extrabold">Замер</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EAF7EF]">
                {allItems.map((it) => (
                  <tr key={it.id} className="hover:bg-[#F4FBF6]">
                    <td className="py-2.5 pr-3 font-extrabold text-[#136B3D]">{platformShort(it.platform)}</td>
                    <td className="py-2.5 pr-3 font-bold text-[#0F3B24] max-w-[240px] truncate">
                      #{it.video_slot} {it.video_title}
                    </td>
                    <td className="py-2.5 pr-3 text-right font-extrabold tabular-nums text-[#0F3B24]">
                      {formatNum(it.views)}
                    </td>
                    <td className="py-2.5 pr-3 text-right font-semibold tabular-nums text-[#3A6A50]">
                      {formatNum(it.likes + it.comments + it.shares + it.saves)}
                    </td>
                    <td className="py-2.5 pr-3 text-right font-extrabold tabular-nums text-[#17874C]">
                      +{it.follower_delta}
                    </td>
                    <td className="py-2.5 pr-3 text-right text-[11px] text-[#5A856D] tabular-nums">
                      {formatDateShort(it.measured_at)}
                    </td>
                    <td className="py-2.5 text-right">
                      <button type="button" onClick={() => openMetricEditor(it)} className="gk-btn gk-btn-sm gk-btn-white">
                        Ввести
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Inline Metric Update Modal */}
      {editingPub && (
        <div
          className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-[#0F3B24]/30 backdrop-blur-xs p-0 sm:p-4"
          onClick={() => setEditingPub(null)}
        >
          <div
            className="animate-sheet-up w-full sm:max-w-md bg-white rounded-t-3xl sm:rounded-3xl border border-[#C2EDD4] shadow-2xl p-5 space-y-4"
            onClick={(e) => e.stopPropagation()}
          >
            <div>
              <h3 className="font-display text-base font-extrabold text-[#0F3B24]">
                Замер · {platformShort(editingPub.platform)}
              </h3>
              <p className="text-xs text-[#4B7A60] mt-0.5">
                Видео #{editingPub.video_slot}: {editingPub.video_title}
              </p>
            </div>
            <div className="grid grid-cols-2 gap-3">
              {[
                { label: 'Просмотры', val: mViews, set: setMViews },
                { label: 'Прирост подписчиков', val: mFollowers, set: setMFollowers },
                { label: 'Лайки', val: mLikes, set: setMLikes },
                { label: 'Комментарии', val: mComments, set: setMComments },
                { label: 'Репосты', val: mShares, set: setMShares },
                { label: 'Сохранения', val: mSaves, set: setMSaves },
                { label: 'Досмотр (%)', val: mComp, set: setMComp },
              ].map((f) => (
                <label key={f.label} className="block space-y-1">
                  <span className="text-[11px] font-bold text-[#3A6A50]">{f.label}</span>
                  <input type="number" value={f.val} onChange={(e) => f.set(Number(e.target.value))} className="gk-input tabular-nums" />
                </label>
              ))}
            </div>
            <div className="grid grid-cols-2 gap-2.5 pt-1">
              <button type="button" disabled={savingMetric} onClick={saveMetrics} className="gk-btn gk-btn-primary w-full">
                {savingMetric ? 'Сохранение...' : 'Сохранить'}
              </button>
              <button type="button" onClick={() => setEditingPub(null)} className="gk-btn gk-btn-white w-full">
                Отмена
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Clean Settings Form */}
      {settings && (
        <form onSubmit={saveSettings} className="gk-card p-5 sm:p-6 space-y-4">
          <div>
            <h2 className="font-display text-base font-extrabold text-[#0F3B24] flex items-center gap-2">
              <SlidersHorizontal className="w-4.5 h-4.5 text-[#22A861]" />
              <span>Настройки агента и API</span>
            </h2>
            <p className="text-xs text-[#4B7A60]">
              Ключи Gemini / OpenAI, буст-теги и параметры анализа аутлайеров.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
            <label className="block space-y-1.5">
              <span className="text-xs font-bold text-[#3A6A50]">Тематика по умолчанию</span>
              <input value={settings.niche} onChange={(e) => setSettings({ ...settings, niche: e.target.value })} className="gk-input" />
            </label>
            <label className="block space-y-1.5">
              <span className="text-xs font-bold text-[#3A6A50]">Буст-тег TikTok</span>
              <input value={settings.tiktok_boost_tag} onChange={(e) => setSettings({ ...settings, tiktok_boost_tag: e.target.value })} className="gk-input" />
            </label>
            <label className="block space-y-1.5">
              <span className="text-xs font-bold text-[#3A6A50]">Порог аутлайера (×медиана)</span>
              <input type="number" step="0.1" value={settings.outlier_threshold} onChange={(e) => setSettings({ ...settings, outlier_threshold: Number(e.target.value) })} className="gk-input tabular-nums" />
            </label>
            <label className="block space-y-1.5">
              <span className="text-xs font-bold text-[#3A6A50]">Gemini API Key</span>
              <input type="password" value={settings.gemini_api_key} onChange={(e) => setSettings({ ...settings, gemini_api_key: e.target.value })} placeholder="AIza..." className="gk-input" />
            </label>
            <label className="block space-y-1.5">
              <span className="text-xs font-bold text-[#3A6A50]">OpenAI API Key</span>
              <input type="password" value={settings.openai_api_key} onChange={(e) => setSettings({ ...settings, openai_api_key: e.target.value })} placeholder="sk-..." className="gk-input" />
            </label>
            <label className="block space-y-1.5">
              <span className="text-xs font-bold text-[#3A6A50]">Make / n8n Publish Webhook</span>
              <input value={settings.publish_webhook_url} onChange={(e) => setSettings({ ...settings, publish_webhook_url: e.target.value })} placeholder="https://hook.eu2.make.com/..." className="gk-input" />
            </label>
          </div>

          <div className="flex justify-end pt-1">
            <button type="submit" disabled={savingSettings} className="gk-btn gk-btn-primary w-full sm:w-auto">
              <Save className="w-4 h-4" />
              <span>{savingSettings ? 'Сохранение...' : 'Сохранить настройки'}</span>
            </button>
          </div>
        </form>
      )}
    </div>
  );
};
