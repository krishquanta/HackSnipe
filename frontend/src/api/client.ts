import type {
  Application,
  AuthResponse,
  AuthUser,
  BusyBlock,
  EventWithMatch,
  LogEntry,
  UserProfile,
} from '../types';

const AUTH_TOKEN_KEY = 'hacksnipe-auth-token';

export function getAuthToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem(AUTH_TOKEN_KEY);
}

export function setAuthToken(token: string | null): void {
  if (typeof window === 'undefined') return;
  if (token) {
    localStorage.setItem(AUTH_TOKEN_KEY, token);
  } else {
    localStorage.removeItem(AUTH_TOKEN_KEY);
  }
}

async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getAuthToken();
  const headers = new Headers(init?.headers);
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  const res = await fetch(path, { ...init, headers });
  if (res.status === 401) {
    setAuthToken(null);
  }
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) detail = err.detail;
    } catch {
      // ignore non-json body
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () =>
    apiRequest<{ status: string; gemini_configured: boolean; online_mode: boolean }>('/api/health'),

  getMode: () => apiRequest<{ online: boolean }>('/api/mode'),

  setMode: (online: boolean) =>
    apiRequest<{ online: boolean }>('/api/mode', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ online }),
    }),

  register: async (email: string, password: string): Promise<AuthResponse> => {
    const res = await apiRequest<AuthResponse>('/api/auth/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    });
    setAuthToken(res.token);
    return res;
  },

  login: async (email: string, password: string): Promise<AuthResponse> => {
    const res = await apiRequest<AuthResponse>('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    });
    setAuthToken(res.token);
    return res;
  },

  logout: async (): Promise<void> => {
    try {
      await apiRequest<{ ok: boolean }>('/api/auth/logout', { method: 'POST' });
    } finally {
      setAuthToken(null);
    }
  },

  me: () => apiRequest<AuthUser>('/api/auth/me'),

  getProfile: async (): Promise<UserProfile | null> => {
    const token = getAuthToken();
    const headers: HeadersInit = token ? { Authorization: `Bearer ${token}` } : {};
    const res = await fetch('/api/profile', { headers });
    if (res.status === 401) {
      setAuthToken(null);
      return null;
    }
    if (res.status === 404) return null;
    if (!res.ok) throw new Error('Failed to load profile');
    return res.json();
  },

  saveProfile: (profile: UserProfile) =>
    apiRequest<UserProfile>('/api/profile', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(profile),
    }),

  uploadResume: (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return apiRequest<Partial<UserProfile> & { resume_text: string }>('/api/profile/resume', {
      method: 'POST',
      body: fd,
    });
  },

  listBusyBlocks: () => apiRequest<BusyBlock[]>('/api/calendar/busy'),

  importIcs: (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return apiRequest<BusyBlock[]>('/api/calendar/import', {
      method: 'POST',
      body: fd,
    });
  },

  seedDemoBusy: () =>
    apiRequest<BusyBlock[]>('/api/calendar/demo-busy', { method: 'POST' }),

  listEvents: (mode?: string, hideConflicts?: boolean, bestPickOnly?: boolean, soloOnly = true) => {
    const params = new URLSearchParams();
    if (mode && mode !== 'any') params.set('mode', mode);
    if (hideConflicts) params.set('hide_conflicts', 'true');
    if (bestPickOnly) params.set('best_pick_only', 'true');
    if (!soloOnly) params.set('solo_only', 'false');
    const qs = params.toString();
    return apiRequest<EventWithMatch[]>(`/api/events${qs ? `?${qs}` : ''}`);
  },

  recomputeMatches: () =>
    apiRequest<EventWithMatch[]>('/api/matches/recompute', { method: 'POST' }),

  syncLiveEvents: () =>
    apiRequest<{ synced_count: number; sources: string[] }>('/api/events/sync', {
      method: 'POST',
    }),

  listApplications: () => apiRequest<Application[]>('/api/applications'),

  startApplication: (eventId: string, force = true, simulateCaptcha = false) =>
    apiRequest<Application>('/api/applications/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ event_id: eventId, force, simulate_captcha: simulateCaptcha }),
    }),

  resumeApplication: (appId: string) =>
    apiRequest<Application>(`/api/applications/${appId}/resume`, { method: 'POST' }),

  approveApplication: (
    appId: string,
    finalAnswers: Record<string, string>,
    consentConfirmed: boolean
  ) =>
    apiRequest<Application>(`/api/applications/${appId}/approve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        final_answers: finalAnswers,
        consent_confirmed: consentConfirmed,
      }),
    }),

  closeApplicationBrowser: (appId: string) =>
    apiRequest<Application>(`/api/applications/${appId}/close`, { method: 'POST' }),

  cancelApplication: (appId: string) =>
    apiRequest<Application>(`/api/applications/${appId}/cancel`, { method: 'POST' }),
};

export function subscribeApplicationStream(
  appId: string,
  handlers: {
    onLog: (entry: LogEntry) => void;
    onState: (app: Application) => void;
    onDone: (status: string) => void;
    onError: (msg: string) => void;
  }
): () => void {
  const token = getAuthToken();
  const qs = token ? `?token=${encodeURIComponent(token)}` : '';
  const es = new EventSource(`/api/applications/${appId}/stream${qs}`);

  es.addEventListener('log', (ev) => {
    try {
      handlers.onLog(JSON.parse((ev as MessageEvent).data) as LogEntry);
    } catch {
      // ignore malformed log event
    }
  });

  es.addEventListener('state', (ev) => {
    try {
      handlers.onState(JSON.parse((ev as MessageEvent).data) as Application);
    } catch {
      // ignore malformed state event
    }
  });

  es.addEventListener('done', (ev) => {
    try {
      const payload = JSON.parse((ev as MessageEvent).data) as { status: string };
      handlers.onDone(payload.status);
    } catch {
      handlers.onDone('completed');
    }
    es.close();
  });

  es.onerror = () => {
    if (es.readyState === EventSource.CLOSED) return;
    handlers.onError('Live stream disconnected.');
    es.close();
  };

  return () => es.close();
}
