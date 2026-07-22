# Integrated Member 1, 2, and 3 delivery

This project combines Member 3's FastAPI/API PR with Member 2's real
deterministic progression engine. The PR's obsolete `progression_stub.py` has
been removed so the application has a single progression implementation.

## Integration performed

- `service.py` now builds `ProgressionRequest` and calls
  `ProgressionEngine.generate()` from `progression.py`.
- The API maps the Member 2 `rationale` list to its public
  `progression_reason` field.
- The API accepts hypertrophy, strength, rehab, and endurance; endurance uses a
  conservative 12–20-rep double-progression profile.
- Unsafe calls to the engine map to HTTP 422 rather than HTTP 500.
- New trainees without an estimated 1RM receive a 20 kg conservative baseline.

## Current MVP limitations

- Injury retrieval and version storage still use the supplied mock/in-memory
  implementations. Replace both with real authenticated Memory Timeline/MongoDB
  integrations before deployment.
- `duration_minutes` and home/travel scenarios are accepted by the API but do
  not yet alter exercise selection or volume; this is a product feature still
  to be implemented.
- Do not enable automatic injury substitutions until a clinician-approved
  exercise database is available.

## Run

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -v
uvicorn main:app --reload
```

Open `http://localhost:8000/docs` after startup.
