"""FastAPI application entry point:  uvicorn backend.main:app"""
import logging
import os
import sys
from contextlib import asynccontextmanager

# Import config FIRST: it loads .env before anything reads os.environ.
from backend.core.config import (
    ALLOWED_ORIGINS,
    APP_DESCRIPTION,
    APP_TITLE,
    APP_VERSION,
    SENTENCE_TRANSFORMER_MODEL,
    SPACY_MODEL_PRIMARY,
    SPACY_MODEL_SECONDARY,
)

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    stream=sys.stdout,
)

from backend.api.routes import router  # noqa: E402

logger = logging.getLogger("ats_resume_scorer")


def _load_nlp():
    import spacy

    for name in (SPACY_MODEL_PRIMARY, SPACY_MODEL_SECONDARY):
        try:
            nlp = spacy.load(name)
            logger.info("Loaded spaCy model: %s", name)
            return nlp
        except OSError:
            logger.warning("spaCy model '%s' not installed.", name)
    raise RuntimeError(
        f"No spaCy model found. Run: python -m spacy download {SPACY_MODEL_PRIMARY}"
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting ATS Resume Analyzer API...")
    logger.info("Groq API key configured: %s", bool(os.getenv("GROQ_API_KEY")))
    logger.info("Supabase configured: %s", bool(os.getenv("SUPABASE_URL")))

    # Import the heavy request-time modules NOW so that any ImportError shows
    # up at startup instead of inside the first request.
    import backend.services.resume_analyzer  # noqa: F401
    import backend.services.resume_parser  # noqa: F401

    app.state.nlp = _load_nlp()

    logger.info("Loading SentenceTransformer: %s", SENTENCE_TRANSFORMER_MODEL)
    from sentence_transformers import SentenceTransformer

    app.state.embedder = SentenceTransformer(SENTENCE_TRANSFORMER_MODEL)
    # Warm-up so the first real request is not slowed by lazy initialisation.
    app.state.embedder.encode(["warm-up"], show_progress_bar=False)
    logger.info("All models loaded. API is ready.")

    try:
        yield
    finally:
        logger.info("Shutting down ATS Resume Analyzer API.")


app = FastAPI(
    title=APP_TITLE,
    description=APP_DESCRIPTION,
    version=APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["General"])
async def root():
    return {"name": APP_TITLE, "version": APP_VERSION, "status": "running", "docs": "/docs"}


@app.get("/api/v1/health", tags=["General"])
async def health_check(request: Request):
    nlp_ok = getattr(request.app.state, "nlp", None) is not None
    emb_ok = getattr(request.app.state, "embedder", None) is not None
    return {
        "status": "healthy" if (nlp_ok and emb_ok) else "not_ready",
        "nlp_model_loaded": nlp_ok,
        "embedding_model_loaded": emb_ok,
        "groq_api_key_configured": bool(os.getenv("GROQ_API_KEY")),
        "supabase_configured": bool(os.getenv("SUPABASE_URL")),
    }


app.include_router(router)


if __name__ == "__main__":
    import uvicorn

    # reload=False: auto-reload re-loads both models on every file save
    # (~30 s each time) and was a source of port-8000 conflicts.
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=False)
