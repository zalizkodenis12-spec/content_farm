import React, { useCallback, useEffect, useState } from 'react';
import {
  CheckCircle2,
  Edit3,
  ExternalLink,
  Loader2,
  Save,
  Send,
  ShieldCheck,
  X,
} from 'lucide-react';
import { api } from '../api/client';
import type { PublicationItem } from '../types/api';
import { formatDateShort, formatNum, platformLabel, statusLabel } from '../utils/format';

interface PublishPageProps {
  onReloadOverview: () => void;
  onGoMetrics: () => void;
  onNotify: (title: string, message?: string, variant?: 'info' | 'success' | 'warning') => void;
}

export const PublishPage: React.FC<PublishPageProps> = ({
  onReloadOverview,
  onGoMetrics,
  onNotify,
}) => {
  const [pubs, setPubs] = useState<PublicationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [publishing, setPublishing] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [mode, setMode] = useState<'auto' | 'sandbox' | 'live' | 'webhook'>('auto');

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editUrl, setEditUrl] = useState('');
  const [editVis, setEditVis] = useState('public');
  const [editRestr, setEditRestr] = useState('');

  const loadPubs = useCallback(async () => {
    setLoading(true);
    try {
      const list = await api.getPublications();
      setPubs(list);
    } catch (e) {
      onNotify('Ошибка загрузки публикаций', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setLoading(false);
    }
  }, [onNotify]);

  useEffect(() => {
    loadPubs();
  }, [loadPubs]);

  const handlePublishAll = async () => {
    setPublishing(true);
    try {
      const res = await api.publishAll(mode);
      setPubs(res.publications);
      onReloadOverview();
      onNotify(
        `Опубликовано ${res.count} постов`,
        '3 оригинальных видео адаптированы и распределены по TikTok, Instagram и YouTube.',
        'success',
      );
    } catch (e) {
      onNotify('Ошибка публикации', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setPublishing(false);
    }
  };

  const handleVerify = async () => {
    setVerifying(true);
    try {
      const res = await api.verifyPublications(false);
      setPubs(res.publications);
      onReloadOverview();
      onNotify(
        'Видимость проверена',
        `Проверено ${res.verified_count} публикаций, публичные ссылки и ограничения зафиксированы.`,
        'success',
      );
    } catch (e) {
      onNotify('Ошибка проверки', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setVerifying(false);
    }
  };

  const startEdit = (p: PublicationItem) => {
    setEditingId(p.id);
    setEditUrl(p.public_url);
    setEditVis(p.visibility);
    setEditRestr(p.restrictions);
  };

  const saveEdit = async (pubId: string) => {
    try {
      const updated = await api.updatePublication(pubId, {
        public_url: editUrl.trim(),
        visibility: editVis,
        restrictions: editRestr.trim(),
        status: editUrl.trim().startsWith('http') ? 'published' : undefined,
      });
      setPubs((prev) => prev.map((p) => (p.id === pubId ? updated : p)));
      setEditingId(null);
      onReloadOverview();
      onNotify('Публикация обновлена', 'Публичная ссылка и статус ограничений сохранены.', 'success');
    } catch (e) {
      onNotify('Ошибка сохранения', e instanceof Error ? e.message : '', 'warning');
    }
  };

  return (
    <div className="space-y-5">
      {/* Control Card */}
      <section className="mint-card rounded-3xl p-4 sm:p-5 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-1.5 text-[11px] font-extrabold text-[#1C9956] uppercase tracking-wider">
              <Send className="w-3.5 h-3.5" />
              <span>Мультиплатформенная публикация · 3 видео × 3 площадки = 9 постов</span>
            </div>
            <h1 className="font-display text-lg sm:text-xl font-extrabold text-[#103A24] mt-0.5">
              Автопубликация, контроль видимости и публичные ссылки
            </h1>
            <p className="text-xs text-[#4B7A60]">
              Поддержка официальных TikTok Content Posting API v2, Instagram Graph API, YouTube Data API v3, Make/n8n Webhook и безопасного Sandbox-режима.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <select
              value={mode}
              onChange={(e) => setMode(e.target.value as 'auto' | 'sandbox' | 'live' | 'webhook')}
              className="h-10 px-3 py-0 rounded-xl bg-[#F4FBF6] border border-[#C6EED7] text-xs font-bold text-[#103A24] cursor-pointer focus:outline-none focus:border-[#34C77B]"
            >
              <option value="auto">Режим: Авто</option>
              <option value="sandbox">Режим: Sandbox</option>
              <option value="live">Режим: Офиц. API</option>
              <option value="webhook">Режим: Webhook (Make/n8n)</option>
            </select>

            <button
              type="button"
              disabled={publishing}
              onClick={handlePublishAll}
              className="h-10 px-4 rounded-xl mint-btn-primary text-xs font-extrabold flex items-center gap-1.5 cursor-pointer"
            >
              {publishing ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
              <span>{publishing ? 'Публикация...' : 'Опубликовать 9 постов'}</span>
            </button>

            <button
              type="button"
              disabled={verifying || pubs.length === 0}
              onClick={handleVerify}
              className="h-10 px-4 rounded-xl mint-btn-soft text-xs font-extrabold flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              {verifying ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin text-[#27AE67]" />
              ) : (
                <ShieldCheck className="w-4 h-4 text-[#27AE67]" />
              )}
              <span>Проверить видимость</span>
            </button>
          </div>
        </div>

        {/* Status Summary Strip */}
        <div className="grid grid-cols-3 gap-2.5">
          {[
            { label: 'Всего публикаций', value: `${pubs.length} / 9` },
            {
              label: 'Публично видимы',
              value: `${pubs.filter((p) => p.visibility === 'public').length} / 9`,
            },
            {
              label: 'Соблюдение правил',
              value: `${pubs.filter((p) => p.compliance_ok).length} / ${pubs.length || 9}`,
            },
          ].map((s) => (
            <div key={s.label} className="rounded-2xl bg-[#F4FBF6] border border-[#D8F0E1] px-3.5 py-2.5">
              <div className="text-[10.5px] font-bold text-[#5A856D]">{s.label}</div>
              <div className="font-display text-base font-extrabold text-[#103A24] tabular-nums mt-0.5">
                {s.value}
              </div>
            </div>
          ))}
        </div>
      </section>

      {loading ? (
        <div className="mint-card rounded-3xl p-10 flex items-center justify-center gap-2 text-sm font-bold text-[#3E6B52]">
          <Loader2 className="w-4 h-4 animate-spin text-[#34C77B]" />
          <span>Загружаем реестр публикаций...</span>
        </div>
      ) : pubs.length === 0 ? (
        <div className="mint-card rounded-3xl p-10 text-center space-y-3">
          <h2 className="font-display text-base font-extrabold text-[#103A24]">
            Публикации ещё не запущены
          </h2>
          <p className="text-xs text-[#4B7A60] max-w-md mx-auto">
            Нажмите «Опубликовать 9 постов» — агент автоматически создаст 3 видео (если их ещё нет) и выполнит 9 адаптированных публикаций по TikTok, Instagram Reels и YouTube Shorts.
          </p>
          <button
            type="button"
            disabled={publishing}
            onClick={handlePublishAll}
            className="h-10 px-5 rounded-2xl mint-btn-primary text-xs font-extrabold inline-flex items-center gap-2 cursor-pointer"
          >
            <Send className="w-4 h-4" />
            <span>Запустить 9 публикаций</span>
          </button>
        </div>
      ) : (
        <section className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3.5">
          {pubs.map((pub) => {
            const isEditing = editingId === pub.id;
            return (
              <div
                key={pub.id}
                className="mint-card rounded-3xl p-4 flex flex-col justify-between gap-3"
              >
                <div className="space-y-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5">
                      <span className="h-6 px-2 rounded-lg bg-[#39C87B] text-white text-[10.5px] font-extrabold flex items-center">
                        #{pub.video_slot}
                      </span>
                      <span className="text-[11px] font-extrabold px-2 py-0.5 rounded-lg bg-[#E9F9EF] text-[#157343] border border-[#BCEAD0]">
                        {platformLabel(pub.platform)}
                      </span>
                    </div>
                    <span className="inline-flex items-center gap-1 text-[10.5px] font-extrabold text-[#1C9956]">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      {statusLabel(pub.visibility)}
                    </span>
                  </div>

                  <div>
                    <h3 className="font-display text-sm font-extrabold text-[#103A24] leading-snug">
                      {pub.adapted_title}
                    </h3>
                    <p className="text-[11px] font-semibold text-[#4B7A60] mt-0.5">
                      {pub.account_handle} · {statusLabel(pub.status)}
                    </p>
                  </div>

                  {isEditing ? (
                    <div className="space-y-2 pt-1">
                      <input
                        value={editUrl}
                        onChange={(e) => setEditUrl(e.target.value)}
                        placeholder="Публичная ссылка (https://...)"
                        className="w-full h-8 px-2.5 rounded-xl bg-[#F4FBF6] border border-[#BCEAD0] text-[11px] font-medium text-[#103A24]"
                      />
                      <select
                        value={editVis}
                        onChange={(e) => setEditVis(e.target.value)}
                        className="w-full h-8 px-2.5 rounded-xl bg-[#F4FBF6] border border-[#BCEAD0] text-[11px] font-bold text-[#103A24]"
                      >
                        <option value="public">Публично</option>
                        <option value="limited">Ограничено</option>
                        <option value="unlisted">По ссылке</option>
                        <option value="pending">На проверке</option>
                      </select>
                      <input
                        value={editRestr}
                        onChange={(e) => setEditRestr(e.target.value)}
                        placeholder="Ограничения / заметка проверки"
                        className="w-full h-8 px-2.5 rounded-xl bg-[#F4FBF6] border border-[#BCEAD0] text-[11px] text-[#103A24]"
                      />
                    </div>
                  ) : (
                    <div className="rounded-2xl bg-[#F4FBF6] border border-[#E0F3E7] p-2.5 space-y-1 text-[11px]">
                      <div className="truncate font-semibold text-[#157343]">
                        {pub.public_url || 'Ссылка не указана'}
                      </div>
                      <div className="text-[#4B7A60] leading-snug">
                        {pub.restrictions || 'Ограничений не выявлено · аудио 432 Гц'}
                      </div>
                      <div className="text-[10px] text-[#6C947E] tabular-nums">
                        Проверено: {formatDateShort(pub.verified_at || pub.published_at)}
                      </div>
                    </div>
                  )}
                </div>

                <div className="pt-2.5 border-t border-[#E6F5EC] flex items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={onGoMetrics}
                    className="text-[11px] font-extrabold text-[#103A24] hover:text-[#1C9956] tabular-nums cursor-pointer"
                  >
                    {formatNum(pub.views)} просм. · +{pub.follower_delta} подп.
                  </button>

                  {isEditing ? (
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => saveEdit(pub.id)}
                        className="h-7 px-2.5 rounded-lg mint-btn-primary text-[10.5px] font-extrabold inline-flex items-center gap-1 cursor-pointer"
                      >
                        <Save className="w-3 h-3" />
                        <span>Ок</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setEditingId(null)}
                        className="h-7 w-7 rounded-lg mint-btn-soft flex items-center justify-center cursor-pointer"
                      >
                        <X className="w-3 h-3" />
                      </button>
                    </div>
                  ) : (
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => startEdit(pub)}
                        className="h-7 px-2.5 rounded-lg mint-btn-soft text-[10.5px] font-bold inline-flex items-center gap-1 cursor-pointer"
                      >
                        <Edit3 className="w-3 h-3" />
                        <span>Ссылка</span>
                      </button>
                      {pub.public_url && (
                        <a
                          href={pub.public_url}
                          target="_blank"
                          rel="noreferrer"
                          className="h-7 w-7 rounded-lg mint-btn-soft flex items-center justify-center"
                        >
                          <ExternalLink className="w-3 h-3" />
                        </a>
                      )}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </section>
      )}
    </div>
  );
};
