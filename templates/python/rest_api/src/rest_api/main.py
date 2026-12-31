"""Пример REST API на FastAPI."""
from fastapi import FastAPI

app = FastAPI(title="rury-api")


@app.get("/health")
def health():
    return {"status": "ok"}
