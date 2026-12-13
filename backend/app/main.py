from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings, get_cors_origins
from app.routers import auth, profiles, articles, documents, chat, admin, forum, events, feedback, experiences

is_production = settings.ENVIRONMENT.strip().lower() == "production"

app = FastAPI(
    title="MingalarMate API",
    description="Full-stack AI-powered multilingual information platform for international students in Taiwan.",
    version="2.0.0",
    docs_url=None if is_production else "/docs",
    redoc_url=None if is_production else "/redoc",
    openapi_url=None if is_production else "/openapi.json",
)

# Configure Cross-Origin Resource Sharing (CORS)
# Explicit allowlist only (GitHub Pages + local development + FRONTEND_URL env entries)
required_origins = [
    "https://khunthaeoo.github.io",
    "http://127.0.0.1:5500",
    "http://localhost:5500",
    "http://127.0.0.1:8000",
    "http://localhost:8000",
]
origins = list(dict.fromkeys(get_cors_origins() + required_origins))
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register All API Routers
app.include_router(auth.router)
app.include_router(profiles.router)
app.include_router(articles.router)
app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(admin.router)
app.include_router(forum.router)
app.include_router(events.router)
app.include_router(feedback.router)
app.include_router(experiences.router)

@app.get("/", tags=["Health"])
async def root():
    return {
        "project": "MingalarMate API",
        "status": "online",
        "phases_active": [
            "Phase 2: Authentication & Profiles",
            "Phase 3: Information Center Articles",
            "Phase 4: PDF Vector Knowledge Base (pgvector)",
            "Phase 5: Groq Multilingual RAG AI Assistant",
            "Phase 6: Admin Dashboard & Feedback"
        ],
        "database": "Supabase PostgreSQL + pgvector",
        "llm_engine": "Groq openai/gpt-oss-120b"
    }

@app.get("/health", tags=["Health"])
@app.get("/api/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "environment": settings.ENVIRONMENT
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
