import uuid
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
from enum import Enum

# =====================================================================
# MEMBER 3: API REQUEST / RESPONSE SCHEMAS
# =====================================================================
# These schemas define the strict HTTP contract for the POE API.
# They are SEPARATE from models.py (Member 1's internal data layer).
# =====================================================================


# ── Enums ─────────────────────────────────────────────────────────────

class GoalType(str, Enum):
    HYPERTROPHY = "hypertrophy"
    STRENGTH    = "strength"
    REHAB       = "rehab"
    ENDURANCE   = "endurance"


class ScenarioType(str, Enum):
    GYM    = "gym"
    HOME   = "home"
    TRAVEL = "travel"


# ── Request Schemas ────────────────────────────────────────────────────

class WorkoutGenerateRequest(BaseModel):
    """
    POST /api/v1/workouts/generate

    Triggers the full POE pipeline:
      analytics → progression → injury check → LLM explanation → version stored.
    """
    user_id: str = Field(..., description="Unique user identifier")
    exercise_names: List[str] = Field(
        ...,
        min_length=1,
        description="Ordered list of exercises to prescribe (e.g. ['Barbell Squat', 'Bench Press'])",
    )
    goal: GoalType = Field(
        default=GoalType.HYPERTROPHY,
        description="User's current training goal — drives the progression strategy",
    )
    duration_minutes: Optional[int] = Field(
        default=60,
        ge=10,
        le=180,
        description="Target session duration in minutes (10–180)",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "user_id": "user_001",
                "exercise_names": ["Barbell Squat", "Bench Press"],
                "goal": "hypertrophy",
                "duration_minutes": 60,
            }
        }
    }


class WorkoutSimulateRequest(BaseModel):
    """
    POST /api/v1/workouts/simulate

    Runs the full progression engine for a what-if scenario.
    Result is NOT stored in the version history.
    """
    user_id: str = Field(..., description="Unique user identifier")
    exercise_names: List[str] = Field(..., min_length=1)
    goal: GoalType = Field(default=GoalType.HYPERTROPHY)
    duration_minutes: Optional[int] = Field(default=45, ge=10, le=180)
    scenario: ScenarioType = Field(
        default=ScenarioType.GYM,
        description="Environment context — affects exercise selection context",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "user_id": "user_001",
                "exercise_names": ["Push Up", "Bodyweight Squat"],
                "goal": "endurance",
                "duration_minutes": 30,
                "scenario": "home",
            }
        }
    }


# ── Response Schemas ───────────────────────────────────────────────────

class ExercisePrescriptionResponse(BaseModel):
    """
    The per-exercise component of a WorkoutPrescription.
    May be blocked if an active injury conflict is detected.
    """
    exercise_name: str
    sets: int
    reps: int
    weight_kg: float
    rest_seconds: int
    tempo: str          # e.g. "3-1-2-0" (eccentric-pause-concentric-pause)
    progression_reason: str  # Why this target was chosen (from Member 2)
    is_blocked: bool = False
    block_reason: Optional[str] = None  # Populated only when is_blocked=True


class WorkoutPrescription(BaseModel):
    """
    The full versioned workout prescription returned by the POE.
    Immutable once stored — each generation call creates a new version.
    """
    version_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        description="Unique immutable version identifier (like a Git commit hash)",
    )
    user_id: str
    goal: GoalType
    scenario: ScenarioType = ScenarioType.GYM
    prescriptions: List[ExercisePrescriptionResponse]
    readiness_score: int        = Field(..., ge=0, le=100)
    readiness_level: str        # e.g. "Low", "Moderate", "High"
    limiting_factors: List[str] # e.g. ["Low sleep duration detected recently."]
    ai_explanation: str         # Gemini-generated coach briefing
    total_volume_kg: float      # Sum of sets × reps × weight across all exercises
    created_at: datetime        = Field(default_factory=datetime.utcnow)


class WorkoutHistoryItem(BaseModel):
    """
    Lightweight summary of a versioned workout — used in the history list endpoint.
    """
    version_id: str
    user_id: str
    goal: GoalType
    exercise_count: int
    total_volume_kg: float
    readiness_score: int
    created_at: datetime
