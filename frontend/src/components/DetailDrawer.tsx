import React from 'react';
import { ExternalLink, Sparkles, X } from 'lucide-react';
import type { CompetitorPost } from '../types/api';
import { formatDateShort, formatNum, platformLabel } from '../utils/format';

interface DetailDrawerProps {
  post: CompetitorPost | null;
  onClose: () => void;
  onUseInStudio: (post: CompetitorPost) => void;
}

export const DetailDrawer: React.FC<DetailDrawerProps> = ({ post, onClose, onUseInStudio }) => {
  if (!post) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-[#0F3B24]/30 backdrop-blur-xs p-0 sm:p-4"
      onClick={onClose}
    >
      <div
        className="animate-sheet-up w-full sm:max-w-xl bg-white rounded-t-3xl sm:rounded-3xl border border-[#C2EDD4] shadow-2xl max-h-[88vh] flex flex-col overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Scrollable Body */}
        <div className="p-5 sm:p-6 overflow-y-auto flex-1 space-y-4">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-1.5 mb-2">
                <span className="text-[11px] font-extrabold px-2.5 py-0.5 rounded-full bg-[#E8F9EF] text-[#136B3D] border border-[#B8EED0]">
                  {platformLabel(post.platform)}
                </span>
                <span className="text-[11px] font-extrabold px-2.5 py-0.5 rounded-full bg-[#34C77B] text-white tabular-nums">
                  ×{post.outlier_ratio} к медиане
                </span>
                <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-white text-[#3A6A50] border border-[#D4EFE0]">
                  {post.duration_sec} сек
                </span>
              </div>
              <h3 className="font-display text-base sm:text-lg font-extrabold text-[#0F3B24] leading-snug">
                {post.hook_text || post.title}
              </h3>
              <p className="text-xs font-semibold text-[#4B7A60] mt-1">
                {post.author_name} ({post.author_handle}) · {formatNum(post.author_followers)} подписчиков
              </p>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="w-9 h-9 rounded-full bg-[#F3FBF6] hover:bg-[#E2F7EA] flex items-center justify-center text-[#135E37] cursor-pointer shrink-0 border border-[#D4EFE0]"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="grid grid-cols-3 sm:grid-cols-5 gap-2">
            {[
              { label: 'Просмотры', value: formatNum(post.views) },
              { label: 'Медиана', value: formatNum(post.author_median_views) },
              { label: 'Лайки', value: formatNum(post.likes) },
              { label: 'Сохранения', value: formatNum(post.saves) },
              { label: 'ER', value: `${post.engagement_rate}%` },
            ].map((m) => (
              <div key={m.label} className="rounded-2xl bg-[#F4FBF6] border border-[#D4EFE0] p-2.5 text-center">
                <div className="text-[10px] font-bold text-[#5A856D] uppercase">{m.label}</div>
                <div className="font-display text-sm font-extrabold text-[#0F3B24] mt-0.5 tabular-nums">
                  {m.value}
                </div>
              </div>
            ))}
          </div>

          <div className="rounded-2xl bg-[#F4FBF6] border border-[#C2EDD4] p-4 space-y-2 text-xs text-[#0F3B24]">
            <div className="font-extrabold text-[#136B3D] uppercase tracking-wider text-[11px]">
              Разбор приёма аутлайера
            </div>
            <p><span className="font-bold text-[#3A6A50]">Хук (0–3 сек):</span> «{post.hook_text}»</p>
            <p><span className="font-bold text-[#3A6A50]">Тема и формат:</span> {post.topic} · {post.format}</p>
            <p><span className="font-bold text-[#3A6A50]">Подача:</span> {post.delivery_style}</p>
            <p><span className="font-bold text-[#3A6A50]">Дата:</span> {formatDateShort(post.published_at)}</p>
          </div>
        </div>

        {/* Sticky Non-Clipped Footer */}
        <div className="shrink-0 px-5 sm:px-6 py-4 border-t border-[#E6F5EC] bg-white grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          <button
            type="button"
            onClick={() => {
              const target = post;
              onClose();
              onUseInStudio(target);
            }}
            className="gk-btn gk-btn-primary w-full"
          >
            <Sparkles className="w-4 h-4" />
            <span>Создать видео по этому хуку</span>
          </button>
          <a
            href={post.url}
            target="_blank"
            rel="noreferrer"
            className="gk-btn gk-btn-white w-full"
          >
            <span>Открыть оригинал</span>
            <ExternalLink className="w-3.5 h-3.5 text-[#22A861]" />
          </a>
        </div>
      </div>
    </div>
  );
};
