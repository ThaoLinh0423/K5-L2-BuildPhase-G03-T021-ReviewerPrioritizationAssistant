"""FastAPI entry point cho Hệ thống Trợ lý Sàng lọc & Ưu tiên Kiểm duyệt Nhãn."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import CORS_ORIGINS, IMAGES_DIR, PILOT_LOGS_DIR, QUEUE_DIR

app = FastAPI(
    title="Reviewer Prioritization Assistant API",
    version="0.1.0",
    description="Backend API phục vụ hàng đợi kiểm duyệt thông minh BDD100K (TV4).",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Đảm bảo các thư mục làm việc tồn tại trước khi mount static
QUEUE_DIR.mkdir(parents=True, exist_ok=True)
PILOT_LOGS_DIR.mkdir(parents=True, exist_ok=True)
if IMAGES_DIR.exists():
    app.mount("/images", StaticFiles(directory=str(IMAGES_DIR)), name="images")


@app.get("/api/health")
def health_check():
    """Kiểm tra trạng thái server và thư mục dữ liệu kết nối."""
    return {
        "status": "ok",
        "queue_dir_exists": QUEUE_DIR.exists(),
        "images_dir_mounted": IMAGES_DIR.exists(),
        "pilot_logs_dir_exists": PILOT_LOGS_DIR.exists(),
    }
