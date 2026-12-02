import React from 'react';
import { Globe, RefreshCw } from 'lucide-react';
import type { EventWithMatch } from '../types';
import { EventCard } from './EventCard';

interface Props {
  events: EventWithMatch[];
  loading: boolean;
  syncing?: boolean;
  onlineMode?: boolean;
  modeFilter: string;
  hideConflicts: boolean;
  bestPickOnly: boolean;
  soloOnly: boolean;
  activeEventId?: string;
  onModeChange: (mode: string) => void;
  onHideConflictsChange: (hide: boolean) => void;
  onBestPickOnlyChange: (bestOnly: boolean) => void;
  onSoloOnlyChange: (soloOnly: boolean) => void;
  onSyncLive: () => void;
  onRecompute: () => void;
  onApply: (eventId: string, simulateCaptcha?: boolean) => void;
}

export const EventFeed: React.FC<Props> = ({
  events,
  loading,
  syncing = false,
  onlineMode = false,
  modeFilter,
  hideConflicts,
  bestPickOnly,
  soloOnly,
  activeEventId,
  onModeChange,
  onHideConflictsChange,
  onBestPickOnlyChange,
  onSoloOnlyChange,
  onSyncLive,
  onRecompute,
  onApply,
}) => {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-xl p-3">
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={modeFilter}
            onChange={(e) => onModeChange(e.target.value)}
            className="rounded-lg bg-zinc-50 dark:bg-zinc-950 border border-zinc-300 dark:border-zinc-700 px-2.5 py-1.5 text-xs text-zinc-800 dark:text-zinc-200"
          >
            <option value="any">All Modes</option>
            <option value="online">Online</option>
            <option value="hybrid">Hybrid</option>
            <option value="in-person">In-Person</option>
          </select>

          <label className="inline-flex items-center gap-1.5 text-xs text-emerald-700 dark:text-emerald-300 cursor-pointer select-none px-2">
            <input
              type="checkbox"
              checked={soloOnly}
              onChange={(e) => onSoloOnlyChange(e.target.checked)}
              className="rounded border-zinc-400 dark:border-zinc-600"
            />
            Solo-Eligible Only
          </label>

          <label className="inline-flex items-center gap-1.5 text-xs text-zinc-700 dark:text-zinc-300 cursor-pointer select-none px-2">
            <input
              type="checkbox"
              checked={hideConflicts}
              onChange={(e) => onHideConflictsChange(e.target.checked)}
              className="rounded border-zinc-400 dark:border-zinc-600"
            />
            Hide Conflicts
          </label>

          <label className="inline-flex items-center gap-1.5 text-xs text-amber-700 dark:text-amber-200 cursor-pointer select-none px-2">
            <input
              type="checkbox"
              checked={bestPickOnly}
              onChange={(e) => onBestPickOnlyChange(e.target.checked)}
              className="rounded border-zinc-400 dark:border-zinc-600"
            />
            Best Prize/Perks Per Slot
          </label>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onSyncLive}
            disabled={loading || syncing || !onlineMode}
            title={
              onlineMode
                ? 'Sync live hackathons from Devpost & Devfolio'
                : 'Offline Mode active — switch to Online Mode in the header to sync live hackathons'
            }
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-50 dark:bg-emerald-500/15 border border-emerald-200 dark:border-emerald-500/30 hover:bg-emerald-100 dark:hover:bg-emerald-500/25 text-xs font-medium text-emerald-700 dark:text-emerald-300 transition disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <Globe className={`w-3.5 h-3.5 ${syncing ? 'animate-spin' : ''}`} />
            {syncing ? 'Syncing...' : 'Sync Live'}
          </button>

          <button
            type="button"
            onClick={onRecompute}
            disabled={loading || syncing}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-zinc-100 dark:bg-zinc-800 hover:bg-zinc-200 dark:hover:bg-zinc-700 text-xs font-medium text-zinc-800 dark:text-zinc-200 transition disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Re-rank Feed
          </button>
        </div>
      </div>

      {loading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((n) => (
            <div
              key={n}
              className="h-36 rounded-xl bg-zinc-200/60 dark:bg-zinc-900/60 border border-zinc-200 dark:border-zinc-800 animate-pulse"
            />
          ))}
        </div>
      ) : events.length === 0 ? (
        <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-8 text-center text-sm text-zinc-500 dark:text-zinc-400">
          No active hackathons match your current filters.
        </div>
      ) : (
        <div className="space-y-3">
          {events.map((ev) => (
            <EventCard
              key={ev.id}
              event={ev}
              isActive={ev.id === activeEventId}
              onApply={onApply}
            />
          ))}
        </div>
      )}
    </div>
  );
};
