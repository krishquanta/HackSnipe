from typing import Literal
from pydantic import BaseModel, Field, field_validator


ModePref = Literal["online", "in-person", "hybrid", "any"]
ToneOption = Literal["concise", "enthusiastic", "formal"]
ApplicationStatus = Literal[
    "drafting",
    "awaiting_approval",
    "approved",
    "submitted",
    "ready_for_manual_submit",
    "needs_human",
    "failed",
    "cancelled",
]


class Links(BaseModel):
    github: str = ""
    linkedin: str = ""
    portfolio: str = ""

    @field_validator("github", "linkedin", "portfolio", mode="before")
    @classmethod
    def _none_to_empty(cls, v):
        return "" if v is None else str(v)


class ProjectItem(BaseModel):
    name: str = ""
    summary: str = ""
    tech: list[str] = Field(default_factory=list)

    @field_validator("name", "summary", mode="before")
    @classmethod
    def _none_to_empty(cls, v):
        return "" if v is None else str(v)

    @field_validator("tech", mode="before")
    @classmethod
    def _none_to_list(cls, v):
        return [] if v is None else v


class UserProfileIn(BaseModel):
    name: str = Field(min_length=1)
    email: str = Field(min_length=3)
    phone: str = ""
    college: str = ""
    grad_year: str = ""
    skills: list[str] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    mode_pref: ModePref = "any"
    bio: str = ""
    resume_text: str = ""
    links: Links = Field(default_factory=Links)
    tone: ToneOption = "concise"

    @field_validator("name", "email")
    @classmethod
    def _strip_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank or whitespace only.")
        return cleaned


class AuthCredentialsIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=6, max_length=128)

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@", 1)[-1]:
            raise ValueError("Enter a valid email address.")
        return cleaned


class AuthUserOut(BaseModel):
    id: str
    email: str


class AuthResponseOut(BaseModel):
    token: str
    user: AuthUserOut


class UserProfileOut(UserProfileIn):
    id: str = "default"
    updated_at: str
    busy_blocks_count: int = 0


class ResumeExtractedProfile(BaseModel):
    name: str = ""
    email: str = ""
    phone: str = ""
    college: str = ""
    grad_year: str = ""
    skills: list[str] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    bio: str = ""
    links: Links = Field(default_factory=Links)

    @field_validator("name", "email", "phone", "college", "grad_year", "bio", mode="before")
    @classmethod
    def _none_to_empty(cls, v):
        return "" if v is None else str(v)

    @field_validator("skills", "interests", "projects", mode="before")
    @classmethod
    def _none_to_list(cls, v):
        return [] if v is None else v

    @field_validator("links", mode="before")
    @classmethod
    def _none_to_links(cls, v):
        return {} if v is None else v


class EventOut(BaseModel):
    id: str
    title: str
    organizer: str
    url: str
    registration_url: str
    is_mock: bool
    source: str
    mode: str
    location: str
    themes: list[str]
    prizes: str
    prize_value_usd: int = 0
    perks: list[str] = Field(default_factory=list)
    eligibility: dict
    description: str
    reg_deadline: str
    kickoff: str
    submission_deadline: str
    results_date: str | None = None
    timezone: str
    confidence: str


class MatchOut(BaseModel):
    score: int
    reason: str
    has_conflict: bool
    conflict_summary: str = ""
    is_best_reward_pick: bool = False
    overlap_note: str = ""
    computed_at: str


class EventWithMatch(EventOut):
    match: MatchOut | None = None


class BusyBlockOut(BaseModel):
    id: str
    summary: str
    start_utc: str
    end_utc: str
    source: str


class FormField(BaseModel):
    field_id: str
    label: str
    field_type: Literal[
        "text", "email", "tel", "url", "textarea", "select", "checkbox", "radio"
    ]
    required: bool = False
    options: list[str] = Field(default_factory=list)
    max_words: int | None = None
    mapping_kind: Literal["deterministic", "llm", "skip_consent"] = "llm"


class LogEntry(BaseModel):
    seq: int
    ts: str
    level: Literal["info", "warn", "error"] = "info"
    step: str
    message: str


class ApplicationOut(BaseModel):
    id: str
    event_id: str
    event_title: str = ""
    is_mock: bool = False
    status: ApplicationStatus
    stop_reason: str = ""
    form_fields: list[FormField] = Field(default_factory=list)
    drafted_answers: dict[str, str] = Field(default_factory=dict)
    final_answers: dict[str, str] = Field(default_factory=dict)
    log: list[LogEntry] = Field(default_factory=list)
    created_at: str
    updated_at: str


class StartApplicationIn(BaseModel):
    event_id: str
    force: bool = False
    simulate_captcha: bool = False


class ApproveApplicationIn(BaseModel):
    final_answers: dict[str, str] = Field(default_factory=dict)
    consent_confirmed: bool = False


class ModeUpdateIn(BaseModel):
    online: bool
