import React from 'react';
import { ExternalLink, Sparkles, X } from 'lucide-react';
import type { CompetitorPost } from '../types/api';
import { formatDateShort, formatNum, platformLabel } from '../utils/format';

interface DetailDrawerProps {
  post: CompetitorPost | null;
  onClose: () => void;
  onUseInStudio: () => void;
}

export const DetailDrawer: React.FC<DetailDrawerProps> = ({ post, onClose, onUseInStudio }) => {
  if (!post) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-[#103A24]/30 backdrop-blur-xs p-0 sm:p-4"
      onClick={onClose}
    >
      <div
        className="animate-sheet-up w-full sm:max-w-xl bg-white rounded-t-3xl sm:rounded-3xl border border-[#C6EED7] shadow-2xl p-5 sm:p-6 max-h-[90vh] overflow-y-auto space-y-4"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-1.5 mb-1.5">
              <span className="text-[11px] font-extrabold px-2.5 py-0.5 rounded-full bg-[#E9F9EF] text-[#157343] border border-[#B8EFCF]">
                {platformLabel(post.platform)}
              </span>
              <span className="text-[11px] font-extrabold px-2.5 py-0.5 rounded-full bg-[#39C87B] text-white tabular-nums">
                ×{post.outlier_ratio} к медиане
              </span>
              <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-white text-[#3E6B52] border border-[#D8F0E1]">
                {post.duration_sec} сек
              </span>
            </div>
            <h3 className="font-display text-base sm:text-lg font-extrabold text-[#103A24] leading-snug">
              {post.hook_text || post.title}
            </h3>
            <p className="text-xs font-semibold text-[#4B7A60] mt-0.5">
              {post.author_name} ({post.author_handle}) · {formatNum(post.author_followers)} подписчиков
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="w-9 h-9 rounded-full bg-[#F2FBF5] hover:bg-[#E2F7EA] flex items-center justify-center text-[#155E37] cursor-pointer shrink-0 border border-[#D8F0E1]"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Metrics Grid */}
        <div className="grid grid-cols-3 sm:grid-cols-5 gap-2">
          {[
            { label: 'Просмотры', value: formatNum(post.views) },
            { label: 'Медиана', value: formatNum(post.author_median_views) },
            { label: 'Лайки', value: formatNum(post.likes) },
            { label: 'Сохранения', value: formatNum(post.saves) },
            { label: 'ER', value: `${post.engagement_rate}%` },
          ].map((m) => (
            <div
              key={m.label}
              className="rounded-2xl bg-[#F4FBF6] border border-[#D8F0E1] p-2.5 text-center"
            >
              <div className="text-[10px] font-bold text-[#5A856D] uppercase tracking-wide">
                {m.label}
              </div>
              <div className="font-display text-sm font-extrabold text-[#103A24] mt-0.5 tabular-nums">
                {m.value}
              </div>
            </div>
          ))}
        </div>

        {/* AI Breakdown */}
        <div className="rounded-2xl bg-[#F4FBF6] border border-[#C6EED7] p-4 space-y-2.5">
          <div className="text-xs font-extrabold text-[#157343] uppercase tracking-wider">
            Разбор приёма аутлайера
          </div>
          <div className="text-xs text-[#103A24] space-y-1.5">
            <p>
              <span className="font-bold text-[#3E6B52]">Хук (0–3 сек):</span> «{post.hook_text}»
            </p>
            <p>
              <span className="font-bold text-[#3E6B52]">Тема и формат:</span> {post.topic} · {post.format}
            </p>
            <p>
              <span className="font-bold text-[#3E6B52]">Подача:</span> {post.delivery_style}
            </p>
            <p>
              <span className="font-bold text-[#3E6B52]">Дата публикации:</span> {formatDateShort(post.published_at)}
            </p>
          </div>
        </div>

        {/* Actions */}
        <div className="flex flex-col sm:flex-row gap-2.5 pt-1">
          <button
            type="button"
            onClick={() => {
              onClose();
              onUseInStudio();
            }}
            className="w-full sm:flex-1 h-11 px-4 rounded-2xl mint-btn-primary text-xs font-extrabold flex items-center justify-center gap-2 cursor-pointer shrink-0"
          >
            <Sparkles className="w-4 h-4" />
            <span>Открыть AI-Студию для генерации</span>
          </button>
          <a
            href={post.url}
            target="_blank"
            rel="noreferrer"
            className="w-full sm:w-auto h-11 px-4 rounded-2xl mint-btn-soft text-xs font-extrabold flex items-center justify-center gap-1.5 shrink-0"
          >
            <span>Открыть пост</span>
            <ExternalLink className="w-3.5 h-3.5" />
          </a>
        </div>
      </div>
    </div>
  );
};
