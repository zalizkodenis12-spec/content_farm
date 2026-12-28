import React, { useCallback, useEffect, useState } from 'react';
import {
  Camera,
  CheckCircle2,
  Edit3,
  ExternalLink,
  Globe,
  Loader2,
  Save,
  Send,
  ShieldCheck,
  X,
} from 'lucide-react';
import { api } from '../api/client';
import { usePersistedState } from '../hooks/usePersistedState';
import type { Platform, PublicationItem, VideoItem } from '../types/api';
import { formatDateShort, formatNum, platformLabel, statusLabel } from '../utils/format';

interface PublishPageProps {
  onReloadOverview: () => void;
  onGoMetrics: () => void;
  onGoBrowser: () => void;
  onNotify: (title: string, message?: string, variant?: 'info' | 'success' | 'warning') => void;
}

export const PublishPage: React.FC<PublishPageProps> = ({
  onReloadOverview,
  onGoMetrics,
  onGoBrowser,
  onNotify,
}) => {
  const [pubs, setPubs] = useState<PublicationItem[]>([]);
  const [videos, setVideos] = useState<VideoItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [publishing, setPublishing] = useState(false);
  const [verifying, setVerifying] = useState(false);

  const [mode, setMode] = usePersistedState<'auto' | 'playwright_live' | 'sandbox' | 'webhook'>('pub_mode', 'auto');
  const [selectedPlatforms, setSelectedPlatforms] = usePersistedState<Platform[]>('pub_platforms', ['tiktok', 'instagram', 'youtube']);
  const [selectedVideoId, setSelectedVideoId] = usePersistedState<string>('pub_video_id', 'all');
  const [stopBeforePublish, setStopBeforePublish] = usePersistedState('pub_stop_before', true);
  const [allowComments, setAllowComments] = usePersistedState('pub_allow_comments', true);
  const [allowDuet, setAllowDuet] = usePersistedState('pub_allow_duet', true);
  const [allowStitch, setAllowStitch] = usePersistedState('pub_allow_stitch', true);
  const [tiktokBoostTag, setTiktokBoostTag] = usePersistedState('pub_tt_boost', '#CreatorSearchInsights');

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editUrl, setEditUrl] = useState('');
  const [editVis, setEditVis] = useState('public');
  const [editRestr, setEditRestr] = useState('');
  const [previewShot, setPreviewShot] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [pList, vList] = await Promise.all([api.getPublications(), api.getVideos()]);
      setPubs(pList);
      setVideos(vList);
    } catch (e) {
      onNotify('Ошибка загрузки публикаций', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setLoading(false);
    }
  }, [onNotify]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const togglePlat = (pl: Platform) => {
    setSelectedPlatforms((prev) =>
      prev.includes(pl) ? (prev.length > 1 ? prev.filter((x) => x !== pl) : prev) : [...prev, pl],
    );
  };

  const handlePublish = async () => {
    setPublishing(true);
    if (mode === 'playwright_live') {
      onNotify(
        'Playwright LIVE публикация запущена!',
        'Смотрите ваш Chrome: агент загружает MP4, вписывает название, 4 хештега + #CreatorSearchInsights и буст-галочки.',
        'info',
      );
    }
    try {
      const res = await api.publishVideos({
        video_ids: selectedVideoId === 'all' ? [] : [selectedVideoId],
        platforms: selectedPlatforms,
        mode,
        stop_before_publish: stopBeforePublish,
        allow_comments: allowComments,
        allow_duet: allowDuet,
        allow_stitch: allowStitch,
        tiktok_boost_tag: tiktokBoostTag.trim() || '#CreatorSearchInsights',
      });
      await loadAll();
      onReloadOverview();
      onNotify(
        `Обработано ${res.count} публикаций`,
        mode === 'playwright_live'
          ? 'Скриншоты и статусы сохранены в карточках и логах.'
          : 'Публикации созданы с буст-настройками и готовы к проверке.',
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
      const res = await api.verifyPublications(true);
      setPubs(res.publications);
      onReloadOverview();
      onNotify('Видимость проверена', `Проверено ${res.verified_count} публикаций с реальными ссылками.`, 'success');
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
      onNotify('Публикация обновлена', 'Ссылка и ограничения сохранены.', 'success');
    } catch (e) {
      onNotify('Ошибка сохранения', e instanceof Error ? e.message : '', 'warning');
    }
  };

  return (
    <div className="space-y-5">
      {/* Control Panel */}
      <section className="gk-card p-5 sm:p-6 space-y-5">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-wider text-[#17874C]">
              <Send className="w-3.5 h-3.5" />
              <span>Публикатор · Playwright LIVE Chrome / Sandbox / Webhook</span>
            </div>
            <h1 className="font-display text-lg sm:text-2xl font-extrabold text-[#0F3B24] mt-0.5">
              Автозаливка на TikTok, Instagram и YouTube с бустом
            </h1>
            <p className="text-xs text-[#4B7A60]">
              Выберите любое видео (или все 3 сразу → 9 постов), площадки, режим «Playwright LIVE в Chrome» и параметры буста (#CreatorSearchInsights, комментарии, дуэт/сшивание).
            </p>
          </div>
          <button
            type="button"
            onClick={onGoBrowser}
            className="gk-btn gk-btn-tint w-full lg:w-auto shrink-0"
          >
            <Globe className="w-4 h-4" />
            <span>Открыть Браузер LIVE</span>
          </button>
        </div>

        {/* Perfectly Uniform Selector Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
          <label className="block space-y-1.5">
            <span className="text-xs font-extrabold text-[#2A5D41]">Какие видео публиковать</span>
            <select
              value={selectedVideoId}
              onChange={(e) => setSelectedVideoId(e.target.value)}
              className="gk-select"
            >
              <option value="all">Все 3 основных видео (×3 = 9 постов)</option>
              {videos.map((v) => (
                <option key={v.id} value={v.id}>
                  #{v.slot_number} {v.title}
                </option>
              ))}
            </select>
          </label>

          <label className="block space-y-1.5">
            <span className="text-xs font-extrabold text-[#2A5D41]">Способ публикации</span>
            <select
              value={mode}
              onChange={(e) => setMode(e.target.value as 'auto' | 'playwright_live' | 'sandbox' | 'webhook')}
              className="gk-select"
            >
              <option value="auto">Авто (Chrome LIVE если подключён, иначе черновик)</option>
              <option value="playwright_live">Залить LIVE через Chrome (порт 9222 / Мост)</option>
              <option value="sandbox">Подготовить черновики (без заливки)</option>
              <option value="webhook">Make / n8n Webhook</option>
            </select>
          </label>

          <label className="block space-y-1.5">
            <span className="text-xs font-extrabold text-[#2A5D41]">Буст-хештег TikTok</span>
            <input
              value={tiktokBoostTag}
              onChange={(e) => setTiktokBoostTag(e.target.value)}
              className="gk-input"
            />
          </label>

          <div className="space-y-1.5">
            <span className="text-xs font-extrabold text-[#2A5D41] block">Целевые площадки</span>
            <div className="grid grid-cols-3 gap-1.5">
              {(['tiktok', 'instagram', 'youtube'] as Platform[]).map((pl) => {
                const on = selectedPlatforms.includes(pl);
                return (
                  <button
                    key={pl}
                    type="button"
                    onClick={() => togglePlat(pl)}
                    className={`gk-btn px-1 text-xs w-full ${on ? 'gk-btn-tint border-[#6CE09F]' : 'gk-btn-white'}`}
                  >
                    {pl === 'tiktok' ? 'TikTok' : pl === 'instagram' ? 'IG' : 'YT'}
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* Boost Checkboxes + Aligned Action Row */}
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 pt-2 border-t border-[#E6F5EC]">
          <div className="flex flex-wrap items-center gap-4">
            {[
              { label: 'Стоп перед финальной кнопкой Post', val: stopBeforePublish, set: setStopBeforePublish },
              { label: 'Комментарии ВКЛ', val: allowComments, set: setAllowComments },
              { label: 'Дуэты ВКЛ', val: allowDuet, set: setAllowDuet },
              { label: 'Сшивание ВКЛ', val: allowStitch, set: setAllowStitch },
            ].map((item) => (
              <label key={item.label} className="inline-flex items-center gap-2 text-xs font-bold text-[#0F3B24] cursor-pointer">
                <input
                  type="checkbox"
                  checked={item.val}
                  onChange={(e) => item.set(e.target.checked)}
                  className="accent-[#32C374] w-4 h-4"
                />
                <span>{item.label}</span>
              </label>
            ))}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 shrink-0">
            <button
              type="button"
              disabled={publishing}
              onClick={handlePublish}
              className="gk-btn gk-btn-primary w-full"
            >
              {publishing ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
              <span>{publishing ? 'Выполняю...' : 'Запустить публикацию'}</span>
            </button>

            <button
              type="button"
              disabled={verifying || pubs.length === 0}
              onClick={handleVerify}
              className="gk-btn gk-btn-white w-full"
            >
              {verifying ? <Loader2 className="w-4 h-4 animate-spin" /> : <ShieldCheck className="w-4 h-4 text-[#22A861]" />}
              <span>Проверить видимость</span>
            </button>
          </div>
        </div>
      </section>

      {/* Publications Grid */}
      {loading ? (
        <div className="gk-card p-10 flex items-center justify-center gap-2 text-sm font-bold text-[#3A6A50]">
          <Loader2 className="w-4 h-4 animate-spin text-[#32C374]" />
          <span>Загружаем реестр публикаций...</span>
        </div>
      ) : pubs.length === 0 ? (
        <div className="gk-card p-10 text-center space-y-3">
          <h2 className="font-display text-base font-extrabold text-[#0F3B24]">Публикаций пока нет</h2>
          <p className="text-xs text-[#4B7A60]">Нажмите «Запустить публикацию» выше — агент выложит ролики на выбранные площадки.</p>
        </div>
      ) : (
        <section className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {pubs.map((pub) => {
            const isEditing = editingId === pub.id;
            return (
              <div key={pub.id} className="gk-card p-4 sm:p-5 flex flex-col justify-between gap-3.5">
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5">
                      <span className="h-6 px-2 rounded-lg bg-[#34C77B] text-white text-[11px] font-extrabold inline-flex items-center">
                        #{pub.video_slot}
                      </span>
                      <span className="text-xs font-extrabold px-2.5 py-0.5 rounded-lg bg-[#E8F9EF] text-[#136B3D] border border-[#B8EED0]">
                        {platformLabel(pub.platform)}
                      </span>
                    </div>
                    <span className="inline-flex items-center gap-1 text-[11px] font-extrabold text-[#17874C]">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      {statusLabel(pub.visibility)}
                    </span>
                  </div>

                  <div>
                    <h3 className="font-display text-sm font-extrabold text-[#0F3B24] leading-snug">
                      {pub.adapted_title}
                    </h3>
                    <p className="text-xs font-semibold text-[#4B7A60] mt-0.5">
                      {pub.account_handle} · {statusLabel(pub.status)}
                    </p>
                  </div>

                  {pub.hashtags && pub.hashtags.length > 0 && (
                    <div className="flex flex-wrap gap-1">
                      {pub.hashtags.map((tag) => (
                        <span
                          key={tag}
                          className="text-[10.5px] font-bold px-2 py-0.5 rounded-full bg-[#F3FBF6] border border-[#D4EFE0] text-[#17874C]"
                        >
                          {tag}
                        </span>
                      ))}
                    </div>
                  )}

                  {isEditing ? (
                    <div className="space-y-2">
                      <input
                        value={editUrl}
                        onChange={(e) => setEditUrl(e.target.value)}
                        placeholder="https://..."
                        className="gk-input h-9 text-xs"
                      />
                      <select
                        value={editVis}
                        onChange={(e) => setEditVis(e.target.value)}
                        className="gk-select h-9 text-xs"
                      >
                        <option value="public">Публично</option>
                        <option value="limited">Ограничено</option>
                        <option value="unlisted">По ссылке</option>
                        <option value="pending">Проверка</option>
                      </select>
                      <input
                        value={editRestr}
                        onChange={(e) => setEditRestr(e.target.value)}
                        placeholder="Заметка / ограничения"
                        className="gk-input h-9 text-xs"
                      />
                    </div>
                  ) : (
                    <div className="rounded-2xl bg-[#F4FBF6] border border-[#DCF2E4] p-3 space-y-1 text-[11.5px]">
                      <div className="truncate font-bold text-[#136B3D]">{pub.public_url || '—'}</div>
                      <div className="text-[#4B7A60] leading-snug">
                        {pub.restrictions || 'Ограничений нет · правила площадок соблюдены.'}
                      </div>
                      <div className="text-[10.5px] text-[#66917A] tabular-nums">
                        Обновлено: {formatDateShort(pub.verified_at || pub.published_at)}
                      </div>
                    </div>
                  )}
                </div>

                <div className="pt-3 border-t border-[#E6F5EC] flex items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={onGoMetrics}
                    className="text-xs font-extrabold text-[#0F3B24] hover:text-[#17874C] tabular-nums cursor-pointer"
                  >
                    {formatNum(pub.views)} просм. · +{pub.follower_delta} подп.
                  </button>

                  {isEditing ? (
                    <div className="flex items-center gap-1.5">
                      <button type="button" onClick={() => saveEdit(pub.id)} className="gk-btn gk-btn-sm gk-btn-primary">
                        <Save className="w-3.5 h-3.5" />
                        <span>Ок</span>
                      </button>
                      <button type="button" onClick={() => setEditingId(null)} className="gk-btn gk-btn-sm gk-btn-white px-2.5">
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ) : (
                    <div className="flex items-center gap-1.5">
                      {pub.screenshot_url && (
                        <button
                          type="button"
                          onClick={() => setPreviewShot(pub.screenshot_url || null)}
                          className="gk-btn gk-btn-sm gk-btn-tint px-2.5"
                          title="Скриншот из Chrome"
                        >
                          <Camera className="w-3.5 h-3.5" />
                        </button>
                      )}
                      <button type="button" onClick={() => startEdit(pub)} className="gk-btn gk-btn-sm gk-btn-white">
                        <Edit3 className="w-3.5 h-3.5 text-[#22A861]" />
                        <span>Ссылка</span>
                      </button>
                      {pub.public_url && (
                        <a
                          href={pub.public_url}
                          target="_blank"
                          rel="noreferrer"
                          className="gk-btn gk-btn-sm gk-btn-white px-2.5"
                        >
                          <ExternalLink className="w-3.5 h-3.5 text-[#22A861]" />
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

      {/* Screenshot Lightbox */}
      {previewShot && (
        <div
          className="fixed inset-0 z-50 bg-[#0F3B24]/45 backdrop-blur-xs flex items-center justify-center p-4"
          onClick={() => setPreviewShot(null)}
        >
          <div className="gk-card max-w-3xl w-full p-4 space-y-3" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between">
              <span className="font-display font-extrabold text-sm text-[#0F3B24]">Скриншот Playwright LIVE</span>
              <button type="button" onClick={() => setPreviewShot(null)} className="gk-btn gk-btn-sm gk-btn-white px-2.5">
                <X className="w-4 h-4" />
              </button>
            </div>
            <img src={previewShot} alt="Playwright Proof" className="w-full rounded-2xl border border-[#D4EFE0]" />
          </div>
        </div>
      )}
    </div>
  );
};
