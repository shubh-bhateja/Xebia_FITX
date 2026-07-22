"""
test_schemas.py — Unit tests for Pydantic API schemas (schemas.py)
Tests that schemas correctly validate and reject requests.
"""
import pytest
from pydantic import ValidationError
from schemas import (
    WorkoutGenerateRequest,
    WorkoutSimulateRequest,
    GoalType,
    ScenarioType,
)


# ── WorkoutGenerateRequest ─────────────────────────────────────────────

class TestWorkoutGenerateRequest:

    def test_valid_minimal_request(self):
        req = WorkoutGenerateRequest(
            user_id="user_001",
            exercise_names=["Barbell Squat"],
        )
        assert req.user_id == "user_001"
        assert req.goal == GoalType.HYPERTROPHY       # default
        assert req.duration_minutes == 60              # default

    def test_valid_full_request(self):
        req = WorkoutGenerateRequest(
            user_id="user_002",
            exercise_names=["Bench Press", "Overhead Press"],
            goal=GoalType.STRENGTH,
            duration_minutes=90,
        )
        assert req.goal == GoalType.STRENGTH
        assert req.duration_minutes == 90
        assert len(req.exercise_names) == 2

    def test_missing_user_id_raises_validation_error(self):
        with pytest.raises(ValidationError) as exc_info:
            WorkoutGenerateRequest(exercise_names=["Squat"])
        assert "user_id" in str(exc_info.value)

    def test_empty_exercise_list_raises_validation_error(self):
        with pytest.raises(ValidationError):
            WorkoutGenerateRequest(user_id="user_001", exercise_names=[])

    def test_duration_below_minimum_raises_error(self):
        with pytest.raises(ValidationError):
            WorkoutGenerateRequest(
                user_id="user_001",
                exercise_names=["Squat"],
                duration_minutes=5,  # min is 10
            )

    def test_duration_above_maximum_raises_error(self):
        with pytest.raises(ValidationError):
            WorkoutGenerateRequest(
                user_id="user_001",
                exercise_names=["Squat"],
                duration_minutes=200,  # max is 180
            )

    def test_invalid_goal_raises_error(self):
        with pytest.raises(ValidationError):
            WorkoutGenerateRequest(
                user_id="user_001",
                exercise_names=["Squat"],
                goal="powerlifting",  # not a valid GoalType
            )

    def test_boundary_duration_min(self):
        req = WorkoutGenerateRequest(
            user_id="u", exercise_names=["Squat"], duration_minutes=10
        )
        assert req.duration_minutes == 10

    def test_boundary_duration_max(self):
        req = WorkoutGenerateRequest(
            user_id="u", exercise_names=["Squat"], duration_minutes=180
        )
        assert req.duration_minutes == 180


# ── WorkoutSimulateRequest ─────────────────────────────────────────────

class TestWorkoutSimulateRequest:

    def test_valid_home_scenario(self):
        req = WorkoutSimulateRequest(
            user_id="user_003",
            exercise_names=["Push Up", "Bodyweight Squat"],
            scenario=ScenarioType.HOME,
        )
        assert req.scenario == ScenarioType.HOME

    def test_valid_travel_scenario(self):
        req = WorkoutSimulateRequest(
            user_id="user_003",
            exercise_names=["Jumping Jack"],
            scenario=ScenarioType.TRAVEL,
            duration_minutes=20,
        )
        assert req.scenario == ScenarioType.TRAVEL
        assert req.duration_minutes == 20

    def test_default_scenario_is_gym(self):
        req = WorkoutSimulateRequest(
            user_id="user_004",
            exercise_names=["Deadlift"],
        )
        assert req.scenario == ScenarioType.GYM

    def test_missing_user_id_raises_error(self):
        with pytest.raises(ValidationError):
            WorkoutSimulateRequest(exercise_names=["Push Up"], scenario="home")

    def test_empty_exercise_names_raises_error(self):
        with pytest.raises(ValidationError):
            WorkoutSimulateRequest(
                user_id="user_001", exercise_names=[], scenario="gym"
            )
