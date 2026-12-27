import React from 'react';
import {
  BarChart3,
  Download,
  Film,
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
  { key: 'competitors', label: 'Конкуренты', icon: Radar },
  { key: 'studio', label: 'AI-Студия', icon: Film },
  { key: 'publish', label: 'Публикации', icon: Send },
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
  const authorsCount = overview?.pipeline.competitors_collected ?? 0;

  return (
    <header className="sticky top-0 z-30 w-full backdrop-blur-md bg-white/95 border-b border-[#D8F0E1]">
      <div className="w-full max-w-[1440px] mx-auto px-3 sm:px-5 lg:px-6 h-14 flex items-center justify-between gap-2 sm:gap-4">
        {/* Brand (GiftKit Signature Layout in Light Green & White) */}
        <button
          type="button"
          onClick={() => onChangeTab('overview')}
          className="flex items-center gap-2.5 min-w-0 text-left cursor-pointer shrink-0"
        >
          <div className="relative flex items-center justify-center w-9 h-9 rounded-full bg-gradient-to-br from-[#6EE7A8] to-[#34C77B] shadow-sm shrink-0 border border-[#A7ECC5]">
            <Sparkles className="w-4.5 h-4.5 text-white" />
            <span
              title="AI-агент активен"
              className="absolute -bottom-0.5 -right-0.5 w-2.5 h-2.5 rounded-full border-2 border-white bg-[#34C77B]"
            />
          </div>
          <div className="min-w-0 leading-tight">
            <div className="flex items-center gap-1.5">
              <span className="font-display font-extrabold text-[15px] tracking-tight text-[#103A24] truncate">
                MindSpace AI
              </span>
              <span className="hidden sm:inline-block text-[10px] font-bold px-1.5 py-0.5 rounded-md bg-[#E9F9EF] text-[#157343] border border-[#B8EFCF]">
                AGENT
              </span>
            </div>
            <div className="flex items-center gap-1.5 mt-0.5">
              <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#4B7A60] tabular-nums">
                <span className="text-[#21A660] font-bold">{authorsCount}</span>
                <span>авторов ·</span>
                <span className="text-[#103A24] font-bold">{pubsCount}/9</span>
                <span className="hidden sm:inline">постов</span>
              </span>
            </div>
          </div>
        </button>

        {/* Desktop Pill Navigation (Exact GiftKit Style) */}
        <nav
          aria-label="Основная навигация"
          className="hidden md:flex items-center gap-1 bg-[#F2FBF5] p-1 rounded-2xl border border-[#D8F0E1]"
        >
          {NAV_TABS.map(({ key, label, icon: Icon }) => {
            const isActive = activeTab === key;
            return (
              <button
                key={key}
                type="button"
                onClick={() => onChangeTab(key)}
                className={`relative flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-[12.5px] font-bold transition-all cursor-pointer ${
                  isActive
                    ? 'bg-white text-[#1C9956] shadow-xs border border-[#A9ECC6]'
                    : 'text-[#4B7A60] hover:text-[#103A24] hover:bg-white/70 border border-transparent'
                }`}
              >
                <Icon className={`w-4 h-4 ${isActive ? 'stroke-[2.3]' : 'stroke-[1.9]'}`} />
                <span>{label}</span>
                {key === 'publish' && pubsCount > 0 && (
                  <span className="min-w-[18px] h-[18px] px-1 flex items-center justify-center rounded-full bg-[#39C87B] text-white text-[10px] font-extrabold tabular-nums">
                    {pubsCount}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        {/* Right Controls */}
        <div className="flex items-center gap-1.5 shrink-0">
          <a
            href="/api/export/report.md"
            download="mindspace_ai_report.md"
            title="Скачать полный отчёт в Markdown"
            className="hidden sm:inline-flex items-center gap-1.5 h-8 px-3 rounded-xl mint-btn-soft text-[11.5px] font-bold"
          >
            <Download className="w-3.5 h-3.5 text-[#27AE67]" />
            <span>Отчёт</span>
          </a>
          <button
            type="button"
            disabled={autopilotBusy}
            onClick={onRunAutopilot}
            className="inline-flex items-center gap-1.5 h-8 px-3.5 rounded-xl mint-btn-primary text-[11.5px] font-extrabold cursor-pointer"
          >
            <Sparkles className="w-3.5 h-3.5" />
            <span>{autopilotBusy ? 'Запуск...' : 'Автопилот'}</span>
          </button>
        </div>
      </div>
    </header>
  );
};
