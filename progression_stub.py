from models import PerformanceProfile, ReadinessScore
from pydantic import BaseModel

# =====================================================================
# MEMBER 2 INTERFACE CONTRACT (Progression Stub)
# =====================================================================
# This file defines the interface between Member 3 (API layer) and
# Member 2 (The Algorithm Architect).
#
# HOW TO USE:
#   Member 2 should replace the body of ProgressionEngine.prescribe()
#   with their full algorithm. The ExercisePrescription schema and
#   method signature must NOT change — Member 3 depends on them.
# =====================================================================


class ExercisePrescription(BaseModel):
    """
    The output contract from Member 2 -> Member 3.
    Represents the optimal prescription for ONE exercise in the next session.
    """
    exercise_name: str
    sets: int
    reps: int
    weight_kg: float
    rest_seconds: int
    tempo: str          # Format: "eccentric-pause-concentric-pause" e.g. "3-1-2-0"
    progression_reason: str  # Human-readable explanation for WHY this target was chosen


class ProgressionEngine:
    """
    Member 2's core class. Takes a user's historical performance profile and
    current readiness, and prescribes the optimal parameters for the next session.

    STUB IMPLEMENTATION: Uses a simplified double-progression algorithm.
    Member 2 will replace this with the full periodization logic.
    """

    def prescribe(
        self,
        profile: PerformanceProfile,
        readiness: ReadinessScore,
    ) -> ExercisePrescription:
        """
        Given a PerformanceProfile (from Member 1) and a ReadinessScore (from Member 1),
        determine the optimal Sets / Reps / Weight / Rest / Tempo for the next session.

        Args:
            profile:   Aggregated historical performance for a specific exercise.
            readiness: The user's current fatigue and recovery state (0-100 score).

        Returns:
            An ExercisePrescription for the next training session.
        """
        history = profile.history

        # ── Case 1: No history found — start with a safe baseline ──────────
        if not history:
            return ExercisePrescription(
                exercise_name=profile.exercise_name,
                sets=3,
                reps=8,
                weight_kg=20.0,
                rest_seconds=120,
                tempo="2-0-2-0",
                progression_reason=(
                    "No previous session history found. "
                    "Starting with a conservative baseline prescription."
                ),
            )

        last_session = history[-1]
        if not last_session.sets:
            return ExercisePrescription(
                exercise_name=profile.exercise_name,
                sets=3, reps=8, weight_kg=20.0,
                rest_seconds=120, tempo="2-0-2-0",
                progression_reason="Insufficient set data. Using baseline.",
            )

        last_set = last_session.sets[-1]
        current_weight = last_set.weight_kg
        current_reps = last_set.reps

        # ── Case 2: Deload — readiness score is critically low (<60) ────────
        if readiness.score < 60:
            deload_weight = round(current_weight * 0.90, 2)
            deload_reps = max(5, current_reps - 2)
            return ExercisePrescription(
                exercise_name=profile.exercise_name,
                sets=3,
                reps=deload_reps,
                weight_kg=deload_weight,
                rest_seconds=180,
                tempo="3-1-2-0",
                progression_reason=(
                    f"⚠️ Deload prescribed. Readiness score: {readiness.score}/100 "
                    f"({readiness.fatigue_level} fatigue). "
                    f"Reducing load by 10% to {deload_weight}kg and reps to {deload_reps}. "
                    f"Limiting factors: {', '.join(readiness.limiting_factors) or 'None'}."
                ),
            )

        # ── Case 3: Double Progression — reps first, then weight ─────────────
        # Rep target: increase by 1 until cap of 12, then reset to 8 and bump weight.
        REP_CAP = 12
        REP_FLOOR = 8
        WEIGHT_INCREMENT_PERCENT = 0.025  # 2.5% load increase when rep cap hit

        if current_reps < REP_CAP:
            target_reps = current_reps + 1
            target_weight = current_weight
            reason = (
                f"Rep progression: {current_reps} → {target_reps} reps @ {target_weight}kg. "
                f"Weight stays constant until {REP_CAP} reps are achieved."
            )
        else:
            target_reps = REP_FLOOR
            target_weight = round(current_weight * (1 + WEIGHT_INCREMENT_PERCENT), 2)
            reason = (
                f"Load progression: Rep cap ({REP_CAP}) reached. "
                f"Weight increases {current_weight}kg → {target_weight}kg (+2.5%). "
                f"Reps reset to {REP_FLOOR}."
            )

        # ── Adjust sets and rest based on readiness ───────────────────────────
        sets = 3 if readiness.score >= 80 else 2
        rest_seconds = 90 if readiness.score >= 80 else 120

        return ExercisePrescription(
            exercise_name=profile.exercise_name,
            sets=sets,
            reps=target_reps,
            weight_kg=target_weight,
            rest_seconds=rest_seconds,
            tempo="2-0-2-0",
            progression_reason=(
                f"{reason} Readiness: {readiness.score}/100 ({readiness.fatigue_level}). "
                f"Sets: {sets}, Rest: {rest_seconds}s."
            ),
        )
