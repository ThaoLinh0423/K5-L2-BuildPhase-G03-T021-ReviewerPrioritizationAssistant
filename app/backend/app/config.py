"""Cấu hình đường dẫn và biến môi trường cho Backend FastAPI."""

import os
from pathlib import Path

# app/backend/app/config.py -> gốc repo nằm ở parents[3]
REPO_ROOT = Path(__file__).resolve().parents[3]

DATA_DIR = REPO_ROOT / "data"
QUEUE_DIR = Path(os.getenv("QUEUE_DIR", DATA_DIR / "queue"))
IMAGES_DIR = Path(os.getenv("IMAGES_DIR", DATA_DIR / "images"))
PILOT_LOGS_DIR = Path(os.getenv("PILOT_LOGS_DIR", REPO_ROOT / "results" / "pilot_logs"))

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]
