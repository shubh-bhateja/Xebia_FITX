import uuid
from typing import List, Dict, Optional, Tuple

from analytics import PerformanceAnalytics
from memory_client import AIMemoryClient
from models import ProgressionRequest, ReadinessScore
from progression import ProgressionEngine
from llm_formatter import LLMFormatter
from schemas import (
    WorkoutGenerateRequest,
    WorkoutSimulateRequest,
    WorkoutPrescription,
    ExercisePrescriptionResponse,
    WorkoutHistoryItem,
    GoalType,
    ScenarioType,
)

# =====================================================================
# MEMBER 3: WORKOUT SERVICE — Orchestration Layer
# =====================================================================
# The WorkoutService wires together all POE components:
#   Member 1 (PerformanceAnalytics) → Member 2 (ProgressionEngine) →
#   Injury conflict detection → Gemini LLM → Version store
# =====================================================================


# ── In-memory version store (MVP) ─────────────────────────────────────
# Each call to generate_workout() writes an immutable entry here.
# In production this would be a MongoDB collection with soft-delete support.
_workout_store: Dict[str, WorkoutPrescription] = {}


# ── Injury conflict map ────────────────────────────────────────────────
# Maps injured body part keywords → exercises that must be blocked.
# Aligned with the BRD's "Workout Conflict Detection" feature.
INJURY_EXERCISE_MAP: Dict[str, List[str]] = {
    "knee":       ["barbell squat", "leg press", "lunges", "jumping", "step up"],
    "shoulder":   ["military press", "overhead press", "lateral raise",
                   "bench press", "dumbbell press", "arnold press"],
    "lower back": ["deadlift", "romanian deadlift", "good morning",
                   "bent over row", "hyperextension"],
    "wrist":      ["barbell curl", "wrist curl", "push up", "front raise"],
    "ankle":      ["calf raise", "box jump", "running", "sprinting"],
}


