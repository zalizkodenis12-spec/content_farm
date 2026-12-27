import React from 'react';
import { Award } from 'lucide-react';
import type { PlatformComparison } from '../types/api';
import { formatNum, platformLabel } from '../utils/format';

interface ComparisonChartProps {
  comparison: PlatformComparison;
}

export const ComparisonChart: React.FC<ComparisonChartProps> = ({ comparison }) => {
  const maxViews = Math.max(...comparison.items.map((i) => i.views), 1);

  return (
    <div className="mint-card rounded-3xl p-4 sm:p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="font-display text-sm sm:text-base font-extrabold text-[#103A24]">
              {platformLabel(comparison.platform)}
            </h3>
            <span className="text-[10.5px] font-bold px-2 py-0.5 rounded-full bg-[#E9F9EF] text-[#157343] border border-[#BCEAD0]">
              Окно: {comparison.window_hours}ч
            </span>
          </div>
          <p className="text-[11px] font-medium text-[#4B7A60] mt-0.5 tabular-nums">
            Всего: {formatNum(comparison.total_views)} просм. · {formatNum(comparison.total_reactions)} реакций · +{comparison.total_follower_delta} подп.
          </p>
        </div>
        {comparison.winner_lift_vs_peers >= 1.5 && (
          <span className="inline-flex items-center gap-1 text-[11px] font-extrabold px-2.5 py-1 rounded-xl bg-[#39C87B] text-white tabular-nums">
            <Award className="w-3.5 h-3.5" />
            Лидер ×{comparison.winner_lift_vs_peers}
          </span>
        )}
      </div>

      {comparison.items.length === 0 ? (
        <div className="rounded-2xl bg-[#F4FBF6] border border-dashed border-[#BCEAD0] p-5 text-center text-xs text-[#4B7A60]">
          Нет публикаций на этой площадке — запустите публикацию во вкладке «Публикации».
        </div>
      ) : (
        <div className="space-y-3">
          {comparison.items.map((item) => {
            const pct = Math.max(8, Math.round((item.views / maxViews) * 100));
            const isWin = Boolean(item.is_platform_winner);
            return (
              <div
                key={item.id}
                className={`rounded-2xl p-3 border transition-colors ${
                  isWin
                    ? 'bg-[#EBFBF1] border-[#7EE4AC]'
                    : 'bg-[#F8FDF9] border-[#E0F3E7]'
                }`}
              >
                <div className="flex items-center justify-between gap-2 text-xs mb-1.5">
                  <div className="flex items-center gap-1.5 min-w-0">
                    <span className="w-5 h-5 rounded-lg bg-white border border-[#BCEAD0] flex items-center justify-center text-[10px] font-extrabold text-[#157343] shrink-0">
                      #{item.video_slot}
                    </span>
                    <span className="font-bold text-[#103A24] truncate">{item.video_title}</span>
                    {isWin && (
                      <span className="text-[10px] font-extrabold px-1.5 py-0.5 rounded-md bg-[#34C77B] text-white shrink-0">
                        ТОП
                      </span>
                    )}
                  </div>
                  <span className="font-display font-extrabold text-[#103A24] tabular-nums shrink-0">
                    {formatNum(item.views)}
                  </span>
                </div>

                <div className="h-2.5 w-full rounded-full bg-white border border-[#D8F0E1] overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${
                      isWin
                        ? 'bg-gradient-to-r from-[#34C77B] to-[#6EE7A8]'
                        : 'bg-[#A6EBC4]'
                    }`}
                    style={{ width: `${pct}%` }}
                  />
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 mt-2 text-[11px] text-[#4B7A60] tabular-nums">
                  <span>
                    Лайки {formatNum(item.likes)} · Комм. {formatNum(item.comments)} · Сохр. {formatNum(item.saves)}
                  </span>
                  <span className="font-bold text-[#157343]">
                    +{item.follower_delta} подп. · досмотр {item.completion_rate}%
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
