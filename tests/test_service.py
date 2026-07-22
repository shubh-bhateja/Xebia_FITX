"""
test_service.py — Unit tests for WorkoutService (service.py)
Mocks the LLMFormatter to avoid real Gemini API calls.
Uses the real PerformanceAnalytics + ProgressionEngine (no mocks) to test the full pipeline.
"""
import sys
import os
import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta

# Ensure Xebia_FITX/ is on the path when running from project root
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from schemas import WorkoutGenerateRequest, WorkoutSimulateRequest, GoalType, ScenarioType


# ── Fixture: patched WorkoutService (LLM mocked) ──────────────────────

@pytest.fixture
def service():
    """
    Creates a WorkoutService with the Gemini LLM mocked out.
    All other components (PerformanceAnalytics, ProgressionEngine) are real.
    """
    with patch("service.LLMFormatter") as MockLLM:
        mock_llm_instance = MagicMock()
        mock_llm_instance.generate_explanation.return_value = (
            "Great session! Progressive overload applied. Keep pushing."
        )
        MockLLM.return_value = mock_llm_instance

        from service import WorkoutService
        svc = WorkoutService()
        yield svc


# ── generate_workout ───────────────────────────────────────────────────

class TestGenerateWorkout:

    def test_returns_workout_prescription(self, service):
        req = WorkoutGenerateRequest(
            user_id="user_001",
            exercise_names=["Barbell Squat"],
            goal=GoalType.HYPERTROPHY,
        )
        result = service.generate_workout(req)
        assert result.version_id is not None
        assert result.user_id == "user_001"
        assert result.goal == GoalType.HYPERTROPHY
        assert len(result.prescriptions) == 1

    def test_ai_explanation_is_populated(self, service):
        req = WorkoutGenerateRequest(
            user_id="user_001",
            exercise_names=["Barbell Squat"],
        )
        result = service.generate_workout(req)
        assert len(result.ai_explanation) > 0

    def test_version_id_is_unique_per_call(self, service):
        req = WorkoutGenerateRequest(
            user_id="user_001", exercise_names=["Barbell Squat"]
        )
        r1 = service.generate_workout(req)
        r2 = service.generate_workout(req)
        assert r1.version_id != r2.version_id

    def test_version_is_persisted_and_retrievable(self, service):
        req = WorkoutGenerateRequest(
            user_id="user_persist",
            exercise_names=["Bench Press"],
        )
        result = service.generate_workout(req)
        fetched = service.get_workout_by_version(result.version_id)
        assert fetched is not None
        assert fetched.version_id == result.version_id
        assert fetched.user_id == "user_persist"

    def test_total_volume_is_non_negative(self, service):
        req = WorkoutGenerateRequest(
            user_id="user_001",
            exercise_names=["Barbell Squat"],
        )
        result = service.generate_workout(req)
        assert result.total_volume_kg >= 0.0

    def test_readiness_score_in_valid_range(self, service):
        req = WorkoutGenerateRequest(
            user_id="user_001",
            exercise_names=["Barbell Squat"],
        )
        result = service.generate_workout(req)
        assert 0 <= result.readiness_score <= 100

    def test_multiple_exercises_all_prescribed(self, service):
        req = WorkoutGenerateRequest(
            user_id="user_001",
            exercise_names=["Barbell Squat", "Bench Press"],
        )
        result = service.generate_workout(req)
        assert len(result.prescriptions) == 2
        names = [p.exercise_name for p in result.prescriptions]
        assert "Barbell Squat" in names
        assert "Bench Press" in names


# ── Injury Conflict Detection ──────────────────────────────────────────

class TestInjuryConflict:

    def test_knee_injury_blocks_barbell_squat(self, service):
        # Inject a knee injury event into the mock memory client
        service.memory_client._mock_db.append({
            "event_type": "injury_reported",
            "timestamp": datetime.utcnow(),
            "data": {"body_part": "knee", "severity": "moderate"},
        })
        req = WorkoutGenerateRequest(
            user_id="user_001",
            exercise_names=["Barbell Squat"],
            goal=GoalType.REHAB,
        )
        result = service.generate_workout(req)
        squat = next(p for p in result.prescriptions if p.exercise_name == "Barbell Squat")
        assert squat.is_blocked is True
        assert "knee" in squat.block_reason.lower()

    def test_shoulder_injury_blocks_overhead_press(self, service):
        service.memory_client._mock_db.append({
            "event_type": "injury_reported",
            "timestamp": datetime.utcnow(),
            "data": {"body_part": "shoulder", "severity": "mild"},
        })
        req = WorkoutGenerateRequest(
            user_id="user_001",
            exercise_names=["Overhead Press"],
        )
        result = service.generate_workout(req)
        press = next(p for p in result.prescriptions if p.exercise_name == "Overhead Press")
        assert press.is_blocked is True
        assert "shoulder" in press.block_reason.lower()

    def test_unrelated_exercise_not_blocked_with_injury(self, service):
        """Knee injury should NOT block Bench Press."""
        service.memory_client._mock_db.append({
            "event_type": "injury_reported",
            "timestamp": datetime.utcnow(),
            "data": {"body_part": "knee", "severity": "moderate"},
        })
        req = WorkoutGenerateRequest(
            user_id="user_001",
            exercise_names=["Bench Press"],
        )
        result = service.generate_workout(req)
        bench = next(p for p in result.prescriptions if p.exercise_name == "Bench Press")
        assert bench.is_blocked is False

    def test_blocked_exercise_has_zero_volume(self, service):
        service.memory_client._mock_db.append({
            "event_type": "injury_reported",
            "timestamp": datetime.utcnow(),
            "data": {"body_part": "knee", "severity": "severe"},
        })
        req = WorkoutGenerateRequest(
            user_id="user_001",
            exercise_names=["Barbell Squat"],
        )
        result = service.generate_workout(req)
        squat = next(p for p in result.prescriptions if p.exercise_name == "Barbell Squat")
        assert squat.sets == 0
        assert squat.weight_kg == 0.0


