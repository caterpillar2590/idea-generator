from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

DIMS = ["demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"]


class UserIn(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254)
    password_hash: str = Field(min_length=20, max_length=500)   # hashed by M1, never plaintext


class ProfileIn(BaseModel):
    skills: List[str] = Field(default_factory=list, max_length=50)
    hours_per_week: int = Field(ge=0, le=168)
    weeks_available: int = Field(ge=1, le=104)
    team_size: int = Field(ge=1, le=20)
    compute: Literal["laptop", "free_gpu", "paid"]
    goal: Literal["startup", "portfolio", "course_project"]
    interests: List[str] = Field(default_factory=list, max_length=50)

    @field_validator("skills", "interests")
    @classmethod
    def clean(cls, v):
        return sorted({s.strip().lower() for s in v if s.strip()})


class IdeaIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=20000)
    source: Literal["own", "generated"] = "own"


class VersionIn(BaseModel):
    text: str = Field(min_length=1, max_length=20000)


class VerdictIn(BaseModel):
    payload: Dict[str, Any]            # full M11 verdict JSON
    run_id: Optional[str] = None
    profile_version: Optional[int] = None
    rubric_version: Optional[str] = None

    @field_validator("payload")
    @classmethod
    def check(cls, p):
        if p.get("verdict") not in ("GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE"):
            raise ValueError("payload.verdict missing or invalid")
        for s in p.get("scores", []):
            if s.get("dimension") not in DIMS:
                raise ValueError(f"unknown dimension {s.get('dimension')}")
            if not isinstance(s.get("score"), (int, float)) or not 0 <= s["score"] <= 5:
                raise ValueError(f"{s.get('dimension')}: score must be between 0 and 5")
            if not isinstance(s.get("confidence"), (int, float)) or not 0 <= s["confidence"] <= 1:
                raise ValueError(f"{s.get('dimension')}: confidence must be between 0 and 1")
        return p


class RunIn(BaseModel):
    user_id: str
    kind: Literal["discover", "validate"]
    idea_id: Optional[str] = None


class RunStatusIn(BaseModel):
    status: Literal["running", "waiting_approval", "done", "failed", "stopped"]


class ApprovalIn(BaseModel):
    action: str = Field(min_length=1, max_length=200)
    cost_usd: float = Field(ge=0)


class DecisionIn(BaseModel):
    decision: Literal["approved", "declined"]


class TraceIndexIn(BaseModel):
    cost_usd: float = Field(ge=0)
    latency_ms: int = Field(ge=0)
    status: str


class TurnIn(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1, max_length=5000)


class VerdictCacheKey(BaseModel):
    idea_id: str
    idea_version: int = Field(ge=1)
    profile_version: int = Field(ge=1)
    rubric_version: str = Field(min_length=1)
    config_version: str = Field(min_length=1)


class VerdictCachePut(VerdictCacheKey):
    value: Dict[str, Any]
    ttl: Optional[int] = Field(default=None, ge=1, le=86400)


class RetrievalCacheKey(BaseModel):
    query: str = Field(min_length=1)
    filters: Dict[str, Any] = Field(default_factory=dict)
    kb_version: str = Field(min_length=1)


class RetrievalCachePut(RetrievalCacheKey):
    value: Any
    ttl: Optional[int] = Field(default=None, ge=1, le=86400)
