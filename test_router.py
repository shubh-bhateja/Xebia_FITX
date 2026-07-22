"""
test_router.py — Integration tests for FastAPI router endpoints (router.py)
Uses FastAPI TestClient. Mocks WorkoutService to avoid real analytics/LLM calls.
"""
import sys
import os
import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from fastapi.testclient import TestClient


# ── Shared mock data ───────────────────────────────────────────────────

def _make_mock_prescription():
    """Returns a realistic WorkoutPrescription for mocking."""
    from schemas import (
        WorkoutPrescription, ExercisePrescriptionResponse,
        GoalType, ScenarioType,
    )
    return WorkoutPrescription(
        version_id="test-version-001",
        user_id="user_001",
        goal=GoalType.HYPERTROPHY,
        scenario=ScenarioType.GYM,
        prescriptions=[
            ExercisePrescriptionResponse(
                exercise_name="Barbell Squat",
                sets=3,
                reps=9,
                weight_kg=105.0,
                rest_seconds=90,
                tempo="2-0-2-0",
                progression_reason="Double progression: reps 8→9 @ 105kg. Readiness: 85/100.",
                is_blocked=False,
            )
        ],
        readiness_score=85,
        readiness_level="Low",
        limiting_factors=[],
        ai_explanation=(
            "Great progress! Your squat target increases to 9 reps @ 105kg. "
            "Your last 2 sessions hit 8 reps successfully with RPE ≤ 7."
        ),
        total_volume_kg=2835.0,
        created_at=datetime.utcnow(),
    )


def _make_history_item():
    from schemas import WorkoutHistoryItem, GoalType
    return WorkoutHistoryItem(
        version_id="test-version-001",
        user_id="user_001",
        goal=GoalType.HYPERTROPHY,
        exercise_count=1,
        total_volume_kg=2835.0,
        readiness_score=85,
        created_at=datetime.utcnow(),
    )


# ── Client fixture ─────────────────────────────────────────────────────

@pytest.fixture
def client():
    """
    Creates a TestClient with the WorkoutService and LLMFormatter fully mocked.
    This ensures router tests don't hit real Gemini or analytics pipelines.
    """
    with patch("service.LLMFormatter"), \
         patch("router._service") as mock_svc:

        mock_svc.generate_workout.return_value = _make_mock_prescription()
        mock_svc.simulate_workout.return_value = _make_mock_prescription()
        mock_svc.get_workout_history.return_value = [_make_history_item()]
        mock_svc.get_workout_by_version.return_value = _make_mock_prescription()

        from main import app
        yield TestClient(app), mock_svc


# ── Health Check ───────────────────────────────────────────────────────

class TestHealthCheck:

    def test_root_returns_ok(self, client):
        tc, _ = client
        response = tc.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "version" in data


# ── POST /generate ─────────────────────────────────────────────────────

class TestGenerateEndpoint:

    def test_generate_returns_201(self, client):
        tc, _ = client
        payload = {
            "user_id": "user_001",
            "exercise_names": ["Barbell Squat"],
            "goal": "hypertrophy",
            "duration_minutes": 60,
        }
        response = tc.post("/api/v1/workouts/generate", json=payload)
        assert response.status_code == 201

    def test_generate_response_has_version_id(self, client):
        tc, _ = client
        payload = {"user_id": "user_001", "exercise_names": ["Barbell Squat"]}
        response = tc.post("/api/v1/workouts/generate", json=payload)
        data = response.json()
        assert "version_id" in data
        assert data["version_id"] == "test-version-001"

    def test_generate_response_has_ai_explanation(self, client):
        tc, _ = client
        payload = {"user_id": "user_001", "exercise_names": ["Barbell Squat"]}
        response = tc.post("/api/v1/workouts/generate", json=payload)
        data = response.json()
        assert "ai_explanation" in data
        assert len(data["ai_explanation"]) > 0

    def test_generate_response_has_prescriptions(self, client):
        tc, _ = client
        payload = {"user_id": "user_001", "exercise_names": ["Barbell Squat"]}
        response = tc.post("/api/v1/workouts/generate", json=payload)
        data = response.json()
        assert "prescriptions" in data
        assert len(data["prescriptions"]) == 1

    def test_generate_missing_user_id_returns_422(self, client):
        tc, _ = client
        payload = {"exercise_names": ["Barbell Squat"]}
        response = tc.post("/api/v1/workouts/generate", json=payload)
        assert response.status_code == 422

    def test_generate_empty_exercise_list_returns_422(self, client):
        tc, _ = client
        payload = {"user_id": "user_001", "exercise_names": []}
        response = tc.post("/api/v1/workouts/generate", json=payload)
        assert response.status_code == 422

    def test_generate_duration_below_min_returns_422(self, client):
        tc, _ = client
        payload = {
            "user_id": "user_001",
            "exercise_names": ["Squat"],
            "duration_minutes": 5,
        }
        response = tc.post("/api/v1/workouts/generate", json=payload)
        assert response.status_code == 422

    def test_generate_invalid_goal_returns_422(self, client):
        tc, _ = client
        payload = {
            "user_id": "user_001",
            "exercise_names": ["Squat"],
            "goal": "powerlifting",
        }
        response = tc.post("/api/v1/workouts/generate", json=payload)
        assert response.status_code == 422

    def test_generate_calls_service_once(self, client):
        tc, mock_svc = client
        payload = {"user_id": "user_001", "exercise_names": ["Squat"]}
        tc.post("/api/v1/workouts/generate", json=payload)
        mock_svc.generate_workout.assert_called_once()


