import React, { useState } from 'react';
import {
  ArrowRight,
  Award,
  CheckCircle2,
  Edit3,
  ExternalLink,
  Film,
  Radar,
  Save,
  Send,
  Sparkles,
  Users,
  X,
} from 'lucide-react';
import { api } from '../api/client';
import type { AccountItem, OverviewResponse, Platform, TabKey } from '../types/api';
import { formatDateShort, formatNum, platformLabel, statusLabel } from '../utils/format';

interface OverviewPageProps {
  overview: OverviewResponse | null;
  loading: boolean;
  autopilotBusy: boolean;
  onRunAutopilot: () => void;
  onNavigate: (tab: TabKey) => void;
  onReload: () => void;
  onNotify: (title: string, message?: string, variant?: 'info' | 'success' | 'warning') => void;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({
  overview,
  loading,
  autopilotBusy,
  onRunAutopilot,
  onNavigate,
  onReload,
  onNotify,
}) => {
  const [editingPlatform, setEditingPlatform] = useState<Platform | null>(null);
  const [draftHandle, setDraftHandle] = useState('');
  const [draftUrl, setDraftUrl] = useState('');
  const [draftBio, setDraftBio] = useState('');
  const [savingAcc, setSavingAcc] = useState(false);

  const startEdit = (acc: AccountItem) => {
    setEditingPlatform(acc.platform);
    setDraftHandle(acc.handle);
    setDraftUrl(acc.profile_url);
    setDraftBio(acc.bio);
  };

  const saveAccount = async (platform: Platform) => {
    setSavingAcc(true);
    try {
      await api.updateAccount(platform, {
        handle: draftHandle.trim(),
        profile_url: draftUrl.trim(),
        bio: draftBio.trim(),
        status: 'connected',
      });
      setEditingPlatform(null);
      onReload();
      onNotify('Аккаунт сохранён', `${platformLabel(platform)} обновлён (${draftHandle.trim()})`, 'success');
    } catch (e) {
      onNotify('Ошибка сохранения', e instanceof Error ? e.message : 'Попробуйте ещё раз', 'warning');
    } finally {
      setSavingAcc(false);
    }
  };

  const p = overview?.pipeline;

  return (
    <div className="space-y-5">
      {/* GiftKit Hero Gradient Banner in Light Green & White */}
      <section className="mint-gradient-banner rounded-3xl p-5 sm:p-7 text-white relative overflow-hidden">
        <div className="absolute -top-12 -right-12 w-52 h-52 rounded-full bg-white/15 blur-xl pointer-events-none" />
        <div className="absolute -bottom-16 left-1/3 w-44 h-44 rounded-full bg-white/10 blur-xl pointer-events-none" />

        <div className="relative flex flex-col lg:flex-row lg:items-center lg:justify-between gap-5">
          <div className="space-y-2 max-w-2xl">
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/20 backdrop-blur-xs text-[11px] font-extrabold tracking-wide uppercase">
              <Sparkles className="w-3.5 h-3.5" />
              <span>AI-агент · Психология и духовные практики</span>
            </div>
            <h1 className="font-display text-2xl sm:text-3xl font-extrabold tracking-tight leading-tight">
              Контроль TikTok, Instagram Reels и YouTube Shorts из одного окна
            </h1>
            <p className="text-xs sm:text-sm text-white/95 font-medium leading-relaxed">
              Сбор 50+ конкурентов и поиск аутлайеров → генерация 3 оригинальных коротких видео с MP4 и субтитрами → автопубликация 9 постов → замер метрик и суперрезультата.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            <button
              type="button"
              disabled={autopilotBusy}
              onClick={onRunAutopilot}
              className="h-11 px-5 rounded-2xl bg-white text-[#157343] hover:bg-[#F2FBF5] font-display font-extrabold text-xs sm:text-sm shadow-lg transition-all active:scale-[0.98] flex items-center gap-2 cursor-pointer disabled:opacity-60"
            >
              <Sparkles className="w-4 h-4 text-[#27AE67]" />
              <span>{autopilotBusy ? 'Выполняется цикл...' : 'Запустить полный цикл AI-агента'}</span>
            </button>
            <button
              type="button"
              onClick={() => onNavigate('studio')}
              className="h-11 px-4 rounded-2xl bg-white/20 hover:bg-white/30 border border-white/40 text-white font-bold text-xs sm:text-sm transition-all cursor-pointer flex items-center gap-1.5"
            >
              <span>Открыть студию</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </section>

      {/* 4-Stage Pipeline KPI Cards */}
      <section className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {[
          {
            title: '1. Анализ конкурентов',
            value: `${p?.competitors_collected ?? 0} авторов`,
            sub: `${p?.outliers_detected ?? 0} аутлайеров из ${p?.competitor_posts ?? 0} постов`,
            icon: Radar,
            tab: 'competitors' as TabKey,
          },
          {
            title: '2. AI-Видео Студия',
            value: `${p?.videos_created ?? 0} / 3 видео`,
            sub: 'Сценарии, 9:16 MP4, SRT, 432 Гц',
            icon: Film,
            tab: 'studio' as TabKey,
          },
          {
            title: '3. Автопубликации',
            value: `${p?.publications_count ?? 0} / 9 постов`,
            sub: `Проверено публично: ${p?.publications_verified ?? 0}`,
            icon: Send,
            tab: 'publish' as TabKey,
          },
          {
            title: '4. Охват и Суперрезультат',
            value: formatNum(overview?.metrics_totals.views ?? 0),
            sub: `+${overview?.metrics_totals.follower_delta ?? 0} подписчиков · ${
              p?.super_result_achieved ? 'Суперрезультат ✓' : 'Ожидание замера'
            }`,
            icon: Award,
            tab: 'metrics' as TabKey,
          },
        ].map((card) => {
          const Icon = card.icon;
          return (
            <button
              key={card.title}
              type="button"
              onClick={() => onNavigate(card.tab)}
              className="mint-card mint-card-hover rounded-2xl p-4 text-left cursor-pointer flex flex-col justify-between gap-2.5"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-[11px] font-bold text-[#4B7A60]">{card.title}</span>
                <span className="w-8 h-8 rounded-xl bg-[#E9F9EF] border border-[#C6EED7] flex items-center justify-center text-[#1F9D5A]">
                  <Icon className="w-4 h-4" />
                </span>
              </div>
              <div>
                <div className="font-display text-lg sm:text-xl font-extrabold text-[#103A24] tabular-nums">
                  {loading ? '...' : card.value}
                </div>
                <div className="text-[11px] font-medium text-[#5A856D] mt-0.5">{card.sub}</div>
              </div>
            </button>
          );
        })}
      </section>

      {/* Super-Result Highlight Banner */}
      {overview?.super_result && (
        <section className="mint-card rounded-3xl p-4 sm:p-5 flex flex-col md:flex-row md:items-center justify-between gap-4 border-[#9CE9BE]">
          <div className="flex items-start gap-3">
            <div className="w-10 h-10 rounded-2xl bg-[#E9F9EF] border border-[#A9ECC6] flex items-center justify-center text-[#1C9956] shrink-0">
              <Award className="w-5 h-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#1C9956]">
                  {overview.super_result.achieved ? 'Суперрезультат подтверждён' : 'Статус суперрезультата'}
                </span>
                <span className="text-[10.5px] font-bold px-2 py-0.5 rounded-full bg-[#F2FBF5] border border-[#D8F0E1] text-[#3E6B52] tabular-nums">
                  Замер: {formatDateShort(overview.super_result.measured_at)}
                </span>
              </div>
              <p className="text-xs sm:text-sm font-bold text-[#103A24] mt-1 leading-snug">
                {overview.super_result.headline}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => onNavigate('metrics')}
            className="h-9 px-4 rounded-xl mint-btn-soft text-xs font-extrabold shrink-0 cursor-pointer"
          >
            Открыть сравнение
          </button>
        </section>
      )}

      {/* 3 Niche Accounts (TikTok, Instagram, YouTube) */}
      <section className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="font-display text-base sm:text-lg font-extrabold text-[#103A24]">
              3 новых аккаунта (Психология и духовные практики)
            </h2>
            <p className="text-xs text-[#4B7A60]">
              Укажите реальные ссылки и @handles ваших аккаунтов — агент использует их при публикации и в итоговом отчёте.
            </p>
          </div>
          <span className="hidden sm:inline-flex items-center gap-1.5 text-[11px] font-bold px-3 py-1 rounded-full bg-white border border-[#D8F0E1] text-[#157343]">
            <Users className="w-3.5 h-3.5" />
            {overview?.dry_run ? 'Режим Sandbox' : 'Режим Live API'}
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
          {(overview?.accounts || []).map((acc) => {
            const isEditing = editingPlatform === acc.platform;
            return (
              <div key={acc.id} className="mint-card rounded-3xl p-4 sm:p-5 flex flex-col justify-between gap-3">
                <div className="space-y-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-extrabold px-2.5 py-1 rounded-xl bg-[#E9F9EF] text-[#157343] border border-[#BCEAD0]">
                      {platformLabel(acc.platform)}
                    </span>
                    <span className="inline-flex items-center gap-1 text-[11px] font-bold text-[#1F9D5A]">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      {statusLabel(acc.status)}
                    </span>
                  </div>

                  {isEditing ? (
                    <div className="space-y-2 pt-1">
                      <input
                        value={draftHandle}
                        onChange={(e) => setDraftHandle(e.target.value)}
                        placeholder="@handle"
                        className="w-full h-9 px-3 rounded-xl bg-[#F4FBF6] border border-[#BCEAD0] text-xs font-bold text-[#103A24] focus:outline-none focus:border-[#34C77B]"
                      />
                      <input
                        value={draftUrl}
                        onChange={(e) => setDraftUrl(e.target.value)}
                        placeholder="https://..."
                        className="w-full h-9 px-3 rounded-xl bg-[#F4FBF6] border border-[#BCEAD0] text-xs font-medium text-[#103A24] focus:outline-none focus:border-[#34C77B]"
                      />
                      <textarea
                        value={draftBio}
                        onChange={(e) => setDraftBio(e.target.value)}
                        rows={2}
                        className="w-full p-2.5 rounded-xl bg-[#F4FBF6] border border-[#BCEAD0] text-xs text-[#103A24] focus:outline-none focus:border-[#34C77B]"
                      />
                    </div>
                  ) : (
                    <>
                      <div>
                        <div className="font-display text-base font-extrabold text-[#103A24]">
                          {acc.handle}
                        </div>
                        <div className="text-xs font-semibold text-[#3E6B52]">{acc.display_name}</div>
                      </div>
                      <p className="text-[11.5px] text-[#5A856D] leading-relaxed">{acc.bio}</p>
                    </>
                  )}
                </div>

                <div className="pt-2 border-t border-[#E6F5EC] flex items-center justify-between gap-2">
                  <div className="text-xs font-extrabold text-[#103A24] tabular-nums">
                    {formatNum(acc.followers)} <span className="font-semibold text-[#5A856D]">подп.</span>
                  </div>

                  {isEditing ? (
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={savingAcc}
                        onClick={() => saveAccount(acc.platform)}
                        className="h-8 px-3 rounded-xl mint-btn-primary text-[11px] font-extrabold flex items-center gap-1 cursor-pointer"
                      >
                        <Save className="w-3.5 h-3.5" />
                        <span>Сохранить</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setEditingPlatform(null)}
                        className="h-8 w-8 rounded-xl mint-btn-soft flex items-center justify-center cursor-pointer"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ) : (
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => startEdit(acc)}
                        className="h-8 px-2.5 rounded-xl mint-btn-soft text-[11px] font-bold flex items-center gap-1 cursor-pointer"
                      >
                        <Edit3 className="w-3 h-3" />
                        <span>Изменить</span>
                      </button>
                      <a
                        href={acc.profile_url}
                        target="_blank"
                        rel="noreferrer"
                        className="h-8 w-8 rounded-xl mint-btn-soft flex items-center justify-center"
                        title="Открыть профиль"
                      >
                        <ExternalLink className="w-3.5 h-3.5" />
                      </a>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Live Agent Activity Feed */}
      <section className="mint-card rounded-3xl p-4 sm:p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-sm sm:text-base font-extrabold text-[#103A24]">
            Журнал действий AI-агента
          </h2>
          <span className="text-[11px] font-bold text-[#4B7A60]">Последние события</span>
        </div>
        {overview?.logs && overview.logs.length > 0 ? (
          <div className="space-y-2">
            {overview.logs.slice(0, 6).map((log) => (
              <div
                key={log.id}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-1 px-3.5 py-2.5 rounded-2xl bg-[#F4FBF6] border border-[#E0F3E7]"
              >
                <div className="flex items-center gap-2 min-w-0">
                  <span className="text-[10px] font-extrabold uppercase px-2 py-0.5 rounded-md bg-white border border-[#BCEAD0] text-[#157343] shrink-0">
                    {log.stage}
                  </span>
                  <span className="text-xs font-semibold text-[#103A24] truncate">{log.message}</span>
                </div>
                <span className="text-[10.5px] font-semibold text-[#6C947E] tabular-nums shrink-0">
                  {formatDateShort(log.created_at)}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-[#5A856D]">Журнал пуст — нажмите «Запустить полный цикл AI-агента».</p>
        )}
      </section>
    </div>
  );
};
