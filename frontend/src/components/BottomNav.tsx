import React from 'react';
import {
  BarChart3,
  Film,
  LayoutDashboard,
  Radar,
  Send,
} from 'lucide-react';
import type { TabKey } from '../types/api';

interface BottomNavProps {
  activeTab: TabKey;
  onChange: (tab: TabKey) => void;
  pubsCount: number;
}

const TABS: {
  key: TabKey;
  label: string;
  icon: React.FC<{ className?: string }>;
}[] = [
  { key: 'overview', label: 'Обзор', icon: LayoutDashboard },
  { key: 'competitors', label: 'Конкуренты', icon: Radar },
  { key: 'studio', label: 'Студия', icon: Film },
  { key: 'publish', label: 'Посты', icon: Send },
  { key: 'metrics', label: 'Метрики', icon: BarChart3 },
];

export const BottomNav: React.FC<BottomNavProps> = ({ activeTab, onChange, pubsCount }) => {
  return (
    <nav className="md:hidden sticky bottom-0 z-30 w-full backdrop-blur-lg bg-white/95 border-t border-[#D8F0E1] px-2 pt-1.5 pb-[max(0.5rem,env(safe-area-inset-bottom))]">
      <div className="max-w-[640px] mx-auto grid grid-cols-5 gap-1">
        {TABS.map(({ key, label, icon: Icon }) => {
          const isActive = activeTab === key;
          return (
            <button
              key={key}
              type="button"
              onClick={() => onChange(key)}
              className={`relative flex flex-col items-center justify-center py-1.5 rounded-2xl transition-all cursor-pointer ${
                isActive
                  ? 'bg-[#E9F9EF] text-[#1C9956]'
                  : 'text-[#5A856D] hover:text-[#103A24] hover:bg-[#F4FBF6]'
              }`}
            >
              <div className="relative">
                <Icon
                  className={`w-[20px] h-[20px] transition-transform ${
                    isActive ? 'scale-105 stroke-[2.3]' : 'stroke-[1.9]'
                  }`}
                />
                {key === 'publish' && pubsCount > 0 && (
                  <span className="absolute -top-1.5 -right-2.5 min-w-[16px] h-[16px] px-1 flex items-center justify-center rounded-full bg-[#39C87B] text-white text-[10px] font-extrabold tabular-nums shadow-sm ring-2 ring-white">
                    {pubsCount}
                  </span>
                )}
              </div>
              <span
                className={`text-[10px] mt-1 leading-none tracking-tight ${
                  isActive ? 'font-extrabold text-[#1C9956]' : 'font-semibold'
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
