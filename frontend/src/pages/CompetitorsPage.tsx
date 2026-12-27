import React, { useCallback, useEffect, useState } from 'react';
import {
  Clock,
  ExternalLink,
  Filter,
  Loader2,
  Radar,
  RefreshCw,
  Search,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import { api } from '../api/client';
import type { CompetitorPost, CompetitorsResponse } from '../types/api';
import { formatNum, platformShort } from '../utils/format';

interface CompetitorsPageProps {
  onSelectPost: (post: CompetitorPost) => void;
  onGoStudio: () => void;
  onNotify: (title: string, message?: string, variant?: 'info' | 'success' | 'warning') => void;
}

const TOPICS = [
  'all',
  'Тревожность',
  'Сон и дыхание',
  'Осознанность',
  'Отношения и границы',
  'Выгорание',
  'Самооценка',
  'Медитация',
  'Духовные практики',
];

export const CompetitorsPage: React.FC<CompetitorsPageProps> = ({
  onSelectPost,
  onGoStudio,
  onNotify,
}) => {
  const [data, setData] = useState<CompetitorsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [collecting, setCollecting] = useState(false);

  const [platform, setPlatform] = useState<string>('all');
  const [topic, setTopic] = useState<string>('all');
  const [outliersOnly, setOutliersOnly] = useState<boolean>(true);
  const [search, setSearch] = useState<string>('');
  const [sort, setSort] = useState<string>('outlier_desc');
  const [ytChannelInput, setYtChannelInput] = useState<string>('');

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.getCompetitors({
        platform,
        topic,
        outliers_only: outliersOnly,
        search,
        sort,
      });
      setData(res);
    } catch (e) {
      onNotify('Ошибка загрузки конкурентов', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setLoading(false);
    }
  }, [platform, topic, outliersOnly, search, sort, onNotify]);

  useEffect(() => {
    const t = window.setTimeout(() => {
      loadData();
    }, 180);
    return () => window.clearTimeout(t);
  }, [loadData]);

  const handleCollect = async () => {
    setCollecting(true);
    try {
      const channelIds = ytChannelInput
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await api.collectCompetitors({
        target_authors: 52,
        youtube_channel_ids: channelIds,
        reset_existing: false,
      });
      await loadData();
      onNotify(
        'База конкурентов обновлена',
        `Собрано ${res.summary.authors_collected} авторов · ${res.summary.outliers_detected} аутлайеров`,
        'success',
      );
    } catch (e) {
      onNotify('Ошибка сбора данных', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setCollecting(false);
    }
  };

  const analysis = data?.analysis;

  return (
    <div className="space-y-5">
      {/* Top Action Strip */}
      <section className="mint-card rounded-3xl p-4 sm:p-5 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div>
            <div className="inline-flex items-center gap-1.5 text-[11px] font-extrabold text-[#1C9956] uppercase tracking-wider">
              <Radar className="w-3.5 h-3.5" />
              <span>Анализ открытых данных · 50+ авторов</span>
            </div>
            <h1 className="font-display text-lg sm:text-xl font-extrabold text-[#103A24] mt-0.5">
              Сканер конкурентов и детектор аутлайеров
            </h1>
            <p className="text-xs text-[#4B7A60]">
              Сравнение каждой публикации с медианой конкретного автора (порог аутлайера ≥ ×{analysis?.threshold ?? 2.5}).
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <input
              value={ytChannelInput}
              onChange={(e) => setYtChannelInput(e.target.value)}
              placeholder="YouTube Channel ID (опц., через запятую)"
              className="h-10 px-3 rounded-xl bg-[#F4FBF6] border border-[#C6EED7] text-xs font-medium text-[#103A24] w-64 focus:outline-none focus:border-[#34C77B]"
            />
            <button
              type="button"
              disabled={collecting}
              onClick={handleCollect}
              className="h-10 px-4 rounded-xl mint-btn-primary text-xs font-extrabold flex items-center gap-1.5 cursor-pointer"
            >
              {collecting ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
              <span>{collecting ? 'Сбор...' : 'Обновить 52 автора'}</span>
            </button>
          </div>
        </div>

        {/* Summary KPI Strip */}
        {analysis && (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            {[
              { label: 'Авторов в базе', val: `${analysis.total_authors}` },
              { label: 'Аутлайеров выявлено', val: `${analysis.outlier_count} (×${analysis.avg_outlier_ratio})` },
              { label: 'Длительность аутлайеров', val: `${analysis.avg_outlier_duration_sec} сек` },
              { label: 'Обычная длительность', val: `${analysis.avg_baseline_duration_sec} сек` },
            ].map((s) => (
              <div key={s.label} className="rounded-2xl bg-[#F4FBF6] border border-[#D8F0E1] px-3.5 py-2.5">
                <div className="text-[10.5px] font-bold text-[#5A856D]">{s.label}</div>
                <div className="font-display text-base font-extrabold text-[#103A24] tabular-nums mt-0.5">
                  {s.val}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* AI Conclusions: Topics, First Seconds, Formats & Delivery */}
      {analysis && (
        <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {/* Top Topics & Hooks */}
          <div className="mint-card rounded-3xl p-4 sm:p-5 space-y-3.5">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-sm sm:text-base font-extrabold text-[#103A24] flex items-center gap-1.5">
                <TrendingUp className="w-4 h-4 text-[#27AE67]" />
                <span>Темы и первые 3 секунды для теста</span>
              </h2>
              <button
                type="button"
                onClick={onGoStudio}
                className="text-[11px] font-extrabold text-[#1C9956] hover:underline cursor-pointer"
              >
                В AI-Студию →
              </button>
            </div>

            <div className="space-y-2">
              {analysis.top_topics.slice(0, 4).map((t) => (
                <div
                  key={t.topic}
                  className="rounded-2xl bg-[#F4FBF6] border border-[#DCF2E4] p-3 flex items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="text-xs font-extrabold text-[#103A24]">{t.topic}</div>
                    <div className="text-[11px] text-[#4B7A60] mt-0.5">{t.why_it_works}</div>
                  </div>
                  <span className="text-xs font-extrabold px-2.5 py-1 rounded-xl bg-white border border-[#9CE9BE] text-[#157343] tabular-nums shrink-0">
                    ×{t.avg_outlier_ratio}
                  </span>
                </div>
              ))}
            </div>

            <div className="pt-1 space-y-2">
              <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#3E6B52]">
                Работающие хуки (0–3 сек)
              </div>
              {analysis.top_hooks.map((h) => (
                <div key={h.pattern} className="rounded-2xl bg-white border border-[#D8F0E1] p-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-extrabold text-[#103A24]">{h.pattern}</span>
                    <span className="text-[11px] font-extrabold px-2 py-0.5 rounded-full bg-[#E9F9EF] text-[#157343] tabular-nums">
                      {h.avg_lift}
                    </span>
                  </div>
                  <p className="text-[11.5px] font-semibold text-[#1F9D5A] mt-1">«{h.example}»</p>
                  <p className="text-[11px] text-[#4B7A60] mt-0.5">{h.recommendation}</p>
                </div>
              ))}
            </div>
          </div>

          {/* Formats & Delivery Rules */}
          <div className="mint-card rounded-3xl p-4 sm:p-5 space-y-3.5">
            <h2 className="font-display text-sm sm:text-base font-extrabold text-[#103A24] flex items-center gap-1.5">
              <Sparkles className="w-4 h-4 text-[#27AE67]" />
              <span>Форматы, длительность и подача</span>
            </h2>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {analysis.top_formats.slice(0, 4).map((f) => (
                <div key={f.format} className="rounded-2xl bg-[#F4FBF6] border border-[#DCF2E4] p-3">
                  <div className="flex items-center justify-between gap-1.5">
                    <span className="text-[11.5px] font-extrabold text-[#103A24] leading-tight">
                      {f.format}
                    </span>
                    <span className="text-[11px] font-extrabold text-[#1C9956] tabular-nums shrink-0">
                      ×{f.avg_outlier_ratio}
                    </span>
                  </div>
                  <div className="text-[10.5px] font-semibold text-[#5A856D] mt-1 tabular-nums">
                    {f.outlier_count} аутл. · ~{f.avg_duration_sec}с · сохр. {f.save_rate_pct}%
                  </div>
                </div>
              ))}
            </div>

            <div className="space-y-2 pt-1">
              {analysis.delivery_insights.map((ins) => (
                <div key={ins.dimension} className="rounded-2xl bg-white border border-[#D8F0E1] p-3">
                  <div className="text-xs font-extrabold text-[#157343]">{ins.dimension}</div>
                  <p className="text-[11.5px] text-[#103A24] mt-0.5 leading-snug">{ins.finding}</p>
                  <p className="text-[11px] font-semibold text-[#3E6B52] mt-1">
                    → {ins.action}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>
      )}

      {/* GiftKit Filter Bar */}
      <section className="mint-card rounded-3xl p-3.5 sm:p-4 space-y-3">
        <div className="flex flex-col md:flex-row items-stretch md:items-center gap-2.5">
          {/* Search */}
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-[#5A856D] absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Поиск по @автору, теме или хуку..."
              className="w-full h-10 pl-10 pr-3 rounded-xl bg-[#F4FBF6] border border-[#D8F0E1] text-xs font-medium text-[#103A24] focus:outline-none focus:border-[#34C77B]"
            />
          </div>

          {/* Platform Pills */}
          <div className="flex items-center gap-1 bg-[#F2FBF5] p-1 rounded-xl border border-[#D8F0E1]">
            {[
              { k: 'all', label: 'Все' },
              { k: 'tiktok', label: 'TikTok' },
              { k: 'instagram', label: 'Instagram' },
              { k: 'youtube', label: 'YouTube' },
            ].map((pl) => (
              <button
                key={pl.k}
                type="button"
                onClick={() => setPlatform(pl.k)}
                className={`h-8 px-3 rounded-lg text-[11.5px] font-bold transition-all cursor-pointer ${
                  platform === pl.k
                    ? 'bg-white text-[#157343] shadow-xs border border-[#A9ECC6]'
                    : 'text-[#4B7A60] hover:text-[#103A24]'
                }`}
              >
                {pl.label}
              </button>
            ))}
          </div>

          {/* Outliers Toggle */}
          <button
            type="button"
            onClick={() => setOutliersOnly((v) => !v)}
            className={`h-10 px-3.5 rounded-xl text-xs font-extrabold transition-all cursor-pointer flex items-center justify-center gap-1.5 border ${
              outliersOnly
                ? 'bg-[#39C87B] text-white border-[#34C77B] shadow-xs'
                : 'bg-white text-[#155E37] border-[#C6EED7] hover:bg-[#EBFBF1]'
            }`}
          >
            <Filter className="w-3.5 h-3.5" />
            <span>Только аутлайеры</span>
          </button>

          {/* Sort */}
          <select
            value={sort}
            onChange={(e) => setSort(e.target.value)}
            className="h-10 px-3 rounded-xl bg-white border border-[#C6EED7] text-xs font-bold text-[#103A24] focus:outline-none cursor-pointer"
          >
            <option value="outlier_desc">Сорт: Макс. ×аутлайер</option>
            <option value="views_desc">Сорт: Просмотры</option>
            <option value="er_desc">Сорт: Вовлечённость (ER)</option>
            <option value="duration_asc">Сорт: Короткие сначала</option>
          </select>
        </div>

        {/* Topic Pills */}
        <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar pb-0.5">
          {TOPICS.map((tp) => (
            <button
              key={tp}
              type="button"
              onClick={() => setTopic(tp)}
              className={`h-7 px-3 rounded-full text-[11px] font-bold shrink-0 transition-all cursor-pointer border ${
                topic === tp
                  ? 'bg-[#E9F9EF] text-[#157343] border-[#6CE09F]'
                  : 'bg-white text-[#4B7A60] border-[#DCF2E4] hover:border-[#9CE9BE]'
              }`}
            >
              {tp === 'all' ? 'Все темы' : tp}
            </button>
          ))}
        </div>
      </section>

      {/* Posts Grid (GiftKit Card Style) */}
      {loading ? (
        <div className="mint-card rounded-3xl p-10 flex items-center justify-center gap-2 text-sm font-bold text-[#3E6B52]">
          <Loader2 className="w-4 h-4 animate-spin text-[#34C77B]" />
          <span>Загружаем публикации конкурентов...</span>
        </div>
      ) : (
        <section className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3.5">
          {(data?.posts || []).slice(0, 48).map((post) => (
            <div
              key={post.id}
              onClick={() => onSelectPost(post)}
              className="mint-card mint-card-hover rounded-3xl p-4 cursor-pointer flex flex-col justify-between gap-3"
            >
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 min-w-0">
                    <span className="text-[10.5px] font-extrabold px-2 py-0.5 rounded-lg bg-[#E9F9EF] text-[#157343] border border-[#BCEAD0]">
                      {platformShort(post.platform)}
                    </span>
                    <span className="text-[11px] font-bold text-[#4B7A60] truncate">
                      {post.author_handle}
                    </span>
                  </div>
                  <span
                    className={`text-[11px] font-extrabold px-2.5 py-0.5 rounded-full tabular-nums shrink-0 ${
                      post.is_outlier
                        ? 'bg-[#39C87B] text-white'
                        : 'bg-[#F2FBF5] text-[#4B7A60] border border-[#D8F0E1]'
                    }`}
                  >
                    ×{post.outlier_ratio}
                  </span>
                </div>

                <h3 className="font-display text-[13.5px] font-extrabold text-[#103A24] leading-snug line-clamp-2">
                  {post.hook_text}
                </h3>

                <div className="flex flex-wrap items-center gap-1.5 text-[10.5px] font-semibold text-[#4B7A60]">
                  <span className="px-2 py-0.5 rounded-md bg-[#F4FBF6] border border-[#E0F3E7]">
                    {post.topic}
                  </span>
                  <span className="px-2 py-0.5 rounded-md bg-[#F4FBF6] border border-[#E0F3E7]">
                    {post.format}
                  </span>
                  <span className="inline-flex items-center gap-0.5 px-2 py-0.5 rounded-md bg-[#F4FBF6] border border-[#E0F3E7] tabular-nums">
                    <Clock className="w-3 h-3 text-[#27AE67]" />
                    {post.duration_sec}с
                  </span>
                </div>
              </div>

              <div className="pt-2.5 border-t border-[#E6F5EC] flex items-center justify-between gap-2 text-xs">
                <div className="tabular-nums">
                  <span className="font-display font-extrabold text-[#103A24]">
                    {formatNum(post.views)}
                  </span>
                  <span className="text-[11px] text-[#5A856D] ml-1">
                    (мед. {formatNum(post.author_median_views)})
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-[11px] font-extrabold text-[#1C9956] tabular-nums">
                    ER {post.engagement_rate}%
                  </span>
                  <a
                    href={post.url}
                    target="_blank"
                    rel="noreferrer"
                    onClick={(e) => e.stopPropagation()}
                    className="w-7 h-7 rounded-lg bg-[#F4FBF6] hover:bg-[#E2F7EA] border border-[#D8F0E1] flex items-center justify-center text-[#157343]"
                  >
                    <ExternalLink className="w-3.5 h-3.5" />
                  </a>
                </div>
              </div>
            </div>
          ))}
        </section>
      )}
    </div>
  );
};
