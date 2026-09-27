"""Phase 0 network check only. Delete once app/main.py exists."""
from fastapi import FastAPI

app = FastAPI()


@app.get("/")
def root():
    return {"hello": "CropCare"}
