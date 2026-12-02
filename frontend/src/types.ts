export type ModePref = 'online' | 'in-person' | 'hybrid' | 'any';
export type ToneOption = 'concise' | 'enthusiastic' | 'formal';

export interface AuthUser {
  id: string;
  email: string;
}

export interface AuthResponse {
  token: string;
  user: AuthUser;
}

export type ApplicationStatus =
  | 'drafting'
  | 'awaiting_approval'
  | 'approved'
  | 'submitted'
  | 'ready_for_manual_submit'
  | 'needs_human'
  | 'failed'
  | 'cancelled';

export interface Links {
  github: string;
  linkedin: string;
  portfolio: string;
}

export interface ProjectItem {
  name: string;
  summary: string;
  tech: string[];
}

export interface UserProfile {
  id?: string;
  name: string;
  email: string;
  phone: string;
  college: string;
  grad_year: string;
  skills: string[];
  interests: string[];
  projects: ProjectItem[];
  mode_pref: ModePref;
  bio: string;
  resume_text: string;
  links: Links;
  tone: ToneOption;
  updated_at?: string;
  busy_blocks_count?: number;
}

export interface MatchOut {
  score: number;
  reason: string;
  has_conflict: boolean;
  conflict_summary: string;
  is_best_reward_pick: boolean;
  overlap_note: string;
  computed_at: string;
}

export interface EventWithMatch {
  id: string;
  title: string;
  organizer: string;
  url: string;
  registration_url: string;
  is_mock: boolean;
  source: string;
  mode: string;
  location: string;
  themes: string[];
  prizes: string;
  prize_value_usd: number;
  perks: string[];
  eligibility: Record<string, unknown>;
  description: string;
  reg_deadline: string;
  kickoff: string;
  submission_deadline: string;
  results_date: string | null;
  timezone: string;
  confidence: string;
  match: MatchOut | null;
}

export interface BusyBlock {
  id: string;
  summary: string;
  start_utc: string;
  end_utc: string;
  source: string;
}

export interface FormField {
  field_id: string;
  label: string;
  field_type: 'text' | 'email' | 'tel' | 'url' | 'textarea' | 'select' | 'checkbox' | 'radio';
  required: boolean;
  options: string[];
  max_words: number | null;
  mapping_kind: 'deterministic' | 'llm' | 'skip_consent';
}

export interface LogEntry {
  seq: number;
  ts: string;
  level: 'info' | 'warn' | 'error';
  step: string;
  message: string;
}

export interface Application {
  id: string;
  event_id: string;
  event_title: string;
  is_mock: boolean;
  status: ApplicationStatus;
  stop_reason: string;
  form_fields: FormField[];
  drafted_answers: Record<string, string>;
  final_answers: Record<string, string>;
  log: LogEntry[];
  created_at: string;
  updated_at: string;
}
