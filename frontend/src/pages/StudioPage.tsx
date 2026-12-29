import React, { useCallback, useEffect, useState } from 'react';
import {
  CheckCircle2,
  Download,
  Film,
  Loader2,
  Music,
  Plus,
  RefreshCw,
  Save,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
  Upload,
  Volume2,
} from 'lucide-react';
import { api } from '../api/client';
import { usePersistedState } from '../hooks/usePersistedState';
import type {
  CompetitorPost,
  MusicMode,
  Platform,
  ResolutionMode,
  StudioOptionsResponse,
  SubtitleStyle,
  VideoItem,
  VideoStyle,
} from '../types/api';
import { platformLabel } from '../utils/format';

interface StudioPageProps {
  seedPost?: CompetitorPost | null;
  onConsumeSeedPost?: () => void;
  onGoPublish: () => void;
  onReloadOverview: () => void;
  onNotify: (title: string, message?: string, variant?: 'info' | 'success' | 'warning') => void;
}

export const StudioPage: React.FC<StudioPageProps> = ({
  seedPost,
  onConsumeSeedPost,
  onGoPublish,
  onReloadOverview,
  onNotify,
}) => {
  const [videos, setVideos] = useState<VideoItem[]>([]);
  const [options, setOptions] = useState<StudioOptionsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [generating3, setGenerating3] = useState(false);
  const [renderingId, setRenderingId] = useState<string | null>(null);
  const [savingId, setSavingId] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);

  // Pro Custom Video Builder State (Persisted to localStorage + SQLite — never lost on reload!)
  const [topic, setTopic] = usePersistedState('studio_topic', 'Психология и осознанность');
  const [customTitle, setCustomTitle] = usePersistedState('studio_title', 'Как быстро убрать тревогу');
  const [customPrompt, setCustomPrompt] = usePersistedState(
    'studio_prompt',
    'Спокойный и понятный разбор: почему тревога застревает в теле и как простое дыхание 4-2-6 возвращает внутреннюю опору за 20 секунд.',
  );
  const [style, setStyle] = usePersistedState<VideoStyle>('studio_style_v2', 'story_2d');
  const [voice, setVoice] = usePersistedState('studio_voice_v2', 'en-US-BrianMultilingualNeural');
  const [previewingVoice, setPreviewingVoice] = useState(false);
  const [musicMode, setMusicMode] = usePersistedState<MusicMode>('studio_music_mode', 'replace_builtin');
  const [musicTrack, setMusicTrack] = usePersistedState('studio_music_track', 'calm_432hz');
  const [customMusicFile, setCustomMusicFile] = usePersistedState('studio_custom_music', '');
  const [musicVolume, setMusicVolume] = usePersistedState('studio_music_vol', 0.22);
  const [subtitleStyle, setSubtitleStyle] = usePersistedState<SubtitleStyle>('studio_sub_style', 'capcut_pop');
  const [resolution, setResolution] = usePersistedState<ResolutionMode>('studio_res', 'hd_720');
  const [durationSec, setDurationSec] = usePersistedState('studio_dur', 20);
  const [selectedClips, setSelectedClips] = usePersistedState<string[]>('studio_clips', []);
  const [tagsInput, setTagsInput] = usePersistedState('studio_tags', '#психология #тревожность #осознанность #спокойствие');
  const [tiktokBoostTag, setTiktokBoostTag] = usePersistedState('studio_tt_boost', '#CreatorSearchInsights');
  const [allowComments, setAllowComments] = usePersistedState('studio_allow_comments', true);
  const [allowDuet, setAllowDuet] = usePersistedState('studio_allow_duet', true);
  const [allowStitch, setAllowStitch] = usePersistedState('studio_allow_stitch', true);

  const [activePlatTab, setActivePlatTab] = useState<Record<string, Platform>>({});
  const [drafts, setDrafts] = useState<Record<string, Partial<VideoItem>>>({});

  useEffect(() => {
    if (seedPost) {
      setTopic(seedPost.topic || 'Психология');
      setCustomTitle(seedPost.title.slice(0, 50));
      setCustomPrompt(`Вдохновлено аутлайером ${seedPost.author_handle} (×${seedPost.outlier_ratio}): ${seedPost.hook_text}. ${seedPost.delivery_style}.`);
      onConsumeSeedPost?.();
    }
  }, [seedPost, onConsumeSeedPost, setTopic, setCustomTitle, setCustomPrompt]);

  const loadStudio = useCallback(async () => {
    setLoading(true);
    try {
      const [vList, opts] = await Promise.all([api.getVideos(), api.getStudioOptions()]);
      setVideos(vList);
      setOptions(opts);
      const nextDrafts: Record<string, Partial<VideoItem>> = {};
      vList.forEach((v) => {
        nextDrafts[v.id] = {
          title: v.title,
          hook: v.hook,
          script: v.script,
          description: v.description,
          subtitles_srt: v.subtitles_srt,
          style: v.style,
          voice: v.voice,
          music_mode: v.music_mode,
          music_track: v.music_track,
          subtitle_style: v.subtitle_style,
        };
      });
      setDrafts(nextDrafts);
    } catch (e) {
      onNotify('Ошибка загрузки студии', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setLoading(false);
    }
  }, [onNotify]);

  useEffect(() => {
    loadStudio();
  }, [loadStudio]);

  const handlePreviewVoice = async () => {
    if (!voice || voice === 'none') {
      onNotify('Выберите голос', 'Для прослушивания выберите любой живой голос из списка.', 'info');
      return;
    }
    setPreviewingVoice(true);
    try {
      const resp = await fetch('/api/studio/voice-preview', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ voice }),
      });
      if (!resp.ok) throw new Error('Не удалось загрузить пример голоса');
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audio.onended = () => URL.revokeObjectURL(url);
      await audio.play();
    } catch (e) {
      onNotify('Ошибка предпрослушки', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setPreviewingVoice(false);
    }
  };

  const handleUpload = async (kind: 'clip' | 'music', files: FileList | null) => {
    if (!files || files.length === 0) return;
    setUploading(true);
    try {
      for (const f of Array.from(files)) {
        const asset = await api.uploadAsset(kind, f);
        if (kind === 'clip') {
          setSelectedClips((prev) => [...prev, asset.stored_name]);
          setStyle('clip_montage');
        } else {
          setCustomMusicFile(asset.stored_name);
          setMusicMode('replace_custom');
        }
      }
      await loadStudio();
      onNotify(
        kind === 'clip' ? 'Клип загружен для склейки' : 'Своя музыка загружена',
        'Файл готов для рендера видео.',
        'success',
      );
    } catch (e) {
      onNotify('Ошибка загрузки файла', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setUploading(false);
    }
  };

  const handleCreateCustom = async () => {
    setCreating(true);
    onNotify('Создаём и рендерим HD видео...', `Стиль: ${style} · Озвучка: ${voice}`, 'info');
    try {
      const parsedTags = tagsInput
        .split(/[\s,]+/)
        .map((t) => t.trim())
        .filter(Boolean)
        .slice(0, 4);
      await api.createCustomVideo({
        title: customTitle.trim() || undefined,
        topic: topic.trim() || 'Психология',
        custom_prompt: customPrompt.trim(),
        style,
        voice,
        music_mode: musicMode,
        music_track: musicTrack,
        custom_music_file: customMusicFile || undefined,
        music_volume: musicVolume,
        subtitle_style: subtitleStyle,
        resolution,
        duration_sec: durationSec,
        source_clips: selectedClips,
        hashtags_4: parsedTags,
        boost: {
          allow_comments: allowComments,
          allow_duet: allowDuet,
          allow_stitch: allowStitch,
          allow_download: true,
          tiktok_boost_tag: tiktokBoostTag.trim() || '#CreatorSearchInsights',
          instagram_boost_tag: '#reels',
          youtube_boost_tag: '#shorts',
          stop_before_publish: true,
        },
        render_mp4: true,
      });
      await loadStudio();
      onReloadOverview();
      onNotify('Новое HD-видео готово!', 'Отрендерено с озвучкой, субтитрами и 4 хештегами + буст-тег.', 'success');
    } catch (e) {
      onNotify('Ошибка создания видео', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setCreating(false);
    }
  };

  const handleGenerate3 = async () => {
    setGenerating3(true);
    onNotify('Генерируем 3 видео по аутлайерам...', 'Озвучка edge-tts + анимация + субтитры...', 'info');
    try {
      await api.generateVideos({
        count: 3,
        style,
        voice,
        music_mode: musicMode,
        music_track: musicTrack,
        music_volume: musicVolume,
        subtitle_style: subtitleStyle,
        resolution,
        duration_sec: durationSec,
        render_mp4: true,
      });
      await loadStudio();
      onReloadOverview();
      onNotify('3 оригинальных видео готовы!', 'Сгенерированы с нейронной озвучкой, музыкой и адаптацией под 3 площадки.', 'success');
    } catch (e) {
      onNotify('Ошибка генерации', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setGenerating3(false);
    }
  };

  const handleSave = async (vid: VideoItem) => {
    setSavingId(vid.id);
    try {
      const updated = await api.updateVideo(vid.id, drafts[vid.id] || {});
      setVideos((prev) => prev.map((v) => (v.id === vid.id ? updated : v)));
      onNotify('Сценарий сохранён', `Видео #${vid.slot_number} обновлено`, 'success');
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
      onNotify('HD MP4 перерендерен', `Видео #${vid.slot_number} готово к публикации`, 'success');
    } catch (e) {
      onNotify('Ошибка рендера', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setRenderingId(null);
    }
  };

  const handleDelete = async (vid: VideoItem) => {
    try {
      await api.deleteVideo(vid.id);
      setVideos((prev) => prev.filter((v) => v.id !== vid.id));
      onReloadOverview();
      onNotify('Видео удалено', `Видео #${vid.slot_number} удалено из студии`, 'info');
    } catch (e) {
      onNotify('Ошибка удаления', e instanceof Error ? e.message : '', 'warning');
    }
  };

  const uploadedClips = (options?.uploaded_assets || []).filter((a) => a.kind === 'clip');
  const uploadedMusic = (options?.uploaded_assets || []).filter((a) => a.kind === 'music');

  return (
    <div className="space-y-5">
      {/* Pro Custom Video Creator Studio */}
      <section className="gk-card p-5 sm:p-6 space-y-5">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-wider text-[#17874C]">
              <Film className="w-3.5 h-3.5" />
              <span>PRO Видео-Студия · Мультик / Клипы / Голос / Музыка / 4 Хештега</span>
            </div>
            <h1 className="font-display text-lg sm:text-2xl font-extrabold text-[#0F3B24] mt-0.5">
              Конструктор любых коротких видео с живой озвучкой и бустом
            </h1>
            <p className="text-xs text-[#4B7A60]">
              Задайте любую тематику и описание, выберите стиль (мультик, motion, склейка клипов/Veo), голос, музыку (заменить/заглушить/своя), 4 человеческих хештега и буст-тег (#CreatorSearchInsights).
            </p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 shrink-0">
            <button
              type="button"
              disabled={generating3 || creating}
              onClick={handleGenerate3}
              className="gk-btn gk-btn-tint w-full"
            >
              {generating3 ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
              <span>{generating3 ? 'Создаю 3...' : '3 видео по аутлайерам'}</span>
            </button>
            <button
              type="button"
              onClick={onGoPublish}
              className="gk-btn gk-btn-white w-full"
            >
              <Send className="w-4 h-4 text-[#22A861]" />
              <span>Перейти к публикатору</span>
            </button>
          </div>
        </div>

        {/* Form Grid — 100% Aligned Controls */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
          <label className="block space-y-1.5">
            <span className="text-xs font-extrabold text-[#2A5D41]">Тематика / Ниша (любая)</span>
            <input value={topic} onChange={(e) => setTopic(e.target.value)} className="gk-input" />
          </label>

          <label className="block space-y-1.5">
            <span className="text-xs font-extrabold text-[#2A5D41]">Короткое человеческое название</span>
            <input value={customTitle} onChange={(e) => setCustomTitle(e.target.value)} className="gk-input" />
          </label>

          <label className="block space-y-1.5">
            <span className="text-xs font-extrabold text-[#2A5D41]">Визуальный стиль</span>
            <select value={style} onChange={(e) => setStyle(e.target.value as VideoStyle)} className="gk-select">
              {(options?.styles || [
                { id: 'story_2d', label: '2D-история (как тест.mp4 · товары / сторителлинг)' },
                { id: 'cartoon_story', label: 'Анимационный мультик / Story' },
                { id: 'mindful_motion', label: 'Motion-дизайн' },
                { id: 'clip_montage', label: 'Нарезка и склейка клипов / Veo' },
                { id: 'minimal_cards', label: 'Карточки-чеклист' },
                { id: 'veo_ai', label: 'Google Veo / Flow AI' },
              ]).map((s) => (
                <option key={s.id} value={s.id}>{s.label}</option>
              ))}
            </select>
          </label>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-extrabold text-[#2A5D41]">Живая озвучка (бесплатная HD)</span>
              <button
                type="button"
                disabled={previewingVoice || voice === 'none'}
                onClick={handlePreviewVoice}
                className="text-[11px] font-extrabold text-[#157E46] hover:text-[#0F3B24] inline-flex items-center gap-1 cursor-pointer disabled:opacity-40"
              >
                {previewingVoice ? <Loader2 className="w-3 h-3 animate-spin" /> : <Volume2 className="w-3 h-3" />}
                <span>Прослушать</span>
              </button>
            </div>
            <select value={voice} onChange={(e) => setVoice(e.target.value)} className="gk-select">
              {(options?.voices || [
                { id: 'en-US-BrianMultilingualNeural', label: 'Брайан HD (RU/UA/EN · живой мужской ★)' },
                { id: 'en-US-AvaMultilingualNeural', label: 'Ава HD (RU/UA/EN · живой женский ★)' },
              ]).map((v) => (
                <option key={v.id} value={v.id}>{v.label}</option>
              ))}
            </select>
          </div>

          <label className="block space-y-1.5">
            <span className="text-xs font-extrabold text-[#2A5D41]">Режим музыки и звука</span>
            <select value={musicMode} onChange={(e) => setMusicMode(e.target.value as MusicMode)} className="gk-select">
              <option value="replace_builtin">Заменить звук на встроенную музыку</option>
              <option value="replace_custom">Заглушить оригинал и поставить свой MP3</option>
              <option value="keep_with_music">Оставить оригинальный звук + музыка</option>
              <option value="voice_only">Только голос (без фоновой музыки)</option>
              <option value="muted_for_platform">Без звука (выбрать трек в TikTok/IG)</option>
            </select>
          </label>

          <label className="block space-y-1.5">
            <span className="text-xs font-extrabold text-[#2A5D41]">Музыкальный трек</span>
            {musicMode === 'replace_custom' ? (
              <select
                value={customMusicFile}
                onChange={(e) => setCustomMusicFile(e.target.value)}
                className="gk-select"
              >
                <option value="">— Выберите загруженный MP3 —</option>
                {uploadedMusic.map((m) => (
                  <option key={m.id} value={m.stored_name}>{m.original_name}</option>
                ))}
              </select>
            ) : (
              <select value={musicTrack} onChange={(e) => setMusicTrack(e.target.value)} className="gk-select">
                {(options?.music_tracks || [{ id: 'calm_432hz', label: '432 Гц Эмбиент' }]).map((m) => (
                  <option key={m.id} value={m.id}>{m.label}</option>
                ))}
              </select>
            )}
          </label>

          <label className="block space-y-1.5">
            <span className="text-xs font-extrabold text-[#2A5D41]">Субтитры</span>
            <select value={subtitleStyle} onChange={(e) => setSubtitleStyle(e.target.value as SubtitleStyle)} className="gk-select">
              <option value="capcut_pop">CapCut Pop (динамика по 3 слова)</option>
              <option value="minimal_mint">Минималистичная белая карточка</option>
              <option value="classic_card">Классические субтитры</option>
              <option value="none">Без встроенных субтитров</option>
            </select>
          </label>

          <div className="grid grid-cols-2 gap-2.5">
            <label className="block space-y-1.5">
              <span className="text-xs font-extrabold text-[#2A5D41]">Длительность (с)</span>
              <input
                type="number"
                min={10}
                max={45}
                value={durationSec}
                onChange={(e) => setDurationSec(Number(e.target.value))}
                className="gk-input tabular-nums"
              />
            </label>
            <label className="block space-y-1.5">
              <span className="text-xs font-extrabold text-[#2A5D41]">Качество</span>
              <select value={resolution} onChange={(e) => setResolution(e.target.value as ResolutionMode)} className="gk-select">
                <option value="hd_720">720p HD (быстро)</option>
                <option value="fhd_1080">1080p Full HD</option>
              </select>
            </label>
          </div>

          <label className="block space-y-1.5">
            <span className="text-xs font-extrabold text-[#2A5D41] flex items-center justify-between">
              <span className="inline-flex items-center gap-1"><Volume2 className="w-3.5 h-3.5" />Громкость музыки</span>
              <span className="tabular-nums text-[#17874C]">{Math.round(musicVolume * 100)}%</span>
            </span>
            <div className="h-[42px] px-3 rounded-2xl bg-[#F6FCF8] border border-[#CEEEDB] flex items-center">
              <input
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={musicVolume}
                onChange={(e) => setMusicVolume(Number(e.target.value))}
                className="w-full accent-[#32C374]"
              />
            </div>
          </label>
        </div>

        {/* Custom Description / Prompt + 4 Hashtags + Mandatory Boost Tag */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-3.5">
          <label className="lg:col-span-6 block space-y-1.5">
            <span className="text-xs font-extrabold text-[#2A5D41]">Описание / промпт о чём должно быть видео</span>
            <textarea
              rows={3}
              value={customPrompt}
              onChange={(e) => setCustomPrompt(e.target.value)}
              className="gk-textarea"
              placeholder="Опишите идею, инсайт, историю или сценарий..."
            />
          </label>

          <div className="lg:col-span-6 space-y-3">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <label className="block space-y-1.5">
                <span className="text-xs font-extrabold text-[#2A5D41]">4 подходящих хештега</span>
                <input value={tagsInput} onChange={(e) => setTagsInput(e.target.value)} className="gk-input" />
              </label>
              <label className="block space-y-1.5">
                <span className="text-xs font-extrabold text-[#2A5D41]">Обязательный буст-тег TikTok</span>
                <input value={tiktokBoostTag} onChange={(e) => setTiktokBoostTag(e.target.value)} className="gk-input" />
              </label>
            </div>

            <div className="flex flex-wrap items-center gap-4 pt-1">
              {[
                { label: 'Комментарии ВКЛ', val: allowComments, set: setAllowComments },
                { label: 'Дуэты ВКЛ', val: allowDuet, set: setAllowDuet },
                { label: 'Сшивание ВКЛ', val: allowStitch, set: setAllowStitch },
              ].map((b) => (
                <label key={b.label} className="inline-flex items-center gap-2 text-xs font-bold text-[#0F3B24] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={b.val}
                    onChange={(e) => b.set(e.target.checked)}
                    className="accent-[#32C374] w-4 h-4"
                  />
                  <span>{b.label}</span>
                </label>
              ))}
            </div>
          </div>
        </div>

        {/* Upload Own Video Clips / Custom Music + Create CTA */}
        <div className="pt-2 border-t border-[#E6F5EC] grid grid-cols-1 sm:grid-cols-3 gap-2.5">
          <label className="gk-btn gk-btn-white w-full">
            <Upload className="w-4 h-4 text-[#22A861]" />
            <span>{uploading ? 'Загрузка...' : `Загрузить клипы MP4 (${uploadedClips.length})`}</span>
            <input
              type="file"
              accept="video/*"
              multiple
              className="hidden"
              onChange={(e) => handleUpload('clip', e.target.files)}
            />
          </label>

          <label className="gk-btn gk-btn-white w-full">
            <Music className="w-4 h-4 text-[#22A861]" />
            <span>{`Загрузить свою музыку MP3 (${uploadedMusic.length})`}</span>
            <input
              type="file"
              accept="audio/*"
              className="hidden"
              onChange={(e) => handleUpload('music', e.target.files)}
            />
          </label>

          <button
            type="button"
            disabled={creating || generating3}
            onClick={handleCreateCustom}
            className="gk-btn gk-btn-primary w-full"
          >
            {creating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Plus className="w-4 h-4" />}
            <span>{creating ? 'Рендерю видео...' : 'Создать кастомное HD видео'}</span>
          </button>
        </div>

        {uploadedClips.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 text-xs">
            <span className="font-bold text-[#3A6A50]">Клипы для склейки:</span>
            {uploadedClips.map((c) => {
              const active = selectedClips.includes(c.stored_name);
              return (
                <button
                  key={c.id}
                  type="button"
                  onClick={() =>
                    setSelectedClips((prev) =>
                      active ? prev.filter((x) => x !== c.stored_name) : [...prev, c.stored_name],
                    )
                  }
                  className={`h-7 px-3 rounded-full text-[11px] font-bold border cursor-pointer ${
                    active
                      ? 'bg-[#34C77B] text-white border-[#32C374]'
                      : 'bg-[#F4FBF6] text-[#136B3D] border-[#C2EDD4]'
                  }`}
                >
                  {c.original_name}
                </button>
              );
            })}
          </div>
        )}
      </section>

      {/* Rendered Videos List */}
      {loading ? (
        <div className="gk-card p-10 flex items-center justify-center gap-2 text-sm font-bold text-[#3A6A50]">
          <Loader2 className="w-4 h-4 animate-spin text-[#32C374]" />
          <span>Загружаем видео...</span>
        </div>
      ) : videos.length === 0 ? (
        <div className="gk-card p-10 text-center space-y-3">
          <h2 className="font-display text-base font-extrabold text-[#0F3B24]">Видео ещё не созданы</h2>
          <p className="text-xs text-[#4B7A60]">Нажмите «Создать кастомное HD видео» или «3 видео по аутлайерам» выше.</p>
        </div>
      ) : (
        <div className="space-y-5">
          {videos.map((vid) => {
            const d = drafts[vid.id] || {};
            const platTab: Platform = activePlatTab[vid.id] || 'tiktok';
            const adapt = vid.adaptations?.[platTab];
            const cacheBust = encodeURIComponent(vid.updated_at);

            return (
              <article key={vid.id} className="gk-card p-5 space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3.5 border-b border-[#E6F5EC]">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="h-7 px-3 rounded-xl bg-[#34C77B] text-white text-xs font-extrabold inline-flex items-center">
                      Видео #{vid.slot_number}
                    </span>
                    <span className="text-xs font-bold px-2.5 py-1 rounded-xl bg-[#E8F9EF] text-[#136B3D] border border-[#B8EED0]">
                      {vid.topic}
                    </span>
                    <span className="text-xs font-semibold text-[#4B7A60]">
                      {vid.style} · {vid.duration_sec}с · {vid.voice}
                    </span>
                  </div>

                  <div className="grid grid-cols-2 sm:flex sm:flex-wrap items-center gap-2">
                    {vid.video_url && (
                      <a href={vid.video_url} download={`${vid.id}.mp4`} className="gk-btn gk-btn-sm gk-btn-white">
                        <Download className="w-3.5 h-3.5 text-[#22A861]" />
                        <span>MP4</span>
                      </a>
                    )}
                    {vid.srt_url && (
                      <a href={vid.srt_url} download={`${vid.id}.srt`} className="gk-btn gk-btn-sm gk-btn-white">
                        <Download className="w-3.5 h-3.5 text-[#22A861]" />
                        <span>SRT</span>
                      </a>
                    )}
                    <button
                      type="button"
                      disabled={savingId === vid.id}
                      onClick={() => handleSave(vid)}
                      className="gk-btn gk-btn-sm gk-btn-white"
                    >
                      <Save className="w-3.5 h-3.5 text-[#22A861]" />
                      <span>Сохранить</span>
                    </button>
                    <button
                      type="button"
                      disabled={renderingId === vid.id}
                      onClick={() => handleRerender(vid)}
                      className="gk-btn gk-btn-sm gk-btn-primary"
                    >
                      {renderingId === vid.id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
                      <span>Рендер MP4</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDelete(vid)}
                      className="gk-btn gk-btn-sm gk-btn-white px-2.5"
                      title="Удалить видео"
                    >
                      <Trash2 className="w-3.5 h-3.5 text-[#4E7E64]" />
                    </button>
                  </div>
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                  {/* Left: 9:16 Player */}
                  <div className="lg:col-span-4 flex flex-col items-center gap-3">
                    <div className="w-full max-w-[260px] aspect-[9/16] rounded-3xl overflow-hidden bg-[#F3FBF6] border-2 border-[#B8EED0] shadow-md flex items-center justify-center">
                      {vid.video_url ? (
                        <video
                          key={`${vid.video_url}-${cacheBust}`}
                          src={`${vid.video_url}?v=${cacheBust}`}
                          controls
                          playsInline
                          className="w-full h-full object-cover"
                        />
                      ) : (
                        <div className="p-4 text-center text-xs text-[#4B7A60]">Нажмите «Рендер MP4»</div>
                      )}
                    </div>

                    <div className="w-full rounded-2xl bg-[#F4FBF6] border border-[#D4EFE0] p-3 space-y-1.5">
                      <div className="flex items-center gap-1.5 text-[11px] font-extrabold text-[#136B3D]">
                        <ShieldCheck className="w-4 h-4 text-[#22A861]" />
                        <span>Параметры рендера и буста</span>
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {[
                          vid.resolution === 'fhd_1080' ? '1080p Full HD' : '720p HD',
                          vid.subtitle_style,
                          vid.music_mode,
                          vid.boost?.tiktok_boost_tag || '#CreatorSearchInsights',
                        ].map((tag) => (
                          <span
                            key={tag}
                            className="inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-full bg-white border border-[#C2EDD4] text-[#135E37]"
                          >
                            <CheckCircle2 className="w-3 h-3 text-[#22A861]" />
                            {tag}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>

                  {/* Right: Editable Fields & Platform Adaptations */}
                  <div className="lg:col-span-8 space-y-3.5">
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <label className="block space-y-1">
                        <span className="text-xs font-extrabold text-[#3A6A50]">Короткое название</span>
                        <input
                          value={d.title ?? ''}
                          onChange={(e) => setDrafts((p) => ({ ...p, [vid.id]: { ...p[vid.id], title: e.target.value } }))}
                          className="gk-input"
                        />
                      </label>
                      <label className="block space-y-1">
                        <span className="text-xs font-extrabold text-[#3A6A50]">Хук (0–3 сек)</span>
                        <input
                          value={d.hook ?? ''}
                          onChange={(e) => setDrafts((p) => ({ ...p, [vid.id]: { ...p[vid.id], hook: e.target.value } }))}
                          className="gk-input"
                        />
                      </label>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      <label className="block space-y-1">
                        <span className="text-xs font-extrabold text-[#3A6A50]">Сценарий</span>
                        <textarea
                          rows={5}
                          value={d.script ?? ''}
                          onChange={(e) => setDrafts((p) => ({ ...p, [vid.id]: { ...p[vid.id], script: e.target.value } }))}
                          className="gk-textarea"
                        />
                      </label>
                      <label className="block space-y-1">
                        <span className="text-xs font-extrabold text-[#3A6A50]">Субтитры (.SRT)</span>
                        <textarea
                          rows={5}
                          value={d.subtitles_srt ?? ''}
                          onChange={(e) => setDrafts((p) => ({ ...p, [vid.id]: { ...p[vid.id], subtitles_srt: e.target.value } }))}
                          className="gk-textarea font-mono text-[11.5px]"
                        />
                      </label>
                    </div>

                    {/* Platform Adaptations */}
                    <div className="rounded-2xl bg-[#F4FBF6] border border-[#D4EFE0] p-3.5 space-y-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#136B3D]">
                          Адаптация + 4 хештега + буст-тег
                        </span>
                        <div className="grid grid-cols-3 gap-1 bg-white p-1 rounded-xl border border-[#D4EFE0]">
                          {(['tiktok', 'instagram', 'youtube'] as Platform[]).map((pl) => (
                            <button
                              key={pl}
                              type="button"
                              onClick={() => setActivePlatTab((prev) => ({ ...prev, [vid.id]: pl }))}
                              className={`h-7 px-2.5 rounded-lg text-[11px] font-bold transition-all cursor-pointer focus:outline-none ${
                                platTab === pl
                                  ? 'bg-[#E8F9EF] text-[#136B3D] border border-[#9AE6BC]'
                                  : 'text-[#4E7E64] hover:text-[#0F3B24] border border-transparent'
                              }`}
                            >
                              {platformLabel(pl)}
                            </button>
                          ))}
                        </div>
                      </div>

                      {adapt && (
                        <div className="rounded-xl bg-white border border-[#E0F3E7] p-3 space-y-1.5 text-xs">
                          <div className="font-extrabold text-[#0F3B24]">{adapt.title}</div>
                          <p className="text-xs text-[#3A6A50] whitespace-pre-line">{adapt.description}</p>
                          {adapt.boost_notes && (
                            <div className="text-[11px] font-bold text-[#17874C] pt-1">{adapt.boost_notes}</div>
                          )}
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