# ── Readiness & Deload ─────────────────────────────────────────────────

class TestReadinessAndDeload:

    def test_poor_sleep_lowers_readiness(self, service):
        """5 nights of poor sleep should drop readiness below 70."""
        for i in range(5):
            service.memory_client._mock_db.append({
                "event_type": "sleep_logged",
                "timestamp": datetime.utcnow() - timedelta(days=i),
                "data": {"duration_hours": 3.5, "quality": 2},
            })
        req = WorkoutGenerateRequest(
            user_id="user_001",
            exercise_names=["Barbell Squat"],
        )
        result = service.generate_workout(req)
        assert result.readiness_score < 70

    def test_critically_low_readiness_triggers_deload(self, service):
        """
        Tank the readiness score and verify the stub prescribes a deload
        (weight reduced, 'deload' in reason, or increased rest time).
        """
        for i in range(7):
            service.memory_client._mock_db.append({
                "event_type": "sleep_logged",
                "timestamp": datetime.utcnow() - timedelta(days=i),
                "data": {"duration_hours": 2.0, "quality": 1},
            })
        req = WorkoutGenerateRequest(
            user_id="user_001",
            exercise_names=["Barbell Squat"],
        )
        result = service.generate_workout(req)
        active = [p for p in result.prescriptions if not p.is_blocked]
        if active:
            squat = active[0]
            assert "deload" in squat.progression_reason.lower() or squat.rest_seconds >= 150


# ── simulate_workout ───────────────────────────────────────────────────

class TestSimulateWorkout:

    def test_simulate_returns_prescription(self, service):
        req = WorkoutSimulateRequest(
            user_id="user_sim",
            exercise_names=["Push Up"],
            scenario=ScenarioType.HOME,
        )
        result = service.simulate_workout(req)
        assert result is not None
        assert len(result.prescriptions) == 1

    def test_simulate_version_id_has_sim_prefix(self, service):
        req = WorkoutSimulateRequest(
            user_id="user_sim",
            exercise_names=["Push Up"],
            scenario=ScenarioType.HOME,
        )
        result = service.simulate_workout(req)
        assert result.version_id.startswith("SIM-")

    def test_simulate_not_in_history(self, service):
        req = WorkoutSimulateRequest(
            user_id="user_sim_only",
            exercise_names=["Push Up"],
            scenario=ScenarioType.TRAVEL,
        )
        result = service.simulate_workout(req)
        history = service.get_workout_history("user_sim_only")
        sim_ids = [h.version_id for h in history]
        assert result.version_id not in sim_ids

    def test_simulate_respects_scenario(self, service):
        req = WorkoutSimulateRequest(
            user_id="user_001",
            exercise_names=["Bench Press"],
            scenario=ScenarioType.TRAVEL,
        )
        result = service.simulate_workout(req)
        assert result.scenario == ScenarioType.TRAVEL


# ── get_workout_history ────────────────────────────────────────────────

class TestWorkoutHistory:

    def test_history_only_returns_correct_user(self, service):
        req_alice = WorkoutGenerateRequest(
            user_id="alice", exercise_names=["Bench Press"]
        )
        req_bob = WorkoutGenerateRequest(
            user_id="bob", exercise_names=["Deadlift"]
        )
        service.generate_workout(req_alice)
        service.generate_workout(req_bob)

        alice_history = service.get_workout_history("alice")
        assert all(h.user_id == "alice" for h in alice_history)

    def test_history_is_sorted_newest_first(self, service):
        req = WorkoutGenerateRequest(user_id="time_user", exercise_names=["Squat"])
        service.generate_workout(req)
        service.generate_workout(req)
        history = service.get_workout_history("time_user")
        if len(history) >= 2:
            assert history[0].created_at >= history[1].created_at

    def test_get_by_version_not_found_returns_none(self, service):
        result = service.get_workout_by_version("does-not-exist-abc")
        assert result is None
