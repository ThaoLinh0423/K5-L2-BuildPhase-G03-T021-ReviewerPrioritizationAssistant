# Web App Kiểm Duyệt Nhãn (TV4 — FastAPI + React)

Ứng dụng web phục vụ kiểm duyệt nhãn BDD100K theo hàng đợi ưu tiên từ kết quả tính toán trước (`data/queue/`).

## 1. Cấu trúc thư mục

```text
app/
├── README.md
├── backend/              # FastAPI server (cổng 8000)
│   ├── requirements.txt
│   ├── .env.example
│   └── app/
│       ├── main.py       # Khởi tạo FastAPI, CORS, healthcheck & mount static ảnh
│       ├── config.py     # Đường dẫn tới ../../data/ và ../../results/
│       ├── schemas.py    # Schema chuẩn khớp Data Contract (TV3 -> TV4)
│       ├── routers/      # API endpoints (/api/queue, /api/review-log, /api/summary)
│       └── services/     # Logic đọc hàng đợi, tính ngân sách & ghi log Pilot
└── frontend/             # React + Vite (cổng 5173)
    ├── package.json
    ├── vite.config.js    # Proxy /api và /images -> http://127.0.0.1:8000
    ├── index.html
    ├── .env.example
    └── src/              # Mã nguồn giao diện React
        ├── api/          # Gọi API backend
        ├── components/   # Hàng đợi, Overlay Canvas, Thanh ngân sách, Tổng kết phiên
        ├── hooks/        # Phím tắt ([A], [E], [D], [Space]) & preload 3 ảnh kế tiếp
        └── styles/       # CSS / theme
```

## 2. Chuẩn bị môi trường & Chạy Server

### Terminal 1 — Backend (FastAPI)

```bash
cd app/backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- API docs (Swagger): http://127.0.0.1:8000/docs
- Healthcheck: http://127.0.0.1:8000/api/health

### Terminal 2 — Frontend (React + Vite)

```bash
cd app/frontend
npm install
npm run dev
```

- Giao diện web: http://localhost:5173
- Vite đã cấu hình proxy `/api` và `/images` tự động chuyển về Backend cổng `8000`.

## 3. Lưu ý dữ liệu cục bộ

- Ảnh gốc BDD100K không được lưu trên GitHub. Khi chạy trên máy, đặt các ảnh cần review vào thư mục `data/images/` ở gốc repo để Backend phục vụ trực tiếp qua `/images/<ten_anh>.jpg` (tối ưu tốc độ chuyển khung hình `< 200ms`).
- Log bấm giờ thử nghiệm Pilot được ghi vào `results/pilot_logs/`.
