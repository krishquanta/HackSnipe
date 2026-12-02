import React from 'react';
import { ArrowRight, Calendar, CheckSquare, Shield, SlidersHorizontal, Terminal } from 'lucide-react';
import type { EventWithMatch, UserProfile } from '../types';

interface Props {
  profile: UserProfile | null;
  events: EventWithMatch[];
  busyCount: number;
  onGoProfile: () => void;
  onGoFeed: () => void;
  onApplyEvent: (eventId: string) => void;
}

export const HomePage: React.FC<Props> = ({
  profile,
  events,
  busyCount,
  onGoProfile,
  onGoFeed,
  onApplyEvent,
}) => {
  const featured = events.slice(0, 4);

  return (
    <div className="space-y-10 py-4">
      <section className="border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900/50 rounded-2xl p-8 md:p-10 shadow-sm dark:shadow-none">
        <div className="max-w-3xl space-y-5">
          <div className="inline-flex items-center gap-2 text-xs font-mono text-zinc-600 dark:text-zinc-400 border border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-950 px-3 py-1 rounded-md">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
            <span>Draft-mode browser agent · {events.length} active hackathons indexed</span>
          </div>

          <h1 className="text-3xl md:text-4xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-50 leading-tight">
            Stop losing weekends to hackathon forms and missed deadlines.
          </h1>

          <p className="text-sm md:text-base text-zinc-600 dark:text-zinc-400 leading-relaxed max-w-2xl">
            HackSnipe compares overlapping hackathons by prize pool and participation perks,
            checks your{' '}
            <code className="text-zinc-800 dark:text-zinc-200 font-mono text-xs">.ics</code>{' '}
            calendar for conflicts, drafts grounded application answers in a live Chromium window,
            and pauses before submit so nothing leaves without your approval.
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-2">
            <button
              type="button"
              onClick={onGoProfile}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-zinc-900 hover:bg-zinc-800 dark:bg-zinc-100 dark:hover:bg-white text-white dark:text-zinc-950 text-sm font-medium transition"
            >
              <SlidersHorizontal className="w-4 h-4" />
              {profile ? 'Edit Profile & Calendar' : 'Configure Your Profile'}
            </button>
            <button
              type="button"
              onClick={onGoFeed}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg border border-zinc-300 dark:border-zinc-700 hover:border-zinc-400 dark:hover:border-zinc-500 bg-zinc-50 dark:bg-zinc-950 text-zinc-800 dark:text-zinc-100 text-sm font-medium transition"
            >
              Browse Feed ({events.length})
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-8 pt-6 border-t border-zinc-200 dark:border-zinc-800/80 text-xs">
          <div>
            <div className="text-zinc-500 font-mono uppercase text-[10px] tracking-wider">Profile</div>
            <div className="text-zinc-900 dark:text-zinc-200 font-medium mt-1">
              {profile ? `${profile.name} (${profile.skills.length} skills)` : 'Not configured'}
            </div>
          </div>
          <div>
            <div className="text-zinc-500 font-mono uppercase text-[10px] tracking-wider">Calendar Guard</div>
            <div className="text-zinc-900 dark:text-zinc-200 font-medium mt-1 tabular-nums">
              {busyCount} busy {busyCount === 1 ? 'block' : 'blocks'} loaded
            </div>
          </div>
          <div>
            <div className="text-zinc-500 font-mono uppercase text-[10px] tracking-wider">Overlap Rule</div>
            <div className="text-zinc-900 dark:text-zinc-200 font-medium mt-1">
              Highest prize pool &amp; perks wins
            </div>
          </div>
          <div>
            <div className="text-zinc-500 font-mono uppercase text-[10px] tracking-wider">Submission Policy</div>
            <div className="text-emerald-600 dark:text-emerald-400 font-medium mt-1">
              Strict human approval gate
            </div>
          </div>
        </div>
      </section>

      <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900/40 rounded-xl p-5 space-y-2">
          <div className="flex items-center justify-between text-xs font-mono text-zinc-500">
            <span>01 / RANK &amp; ARBITRATE</span>
            <Calendar className="w-4 h-4 text-zinc-500 dark:text-zinc-400" />
          </div>
          <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
            Pick the higher-reward hackathon
          </h2>
          <p className="text-xs text-zinc-600 dark:text-zinc-400 leading-relaxed">
            When two hackathons overlap in dates, HackSnipe compares cash prizes plus participation
            goods (GPUs, hardware kits, cloud credits) and flags the winner.
          </p>
        </div>

        <div className="border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900/40 rounded-xl p-5 space-y-2">
          <div className="flex items-center justify-between text-xs font-mono text-zinc-500">
            <span>02 / LIVE DRAFT</span>
            <Terminal className="w-4 h-4 text-zinc-500 dark:text-zinc-400" />
          </div>
          <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
            Watch Playwright fill the form
          </h2>
          <p className="text-xs text-zinc-600 dark:text-zinc-400 leading-relaxed">
            Standard inputs map deterministically from your profile. Custom essays draft strictly
            from your verified facts — missing info is flagged rather than invented.
          </p>
        </div>

        <div className="border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900/40 rounded-xl p-5 space-y-2">
          <div className="flex items-center justify-between text-xs font-mono text-zinc-500">
            <span>03 / VERIFY &amp; LOCK</span>
            <Shield className="w-4 h-4 text-zinc-500 dark:text-zinc-400" />
          </div>
          <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
            Approve, export .ics, never spam
          </h2>
          <p className="text-xs text-zinc-600 dark:text-zinc-400 leading-relaxed">
            CAPTCHA walls and legal checkboxes hand back control to you. Once approved, export
            registration, kickoff, and submission reminders as an{' '}
            <code className="text-zinc-700 dark:text-zinc-300">.ics</code> file.
          </p>
        </div>
      </section>

      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
              Upcoming Hackathons
            </h2>
            <p className="text-xs text-zinc-500">
              Preview from local seed index — configure your profile to score and detect overlaps.
            </p>
          </div>
          <button
            type="button"
            onClick={onGoFeed}
            className="text-xs text-zinc-600 dark:text-zinc-300 hover:text-zinc-900 dark:hover:text-white inline-flex items-center gap-1"
          >
            View all <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {featured.map((ev) => (
            <div
              key={ev.id}
              className="border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900/40 hover:border-zinc-300 dark:hover:border-zinc-700 rounded-xl p-4 flex flex-col justify-between gap-3 transition"
            >
              <div className="space-y-1.5">
                <div className="flex items-center justify-between gap-2 text-[11px] font-mono text-zinc-500">
                  <span>
                    {ev.mode.toUpperCase()} · {ev.location}
                  </span>
                  <span>
                    Closes{' '}
                    {new Date(ev.reg_deadline).toLocaleDateString(undefined, {
                      month: 'short',
                      day: 'numeric',
                    })}
                  </span>
                </div>
                <div className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                  {ev.title}
                </div>
                <p className="text-xs text-zinc-600 dark:text-zinc-400 line-clamp-2">
                  {ev.description}
                </p>
              </div>

              <div className="flex items-center justify-between pt-2 border-t border-zinc-100 dark:border-zinc-800/70 text-xs">
                <span className="font-medium text-emerald-600 dark:text-emerald-400 tabular-nums">
                  {ev.prizes}
                </span>
                {profile ? (
                  <button
                    type="button"
                    onClick={() => onApplyEvent(ev.id)}
                    className="inline-flex items-center gap-1 text-zinc-800 dark:text-zinc-200 hover:text-black dark:hover:text-white font-medium"
                  >
                    <CheckSquare className="w-3.5 h-3.5" />
                    Apply Live
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={onGoProfile}
                    className="text-zinc-500 dark:text-zinc-400 hover:text-zinc-800 dark:hover:text-zinc-200"
                  >
                    Configure profile to apply
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