# ── POST /simulate ─────────────────────────────────────────────────────

class TestSimulateEndpoint:

    def test_simulate_returns_200(self, client):
        tc, _ = client
        payload = {
            "user_id": "user_001",
            "exercise_names": ["Push Up"],
            "scenario": "home",
            "duration_minutes": 30,
        }
        response = tc.post("/api/v1/workouts/simulate", json=payload)
        assert response.status_code == 200

    def test_simulate_response_has_version_id(self, client):
        tc, _ = client
        payload = {
            "user_id": "user_001",
            "exercise_names": ["Push Up"],
            "scenario": "travel",
        }
        response = tc.post("/api/v1/workouts/simulate", json=payload)
        assert "version_id" in response.json()

    def test_simulate_invalid_scenario_returns_422(self, client):
        tc, _ = client
        payload = {
            "user_id": "user_001",
            "exercise_names": ["Push Up"],
            "scenario": "mars",
        }
        response = tc.post("/api/v1/workouts/simulate", json=payload)
        assert response.status_code == 422


# ── GET /history/{user_id} ─────────────────────────────────────────────

class TestHistoryEndpoint:

    def test_history_returns_200(self, client):
        tc, _ = client
        response = tc.get("/api/v1/workouts/history/user_001")
        assert response.status_code == 200

    def test_history_returns_list(self, client):
        tc, _ = client
        response = tc.get("/api/v1/workouts/history/user_001")
        assert isinstance(response.json(), list)

    def test_history_items_have_version_id(self, client):
        tc, _ = client
        response = tc.get("/api/v1/workouts/history/user_001")
        items = response.json()
        if items:
            assert "version_id" in items[0]

    def test_history_empty_user_returns_empty_list(self, client):
        tc, mock_svc = client
        mock_svc.get_workout_history.return_value = []
        response = tc.get("/api/v1/workouts/history/unknown_user")
        assert response.status_code == 200
        assert response.json() == []


# ── GET /{version_id} ─────────────────────────────────────────────────

class TestGetByVersionEndpoint:

    def test_get_existing_version_returns_200(self, client):
        tc, _ = client
        response = tc.get("/api/v1/workouts/test-version-001")
        assert response.status_code == 200

    def test_get_existing_version_returns_correct_id(self, client):
        tc, _ = client
        response = tc.get("/api/v1/workouts/test-version-001")
        assert response.json()["version_id"] == "test-version-001"

    def test_get_nonexistent_version_returns_404(self, client):
        tc, mock_svc = client
        mock_svc.get_workout_by_version.return_value = None
        response = tc.get("/api/v1/workouts/does-not-exist")
        assert response.status_code == 404

    def test_get_version_has_prescriptions_field(self, client):
        tc, _ = client
        response = tc.get("/api/v1/workouts/test-version-001")
        data = response.json()
        assert "prescriptions" in data
        assert "ai_explanation" in data
        assert "readiness_score" in data
