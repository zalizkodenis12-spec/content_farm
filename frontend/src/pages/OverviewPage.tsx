import React, { useState } from 'react';
import {
  ArrowRight,
  Award,
  CheckCircle2,
  Edit3,
  ExternalLink,
  Film,
  Globe,
  Plus,
  Radar,
  Save,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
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
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draftHandle, setDraftHandle] = useState('');
  const [draftUrl, setDraftUrl] = useState('');
  const [draftBio, setDraftBio] = useState('');
  const [savingAcc, setSavingAcc] = useState(false);

  const [showAddForm, setShowAddForm] = useState(false);
  const [newPlatform, setNewPlatform] = useState<Platform>('tiktok');
  const [newHandle, setNewHandle] = useState('');
  const [newName, setNewName] = useState('');
  const [newUrl, setNewUrl] = useState('');
  const [addingAcc, setAddingAcc] = useState(false);
  const [checkingHealth, setCheckingHealth] = useState(false);

  const startEdit = (acc: AccountItem) => {
    setEditingId(acc.id);
    setDraftHandle(acc.handle);
    setDraftUrl(acc.profile_url);
    setDraftBio(acc.bio);
  };

  const saveAccount = async (acc: AccountItem) => {
    setSavingAcc(true);
    try {
      await api.updateAccount(acc.id, {
        handle: draftHandle.trim(),
        profile_url: draftUrl.trim(),
        bio: draftBio.trim(),
        status: 'connected',
      });
      setEditingId(null);
      onReload();
      onNotify('Аккаунт сохранён', `${platformLabel(acc.platform)} обновлён`, 'success');
    } catch (e) {
      onNotify('Ошибка сохранения', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setSavingAcc(false);
    }
  };

  const handleAddAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newHandle.trim()) return;
    setAddingAcc(true);
    try {
      await api.createAccount({
        platform: newPlatform,
        handle: newHandle.trim(),
        display_name: newName.trim() || newHandle.trim(),
        profile_url: newUrl.trim(),
        is_active: true,
      });
      setNewHandle('');
      setNewName('');
      setNewUrl('');
      setShowAddForm(false);
      onReload();
      onNotify('Аккаунт подключён', `${platformLabel(newPlatform)}: ${newHandle.trim()}`, 'success');
    } catch (err) {
      onNotify('Ошибка подключения', err instanceof Error ? err.message : '', 'warning');
    } finally {
      setAddingAcc(false);
    }
  };

  const handleActivate = async (acc: AccountItem) => {
    try {
      await api.activateAccount(acc.id);
      onReload();
      onNotify('Активный аккаунт переключён', `${platformLabel(acc.platform)} → ${acc.handle}`, 'success');
    } catch (e) {
      onNotify('Ошибка', e instanceof Error ? e.message : '', 'warning');
    }
  };

  const handleDelete = async (acc: AccountItem) => {
    try {
      await api.deleteAccount(acc.id);
      onReload();
      onNotify('Аккаунт удалён', acc.handle, 'info');
    } catch (e) {
      onNotify('Ошибка удаления', e instanceof Error ? e.message : '', 'warning');
    }
  };

  const handleCheckHealth = async () => {
    setCheckingHealth(true);
    try {
      const res = await api.checkAccountsHealth();
      onReload();
      onNotify('Проверка завершена', `Проверено аккаунтов: ${res.accounts.length}`, 'success');
    } catch (e) {
      onNotify('Ошибка проверки', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setCheckingHealth(false);
    }
  };

  const p = overview?.pipeline;

  return (
    <div className="space-y-5">
      {/* Clean Minimal Hero Banner */}
      <section className="gk-hero rounded-3xl p-5 sm:p-7 text-white relative overflow-hidden">
        <div className="absolute -top-14 -right-12 w-56 h-56 rounded-full bg-white/15 blur-2xl pointer-events-none" />

        <div className="relative flex flex-col lg:flex-row lg:items-center lg:justify-between gap-5">
          <div className="space-y-2 max-w-2xl">
            <h1 className="font-display text-2xl sm:text-3xl font-extrabold tracking-tight leading-tight">
              AI-агент для TikTok, Instagram и YouTube
            </h1>
            <p className="text-xs sm:text-sm text-white/95 font-medium leading-relaxed">
              Реальный парсинг конкурентов и аутлайеров, создание HD-видео с нейронной озвучкой и караоке-субтитрами, автопубликация через живой Chrome и аналитика просмотров.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:flex lg:flex-col gap-2.5 shrink-0 lg:w-64">
            <button
              type="button"
              disabled={autopilotBusy}
              onClick={onRunAutopilot}
              className="gk-btn gk-btn-lg bg-white text-[#136B3D] hover:bg-[#F3FBF6] border border-white shadow-lg w-full"
            >
              <Sparkles className="w-4 h-4 text-[#22A861]" />
              <span>{autopilotBusy ? 'Выполняю...' : 'Запустить полный цикл'}</span>
            </button>
            <button
              type="button"
              onClick={() => onNavigate('browser')}
              className="gk-btn gk-btn-lg bg-white/20 hover:bg-white/30 border border-white/40 text-white w-full"
            >
              <Globe className="w-4 h-4" />
              <span>Браузер LIVE</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </section>

      {/* 4 Real-Data KPI Cards */}
      <section className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
        {[
          {
            title: '1. Конкуренты',
            value: `${p?.competitors_collected ?? 0} авторов`,
            sub: `${p?.outliers_detected ?? 0} аутлайеров · ${p?.competitor_posts ?? 0} видео`,
            icon: Radar,
            tab: 'competitors' as TabKey,
          },
          {
            title: '2. Видео-Студия',
            value: `${p?.videos_created ?? 0} видео`,
            sub: 'HD 9:16 · Озвучка · Субтитры',
            icon: Film,
            tab: 'studio' as TabKey,
          },
          {
            title: '3. Публикации',
            value: `${p?.publications_count ?? 0} постов`,
            sub: `Публично: ${p?.publications_verified ?? 0}`,
            icon: Send,
            tab: 'publish' as TabKey,
          },
          {
            title: '4. Охват',
            value: formatNum(overview?.metrics_totals.views ?? 0),
            sub: `+${overview?.metrics_totals.follower_delta ?? 0} подп.`,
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
                <span className="text-[11.5px] font-bold text-[#4B7A60]">{card.title}</span>
                <span className="w-9 h-9 rounded-2xl bg-[#E8F9EF] border border-[#C0EDD3] flex items-center justify-center text-[#1B9955] shrink-0">
                  <Icon className="w-4 h-4" />
                </span>
              </div>
              <div>
                <div className="font-display text-xl sm:text-2xl font-extrabold text-[#0F3B24] tabular-nums">
                  {loading ? '...' : card.value}
                </div>
                <div className="text-[11px] font-medium text-[#5A856D] mt-0.5">{card.sub}</div>
              </div>
            </button>
          );
        })}
      </section>

      {/* Connected Accounts (TikTok, Instagram, YouTube — 100% Real, Zero Placeholders) */}
      <section className="space-y-3.5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-base sm:text-lg font-extrabold text-[#0F3B24]">
              Ваши аккаунты ({overview?.accounts.length ?? 0})
            </h2>
            <p className="text-xs text-[#4B7A60]">
              Добавьте свои реальные аккаунты TikTok, Instagram и YouTube.
            </p>
          </div>
          <div className="grid grid-cols-1 sm:flex items-center gap-2 shrink-0">
            {(overview?.accounts.length ?? 0) > 0 && (
              <button
                type="button"
                disabled={checkingHealth}
                onClick={handleCheckHealth}
                className="gk-btn gk-btn-sm gk-btn-white"
              >
                <ShieldCheck className="w-3.5 h-3.5 text-[#22A861]" />
                <span>{checkingHealth ? 'Проверяю...' : 'Проверить ссылки'}</span>
              </button>
            )}
            <button
              type="button"
              onClick={() => setShowAddForm((v) => !v)}
              className="gk-btn gk-btn-sm gk-btn-primary"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Подключить аккаунт</span>
            </button>
          </div>
        </div>

        {showAddForm && (
          <form onSubmit={handleAddAccount} className="gk-card p-4 sm:p-5 space-y-3 border-[#8CE6B4]">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
              <select
                value={newPlatform}
                onChange={(e) => setNewPlatform(e.target.value as Platform)}
                className="gk-select"
              >
                <option value="tiktok">TikTok</option>
                <option value="instagram">Instagram</option>
                <option value="youtube">YouTube</option>
              </select>
              <input
                value={newHandle}
                onChange={(e) => setNewHandle(e.target.value)}
                placeholder="@ваш_аккаунт"
                required
                className="gk-input"
              />
              <input
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder="Название канала"
                className="gk-input"
              />
              <input
                value={newUrl}
                onChange={(e) => setNewUrl(e.target.value)}
                placeholder="Ссылка на профиль (опц.)"
                className="gk-input"
              />
            </div>
            <div className="flex flex-wrap justify-end gap-2">
              <button type="button" onClick={() => setShowAddForm(false)} className="gk-btn gk-btn-sm gk-btn-white">
                Отмена
              </button>
              <button type="submit" disabled={addingAcc} className="gk-btn gk-btn-sm gk-btn-primary">
                <Plus className="w-3.5 h-3.5" />
                <span>{addingAcc ? 'Сохраняю...' : 'Добавить аккаунт'}</span>
              </button>
            </div>
          </form>
        )}

        {(overview?.accounts || []).length === 0 ? (
          <div className="gk-card p-8 text-center space-y-3">
            <p className="text-sm font-bold text-[#0F3B24]">Аккаунты ещё не добавлены</p>
            <p className="text-xs text-[#4B7A60]">
              Нажмите «Подключить аккаунт», чтобы добавить свои профили TikTok, Instagram и YouTube.
            </p>
            <button type="button" onClick={() => setShowAddForm(true)} className="gk-btn gk-btn-primary">
              <Plus className="w-4 h-4" />
              <span>Добавить первый аккаунт</span>
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {(overview?.accounts || []).map((acc) => {
              const isEditing = editingId === acc.id;
              const isActive = Boolean(acc.is_active);
              return (
                <div key={acc.id} className={`gk-card p-5 flex flex-col justify-between gap-3.5 ${isActive ? 'border-[#8AE4B2]' : ''}`}>
                  <div className="space-y-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-1.5">
                        <span className="text-xs font-extrabold px-2.5 py-1 rounded-xl bg-[#E8F9EF] text-[#136B3D] border border-[#B8EED0]">
                          {platformLabel(acc.platform)}
                        </span>
                        {isActive && (
                          <span className="text-[10px] font-extrabold px-2 py-0.5 rounded-full bg-[#34C77B] text-white">
                            АКТИВНЫЙ
                          </span>
                        )}
                      </div>
                      <span className="inline-flex items-center gap-1 text-[11px] font-bold text-[#1B9955]">
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        {statusLabel(acc.health_status || acc.status)}
                      </span>
                    </div>

                    {isEditing ? (
                      <div className="space-y-2">
                        <input value={draftHandle} onChange={(e) => setDraftHandle(e.target.value)} className="gk-input" />
                        <input value={draftUrl} onChange={(e) => setDraftUrl(e.target.value)} className="gk-input" />
                        <textarea value={draftBio} onChange={(e) => setDraftBio(e.target.value)} rows={2} className="gk-textarea" />
                      </div>
                    ) : (
                      <>
                        <div>
                          <div className="font-display text-base font-extrabold text-[#0F3B24]">{acc.handle}</div>
                          <div className="text-xs font-semibold text-[#3A6A50]">{acc.display_name}</div>
                        </div>
                        {acc.restriction_note && (
                          <div className="rounded-xl bg-[#F4FBF6] border border-[#DCF2E4] px-3 py-2 text-[11px] text-[#3A6A50]">
                            {acc.restriction_note}
                          </div>
                        )}
                      </>
                    )}
                  </div>

                  <div className="pt-3 border-t border-[#E6F5EC] flex flex-wrap items-center justify-between gap-2">
                    <div className="text-xs font-extrabold text-[#0F3B24] tabular-nums">
                      {formatNum(acc.followers)} <span className="font-semibold text-[#5A856D]">подп.</span>
                    </div>
                    {isEditing ? (
                      <div className="flex items-center gap-1.5">
                        <button type="button" disabled={savingAcc} onClick={() => saveAccount(acc)} className="gk-btn gk-btn-sm gk-btn-primary">
                          <Save className="w-3.5 h-3.5" />
                          <span>Ок</span>
                        </button>
                        <button type="button" onClick={() => setEditingId(null)} className="gk-btn gk-btn-sm gk-btn-white px-2.5">
                          <X className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    ) : (
                      <div className="flex items-center gap-1.5">
                        {!isActive && (
                          <button type="button" onClick={() => handleActivate(acc)} className="gk-btn gk-btn-sm gk-btn-tint">
                            Выбрать
                          </button>
                        )}
                        <button type="button" onClick={() => startEdit(acc)} className="gk-btn gk-btn-sm gk-btn-white px-2.5">
                          <Edit3 className="w-3.5 h-3.5 text-[#22A861]" />
                        </button>
                        {acc.profile_url && (
                          <a href={acc.profile_url} target="_blank" rel="noreferrer" className="gk-btn gk-btn-sm gk-btn-white px-2.5">
                            <ExternalLink className="w-3.5 h-3.5 text-[#22A861]" />
                          </a>
                        )}
                        <button type="button" onClick={() => handleDelete(acc)} className="gk-btn gk-btn-sm gk-btn-white px-2.5">
                          <Trash2 className="w-3.5 h-3.5 text-[#5A856D]" />
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Activity Log */}
      {(overview?.logs || []).length > 0 && (
        <section className="gk-card p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-display text-base font-extrabold text-[#0F3B24]">Последние действия</h2>
            <button type="button" onClick={() => onNavigate('browser')} className="gk-btn gk-btn-sm gk-btn-tint">
              Логи и скриншоты
            </button>
          </div>
          <div className="space-y-2">
            {(overview?.logs || []).slice(0, 5).map((log) => (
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
      )}
    </div>
  );
};
