import { ExternalLink, MapPin, Store, X } from 'lucide-react';
import type { DealsMeta } from '../types';
import { formatRelativeTime } from '../utils/format';

interface ShopsModalProps {
  meta: DealsMeta;
  onClose: () => void;
}

export function ShopsModal({ meta, onClose }: ShopsModalProps) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 p-4 backdrop-blur-xs"
      onClick={onClose}
    >
      <div
        className="max-h-[88vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-900"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="sticky top-0 flex items-center justify-between border-b border-slate-200 bg-white px-5 py-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center gap-2.5">
            <Store className="h-5 w-5 text-sky-600" />
            <div>
              <h2 className="text-base font-bold text-slate-900 dark:text-white">
                Tracked Canadian Ski &amp; Snowboard Shops
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                100% Canadian retailers · CAD pricing · Updated {formatRelativeTime(meta.scraped_at)}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-4 p-5">
          <div className="rounded-xl border border-sky-200 bg-sky-50/70 p-3.5 text-xs leading-relaxed text-sky-900 dark:border-sky-900 dark:bg-sky-950/40 dark:text-sky-200">
            <strong>How it works:</strong> Every night, a scheduled GitHub Actions workflow fetches live inventory and sale pricing directly from independent Canadian ski, snowboard, and backcountry shops, updates daily price history, and rebuilds this static GitHub Pages app.
          </div>

          <div className="grid gap-2.5 sm:grid-cols-2">
            {meta.retailers.map((r) => (
              <a
                key={r.id}
                href={r.url}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center justify-between rounded-xl border border-slate-200 p-3 transition hover:border-sky-400 hover:bg-slate-50 dark:border-slate-800 dark:hover:border-sky-600 dark:hover:bg-slate-800/50"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <span className="truncate text-sm font-bold text-slate-900 dark:text-white">
                      {r.name}
                    </span>
                    <ExternalLink className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                  </div>
                  <div className="mt-0.5 flex items-center gap-1 text-xs text-slate-500 dark:text-slate-400">
                    <MapPin className="h-3 w-3" />
                    {r.city}, {r.province}
                  </div>
                </div>
                <div className="text-right">
                  <div className="font-mono text-sm font-bold text-sky-600 dark:text-sky-400">
                    {r.count}
                  </div>
                  <div className="text-[10px] text-slate-400">deals</div>
                </div>
              </a>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
