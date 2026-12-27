import React, { useState } from 'react';
import {
  ArrowRight,
  Award,
  CheckCircle2,
  Edit3,
  ExternalLink,
  Film,
  Globe,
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
      onNotify('Ошибка сохранения', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setSavingAcc(false);
    }
  };

  const p = overview?.pipeline;
  const chromeLive = Boolean(overview?.browser?.cdp_connected);

  return (
    <div className="space-y-5">
      {/* GiftKit Hero Banner — Crisp Desktop & Mobile Alignment */}
      <section className="gk-hero rounded-3xl p-5 sm:p-7 text-white relative overflow-hidden">
        <div className="absolute -top-14 -right-12 w-56 h-56 rounded-full bg-white/15 blur-2xl pointer-events-none" />
        <div className="absolute -bottom-16 left-1/3 w-48 h-48 rounded-full bg-white/10 blur-2xl pointer-events-none" />

        <div className="relative flex flex-col lg:flex-row lg:items-center lg:justify-between gap-5">
          <div className="space-y-2.5 max-w-2xl">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 h-7 px-3 rounded-full bg-white/20 backdrop-blur-xs text-[11px] font-extrabold uppercase tracking-wide">
                <Sparkles className="w-3.5 h-3.5" />
                <span>AI-агент · TikTok · Instagram · YouTube</span>
              </span>
              <span className="inline-flex items-center gap-1.5 h-7 px-3 rounded-full bg-white/20 text-[11px] font-bold">
                <Globe className="w-3.5 h-3.5" />
                <span>{chromeLive ? 'Chrome LIVE 9222 активен' : 'Playwright LIVE готов'}</span>
              </span>
            </div>
            <h1 className="font-display text-2xl sm:text-3xl font-extrabold tracking-tight leading-tight">
              Живой AI-комбайн для скрейпинга, видео с озвучкой и автопостинга
            </h1>
            <p className="text-xs sm:text-sm text-white/95 font-medium leading-relaxed">
              Скрейпинг конкурентов и аутлайеров через Playwright в вашем Chrome → создание HD видео (мультик, motion, склейка клипов, Google Flow, нейронный голос, своя музыка, 4 хештега + #CreatorSearchInsights) → живая публикация на 3 платформы → замер суперрезультата.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:flex lg:flex-col gap-2.5 shrink-0 lg:w-72">
            <button
              type="button"
              disabled={autopilotBusy}
              onClick={onRunAutopilot}
              className="gk-btn gk-btn-lg bg-white text-[#136B3D] hover:bg-[#F3FBF6] border border-white shadow-lg w-full"
            >
              <Sparkles className="w-4 h-4 text-[#22A861]" />
              <span>{autopilotBusy ? 'Выполняю цикл...' : 'Запустить полный цикл'}</span>
            </button>
            <button
              type="button"
              onClick={() => onNavigate('browser')}
              className="gk-btn gk-btn-lg bg-white/20 hover:bg-white/30 border border-white/40 text-white w-full"
            >
              <Globe className="w-4 h-4" />
              <span>Открыть Браузер LIVE</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </section>

      {/* 4 Uniform Pipeline KPI Cards */}
      <section className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
        {[
          {
            title: '1. Конкуренты (LIVE + 52)',
            value: `${p?.competitors_collected ?? 0} авторов`,
            sub: `${p?.outliers_detected ?? 0} аутлайеров из ${p?.competitor_posts ?? 0} постов`,
            icon: Radar,
            tab: 'competitors' as TabKey,
          },
          {
            title: '2. Видео-Студия (HD + TTS)',
            value: `${p?.videos_created ?? 0} видео`,
            sub: 'Мультик / Клипы / Голос / Музыка',
            icon: Film,
            tab: 'studio' as TabKey,
          },
          {
            title: '3. Публикатор (9 постов)',
            value: `${p?.publications_count ?? 0} / 9 постов`,
            sub: `Публично: ${p?.publications_verified ?? 0} · #CreatorSearchInsights`,
            icon: Send,
            tab: 'publish' as TabKey,
          },
          {
            title: '4. Охват и Суперрезультат',
            value: formatNum(overview?.metrics_totals.views ?? 0),
            sub: `+${overview?.metrics_totals.follower_delta ?? 0} подп. · ${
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
              className="gk-card gk-card-hover p-4 sm:p-5 text-left cursor-pointer flex flex-col justify-between gap-3"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-[11.5px] font-bold text-[#4B7A60] leading-snug">{card.title}</span>
                <span className="w-9 h-9 rounded-2xl bg-[#E8F9EF] border border-[#C0EDD3] flex items-center justify-center text-[#1B9955] shrink-0">
                  <Icon className="w-4 h-4" />
                </span>
              </div>
              <div>
                <div className="font-display text-xl sm:text-2xl font-extrabold text-[#0F3B24] tabular-nums">
                  {loading ? '...' : card.value}
                </div>
                <div className="text-[11px] font-medium text-[#5A856D] mt-0.5 leading-snug">{card.sub}</div>
              </div>
            </button>
          );
        })}
      </section>

      {/* Super-Result Card */}
      {overview?.super_result && (
        <section className="gk-card p-4 sm:p-5 flex flex-col md:flex-row md:items-center justify-between gap-4 border-[#9CE9BE]">
          <div className="flex items-start gap-3.5">
            <div className="w-11 h-11 rounded-2xl bg-[#E8F9EF] border border-[#A5EBC4] flex items-center justify-center text-[#199352] shrink-0">
              <Award className="w-5 h-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#17874C]">
                  {overview.super_result.achieved ? 'Суперрезультат подтверждён' : 'Мониторинг суперрезультата'}
                </span>
                <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-[#F3FBF6] border border-[#D4EFE0] text-[#3A6A50] tabular-nums">
                  Замер: {formatDateShort(overview.super_result.measured_at)}
                </span>
              </div>
              <p className="text-xs sm:text-sm font-bold text-[#0F3B24] mt-1 leading-snug">
                {overview.super_result.headline}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => onNavigate('metrics')}
            className="gk-btn gk-btn-white w-full md:w-auto shrink-0"
          >
            <span>Открыть сравнение</span>
            <ArrowRight className="w-3.5 h-3.5 text-[#22A861]" />
          </button>
        </section>
      )}

      {/* 3 Niche Accounts */}
      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-display text-base sm:text-lg font-extrabold text-[#0F3B24]">
              3 аккаунта (TikTok · Instagram · YouTube)
            </h2>
            <p className="text-xs text-[#4B7A60]">
              Задайте реальные @handles и ссылки ваших аккаунтов — они используются при LIVE-публикации и в отчёте.
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 h-8 px-3 rounded-full bg-white border border-[#D4EFE0] text-[11px] font-bold text-[#136B3D]">
            <Users className="w-3.5 h-3.5 text-[#27AE67]" />
            <span>{overview?.dry_run ? 'Sandbox · Безопасный тест' : 'Live Mode'}</span>
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {(overview?.accounts || []).map((acc) => {
            const isEditing = editingPlatform === acc.platform;
            return (
              <div key={acc.id} className="gk-card p-5 flex flex-col justify-between gap-4">
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-extrabold px-3 py-1 rounded-xl bg-[#E8F9EF] text-[#136B3D] border border-[#B8EED0]">
                      {platformLabel(acc.platform)}
                    </span>
                    <span className="inline-flex items-center gap-1 text-[11px] font-bold text-[#1B9955]">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      {statusLabel(acc.status)}
                    </span>
                  </div>

                  {isEditing ? (
                    <div className="space-y-2.5">
                      <input
                        value={draftHandle}
                        onChange={(e) => setDraftHandle(e.target.value)}
                        placeholder="@handle"
                        className="gk-input"
                      />
                      <input
                        value={draftUrl}
                        onChange={(e) => setDraftUrl(e.target.value)}
                        placeholder="https://..."
                        className="gk-input"
                      />
                      <textarea
                        value={draftBio}
                        onChange={(e) => setDraftBio(e.target.value)}
                        rows={2}
                        className="gk-textarea"
                      />
                    </div>
                  ) : (
                    <>
                      <div>
                        <div className="font-display text-base font-extrabold text-[#0F3B24]">
                          {acc.handle}
                        </div>
                        <div className="text-xs font-semibold text-[#3A6A50]">{acc.display_name}</div>
                      </div>
                      <p className="text-xs text-[#5A856D] leading-relaxed">{acc.bio}</p>
                    </>
                  )}
                </div>

                <div className="pt-3 border-t border-[#E6F5EC] flex items-center justify-between gap-2">
                  <div className="text-xs font-extrabold text-[#0F3B24] tabular-nums">
                    {formatNum(acc.followers)} <span className="font-semibold text-[#5A856D]">подп.</span>
                  </div>

                  {isEditing ? (
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={savingAcc}
                        onClick={() => saveAccount(acc.platform)}
                        className="gk-btn gk-btn-sm gk-btn-primary"
                      >
                        <Save className="w-3.5 h-3.5" />
                        <span>Сохранить</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setEditingPlatform(null)}
                        className="gk-btn gk-btn-sm gk-btn-white px-2.5"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ) : (
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => startEdit(acc)}
                        className="gk-btn gk-btn-sm gk-btn-white"
                      >
                        <Edit3 className="w-3.5 h-3.5 text-[#22A861]" />
                        <span>Изменить</span>
                      </button>
                      <a
                        href={acc.profile_url}
                        target="_blank"
                        rel="noreferrer"
                        className="gk-btn gk-btn-sm gk-btn-white px-2.5"
                        title="Открыть профиль"
                      >
                        <ExternalLink className="w-3.5 h-3.5 text-[#22A861]" />
                      </a>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Activity Log */}
      <section className="gk-card p-5 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-display text-base font-extrabold text-[#0F3B24]">
            Журнал действий AI-агента
          </h2>
          <button
            type="button"
            onClick={() => onNavigate('browser')}
            className="gk-btn gk-btn-sm gk-btn-tint"
          >
            Все логи и скриншоты
          </button>
        </div>
        <div className="space-y-2">
          {(overview?.logs || []).slice(0, 6).map((log) => (
            <div
              key={log.id}
              className="flex flex-col sm:flex-row sm:items-center justify-between gap-1.5 px-3.5 py-2.5 rounded-2xl bg-[#F5FCF7] border border-[#DCF2E4]"
            >
              <div className="flex items-center gap-2 min-w-0">
                <span className="text-[10px] font-extrabold uppercase px-2 py-0.5 rounded-md bg-white border border-[#B8EED0] text-[#136B3D] shrink-0">
                  {log.stage}
                </span>
                <span className="text-xs font-semibold text-[#0F3B24] truncate">{log.message}</span>
              </div>
              <span className="text-[11px] font-semibold text-[#66917A] tabular-nums shrink-0">
                {formatDateShort(log.created_at)}
              </span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
