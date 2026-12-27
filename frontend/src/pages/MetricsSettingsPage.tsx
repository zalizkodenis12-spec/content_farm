import React, { useCallback, useEffect, useState } from 'react';
import {
  Award,
  BarChart3,
  Download,
  Loader2,
  Save,
  SlidersHorizontal,
} from 'lucide-react';
import { api } from '../api/client';
import { ComparisonChart } from '../components/ComparisonChart';
import type {
  MetricsSummaryResponse,
  PublicationItem,
  SettingsResponse,
} from '../types/api';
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
  const [mComp, setMComp] = useState(65);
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
      onNotify('Замер метрик зафиксирован', 'Таблица сравнения и суперрезультат пересчитаны.', 'success');
    } catch (e) {
      onNotify('Ошибка сохранения метрик', e instanceof Error ? e.message : '', 'warning');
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
      onNotify('Настройки сохранены', 'Параметры AI-агента и API-ключи обновлены.', 'success');
    } catch (err) {
      onNotify('Ошибка настроек', err instanceof Error ? err.message : '', 'warning');
    } finally {
      setSavingSettings(false);
    }
  };

  if (loading) {
    return (
      <div className="mint-card rounded-3xl p-10 flex items-center justify-center gap-2 text-sm font-bold text-[#3E6B52]">
        <Loader2 className="w-4 h-4 animate-spin text-[#34C77B]" />
        <span>Загружаем аналитику и настройки...</span>
      </div>
    );
  }

  const allItems = metrics?.platform_comparisons.flatMap((pc) => pc.items) || [];

  return (
    <div className="space-y-5">
      {/* Super-Result Hero Card */}
      <section className="mint-gradient-banner rounded-3xl p-5 sm:p-6 text-white space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/20 text-[11px] font-extrabold uppercase tracking-wide">
            <Award className="w-3.5 h-3.5" />
            <span>
              {metrics?.super_result.achieved ? 'Суперрезультат зафиксирован' : 'Мониторинг суперрезультата'}
            </span>
          </div>
          <span className="text-[11px] font-bold bg-white/20 px-3 py-1 rounded-full tabular-nums">
            Дата замера: {formatDateShort(metrics?.measured_at)} · окно {metrics?.window_hours}ч
          </span>
        </div>

        <h1 className="font-display text-lg sm:text-2xl font-extrabold leading-snug">
          {metrics?.super_result.headline}
        </h1>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 pt-1">
          {[
            { label: 'Суммарные просмотры', val: formatNum(metrics?.total_views) },
            { label: 'Всего реакций', val: formatNum(metrics?.total_reactions) },
            { label: 'Прирост подписчиков', val: `+${formatNum(metrics?.total_follower_delta)}` },
            { label: 'Опубликовано', val: `${metrics?.total_publications ?? 0} / 9` },
          ].map((k) => (
            <div key={k.label} className="rounded-2xl bg-white/18 backdrop-blur-xs border border-white/25 p-3">
              <div className="text-[10.5px] font-bold text-white/90">{k.label}</div>
              <div className="font-display text-lg font-extrabold tabular-nums mt-0.5">{k.val}</div>
            </div>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2 pt-1">
          <a
            href="/api/export/report.md"
            download="mindspace_ai_report.md"
            className="h-9 px-4 rounded-xl bg-white text-[#157343] hover:bg-[#F2FBF5] text-xs font-extrabold inline-flex items-center gap-1.5 shadow-sm"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Скачать отчёт (Markdown)</span>
          </a>
          <a
            href="/api/export/report.json"
            download="mindspace_ai_report.json"
            className="h-9 px-4 rounded-xl bg-white/20 hover:bg-white/30 border border-white/35 text-white text-xs font-extrabold inline-flex items-center gap-1.5"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Экспорт JSON</span>
          </a>
        </div>
      </section>

      {/* Same-Window Comparison Charts per Platform */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {(metrics?.platform_comparisons || []).map((comp) => (
          <ComparisonChart key={comp.platform} comparison={comp} />
        ))}
      </section>

      {/* Editable Metrics Log Table */}
      <section className="mint-card rounded-3xl p-4 sm:p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-display text-sm sm:text-base font-extrabold text-[#103A24] flex items-center gap-1.5">
              <BarChart3 className="w-4 h-4 text-[#27AE67]" />
              <span>Журнал замеров по каждой из 9 публикаций</span>
            </h2>
            <p className="text-xs text-[#4B7A60]">
              Нажмите «Замер» на любой строке, чтобы внести реальные просмотры, реакции и прирост подписчиков за {metrics?.window_hours}ч.
            </p>
          </div>
        </div>

        {allItems.length === 0 ? (
          <p className="text-xs text-[#5A856D] py-4 text-center">
            Сначала запустите 9 публикаций во вкладке «Публикации».
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#D8F0E1] text-[10.5px] uppercase text-[#5A856D]">
                  <th className="py-2 pr-3 font-extrabold">Площадка</th>
                  <th className="py-2 pr-3 font-extrabold">Видео</th>
                  <th className="py-2 pr-3 font-extrabold text-right">Просмотры</th>
                  <th className="py-2 pr-3 font-extrabold text-right">Реакции</th>
                  <th className="py-2 pr-3 font-extrabold text-right">Подп.</th>
                  <th className="py-2 pr-3 font-extrabold text-right">Замер</th>
                  <th className="py-2 text-right font-extrabold">Действие</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EAF7EF]">
                {allItems.map((it) => (
                  <tr key={it.id} className="hover:bg-[#F4FBF6]">
                    <td className="py-2.5 pr-3 font-extrabold text-[#157343]">
                      {platformShort(it.platform)}
                    </td>
                    <td className="py-2.5 pr-3 font-bold text-[#103A24] max-w-[240px] truncate">
                      #{it.video_slot} {it.video_title}
                    </td>
                    <td className="py-2.5 pr-3 text-right font-extrabold tabular-nums text-[#103A24]">
                      {formatNum(it.views)}
                    </td>
                    <td className="py-2.5 pr-3 text-right font-semibold tabular-nums text-[#3E6B52]">
                      {formatNum(it.likes + it.comments + it.shares + it.saves)}
                    </td>
                    <td className="py-2.5 pr-3 text-right font-extrabold tabular-nums text-[#1C9956]">
                      +{it.follower_delta}
                    </td>
                    <td className="py-2.5 pr-3 text-right text-[11px] text-[#5A856D] tabular-nums">
                      {formatDateShort(it.measured_at)}
                    </td>
                    <td className="py-2.5 text-right">
                      <button
                        type="button"
                        onClick={() => openMetricEditor(it)}
                        className="h-7 px-2.5 rounded-lg mint-btn-soft text-[11px] font-bold cursor-pointer"
                      >
                        Замер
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
          className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-[#103A24]/30 backdrop-blur-xs p-0 sm:p-4"
          onClick={() => setEditingPub(null)}
        >
          <div
            className="animate-sheet-up w-full sm:max-w-md bg-white rounded-t-3xl sm:rounded-3xl border border-[#BCEAD0] shadow-2xl p-5 space-y-4"
            onClick={(e) => e.stopPropagation()}
          >
            <div>
              <h3 className="font-display text-base font-extrabold text-[#103A24]">
                Обновить метрики · {platformShort(editingPub.platform)}
              </h3>
              <p className="text-xs text-[#4B7A60] mt-0.5">
                Видео #{editingPub.video_slot}: {editingPub.video_title}
              </p>
            </div>

            <div className="grid grid-cols-2 gap-2.5">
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
                  <span className="text-[11px] font-bold text-[#3E6B52]">{f.label}</span>
                  <input
                    type="number"
                    value={f.val}
                    onChange={(e) => f.set(Number(e.target.value))}
                    className="w-full h-9 px-3 rounded-xl bg-[#F4FBF6] border border-[#C6EED7] text-xs font-extrabold text-[#103A24] tabular-nums"
                  />
                </label>
              ))}
            </div>

            <div className="flex items-center gap-2 pt-1">
              <button
                type="button"
                disabled={savingMetric}
                onClick={saveMetrics}
                className="flex-1 h-10 rounded-xl mint-btn-primary text-xs font-extrabold cursor-pointer"
              >
                {savingMetric ? 'Сохранение...' : 'Зафиксировать замер'}
              </button>
              <button
                type="button"
                onClick={() => setEditingPub(null)}
                className="h-10 px-4 rounded-xl mint-btn-soft text-xs font-bold cursor-pointer"
              >
                Отмена
              </button>
            </div>
          </div>
        </div>
      )}

      {/* API Keys & Agent Settings */}
      {settings && (
        <form onSubmit={saveSettings} className="mint-card rounded-3xl p-4 sm:p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-display text-sm sm:text-base font-extrabold text-[#103A24] flex items-center gap-1.5">
                <SlidersHorizontal className="w-4 h-4 text-[#27AE67]" />
                <span>Настройки AI-агента и разрешённых API</span>
              </h2>
              <p className="text-xs text-[#4B7A60]">
                Подключите официальные ключи для боевой публикации или используйте Sandbox-режим для безопасного тестирования.
              </p>
            </div>

            <label className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-[#F4FBF6] border border-[#C6EED7] cursor-pointer">
              <input
                type="checkbox"
                checked={settings.dry_run}
                onChange={(e) => setSettings({ ...settings, dry_run: e.target.checked })}
                className="accent-[#34C77B] w-4 h-4"
              />
              <span className="text-xs font-extrabold text-[#103A24]">Sandbox / Dry-Run</span>
            </label>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            <label className="block space-y-1">
              <span className="text-[11px] font-bold text-[#3E6B52]">Порог аутлайера (×медиана)</span>
              <input
                type="number"
                step="0.1"
                min="1.5"
                max="10"
                value={settings.outlier_threshold}
                onChange={(e) =>
                  setSettings({ ...settings, outlier_threshold: Number(e.target.value) })
                }
                className="w-full h-9 px-3 rounded-xl bg-[#F4FBF6] border border-[#C6EED7] text-xs font-bold text-[#103A24]"
              />
            </label>

            <label className="block space-y-1">
              <span className="text-[11px] font-bold text-[#3E6B52]">Окно сравнения (часов)</span>
              <input
                type="number"
                min="6"
                max="720"
                value={settings.comparison_window_hours}
                onChange={(e) =>
                  setSettings({ ...settings, comparison_window_hours: Number(e.target.value) })
                }
                className="w-full h-9 px-3 rounded-xl bg-[#F4FBF6] border border-[#C6EED7] text-xs font-bold text-[#103A24]"
              />
            </label>

            <label className="block space-y-1">
              <span className="text-[11px] font-bold text-[#3E6B52]">Make / n8n Publish Webhook</span>
              <input
                value={settings.publish_webhook_url}
                onChange={(e) => setSettings({ ...settings, publish_webhook_url: e.target.value })}
                placeholder="https://hook.eu2.make.com/..."
                className="w-full h-9 px-3 rounded-xl bg-[#F4FBF6] border border-[#C6EED7] text-xs text-[#103A24]"
              />
            </label>

            <label className="block space-y-1">
              <span className="text-[11px] font-bold text-[#3E6B52]">OpenAI API Key (опц.)</span>
              <input
                type="password"
                value={settings.openai_api_key}
                onChange={(e) => setSettings({ ...settings, openai_api_key: e.target.value })}
                placeholder="sk-..."
                className="w-full h-9 px-3 rounded-xl bg-[#F4FBF6] border border-[#C6EED7] text-xs text-[#103A24]"
              />
            </label>

            <label className="block space-y-1">
              <span className="text-[11px] font-bold text-[#3E6B52]">YouTube OAuth Access Token</span>
              <input
                type="password"
                value={settings.youtube_access_token}
                onChange={(e) => setSettings({ ...settings, youtube_access_token: e.target.value })}
                placeholder="ya29...."
                className="w-full h-9 px-3 rounded-xl bg-[#F4FBF6] border border-[#C6EED7] text-xs text-[#103A24]"
              />
            </label>

            <label className="block space-y-1">
              <span className="text-[11px] font-bold text-[#3E6B52]">TikTok / Instagram API Token</span>
              <input
                type="password"
                value={settings.tiktok_access_token}
                onChange={(e) => setSettings({ ...settings, tiktok_access_token: e.target.value })}
                placeholder="act...."
                className="w-full h-9 px-3 rounded-xl bg-[#F4FBF6] border border-[#C6EED7] text-xs text-[#103A24]"
              />
            </label>
          </div>

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={savingSettings}
              className="h-10 px-5 rounded-xl mint-btn-primary text-xs font-extrabold inline-flex items-center gap-1.5 cursor-pointer"
            >
              <Save className="w-4 h-4" />
              <span>{savingSettings ? 'Сохранение...' : 'Сохранить настройки'}</span>
            </button>
          </div>
        </form>
      )}
    </div>
  );
};
