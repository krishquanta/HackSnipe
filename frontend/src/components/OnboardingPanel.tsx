import React, { useEffect, useState } from 'react';
import { Calendar, CheckCircle2, FileUp, Loader2, Plus, Sparkles, X } from 'lucide-react';
import { api } from '../api/client';
import type { BusyBlock, ModePref, ToneOption, UserProfile } from '../types';

interface Props {
  initialProfile: UserProfile | null;
  busyBlocks: BusyBlock[];
  onSaved: (profile: UserProfile) => Promise<void>;
  onBusyUpdated: (blocks: BusyBlock[]) => Promise<void>;
  onError: (msg: string) => void;
}

const PRESET_SKILLS = [
  'Python',
  'TypeScript',
  'React',
  'FastAPI',
  'PyTorch',
  'Next.js',
  'Node.js',
  'Go',
  'Rust',
  'Docker',
  'SQL',
  'Tailwind CSS',
  'Playwright',
  'LangChain',
];

const PRESET_INTERESTS = [
  'AI Agents',
  'Generative AI',
  'Browser Automation',
  'Developer Tools',
  'Computer Vision',
  'FinTech',
  'Security',
  'Robotics',
  'HealthTech',
  'ClimateTech',
  'Accessibility',
  'Data Engineering',
  'Voice AI',
];

const GRAD_YEARS = ['2025', '2026', '2027', '2028', '2029', '2030', 'Alumni / Working'];

const EMPTY_PROFILE: UserProfile = {
  name: '',
  email: '',
  phone: '',
  college: '',
  grad_year: '2027',
  skills: [],
  interests: [],
  projects: [],
  mode_pref: 'any',
  bio: '',
  resume_text: '',
  links: { github: '', linkedin: '', portfolio: '' },
  tone: 'concise',
};

const INPUT_CLS =
  'w-full rounded-lg bg-zinc-50 dark:bg-zinc-950 border border-zinc-300 dark:border-zinc-700 px-3 py-2 text-sm text-zinc-900 dark:text-white placeholder:text-zinc-400 dark:placeholder:text-zinc-500';

