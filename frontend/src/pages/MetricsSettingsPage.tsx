import React, { useCallback, useEffect, useState } from 'react';
import {
  Award,
  BarChart3,
  ClipboardCheck,
  Copy,
  Download,
  FileSpreadsheet,
  Loader2,
  Plus,
  Presentation,
  Save,
  SlidersHorizontal,
  Trash2,
} from 'lucide-react';
import { api } from '../api/client';
import { ComparisonChart } from '../components/ComparisonChart';
import { usePersistedState } from '../hooks/usePersistedState';
import type {
  InterimReportItem,
  MetricsSummaryResponse,
  OutreachEntryItem,
  PublicationItem,
  SettingsResponse,
} from '../types/api';
import { formatDateShort, formatNum, platformShort, statusLabel } from '../utils/format';

interface MetricsSettingsPageProps {
  onReloadOverview: () => void;
  onNotify: (title: string, message?: string, variant?: 'info' | 'success' | 'warning') => void;
}

export const MetricsSettingsPage: React.FC<MetricsSettingsPageProps> = ({
  onReloadOverview,
  onNotify,
}) => {
  const [metrics, setMetrics] = useState<MetricsSummaryResponse | null>(null);
  const [settings, setSettings] = useState<SettingsResponse | null>(null);
  const [reports, setReports] = useState<InterimReportItem[]>([]);
  const [outreach, setOutreach] = useState<OutreachEntryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [savingSettings, setSavingSettings] = useState(false);

  // Persisted 2-hour report draft (never lost on reload!)
  const [repType, setRepType] = usePersistedState<'started' | 'checkpoint_2h' | 'finished'>('rep_type', 'checkpoint_2h');
  const [repDone, setRepDone] = usePersistedState('rep_done', 'Собраны 52 конкурента, выявлены аутлайеры, отрендерены 3 HD-ролика с озвучкой и субтитрами.');
  const [repResult, setRepResult] = usePersistedState('rep_result', 'Опубликовано 9 постов на TikTok/Instagram/YouTube, зафиксированы метрики и суперрезультат.');
  const [repInProgress, setRepInProgress] = usePersistedState('rep_inprog', 'Финальная проверка видимости и загрузка Excel на Google Диск.');
  const [driveUrl, setDriveUrl] = usePersistedState('rep_drive_url', '');
  const [savingRep, setSavingRep] = useState(false);

  // Outreach quick-add for unified 4-tab Excel (WhatsApp / Facebook / Real Estate)
  const [outChannel, setOutChannel] = usePersistedState<'whatsapp' | 'facebook' | 'real_estate'>('out_ch', 'whatsapp');
  const [outName, setOutName] = useState('');
  const [outContact, setOutContact] = useState('');
  const [outStatus, setOutStatus] = useState('Отправлено');
  const [outProof, setOutProof] = useState('');
  const [outReason, setOutReason] = useState('');

  const [editingPub, setEditingPub] = useState<PublicationItem | null>(null);
  const [mViews, setMViews] = useState(0);
  const [mLikes, setMLikes] = useState(0);
  const [mComments, setMComments] = useState(0);
  const [mShares, setMShares] = useState(0);
  const [mSaves, setMSaves] = useState(0);
  const [mFollowers, setMFollowers] = useState(0);
  const [mComp, setMComp] = useState(65);
  const [savingMetric, setSavingMetric] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [m, s, r, o] = await Promise.all([
        api.getMetricsSummary(),
        api.getSettings(),
        api.getInterimReports(),
        api.getOutreach('all'),
      ]);
      setMetrics(m);
      setSettings(s);
      setReports(r);
      setOutreach(o);
    } catch (e) {
      onNotify('Ошибка загрузки метрик', e instanceof Error ? e.message : '', 'warning');
    } finally {
      setLoading(false);
    }
  }, [onNotify]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const openMetricEditor = (p: PublicationItem) => {
    setEditingPub(p);
    setMViews(p.views);
    setMLikes(p.likes);
    setMComments(p.comments);
    setMShares(p.shares);
    setMSaves(p.saves);
    setMFollowers(p.follower_delta);
    setMComp(p.completion_rate);
  };

  const saveMetrics = async () => {
    if (!editingPub) return;
    setSavingMetric(true);
    try {
      await api.updatePublicationMetrics(editingPub.id, {
        views: Number(mViews) || 0,
        likes: Number(mLikes) || 0,
        comments: Number(mComments) || 0,
        shares: Number(mShares) || 0,
        saves: Number(mSaves) || 0,
        follower_delta: Number(mFollowers) || 0,
        completion_rate: Number(mComp) || 0,
        window_hours: metrics?.window_hours || 48,
      });
      setEditingPub(null);
      await loadAll();
      onReloadOverview();
      onNotify('Замер метрик зафиксирован', 'Сравнение, Excel и презентация обновлены.', 'success');
    } finally {
      setSavingMetric(false);
    }
  };

  const handleAddInterimReport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!repDone.trim()) return;
    setSavingRep(true);
    try {
      await api.createInterimReport({
        report_type: repType,
        done_summary: repDone.trim(),
        result_summary: repResult.trim(),
        in_progress: repInProgress.trim(),
        drive_sheet_url: driveUrl.trim(),
      });
      await loadAll();
      onNotify('Промежуточный отчёт сохранён', 'Добавлен в таблицу и попадёт в Excel для Google Диска.', 'success');
    } finally {
      setSavingRep(false);
    }
  };

  const copyChatMessage = (r: InterimReportItem) => {
    const header =
      r.report_type === 'started'
        ? 'Приступил к работе'
        : r.report_type === 'finished'
          ? 'Закончил задание'
          : 'Промежуточный отчёт (2 часа)';
    const msg = `${header}\n• Сделано: ${r.done_summary}\n• Результат: ${r.result_summary || '—'}\n• В работе: ${r.in_progress || '—'}\n• Таблица Google Диск: ${r.drive_sheet_url || driveUrl || '[вставьте ссылку]'}`;
    navigator.clipboard?.writeText(msg).catch(() => {});
    onNotify('Текст отчёта скопирован', 'Можно сразу отправить заказчику в чат.', 'success');
  };

  const handleAddOutreach = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!outName.trim()) return;
    await api.createOutreach({
      channel: outChannel,
      name: outName.trim(),
      contact_or_url: outContact.trim(),
      status: outStatus,
      reply_or_proof: outProof.trim(),
      reason_if_not_sent: outReason.trim(),
    });
    setOutName('');
    setOutContact('');
    setOutProof('');
    setOutReason('');
    await loadAll();
    onNotify('Запись добавлена в таблицу', 'Вкладка в Excel для Google Диска обновлена.', 'success');
  };

  const saveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!settings) return;
    setSavingSettings(true);
    try {
      const saved = await api.updateSettings(settings);
      setSettings(saved);
      await loadAll();
      onReloadOverview();
      onNotify('Настройки сохранены', 'Параметры Playwright, буста и API обновлены.', 'success');
    } finally {
      setSavingSettings(false);
    }
  };

  if (loading) {
    return (
      <div className="gk-card p-10 flex items-center justify-center gap-2 text-sm font-bold text-[#3A6A50]">
        <Loader2 className="w-4 h-4 animate-spin text-[#32C374]" />
        <span>Загружаем метрики, отчёты и настройки...</span>
      </div>
    );
  }

  const allItems = metrics?.platform_comparisons.flatMap((pc) => pc.items) || [];

  return (
    <div className="space-y-5">
      {/* Super-Result & Exports Hero */}
      <section className="gk-hero rounded-3xl p-5 sm:p-7 text-white space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 h-7 px-3 rounded-full bg-white/20 text-[11px] font-extrabold uppercase">
            <Award className="w-3.5 h-3.5" />
            <span>{metrics?.super_result.achieved ? 'Суперрезультат зафиксирован' : 'Мониторинг суперрезультата'}</span>
          </span>
          <span className="h-7 px-3 rounded-full bg-white/20 inline-flex items-center text-[11px] font-bold tabular-nums">
            Замер: {formatDateShort(metrics?.measured_at)} · окно {metrics?.window_hours}ч
          </span>
        </div>

        <h1 className="font-display text-lg sm:text-2xl font-extrabold leading-snug">
          {metrics?.super_result.headline}
        </h1>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {[
            { label: 'Всего просмотров', val: formatNum(metrics?.total_views) },
            { label: 'Реакции (лайк/сохр)', val: formatNum(metrics?.total_reactions) },
            { label: 'Прирост подписчиков', val: `+${formatNum(metrics?.total_follower_delta)}` },
            { label: 'Публикаций', val: `${metrics?.total_publications ?? 0} / 9` },
          ].map((k) => (
            <div key={k.label} className="rounded-2xl bg-white/18 backdrop-blur-xs border border-white/25 p-3.5">
              <div className="text-[11px] font-bold text-white/90">{k.label}</div>
              <div className="font-display text-xl font-extrabold tabular-nums mt-0.5">{k.val}</div>
            </div>
          ))}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:flex items-center gap-2.5">
          <a
            href="/api/export/report.xlsx"
            download="MindSpace_AI_GoogleDrive_Report.xlsx"
            className="gk-btn bg-white text-[#136B3D] hover:bg-[#F3FBF6] border border-white shadow-sm"
          >
            <FileSpreadsheet className="w-4 h-4" />
            <span>Excel для Google Диска (6 вкладок .xlsx)</span>
          </a>
          <a
            href="/api/export/presentation.html"
            target="_blank"
            rel="noreferrer"
            className="gk-btn bg-white text-[#136B3D] hover:bg-[#F3FBF6] border border-white shadow-sm"
          >
            <Presentation className="w-4 h-4" />
            <span>Презентация для сдачи (7 слайдов / PDF)</span>
          </a>
          <a
            href="/api/export/report.md"
            download="mindspace_ai_report.md"
            className="gk-btn bg-white/20 hover:bg-white/30 border border-white/40 text-white"
          >
            <Download className="w-4 h-4" />
            <span>Markdown</span>
          </a>
          <a
            href="/api/export/report.json"
            download="mindspace_ai_report.json"
            className="gk-btn bg-white/20 hover:bg-white/30 border border-white/40 text-white"
          >
            <Download className="w-4 h-4" />
            <span>JSON</span>
          </a>
        </div>
      </section>

      {/* Platform Comparison Charts */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {(metrics?.platform_comparisons || []).map((comp) => (
          <ComparisonChart key={comp.platform} comparison={comp} />
        ))}
      </section>

      {/* 2-Hour Interim Reports & Unified Google Drive Sheet Builder */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <form onSubmit={handleAddInterimReport} className="lg:col-span-6 gk-card p-5 space-y-3.5">
          <div>
            <h2 className="font-display text-base font-extrabold text-[#0F3B24] flex items-center gap-2">
              <ClipboardCheck className="w-4.5 h-4.5 text-[#22A861]" />
              <span>Промежуточные отчёты (каждые 2 часа)</span>
            </h2>
            <p className="text-xs text-[#4B7A60]">
              Фиксируйте «Приступил к работе», отчёты каждые 2 часа и «Закончил задание» — они автоматически сохраняются в Excel и копируются для чата заказчика.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <select value={repType} onChange={(e) => setRepType(e.target.value as 'started' | 'checkpoint_2h' | 'finished')} className="gk-select">
              <option value="started">Приступил к работе</option>
              <option value="checkpoint_2h">Промежуточный отчёт (2ч)</option>
              <option value="finished">Закончил задание</option>
            </select>
            <input
              value={driveUrl}
              onChange={(e) => setDriveUrl(e.target.value)}
              placeholder="Ссылка на таблицу Google Диск..."
              className="gk-input"
            />
          </div>

          <textarea rows={2} value={repDone} onChange={(e) => setRepDone(e.target.value)} placeholder="Что сделано за период..." className="gk-textarea" />
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <input value={repResult} onChange={(e) => setRepResult(e.target.value)} placeholder="Какой результат получили..." className="gk-input" />
            <input value={repInProgress} onChange={(e) => setRepInProgress(e.target.value)} placeholder="Какие задачи ещё в работе..." className="gk-input" />
          </div>

          <button type="submit" disabled={savingRep} className="gk-btn gk-btn-primary w-full">
            <Plus className="w-4 h-4" />
            <span>{savingRep ? 'Сохраняю...' : 'Зафиксировать отчёт в таблице'}</span>
          </button>

          <div className="space-y-2 pt-2 border-t border-[#E6F5EC] max-h-56 overflow-y-auto">
            {reports.map((r) => (
              <div key={r.id} className="rounded-2xl bg-[#F4FBF6] border border-[#DCF2E4] p-3 space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-extrabold text-[#136B3D]">{statusLabel(r.report_type)}</span>
                  <div className="flex items-center gap-2">
                    <span className="text-[10.5px] text-[#66917A] tabular-nums">{formatDateShort(r.created_at)}</span>
                    <button type="button" onClick={() => copyChatMessage(r)} className="gk-btn gk-btn-sm gk-btn-white px-2.5">
                      <Copy className="w-3 h-3 text-[#22A861]" />
                      <span>В чат</span>
                    </button>
                  </div>
                </div>
                <p className="text-xs font-semibold text-[#0F3B24]">{r.done_summary}</p>
              </div>
            ))}
          </div>
        </form>

        {/* Unified 4-Tab Excel Outreach Tracker (WhatsApp / Facebook / Real Estate) */}
        <form onSubmit={handleAddOutreach} className="lg:col-span-6 gk-card p-5 space-y-3.5">
          <div>
            <h2 className="font-display text-base font-extrabold text-[#0F3B24] flex items-center gap-2">
              <FileSpreadsheet className="w-4.5 h-4.5 text-[#22A861]" />
              <span>Вкладки Excel: WhatsApp · Facebook · Недвижимость</span>
            </h2>
            <p className="text-xs text-[#4B7A60]">
              Добавляйте контакты агентств, группы Facebook и площадки недвижимости — всё автоматически сводится в единый файл Excel для Google Диска.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <select value={outChannel} onChange={(e) => setOutChannel(e.target.value as 'whatsapp' | 'facebook' | 'real_estate')} className="gk-select">
              <option value="whatsapp">Вкладка: WhatsApp</option>
              <option value="facebook">Вкладка: Facebook</option>
              <option value="real_estate">Вкладка: Сайты недвижимости</option>
            </select>
            <select value={outStatus} onChange={(e) => setOutStatus(e.target.value)} className="gk-select">
              <option value="Отправлено">Отправлено</option>
              <option value="Опубликовано">Опубликовано</option>
              <option value="Ожидает модерации">Ожидает модерации</option>
              <option value="Не отправлено">Не отправлено</option>
            </select>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <input value={outName} onChange={(e) => setOutName(e.target.value)} placeholder="Агентство / Группа / Площадка" className="gk-input" />
            <input value={outContact} onChange={(e) => setOutContact(e.target.value)} placeholder="Контакт или ссылка" className="gk-input" />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <input value={outProof} onChange={(e) => setOutProof(e.target.value)} placeholder="Ответ / Подтверждение" className="gk-input" />
            <input value={outReason} onChange={(e) => setOutReason(e.target.value)} placeholder="Причина (если не отправлено)" className="gk-input" />
          </div>

          <button type="submit" className="gk-btn gk-btn-tint w-full">
            <Plus className="w-4 h-4" />
            <span>Добавить строку в единый Excel</span>
          </button>

          <div className="space-y-1.5 pt-2 border-t border-[#E6F5EC] max-h-56 overflow-y-auto">
            {outreach.length === 0 ? (
              <p className="text-xs text-[#5A856D]">Пока пусто — можно добавить реальные контакты или выгрузить Excel с готовыми шаблонами вкладок.</p>
            ) : (
              outreach.map((o) => (
                <div key={o.id} className="flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-[#F4FBF6] border border-[#DCF2E4] text-xs">
                  <div className="min-w-0">
                    <span className="font-extrabold text-[#136B3D] uppercase text-[10px] mr-1.5">{o.channel}</span>
                    <span className="font-bold text-[#0F3B24]">{o.name}</span>
                    <span className="text-[#4B7A60] ml-1.5">· {o.status}</span>
                  </div>
                  <button
                    type="button"
                    onClick={async () => {
                      await api.deleteOutreach(o.id);
                      await loadAll();
                    }}
                    className="text-[#5A856D] hover:text-[#0F3B24] cursor-pointer"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))
            )}
          </div>
        </form>
      </section>

      {/* Metrics Table */}
      <section className="gk-card p-5 space-y-3.5">
        <div>
          <h2 className="font-display text-base font-extrabold text-[#0F3B24] flex items-center gap-2">
            <BarChart3 className="w-4.5 h-4.5 text-[#22A861]" />
            <span>Журнал замеров по публикациям</span>
          </h2>
          <p className="text-xs text-[#4B7A60]">
            Сравнение роликов на одной площадке за одинаковый период ({metrics?.window_hours}ч). Нажмите «Замер» для ввода свежих данных.
          </p>
        </div>

        {allItems.length === 0 ? (
          <p className="text-xs text-[#5A856D] py-4 text-center">Запустите публикации во вкладке «Публикатор».</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#D4EFE0] text-[10.5px] uppercase text-[#5A856D]">
                  <th className="py-2.5 pr-3 font-extrabold">Площадка</th>
                  <th className="py-2.5 pr-3 font-extrabold">Видео</th>
                  <th className="py-2.5 pr-3 font-extrabold text-right">Просмотры</th>
                  <th className="py-2.5 pr-3 font-extrabold text-right">Реакции</th>
                  <th className="py-2.5 pr-3 font-extrabold text-right">Подп.</th>
                  <th className="py-2.5 pr-3 font-extrabold text-right">Дата замера</th>
                  <th className="py-2.5 text-right font-extrabold">Замер</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EAF7EF]">
                {allItems.map((it) => (
                  <tr key={it.id} className="hover:bg-[#F4FBF6]">
                    <td className="py-2.5 pr-3 font-extrabold text-[#136B3D]">{platformShort(it.platform)}</td>
                    <td className="py-2.5 pr-3 font-bold text-[#0F3B24] max-w-[240px] truncate">
                      #{it.video_slot} {it.video_title}
                    </td>
                    <td className="py-2.5 pr-3 text-right font-extrabold tabular-nums text-[#0F3B24]">
                      {formatNum(it.views)}
                    </td>
                    <td className="py-2.5 pr-3 text-right font-semibold tabular-nums text-[#3A6A50]">
                      {formatNum(it.likes + it.comments + it.shares + it.saves)}
                    </td>
                    <td className="py-2.5 pr-3 text-right font-extrabold tabular-nums text-[#17874C]">
                      +{it.follower_delta}
                    </td>
                    <td className="py-2.5 pr-3 text-right text-[11px] text-[#5A856D] tabular-nums">
                      {formatDateShort(it.measured_at)}
                    </td>
                    <td className="py-2.5 text-right">
                      <button type="button" onClick={() => openMetricEditor(it)} className="gk-btn gk-btn-sm gk-btn-white">
                        Замер
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Inline Metric Update Modal */}
      {editingPub && (
        <div
          className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-[#0F3B24]/30 backdrop-blur-xs p-0 sm:p-4"
          onClick={() => setEditingPub(null)}
        >
          <div
            className="animate-sheet-up w-full sm:max-w-md bg-white rounded-t-3xl sm:rounded-3xl border border-[#C2EDD4] shadow-2xl p-5 space-y-4"
            onClick={(e) => e.stopPropagation()}
          >
            <div>
              <h3 className="font-display text-base font-extrabold text-[#0F3B24]">
                Зафиксировать замер · {platformShort(editingPub.platform)}
              </h3>
              <p className="text-xs text-[#4B7A60] mt-0.5">
                Видео #{editingPub.video_slot}: {editingPub.video_title}
              </p>
            </div>
            <div className="grid grid-cols-2 gap-3">
              {[
                { label: 'Просмотры', val: mViews, set: setMViews },
                { label: 'Прирост подписчиков', val: mFollowers, set: setMFollowers },
                { label: 'Лайки', val: mLikes, set: setMLikes },
                { label: 'Комментарии', val: mComments, set: setMComments },
                { label: 'Репосты', val: mShares, set: setMShares },
                { label: 'Сохранения', val: mSaves, set: setMSaves },
                { label: 'Досмотр (%)', val: mComp, set: setMComp },
              ].map((f) => (
                <label key={f.label} className="block space-y-1">
                  <span className="text-[11px] font-bold text-[#3A6A50]">{f.label}</span>
                  <input type="number" value={f.val} onChange={(e) => f.set(Number(e.target.value))} className="gk-input tabular-nums" />
                </label>
              ))}
            </div>
            <div className="grid grid-cols-2 gap-2.5 pt-1">
              <button type="button" disabled={savingMetric} onClick={saveMetrics} className="gk-btn gk-btn-primary w-full">
                {savingMetric ? 'Сохранение...' : 'Сохранить'}
              </button>
              <button type="button" onClick={() => setEditingPub(null)} className="gk-btn gk-btn-white w-full">
                Отмена
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Settings Form */}
      {settings && (
        <form onSubmit={saveSettings} className="gk-card p-5 sm:p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-base font-extrabold text-[#0F3B24] flex items-center gap-2">
                <SlidersHorizontal className="w-4.5 h-4.5 text-[#22A861]" />
                <span>Настройки Playwright, буста и API</span>
              </h2>
              <p className="text-xs text-[#4B7A60]">
                Параметры Chrome CDP, буст-тегов, Gemini/Veo, OpenAI и официальных API площадок.
              </p>
            </div>
            <label className="inline-flex items-center gap-2 h-10 px-4 rounded-2xl bg-[#F4FBF6] border border-[#C2EDD4] cursor-pointer">
              <input
                type="checkbox"
                checked={settings.dry_run}
                onChange={(e) => setSettings({ ...settings, dry_run: e.target.checked })}
                className="accent-[#32C374] w-4 h-4"
              />
              <span className="text-xs font-extrabold text-[#0F3B24]">Sandbox / Dry-Run</span>
            </label>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
            <label className="block space-y-1.5">
              <span className="text-xs font-bold text-[#3A6A50]">Chrome CDP URL</span>
              <input value={settings.cdp_url} onChange={(e) => setSettings({ ...settings, cdp_url: e.target.value })} className="gk-input" />
            </label>
            <label className="block space-y-1.5">
              <span className="text-xs font-bold text-[#3A6A50]">Буст-тег TikTok</span>
              <input value={settings.tiktok_boost_tag} onChange={(e) => setSettings({ ...settings, tiktok_boost_tag: e.target.value })} className="gk-input" />
            </label>
            <label className="block space-y-1.5">
              <span className="text-xs font-bold text-[#3A6A50]">Порог аутлайера (×медиана)</span>
              <input type="number" step="0.1" value={settings.outlier_threshold} onChange={(e) => setSettings({ ...settings, outlier_threshold: Number(e.target.value) })} className="gk-input tabular-nums" />
            </label>
            <label className="block space-y-1.5">
              <span className="text-xs font-bold text-[#3A6A50]">Gemini / Veo API Key</span>
              <input type="password" value={settings.gemini_api_key} onChange={(e) => setSettings({ ...settings, gemini_api_key: e.target.value })} placeholder="AIza..." className="gk-input" />
            </label>
            <label className="block space-y-1.5">
              <span className="text-xs font-bold text-[#3A6A50]">OpenAI API Key</span>
              <input type="password" value={settings.openai_api_key} onChange={(e) => setSettings({ ...settings, openai_api_key: e.target.value })} placeholder="sk-..." className="gk-input" />
            </label>
            <label className="block space-y-1.5">
              <span className="text-xs font-bold text-[#3A6A50]">Make / n8n Publish Webhook</span>
              <input value={settings.publish_webhook_url} onChange={(e) => setSettings({ ...settings, publish_webhook_url: e.target.value })} placeholder="https://hook.eu2.make.com/..." className="gk-input" />
            </label>
          </div>

          <div className="flex justify-end pt-1">
            <button type="submit" disabled={savingSettings} className="gk-btn gk-btn-primary w-full sm:w-auto">
              <Save className="w-4 h-4" />
              <span>{savingSettings ? 'Сохранение...' : 'Сохранить настройки'}</span>
            </button>
          </div>
        </form>
      )}
    </div>
  );
};
