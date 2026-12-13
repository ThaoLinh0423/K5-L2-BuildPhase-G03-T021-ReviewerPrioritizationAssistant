# Kiến trúc Hệ thống — LabelTriage (Reviewer Prioritization Assistant)

> **Dự án:** Hàng đợi Kiểm duyệt Thông minh cho Nhãn Xe Tự Hành trên BDD100K (50.000 ảnh) — Mã đề tài `G03-T021`  
> **Phiên bản kiến trúc:** `2.1-real` (Đồng bộ Pipeline 50k `YOLOv8s_da`, Meta-Ranker `LightGBM V7.4 Tail Risk`, Web App `Spring Boot 3.5 + Vue 3` & Trợ lý Chất lượng `Luna`)

Tài liệu này mô tả cấu trúc kiến trúc tổng thể và chi tiết của hệ thống **LabelTriage** theo mô hình đa góc nhìn (**C4 Context → Container 4 Tầng → Data Lineage → Security Sequence → Component → Deployment**).

---

## Mục lục

1. [Triết lý và Nguyên tắc Kiến trúc](#1-triết-lý-và-nguyên-tắc-kiến-trúc)
2. [Sơ đồ Ngữ cảnh Hệ thống (C4 Level 1 — System Context)](#2-sơ-đồ-ngữ-cảnh-hệ-thống-c4-level-1--system-context)
3. [Sơ đồ Kiến trúc Tổng thể 4 Tầng (C4 Level 2 — Container Architecture)](#3-sơ-đồ-kiến-trúc-tổng-thể-4-tầng-c4-level-2--container-architecture)
4. [Sơ đồ Dòng chảy Dữ liệu 50k Zero-Leakage & Hai Nhánh Kiểm chứng](#4-sơ-đồ-dòng-chảy-dữ-liệu-50k-zero-leakage--hai-nhánh-kiểm-chứng)
5. [Sơ đồ Tuần tự Ranh giới Bảo mật Zero-Direct-Write của Trợ lý Luna](#5-sơ-đồ-tuần-tự-ranh-giới-bảo-mật-zero-direct-write-của-trợ-lý-luna)
6. [Sơ đồ Thành phần Mã nguồn (C4 Level 3 — Component View)](#6-sơ-đồ-thành-phần-mã-nguồn-c4-level-3--component-view)
7. [Sơ đồ Triển khai & Cô lập Cổng Mạng (Deployment Topology)](#7-sơ-đồ-triển-khai--cô-lập-cổng-mạng-deployment-topology)
8. [Bảng Tổng hợp Công nghệ & Giao thức Tích hợp](#8-bảng-tổng-hợp-công-nghệ--giao-thức-tích-hợp)

---

## 1. Triết lý và Nguyên tắc Kiến trúc

Kiến trúc của **LabelTriage** được xây dựng xoay quanh 5 quyết định kỹ thuật cốt lõi nhằm giải quyết bài toán kiểm duyệt nhãn quy mô lớn trong giới hạn ngân sách giờ công:

1. **Tách biệt Suy luận Nặng (Offline ML) và Tương tác Thời gian Thực (Online Web < 200 ms):** Toàn bộ quá trình suy luận ensemble 3 mô hình `YOLOv8s_da`, ghép cặp không gian 576.213 ứng viên và chấm điểm `LightGBM` được tiền tính toán thành tệp bất biến `data/queue.json` (Schema `2.1-real`). Nhờ đó, giao diện Web chuyển khung hình, vẽ overlay Konva 5 màu và phóng to vùng lỗi dưới **200 ms** mà không cần GPU ở môi trường vận hành.
2. **Phân vùng Dữ liệu Cố định theo `session_id` kết hợp K-Fold Nội bộ (Zero Data Leakage):** 50.000 ảnh BDD100K được chia thành 5 phân vùng độc lập hoàn toàn theo `session_id` (`0` trùng lặp giữa các tập). Mô hình detector không bao giờ dự đoán trên ảnh nó đã học nhờ cơ chế xoay vòng 3-fold Out-of-Fold (OOF), giảm thiểu thiên lệch tự xác nhận (*self-confirmation bias*).
3. **Kiến trúc Hai Tầng Xếp hạng (Box-level → Image-level) Hỗ trợ Đa Chế độ:** Chấm xác suất lỗi ở mức từng bounding box giúp vừa khoanh vùng chính xác tọa độ overlay + mã lý do (`MISSING`, `EXTRA`, `CLASS`, `LOOSE`), vừa linh hoạt tổng hợp lên mức ảnh theo hai chế độ nghiệp vụ: **Chế độ Chuẩn (`STANDARD` / Tail Risk)** tối đa hóa số lỗi bắt được và **Chế độ An toàn (`SAFETY` / Impact Weight)** ưu tiên người đi bộ, người đi xe hai bánh ở gần.
4. **Ranh giới Bảo mật Zero-Direct-Write cho Trợ lý AI Luna:** Các tiến trình Python (`agent.mcp_server`, `agent.adapter`) và LLM Runtime (`Hermes v1.0.2`) hoàn toàn **không có quyền ghi cơ sở dữ liệu** và không được phép đọc tệp đáp án lỗi tiêm (`*_error_truth.json`). Java Spring Boot là cổng kiểm soát phân quyền, cấp `context_token` ngắn hạn, khóa phiên và kiểm tra mã băm SHA-256 của snapshot nhãn trước khi ghi vào MySQL.
5. **Tách biệt Tuyệt đối Hai Luồng Bằng chứng (Lỗi tiêm vs. Lỗi thật):** Hệ thống lưu trữ, đánh giá và hiển thị tách rời kết quả trên tập tiêm lỗi Bộ B (giới hạn trên) và kết quả thẩm định độc lập trên 250 ảnh nhãn gốc BDD100K cùng thí nghiệm Pilot bấm giờ người thật.

---

## 2. Sơ đồ Ngữ cảnh Hệ thống (C4 Level 1 — System Context)

Sơ đồ dưới đây thể hiện vị trí của hệ thống **LabelTriage**, các nhóm tác nhân con người và các hệ thống/tài nguyên bên ngoài.

```mermaid
flowchart TB
    subgraph Actors["Nhóm Người dùng & Chuyên gia"]
        Reviewer["Reviewer (Vai trò USER) - Duyệt nhãn, phím tắt, xác nhận đề xuất Luna"]
        Admin["Trưởng nhóm QA (Vai trò ADMIN) - Tạo task, phân công dải ảnh, xem đánh giá"]
        Auditor["Kỹ sư ML & Kiểm định viên (TV1-TV5) - Huấn luyện pipeline, chấm Audit mù 250 ảnh"]
    end

    subgraph System["Hệ thống LabelTriage (G03-T021)"]
        CorePlatform["Nền tảng Hàng đợi Kiểm duyệt Thông minh LabelTriage (Offline ML Pipeline + Web App + Trợ lý Luna + Không gian Đánh giá TV5)"]
    end

    subgraph External["Tài nguyên & Hệ thống Phụ trợ"]
        BDD["Bộ dữ liệu BDD100K (50.000 ảnh, 10 lớp) + COCO Mask Bank"]
        Kaggle["Cụm Kaggle GPU - Huấn luyện 3-Fold YOLOv8s_da & LightGBM"]
        MySQL["Hệ quản trị CSDL MySQL 8.0 (reviewer_db)"]
        Hermes["Hermes v1.0.2 Agent Server (Loopback LLM Gateway - Tùy chọn)"]
    end

    Reviewer -->|"Duyệt hàng đợi ưu tiên, sửa nhãn, chat với Luna"| CorePlatform
    Admin -->|"Quản trị review task, theo dõi tiến độ & kinh tế học"| CorePlatform
    Auditor -->|"Vận hành pipeline Python, nạp phiếu Audit & log Pilot"| CorePlatform

    BDD -->|"Cung cấp ảnh gốc, nhãn tham chiếu & metadata cảnh"| CorePlatform
    Kaggle <-->|"Huấn luyện & xuất trọng số đóng băng + OOF/Ensemble JSON"| CorePlatform
    CorePlatform <-->|"Lưu trữ User, Task, Session, Result, Log, Audit & Proposal"| MySQL
    CorePlatform <-->|"Điều phối hội thoại với đúng 10 công cụ T021 qua MCP"| Hermes
```

---

## 3. Sơ đồ Kiến trúc Tổng thể 4 Tầng (C4 Level 2 — Container Architecture)

Hệ thống vận hành theo kiến trúc **4 tầng khép kín** từ khâu chuẩn bị dữ liệu học máy ngoại tuyến đến ứng dụng kiểm duyệt trực tuyến và trợ lý AI có kiểm soát.

```mermaid
flowchart TD
    subgraph L1["TẦNG 1: DỮ LIỆU 50K ZERO-LEAKAGE & ENSEMBLE DETECTOR"]
        RawData["BDD100K 50.000 ảnh (990.759 GT boxes, 5 tập chia theo session_id)"]
        DA["COCO Domain Adaptation (Repeat Factor Sampling + Fourier Domain Adaptation)"]
        YoloEns["Ensemble 3-Fold YOLOv8s_da (infer_conf = 0.25, imgsz = 640)"]
        Preds["Dự đoán OOF (clean_train) & Ensemble JSON (meta_train, val, test)"]
        RawData --> DA --> YoloEns --> Preds
    end

    subgraph L2["TẦNG 2: TIÊM LỖI CÓ KIỂM SOÁT & GHÉP CẶP KHÔNG GIAN IoU"]
        Inject["Module Tiêm lỗi (src/injection) - Bộ A (meta_train), Bộ V (val), Bộ B (test)"]
        Matcher["Ghép cặp 1-1 Hai lượt IoU (0.50 bất kể lớp / 0.30 cùng lớp / 0.75 LOOSE)"]
        MatchOut["Bảng ghép 576.213 Candidates + Overlays 5 màu (MISSING, EXTRA, CLASS, LOOSE, OK)"]
        RawData --> Inject
        Inject --> Matcher
        Preds --> Matcher
        Matcher --> MatchOut
    end

    subgraph L3["TẦNG 3: META-RANKER LIGHTGBM & HỢP NHẤT HÀNG ĐỢI"]
        FeatDB["Kho Đặc trưng box_features.sqlite (140 đặc trưng mức box & bối cảnh ảnh)"]
        Ranker["LightGBM Meta-Ranker + Hiệu chuẩn Xác suất trên tập Val"]
        Queues["Tổng hợp Mức ảnh: Tail Risk (test_risk.json) & Impact Weight (test_safety.json)"]
        ImportAI["scripts/import_ai.py -> Hợp nhất data/queue.json (Schema 2.1-real, 6.655 ảnh Test)"]
        EvalEngine["Bộ Đánh giá TV5 (src/evaluation) -> results/evaluation, audit (250 ảnh), pilot_logs"]
        MatchOut --> FeatDB --> Ranker --> Queues --> ImportAI
        Queues --> EvalEngine
    end

    subgraph L4["TẦNG 4: NỀN TẢNG WEB KIỂM DUYỆT & TRỢ LÝ CHẤT LƯỢNG LUNA"]
        FE["Frontend SPA: Vue 3.5 + Vite 6.4 + Pinia 3 + Konva Canvas + ECharts 5 (:5173)"]
        BE["Backend Chính: Java 21 / Spring Boot 3.5.16 + Spring Security JWT HS256 (:8080)"]
        DB[("MySQL 8.0 (10 bảng nghiệp vụ & kiểm vết)")]
        HermesSrv["Hermes v1.0.2 (:8642) + Native Plugin t021_quality (Exact 10 Tools, 0 Built-ins)"]
        MCP["Python MCP Server (agent.mcp_server - FastMCP stdio)"]
        Adapter["Python Loopback HTTP Adapter (agent.adapter :8765 - Chế độ Fallback tất định)"]

        FE <-->|"REST JSON + Bearer JWT"| BE
        BE <-->|"Spring Data JPA / JDBC"| DB
        BE -->|"POST /v1/chat/completions (Chế độ hermes)"| HermesSrv
        HermesSrv <-->|"MCP stdio JSON-RPC"| MCP
        BE <-->|"POST /execute với X-Adapter-Key (Chế độ fallback & /overview)"| Adapter
        MCP -->|"GET /internal/agent/snapshot & POST /internal/agent/trace"| BE
        Adapter -->|"GET /internal/agent/snapshot & POST /internal/agent/trace"| BE
    end

    ImportAI -->|"Nạp sẵn vào RAM (chuyển ảnh < 200 ms)"| BE
    ImportAI -->|"Đọc bất biến (Read-only)"| MCP
    ImportAI -->|"Đọc bất biến (Read-only)"| Adapter
    EvalEngine -->|"Cung cấp JSON/CSV kết quả đã kiểm chứng"| MCP
    EvalEngine -->|"Cung cấp JSON/CSV kết quả đã kiểm chứng"| Adapter
```

---

## 4. Sơ đồ Dòng chảy Dữ liệu 50k Zero-Leakage & Hai Nhánh Kiểm chứng

Sơ đồ này làm rõ cách 50.000 ảnh BDD100K (27.639 `session_id`) được cô lập chống rò rỉ dữ liệu từ khâu huấn luyện detector cho đến hai cột nghiệm thu độc lập của TV5.

```mermaid
flowchart LR
    Dataset["BDD100K 50.000 ảnh (27.639 session_id, 10 lớp giao thông)"]

    subgraph Splits["5 Phân vùng Độc lập theo session_id (0 rò rỉ)"]
        S1["clean_train: 22.557 ảnh (12.775 sessions - 45.1%)"]
        S2["yolo_test: 5.001 ảnh (2.097 sessions - 10.0%)"]
        S3["meta_train: 11.245 ảnh (6.386 sessions - 22.5%)"]
        S4["val: 4.542 ảnh (2.554 sessions - 9.1%)"]
        S5["test: 6.655 ảnh (3.827 sessions - 13.3%)"]
    end

    Dataset --> S1 & S2 & S3 & S4 & S5

    S1 -->|"3-Fold xoay vòng + COCO DA"| Det["3 mô hình YOLOv8s_da"]
    Det -->|"Kiểm định Detector & Lớp hiếm"| S2
    Det -->|"Xuất dự đoán Ensemble 3-Fold"| Ens["Ensemble Predictions"]

    S3 -->|"Tiêm lỗi Bộ A (4.706 dương tính / 287.325 ứng viên)"| TrainLGB["Huấn luyện LightGBM Meta-Ranker"]
    S4 -->|"Tiêm lỗi Bộ V (1.593 dương tính / 115.917 ứng viên)"| Calib["Kiểm chuẩn ngưỡng IoU & Hiệu chỉnh xác suất"]
    Ens --> TrainLGB & Calib

    TrainLGB --> Calib --> FrozenModel["Mô hình LightGBM Đóng băng"]

    S5 -->|"Nhánh 1: Tiêm lỗi Bộ B (1.996 ảnh lỗi, 4.035 sự kiện / 172.971 ứng viên)"| Col1["CỘT 1: Đánh giá Lỗi tiêm (Giới hạn trên - H1, H3, Kinh tế học)"]
    FrozenModel --> Col1

    S5 -->|"Nhánh 2A: Lấy mẫu phân tầng HT 250 ảnh trên NHÃN GỐC (seed=2026)"| Col2["CỘT 2: Audit Lỗi thật (Phiếu TV5 + Phiếu TV1 -> Bảng đồng thuận 53 ảnh lỗi, Kappa = 0.499)"]
    S5 -->|"Nhánh 2B: Thiết kế chéo 2 lô x 30 ảnh cân bằng (3 Reviewer, tắt Luna)"| Pilot["THÍ NGHIỆM PILOT H2: SEQUENTIAL (mù) đối chứng STANDARD (overlay + phím tắt)"]
```

---

## 5. Sơ đồ Tuần tự Ranh giới Bảo mật Zero-Direct-Write của Trợ lý Luna

Để đảm bảo an toàn tuyệt đối cho dữ liệu nhãn trong quá trình cộng tác giữa người và AI, trợ lý **Luna** hoạt động dưới cơ chế **cấp quyền tạm thời theo phạm vi phiên (`AgentCapabilityStore`)** và **xác nhận hai bước có kiểm tra mã băm SHA-256**.

```mermaid
sequenceDiagram
    autonumber
    actor User as Reviewer (Trình duyệt Vue 3)
    participant JA as Java Backend (AgentController / AgentService)
    participant CS as AgentCapabilityStore & CallbackStore
    participant HM as Hermes v1.0.2 (:8642) / Adapter (:8765)
    participant PY as Python Tool Engine (agent.mcp_server / tools.py)
    participant RS as ReviewService & MySQL 8.0

    User->>JA: POST /api/v1/agent/chat (JWT role=USER, session_id, image_id, message)
    JA->>JA: Kiểm tra quyền sở hữu phiên, trạng thái ACTIVE, non-blind (403 nếu blind/ADMIN)
    JA->>RS: Chụp nguyên tử Snapshot nhãn hiện tại + tính mã băm SHA-256
    JA->>CS: Cấp context_token ngẫu nhiên (TTL 240s) gắn với phạm vi ảnh & SHA-256
    JA->>HM: Gửi yêu cầu kèm context_token (Giới hạn Semaphore = 4, kiểm tra đúng 10 tools)
    HM->>PY: Điều phối công cụ (ví dụ: suggest_correction) với context_token
    PY->>JA: GET /internal/agent/snapshot (X-Agent-Service-Key + X-Agent-Context-Token)
    JA-->>PY: Trả về danh sách ảnh hợp lệ, nhãn đã lưu & thời gian duyệt dương
    PY->>PY: Tính toán tất định đề xuất sửa nhãn (Không chạm DB, không đọc *_error_truth.json)
    PY->>JA: POST /internal/agent/trace (Ghi nhận kết quả & thẻ đề xuất vào CallbackStore)
    JA->>RS: Xác thực lại tọa độ, hành động & lưu AgentProposal (trạng thái PENDING)
    JA->>CS: Thu hồi ngay context_token trong khối finally & lọc bỏ mọi chuỗi bí mật
    JA-->>User: Trả về câu trả lời có căn cứ + Thẻ đề xuất sửa nhãn (PENDING)

    Note over User,RS: Bước 2 — Reviewer kiểm tra trực quan trên Konva Canvas và bấm Xác nhận
    User->>JA: POST /api/v1/agent/proposals/{id}/accept (session_id, duration_ms)
    JA->>RS: Khóa phiên (lockActiveSession), đối chiếu queue_version & snapshot SHA-256
    alt Nhãn trên ảnh đã bị sửa đổi từ bên ngoài (SHA-256 lệch)
        RS-->>JA: Phát hiện xung đột dữ liệu cũ
        JA-->>User: HTTP 409 Conflict (proposal_stale — Không ghi đè nhãn)
    else Snapshot SHA-256 khớp và mục tiêu hợp lệ
        RS->>RS: Cập nhật ReviewResult, ReviewLog & chuyển Proposal sang ACCEPTED
        JA-->>User: HTTP 200 OK (Cập nhật Canvas & đồng bộ các thẻ khác cùng ảnh)
    end
```

---

## 6. Sơ đồ Thành phần Mã nguồn (C4 Level 3 — Component View)

Sơ đồ dưới đây ánh xạ trực tiếp kiến trúc logic sang cấu trúc module thực tế trong repository.

```mermaid
flowchart TB
    subgraph FrontendApp["Frontend SPA (frontend/src/)"]
        Pages["Pages: Landing, Auth, Dashboard, Workspace, Summary, History, Evaluation, Admin"]
        Canvas["Components: AnnotationCanvas.vue (Konva 2D), AgentPanel.vue, LunaBot.vue"]
        Stores["Pinia Stores: auth.js, review.js, agent.js"]
        Services["API Clients: api.js, agent.js, agentWarnings.js"]
        Pages --> Canvas
        Pages --> Stores
        Canvas --> Stores
        Stores --> Services
    end

    subgraph BackendApp["Java 21 Spring Boot Backend (backend/src/main/java/com/reviewer/)"]
        Sec["SecurityConfig & WebConfig (OAuth2 JWT HS256, BCrypt, CORS)"]
        Ctrls["Controllers: AuthController, TaskController, ReviewController"]
        AgentCtrls["Agent Controllers: AgentController (Public), AgentInternalController (Loopback)"]
        BizSvcs["Core Services: AuthService, TaskService, QueueService, ReviewService"]
        AgentSvc["Agent Boundary: AgentService, AgentCapabilityStore, AgentCallbackStore, AgentTraceStore"]
        Clients["Loopback Clients: HermesClient (:8642), PythonToolClient (:8765)"]
        Repos["Spring Data JPA Repositories (10 Entities -> MySQL)"]

        Sec --> Ctrls & AgentCtrls
        Ctrls --> BizSvcs
        AgentCtrls --> AgentSvc
        AgentSvc --> BizSvcs & Clients & Repos
        BizSvcs --> Repos
    end

    subgraph PythonModules["Python Offline ML & Agent Runtime (src/ & scripts/)"]
        MLPipe["Offline Pipeline: src/injection, src/matching, src/ranking, scripts/import_ai.py"]
        EvalMod["Evaluation Suite: src/evaluation (evaluate_test, sample_audit, evaluate_audit, setup_pilot, evaluate_pilot)"]
        AgentPy["Luna Runtime: src/agent (mcp_server.py, adapter.py, tools.py, evaluation_tools.py, context.py, loader.py)"]
        HermesPlug["Hermes Native Plugin: src/agent/hermes/plugins/t021_quality"]
        HermesPlug --> AgentPy
        AgentPy --> EvalMod
    end

    Services -->|"HTTP /api/v1/*"| Sec
    Clients -->|"Loopback HTTP"| AgentPy
    MLPipe -->|"Sinh data/queue.json"| BizSvcs
    MLPipe -->|"Sinh data/queue.json"| AgentPy
```

---

## 7. Sơ đồ Triển khai & Cô lập Cổng Mạng (Deployment Topology)

Trong môi trường triển khai chuẩn, chỉ cổng giao diện người dùng và API công khai có xác thực JWT được phép giao tiếp với trình duyệt; toàn bộ kênh giao tiếp giữa Java Backend, Hermes LLM Gateway và Python Adapter được khóa chặt trên giao diện **Loopback (`127.0.0.1`)**.

```mermaid
flowchart LR
    Browser["Trình duyệt Người dùng (Chrome / Edge)"]

    subgraph Host["Máy chủ Ứng dụng / Máy trạm Triển khai"]
        Vite["Vite Dev / Static Web Server (:5173)"]

        subgraph TrustedZone["Vùng Tin cậy Nội bộ (Loopback 127.0.0.1)"]
            Spring["Java 21 Spring Boot (:8080)"]
            PyAdapter["Python HTTP Adapter (127.0.0.1:8765)"]
            HermesGW["Hermes v1.0.2 Standalone API (127.0.0.1:8642)"]
            StdioMCP["Subprocess: python -m agent.mcp_server (stdio)"]
            MySQLDB[("MySQL 8.0 Server (localhost:3306)")]
            Disk[("Ổ đĩa cục bộ: data/queue.json, data/images/, results/")]
        end
    end

    Browser -->|"HTTP :5173"| Vite
    Browser -->|"REST Bearer JWT :8080"| Spring
    Spring <-->|"JDBC :3306"| MySQLDB
    Spring <-->|"X-Adapter-Key (127.0.0.1:8765)"| PyAdapter
    Spring <-->|"Bearer HERMES_API_KEY (127.0.0.1:8642)"| HermesGW
    HermesGW <-->|"Ống dẫn stdio JSON-RPC"| StdioMCP
    StdioMCP -->|"X-Agent-Service-Key + Context Token (:8080/internal/agent/*)"| Spring
    PyAdapter -->|"X-Agent-Service-Key + Context Token (:8080/internal/agent/*)"| Spring
    Spring -.->|"Đọc ảnh & queue.json"| Disk
    PyAdapter -.->|"Chỉ đọc queue.json & results/"| Disk
    StdioMCP -.->|"Chỉ đọc queue.json & results/"| Disk
```

---

## 8. Bảng Tổng hợp Công nghệ & Giao thức Tích hợp

| Phân hệ | Công nghệ & Phiên bản | Cổng / Giao thức | Cơ chế Bảo mật & Kiểm soát |
| :--- | :--- | :--- | :--- |
| **Offline Detector** | Python 3.11+, Ultralytics `YOLOv8s_da` (3-Fold, COCO RFS + FDA) | Batch CLI / Kaggle GPU | Chia tập cố định theo `session_id` (`zero_leakage = true`) |
| **Spatial Matching** | Python chuẩn (`src/matching/match.py`), 2-Pass IoU (`0,30/0,50/0,75`) | Batch CLI / Git LFS JSONL | Seed cố định, kiểm định `0` ảnh `unconfirmed` |
| **Tabular Meta-Ranker** | `LightGBM` V7.4 Tail Risk (140 đặc trưng), SQLite | Batch CLI (`score_queue.py`) | Hiệu chuẩn xác suất trên `val`, kiểm định hợp đồng dữ liệu `PASS` |
| **Frontend Web** | Vue 3.5, Vite 6.4, Pinia 3, Element Plus 2.9, Konva 9.3, ECharts 5.6, TailwindCSS | `http://localhost:5173` | Escape XSS thuần văn bản, khóa sửa khi phê duyệt, cô lập phím tắt |
| **Backend Chính** | Java 21, Spring Boot 3.5.16, Spring Security OAuth2 Resource Server, JPA | `http://127.0.0.1:8080` | JWT `HS256` (`issuer=reviewlab`), BCrypt, RBAC (`USER`/`ADMIN`), khóa phiên & SHA-256 |
| **Cơ sở dữ liệu** | MySQL 8.0 (`reviewer_db`, 10 bảng, múi giờ UTC) | `jdbc:mysql://localhost:3306` | Ràng buộc duy nhất `(session_id, image_id)`, `(final_task_id, image_id)` |
| **Python Adapter** | FastAPI / Threading HTTP Loopback (`src/agent/adapter.py`) | `http://127.0.0.1:8765` | Từ chối bind ngoài loopback, so khớp hằng thời gian `X-Adapter-Key`, giới hạn 1 MB |
| **Luna LLM & MCP** | Hermes v1.0.2 + Plugin `t021_quality` + `agent.mcp_server` (`mcp<2`) | `127.0.0.1:8642` + `stdio` | Kiểm tra bắt buộc đúng 10 công cụ T021 & 0 built-ins trước mỗi lượt gọi |
