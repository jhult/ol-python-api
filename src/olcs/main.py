from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from olcs.routers import books, health, ingestion, rate_limits, submissions, tenant

app = FastAPI(title="OLCS Python API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(tenant.router)
app.include_router(books.router)
app.include_router(ingestion.router)
app.include_router(submissions.router)
app.include_router(rate_limits.router)
app.include_router(health.router)