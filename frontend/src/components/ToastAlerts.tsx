import React from 'react';
import { CheckCircle2, Info, Sparkles, X } from 'lucide-react';
import type { ToastItem } from '../types/api';

interface ToastAlertsProps {
  toasts: ToastItem[];
  onDismiss: (id: string) => void;
}

export const ToastAlerts: React.FC<ToastAlertsProps> = ({ toasts, onDismiss }) => {
  if (toasts.length === 0) return null;

  return (
    <div className="fixed bottom-[76px] left-1/2 -translate-x-1/2 md:bottom-6 md:right-6 md:left-auto md:translate-x-0 z-50 w-[calc(100%-24px)] max-w-[420px] flex flex-col gap-2 pointer-events-none">
      {toasts.slice(0, 2).map((toast) => {
        const icon =
          toast.variant === 'success' ? (
            <CheckCircle2 className="w-4.5 h-4.5 text-[#27AE67] shrink-0" />
          ) : toast.variant === 'warning' ? (
            <Sparkles className="w-4.5 h-4.5 text-[#1F9D5A] shrink-0" />
          ) : (
            <Info className="w-4.5 h-4.5 text-[#34C77B] shrink-0" />
          );

        return (
          <div
            key={toast.id}
            className="animate-toast pointer-events-auto flex items-start gap-2.5 p-3 rounded-2xl border bg-white border-[#A9ECC6] border-l-4 border-l-[#34C77B] shadow-[0_10px_28px_rgba(31,157,90,0.16)]"
          >
            <div className="mt-0.5">{icon}</div>
            <div className="flex-1 min-w-0">
              <p className="text-xs font-extrabold leading-snug text-[#103A24]">{toast.title}</p>
              {toast.message && (
                <p className="text-[11px] text-[#3E6B52] mt-0.5 leading-snug break-words">
                  {toast.message}
                </p>
              )}
            </div>
            <button
              type="button"
              onClick={() => onDismiss(toast.id)}
              className="text-[#6C947E] hover:text-[#103A24] p-0.5 cursor-pointer"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
};
