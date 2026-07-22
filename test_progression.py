import unittest
from datetime import datetime, timedelta, timezone

from models import ExerciseSet, HistoricalExerciseLog, PerformanceProfile, ProgressionRequest, ReadinessScore
from progression import ProgressionEngine, UnsafePrescriptionError


def make_request(sets, score=100, goal="hypertrophy", safe=True):
    profile = PerformanceProfile(user_id="u1", exercise_name="Barbell Squat", estimated_1rm_kg=130,
        avg_volume_last_30_days=2000, history=[HistoricalExerciseLog(
            date=datetime.now(timezone.utc) - timedelta(days=1), exercise_name="Barbell Squat", sets=sets)])
    return ProgressionRequest(profile=profile, readiness=ReadinessScore(
        score=score, fatigue_level="Low", limiting_factors=[]), goal=goal, target_sets=3, is_exercise_safe=safe)


class ProgressionEngineTests(unittest.TestCase):
    def setUp(self): self.engine = ProgressionEngine()

    def test_success_increases_reps(self):
        self.assertEqual(self.engine.generate(make_request([ExerciseSet(reps=10, weight_kg=100)] * 3)).prescription.reps, 11)

    def test_rep_cap_increases_load(self):
        result = self.engine.generate(make_request([ExerciseSet(reps=12, weight_kg=100)] * 3)).prescription
        self.assertEqual((result.reps, result.weight_kg), (8, 102.5))

    def test_low_readiness_deloads(self):
        result = self.engine.generate(make_request([ExerciseSet(reps=10, weight_kg=100)] * 3, score=50)).prescription
        self.assertEqual((result.sets, result.weight_kg), (2, 90))

    def test_safety_gate_blocks(self):
        with self.assertRaises(UnsafePrescriptionError): self.engine.generate(make_request([ExerciseSet(reps=10, weight_kg=100)] * 3, safe=False))

    def test_endurance_is_supported(self):
        self.assertEqual(self.engine.generate(make_request([ExerciseSet(reps=15, weight_kg=20)] * 3, goal="endurance")).prescription.reps, 16)


if __name__ == "__main__": unittest.main()
