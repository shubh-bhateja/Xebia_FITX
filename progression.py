"""Member 2's deterministic, safety-gated progressive-overload engine."""

from dataclasses import dataclass
from typing import Dict, List, Tuple

from models import ExercisePrescription, ProgressionRequest, ProgressionResult


class UnsafePrescriptionError(ValueError):
    """Raised when the Memory Timeline safety decision blocks an exercise."""


@dataclass(frozen=True)
class StrategyDefaults:
    rep_range: Tuple[int, int]
    rest_seconds: int
    tempo: str


class ExerciseCatalog:
    """Small extension point pending the team's canonical exercise database."""
    _muscles: Dict[str, Tuple[str, ...]] = {
        "barbell squat": ("quadriceps", "glutes"), "leg press": ("quadriceps", "glutes"),
        "barbell bench press": ("chest", "triceps", "front delts"),
        "dumbbell bench press": ("chest", "triceps", "front delts"),
        "barbell row": ("lats", "upper back", "biceps"), "lat pulldown": ("lats", "biceps"),
        "romanian deadlift": ("hamstrings", "glutes"),
    }

    def muscle_groups_for(self, exercise_name: str) -> Tuple[str, ...]:
        return self._muscles.get(exercise_name.casefold(), ())

    def alternatives_for(self, exercise_name: str) -> List[str]:
        source = set(self.muscle_groups_for(exercise_name))
        return [name for name, muscles in self._muscles.items()
                if name != exercise_name.casefold() and source.intersection(muscles)] if source else []


class ProgressionEngine:
    DEFAULTS = {
        "hypertrophy": StrategyDefaults((8, 12), 90, "2-0-2-0"),
        "strength": StrategyDefaults((3, 6), 180, "2-1-X-1"),
        "rehab": StrategyDefaults((10, 15), 75, "3-1-3-1"),
        "endurance": StrategyDefaults((12, 20), 60, "2-0-2-0"),
    }

    def generate(self, request: ProgressionRequest) -> ProgressionResult:
        if not request.is_exercise_safe:
            raise UnsafePrescriptionError(request.safety_reason or "Exercise blocked by the Memory Timeline safety gate.")
        if request.goal not in self.DEFAULTS:
            raise ValueError("goal must be one of: hypertrophy, strength, rehab, endurance")
        defaults = self.DEFAULTS[request.goal]
        rep_min, rep_max = request.rep_min or defaults.rep_range[0], request.rep_max or defaults.rep_range[1]
        if rep_min > rep_max:
            raise ValueError("rep_min cannot be greater than rep_max")
        weight, reps, completed_sets = self._last_session(request)
        if weight == 0:
            weight = round(request.profile.estimated_1rm_kg * 0.6, 2) if request.profile.estimated_1rm_kg else 20.0
            reps, completed_sets = rep_min, request.target_sets
        sets, target_reps, target_weight, strategy, rationale = self._progress(
            request, weight, reps, completed_sets, rep_min, rep_max)
        notes = list(request.active_injuries)
        if request.goal == "rehab": notes.append("Keep load controlled; stop if pain increases.")
        return ProgressionResult(
            prescription=ExercisePrescription(exercise_name=request.profile.exercise_name, sets=sets,
                reps=target_reps, weight_kg=target_weight, rest_seconds=defaults.rest_seconds,
                tempo=defaults.tempo, strategy=strategy, rationale=rationale, safety_notes=notes),
            readiness_score=request.readiness.score, requires_review=bool(request.active_injuries))

    def _last_session(self, request: ProgressionRequest) -> Tuple[float, int, int]:
        if not request.profile.history: return 0.0, 0, 0
        latest = max(request.profile.history, key=lambda item: item.date)
        if not latest.sets: return 0.0, 0, 0
        return max(item.weight_kg for item in latest.sets), min(item.reps for item in latest.sets), len(latest.sets)

    def _progress(self, request, weight, achieved_reps, completed_sets, rep_min, rep_max):
        if request.readiness.score < 60:
            return max(1, min(request.target_sets, completed_sets) - 1), rep_min, self._load(weight * .9), "readiness deload", ["Readiness below 60: reduce load by 10% and remove one set."]
        if achieved_reps < rep_min or completed_sets < request.target_sets:
            return request.target_sets, rep_min, self._load(weight * .9), "failure deload", ["Last session missed the minimum target: reduce load by 10% and rebuild."]
        if request.readiness.score < 75:
            return request.target_sets, min(achieved_reps, rep_max), self._load(weight), "readiness hold", ["Readiness is reduced: hold load instead of progressing."]
        if achieved_reps >= rep_max:
            return request.target_sets, rep_min, self._load(weight + (1.25 if weight < 50 else 2.5)), "double progression", ["All work sets reached the rep cap: increase load and reset to the rep floor."]
        return request.target_sets, min(rep_max, achieved_reps + 1), self._load(weight), "double progression", ["Increase repetitions by one while holding load."]

    @staticmethod
    def _load(weight: float) -> float:
        return round(max(0.0, weight) * 4) / 4
