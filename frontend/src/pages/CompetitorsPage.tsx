import React, { useCallback, useEffect, useState } from 'react';
import {
  Clock,
  ExternalLink,
  Filter,
  Globe,
  Link2,
  Loader2,
  Radar,
  Search,
  Sparkles,
  Trash2,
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

export const CompetitorsPage: React.FC<CompetitorsPageProps> = ({
  onSelectPost,
  onGoStudio,
  onNotify,
}) => {
  const [data, setData] = useState<CompetitorsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [liveScraping, setLiveScraping] = useState(false);
  const [importingUrl, setImportingUrl] = useState(false);

  const [scrapeQuery, setScrapeQuery] = usePersistedState('comp_scrape_query_v4', 'психология тревожность дыхание');
  const [scrapePlatforms, setScrapePlatforms] = usePersistedState<Platform[]>('comp_scrape_plats_v4', ['youtube']);
  const [importUrl, setImportUrl] = useState('');

  const [platform, setPlatform] = usePersistedState<string>('comp_filter_plat_v4', 'all');
  const [outliersOnly, setOutliersOnly] = usePersistedState<boolean>('comp_outliers_only_v4', false);
  const [search, setSearch] = usePersistedState<string>('comp_search_v4', '');
  const [sort, setSort] = usePersistedState<string>('comp_sort_v4', 'outlier_desc');

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.getCompetitors({
        platform,
        outliers_only: outliersOnly,
        search,
        sort,
      });
      setData(res);
    } catch (e) {
      onNotify('Ошибка загрузки', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setLoading(false);
    }
  }, [platform, outliersOnly, search, sort, onNotify]);

  useEffect(() => {
    const t = window.setTimeout(() => loadData(), 150);
    return () => window.clearTimeout(t);
  }, [loadData]);

  const toggleScrapePlat = (pl: Platform) => {
    setScrapePlatforms((prev) =>
      prev.includes(pl) ? (prev.length > 1 ? prev.filter((x) => x !== pl) : prev) : [...prev, pl],
    );
  };

  const handleLiveScrape = async () => {
    setLiveScraping(true);
    onNotify('Идёт живой парсинг...', `Ищем реальные видео по запросу «${scrapeQuery}»`, 'info');
    try {
      const res = await api.scrapeLive({
        query: scrapeQuery.trim() || 'психология тревожность',
        platforms: scrapePlatforms,
        max_per_platform: 18,
        headless: false,
      });
      await loadData();
      if (res.scraped_count > 0) {
        onNotify(
          `Спарсено ${res.scraped_count} реальных видео`,
          res.errors?.length ? res.errors[0] : `Аутлайеров в базе: ${res.outliers_total}`,
          'success',
        );
      } else {
        onNotify('Парсинг не вернул видео', res.errors?.[0] || 'Проверьте запрос или подключите Chrome-Мост.', 'warning');
      }
    } catch (e) {
      onNotify('Ошибка парсинга', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setLiveScraping(false);
    }
  };

  const handleImportUrl = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!importUrl.trim()) return;
    setImportingUrl(true);
    try {
      const res = await api.importCompetitorUrl({ url: importUrl.trim(), topic: scrapeQuery.split(' ')[0] || 'Психология' });
      if (res.ok) {
        setImportUrl('');
        await loadData();
        onNotify('Видео добавлено по ссылке', res.title || res.author, 'success');
      } else {
        onNotify('Не удалось добавить ссылку', res.error || '', 'warning');
      }
    } catch (err) {
      onNotify('Ошибка импорта', err instanceof Error ? err.message : '', 'warning');
    } finally {
      setImportingUrl(false);
    }
  };

  const handleClear = async () => {
    await api.clearCompetitors();
    await loadData();
    onNotify('База конкурентов очищена', 'Можно запустить новый поиск.', 'info');
  };

  const analysis = data?.analysis;

  return (
    <div className="space-y-5">
      {/* Real Live Scraper */}
      <section className="gk-card p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h1 className="font-display text-lg sm:text-xl font-extrabold text-[#0F3B24] flex items-center gap-2">
              <Radar className="w-5 h-5 text-[#22A861]" />
              <span>Живой парсер конкурентов и аутлайеров</span>
            </h1>
            <p className="text-xs text-[#4B7A60] mt-0.5">
              Ищем только короткие Shorts (до 60 сек, ориентир 20–30 сек) — без длинных часовых видео. YouTube работает сразу, TikTok и Instagram — через Chrome-Мост.
            </p>
          </div>
          {(analysis?.total_posts ?? 0) > 0 && (
            <button type="button" onClick={handleClear} className="gk-btn gk-btn-sm gk-btn-white shrink-0">
              <Trash2 className="w-3.5 h-3.5 text-[#5A856D]" />
              <span>Очистить базу</span>
            </button>
          )}
        </div>

        {/* Live Search Row */}
        <div className="rounded-2xl bg-[#F4FBF6] border border-[#D4EFE0] p-3.5 sm:p-4 space-y-3">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-2.5 items-center">
            <div className="lg:col-span-5">
              <input
                value={scrapeQuery}
                onChange={(e) => setScrapeQuery(e.target.value)}
                placeholder="Введите тему или ключевые слова..."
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
                <span>{liveScraping ? 'Парсинг...' : 'Спарсить LIVE'}</span>
              </button>
            </div>
          </div>

          {/* Direct Real URL Import */}
          <form onSubmit={handleImportUrl} className="flex flex-col sm:flex-row gap-2 pt-2 border-t border-[#E0F3E7]">
            <div className="relative flex-1">
              <Link2 className="w-4 h-4 text-[#5A856D] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                value={importUrl}
                onChange={(e) => setImportUrl(e.target.value)}
                placeholder="Или вставьте реальную ссылку на ролик TikTok / YouTube / Instagram..."
                className="gk-input bg-white pl-10"
              />
            </div>
            <button type="submit" disabled={importingUrl} className="gk-btn gk-btn-white sm:w-auto w-full">
              <span>{importingUrl ? 'Загрузка...' : 'Добавить по ссылке'}</span>
            </button>
          </form>
        </div>

        {/* Real KPI Row */}
        {analysis && analysis.total_posts > 0 && (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            {[
              { label: 'Реальных авторов', val: `${analysis.total_authors}` },
              { label: 'Спарсено видео', val: `${analysis.total_posts}` },
              { label: 'Аутлайеров (≥×2.5)', val: `${analysis.outlier_count}` },
              { label: 'Средняя длина', val: `${analysis.avg_outlier_duration_sec} сек` },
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

      {/* Real Data-Driven Insights (shown only when real videos exist!) */}
      {analysis && analysis.total_posts > 0 && (
        <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="gk-card p-5 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-display text-base font-extrabold text-[#0F3B24] flex items-center gap-1.5">
                <TrendingUp className="w-4.5 h-4.5 text-[#22A861]" />
                <span>Топ-хуки из спарсенных видео</span>
              </h2>
              <button type="button" onClick={() => onGoStudio()} className="gk-btn gk-btn-sm gk-btn-tint">
                В Студию →
              </button>
            </div>
            <div className="space-y-2">
              {analysis.top_hooks.map((h, idx) => (
                <div key={`${h.pattern}-${idx}`} className="rounded-2xl bg-[#F4FBF6] border border-[#DCF2E4] p-3 overflow-hidden">
                  <div className="flex items-center justify-between gap-2 min-w-0">
                    <span className="text-xs font-extrabold text-[#0F3B24] truncate min-w-0 flex-1">{h.pattern}</span>
                    <span className="text-[11px] font-extrabold px-2 py-0.5 rounded-full bg-white border border-[#9AE6BC] text-[#136B3D] tabular-nums shrink-0">
                      {h.avg_lift}
                    </span>
                  </div>
                  <p className="text-xs font-semibold text-[#1B9955] mt-1 break-words">«{h.example}»</p>
                  <p className="text-[11px] text-[#4B7A60] mt-0.5 break-words">{h.recommendation}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="gk-card p-5 space-y-3">
            <h2 className="font-display text-base font-extrabold text-[#0F3B24] flex items-center gap-1.5">
              <Sparkles className="w-4.5 h-4.5 text-[#22A861]" />
              <span>Выводы по форматам и длительности</span>
            </h2>
            <div className="space-y-2">
              {analysis.delivery_insights.map((ins) => (
                <div key={ins.dimension} className="rounded-2xl bg-[#F4FBF6] border border-[#DCF2E4] p-3">
                  <div className="text-xs font-extrabold text-[#136B3D]">{ins.dimension}</div>
                  <p className="text-xs text-[#0F3B24] mt-0.5">{ins.finding}</p>
                  <p className="text-[11px] font-semibold text-[#3A6A50] mt-1">→ {ins.action}</p>
                </div>
              ))}
            </div>
          </div>
        </section>
      )}

      {/* Filter Bar */}
      {(data?.posts?.length || 0) > 0 || search || outliersOnly ? (
        <section className="gk-card p-4">
          <div className="grid grid-cols-1 md:grid-cols-12 gap-2.5 items-center">
            <div className="md:col-span-4 relative">
              <Search className="w-4 h-4 text-[#5A856D] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Поиск по автору или заголовку..."
                className="gk-input pl-10"
              />
            </div>

            <div className="md:col-span-4 grid grid-cols-4 gap-1 bg-[#F3FBF6] p-1 rounded-2xl border border-[#D4EFE0] h-[42px]">
              {[
                { k: 'all', label: 'Все' },
                { k: 'youtube', label: 'YT' },
                { k: 'tiktok', label: 'TikTok' },
                { k: 'instagram', label: 'IG' },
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
                <option value="duration_asc">Короткие</option>
              </select>
            </div>
          </div>
        </section>
      ) : null}

      {/* Real Video Cards Grid */}
      {loading ? (
        <div className="gk-card p-10 flex items-center justify-center gap-2 text-sm font-bold text-[#3A6A50]">
          <Loader2 className="w-4 h-4 animate-spin text-[#32C374]" />
          <span>Загружаем...</span>
        </div>
      ) : (data?.posts || []).length === 0 ? (
        <div className="gk-card p-10 text-center space-y-3">
          <h2 className="font-display text-base font-extrabold text-[#0F3B24]">
            {outliersOnly ? 'По фильтру аутлайеров пусто' : 'База чистая — придуманных данных нет'}
          </h2>
          <p className="text-xs text-[#4B7A60] max-w-md mx-auto">
            {outliersOnly
              ? 'Отключите фильтр «Аутлайеры», чтобы увидеть все спарсенные реальные ролики.'
              : 'Введите любую тему выше и нажмите «Спарсить LIVE» — агент загрузит реальные видео YouTube (с рабочими ссылками и RSS-аналитикой каналов) за 2–3 секунды.'}
          </p>
          <div className="flex justify-center gap-2">
            {outliersOnly ? (
              <button type="button" onClick={() => setOutliersOnly(false)} className="gk-btn gk-btn-white">
                Показать все видео
              </button>
            ) : (
              <button type="button" disabled={liveScraping} onClick={handleLiveScrape} className="gk-btn gk-btn-primary">
                <Globe className="w-4 h-4" />
                <span>Спарсить реальные видео сейчас</span>
              </button>
            )}
          </div>
        </div>
      ) : (
        <section className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {(data?.posts || []).slice(0, 60).map((post) => (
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
                <a
                  href={post.url}
                  target="_blank"
                  rel="noreferrer"
                  onClick={(e) => e.stopPropagation()}
                  className="gk-btn gk-btn-sm gk-btn-white px-2.5"
                  title="Открыть реальное видео"
                >
                  <ExternalLink className="w-3.5 h-3.5 text-[#22A861]" />
                </a>
              </div>
            </div>
          ))}
        </section>
      )}
    </div>
  );
};
