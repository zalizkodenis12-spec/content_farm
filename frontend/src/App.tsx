import React, { useCallback, useEffect, useState } from 'react';
import { api } from './api/client';
import { BottomNav } from './components/BottomNav';
import { DetailDrawer } from './components/DetailDrawer';
import { ToastAlerts } from './components/ToastAlerts';
import { TopHeader } from './components/TopHeader';
import { usePersistedState } from './hooks/usePersistedState';
import { BrowserPage } from './pages/BrowserPage';
import { CompetitorsPage } from './pages/CompetitorsPage';
import { MetricsSettingsPage } from './pages/MetricsSettingsPage';
import { OverviewPage } from './pages/OverviewPage';
import { PublishPage } from './pages/PublishPage';
import { StudioPage } from './pages/StudioPage';
import type { CompetitorPost, OverviewResponse, TabKey, ToastItem } from './types/api';

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = usePersistedState<TabKey>('active_tab', 'overview');
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [overviewLoading, setOverviewLoading] = useState(true);
  const [autopilotBusy, setAutopilotBusy] = useState(false);
  const [selectedPost, setSelectedPost] = useState<CompetitorPost | null>(null);
  const [studioSeedPost, setStudioSeedPost] = useState<CompetitorPost | null>(null);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const notify = useCallback(
    (title: string, message?: string, variant: 'info' | 'success' | 'warning' = 'info') => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [{ id, title, message, variant }, ...prev].slice(0, 2));
      window.setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.id !== id));
      }, 4200);
    },
    [],
  );

  const loadOverview = useCallback(async () => {
    try {
      const data = await api.getOverview();
      setOverview(data);
    } catch {
      // silent during boot
    } finally {
      setOverviewLoading(false);
    }
  }, []);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'auto' });
  }, [activeTab]);

  const handleRunAutopilot = async () => {
    setAutopilotBusy(true);
    notify(
      'Запущен полный цикл AI-агента',
      '52 конкурента → 3 HD видео с нейронной озвучкой → 9 постов с #CreatorSearchInsights → проверка видимости...',
      'info',
    );
    try {
      const res = await api.runFullCycle(true, true);
      await loadOverview();
      notify(
        'Полный цикл завершён!',
        `Создано ${res.videos_count} HD видео, опубликовано ${res.publications_count} постов, проверено ${res.verified_count}.`,
        'success',
      );
    } catch (e) {
      notify('Ошибка автопилота', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setAutopilotBusy(false);
    }
  };

  return (
    <div className="min-h-screen w-full bg-[#F3FBF6] flex flex-col overflow-x-clip relative">
      <ToastAlerts toasts={toasts} onDismiss={dismissToast} />

      <TopHeader
        overview={overview}
        activeTab={activeTab}
        onChangeTab={setActiveTab}
        onRunAutopilot={handleRunAutopilot}
        autopilotBusy={autopilotBusy}
      />

      <main className="flex-1 w-full max-w-[1440px] mx-auto px-3 sm:px-5 lg:px-6 pt-4 pb-8 lg:pb-12">
        {activeTab === 'overview' && (
          <OverviewPage
            overview={overview}
            loading={overviewLoading}
            autopilotBusy={autopilotBusy}
            onRunAutopilot={handleRunAutopilot}
            onNavigate={setActiveTab}
            onReload={loadOverview}
            onNotify={notify}
          />
        )}

        {activeTab === 'browser' && (
          <BrowserPage onReloadOverview={loadOverview} onNotify={notify} />
        )}

        {activeTab === 'competitors' && (
          <CompetitorsPage
            onSelectPost={setSelectedPost}
            onGoStudio={(post) => {
              if (post) setStudioSeedPost(post);
              setActiveTab('studio');
            }}
            onNotify={notify}
          />
        )}

        {activeTab === 'studio' && (
          <StudioPage
            seedPost={studioSeedPost}
            onConsumeSeedPost={() => setStudioSeedPost(null)}
            onGoPublish={() => setActiveTab('publish')}
            onReloadOverview={loadOverview}
            onNotify={notify}
          />
        )}

        {activeTab === 'publish' && (
          <PublishPage
            onReloadOverview={loadOverview}
            onGoMetrics={() => setActiveTab('metrics')}
            onGoBrowser={() => setActiveTab('browser')}
            onNotify={notify}
          />
        )}

        {activeTab === 'metrics' && (
          <MetricsSettingsPage onReloadOverview={loadOverview} onNotify={notify} />
        )}
      </main>

      <BottomNav
        activeTab={activeTab}
        onChange={setActiveTab}
        pubsCount={overview?.pipeline.publications_count ?? 0}
        chromeLive={Boolean(overview?.browser?.cdp_connected)}
      />

      <DetailDrawer
        post={selectedPost}
        onClose={() => setSelectedPost(null)}
        onUseInStudio={(post) => {
          setStudioSeedPost(post);
          setActiveTab('studio');
        }}
      />
    </div>
  );
};

export default App;
