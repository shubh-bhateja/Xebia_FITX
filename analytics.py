from typing import List
from models import HistoricalExerciseLog, ExerciseSet, PerformanceProfile, ReadinessScore
from memory_client import AIMemoryClient

class PerformanceAnalytics:
    """
    Role 1 Core Logic: Translates raw timeline events into actionable fitness metrics.
    """
    def __init__(self, memory_client: AIMemoryClient):
        self.memory = memory_client

    def _estimate_1rm(self, weight_kg: float, reps: int) -> float:
        """
        Uses the Epley formula to estimate 1 Rep Max.
        1RM = weight * (1 + reps/30)
        """
        if reps == 1:
            return weight_kg
        return round(weight_kg * (1 + (reps / 30.0)), 2)

    def calculate_performance_profile(self, user_id: str, exercise_name: str) -> PerformanceProfile:
        """
        Aggregates past workouts for a specific exercise to build a profile.
        Role 2 (The Algorithm) will call this to decide how to overload the next workout.
        """
        # 1. Fetch raw events from AI Memory Timeline
        workout_events = self.memory.get_recent_events_by_type(user_id, "workout_completed", days_back=30)
        
        history: List[HistoricalExerciseLog] = []
        max_1rm = 0.0
        total_volume = 0.0

        # 2. Process events into analytical logs
        for event in workout_events:
            for ex in event["data"]["exercises"]:
                if ex["name"].lower() == exercise_name.lower():
                    sets = [ExerciseSet(**s) for s in ex["sets"]]
                    log = HistoricalExerciseLog(
                        date=event["timestamp"],
                        exercise_name=ex["name"],
                        sets=sets
                    )
                    history.append(log)
                    total_volume += log.total_volume
                    
                    # Track the highest estimated 1RM achieved in this window
                    for s in sets:
                        est = self._estimate_1rm(s.weight_kg, s.reps)
                        if est > max_1rm:
                            max_1rm = est

        avg_volume = total_volume / len(history) if history else 0.0

        return PerformanceProfile(
            user_id=user_id,
            exercise_name=exercise_name,
            history=history,
            estimated_1rm_kg=max_1rm,
            avg_volume_last_30_days=round(avg_volume, 2)
        )

    def calculate_readiness_score(self, user_id: str) -> ReadinessScore:
        """
        Analyzes sleep and recovery events to determine if the Progressive Overload Engine 
        should prescribe a hard workout or a deload.
        """
        sleep_events = self.memory.get_recent_events_by_type(user_id, "sleep_logged", days_back=3)
        
        score = 100
        factors = []

        # Simple algorithm: penalize readiness for poor sleep
        for event in sleep_events:
            duration = event["data"].get("duration_hours", 8)
            if duration < 6.0:
                score -= 15
                factors.append("Low sleep duration detected recently.")

        fatigue_level = "Low"
        if score < 70:
            fatigue_level = "High"
        elif score < 90:
            fatigue_level = "Moderate"

        return ReadinessScore(
            score=max(0, score),
            fatigue_level=fatigue_level,
            limiting_factors=list(set(factors))
        )
