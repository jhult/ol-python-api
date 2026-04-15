from fastapi import FastAPI

app = FastAPI(title="OLCS Python API")


@app.get("/health")
async def health():
    return {"status": "ok"}