# Progressive Overload Engine — Implementation Plan

## Goal Description
Design and implement the **Progressive Overload Engine (POE)**. While the AI Memory Timeline acts as the brain that remembers *what* happened, the POE acts as the coach that decides *what happens next*. It must analyze historical performance (volume, 1RM, RPE) and dynamically adjust future workout parameters (Sets, Reps, Weight, Rest, Tempo) while respecting safety constraints (injuries) from the Memory Timeline.

## User Review Required
> [!IMPORTANT]
> **Team Alignment**
> Review the 3-person team breakdown below. Does this align with the actual skills of your team members (e.g., is someone stronger at ML vs Data Engineering vs API design)?

## Open Questions
> [!TIP]
> **Clarification Needed on Scope**
> 1. Will the POE rely purely on hard-coded algorithmic periodization (e.g., 5/3/1, Double Progression), or will we use LLMs to dynamically generate progression schemes? (A hybrid approach is usually best).
> 2. Do we have a standardized Exercise Database yet? (The POE needs to know that a "Barbell Squat" uses the same muscle groups as a "Leg Press").

---

## Proposed Architecture

The Progressive Overload Engine consists of three core layers that sit on top of the existing AI Memory Timeline:

### 1. Performance Analytics Layer
- **Purpose**: Quantify past performance.
- **Components**: 1RM (One Rep Max) Estimator, Volume load trackers (Sets × Reps × Weight), Fatigue index (based on recent RPE and sleep/recovery events).

### 2. The Progression Matrix (Core Logic)
- **Purpose**: Determine the *method* of overload based on the user's current goal (from Memory).
- **Strategies**:
  - *Hypertrophy*: Double Progression (increase reps to a cap, then increase weight).
  - *Strength*: Linear Periodization (increase weight, decrease reps).
  - *Rehab*: Tempo/Rest manipulation (keep weight low, increase time-under-tension).

### 3. Workout Generation API
- **Purpose**: Output the actual prescription for the user's next session.
- **Integration**: Must query the Memory Timeline's `Active Retrieval Engine` before outputting the workout to ensure no active injuries block the prescribed exercises.

---

## 3-Person Team Breakdown (How to divide the work)

To move fast and avoid merge conflicts, divide the team into three distinct roles based on the architecture layers:

### Team Member 1: The Data & Integration Engineer
**Focus**: The Past (Performance Analytics & Memory Integration)
- **Responsibilities**:
  - Build the bridge between the AI Memory Timeline and the POE.
  - Write aggregation pipelines in MongoDB to calculate historical volume, tonnage, and 1RM trends per exercise.
  - Build the Fatigue/Readiness score calculator (pulling sleep and recovery events).
- **Deliverable**: A Python service that takes a `user_id` and an `exercise_id` and returns a clean statistical profile of their historical performance and current readiness.

### Team Member 2: The Algorithm & AI Architect
**Focus**: The Future (The Progression Matrix)
- **Responsibilities**:
  - Build the core progression algorithms (Double progression logic, step loading).
  - Implement the penalty/fallback logic (e.g., "What happens if the user failed their last set?").
  - Map exercises to muscle groups so the engine knows how to overload a muscle even if the specific exercise changes (e.g., switching from Barbell Bench to Dumbbell Bench).
- **Deliverable**: The core `ProgressionEngine` class that takes historical data and outputs the exact Sets/Reps/Weight targets for the next session.

### Team Member 3: The Product & API Engineer
**Focus**: The Present (API, Routing, & Delivery)
- **Responsibilities**:
  - Design the FastAPI endpoints (e.g., `POST /api/v1/workouts/generate`).
  - Define the strict Pydantic schemas for Workout Prescriptions.
  - Handle the LLM formatting (if using an LLM to generate natural language explanations of *why* the weight was increased to motivate the user).
  - Write the unit tests and handle error catching.
- **Deliverable**: A robust, secure API layer that wraps Member 1 and Member 2's logic and serves it to the frontend.

---

## Verification Plan

### Automated Tests
- Unit tests for the 1RM calculator using known standard formulas (Brzycki, Epley).
- Progression logic tests: Input a successful workout -> Verify the next workout prescribes a higher weight or rep count. Input a failed workout -> Verify a deload or rep reduction.

### Manual Verification
- Generate a 4-week mesocycle for a test profile and manually verify that volume increases logically without unsafe spikes (the "Acute-to-Chronic Workload Ratio").
