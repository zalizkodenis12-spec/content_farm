import React, { useState } from 'react';
import {
  ArrowRight,
  Award,
  CheckCircle2,
  Edit3,
  ExternalLink,
  FileSpreadsheet,
  Film,
  Globe,
  Plus,
  Presentation,
  Radar,
  Save,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react';
import { api } from '../api/client';
import type { AccountItem, AllPlatform, OverviewResponse, TabKey } from '../types/api';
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
  const [draftRestr, setDraftRestr] = useState('');
  const [savingAcc, setSavingAcc] = useState(false);

  const [showAddForm, setShowAddForm] = useState(false);
  const [newPlatform, setNewPlatform] = useState<AllPlatform>('tiktok');
  const [newHandle, setNewHandle] = useState('');
  const [newName, setNewName] = useState('');
  const [newUrl, setNewUrl] = useState('');
  const [newProfile, setNewProfile] = useState('default');
  const [addingAcc, setAddingAcc] = useState(false);
  const [checkingHealth, setCheckingHealth] = useState(false);

  const startEdit = (acc: AccountItem) => {
    setEditingId(acc.id);
    setDraftHandle(acc.handle);
    setDraftUrl(acc.profile_url);
    setDraftBio(acc.bio);
    setDraftRestr(acc.restriction_note || '');
  };

  const saveAccount = async (acc: AccountItem) => {
    setSavingAcc(true);
    try {
      await api.updateAccount(acc.id, {
        handle: draftHandle.trim(),
        profile_url: draftUrl.trim(),
        bio: draftBio.trim(),
        restriction_note: draftRestr.trim(),
        status: 'connected',
      });
      setEditingId(null);
      onReload();
      onNotify('Аккаунт сохранён', `${platformLabel(acc.platform)} обновлён (${draftHandle.trim()})`, 'success');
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
        chrome_profile: newProfile.trim() || 'default',
        is_active: true,
      });
      setNewHandle('');
      setNewName('');
      setNewUrl('');
      setShowAddForm(false);
      onReload();
      onNotify('Новый аккаунт подключён!', `${platformLabel(newPlatform)}: ${newHandle.trim()} выбран активным.`, 'success');
    } catch (err) {
      onNotify('Ошибка подключения', err instanceof Error ? err.message : '', 'warning');
    } finally {
      setAddingAcc(false);
    }
  };

  const handleActivate = async (acc: AccountItem) => {
    await api.activateAccount(acc.id);
    onReload();
    onNotify('Активный аккаунт переключён', `${platformLabel(acc.platform)} → ${acc.handle}`, 'success');
  };

  const handleDelete = async (acc: AccountItem) => {
    await api.deleteAccount(acc.id);
    onReload();
    onNotify('Аккаунт удалён', acc.handle, 'info');
  };

  const handleCheckHealth = async () => {
    setCheckingHealth(true);
    try {
      const res = await api.checkAccountsHealth();
      onReload();
      onNotify('Проверка аккаунтов завершена', `Проверено ${res.accounts.length} аккаунтов, дата зафиксирована в отчёте.`, 'success');
    } finally {
      setCheckingHealth(false);
    }
  };

  const p = overview?.pipeline;
  const chromeLive = Boolean(overview?.browser?.cdp_connected);

  return (
    <div className="space-y-5">
      {/* Hero Banner */}
      <section className="gk-hero rounded-3xl p-5 sm:p-7 text-white relative overflow-hidden">
        <div className="absolute -top-14 -right-12 w-56 h-56 rounded-full bg-white/15 blur-2xl pointer-events-none" />
        <div className="absolute -bottom-16 left-1/3 w-48 h-48 rounded-full bg-white/10 blur-2xl pointer-events-none" />

        <div className="relative flex flex-col lg:flex-row lg:items-center lg:justify-between gap-5">
          <div className="space-y-2.5 max-w-2xl">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 h-7 px-3 rounded-full bg-white/20 backdrop-blur-xs text-[11px] font-extrabold uppercase tracking-wide">
                <Sparkles className="w-3.5 h-3.5" />
                <span>MindSpace AI v3 · Постоянная память + Живой Chrome</span>
              </span>
              <span className="inline-flex items-center gap-1.5 h-7 px-3 rounded-full bg-white/20 text-[11px] font-bold">
                <Globe className="w-3.5 h-3.5" />
                <span>{chromeLive ? 'Chrome LIVE 9222 активен' : 'Playwright LIVE готов'}</span>
              </span>
            </div>
            <h1 className="font-display text-2xl sm:text-3xl font-extrabold tracking-tight leading-tight">
              AI-комбайн для любых аккаунтов, HD-видео с озвучкой и сдачи отчёта
            </h1>
            <p className="text-xs sm:text-sm text-white/95 font-medium leading-relaxed">
              Подключайте любые аккаунты (TikTok, Instagram, YouTube, WhatsApp, Facebook), скрейпите конкурентов в Chrome, создавайте HD-ролики с синхронной нейронной озвучкой и караоке-субтитрами, и в 1 клик выгружайте единый Excel для Google Диска + Презентацию.
            </p>
            <div className="flex flex-wrap items-center gap-2 pt-1">
              <a
                href="/api/export/report.xlsx"
                download="MindSpace_AI_GoogleDrive_Report.xlsx"
                className="gk-btn gk-btn-sm bg-white/20 hover:bg-white/30 border border-white/40 text-white"
              >
                <FileSpreadsheet className="w-3.5 h-3.5" />
                <span>Excel для Google Диска (.xlsx)</span>
              </a>
              <a
                href="/api/export/presentation.html"
                target="_blank"
                rel="noreferrer"
                className="gk-btn gk-btn-sm bg-white/20 hover:bg-white/30 border border-white/40 text-white"
              >
                <Presentation className="w-3.5 h-3.5" />
                <span>Открыть презентацию (PDF)</span>
              </a>
            </div>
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

      {/* 4 Pipeline KPI Cards */}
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
            title: '2. Видео-Студия (TTS + HD)',
            value: `${p?.videos_created ?? 0} видео`,
            sub: 'Синхронный голос · Караоке · Клипы',
            icon: Film,
            tab: 'studio' as TabKey,
          },
          {
            title: '3. Публикатор (3×3 = 9)',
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
            <span>Отчёты и сравнение</span>
            <ArrowRight className="w-3.5 h-3.5 text-[#22A861]" />
          </button>
        </section>
      )}

      {/* Unlimited Multi-Account Manager + Account Health Audit */}
      <section className="space-y-3.5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-base sm:text-lg font-extrabold text-[#0F3B24]">
              Подключённые аккаунты ({overview?.accounts.length ?? 0}) и проверка ограничений
            </h2>
            <p className="text-xs text-[#4B7A60]">
              Подключайте любые аккаунты TikTok, Instagram, YouTube, WhatsApp и Facebook, переключайте активный профиль и фиксируйте статус здоровья для сдачи задания.
            </p>
          </div>
          <div className="grid grid-cols-1 sm:flex items-center gap-2 shrink-0">
            <button
              type="button"
              disabled={checkingHealth}
              onClick={handleCheckHealth}
              className="gk-btn gk-btn-sm gk-btn-white"
            >
              <ShieldCheck className="w-3.5 h-3.5 text-[#22A861]" />
              <span>{checkingHealth ? 'Проверяю...' : 'Проверить здоровье'}</span>
            </button>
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

        {/* Add ANY Account Form */}
        {showAddForm && (
          <form onSubmit={handleAddAccount} className="gk-card p-4 sm:p-5 space-y-3 border-[#8CE6B4]">
            <div className="text-xs font-extrabold uppercase tracking-wider text-[#136B3D]">
              Подключение нового аккаунта (любая площадка и профиль)
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5">
              <select
                value={newPlatform}
                onChange={(e) => setNewPlatform(e.target.value as AllPlatform)}
                className="gk-select"
              >
                <option value="tiktok">TikTok</option>
                <option value="instagram">Instagram</option>
                <option value="youtube">YouTube</option>
                <option value="whatsapp">WhatsApp</option>
                <option value="facebook">Facebook</option>
              </select>
              <input
                value={newHandle}
                onChange={(e) => setNewHandle(e.target.value)}
                placeholder="@handle или номер"
                required
                className="gk-input"
              />
              <input
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder="Название аккаунта"
                className="gk-input"
              />
              <input
                value={newUrl}
                onChange={(e) => setNewUrl(e.target.value)}
                placeholder="Ссылка (опционально)"
                className="gk-input"
              />
              <input
                value={newProfile}
                onChange={(e) => setNewProfile(e.target.value)}
                placeholder="Профиль Chrome (default)"
                className="gk-input"
              />
            </div>
            <div className="flex flex-wrap justify-end gap-2">
              <button type="button" onClick={() => setShowAddForm(false)} className="gk-btn gk-btn-sm gk-btn-white">
                Отмена
              </button>
              <button type="submit" disabled={addingAcc} className="gk-btn gk-btn-sm gk-btn-primary">
                <Plus className="w-3.5 h-3.5" />
                <span>{addingAcc ? 'Сохраняю...' : 'Подключить и сделать активным'}</span>
              </button>
            </div>
          </form>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {(overview?.accounts || []).map((acc) => {
            const isEditing = editingId === acc.id;
            const isActive = Boolean(acc.is_active);
            return (
              <div
                key={acc.id}
                className={`gk-card p-5 flex flex-col justify-between gap-3.5 ${
                  isActive ? 'border-[#8AE4B2]' : ''
                }`}
              >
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
                      <input value={draftHandle} onChange={(e) => setDraftHandle(e.target.value)} placeholder="@handle" className="gk-input" />
                      <input value={draftUrl} onChange={(e) => setDraftUrl(e.target.value)} placeholder="https://..." className="gk-input" />
                      <input value={draftRestr} onChange={(e) => setDraftRestr(e.target.value)} placeholder="Заметка проверки ограничений" className="gk-input" />
                      <textarea value={draftBio} onChange={(e) => setDraftBio(e.target.value)} rows={2} className="gk-textarea" />
                    </div>
                  ) : (
                    <>
                      <div>
                        <div className="font-display text-base font-extrabold text-[#0F3B24]">{acc.handle}</div>
                        <div className="text-xs font-semibold text-[#3A6A50]">{acc.display_name}</div>
                      </div>
                      <div className="rounded-xl bg-[#F4FBF6] border border-[#DCF2E4] px-3 py-2 text-[11px] text-[#3A6A50]">
                        <div className="font-semibold text-[#0F3B24]">{acc.restriction_note || 'Ограничений не выявлено'}</div>
                        <div className="text-[10px] text-[#66917A] mt-0.5 tabular-nums">
                          Проверка: {formatDateShort(acc.last_checked_at || acc.updated_at)} · Chrome: {acc.chrome_profile || 'default'}
                        </div>
                      </div>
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
                      <button type="button" onClick={() => startEdit(acc)} className="gk-btn gk-btn-sm gk-btn-white">
                        <Edit3 className="w-3.5 h-3.5 text-[#22A861]" />
                      </button>
                      {acc.profile_url && (
                        <a href={acc.profile_url} target="_blank" rel="noreferrer" className="gk-btn gk-btn-sm gk-btn-white px-2.5">
                          <ExternalLink className="w-3.5 h-3.5 text-[#22A861]" />
                        </a>
                      )}
                      <button type="button" onClick={() => handleDelete(acc)} className="gk-btn gk-btn-sm gk-btn-white px-2.5" title="Удалить">
                        <Trash2 className="w-3.5 h-3.5 text-[#5A856D]" />
                      </button>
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
            Журнал действий и памяти агента
          </h2>
          <button type="button" onClick={() => onNavigate('browser')} className="gk-btn gk-btn-sm gk-btn-tint">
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
