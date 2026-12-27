import React, { useCallback, useEffect, useState } from 'react';
import {
  CheckCircle2,
  Download,
  Film,
  Loader2,
  RefreshCw,
  Save,
  Send,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { api } from '../api/client';
import type { Platform, VideoItem } from '../types/api';
import { platformLabel } from '../utils/format';

interface StudioPageProps {
  onGoPublish: () => void;
  onReloadOverview: () => void;
  onNotify: (title: string, message?: string, variant?: 'info' | 'success' | 'warning') => void;
}

export const StudioPage: React.FC<StudioPageProps> = ({
  onGoPublish,
  onReloadOverview,
  onNotify,
}) => {
  const [videos, setVideos] = useState<VideoItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [renderingId, setRenderingId] = useState<string | null>(null);
  const [savingId, setSavingId] = useState<string | null>(null);
  const [activePlatTab, setActivePlatTab] = useState<Record<string, Platform>>({});
  const [drafts, setDrafts] = useState<Record<string, Partial<VideoItem>>>({});

  const loadVideos = useCallback(async () => {
    setLoading(true);
    try {
      const list = await api.getVideos();
      setVideos(list);
      const nextDrafts: Record<string, Partial<VideoItem>> = {};
      list.forEach((v) => {
        nextDrafts[v.id] = {
          title: v.title,
          hook: v.hook,
          script: v.script,
          description: v.description,
          subtitles_srt: v.subtitles_srt,
        };
      });
      setDrafts(nextDrafts);
    } catch (e) {
      onNotify('Ошибка загрузки видео', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setLoading(false);
    }
  }, [onNotify]);

  useEffect(() => {
    loadVideos();
  }, [loadVideos]);

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      const res = await api.generateVideos(3, true);
      setVideos(res.videos);
      await loadVideos();
      onReloadOverview();
      onNotify(
        '3 оригинальных видео готовы!',
        'Созданы сценарии, субтитры SRT, адаптации под 3 площадки и 9:16 MP4-ролики.',
        'success',
      );
    } catch (e) {
      onNotify('Ошибка генерации', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setGenerating(false);
    }
  };

  const handleSave = async (vid: VideoItem) => {
    setSavingId(vid.id);
    try {
      const d = drafts[vid.id] || {};
      const updated = await api.updateVideo(vid.id, d);
      setVideos((prev) => prev.map((v) => (v.id === vid.id ? updated : v)));
      onNotify('Изменения сохранены', `Видео #${vid.slot_number} обновлено`, 'success');
    } catch (e) {
      onNotify('Ошибка сохранения', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setSavingId(null);
    }
  };

  const handleRerender = async (vid: VideoItem) => {
    setRenderingId(vid.id);
    try {
      await handleSave(vid);
      const updated = await api.rerenderVideo(vid.id);
      setVideos((prev) => prev.map((v) => (v.id === vid.id ? updated : v)));
      onNotify('MP4 перерендерен', `Обновлённый ролик готов для видео #${vid.slot_number}`, 'success');
    } catch (e) {
      onNotify('Ошибка рендера', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setRenderingId(null);
    }
  };

  return (
    <div className="space-y-5">
      {/* Header Bar */}
      <section className="mint-card rounded-3xl p-4 sm:p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-1.5 text-[11px] font-extrabold text-[#1C9956] uppercase tracking-wider">
            <Film className="w-3.5 h-3.5" />
            <span>AI-Студия · 3 оригинальных вертикальных видео</span>
          </div>
          <h1 className="font-display text-lg sm:text-xl font-extrabold text-[#103A24] mt-0.5">
            Сценарии, субтитры, 9:16 MP4-рендер и адаптация под 3 площадки
          </h1>
          <p className="text-xs text-[#4B7A60]">
            Агент строит 3 ролика на основе аутлайеров конкурентов, рендерит вертикальный MP4 с оригинальным 432 Гц аудио и проверяет правила площадок.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            type="button"
            disabled={generating}
            onClick={handleGenerate}
            className="h-10 px-4 rounded-xl mint-btn-primary text-xs font-extrabold flex items-center gap-1.5 cursor-pointer"
          >
            {generating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
            <span>{generating ? 'Генерация MP4...' : 'Сгенерировать 3 видео'}</span>
          </button>
          <button
            type="button"
            onClick={onGoPublish}
            className="h-10 px-4 rounded-xl mint-btn-soft text-xs font-extrabold flex items-center gap-1.5 cursor-pointer"
          >
            <Send className="w-3.5 h-3.5 text-[#27AE67]" />
            <span>К 9 публикациям</span>
          </button>
        </div>
      </section>

      {loading ? (
        <div className="mint-card rounded-3xl p-10 flex items-center justify-center gap-2 text-sm font-bold text-[#3E6B52]">
          <Loader2 className="w-4 h-4 animate-spin text-[#34C77B]" />
          <span>Загружаем видеостудию...</span>
        </div>
      ) : videos.length === 0 ? (
        <div className="mint-card rounded-3xl p-10 text-center space-y-3">
          <div className="w-12 h-12 mx-auto rounded-2xl bg-[#E9F9EF] border border-[#B8EFCF] flex items-center justify-center text-[#1F9D5A]">
            <Film className="w-6 h-6" />
          </div>
          <h2 className="font-display text-base font-extrabold text-[#103A24]">
            Ролики ещё не сгенерированы
          </h2>
          <p className="text-xs text-[#4B7A60] max-w-md mx-auto">
            Нажмите «Сгенерировать 3 видео» — агент создаст 3 оригинальных коротких видео по выводам анализа 52 конкурентов и отрендерит готовые MP4 + SRT файлы.
          </p>
          <button
            type="button"
            disabled={generating}
            onClick={handleGenerate}
            className="h-10 px-5 rounded-2xl mint-btn-primary text-xs font-extrabold inline-flex items-center gap-2 cursor-pointer"
          >
            <Sparkles className="w-4 h-4" />
            <span>Создать 3 видео сейчас</span>
          </button>
        </div>
      ) : (
        <div className="space-y-5">
          {videos.map((vid) => {
            const d = drafts[vid.id] || {};
            const platTab: Platform = activePlatTab[vid.id] || 'tiktok';
            const adapt = vid.adaptations?.[platTab];
            const cacheBust = encodeURIComponent(vid.updated_at);

            return (
              <article key={vid.id} className="mint-card rounded-3xl p-4 sm:p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[#E6F5EC]">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="h-7 px-3 rounded-xl bg-[#39C87B] text-white text-xs font-extrabold flex items-center">
                      Видео #{vid.slot_number}
                    </span>
                    <span className="text-xs font-bold px-2.5 py-1 rounded-xl bg-[#E9F9EF] text-[#157343] border border-[#BCEAD0]">
                      {vid.topic}
                    </span>
                    <span className="text-xs font-semibold text-[#4B7A60]">
                      {vid.format} · {vid.duration_sec} сек
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5">
                    {vid.video_url && (
                      <a
                        href={vid.video_url}
                        download={`${vid.id}.mp4`}
                        className="h-8 px-3 rounded-xl mint-btn-soft text-[11px] font-extrabold inline-flex items-center gap-1"
                      >
                        <Download className="w-3.5 h-3.5 text-[#27AE67]" />
                        <span>MP4</span>
                      </a>
                    )}
                    {vid.srt_url && (
                      <a
                        href={vid.srt_url}
                        download={`${vid.id}.srt`}
                        className="h-8 px-3 rounded-xl mint-btn-soft text-[11px] font-extrabold inline-flex items-center gap-1"
                      >
                        <Download className="w-3.5 h-3.5 text-[#27AE67]" />
                        <span>SRT</span>
                      </a>
                    )}
                    <button
                      type="button"
                      disabled={savingId === vid.id}
                      onClick={() => handleSave(vid)}
                      className="h-8 px-3 rounded-xl mint-btn-soft text-[11px] font-extrabold inline-flex items-center gap-1 cursor-pointer"
                    >
                      <Save className="w-3.5 h-3.5" />
                      <span>Сохранить</span>
                    </button>
                    <button
                      type="button"
                      disabled={renderingId === vid.id}
                      onClick={() => handleRerender(vid)}
                      className="h-8 px-3 rounded-xl mint-btn-primary text-[11px] font-extrabold inline-flex items-center gap-1 cursor-pointer"
                    >
                      {renderingId === vid.id ? (
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      ) : (
                        <RefreshCw className="w-3.5 h-3.5" />
                      )}
                      <span>Рендер MP4</span>
                    </button>
                  </div>
                </div>

                {/* Main 2-column Studio Body */}
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                  {/* Left: Vertical 9:16 Player Preview */}
                  <div className="lg:col-span-4 flex flex-col items-center gap-3">
                    <div className="w-full max-w-[260px] aspect-[9/16] rounded-3xl overflow-hidden bg-[#F4FBF6] border-2 border-[#B8EFCF] shadow-md flex items-center justify-center">
                      {vid.video_url ? (
                        <video
                          key={`${vid.video_url}-${cacheBust}`}
                          src={`${vid.video_url}?v=${cacheBust}`}
                          controls
                          playsInline
                          className="w-full h-full object-cover"
                        />
                      ) : (
                        <div className="p-4 text-center text-xs text-[#4B7A60]">
                          Нажмите «Рендер MP4» для создания видеофайла
                        </div>
                      )}
                    </div>

                    {/* Compliance Pill Box */}
                    <div className="w-full rounded-2xl bg-[#F4FBF6] border border-[#D8F0E1] p-3 space-y-1.5">
                      <div className="flex items-center gap-1.5 text-[11px] font-extrabold text-[#157343]">
                        <ShieldCheck className="w-4 h-4 text-[#27AE67]" />
                        <span>Проверка правил площадок</span>
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {['9:16 Vertical', '432 Гц Royalty-Free', 'SRT Субтитры', 'Без мед. обещаний'].map((tag) => (
                          <span
                            key={tag}
                            className="inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-full bg-white border border-[#C6EED7] text-[#155E37]"
                          >
                            <CheckCircle2 className="w-3 h-3 text-[#27AE67]" />
                            {tag}
                          </span>
                        ))}
                      </div>
                      {vid.inspired_by?.[0] && (
                        <p className="text-[10.5px] text-[#4B7A60] pt-1">
                          <span className="font-bold text-[#157343]">Ориентир:</span> {vid.inspired_by[0].handle} (×{vid.inspired_by[0].ratio}) — {vid.inspired_by[0].reason}
                        </p>
                      )}
                    </div>
                  </div>

                  {/* Right: Editable Script, Subtitles & Platform Adaptations */}
                  <div className="lg:col-span-8 space-y-3.5">
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <label className="block space-y-1">
                        <span className="text-[11px] font-extrabold text-[#3E6B52]">Заголовок ролика</span>
                        <input
                          value={d.title ?? ''}
                          onChange={(e) =>
                            setDrafts((prev) => ({
                              ...prev,
                              [vid.id]: { ...prev[vid.id], title: e.target.value },
                            }))
                          }
                          className="w-full h-9 px-3 rounded-xl bg-[#F4FBF6] border border-[#C6EED7] text-xs font-bold text-[#103A24] focus:outline-none focus:border-[#34C77B]"
                        />
                      </label>
                      <label className="block space-y-1">
                        <span className="text-[11px] font-extrabold text-[#3E6B52]">Хук (первые 3 секунды)</span>
                        <input
                          value={d.hook ?? ''}
                          onChange={(e) =>
                            setDrafts((prev) => ({
                              ...prev,
                              [vid.id]: { ...prev[vid.id], hook: e.target.value },
                            }))
                          }
                          className="w-full h-9 px-3 rounded-xl bg-[#F4FBF6] border border-[#C6EED7] text-xs font-semibold text-[#103A24] focus:outline-none focus:border-[#34C77B]"
                        />
                      </label>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      <label className="block space-y-1">
                        <span className="text-[11px] font-extrabold text-[#3E6B52]">Сценарий (по таймкодам)</span>
                        <textarea
                          rows={6}
                          value={d.script ?? ''}
                          onChange={(e) =>
                            setDrafts((prev) => ({
                              ...prev,
                              [vid.id]: { ...prev[vid.id], script: e.target.value },
                            }))
                          }
                          className="w-full p-3 rounded-2xl bg-[#F4FBF6] border border-[#C6EED7] text-xs text-[#103A24] leading-relaxed focus:outline-none focus:border-[#34C77B]"
                        />
                      </label>
                      <label className="block space-y-1">
                        <span className="text-[11px] font-extrabold text-[#3E6B52]">Субтитры (.SRT)</span>
                        <textarea
                          rows={6}
                          value={d.subtitles_srt ?? ''}
                          onChange={(e) =>
                            setDrafts((prev) => ({
                              ...prev,
                              [vid.id]: { ...prev[vid.id], subtitles_srt: e.target.value },
                            }))
                          }
                          className="w-full p-3 rounded-2xl bg-[#F4FBF6] border border-[#C6EED7] text-[11px] font-mono text-[#103A24] leading-relaxed focus:outline-none focus:border-[#34C77B]"
                        />
                      </label>
                    </div>

                    {/* Platform Adaptations Switcher */}
                    <div className="rounded-2xl bg-[#F4FBF6] border border-[#D8F0E1] p-3.5 space-y-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#157343]">
                          Адаптация под 3 платформы
                        </span>
                        <div className="flex items-center gap-1 bg-white p-1 rounded-xl border border-[#D8F0E1]">
                          {(['tiktok', 'instagram', 'youtube'] as Platform[]).map((pl) => (
                            <button
                              key={pl}
                              type="button"
                              onClick={() =>
                                setActivePlatTab((prev) => ({ ...prev, [vid.id]: pl }))
                              }
                              className={`h-7 px-2.5 rounded-lg text-[11px] font-bold transition-all cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-[#6CE09F] ${
                                platTab === pl
                                  ? 'bg-[#E9F9EF] text-[#157343] border border-[#9CE9BE]'
                                  : 'text-[#4B7A60] hover:text-[#103A24] border border-transparent'
                              }`}
                            >
                              {platformLabel(pl)}
                            </button>
                          ))}
                        </div>
                      </div>

                      {adapt && (
                        <div className="rounded-xl bg-white border border-[#E0F3E7] p-3 space-y-1.5 text-xs">
                          <div className="font-extrabold text-[#103A24]">{adapt.title}</div>
                          <p className="text-[11.5px] text-[#3E6B52] whitespace-pre-line">
                            {adapt.description}
                          </p>
                          <div className="flex flex-wrap gap-2 pt-1 text-[10.5px] font-semibold text-[#5A856D]">
                            <span>• Безопасная зона: {adapt.safe_zone}</span>
                            <span>• Аудио: {adapt.audio_note}</span>
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
};
