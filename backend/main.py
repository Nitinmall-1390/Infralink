"""
Infralink — National Business Identity Resolution Platform.
Master FastAPI Entrypoint.
"""

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from backend.db.connection import init_db
from backend.api import resolve, lookup, review, admin, documents, graph

app = FastAPI(
    title="Infralink — National Business Identity Resolution Platform",
    description="Enterprise-grade Unique Business Identity (UBID) resolution, master registry, and knowledge graph across all Indian government and compliance jurisdictions.",
    version="2.0.0",
)

# Setup CORS for web dashboard & API consumers
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount all core routes
app.include_router(resolve.router)
app.include_router(lookup.router)
app.include_router(review.router)
app.include_router(admin.router)
app.include_router(documents.router)
app.include_router(graph.router)


@app.on_event("startup")
def on_startup():
    init_db()


@app.get("/")
async def root():
    return {
        "platform": "Infralink National Business Identity Resolution",
        "jurisdiction": "INDIA_NATIONAL",
        "version": "2.0.0",
        "documentation": "/docs",
        "status": "OPERATIONAL",
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "infralink-backend"}


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return Response(status_code=204)
