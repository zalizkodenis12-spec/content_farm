import React, { useCallback, useEffect, useState } from 'react';
import {
  Clock,
  ExternalLink,
  Filter,
  Globe,
  Loader2,
  Radar,
  RefreshCw,
  Search,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import { api } from '../api/client';
import { usePersistedState } from '../hooks/usePersistedState';
import type { CompetitorPost, CompetitorsResponse, Platform } from '../types/api';
import { formatNum, platformShort } from '../utils/format';

interface CompetitorsPageProps {
  onSelectPost: (post: CompetitorPost) => void;
  onGoStudio: (seedPost?: CompetitorPost) => void;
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
  const [liveScraping, setLiveScraping] = useState(false);

  const [scrapeQuery, setScrapeQuery] = usePersistedState('comp_scrape_query', 'психология тревожность дыхание');
  const [scrapePlatforms, setScrapePlatforms] = usePersistedState<Platform[]>('comp_scrape_plats', ['youtube', 'tiktok']);
  const [headlessScrape, setHeadlessScrape] = usePersistedState('comp_headless', false);

  const [platform, setPlatform] = usePersistedState<string>('comp_filter_plat', 'all');
  const [topic, setTopic] = usePersistedState<string>('comp_filter_topic', 'all');
  const [outliersOnly, setOutliersOnly] = usePersistedState<boolean>('comp_outliers_only', true);
  const [search, setSearch] = usePersistedState<string>('comp_search', '');
  const [sort, setSort] = usePersistedState<string>('comp_sort', 'outlier_desc');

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
    const t = window.setTimeout(() => loadData(), 160);
    return () => window.clearTimeout(t);
  }, [loadData]);

  const toggleScrapePlat = (pl: Platform) => {
    setScrapePlatforms((prev) =>
      prev.includes(pl) ? (prev.length > 1 ? prev.filter((x) => x !== pl) : prev) : [...prev, pl],
    );
  };

  const handleLiveScrape = async () => {
    setLiveScraping(true);
    onNotify(
      'Запущен Playwright LIVE скрейпинг',
      `Ищем свежие видео по запросу «${scrapeQuery}» в ${scrapePlatforms.join(', ').toUpperCase()}...`,
      'info',
    );
    try {
      const res = await api.scrapeLive({
        query: scrapeQuery.trim() || 'психология осознанность',
        platforms: scrapePlatforms,
        max_per_platform: 10,
        headless: headlessScrape,
      });
      await loadData();
      onNotify(
        `LIVE-сбор завершён: +${res.scraped_count} видео`,
        res.errors?.length ? `Предупреждения: ${res.errors[0]}` : `Всего аутлайеров в базе: ${res.outliers_total}`,
        res.ok ? 'success' : 'warning',
      );
    } catch (e) {
      onNotify('Ошибка LIVE скрейпинга', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setLiveScraping(false);
    }
  };

  const handleRefresh52 = async () => {
    setCollecting(true);
    try {
      const res = await api.collectCompetitors({ target_authors: 52, reset_existing: false });
      await loadData();
      onNotify(
        'База 52 авторов обновлена',
        `Авторов: ${res.summary.authors_collected} · Аутлайеров: ${res.summary.outliers_detected}`,
        'success',
      );
    } finally {
      setCollecting(false);
    }
  };

  const analysis = data?.analysis;

  return (
    <div className="space-y-5">
      {/* Playwright LIVE Scraper Card */}
      <section className="gk-card p-5 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div>
            <div className="inline-flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-wider text-[#17874C]">
              <Radar className="w-3.5 h-3.5" />
              <span>Playwright LIVE Скрейпер + 52 автора в базе</span>
            </div>
            <h1 className="font-display text-lg sm:text-xl font-extrabold text-[#0F3B24] mt-0.5">
              Живой парсинг конкурентов и выявление аутлайеров
            </h1>
            <p className="text-xs text-[#4B7A60]">
              Запустите реальный парсинг любых тем через Playwright в Chrome (скриншоты сохраняются в «Браузер LIVE») или обновите базу из 52 авторов.
            </p>
          </div>
          <button
            type="button"
            disabled={collecting}
            onClick={handleRefresh52}
            className="gk-btn gk-btn-white w-full lg:w-auto shrink-0"
          >
            {collecting ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4 text-[#22A861]" />}
            <span>Обновить базу 52 авторов</span>
          </button>
        </div>

        {/* Perfectly Aligned Live Scrape Bar */}
        <div className="rounded-2xl bg-[#F4FBF6] border border-[#D4EFE0] p-3.5 sm:p-4 space-y-3">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-2.5 items-center">
            <div className="lg:col-span-5">
              <input
                value={scrapeQuery}
                onChange={(e) => setScrapeQuery(e.target.value)}
                placeholder="Запрос для живого скрейпинга (любая ниша)..."
                className="gk-input bg-white"
              />
            </div>

            <div className="lg:col-span-4 grid grid-cols-3 gap-1.5">
              {(['youtube', 'tiktok', 'instagram'] as Platform[]).map((pl) => {
                const on = scrapePlatforms.includes(pl);
                return (
                  <button
                    key={pl}
                    type="button"
                    onClick={() => toggleScrapePlat(pl)}
                    className={`gk-btn gk-btn-sm w-full ${on ? 'gk-btn-tint border-[#6CE09F]' : 'gk-btn-white'}`}
                  >
                    {platformShort(pl)}
                  </button>
                );
              })}
            </div>

            <div className="lg:col-span-3">
              <button
                type="button"
                disabled={liveScraping}
                onClick={handleLiveScrape}
                className="gk-btn gk-btn-primary w-full"
              >
                {liveScraping ? <Loader2 className="w-4 h-4 animate-spin" /> : <Globe className="w-4 h-4" />}
                <span>{liveScraping ? 'Скрейпинг LIVE...' : 'Скрейпить LIVE'}</span>
              </button>
            </div>
          </div>

          <label className="inline-flex items-center gap-2 text-xs font-semibold text-[#3A6A50] cursor-pointer">
            <input
              type="checkbox"
              checked={!headlessScrape}
              onChange={(e) => setHeadlessScrape(!e.target.checked)}
              className="accent-[#32C374] w-4 h-4"
            />
            <span>Показывать живое окно Chrome во время скрейпинга (рекомендуется на ПК)</span>
          </label>
        </div>

        {/* KPI Row */}
        {analysis && (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            {[
              { label: 'Авторов в базе', val: `${analysis.total_authors}` },
              { label: 'Аутлайеров (≥×2.5)', val: `${analysis.outlier_count} (ср. ×${analysis.avg_outlier_ratio})` },
              { label: 'Длительность аутлайеров', val: `${analysis.avg_outlier_duration_sec} сек` },
              { label: 'Обычные видео', val: `${analysis.avg_baseline_duration_sec} сек` },
            ].map((s) => (
              <div key={s.label} className="rounded-2xl bg-[#F4FBF6] border border-[#D8F0E1] px-3.5 py-2.5">
                <div className="text-[11px] font-bold text-[#5A856D]">{s.label}</div>
                <div className="font-display text-base font-extrabold text-[#0F3B24] tabular-nums mt-0.5">
                  {s.val}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* AI Conclusions */}
      {analysis && (
        <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="gk-card p-5 space-y-3.5">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-display text-base font-extrabold text-[#0F3B24] flex items-center gap-1.5">
                <TrendingUp className="w-4.5 h-4.5 text-[#22A861]" />
                <span>Темы и хуки (0–3 сек) для теста</span>
              </h2>
              <button
                type="button"
                onClick={() => onGoStudio()}
                className="gk-btn gk-btn-sm gk-btn-tint"
              >
                В Студию →
              </button>
            </div>
            <div className="space-y-2">
              {analysis.top_topics.slice(0, 4).map((t) => (
                <div
                  key={t.topic}
                  className="rounded-2xl bg-[#F4FBF6] border border-[#DCF2E4] p-3 flex items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="text-xs font-extrabold text-[#0F3B24]">{t.topic}</div>
                    <div className="text-[11px] text-[#4B7A60] mt-0.5">{t.why_it_works}</div>
                  </div>
                  <span className="text-xs font-extrabold px-2.5 py-1 rounded-xl bg-white border border-[#9AE6BC] text-[#136B3D] tabular-nums shrink-0">
                    ×{t.avg_outlier_ratio}
                  </span>
                </div>
              ))}
            </div>
            <div className="space-y-2 pt-1">
              {analysis.top_hooks.map((h) => (
                <div key={h.pattern} className="rounded-2xl bg-white border border-[#D8F0E1] p-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-extrabold text-[#0F3B24]">{h.pattern}</span>
                    <span className="text-[11px] font-extrabold px-2 py-0.5 rounded-full bg-[#E8F9EF] text-[#136B3D] tabular-nums">
                      {h.avg_lift}
                    </span>
                  </div>
                  <p className="text-[11.5px] font-semibold text-[#1B9955] mt-1">«{h.example}»</p>
                  <p className="text-[11px] text-[#4B7A60] mt-0.5">{h.recommendation}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="gk-card p-5 space-y-3.5">
            <h2 className="font-display text-base font-extrabold text-[#0F3B24] flex items-center gap-1.5">
              <Sparkles className="w-4.5 h-4.5 text-[#22A861]" />
              <span>Форматы, хронометраж и подача</span>
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {analysis.top_formats.slice(0, 4).map((f) => (
                <div key={f.format} className="rounded-2xl bg-[#F4FBF6] border border-[#DCF2E4] p-3">
                  <div className="flex items-center justify-between gap-1.5">
                    <span className="text-xs font-extrabold text-[#0F3B24] leading-tight">{f.format}</span>
                    <span className="text-xs font-extrabold text-[#17874C] tabular-nums shrink-0">
                      ×{f.avg_outlier_ratio}
                    </span>
                  </div>
                  <div className="text-[11px] font-semibold text-[#5A856D] mt-1 tabular-nums">
                    {f.outlier_count} аутл. · ~{f.avg_duration_sec}с · сохр. {f.save_rate_pct}%
                  </div>
                </div>
              ))}
            </div>
            <div className="space-y-2 pt-1">
              {analysis.delivery_insights.map((ins) => (
                <div key={ins.dimension} className="rounded-2xl bg-white border border-[#D8F0E1] p-3">
                  <div className="text-xs font-extrabold text-[#136B3D]">{ins.dimension}</div>
                  <p className="text-[11.5px] text-[#0F3B24] mt-0.5 leading-snug">{ins.finding}</p>
                  <p className="text-[11px] font-semibold text-[#3A6A50] mt-1">→ {ins.action}</p>
                </div>
              ))}
            </div>
          </div>
        </section>
      )}

      {/* Uniform Filter Bar */}
      <section className="gk-card p-4 space-y-3">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-2.5 items-center">
          <div className="md:col-span-4 relative">
            <Search className="w-4 h-4 text-[#5A856D] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Поиск по @автору, теме или хуку..."
              className="gk-input pl-10"
            />
          </div>

          <div className="md:col-span-4 grid grid-cols-4 gap-1 bg-[#F3FBF6] p-1 rounded-2xl border border-[#D4EFE0] h-[42px]">
            {[
              { k: 'all', label: 'Все' },
              { k: 'tiktok', label: 'TikTok' },
              { k: 'instagram', label: 'IG' },
              { k: 'youtube', label: 'YT' },
            ].map((pl) => (
              <button
                key={pl.k}
                type="button"
                onClick={() => setPlatform(pl.k)}
                className={`h-full rounded-xl text-xs font-bold transition-all cursor-pointer ${
                  platform === pl.k
                    ? 'bg-white text-[#136B3D] shadow-xs border border-[#9AE6BC]'
                    : 'text-[#4E7E64] hover:text-[#0F3B24]'
                }`}
              >
                {pl.label}
              </button>
            ))}
          </div>

          <div className="md:col-span-2">
            <button
              type="button"
              onClick={() => setOutliersOnly((v) => !v)}
              className={`gk-btn w-full ${outliersOnly ? 'gk-btn-primary' : 'gk-btn-white'}`}
            >
              <Filter className="w-3.5 h-3.5" />
              <span>Аутлайеры</span>
            </button>
          </div>

          <div className="md:col-span-2">
            <select value={sort} onChange={(e) => setSort(e.target.value)} className="gk-select">
              <option value="outlier_desc">Макс. ×рост</option>
              <option value="views_desc">Просмотры</option>
              <option value="er_desc">Вовлечённость</option>
              <option value="duration_asc">Короткие</option>
            </select>
          </div>
        </div>

        <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar pb-0.5">
          {TOPICS.map((tp) => (
            <button
              key={tp}
              type="button"
              onClick={() => setTopic(tp)}
              className={`h-8 px-3.5 rounded-full text-xs font-bold shrink-0 transition-all cursor-pointer border ${
                topic === tp
                  ? 'bg-[#E8F9EF] text-[#136B3D] border-[#6CE09F]'
                  : 'bg-white text-[#4B7A60] border-[#DCF2E4] hover:border-[#9AE6BC]'
              }`}
            >
              {tp === 'all' ? 'Все темы' : tp}
            </button>
          ))}
        </div>
      </section>

      {/* Cards Grid */}
      {loading ? (
        <div className="gk-card p-10 flex items-center justify-center gap-2 text-sm font-bold text-[#3A6A50]">
          <Loader2 className="w-4 h-4 animate-spin text-[#32C374]" />
          <span>Загружаем публикации конкурентов...</span>
        </div>
      ) : (
        <section className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {(data?.posts || []).slice(0, 48).map((post) => (
            <div
              key={post.id}
              onClick={() => onSelectPost(post)}
              className="gk-card gk-card-hover p-4 cursor-pointer flex flex-col justify-between gap-3"
            >
              <div className="space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 min-w-0">
                    <span className="text-[11px] font-extrabold px-2.5 py-0.5 rounded-lg bg-[#E8F9EF] text-[#136B3D] border border-[#B8EED0] shrink-0">
                      {platformShort(post.platform)}
                    </span>
                    <span className="text-xs font-bold text-[#4B7A60] truncate">{post.author_handle}</span>
                  </div>
                  <span
                    className={`text-xs font-extrabold px-2.5 py-0.5 rounded-full tabular-nums shrink-0 ${
                      post.is_outlier
                        ? 'bg-[#34C77B] text-white'
                        : 'bg-[#F3FBF6] text-[#4B7A60] border border-[#D4EFE0]'
                    }`}
                  >
                    ×{post.outlier_ratio}
                  </span>
                </div>

                <h3 className="font-display text-sm font-extrabold text-[#0F3B24] leading-snug line-clamp-2">
                  {post.hook_text}
                </h3>

                <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-semibold text-[#4B7A60]">
                  <span className="px-2 py-0.5 rounded-md bg-[#F4FBF6] border border-[#E0F3E7]">
                    {post.topic}
                  </span>
                  <span className="px-2 py-0.5 rounded-md bg-[#F4FBF6] border border-[#E0F3E7]">
                    {post.format}
                  </span>
                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-[#F4FBF6] border border-[#E0F3E7] tabular-nums">
                    <Clock className="w-3 h-3 text-[#22A861]" />
                    {post.duration_sec}с
                  </span>
                </div>
              </div>

              <div className="pt-3 border-t border-[#E6F5EC] flex items-center justify-between gap-2 text-xs">
                <div className="tabular-nums">
                  <span className="font-display font-extrabold text-[#0F3B24]">{formatNum(post.views)}</span>
                  <span className="text-[11px] text-[#5A856D] ml-1">(мед. {formatNum(post.author_median_views)})</span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-[11px] font-extrabold text-[#17874C] tabular-nums">
                    ER {post.engagement_rate}%
                  </span>
                  <a
                    href={post.url}
                    target="_blank"
                    rel="noreferrer"
                    onClick={(e) => e.stopPropagation()}
                    className="w-8 h-8 rounded-xl bg-[#F4FBF6] hover:bg-[#E2F7EA] border border-[#D4EFE0] flex items-center justify-center text-[#136B3D]"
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