class WorkoutService:
    """
    Orchestrates the full Progressive Overload Engine pipeline.

    Flow for generate_workout():
      1. Fetch active injuries from Memory Timeline
      2. For each exercise:
           a. Check injury conflict → block if flagged
           b. Calculate PerformanceProfile (Member 1)
           c. Prescribe next parameters (Member 2)
      3. Calculate ReadinessScore (Member 1)
      4. Generate Gemini explanation (Member 3)
      5. Persist immutable version → return WorkoutPrescription
    """

    def __init__(self):
        self.memory_client = AIMemoryClient()
        self.analytics     = PerformanceAnalytics(self.memory_client)
        self.engine        = ProgressionEngine()
        self.llm           = LLMFormatter()

    # ── Private: Injury Conflict Detection ────────────────────────────

    def _get_active_injuries(self, user_id: str) -> List[str]:
        """
        Queries the Memory Timeline for 'injury_reported' events in the last 30 days.
        Returns a list of body part keywords (e.g. ["knee", "shoulder"]).
        """
        events = self.memory_client.get_recent_events_by_type(
            user_id, "injury_reported", days_back=30
        )
        return [
            event.get("data", {}).get("body_part", "").lower()
            for event in events
            if event.get("data", {}).get("body_part")
        ]

    def _check_injury_conflict(
        self, exercise_name: str, injuries: List[str]
    ) -> Tuple[bool, str]:
        """
        Checks if a given exercise conflicts with any active injury.

        Returns:
            (is_blocked: bool, block_reason: str)
        """
        exercise_lower = exercise_name.lower()
        for injury in injuries:
            for body_part, blocked_exercises in INJURY_EXERCISE_MAP.items():
                if body_part in injury:
                    for blocked in blocked_exercises:
                        if blocked in exercise_lower:
                            return (
                                True,
                                f"Blocked due to active {injury} injury. "
                                f"{exercise_name} places stress on the {body_part}. "
                                f"Please avoid until medically cleared.",
                            )
        return False, ""

    # ── Private: Core Prescription Builder ────────────────────────────

    def _build_prescriptions(
        self,
        user_id: str,
        exercise_names: List[str],
        injuries: List[str],
        goal: GoalType,
    ) -> Tuple[List[ExercisePrescriptionResponse], ReadinessScore, float]:
        """
        Runs the analytics + progression engine for each exercise.

        Returns:
            (prescriptions, readiness_score, total_volume_kg)
        """
        readiness = self.analytics.calculate_readiness_score(user_id)
        prescriptions: List[ExercisePrescriptionResponse] = []
        total_volume = 0.0

        for exercise_name in exercise_names:
            is_blocked, block_reason = self._check_injury_conflict(exercise_name, injuries)

            if is_blocked:
                prescriptions.append(
                    ExercisePrescriptionResponse(
                        exercise_name=exercise_name,
                        sets=0,
                        reps=0,
                        weight_kg=0.0,
                        rest_seconds=0,
                        tempo="N/A",
                        progression_reason="Exercise blocked due to active injury constraint.",
                        is_blocked=True,
                        block_reason=block_reason,
                    )
                )
                continue

            # Member 1: build performance profile
            profile = self.analytics.calculate_performance_profile(user_id, exercise_name)

            # Member 2: prescribe next session parameters
            result = self.engine.generate(ProgressionRequest(
                profile=profile, readiness=readiness, goal=goal.value,
                active_injuries=injuries, is_exercise_safe=True,
            ))
            prescription = result.prescription

            # Accumulate volume (only for non-blocked exercises)
            total_volume += prescription.sets * prescription.reps * prescription.weight_kg

            prescriptions.append(
                ExercisePrescriptionResponse(
                    exercise_name=prescription.exercise_name,
                    sets=prescription.sets,
                    reps=prescription.reps,
                    weight_kg=prescription.weight_kg,
                    rest_seconds=prescription.rest_seconds,
                    tempo=prescription.tempo,
                    progression_reason=f"{prescription.strategy}: {' '.join(prescription.rationale)}",
                    is_blocked=False,
                )
            )

        return prescriptions, readiness, round(total_volume, 2)

    # ── Public: Generate Workout ───────────────────────────────────────

    def generate_workout(self, request: WorkoutGenerateRequest) -> WorkoutPrescription:
        """
        Full pipeline: analytics → progression → conflict check → LLM → version store.
        Creates an immutable versioned prescription.
        """
        injuries = self._get_active_injuries(request.user_id)
        prescriptions, readiness, total_volume = self._build_prescriptions(
            request.user_id, request.exercise_names, injuries, request.goal
        )

        ai_explanation = self.llm.generate_explanation(
            user_id=request.user_id,
            goal=request.goal.value,
            prescriptions=prescriptions,
            readiness_score=readiness.score,
            readiness_level=readiness.fatigue_level,
            limiting_factors=readiness.limiting_factors,
        )

        version_id = str(uuid.uuid4())
        workout = WorkoutPrescription(
            version_id=version_id,
            user_id=request.user_id,
            goal=request.goal,
            scenario=ScenarioType.GYM,
            prescriptions=prescriptions,
            readiness_score=readiness.score,
            readiness_level=readiness.fatigue_level,
            limiting_factors=readiness.limiting_factors,
            ai_explanation=ai_explanation,
            total_volume_kg=total_volume,
        )

        # Persist immutable version
        _workout_store[version_id] = workout
        return workout

    # ── Public: Simulate Workout ───────────────────────────────────────

    def simulate_workout(self, request: WorkoutSimulateRequest) -> WorkoutPrescription:
        """
        Runs the full pipeline for a given scenario (home/gym/travel) WITHOUT persisting.
        Useful for the BRD's "Workout Simulator" feature — What if I only have 20 min?
        Simulation version_ids are prefixed with "SIM-" and are never stored.
        """
        injuries = self._get_active_injuries(request.user_id)
        prescriptions, readiness, total_volume = self._build_prescriptions(
            request.user_id, request.exercise_names, injuries, request.goal
        )

        ai_explanation = self.llm.generate_explanation(
            user_id=request.user_id,
            goal=request.goal.value,
            prescriptions=prescriptions,
            readiness_score=readiness.score,
            readiness_level=readiness.fatigue_level,
            limiting_factors=readiness.limiting_factors,
        )

        # Simulation: not persisted, prefixed version_id for clarity
        return WorkoutPrescription(
            version_id=f"SIM-{str(uuid.uuid4())[:8].upper()}",
            user_id=request.user_id,
            goal=request.goal,
            scenario=request.scenario,
            prescriptions=prescriptions,
            readiness_score=readiness.score,
            readiness_level=readiness.fatigue_level,
            limiting_factors=readiness.limiting_factors,
            ai_explanation=ai_explanation,
            total_volume_kg=total_volume,
        )

    # ── Public: Version History ────────────────────────────────────────

    def get_workout_history(self, user_id: str) -> List[WorkoutHistoryItem]:
        """
        Returns lightweight summaries of all stored (non-simulated) workouts for a user.
        Sorted by creation time — newest first.
        """
        user_workouts = [
            w for w in _workout_store.values() if w.user_id == user_id
        ]
        user_workouts.sort(key=lambda w: w.created_at, reverse=True)

        return [
            WorkoutHistoryItem(
                version_id=w.version_id,
                user_id=w.user_id,
                goal=w.goal,
                exercise_count=len(w.prescriptions),
                total_volume_kg=w.total_volume_kg,
                readiness_score=w.readiness_score,
                created_at=w.created_at,
            )
            for w in user_workouts
        ]

    def get_workout_by_version(self, version_id: str) -> Optional[WorkoutPrescription]:
        """
        Retrieves the full immutable workout prescription for a given version ID.
        Returns None if not found.
        """
        return _workout_store.get(version_id)
