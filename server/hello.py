"""Phase 0 network check only. Delete once app/main.py exists."""
from fastapi import FastAPI

app = FastAPI()


@app.get("/")
def root():
    return {"hello": "CropCare"}


@app.get("/health")
def health():
    return {"status": "ok", "model_version": "phase0", "tuber_enabled": False}
