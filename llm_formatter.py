import os
import google.generativeai as genai
from typing import List, Optional

from schemas import ExercisePrescriptionResponse

# =====================================================================
# MEMBER 3: LLM FORMATTER — Gemini Explanation Generator
# =====================================================================
# Implements the BRD's "AI Decision Explanation" requirement.
# Every AI recommendation MUST explain WHY it was made.
# Uses Google Gemini (google-generativeai SDK).
#
# GRACEFUL DEGRADATION: If GEMINI_API_KEY is not set, the formatter
# runs in fallback mode — the app starts normally and returns a
# rule-based explanation instead of crashing.
# =====================================================================


class LLMFormatter:
    """
    Generates natural language, coach-style explanations for workout prescriptions
    using Google Gemini.

    Falls back to a rule-based explanation if GEMINI_API_KEY is not configured,
    so the API never crashes on startup due to a missing key.
    """

    def __init__(self):
        api_key = os.getenv("GEMINI_API_KEY")
        if api_key:
            genai.configure(api_key=api_key)
            self.model: Optional[genai.GenerativeModel] = genai.GenerativeModel("gemini-2.0-flash")
            self._gemini_available = True
        else:
            self.model = None
            self._gemini_available = False
            print(
                "[LLMFormatter] WARNING: GEMINI_API_KEY not set. "
                "Running in fallback mode — AI explanations will be rule-based. "
                "Add GEMINI_API_KEY to your .env file to enable Gemini."
            )

    def generate_explanation(
        self,
        user_id: str,
        goal: str,
        prescriptions: List[ExercisePrescriptionResponse],
        readiness_score: int,
        readiness_level: str,
        limiting_factors: List[str],
    ) -> str:
        """
        Calls Gemini to produce a motivating, science-backed coach briefing that
        explains WHY each parameter was chosen.

        Args:
            user_id:          The user identifier (for personalisation context).
            goal:             Training goal string (e.g. "hypertrophy").
            prescriptions:    List of exercise prescriptions (may include blocked ones).
            readiness_score:  Current readiness (0-100).
            readiness_level:  Fatigue label ("Low", "Moderate", "High").
            limiting_factors: Readiness limiting factors (e.g. ["Poor sleep"]).

        Returns:
            A natural language string — the Gemini coach briefing.
        """
        # ── Build prompt sections ────────────────────────────────────────
        active_prescriptions = [p for p in prescriptions if not p.is_blocked]
        blocked_prescriptions = [p for p in prescriptions if p.is_blocked]

        prescription_text = "\n".join(
            f"  • {p.exercise_name}: {p.sets} sets × {p.reps} reps @ {p.weight_kg}kg "
            f"| Rest: {p.rest_seconds}s | Tempo: {p.tempo}\n"
            f"    Reason: {p.progression_reason}"
            for p in active_prescriptions
        ) or "  No active exercises prescribed."

        blocked_text = "\n".join(
            f"  • {p.exercise_name} — BLOCKED: {p.block_reason}"
            for p in blocked_prescriptions
        ) or "  None."

        factors_text = (
            ", ".join(limiting_factors) if limiting_factors else "None detected."
        )

        # ── Skip Gemini if key not configured ───────────────────────────
        if not self._gemini_available:
            return self._fallback_explanation(
                goal, active_prescriptions, blocked_prescriptions,
                readiness_score, readiness_level, limiting_factors, factors_text
            )

        prompt = f"""You are FitAI X, an expert AI fitness coach. Write a concise, motivating \
workout briefing for the user.

## Session Context
- Training Goal: {goal.upper()}
- Readiness Score: {readiness_score}/100 ({readiness_level} fatigue)
- Limiting Factors: {factors_text}

## Prescribed Exercises
{prescription_text}

## Blocked Exercises (Injury Conflicts)
{blocked_text}

## Instructions
- Address the user directly ("You", "Your")
- Explain WHY each weight/rep target was chosen (progressive overload logic, readiness impact)
- If exercises were blocked due to injury, briefly explain and reassure the user
- Keep the response under 160 words
- Be encouraging, specific, and science-backed
- End with one concise actionable tip for this exact session
"""

        try:
            response = self.model.generate_content(prompt)
            return response.text.strip()

        except Exception as exc:
            return self._fallback_explanation(
                goal, active_prescriptions, blocked_prescriptions,
                readiness_score, readiness_level, limiting_factors, factors_text
            )

    def _fallback_explanation(
        self,
        goal: str,
        active_prescriptions: List[ExercisePrescriptionResponse],
        blocked_prescriptions: List[ExercisePrescriptionResponse],
        readiness_score: int,
        readiness_level: str,
        limiting_factors: List[str],
        factors_text: str,
    ) -> str:
        """Rule-based fallback explanation used when Gemini is unavailable."""
        blocked_note = ""
        if blocked_prescriptions:
            names = ", ".join(p.exercise_name for p in blocked_prescriptions)
            blocked_note = (
                f" Note: {names} {'has' if len(blocked_prescriptions) == 1 else 'have'} "
                f"been removed due to active injury constraints — protect your recovery."
            )

        reasons = " | ".join(
            f"{p.exercise_name}: {p.progression_reason}"
            for p in active_prescriptions[:2]  # keep it concise
        )
        reason_text = f" Progression logic: {reasons}." if reasons else ""

        return (
            f"Today's {goal} session is calibrated to your readiness score of "
            f"{readiness_score}/100 ({readiness_level} fatigue). "
            f"{'Limiting factors: ' + factors_text + '. ' if limiting_factors else ''}"
            f"{reason_text}"
            f"{blocked_note} "
            f"Focus on controlled tempo and full range of motion throughout every set. "
            f"[Tip: Add GEMINI_API_KEY to .env for full AI-powered coaching explanations.]"
        )
