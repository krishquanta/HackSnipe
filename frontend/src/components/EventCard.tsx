import React from 'react';
import { AlertTriangle, Award, CalendarPlus, CheckCircle, ExternalLink, Gift, Play, ShieldAlert, Users } from 'lucide-react';
import type { EventWithMatch } from '../types';

interface Props {
  event: EventWithMatch;
  isActive: boolean;
  onApply: (eventId: string, simulateCaptcha?: boolean) => void;
}

export const EventCard: React.FC<Props> = ({ event, isActive, onApply }) => {
  const score = event.match?.score;
  const scoreBadgeClass =
    score === undefined
      ? 'bg-zinc-100 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300'
      : score >= 80
        ? 'bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-500/15 dark:text-emerald-300 dark:border-emerald-500/30'
        : score >= 55
          ? 'bg-amber-50 text-amber-700 border border-amber-200 dark:bg-amber-500/15 dark:text-amber-300 dark:border-amber-500/30'
          : 'bg-zinc-100 text-zinc-700 border border-zinc-200 dark:bg-zinc-800 dark:text-zinc-300 dark:border-zinc-700';

  const regDate = new Date(event.reg_deadline).toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
  });
  const teamMin = Number(event.eligibility?.team_size_min ?? 1);
  const isTeamOnly = teamMin > 1;

  return (
    <div
      className={`rounded-xl border p-4 transition ${
        isActive
          ? 'bg-white dark:bg-zinc-900 border-indigo-500 shadow-lg shadow-indigo-500/10'
          : 'bg-white dark:bg-zinc-900/80 border-zinc-200 dark:border-zinc-800 hover:border-zinc-300 dark:hover:border-zinc-700'
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${scoreBadgeClass}`}>
            {score !== undefined ? `${score}% Match` : 'Unranked'}
          </span>
          {event.is_mock && (
            <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-indigo-50 text-indigo-700 border border-indigo-200 dark:bg-indigo-500/20 dark:text-indigo-300 dark:border-indigo-500/30">
              MOCK DEMO
            </span>
          )}
          {(event.source === 'devpost' || event.source === 'devfolio') && (
            <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold uppercase bg-sky-50 text-sky-700 border border-sky-200 dark:bg-sky-500/15 dark:text-sky-300 dark:border-sky-500/30">
              {event.source}
            </span>
          )}
          {isTeamOnly ? (
            <span
              title={`Minimum ${teamMin} members required — you need at least ${teamMin - 1} additional teammate(s)`}
              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-rose-50 text-rose-700 border border-rose-200 dark:bg-rose-500/15 dark:text-rose-300 dark:border-rose-500/30"
            >
              <Users className="w-3 h-3" />
              Team Required (min {teamMin} · +{teamMin - 1} teammates)
            </span>
          ) : (
            <span className="px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-500/20">
              Solo OK
            </span>
          )}
          {event.match?.is_best_reward_pick && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-800 border border-amber-300 dark:bg-amber-400/20 dark:text-amber-200 dark:border-amber-400/40">
              <Award className="w-3 h-3" />
              Top Prize &amp; Perks Pick
            </span>
          )}
          {event.confidence === 'low' && (
            <span className="px-2 py-0.5 rounded-full text-[11px] font-medium bg-amber-50 text-amber-700 border border-amber-200 dark:bg-amber-500/15 dark:text-amber-300 dark:border-amber-500/30">
              Verify Date
            </span>
          )}
        </div>

        {event.match?.has_conflict ? (
          <span
            title={event.match.conflict_summary}
            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium bg-rose-50 text-rose-700 border border-rose-200 dark:bg-rose-500/15 dark:text-rose-300 dark:border-rose-500/30"
          >
            <AlertTriangle className="w-3 h-3" />
            Conflict
          </span>
        ) : event.match ? (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-400">
            <CheckCircle className="w-3 h-3" />
            No conflicts
          </span>
        ) : null}
      </div>

      <h3 className="text-base font-semibold text-zinc-900 dark:text-white leading-snug">
        {!event.is_mock && event.url ? (
          <a
            href={event.url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 hover:text-indigo-600 dark:hover:text-indigo-400 transition"
          >
            <span>{event.title}</span>
            <ExternalLink className="w-3.5 h-3.5 shrink-0 opacity-60" />
          </a>
        ) : (
          event.title
        )}
      </h3>
      <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-0.5">
        {event.organizer} · {event.mode} · {event.location} · Reg closes {regDate}
      </p>

      {event.match?.reason && (
        <p className="text-xs text-indigo-800 dark:text-indigo-200 bg-indigo-50 dark:bg-indigo-950/40 border border-indigo-200 dark:border-indigo-500/20 rounded-lg px-2.5 py-1.5 mt-2.5">
          {event.match.reason}
        </p>
      )}

      {event.match?.has_conflict && event.match.conflict_summary && (
        <p className="text-[11px] text-rose-600 dark:text-rose-300 mt-1.5">
          {event.match.conflict_summary}
        </p>
      )}

      {event.match?.overlap_note && (
        <p
          className={`text-[11px] mt-1.5 ${
            event.match.is_best_reward_pick
              ? 'text-amber-700 dark:text-amber-300'
              : 'text-zinc-500 dark:text-zinc-400'
          }`}
        >
          {event.match.overlap_note}
        </p>
      )}

      <div className="flex flex-wrap gap-1.5 mt-2.5">
        {event.themes.slice(0, 4).map((t) => (
          <span
            key={t}
            className="px-2 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 text-[11px] text-zinc-700 dark:text-zinc-300"
          >
            {t}
          </span>
        ))}
        {event.perks.slice(0, 3).map((perk) => (
          <span
            key={perk}
            className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-500/25 text-[11px] text-emerald-700 dark:text-emerald-300"
          >
            <Gift className="w-2.5 h-2.5" />
            {perk}
          </span>
        ))}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 mt-4 pt-3 border-t border-zinc-100 dark:border-zinc-800/80">
        <span className="text-xs font-medium text-emerald-600 dark:text-emerald-400">
          {event.prizes}
        </span>
        <div className="flex items-center gap-2">
          <a
            href={`/api/events/${event.id}/ics`}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-zinc-100 dark:bg-zinc-800 hover:bg-zinc-200 dark:hover:bg-zinc-700 text-xs font-medium text-zinc-800 dark:text-zinc-200 transition"
          >
            <CalendarPlus className="w-3.5 h-3.5" />
            Get .ics
          </a>
          {event.is_mock && (
            <button
              type="button"
              onClick={() => onApply(event.id, true)}
              title="Test stop-condition handoff with simulated CAPTCHA"
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-amber-50 dark:bg-amber-500/15 hover:bg-amber-100 dark:hover:bg-amber-500/25 border border-amber-200 dark:border-amber-500/30 text-xs font-medium text-amber-800 dark:text-amber-200 transition"
            >
              <ShieldAlert className="w-3.5 h-3.5" />
              Test CAPTCHA
            </button>
          )}
          <button
            type="button"
            onClick={() => onApply(event.id, false)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold text-white transition"
          >
            <Play className="w-3.5 h-3.5" />
            Apply Live
          </button>
        </div>
      </div>
    </div>
  );
};