export const OnboardingPanel: React.FC<Props> = ({
  initialProfile,
  busyBlocks,
  onSaved,
  onBusyUpdated,
  onError,
}) => {
  const [form, setForm] = useState<UserProfile>(initialProfile ?? EMPTY_PROFILE);
  const [customSkill, setCustomSkill] = useState('');
  const [customInterest, setCustomInterest] = useState('');
  const [parsingPdf, setParsingPdf] = useState(false);
  const [saving, setSaving] = useState(false);
  const [calLoading, setCalLoading] = useState(false);
  const [showResumeHelper, setShowResumeHelper] = useState(false);

  useEffect(() => {
    if (!initialProfile) return;
    setForm(initialProfile);
  }, [initialProfile]);

  const toggleItem = (field: 'skills' | 'interests', item: string) => {
    setForm((prev) => {
      const exists = prev[field].some((v) => v.toLowerCase() === item.toLowerCase());
      const next = exists
        ? prev[field].filter((v) => v.toLowerCase() !== item.toLowerCase())
        : [...prev[field], item];
      return { ...prev, [field]: next };
    });
  };

  const addCustomItem = (
    field: 'skills' | 'interests',
    value: string,
    clear: () => void
  ) => {
    const trimmed = value.trim();
    if (!trimmed) return;
    setForm((prev) => {
      if (prev[field].some((v) => v.toLowerCase() === trimmed.toLowerCase())) {
        return prev;
      }
      return { ...prev, [field]: [...prev[field], trimmed] };
    });
    clear();
  };

  const handleResumeUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setParsingPdf(true);
    try {
      const parsed = await api.uploadResume(file);
      setForm((prev) => ({
        ...prev,
        name: parsed.name || prev.name,
        email: parsed.email || prev.email,
        phone: parsed.phone || prev.phone,
        college: parsed.college || prev.college,
        grad_year: parsed.grad_year || prev.grad_year,
        bio: parsed.bio || prev.bio,
        resume_text: parsed.resume_text || prev.resume_text,
        skills: parsed.skills?.length ? parsed.skills : prev.skills,
        interests: parsed.interests?.length ? parsed.interests : prev.interests,
        projects: parsed.projects?.length ? parsed.projects : prev.projects,
        links: {
          github: parsed.links?.github || prev.links.github,
          linkedin: parsed.links?.linkedin || prev.links.linkedin,
          portfolio: parsed.links?.portfolio || prev.links.portfolio,
        },
      }));
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Resume upload failed');
    } finally {
      setParsingPdf(false);
      e.target.value = '';
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const saved = await api.saveProfile(form);
      await onSaved(saved);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Failed to save profile');
    } finally {
      setSaving(false);
    }
  };

  const handleIcsUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setCalLoading(true);
    try {
      const blocks = await api.importIcs(file);
      await onBusyUpdated(blocks);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Failed to import .ics');
    } finally {
      setCalLoading(false);
      e.target.value = '';
    }
  };

  const handleSeedDemoBusy = async () => {
    setCalLoading(true);
    try {
      const blocks = await api.seedDemoBusy();
      await onBusyUpdated(blocks);
    } catch (err) {
      onError(
        err instanceof Error ? err.message : 'Save profile first before loading demo schedule'
      );
    } finally {
      setCalLoading(false);
    }
  };

  const customSkillsOnly = form.skills.filter(
    (s) => !PRESET_SKILLS.some((p) => p.toLowerCase() === s.toLowerCase())
  );
  const customInterestsOnly = form.interests.filter(
    (s) => !PRESET_INTERESTS.some((p) => p.toLowerCase() === s.toLowerCase())
  );

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <form
        onSubmit={handleSubmit}
        className="lg:col-span-2 bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-xl p-6 space-y-5"
      >
        <div className="border-b border-zinc-200 dark:border-zinc-800 pb-4">
          <h2 className="text-lg font-semibold text-zinc-900 dark:text-white">
            Builder Profile Setup
          </h2>
          <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-0.5">
            Select your stack, interests, and preferences below. HackSnipe drafts applications
            strictly from these facts and prefers higher-prize/perks events when schedules overlap.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
              Full Name *
            </label>
            <input
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              placeholder="Alex Developer"
              className={INPUT_CLS}
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
              Email *
            </label>
            <input
              required
              type="email"
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              placeholder="alex@university.edu"
              className={INPUT_CLS}
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
              College / Organization
            </label>
            <input
              value={form.college}
              onChange={(e) => setForm({ ...form, college: e.target.value })}
              placeholder="IIT Delhi"
              className={INPUT_CLS}
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
              Graduation Year
            </label>
            <select
              value={form.grad_year || '2027'}
              onChange={(e) => setForm({ ...form, grad_year: e.target.value })}
              className={INPUT_CLS}
            >
              {form.grad_year && !GRAD_YEARS.includes(form.grad_year) && (
                <option value={form.grad_year}>{form.grad_year}</option>
              )}
              {GRAD_YEARS.map((yr) => (
                <option key={yr} value={yr}>
                  {yr}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
              Phone
            </label>
            <input
              type="tel"
              value={form.phone}
              onChange={(e) => setForm({ ...form, phone: e.target.value })}
              placeholder="+91 98765 43210"
              className={INPUT_CLS}
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
              Portfolio URL
            </label>
            <input
              type="url"
              value={form.links.portfolio}
              onChange={(e) =>
                setForm({ ...form, links: { ...form.links, portfolio: e.target.value } })
              }
              placeholder="https://alexdev.io"
              className={INPUT_CLS}
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
              GitHub URL
            </label>
            <input
              type="url"
              value={form.links.github}
              onChange={(e) =>
                setForm({ ...form, links: { ...form.links, github: e.target.value } })
              }
              placeholder="https://github.com/alexdev"
              className={INPUT_CLS}
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
              LinkedIn URL
            </label>
            <input
              type="url"
              value={form.links.linkedin}
              onChange={(e) =>
                setForm({ ...form, links: { ...form.links, linkedin: e.target.value } })
              }
              placeholder="https://linkedin.com/in/alexdev"
              className={INPUT_CLS}
            />
          </div>
        </div>

        <div className="space-y-2">
          <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300">
            Technical Skills Selector ({form.skills.length} selected)
          </label>
          <div className="flex flex-wrap gap-1.5">
            {PRESET_SKILLS.map((skill) => {
              const active = form.skills.some(
                (s) => s.toLowerCase() === skill.toLowerCase()
              );
              return (
                <button
                  key={skill}
                  type="button"
                  onClick={() => toggleItem('skills', skill)}
                  className={`px-2.5 py-1 rounded-full text-xs font-medium border transition ${
                    active
                      ? 'bg-indigo-600 border-indigo-600 text-white'
                      : 'bg-zinc-50 dark:bg-zinc-950 border-zinc-300 dark:border-zinc-700 text-zinc-700 dark:text-zinc-300 hover:border-zinc-400 dark:hover:border-zinc-500'
                  }`}
                >
                  {skill}
                </button>
              );
            })}
            {customSkillsOnly.map((skill) => (
              <span
                key={skill}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium bg-indigo-600 border border-indigo-600 text-white"
              >
                {skill}
                <button
                  type="button"
                  onClick={() => toggleItem('skills', skill)}
                  aria-label={`Remove ${skill}`}
                >
                  <X className="w-3 h-3" />
                </button>
              </span>
            ))}
          </div>
          <div className="flex gap-2">
            <input
              value={customSkill}
              onChange={(e) => setCustomSkill(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  addCustomItem('skills', customSkill, () => setCustomSkill(''));
                }
              }}
              placeholder="Add custom skill (e.g. Kubernetes, CUDA)"
              className="flex-1 rounded-lg bg-zinc-50 dark:bg-zinc-950 border border-zinc-300 dark:border-zinc-700 px-3 py-1.5 text-xs text-zinc-900 dark:text-white"
            />
            <button
              type="button"
              onClick={() => addCustomItem('skills', customSkill, () => setCustomSkill(''))}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-zinc-100 dark:bg-zinc-800 hover:bg-zinc-200 dark:hover:bg-zinc-700 text-xs font-medium text-zinc-800 dark:text-zinc-200"
            >
              <Plus className="w-3.5 h-3.5" />
              Add Skill
            </button>
          </div>
        </div>

        <div className="space-y-2">
          <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300">
            Hackathon Themes &amp; Interests ({form.interests.length} selected)
          </label>
          <div className="flex flex-wrap gap-1.5">
            {PRESET_INTERESTS.map((interest) => {
              const active = form.interests.some(
                (i) => i.toLowerCase() === interest.toLowerCase()
              );
              return (
                <button
                  key={interest}
                  type="button"
                  onClick={() => toggleItem('interests', interest)}
                  className={`px-2.5 py-1 rounded-full text-xs font-medium border transition ${
                    active
                      ? 'bg-emerald-600 border-emerald-600 text-white'
                      : 'bg-zinc-50 dark:bg-zinc-950 border-zinc-300 dark:border-zinc-700 text-zinc-700 dark:text-zinc-300 hover:border-zinc-400 dark:hover:border-zinc-500'
                  }`}
                >
                  {interest}
                </button>
              );
            })}
            {customInterestsOnly.map((interest) => (
              <span
                key={interest}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-600 border border-emerald-600 text-white"
              >
                {interest}
                <button
                  type="button"
                  onClick={() => toggleItem('interests', interest)}
                  aria-label={`Remove ${interest}`}
                >
                  <X className="w-3 h-3" />
                </button>
              </span>
            ))}
          </div>
          <div className="flex gap-2">
            <input
              value={customInterest}
              onChange={(e) => setCustomInterest(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  addCustomItem('interests', customInterest, () => setCustomInterest(''));
                }
              }}
              placeholder="Add custom interest (e.g. BioAI, Quantum)"
              className="flex-1 rounded-lg bg-zinc-50 dark:bg-zinc-950 border border-zinc-300 dark:border-zinc-700 px-3 py-1.5 text-xs text-zinc-900 dark:text-white"
            />
            <button
              type="button"
              onClick={() =>
                addCustomItem('interests', customInterest, () => setCustomInterest(''))
              }
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-zinc-100 dark:bg-zinc-800 hover:bg-zinc-200 dark:hover:bg-zinc-700 text-xs font-medium text-zinc-800 dark:text-zinc-200"
            >
              <Plus className="w-3.5 h-3.5" />
              Add Interest
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
              Preferred Mode
            </label>
            <select
              value={form.mode_pref}
              onChange={(e) => setForm({ ...form, mode_pref: e.target.value as ModePref })}
              className={INPUT_CLS}
            >
              <option value="any">Any Mode</option>
              <option value="online">Online Only</option>
              <option value="hybrid">Hybrid</option>
              <option value="in-person">In-Person</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
              Drafting Tone
            </label>
            <select
              value={form.tone}
              onChange={(e) => setForm({ ...form, tone: e.target.value as ToneOption })}
              className={INPUT_CLS}
            >
              <option value="concise">Concise</option>
              <option value="enthusiastic">Enthusiastic</option>
              <option value="formal">Formal</option>
            </select>
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
            Short Bio &amp; Highlighted Work
          </label>
          <textarea
            rows={3}
            value={form.bio}
            onChange={(e) => setForm({ ...form, bio: e.target.value })}
            placeholder="CS student building LLM workflow tools, PyTorch vision pipelines, and FastAPI backends."
            className={INPUT_CLS}
          />
        </div>

        <div className="border-t border-zinc-200 dark:border-zinc-800 pt-4">
          <button
            type="button"
            onClick={() => setShowResumeHelper((v) => !v)}
            className="text-xs text-zinc-500 dark:text-zinc-400 hover:text-zinc-800 dark:hover:text-zinc-200 underline underline-offset-4"
          >
            {showResumeHelper
              ? 'Hide optional Resume PDF auto-fill'
              : 'Optional: Have a Resume PDF? Auto-fill fields from it'}
          </button>

          {showResumeHelper && (
            <div className="mt-3 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-950/70 p-3.5 flex flex-wrap items-center justify-between gap-3">
              <div className="text-xs text-zinc-600 dark:text-zinc-400">
                Secondary helper: parses PDF text with Gemini and merges missing fields above.
              </div>
              <label className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-zinc-200 dark:bg-zinc-800 hover:bg-zinc-300 dark:hover:bg-zinc-700 border border-zinc-300 dark:border-zinc-700 text-xs font-medium text-zinc-800 dark:text-zinc-200 cursor-pointer transition">
                {parsingPdf ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <FileUp className="w-3.5 h-3.5" />
                )}
                {parsingPdf ? 'Extracting PDF...' : 'Upload Resume PDF'}
                <input
                  type="file"
                  accept=".pdf"
                  className="hidden"
                  onChange={handleResumeUpload}
                  disabled={parsingPdf}
                />
              </label>
            </div>
          )}
        </div>

        {form.projects.length > 0 && (
          <div className="bg-zinc-50 dark:bg-zinc-950/70 border border-zinc-200 dark:border-zinc-800 rounded-lg p-3">
            <div className="text-xs font-medium text-indigo-700 dark:text-indigo-300 mb-2">
              Extracted Projects ({form.projects.length})
            </div>
            <ul className="space-y-1.5 text-xs text-zinc-600 dark:text-zinc-300">
              {form.projects.map((p, idx) => (
                <li key={idx}>
                  <span className="font-semibold text-zinc-900 dark:text-white">{p.name}:</span>{' '}
                  {p.summary}
                </li>
              ))}
            </ul>
          </div>
        )}

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-sm font-semibold text-white transition disabled:opacity-50"
          >
            {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
            {saving ? 'Ranking Hackathons...' : 'Save & Rank Hackathons'}
          </button>
        </div>
      </form>

      <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-xl p-6 space-y-4 h-fit">
        <div className="flex items-center gap-2 border-b border-zinc-200 dark:border-zinc-800 pb-3">
          <Calendar className="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
          <div>
            <h3 className="text-base font-semibold text-zinc-900 dark:text-white">
              Schedule Conflicts (.ics)
            </h3>
            <p className="text-xs text-zinc-500 dark:text-zinc-400">
              Zero-auth calendar overlap detection
            </p>
          </div>
        </div>

        <label className="flex flex-col items-center justify-center border border-dashed border-zinc-300 dark:border-zinc-700 hover:border-indigo-500 rounded-lg p-4 cursor-pointer text-center transition">
          <FileUp className="w-5 h-5 text-zinc-400 mb-1" />
          <span className="text-xs font-medium text-zinc-800 dark:text-zinc-200">
            {calLoading ? 'Importing...' : 'Upload Personal .ics Calendar'}
          </span>
          <span className="text-[11px] text-zinc-500 mt-0.5">
            Exported from Google / Apple / Outlook Calendar
          </span>
          <input
            type="file"
            accept=".ics"
            className="hidden"
            onChange={handleIcsUpload}
            disabled={calLoading}
          />
        </label>

        <button
          type="button"
          onClick={handleSeedDemoBusy}
          disabled={calLoading || !initialProfile}
          className="w-full py-2 px-3 rounded-lg bg-zinc-100 dark:bg-zinc-800 hover:bg-zinc-200 dark:hover:bg-zinc-700 text-xs font-medium text-zinc-800 dark:text-zinc-200 transition disabled:opacity-40"
        >
          Load Sample Busy Schedule (Demo Conflict)
        </button>

        {busyBlocks.length === 0 ? (
          <p className="text-xs text-zinc-500">No busy commitments loaded yet.</p>
        ) : (
          <div className="space-y-2 max-h-64 overflow-y-auto">
            {busyBlocks.map((b) => (
              <div
                key={b.id}
                className="bg-zinc-50 dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 rounded-lg p-2.5 text-xs"
              >
                <div className="flex items-center gap-1.5 font-medium text-zinc-800 dark:text-zinc-200">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400 shrink-0" />
                  <span className="truncate">{b.summary}</span>
                </div>
                <div className="text-[11px] text-zinc-500 dark:text-zinc-400 mt-0.5">
                  {new Date(b.start_utc).toLocaleString()}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
