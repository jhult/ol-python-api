from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    return {"status": "ok"}


@router.get("/")
async def root():
    return {"service": "OLCS Python API", "version": "0.1.0"}