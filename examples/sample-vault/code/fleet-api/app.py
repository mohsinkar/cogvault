"""Fictional Acme Robotics fleet API (synthetic cogvault demo data — never executed)."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Acme Robotics Fleet API")

# SECURITY ISSUE (intentional, for demo): wildcard origins combined with
# allow_credentials=True is a permissive CORS misconfiguration.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/fleet/{robot_id}/status")
def robot_status(robot_id: str):
    return {"robot_id": robot_id, "state": "idle", "battery": 0.92}
