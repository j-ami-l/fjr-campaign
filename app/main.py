from fastapi import FastAPI

app = FastAPI(title="Fajr Salah Tracker")


@app.get("/health")
async def health() -> dict[str, str]:
    """Wake-up and health check endpoint (no database query)."""
    return {"status": "ok"}
