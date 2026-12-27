import React from 'react';
import {
  BarChart3,
  Film,
  Globe,
  LayoutDashboard,
  Radar,
  Send,
} from 'lucide-react';
import type { TabKey } from '../types/api';

interface BottomNavProps {
  activeTab: TabKey;
  onChange: (tab: TabKey) => void;
  pubsCount: number;
  chromeLive: boolean;
}

const TABS: {
  key: TabKey;
  label: string;
  icon: React.FC<{ className?: string }>;
}[] = [
  { key: 'overview', label: 'Обзор', icon: LayoutDashboard },
  { key: 'browser', label: 'Chrome', icon: Globe },
  { key: 'competitors', label: 'Анализ', icon: Radar },
  { key: 'studio', label: 'Студия', icon: Film },
  { key: 'publish', label: 'Посты', icon: Send },
  { key: 'metrics', label: 'Метрики', icon: BarChart3 },
];

export const BottomNav: React.FC<BottomNavProps> = ({
  activeTab,
  onChange,
  pubsCount,
  chromeLive,
}) => {
  return (
    <nav className="lg:hidden sticky bottom-0 z-30 w-full backdrop-blur-lg bg-white/96 border-t border-[#D4EFE0] px-1.5 pt-1.5 pb-[max(0.5rem,env(safe-area-inset-bottom))]">
      <div className="max-w-[720px] mx-auto grid grid-cols-6 gap-1">
        {TABS.map(({ key, label, icon: Icon }) => {
          const isActive = activeTab === key;
          return (
            <button
              key={key}
              type="button"
              onClick={() => onChange(key)}
              className={`relative min-h-[52px] flex flex-col items-center justify-center rounded-2xl transition-all cursor-pointer focus:outline-none ${
                isActive
                  ? 'bg-[#E8F9EF] text-[#157E46] border border-[#ADEBC8]'
                  : 'text-[#528268] hover:text-[#0F3B24] hover:bg-[#F3FBF6] border border-transparent'
              }`}
            >
              <div className="relative">
                <Icon
                  className={`w-[19px] h-[19px] transition-transform ${
                    isActive ? 'scale-105 stroke-[2.3]' : 'stroke-[1.9]'
                  }`}
                />
                {key === 'browser' && chromeLive && (
                  <span className="absolute -top-0.5 -right-1.5 w-2.5 h-2.5 rounded-full bg-[#32C374] ring-2 ring-white" />
                )}
                {key === 'publish' && pubsCount > 0 && (
                  <span className="absolute -top-1.5 -right-2.5 min-w-[16px] h-[16px] px-1 inline-flex items-center justify-center rounded-full bg-[#34C77B] text-white text-[9.5px] font-extrabold tabular-nums ring-2 ring-white">
                    {pubsCount}
                  </span>
                )}
              </div>
              <span
                className={`text-[10px] mt-1 leading-none tracking-tight ${
                  isActive ? 'font-extrabold text-[#157E46]' : 'font-semibold'
                }`}
              >
                {label}
              </span>
            </button>
          );
        })}
      </div>
    </nav>
  );
};
