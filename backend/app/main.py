from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.endpoints import query, documents, dashboard, rag_endpoint, health, ingest, auth_adapter, conversations
from app.core.auth import require_admin
from app.core.config import get_settings
from app.db.database import init_db

app = FastAPI(title="AskTemoc Backend")

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database on startup
@app.on_event("startup")
def startup_event():
    init_db()

# Include routers
app.include_router(query.router, prefix="/api/query", tags=['query'], dependencies=[Depends(require_admin)])
app.include_router(documents.router, prefix="/api", tags=['documents'], dependencies=[Depends(require_admin)])
app.include_router(dashboard.router, prefix="/api", tags=['dashboard'], dependencies=[Depends(require_admin)])
app.include_router(rag_endpoint.router, prefix="/api", tags=['rag'])
app.include_router(auth_adapter.router, prefix="/api/internal/auth", tags=['auth'])
app.include_router(conversations.router, prefix="/api", tags=['conversations'])
app.include_router(health.router, prefix="/api/health", tags=['health'])
app.include_router(ingest.router, prefix="/api", tags=['ingest'], dependencies=[Depends(require_admin)])