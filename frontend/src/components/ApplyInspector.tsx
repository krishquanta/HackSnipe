import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  CalendarPlus,
  CheckCircle2,
  Loader2,
  RefreshCw,
  Send,
  ShieldAlert,
  XCircle,
} from 'lucide-react';
import type { Application, LogEntry } from '../types';

interface Props {
  application: Application | null;
  logs: LogEntry[];
  onApprove: (
    appId: string,
    finalAnswers: Record<string, string>,
    consentConfirmed: boolean
  ) => Promise<void>;
  onResumeHuman: (appId: string) => Promise<void>;
  onCloseBrowser: (appId: string) => Promise<void>;
  onCancel: (appId: string) => Promise<void>;
}

function countWords(text: string): number {
  const trimmed = text.trim();
  return trimmed ? trimmed.split(/\s+/).length : 0;
}

export const ApplyInspector: React.FC<Props> = ({
  application,
  logs,
  onApprove,
  onResumeHuman,
  onCloseBrowser,
  onCancel,
}) => {
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [consentConfirmed, setConsentConfirmed] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!application) return;
    const base =
      Object.keys(application.final_answers).length > 0
        ? application.final_answers
        : application.drafted_answers;
    setAnswers({ ...base });
    setConsentConfirmed(false);
  }, [application?.id, application?.status]);

  if (!application) {
    return (
      <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-xl p-8 text-center">
        <div className="text-sm font-medium text-zinc-800 dark:text-zinc-200">
          No active application selected
        </div>
        <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1">
          Click <strong>Apply Live</strong> on any hackathon card to launch the headed Playwright
          agent and review drafted answers here.
        </p>
      </div>
    );
  }

  const hasConsentField = application.form_fields.some(
    (f) => f.mapping_kind === 'skip_consent' && f.required
  );
  const needsUserInputFields = application.form_fields.filter(
    (f) =>
      f.mapping_kind !== 'skip_consent' &&
      ((answers[f.field_id] ?? '') === 'NEEDS_USER_INPUT' ||
        (f.required && !(answers[f.field_id] ?? '').trim()))
  );

  const canApprove =
    application.status === 'awaiting_approval' &&
    needsUserInputFields.length === 0 &&
    (!application.is_mock || !hasConsentField || consentConfirmed);

  const statusColors: Record<string, string> = {
    drafting:
      'bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-500/20 dark:text-indigo-300 dark:border-indigo-500/40',
    awaiting_approval:
      'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-500/20 dark:text-amber-200 dark:border-amber-500/40',
    approved:
      'bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-500/20 dark:text-indigo-300 dark:border-indigo-500/40',
    submitted:
      'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/20 dark:text-emerald-300 dark:border-emerald-500/40',
    ready_for_manual_submit:
      'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/20 dark:text-emerald-300 dark:border-emerald-500/40',
    needs_human:
      'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-500/20 dark:text-rose-200 dark:border-rose-500/40',
    failed:
      'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-500/20 dark:text-rose-300 dark:border-rose-500/40',
    cancelled:
      'bg-zinc-100 text-zinc-600 border-zinc-200 dark:bg-zinc-800 dark:text-zinc-400 dark:border-zinc-700',
  };

  const handleApproveClick = async () => {
    setSubmitting(true);
    try {
      await onApprove(application.id, answers, consentConfirmed);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-xl p-5 space-y-4 sticky top-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-200 dark:border-zinc-800 pb-3">
        <div>
          <span
            className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${
              statusColors[application.status] ??
              'bg-zinc-100 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300'
            }`}
          >
            {application.status === 'drafting' && <Loader2 className="w-3 h-3 animate-spin" />}
            {application.status.replace(/_/g, ' ').toUpperCase()}
          </span>
          <h3 className="text-base font-semibold text-zinc-900 dark:text-white mt-1.5">
            {application.event_title}
          </h3>
        </div>

        {(application.status === 'submitted' ||
          application.status === 'ready_for_manual_submit') && (
          <a
            href={`/api/events/${application.event_id}/ics`}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold text-white transition"
          >
            <CalendarPlus className="w-3.5 h-3.5" />
            Download .ics Reminders
          </a>
        )}
      </div>

      {application.status === 'needs_human' && (
        <div className="rounded-lg border border-rose-300 dark:border-rose-500/40 bg-rose-50 dark:bg-rose-500/10 p-3.5 space-y-2.5">
          <div className="flex items-start gap-2 text-xs text-rose-800 dark:text-rose-200">
            <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5 text-rose-600 dark:text-rose-400" />
            <div>
              <div className="font-semibold">Human Handoff Required</div>
              <p className="mt-0.5 opacity-90">{application.stop_reason}</p>
            </div>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => onResumeHuman(application.id)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold text-white"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              I Resolved It — Re-scan Form
            </button>
            <button
              type="button"
              onClick={() => onCancel(application.id)}
              className="px-3 py-1.5 rounded-lg bg-zinc-200 dark:bg-zinc-800 hover:bg-zinc-300 dark:hover:bg-zinc-700 text-xs text-zinc-800 dark:text-zinc-300"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {application.status === 'ready_for_manual_submit' && (
        <div className="rounded-lg border border-emerald-300 dark:border-emerald-500/40 bg-emerald-50 dark:bg-emerald-500/10 p-3.5 flex items-center justify-between gap-3">
          <div className="text-xs text-emerald-800 dark:text-emerald-200">
            <strong>Approved &amp; patched in browser!</strong> Review consent boxes and click Submit
            directly inside the open Chromium window.
          </div>
          <button
            type="button"
            onClick={() => onCloseBrowser(application.id)}
            className="shrink-0 px-3 py-1.5 rounded-lg bg-zinc-200 dark:bg-zinc-800 hover:bg-zinc-300 dark:hover:bg-zinc-700 text-xs font-medium text-zinc-800 dark:text-zinc-200"
          >
            Close Browser
          </button>
        </div>
      )}

      {application.form_fields.length > 0 && (
        <div className="space-y-3 max-h-[380px] overflow-y-auto pr-1">
          {application.form_fields.map((field) => {
            if (field.mapping_kind === 'skip_consent') {
              return (
                <div
                  key={field.field_id}
                  className="rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-950/60 p-2.5 text-xs text-zinc-600 dark:text-zinc-400"
                >
                  <span className="font-medium text-zinc-800 dark:text-zinc-300">
                    Consent Guard:
                  </span>{' '}
                  {field.label} (never auto-ticked)
                </div>
              );
            }

            const rawVal = answers[field.field_id] ?? '';
            const isMissing =
              rawVal === 'NEEDS_USER_INPUT' || (field.required && !rawVal.trim());
            const editable = application.status === 'awaiting_approval';

            return (
              <div
                key={field.field_id}
                className={`rounded-lg border p-3 ${
                  isMissing
                    ? 'border-amber-400 dark:border-amber-500/60 bg-amber-50 dark:bg-amber-500/10'
                    : 'border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-950/80'
                }`}
              >
                <div className="flex items-center justify-between gap-2 mb-1.5">
                  <label className="text-xs font-medium text-zinc-800 dark:text-zinc-200">
                    {field.label}
                  </label>
                  <span className="text-[10px] uppercase tracking-wider px-1.5 py-0.5 rounded bg-zinc-200 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-400">
                    {field.mapping_kind === 'deterministic' ? 'Auto-mapped' : 'Gemini Draft'}
                  </span>
                </div>

                {(field.field_type === 'select' || field.field_type === 'radio') &&
                field.options.length > 0 ? (
                  <select
                    disabled={!editable}
                    value={rawVal === 'NEEDS_USER_INPUT' ? '' : rawVal}
                    onChange={(e) =>
                      setAnswers((prev) => ({ ...prev, [field.field_id]: e.target.value }))
                    }
                    className="w-full rounded bg-white dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-700 px-2.5 py-1.5 text-xs text-zinc-900 dark:text-white"
                  >
                    <option value="">Select an option...</option>
                    {field.options.map((opt) => (
                      <option key={opt} value={opt}>
                        {opt}
                      </option>
                    ))}
                  </select>
                ) : field.field_type === 'textarea' ? (
                  <>
                    <textarea
                      rows={3}
                      disabled={!editable}
                      value={rawVal === 'NEEDS_USER_INPUT' ? '' : rawVal}
                      placeholder={isMissing ? 'Not in profile — please enter your answer' : ''}
                      onChange={(e) =>
                        setAnswers((prev) => ({ ...prev, [field.field_id]: e.target.value }))
                      }
                      className="w-full rounded bg-white dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-700 px-2.5 py-1.5 text-xs text-zinc-900 dark:text-white"
                    />
                    {field.max_words && (
                      <div className="text-[11px] text-zinc-500 dark:text-zinc-400 mt-1">
                        {countWords(rawVal === 'NEEDS_USER_INPUT' ? '' : rawVal)} /{' '}
                        {field.max_words} words
                      </div>
                    )}
                  </>
                ) : (
                  <input
                    type="text"
                    disabled={!editable}
                    value={rawVal === 'NEEDS_USER_INPUT' ? '' : rawVal}
                    placeholder={isMissing ? 'Not in profile — enter value' : ''}
                    onChange={(e) =>
                      setAnswers((prev) => ({ ...prev, [field.field_id]: e.target.value }))
                    }
                    className="w-full rounded bg-white dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-700 px-2.5 py-1.5 text-xs text-zinc-900 dark:text-white"
                  />
                )}

                {isMissing && (
                  <div className="flex items-center gap-1 text-[11px] text-amber-700 dark:text-amber-300 mt-1">
                    <AlertCircle className="w-3 h-3" />
                    Needs your input (not present in profile)
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {application.status === 'awaiting_approval' && application.is_mock && hasConsentField && (
        <label className="flex items-center gap-2 text-xs text-zinc-800 dark:text-zinc-200 bg-zinc-50 dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 rounded-lg p-3 cursor-pointer">
          <input
            type="checkbox"
            checked={consentConfirmed}
            onChange={(e) => setConsentConfirmed(e.target.checked)}
          />
          I confirm the event&apos;s Code of Conduct &amp; Terms for this application
        </label>
      )}

      <div className="bg-zinc-50 dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 rounded-lg p-3">
        <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500 dark:text-zinc-400 mb-2">
          Live Audit Log
        </div>
        <div className="space-y-1 max-h-36 overflow-y-auto font-mono text-[11px]">
          {logs.map((entry) => (
            <div
              key={entry.seq}
              className={
                entry.level === 'error'
                  ? 'text-rose-600 dark:text-rose-400'
                  : entry.level === 'warn'
                    ? 'text-amber-700 dark:text-amber-300'
                    : 'text-zinc-700 dark:text-zinc-300'
              }
            >
              <span className="text-zinc-400 dark:text-zinc-500">
                {new Date(entry.ts).toLocaleTimeString([], { hour12: false })}
              </span>{' '}
              [{entry.step}] {entry.message}
            </div>
          ))}
        </div>
      </div>

      {(application.status === 'drafting' || application.status === 'awaiting_approval') && (
        <div className="flex items-center justify-between gap-2 pt-2 border-t border-zinc-200 dark:border-zinc-800">
          <button
            type="button"
            onClick={() => onCancel(application.id)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-zinc-100 dark:bg-zinc-800 hover:bg-zinc-200 dark:hover:bg-zinc-700 text-xs font-medium text-zinc-800 dark:text-zinc-200"
          >
            <XCircle className="w-3.5 h-3.5" />
            Cancel &amp; Close
          </button>

          {application.status === 'awaiting_approval' && (
            <button
              type="button"
              disabled={!canApprove || submitting}
              onClick={handleApproveClick}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold text-white transition disabled:opacity-40"
            >
              {submitting ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : application.is_mock ? (
                <Send className="w-3.5 h-3.5" />
              ) : (
                <CheckCircle2 className="w-3.5 h-3.5" />
              )}
              {application.is_mock ? 'Approve & Submit' : 'Approve & Patch Browser'}
            </button>
          )}
        </div>
      )}
    </div>
  );
};
