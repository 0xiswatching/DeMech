from fastapi import FastAPI
from .routes import tasks

app = FastAPI(title="DeMech Pro v2 Coordinator API")
app.include_router(tasks.router, prefix="/api/tasks")

@app.get("/health")
def health():
    return {"ok": True}
