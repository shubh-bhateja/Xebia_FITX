from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

# =====================================================================
# DATA MODELS FOR PERFORMANCE ANALYTICS
# =====================================================================
# These models act as the strict contract between Role 1 (You) and 
# Role 2 (The Algorithm Architect). By defining these, Role 2 knows 
# exactly what data shape you will hand them.

class ExerciseSet(BaseModel):
    reps: int
    weight_kg: float
    rpe: Optional[float] = None  # Rate of Perceived Exertion (1-10)

class HistoricalExerciseLog(BaseModel):
    """
    Represents a single time a user performed a specific exercise in the past.
    Extracted from a `workout_completed` event in the AI Memory Timeline.
    """
    date: datetime
    exercise_name: str
    sets: List[ExerciseSet]
    
    @property
    def total_volume(self) -> float:
        """Calculates total tonnage (reps * weight) for this exercise session."""
        return sum(s.reps * s.weight_kg for s in self.sets)

class PerformanceProfile(BaseModel):
    """
    The aggregated performance history for a specific exercise over time.
    Role 2 will use this to determine the next weight/reps target.
    """
    user_id: str
    exercise_name: str
    history: List[HistoricalExerciseLog]
    estimated_1rm_kg: float  # The user's current estimated 1 Rep Max
    avg_volume_last_30_days: float

class ReadinessScore(BaseModel):
    """
    A holistic score (0-100) indicating the user's fatigue and recovery state.
    Calculated based on recent sleep and recovery events.
    """
    score: int
    fatigue_level: str  # e.g., 'Low', 'Moderate', 'High'
    limiting_factors: List[str]  # e.g., ['Poor sleep last night', 'High soreness']
