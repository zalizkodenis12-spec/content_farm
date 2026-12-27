import React from 'react';
import {
  BarChart3,
  Download,
  Film,
  Globe,
  LayoutDashboard,
  Radar,
  Send,
  Sparkles,
} from 'lucide-react';
import type { OverviewResponse, TabKey } from '../types/api';

interface TopHeaderProps {
  overview: OverviewResponse | null;
  activeTab: TabKey;
  onChangeTab: (tab: TabKey) => void;
  onRunAutopilot: () => void;
  autopilotBusy: boolean;
}

const NAV_TABS: {
  key: TabKey;
  label: string;
  icon: React.FC<{ className?: string }>;
}[] = [
  { key: 'overview', label: 'Обзор', icon: LayoutDashboard },
  { key: 'browser', label: 'Браузер LIVE', icon: Globe },
  { key: 'competitors', label: 'Конкуренты', icon: Radar },
  { key: 'studio', label: 'Студия', icon: Film },
  { key: 'publish', label: 'Публикатор', icon: Send },
  { key: 'metrics', label: 'Метрики', icon: BarChart3 },
];

export const TopHeader: React.FC<TopHeaderProps> = ({
  overview,
  activeTab,
  onChangeTab,
  onRunAutopilot,
  autopilotBusy,
}) => {
  const pubsCount = overview?.pipeline.publications_count ?? 0;
  const chromeLive = Boolean(overview?.browser?.cdp_connected);

  return (
    <header className="sticky top-0 z-30 w-full backdrop-blur-md bg-white/95 border-b border-[#D4EFE0]">
      <div className="w-full max-w-[1440px] mx-auto px-3 sm:px-5 lg:px-6 h-16 flex items-center justify-between gap-3">
        {/* Brand */}
        <button
          type="button"
          onClick={() => onChangeTab('overview')}
          className="flex items-center gap-2 min-w-0 flex-1 md:flex-initial text-left cursor-pointer focus:outline-none"
        >
          <div className="relative flex items-center justify-center w-9 h-9 sm:w-10 sm:h-10 rounded-2xl bg-gradient-to-br from-[#6CE5A4] to-[#32C374] shadow-sm shrink-0 border border-[#9AE6BC]">
            <Sparkles className="w-4.5 h-4.5 sm:w-5 sm:h-5 text-white" />
            <span
              title={chromeLive ? 'Chrome LIVE подключён' : 'Chrome LIVE не запущен'}
              className={`absolute -bottom-0.5 -right-0.5 w-2.5 h-2.5 rounded-full border-2 border-white ${
                chromeLive ? 'bg-[#28B86A]' : 'bg-[#B7E8CC]'
              }`}
            />
          </div>
          <div className="min-w-0 leading-tight">
            <div className="flex items-center gap-1.5">
              <span className="font-display font-extrabold text-[15px] tracking-tight text-[#0F3B24] truncate">
                MindSpace AI
              </span>
              <span className="hidden sm:inline-flex items-center h-5 px-1.5 rounded-md bg-[#E8F9EF] text-[#136B3D] border border-[#B8EED0] text-[10px] font-extrabold shrink-0">
                v2 LIVE
              </span>
            </div>
            <div className="text-[11px] font-semibold text-[#4E7E64] mt-0.5 tabular-nums truncate">
              {chromeLive ? 'Chrome LIVE' : 'Playwright'} · {pubsCount}/9 постов
            </div>
          </div>
        </button>

        {/* Desktop Pill Navigation (Exact GiftKit Style) */}
        <nav
          aria-label="Основная навигация"
          className="hidden lg:flex items-center gap-1 bg-[#F3FBF6] p-1 rounded-2xl border border-[#D4EFE0]"
        >
          {NAV_TABS.map(({ key, label, icon: Icon }) => {
            const isActive = activeTab === key;
            return (
              <button
                key={key}
                type="button"
                onClick={() => onChangeTab(key)}
                className={`relative h-9 px-3.5 rounded-xl inline-flex items-center justify-center gap-1.5 text-[12.5px] font-bold leading-none whitespace-nowrap transition-all cursor-pointer focus:outline-none ${
                  isActive
                    ? 'bg-white text-[#157E46] shadow-xs border border-[#9AE6BC]'
                    : 'text-[#4E7E64] hover:text-[#0F3B24] hover:bg-white/70 border border-transparent'
                }`}
              >
                <Icon className={`w-4 h-4 shrink-0 ${isActive ? 'stroke-[2.3]' : 'stroke-[1.9]'}`} />
                <span>{label}</span>
                {key === 'browser' && chromeLive && (
                  <span className="w-2 h-2 rounded-full bg-[#32C374]" />
                )}
                {key === 'publish' && pubsCount > 0 && (
                  <span className="min-w-[18px] h-[18px] px-1 inline-flex items-center justify-center rounded-full bg-[#34C77B] text-white text-[10px] font-extrabold tabular-nums">
                    {pubsCount}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        {/* Right Controls — Perfectly Uniform Heights */}
        <div className="flex items-center gap-2 shrink-0">
          <a
            href="/api/export/report.md"
            download="mindspace_ai_report.md"
            className="hidden sm:inline-flex gk-btn gk-btn-sm gk-btn-white"
          >
            <Download className="w-3.5 h-3.5 text-[#22A861]" />
            <span>Отчёт</span>
          </a>
          <button
            type="button"
            disabled={autopilotBusy}
            onClick={onRunAutopilot}
            className="gk-btn gk-btn-sm gk-btn-primary"
          >
            <Sparkles className="w-3.5 h-3.5" />
            <span>{autopilotBusy ? 'Работаю...' : 'Автопилот'}</span>
          </button>
        </div>
      </div>
    </header>
  );
};
