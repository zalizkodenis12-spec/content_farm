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
    <div className="gk-card p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="font-display text-base font-extrabold text-[#0F3B24]">
              {platformLabel(comparison.platform)}
            </h3>
            <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-[#E8F9EF] text-[#136B3D] border border-[#B8EED0]">
              {comparison.window_hours}ч
            </span>
          </div>
          <p className="text-[11.5px] font-medium text-[#4B7A60] mt-0.5 tabular-nums">
            {formatNum(comparison.total_views)} просм. · {formatNum(comparison.total_reactions)} реакций · +{comparison.total_follower_delta} подп.
          </p>
        </div>
        {comparison.winner_lift_vs_peers >= 1.5 && (
          <span className="inline-flex items-center gap-1 text-[11px] font-extrabold px-2.5 py-1 rounded-xl bg-[#34C77B] text-white tabular-nums">
            <Award className="w-3.5 h-3.5" />
            ×{comparison.winner_lift_vs_peers}
          </span>
        )}
      </div>

      {comparison.items.length === 0 ? (
        <div className="rounded-2xl bg-[#F4FBF6] border border-dashed border-[#B8EED0] p-5 text-center text-xs text-[#4B7A60]">
          Нет публикаций на площадке.
        </div>
      ) : (
        <div className="space-y-3">
          {comparison.items.map((item) => {
            const pct = Math.max(8, Math.round((item.views / maxViews) * 100));
            const isWin = Boolean(item.is_platform_winner);
            return (
              <div
                key={item.id}
                className={`rounded-2xl p-3 border ${
                  isWin ? 'bg-[#EBFBF1] border-[#7EE4AC]' : 'bg-[#F7FCF9] border-[#DCF2E4]'
                }`}
              >
                <div className="flex items-center justify-between gap-2 text-xs mb-1.5">
                  <div className="flex items-center gap-1.5 min-w-0">
                    <span className="w-5 h-5 rounded-lg bg-white border border-[#B8EED0] inline-flex items-center justify-center text-[10px] font-extrabold text-[#136B3D] shrink-0">
                      #{item.video_slot}
                    </span>
                    <span className="font-bold text-[#0F3B24] truncate">{item.video_title}</span>
                    {isWin && (
                      <span className="text-[10px] font-extrabold px-1.5 py-0.5 rounded-md bg-[#32C374] text-white shrink-0">
                        ТОП
                      </span>
                    )}
                  </div>
                  <span className="font-display font-extrabold text-[#0F3B24] tabular-nums shrink-0">
                    {formatNum(item.views)}
                  </span>
                </div>
                <div className="h-2.5 w-full rounded-full bg-white border border-[#D4EFE0] overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${
                      isWin ? 'bg-gradient-to-r from-[#32C374] to-[#6CE5A4]' : 'bg-[#A6EBC4]'
                    }`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 mt-2 text-[11px] text-[#4B7A60] tabular-nums">
                  <span>Лайки {formatNum(item.likes)} · Сохр. {formatNum(item.saves)}</span>
                  <span className="font-bold text-[#136B3D]">+{item.follower_delta} подп.</span>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
