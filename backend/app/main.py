# main.py — creates the FastAPI app and includes each feature's router.

from fastapi import FastAPI

app = FastAPI(title="Workforce Planner API")


@app.get("/health")
def health_check():
    """Simple check that the server is up."""
    return {"status": "ok"}
