from fastapi import APIRouter, HTTPException, status
from typing import List

from schemas import (
    WorkoutGenerateRequest,
    WorkoutSimulateRequest,
    WorkoutPrescription,
    WorkoutHistoryItem,
)
from service import WorkoutService
from progression import UnsafePrescriptionError

# =====================================================================
# MEMBER 3: FASTAPI ROUTER — Progressive Overload Engine Endpoints
# =====================================================================

router = APIRouter(
    prefix="/api/v1/workouts",
    tags=["Progressive Overload Engine"],
)

# Singleton service instance (shared across requests)
_service = WorkoutService()


# ── POST /generate ─────────────────────────────────────────────────────

@router.post(
    "/generate",
    response_model=WorkoutPrescription,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a new workout prescription",
    description=(
        "Runs the full POE pipeline for the given user and exercises:\n\n"
        "1. Checks active injuries from the Memory Timeline (conflict detection)\n"
        "2. Calculates performance profile and readiness score (Member 1)\n"
        "3. Applies progressive overload logic (Member 2)\n"
        "4. Generates a Gemini AI explanation of *why* each parameter was chosen\n"
        "5. Stores and returns an immutable versioned `WorkoutPrescription`\n\n"
        "Each call creates a new `version_id` — like a Git commit for your workout."
    ),
    responses={
        201: {"description": "Workout prescription created and versioned"},
        422: {"description": "Validation error — check required fields"},
        500: {"description": "Internal pipeline error"},
    },
)
def generate_workout(request: WorkoutGenerateRequest) -> WorkoutPrescription:
    try:
        return _service.generate_workout(request)
    except UnsafePrescriptionError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Workout generation failed: {str(exc)}",
        )


# ── POST /simulate ─────────────────────────────────────────────────────

@router.post(
    "/simulate",
    response_model=WorkoutPrescription,
    status_code=status.HTTP_200_OK,
    summary="Simulate a workout for a scenario",
    description=(
        "Runs the full progression engine for a given scenario (gym / home / travel) "
        "**without persisting** the result.\n\n"
        "Implements the BRD's 'Workout Simulator' feature — e.g. "
        "'What would my workout look like if I only have 20 minutes at home?'\n\n"
        "Simulation `version_id`s are prefixed with `SIM-` and do NOT appear in history."
    ),
    responses={
        200: {"description": "Simulated workout prescription (not stored)"},
        422: {"description": "Validation error"},
        500: {"description": "Internal pipeline error"},
    },
)
def simulate_workout(request: WorkoutSimulateRequest) -> WorkoutPrescription:
    try:
        return _service.simulate_workout(request)
    except UnsafePrescriptionError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Simulation failed: {str(exc)}",
        )


# ── GET /history/{user_id} ─────────────────────────────────────────────

@router.get(
    "/history/{user_id}",
    response_model=List[WorkoutHistoryItem],
    status_code=status.HTTP_200_OK,
    summary="Get versioned workout history for a user",
    description=(
        "Returns lightweight summaries of all generated (non-simulated) workouts "
        "for the given user, sorted newest-first.\n\n"
        "Implements the BRD's 'Workout Version Control' feature — "
        "compare, rollback, and inspect AI decision history."
    ),
)
def get_workout_history(user_id: str) -> List[WorkoutHistoryItem]:
    return _service.get_workout_history(user_id)


# ── GET /{version_id} ─────────────────────────────────────────────────

@router.get(
    "/{version_id}",
    response_model=WorkoutPrescription,
    status_code=status.HTTP_200_OK,
    summary="Get a specific workout version",
    description=(
        "Retrieves the full immutable `WorkoutPrescription` for a given `version_id`.\n\n"
        "Use this to inspect any historical version, including the full Gemini AI explanation "
        "and per-exercise progression reasoning."
    ),
    responses={
        200: {"description": "Full workout prescription for the given version"},
        404: {"description": "Version not found"},
    },
)
def get_workout_by_version(version_id: str) -> WorkoutPrescription:
    workout = _service.get_workout_by_version(version_id)
    if not workout:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workout version '{version_id}' not found. "
                   f"Note: simulated workouts (SIM-*) are not persisted.",
        )
    return workout
