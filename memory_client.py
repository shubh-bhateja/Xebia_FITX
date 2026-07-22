from typing import List, Dict, Any
from datetime import datetime, timedelta

# =====================================================================
# MEMORY INTEGRATION CLIENT
# =====================================================================
# This acts as a mock client to interface with the AI Memory Timeline (MongoDB).
# Role 1 uses this to fetch the raw episodic events needed for analytics.

class AIMemoryClient:
    def __init__(self):
        # In a real environment, this connects to the MongoDB `memory_events` collection.
        # For development, we use mock historical data.
        self._mock_db = [
            {
                "event_type": "workout_completed",
                "timestamp": datetime.utcnow() - timedelta(days=7),
                "data": {
                    "exercises": [
                        {"name": "Barbell Squat", "sets": [{"reps": 5, "weight_kg": 100}, {"reps": 5, "weight_kg": 100}]}
                    ]
                }
            },
            {
                "event_type": "workout_completed",
                "timestamp": datetime.utcnow() - timedelta(days=3),
                "data": {
                    "exercises": [
                        {"name": "Barbell Squat", "sets": [{"reps": 5, "weight_kg": 105}, {"reps": 4, "weight_kg": 105}]}
                    ]
                }
            },
            {
                "event_type": "sleep_logged",
                "timestamp": datetime.utcnow() - timedelta(days=1),
                "data": {"duration_hours": 5.5, "quality": 4} # Poor sleep
            }
        ]

    def get_recent_events_by_type(self, user_id: str, event_type: str, days_back: int = 30) -> List[Dict[str, Any]]:
        """
        Fetches events of a specific type from the Memory Timeline.
        Example: Fetching 'workout_completed' events to analyze past volume.
        """
        cutoff_date = datetime.utcnow() - timedelta(days=days_back)
        return [
            event for event in self._mock_db
            if event["event_type"] == event_type and event["timestamp"] >= cutoff_date
        ]
