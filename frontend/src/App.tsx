import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AlertTriangle, Compass, History, Home, LogIn, LogOut, Moon, Radar, Sun, UserCheck, Wifi, WifiOff } from 'lucide-react';
import { api, getAuthToken, subscribeApplicationStream } from './api/client';
import { ApplyInspector } from './components/ApplyInspector';
import { AuthModal } from './components/AuthModal';
import { EventFeed } from './components/EventFeed';
import { HomePage } from './components/HomePage';
import { OnboardingPanel } from './components/OnboardingPanel';
import type {
  Application,
  AuthUser,
  BusyBlock,
  EventWithMatch,
  LogEntry,
  UserProfile,
} from './types';

type Tab = 'home' | 'discover' | 'profile' | 'history';
type Theme = 'light' | 'dark';

export function App() {
  const [tab, setTab] = useState<Tab>('home');
  const [theme, setTheme] = useState<Theme>(() =>
    typeof window !== 'undefined' && localStorage.getItem('hacksnipe-theme') === 'light'
      ? 'light'
      : 'dark'
  );

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark');
    localStorage.setItem('hacksnipe-theme', theme);
  }, [theme]);
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [pendingTab, setPendingTab] = useState<Tab | null>(null);
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [busyBlocks, setBusyBlocks] = useState<BusyBlock[]>([]);
  const [events, setEvents] = useState<EventWithMatch[]>([]);
  const [applications, setApplications] = useState<Application[]>([]);
  const [activeApp, setActiveApp] = useState<Application | null>(null);
  const [activeLogs, setActiveLogs] = useState<LogEntry[]>([]);
  const [modeFilter, setModeFilter] = useState('any');
  const [hideConflicts, setHideConflicts] = useState(false);
  const [bestPickOnly, setBestPickOnly] = useState(false);
  const [soloOnly, setSoloOnly] = useState(true);
  const [loadingEvents, setLoadingEvents] = useState(false);
  const [syncingLive, setSyncingLive] = useState(false);
  const [onlineMode, setOnlineMode] = useState(false);
  const [togglingMode, setTogglingMode] = useState(false);
  const [geminiConfigured, setGeminiConfigured] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const unsubRef = useRef<(() => void) | null>(null);

  const loadEvents = useCallback(
    async (mode = modeFilter, hide = hideConflicts, bestOnly = bestPickOnly, solo = soloOnly) => {
      setLoadingEvents(true);
      try {
        const list = await api.listEvents(mode, hide, bestOnly, solo);
        setEvents(list);
      } catch (err) {
        setErrorMsg(err instanceof Error ? err.message : 'Failed to load events');
      } finally {
        setLoadingEvents(false);
      }
    },
    [modeFilter, hideConflicts, bestPickOnly, soloOnly]
  );

  const loadAuthedData = useCallback(async () => {
    const [prof, blocks, apps] = await Promise.all([
      api.getProfile(),
      api.listBusyBlocks(),
      api.listApplications(),
    ]);
    setProfile(prof);
    setBusyBlocks(blocks);
    setApplications(apps);
  }, []);

  const loadInitial = useCallback(async () => {
    try {
      const health = await api.health();
      setGeminiConfigured(health.gemini_configured);
      setOnlineMode(Boolean(health.online_mode));
      if (getAuthToken()) {
        try {
          const user = await api.me();
          setAuthUser(user);
          await loadAuthedData();
        } catch {
          setAuthUser(null);
        }
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to connect to HackSnipe backend');
    }
  }, [loadAuthedData]);

  const navigateTab = (next: Tab) => {
    if ((next === 'profile' || next === 'history') && !authUser) {
      setPendingTab(next);
      setAuthModalOpen(true);
      return;
    }
    setTab(next);
  };

  const handleAuthenticated = async (user: AuthUser) => {
    setAuthUser(user);
    setErrorMsg(null);
    try {
      await loadAuthedData();
      await loadEvents(modeFilter, hideConflicts, bestPickOnly);
      if (pendingTab) {
        setTab(pendingTab);
        setPendingTab(null);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to load user workspace');
    }
  };

  const handleLogout = async () => {
    unsubRef.current?.();
    await api.logout();
    setAuthUser(null);
    setProfile(null);
    setBusyBlocks([]);
    setApplications([]);
    setActiveApp(null);
    setActiveLogs([]);
    if (tab === 'profile' || tab === 'history') {
      setTab('home');
    }
    await loadEvents(modeFilter, hideConflicts, bestPickOnly);
  };

  useEffect(() => {
    void loadInitial();
    return () => {
      unsubRef.current?.();
    };
  }, [loadInitial]);

  useEffect(() => {
    void loadEvents(modeFilter, hideConflicts, bestPickOnly, soloOnly);
  }, [modeFilter, hideConflicts, bestPickOnly, soloOnly, loadEvents]);

  const attachStream = (app: Application) => {
    unsubRef.current?.();
    setActiveApp(app);
    setActiveLogs(app.log || []);
    unsubRef.current = subscribeApplicationStream(app.id, {
      onLog: (entry) => {
        setActiveLogs((prev) =>
          prev.some((x) => x.seq === entry.seq) ? prev : [...prev, entry]
        );
      },
      onState: (updated) => {
        setActiveApp(updated);
        if (updated.log?.length) setActiveLogs(updated.log);
        setApplications((prev) => {
          const rest = prev.filter((a) => a.id !== updated.id);
          return [updated, ...rest];
        });
      },
      onDone: () => {
        void api.listApplications().then(setApplications).catch(() => {});
      },
      onError: (msg) => setErrorMsg(msg),
    });
  };

  const handleApply = async (eventId: string, simulateCaptcha = false) => {
    if (!authUser) {
      setPendingTab('discover');
      setAuthModalOpen(true);
      return;
    }
    if (!profile) {
      setErrorMsg('Please save your profile first before applying.');
      setTab('profile');
      return;
    }
    setErrorMsg(null);
    try {
      const app = await api.startApplication(eventId, true, simulateCaptcha);
      setTab('discover');
      attachStream(app);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to start apply agent');
    }
  };

  const handleProfileSaved = async (saved: UserProfile) => {
    setProfile(saved);
    setErrorMsg(null);
    setLoadingEvents(true);
    try {
      await api.recomputeMatches();
      await loadEvents(modeFilter, hideConflicts, bestPickOnly);
      setTab('discover');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Matching failed');
    } finally {
      setLoadingEvents(false);
    }
  };

  const handleBusyUpdated = async (blocks: BusyBlock[]) => {
    setBusyBlocks(blocks);
    if (profile) {
      await api.recomputeMatches();
      await loadEvents(modeFilter, hideConflicts, bestPickOnly);
    }
  };

  const handleSyncLive = async () => {
    setSyncingLive(true);
    setErrorMsg(null);
    try {
      await api.syncLiveEvents();
      await loadEvents(modeFilter, hideConflicts, bestPickOnly);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Live hackathon sync failed');
    } finally {
      setSyncingLive(false);
    }
  };

  const handleToggleOnlineMode = async () => {
    setTogglingMode(true);
    setErrorMsg(null);
    try {
      const res = await api.setMode(!onlineMode);
      setOnlineMode(res.online);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to switch mode');
    } finally {
      setTogglingMode(false);
    }
  };

  const handleRecompute = async () => {
    if (!authUser) {
      setAuthModalOpen(true);
      return;
    }
    if (!profile) {
      setTab('profile');
      return;
    }
    setLoadingEvents(true);
    setErrorMsg(null);
    try {
      await api.recomputeMatches();
      await loadEvents(modeFilter, hideConflicts, bestPickOnly);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Re-ranking failed');
    } finally {
      setLoadingEvents(false);
    }
  };

  return (
    <div className="min-h-screen bg-zinc-50 text-zinc-900 dark:bg-zinc-950 dark:text-zinc-100 transition-colors">
      <header className="border-b border-zinc-200 dark:border-zinc-800 bg-white/95 dark:bg-zinc-950/95 backdrop-blur sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-4">
          <button
            type="button"
            onClick={() => setTab('home')}
            className="flex items-center gap-2.5 text-left"
          >
            <div className="w-8 h-8 rounded-lg bg-zinc-900 dark:bg-zinc-100 flex items-center justify-center">
              <Radar className="w-4 h-4 text-white dark:text-zinc-950" />
            </div>
            <div>
              <span className="font-semibold tracking-tight text-zinc-900 dark:text-zinc-50">HackSnipe</span>
              <span className="ml-2 text-[11px] font-mono px-2 py-0.5 rounded bg-zinc-100 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-zinc-600 dark:text-zinc-400">
                Draft-Mode
              </span>
            </div>
          </button>

          <div className="flex flex-wrap items-center gap-2">
            <nav className="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                onClick={() => setTab('home')}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                  tab === 'home'
                    ? 'bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-950'
                    : 'text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800'
                }`}
              >
                <Home className="w-3.5 h-3.5" />
                Home
              </button>
              <button
                type="button"
                onClick={() => setTab('discover')}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                  tab === 'discover'
                    ? 'bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-950'
                    : 'text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800'
                }`}
              >
                <Compass className="w-3.5 h-3.5" />
                Discover Feed
              </button>
              <button
                type="button"
                onClick={() => navigateTab('profile')}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                  tab === 'profile'
                    ? 'bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-950'
                    : 'text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800'
                }`}
              >
                <UserCheck className="w-3.5 h-3.5" />
                Profile &amp; Calendar
              </button>
              <button
                type="button"
                onClick={() => navigateTab('history')}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                  tab === 'history'
                    ? 'bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-950'
                    : 'text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800'
                }`}
              >
                <History className="w-3.5 h-3.5" />
                Applications ({applications.length})
              </button>
            </nav>

            {authUser ? (
              <div className="inline-flex items-center gap-2 pl-2 border-l border-zinc-200 dark:border-zinc-800">
                <span className="text-xs text-zinc-600 dark:text-zinc-300 max-w-[160px] truncate">
                  {authUser.email}
                </span>
                <button
                  type="button"
                  onClick={() => void handleLogout()}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-100 dark:bg-zinc-900 text-zinc-700 dark:text-zinc-300 hover:bg-zinc-200 dark:hover:bg-zinc-800 text-xs font-medium transition"
                >
                  <LogOut className="w-3.5 h-3.5" />
                  <span>Log Out</span>
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setAuthModalOpen(true)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium transition"
              >
                <LogIn className="w-3.5 h-3.5" />
                <span>Log In / Sign Up</span>
              </button>
            )}

            <button
              type="button"
              onClick={() => void handleToggleOnlineMode()}
              disabled={togglingMode}
              aria-label="Toggle offline and online mode"
              title={
                onlineMode
                  ? 'Online Mode: Apply opens external registration URLs and Sync Live is enabled. Click to switch to Offline Mode.'
                  : 'Offline Mode: Apply routes all events to the local registration portal. Click to switch to Online Mode.'
              }
              className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border text-xs font-medium transition disabled:opacity-50 ${
                onlineMode
                  ? 'border-emerald-300 dark:border-emerald-500/40 bg-emerald-50 dark:bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 hover:bg-emerald-100 dark:hover:bg-emerald-500/25'
                  : 'border-amber-300 dark:border-amber-500/40 bg-amber-50 dark:bg-amber-500/15 text-amber-800 dark:text-amber-200 hover:bg-amber-100 dark:hover:bg-amber-500/25'
              }`}
            >
              {onlineMode ? <Wifi className="w-3.5 h-3.5" /> : <WifiOff className="w-3.5 h-3.5" />}
              <span>{onlineMode ? 'Online' : 'Offline'}</span>
            </button>

            <button
              type="button"
              onClick={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
              aria-label="Toggle light and dark mode"
              title={theme === 'dark' ? 'Switch to Light mode' : 'Switch to Dark mode'}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-100 dark:bg-zinc-900 text-zinc-700 dark:text-zinc-300 hover:bg-zinc-200 dark:hover:bg-zinc-800 text-xs font-medium transition"
            >
              {theme === 'dark' ? <Sun className="w-3.5 h-3.5" /> : <Moon className="w-3.5 h-3.5" />}
              <span>{theme === 'dark' ? 'Light' : 'Dark'}</span>
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 py-5 space-y-4">
        {!geminiConfigured && (
          <div className="rounded-lg border border-amber-300 dark:border-amber-500/40 bg-amber-50 dark:bg-amber-500/10 px-4 py-2.5 text-xs text-amber-900 dark:text-amber-200 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0 text-amber-600 dark:text-amber-400" />
            <span>
              <strong>GEMINI_API_KEY not set:</strong> Matching uses keyword fallback and custom
              essay fields will prompt for manual input.
            </span>
          </div>
        )}

        {errorMsg && (
          <div className="rounded-lg border border-rose-300 dark:border-rose-500/40 bg-rose-50 dark:bg-rose-500/10 px-4 py-2.5 text-xs text-rose-900 dark:text-rose-200 flex items-center justify-between gap-2">
            <span>{errorMsg}</span>
            <button
              type="button"
              onClick={() => setErrorMsg(null)}
              className="text-rose-700 dark:text-rose-300 hover:underline font-semibold"
            >
              Dismiss
            </button>
          </div>
        )}

        {profile && (
          <div className="bg-white dark:bg-zinc-900/70 border border-zinc-200 dark:border-zinc-800 rounded-xl px-4 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="text-zinc-600 dark:text-zinc-300">
              <strong className="text-zinc-900 dark:text-white">{profile.name}</strong>
              {profile.college ? ` · ${profile.college}` : ''}
              {profile.skills.length > 0
                ? ` · Skills: ${profile.skills.slice(0, 5).join(', ')}`
                : ''}
              {` · Tone: ${profile.tone}`}
              {` · Busy blocks: ${busyBlocks.length}`}
            </div>
            <button
              type="button"
              onClick={() => setTab('profile')}
              className="text-indigo-600 dark:text-indigo-400 hover:underline font-medium"
            >
              Edit Profile / Calendar
            </button>
          </div>
        )}

        {tab === 'home' && (
          <HomePage
            profile={profile}
            events={events}
            busyCount={busyBlocks.length}
            onGoProfile={() => navigateTab('profile')}
            onGoFeed={() => setTab('discover')}
            onApplyEvent={(id) => void handleApply(id, false)}
          />
        )}

        {tab === 'profile' && (
          <OnboardingPanel
            initialProfile={profile}
            busyBlocks={busyBlocks}
            onSaved={handleProfileSaved}
            onBusyUpdated={handleBusyUpdated}
            onError={setErrorMsg}
          />
        )}

        {tab === 'discover' && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <div className="lg:col-span-6">
              <EventFeed
                events={events}
                loading={loadingEvents}
                syncing={syncingLive}
                onlineMode={onlineMode}
                modeFilter={modeFilter}
                hideConflicts={hideConflicts}
                bestPickOnly={bestPickOnly}
                soloOnly={soloOnly}
                activeEventId={activeApp?.event_id}
                onModeChange={setModeFilter}
                onHideConflictsChange={setHideConflicts}
                onBestPickOnlyChange={setBestPickOnly}
                onSoloOnlyChange={setSoloOnly}
                onSyncLive={handleSyncLive}
                onRecompute={handleRecompute}
                onApply={handleApply}
              />
            </div>
            <div className="lg:col-span-6">
              <ApplyInspector
                application={activeApp}
                logs={activeLogs}
                onApprove={async (id, ans, consent) => {
                  try {
                    const updated = await api.approveApplication(id, ans, consent);
                    setActiveApp(updated);
                  } catch (err) {
                    setErrorMsg(err instanceof Error ? err.message : 'Approval failed');
                  }
                }}
                onResumeHuman={async (id) => {
                  try {
                    const updated = await api.resumeApplication(id);
                    setActiveApp(updated);
                  } catch (err) {
                    setErrorMsg(err instanceof Error ? err.message : 'Resume failed');
                  }
                }}
                onCloseBrowser={async (id) => {
                  try {
                    await api.closeApplicationBrowser(id);
                  } catch (err) {
                    setErrorMsg(err instanceof Error ? err.message : 'Failed to close browser');
                  }
                }}
                onCancel={async (id) => {
                  try {
                    const updated = await api.cancelApplication(id);
                    setActiveApp(updated);
                    const apps = await api.listApplications();
                    setApplications(apps);
                  } catch (err) {
                    setErrorMsg(err instanceof Error ? err.message : 'Cancel failed');
                  }
                }}
              />
            </div>
          </div>
        )}

        {tab === 'history' && (
          <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-xl p-5 space-y-3">
            <h2 className="text-base font-semibold text-zinc-900 dark:text-white">Application History</h2>
            {applications.length === 0 ? (
              <p className="text-xs text-zinc-500 dark:text-zinc-400">No applications started yet.</p>
            ) : (
              <div className="divide-y divide-zinc-200 dark:divide-zinc-800">
                {applications.map((app) => (
                  <div
                    key={app.id}
                    className="py-3 flex flex-wrap items-center justify-between gap-2"
                  >
                    <div>
                      <div className="text-sm font-medium text-zinc-900 dark:text-white">{app.event_title}</div>
                      <div className="text-xs text-zinc-500 dark:text-zinc-400">
                        {app.status} · {new Date(app.updated_at).toLocaleString()}
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setTab('discover');
                        attachStream(app);
                      }}
                      className="px-3 py-1.5 rounded-lg bg-zinc-100 dark:bg-zinc-800 hover:bg-zinc-200 dark:hover:bg-zinc-700 text-xs text-zinc-800 dark:text-zinc-200"
                    >
                      Inspect
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </main>
      <AuthModal
        open={authModalOpen}
        onClose={() => {
          setAuthModalOpen(false);
          setPendingTab(null);
        }}
        onAuthenticated={(user) => void handleAuthenticated(user)}
      />
    </div>
  );
}

export default App;
