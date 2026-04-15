from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from olcs.open_library import OpenLibraryClient
from olcs.routers import books, health, ingestion, rate_limits, submissions, tenant
from olcs.state import set_ol_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    client = OpenLibraryClient(min_interval=0.34)
    await client.__aenter__()
    set_ol_client(client)
    yield
    await client.__aexit__(None, None, None)
    set_ol_client(None)


app = FastAPI(title="OLCS Python API", lifespan=lifespan)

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
