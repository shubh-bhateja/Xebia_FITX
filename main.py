from dotenv import load_dotenv
load_dotenv()  # Load GEMINI_API_KEY from .env before anything else

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from router import router

# =====================================================================
# MEMBER 3: FASTAPI APPLICATION ENTRY POINT
# =====================================================================

app = FastAPI(
    title="FitAI X — Progressive Overload Engine",
    description=(
        "## Member 3: Product & API Engineer\n\n"
        "The API layer of the **Progressive Overload Engine (POE)** for FitAI X.\n\n"
        "### What this service does\n"
        "- **Wraps Member 1** (Performance Analytics) and **Member 2** (Progression Logic)\n"
        "- **Checks active injuries** from the AI Memory Timeline before prescribing exercises\n"
        "- **Generates Gemini AI explanations** for *why* each workout parameter was chosen\n"
        "- **Versions every workout** — immutable records like Git commits\n\n"
        "### Tech Stack\n"
        "FastAPI · Pydantic v2 · Google Gemini (`gemini-2.0-flash`) · Python 3.11+\n\n"
        "### Quick Start\n"
        "```bash\n"
        "uvicorn main:app --reload\n"
        "# Then open http://localhost:8000/docs\n"
        "```"
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    contact={
        "name": "FitAI X Team — Member 3",
        "url": "https://github.com/your-repo/fitx-ai",
    },
)

# ── CORS ──────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],      # Tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────
app.include_router(router)


# ── Health Check ──────────────────────────────────────────────────────
@app.get(
    "/",
    tags=["Health"],
    summary="Service health check",
)
def health_check():
    return {
        "status": "ok",
        "service": "FitAI X — Progressive Overload Engine",
        "version": "1.0.0",
        "docs": "/docs",
    }
