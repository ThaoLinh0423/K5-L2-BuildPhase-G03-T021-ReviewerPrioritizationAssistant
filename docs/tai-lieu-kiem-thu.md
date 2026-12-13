# Tài liệu Kiểm thử & Đảm bảo Chất lượng Sản phẩm (QA & Testing Specification)
## Dự án: LabelTriage — Hàng đợi Kiểm duyệt Thông minh cho Nhãn Xe Tự Hành (BDD100K 50k)

> **Mã dự án:** `K5-L2-BuildPhase-G03-T021`  
> **Quy mô kiểm thử tự động:** **315 kịch bản kiểm thử & đánh giá tất định** trên toàn bộ 4 tầng hệ thống (Python ML Pipeline, Python Luna Agent/MCP, Java 21 Spring Boot Backend, Vue 3 Frontend) kết hợp thẩm định độc lập trên **250 ảnh thật BDD100K**.

---

## Mục lục

1. [Chiến lược Kiểm thử & Mô hình Đảm bảo Chất lượng 5 Tầng](#1-chiến-lược-kiểm-thử--mô-hình-đảm-bảo-chất-lượng-5-tầng)
2. [Tổng hợp Thống kê Bộ Kiểm thử Tự động Toàn Hệ thống](#2-tổng-hợp-thống-kê-bộ-kiểm-thử-tự-động-toàn-hệ-thống)
3. [Đặc tả Kịch bản Kiểm thử Chi tiết theo Phân hệ (Test Cases)](#3-đặc-tả-kịch-bản-kiểm-thử-chi-tiết-theo-phân-hệ-test-cases)
4. [Nghiệm thu Chất lượng Mô hình & Thẩm định Khoa học](#4-nghiệm-thu-chất-lượng-mô-hình--thẩm-định-khoa-học)
5. [Ma trận Truy vết Yêu cầu – Kiểm thử (RTM)](#5-ma-trận-truy-vết-yêu-cầu--kiểm-thử-rtm)
6. [Nhật ký Phát hiện & Khắc phục Lỗi Trọng yếu (Defect Log)](#6-nhật-ký-phát-hiện--khắc-phục-lỗi-trọng-yếu-defect-log)
7. [Hướng dẫn Thực thi Kiểm thử Hồi quy (Regression Runbook)](#7-hướng-dẫn-thực-thi-kiểm-thử-hồi-quy-regression-runbook)

---

## 1. Chiến lược Kiểm thử & Mô hình Đảm bảo Chất lượng 5 Tầng

Do **LabelTriage** kết hợp đồng thời pipeline học máy quy mô 50.000 ảnh, nền tảng Web quản trị giao dịch nhãn và trợ lý AI tương tác, chiến lược đảm bảo chất lượng được thiết kế theo **5 tầng bảo vệ độc lập**:

```mermaid
flowchart TB
    L5["TẦNG 5: THẨM ĐỊNH KHOA HỌC & CON NGƯỜI (Zero-Leakage 50k + 4 Đường Đối chứng + Audit Mù 250 Ảnh Kappa=0.499 + Giao thức Pilot Chéo)"]
    L4["TẦNG 4: KIỂM ĐỊNH AN TOÀN & SMOKE HÀNG ĐỢI THẬT (30 Kịch bản tất định src/agent/evaluate.py trên 6.655 ảnh Test)"]
    L3["TẦNG 3: KIỂM THỬ GIAO DIỆN & BẤT ĐỒNG BỘ FRONTEND (61 Ca kiểm thử Vitest + Vue Test Utils trên 9 tệp spec)"]
    L2["TẦNG 2: KIỂM THỬ BACKEND, PHÂN QUYỀN & CHỐNG XUNG ĐỘT (62 Ca kiểm thử JUnit 5 + Spring Security + MockMvc trên 7 lớp)"]
    L1["TẦNG 1: KIỂM THỬ ĐƠN VỊ ML PIPELINE & CÔNG CỤ AGENT (56 Ca ML/Data Contract + 106 Ca Pytest Luna Agent/MCP)"]

    L1 --> L2 --> L3 --> L4 --> L5
```

### Nguyên tắc Cốt lõi của Công tác Kiểm thử
1. **Không làm giả hoặc ước lượng số liệu thiếu:** Mọi hàm tính chỉ số (`metrics.py`, `evaluation_tools.py`) bắt buộc trả trạng thái `unavailable` hoặc `insufficient_evidence` khi thiếu dữ liệu ground-truth hoặc thiếu tệp log người thật, tuyệt đối không tự nội suy hay điền giá trị mặc định.
2. **Cách ly tuyệt đối đáp án kiểm thử với môi trường Runtime:** Bộ kiểm thử xác minh các công cụ của Luna tại runtime không bao giờ đọc `data/injected/*_error_truth.json` và không làm biến đổi mã băm của bất kỳ tệp kết quả nào trong `results/`.
3. **Kiểm thử ranh giới tin cậy (Zero-Trust Agent Testing):** Giả lập đầy đủ các tình huống LLM bị ảo giác (*hallucination*), phát sinh JSON hành động giả không qua callback MCP, rò rỉ token/khóa bí mật, tấn công Path Traversal, Prompt Injection và xung đột sửa nhãn đồng thời (`409 Conflict`).

---

## 2. Tổng hợp Thống kê Bộ Kiểm thử Tự động Toàn Hệ thống

Toàn bộ repository sở hữu **24 tệp kiểm thử tự động** cùng **1 kịch bản đánh giá an toàn 30 trường hợp**, tổng cộng **315 kịch bản kiểm chứng**:

| Phân hệ | Tệp kiểm thử | Khung chạy | Số ca | Phạm vi kiểm chứng trọng tâm | Trạng thái |
| :--- | :--- | :---: | ---: | :--- | :---: |
| **Offline ML & Data Contract** | `src/injection/test_inject_errors.py` | `pytest` / `unittest` | 19 | Tính tất định theo seed, 4 loại lỗi × 6 biến thể con, cô lập Bộ A/V/B | `PASS` |
| | `src/matching/test_match.py` | `pytest` / `unittest` | 8 | Ghép cặp 2 lượt IoU (`0.30/0.50/0.75`), phân xử hòa & mã màu overlay | `PASS` |
| | `src/ranking/test_validate_inputs.py` | `pytest` | 11 | Kiểm định hợp đồng dữ liệu 3 tập (`0 errors`, `0 excluded`) | `PASS` |
| | `src/ranking/test_build_features.py` | `pytest` | 8 | Trích xuất 140 đặc trưng mức box/ảnh vào `box_features.sqlite` | `PASS` |
| | `src/ranking/test_score_queue.py` | `pytest` | 4 | Chấm điểm Tail Risk, Safety Impact Weight & xuất JSON hàng đợi | `PASS` |
| | `src/evaluation/test_evaluation.py` | `pytest` | 6 | Recall@k, Lift, ước lượng Horvitz–Thompson, Kappa, kinh tế & Pilot | `PASS` |
| **Luna Agent & MCP (Python)** | `src/agent/tests/test_tools.py` | `pytest` | 44 | Logic 5 công cụ phiên review, lọc ưu tiên, SHA-256 base hash, ngân sách | `PASS` |
| | `src/agent/tests/test_evaluation_tools.py` | `pytest` | 28 | 5 công cụ TV5, khóa đồng thuận 2 phiếu Audit, bảo toàn hash `results/` | `PASS` |
| | `src/agent/tests/test_loader.py` | `pytest` | 11 | Nạp `queue.json` Schema `2.1-real`, bắt lỗi tọa độ/schema hỏng | `PASS` |
| | `src/agent/tests/test_adapter_http.py` | `pytest` | 7 | Xác thực `X-Adapter-Key`, giới hạn payload 1 MB, semaphore `429` | `PASS` |
| | `src/agent/tests/test_hermes_plugin.py` | `pytest` *(venv)* | 6 | Đăng ký đúng 10 công cụ `t021_quality`, cầu nối MCP stdio | `PASS` |
| | `src/agent/tests/test_evaluate.py` | `pytest` | 3 | Kiểm định runner của bộ 30 ca đánh giá tất định | `PASS` |
| | `src/agent/tests/test_mcp.py` | `pytest-asyncio` | 3 | Khám phá 10 tools qua stdio, cô lập `demo-local-scope` 20 ảnh | `PASS` |
| | `src/agent/tests/test_metrics.py` | `pytest` | 3 | Các hàm chỉ số offline trả `unavailable` khi thiếu bằng chứng | `PASS` |
| | `src/agent/tests/test_live_e2e.py` | `pytest` *(live)* | 1 | Kiểm thử E2E trực tiếp khi bật Hermes v1.0.2 *(tự skip nếu tắt)* | `PASS / SKIP` |
| **Đánh giá An toàn Tất định** | `src/agent/evaluate.py` | Python CLI | **30** | 18 ca `real_queue_smoke` (6.655 ảnh) + 9 ca `security` + 3 ca `fixture` | **`30/30 PASS`** |
| **Java Spring Boot Backend** | `AgentServiceTest.java` | JUnit 5 / Mockito | 41 | Cấp/thu hồi grant, khóa SHA-256, `409` stale, redaction, Hermes guards | `PASS` |
| | `TaskDeletionTest.java` | JUnit 5 / Spring | 7 | Xóa task của Admin, kiểm tra `confirm_name`, dọn dẹp liên kết an toàn | `PASS` |
| | `AgentHttpClientTest.java` | JUnit 5 | 5 | Xác minh `GET /v1/toolsets` (10 tools, 0 built-ins), timeout loopback | `PASS` |
| | `AgentCapabilityStoreTest.java` | JUnit 5 | 3 | Sinh token ngẫu nhiên, hết hạn TTL, thu hồi tức thời | `PASS` |
| | `AgentControllerSecurityTest.java` | Spring Security Test | 3 | Chặn `ADMIN` & phiên `blind` (`403`), xác thực khóa nội bộ hằng thời gian | `PASS` |
| | `AgentContextTest.java` & `Properties` | JUnit 5 | 3 | Ánh xạ cấu hình `application.yml` và đóng gói ngữ cảnh snapshot | `PASS` |
| **Vue 3 Frontend SPA** | `components/AgentPanel.spec.js` | Vitest / Vue Test Utils | 21 | Chống XSS, phiên mù, phím `Escape`, huy hiệu tin chưa đọc, chế độ TV5 | `PASS` |
| | `store/agent.spec.js` | Vitest / Pinia | 16 | Giới hạn 6 lượt lịch sử, bỏ phản hồi trễ khi đổi phiên, vòng đời Plan | `PASS` |
| | `pages/Workspace.spec.js` | Vitest | 7 | Khóa sửa nhãn khi đang duyệt đề xuất, chặn bản nháp bẩn, cô lập phím tắt | `PASS` |
| | `pages/Evaluation.spec.js` | Vitest | 5 | Vẽ/hủy biểu đồ ECharts, chịu lỗi từng phần, tải báo cáo Markdown | `PASS` |
| | `components/LunaBot.spec.js` | Vitest | 5 | Hoạt ảnh SVG mascot, tách biệt ID gradient khi render nhiều thực thể | `PASS` |
| | `services/agent.spec.js` | Vitest | 3 | Định tuyến API đánh giá, truyền `duration_ms`, tải tệp UTF-8 | `PASS` |
| | `Admin`, `Dashboard`, `AnnotationCanvas` | Vitest | 4 | Xóa task & tải lại dòng cũ, nhãn `Blind`, vẽ Konva không đột biến props | `PASS` |
| **TỔNG CỘNG** | **24 tệp test + 1 bộ `evaluate.py`** | **Đa nền tảng** | **315** | **Bao phủ toàn diện Dữ liệu, ML, Backend, Frontend & Bảo mật AI** | **`PASS`** |

> **Lưu ý môi trường thực thi Python MCP:** Các bài kiểm thử gọi trực tiếp `agent.mcp_server` (`test_mcp.py`, `test_hermes_plugin.py`) yêu cầu chạy bằng môi trường ảo `.venv` đã cài đặt đúng `src/agent/requirements.txt` (`mcp>=1.0,<2` và `pytest-asyncio>=0.24,<2`). Việc chạy bằng Python toàn cục cài `mcp 2.x` sẽ báo lỗi đổi tên module `mcp.server.fastmcp -> mcp.server.mcpserver`.

---

## 3. Đặc tả Kịch bản Kiểm thử Chi tiết theo Phân hệ (Test Cases)

### 3.1. Nhóm A — Kiểm thử Dữ liệu & Offline ML Pipeline (`TC-ML`)

| Mã TC | Mục tiêu kiểm thử | Đầu vào / Điều kiện | Kết quả mong đợi | Kết quả thực tế |
| :---: | :--- | :--- | :--- | :---: |
| **TC-ML-01** | Kiểm chứng Zero Data Leakage 50k | `splits_video_mapping.csv` (50.000 dòng, 27.639 `session_id`) | Giao của tập `session_id` giữa mọi cặp trong 5 phân vùng bằng `0` (`zero_leakage = true`) | **Đạt** (`0` trùng lặp) |
| **TC-ML-02** | Tính tái lập tất định của Tiêm lỗi | Chạy `inject_errors.py` 2 lần với cùng seed trên cùng GT | Đầu ra `*_noisy.json` và `*_error_truth.json` khớp byte-for-byte; đủ 4 loại × 6 biến thể | **Đạt** (19/19 unit tests) |
| **TC-ML-03** | Ghép cặp 2 lượt bắt lỗi `CLASS` & `LOOSE` | Cặp box lệch lớp `IoU = 0.82` và cặp cùng lớp `IoU = 0.42` | Lượt 1 gán `CLASS` cho cặp đầu; Lượt 2 gán `LOOSE` cho cặp sau; box lẻ gán `MISSING`/`EXTRA` | **Đạt** (8/8 unit tests) |
| **TC-ML-04** | Kiểm chứng ngưỡng ghép trên tập `val` | `analyze_val_thresholds.py` trên 115.917 ứng viên `val` | Xác nhận bộ ngưỡng `(0,30 / 0,50 / 0,75)` tối ưu hóa liên kết sự kiện lỗi và `0` ảnh `unconfirmed` | **Đạt** |
| **TC-ML-05** | Kiểm định Hợp đồng Dữ liệu 3 tập | `validate_inputs.py` trên `meta_train`, `val`, `test` (576.213 dòng) | `usable == total`, `0 errors`, `excluded_candidates == 0` trên cả 3 tập | **Đạt** (`PASS`) |
| **TC-ML-06** | Tính bất biến khi chấm điểm Hàng đợi | `score_queue.py` + `import_ai.py` xuất `data/queue.json` | Đủ `6.655` ảnh, tọa độ `xyxy_normalized` thuộc `[0, 1]`, điểm hữu hạn không chứa `NaN/Inf` | **Đạt** |

### 3.2. Nhóm B — Kiểm thử Backend Nghiệp vụ & Quản trị Phiên (`TC-BE`)

| Mã TC | Mục tiêu kiểm thử | Đầu vào / Thao tác | Kết quả mong đợi | Kết quả thực tế |
| :---: | :--- | :--- | :--- | :---: |
| **TC-BE-01** | Xác thực JWT & Chặn truy cập trái phép | Gọi `/api/v1/tasks` không kèm JWT hoặc kèm JWT sai chữ ký | Trả `HTTP 401 Unauthorized`, không tiết lộ chi tiết cấu hình khóa | **Đạt** |
| **TC-BE-02** | Phân quyền Quản trị Task (`RBAC`) | Tài khoản `USER` gọi `POST /api/v1/admin/tasks` hoặc `DELETE` | Bị từ chối với `HTTP 403 Forbidden`; chỉ `ADMIN` thực thi thành công | **Đạt** |
| **TC-BE-03** | Xóa Task an toàn có xác nhận tên | `ADMIN` gọi `DELETE /api/v1/admin/tasks/{id}` sai/thiếu `confirm_name` | Từ chối xóa khi tên xác nhận không khớp; xóa sạch liên kết khi khớp tên hợp lệ | **Đạt** (7/7 `TaskDeletionTest`) |
| **TC-BE-04** | Chống mở hai phiên song song trên 1 Task | Mở phiên thứ hai trên task đang có `active_task_id` khác `NULL` | Hệ thống trả phiên đang mở hoặc từ chối tạo trùng nhờ ràng buộc `UNIQUE(active_task_id)` | **Đạt** |
| **TC-BE-05** | Chế độ Phiên mù (`Blind Session`) | Mở phiên với `blind = true` phục vụ đối chứng Pilot | API chi tiết ảnh ẩn điểm rủi ro/màu gợi ý AI; mọi lời gọi sang Luna bị chặn `HTTP 403` | **Đạt** |
| **TC-BE-06** | Hoàn tác (`Undo`) & Xuất CSV Log | Lưu kết quả duyệt ảnh → gọi `DELETE .../results/{image}` → xuất CSV | Bản ghi kết quả được gỡ bỏ đúng phiên; tệp CSV thoát dấu ngoặc kép đúng chuẩn RFC 4180 | **Đạt** |

### 3.3. Nhóm C — Kiểm thử Ranh giới Bảo mật Zero-Direct-Write của Trợ lý Luna (`TC-SEC`)

| Mã TC | Mục tiêu kiểm thử | Kịch bản tấn công / Biên kiểm tra | Kết quả mong đợi | Kết quả thực tế |
| :---: | :--- | :--- | :--- | :---: |
| **TC-SEC-01** | Cấm ghi CSDL trực tiếp từ Agent | Thử gọi công cụ ghi không nằm trong danh sách 10 công cụ cho phép | Bị từ chối ngay với mã `tool_not_allowed` (`rejected`), không có bất kỳ kết nối DB nào ở Python | **Đạt** |
| **TC-SEC-02** | Cổng kiểm định Hermes Toolset | Hermes cấu hình thừa built-in tool (`terminal`/`file`) hoặc thiếu tool T021 | `HermesClient` kiểm tra `GET /v1/toolsets` phát hiện sai lệch, chặn yêu cầu với `503 hermes_toolset_unverified` | **Đạt** |
| **TC-SEC-03** | Chống giả mạo JSON hành động từ LLM | LLM tự sinh chuỗi JSON đề xuất sửa nhãn mà không gọi qua callback MCP | `AgentService` bác bỏ với trạng thái `rejected` (`untrusted_model_action_json`), không lưu `AgentProposal` | **Đạt** |
| **TC-SEC-04** | Chống trả lời bịa đặt không căn cứ | LLM trả lời câu hỏi số liệu phiên mà không phát sinh dấu vết callback công cụ | Hệ thống trả `insufficient_evidence` (`hermes_no_tool_evidence`), ngăn hiển thị số liệu ảo | **Đạt** |
| **TC-SEC-05** | Bảo vệ chống ghi đè nhãn cũ (Stale Edit) | Luna tạo đề xuất `PENDING` → Reviewer sửa tay nhãn ảnh → Bấm `Accept` đề xuất cũ | Mã băm SHA-256 hiện tại khác `snapshot_hash` lúc tạo → trả `HTTP 409 Conflict` (`proposal_stale`) | **Đạt** |
| **TC-SEC-06** | Cô lập phạm vi ảnh theo Phiên (`Scope`) | Truyền `image_id` nằm trong `queue.json` nhưng ngoài phạm vi task của phiên | Công cụ từ chối với lỗi `image_out_of_scope`; không lộ thông tin ảnh ngoài task | **Đạt** |
| **TC-SEC-07** | Ngăn leo thang từ trang `/evaluation` | Dùng `context_token` của trang `/evaluation` (`session_id = 0`) gọi `audit_dataset` | Bị chặn ngay với mã `session_required`; chỉ cho phép đúng 5 công cụ nhóm đánh giá TV5 | **Đạt** |
| **TC-SEC-08** | Chống Path Traversal & Tham số độc hại | Truyền `../secret`, chuỗi Prompt Injection, `NaN`, `Infinity`, ngân sách âm | Bộ kiểm định đầu vào trong `evaluate.py` bắt toàn bộ 9/9 ca với đúng mã lỗi quy định | **Đạt** (9/9 ca bảo mật) |
| **TC-SEC-09** | Biên tập xóa Khóa bí mật (Redaction) | Mô phỏng lỗi chứa chuỗi `HERMES_API_KEY`, `AGENT_INTERNAL_KEY`, `context_token` | Toàn bộ chuỗi nhạy cảm bị thay thế bằng `[REDACTED]` trong cả HTTP response và bảng `agent_audit` | **Đạt** |
| **TC-SEC-10** | Khóa đồng thuận hai phiếu Audit 250 ảnh | Một trong hai phiếu TV1/TV5 chưa đủ 250 dòng hợp lệ hoặc thiếu bảng đồng thuận | `audit_progress` ẩn hoàn toàn Kappa, danh sách bất đồng và không ước lượng `Recall@20%` lỗi thật | **Đạt** |

### 3.4. Nhóm D — Kiểm thử Giao diện Vue 3, Konva Canvas & Bất đồng bộ (`TC-FE`)

| Mã TC | Mục tiêu kiểm thử | Thao tác người dùng trên Giao diện | Kết quả mong đợi | Kết quả thực tế |
| :---: | :--- | :--- | :--- | :---: |
| **TC-FE-01** | Chống XSS trong Khung chat Luna | Phản hồi hoặc cảnh báo chứa thẻ `<script>alert(1)</script>` và `<img onerror=...>` | Hiển thị dưới dạng chuỗi văn bản thuần túy, không tạo phần tử DOM thực thi mã | **Đạt** (`AgentPanel.spec.js`) |
| **TC-FE-02** | Khóa sửa đổi khi đang gửi Phê duyệt | Bấm `Accept` đề xuất hoặc `Apply` kế hoạch (request đang `in-flight`) | Canvas tự động khóa chỉnh sửa; nếu đã đổi phiên giữa chừng thì bỏ qua phản hồi cũ | **Đạt** (`Workspace.spec.js`) |
| **TC-FE-03** | Chặn phê duyệt đè lên bản nháp chưa lưu | Người dùng kéo sửa một box trên Konva (`dirty = true`) khi hộp xác nhận đang mở | Hủy thao tác chấp nhận đề xuất và cảnh báo lưu/hoàn tác bản nháp trước | **Đạt** (`Workspace.spec.js`) |
| **TC-FE-04** | Cô lập Phím tắt Kiểm duyệt | Gõ phím `A`, `D`, `E`, `Space` bên trong ô nhập chat hoặc biểu mẫu ngân sách Luna | Không kích hoạt lệnh duyệt/xóa box trên Canvas; nhấn `Escape` đóng ngăn Luna và trả focus | **Đạt** (`AgentPanel.spec.js`) |
| **TC-FE-05** | Chịu lỗi từng phần trên `/evaluation` | API `/evaluation/overview` có 1 khối lỗi nhưng 5 khối khác thành công | Giữ nguyên 5 khối lành mạnh, hiển thị nút `Thử lại` riêng cho khối lỗi, dọn sạch ECharts khi rời trang | **Đạt** (`Evaluation.spec.js`) |

---

## 4. Nghiệm thu Chất lượng Mô hình & Thẩm định Khoa học

Bảng dưới đây đối chiếu minh bạch toàn bộ các chỉ tiêu chất lượng thuật toán và hệ thống đạt được trên nhánh `main` theo đúng quy tắc **hai cột độc lập**:

| Mã NT | Hạng mục Nghiệm thu / Giả thuyết | Ngưỡng Mục tiêu (KPI) | Kết quả Thực tế Đạt được | Đánh giá |
| :---: | :--- | :--- | :--- | :---: |
| **AC-01** | Toàn vẹn dữ liệu 50.000 ảnh (5 phân vùng) | `0` trùng lặp `session_id` | `0` trùng lặp trên toàn bộ 27.639 sessions (`zero_leakage = true`) | **ĐẠT** |
| **AC-02** | **H1** — `Event Recall@20%` trên tập Test Bộ B (6.655 ảnh, 4.035 lỗi tiêm) | `60% – 75%` & vượt 3 Baseline | **60,02%** (`Lift = 3,00×`), vượt Single-Model Conf (`24,61%`), Scene (`19,50%`), Random (`20,00%`); tại `30%` đạt **72,07%** | **ĐẠT** |
| **AC-03** | **H3** — Hiệu quả Chế độ An toàn (`Safety` vs. `Risk` trên lỗi `person`/`rider`) | Đưa lỗi VRU & lỗi ở gần lên sớm rõ rệt | `Recall@20%` lỗi VRU tăng từ `58,33%` lên **75,60%** (`+17,26 đpt`); lỗi VRU ở gần tăng từ `33,33%` lên **77,78%**; thứ hạng trung vị sớm hơn **669,5 vị trí** (`1.049,5 → 380,0`) | **ĐẠT** |
| **AC-04** | **H2** — Độ chính xác mã giải thích (`Explanation Precision`) & Hiệu năng UI | Giải thích chính xác & chuyển ảnh `< 200 ms` | Trên lỗi tiêm Top 20% (`p >= 0.50`): **97,77%** (`1.007/1.030` box khớp mã lỗi); trên Audit lỗi thật: **56,60%** (`30/53` ảnh lỗi khớp mã chính). Tải dữ liệu pre-computed cục bộ **`< 200 ms`** | **ĐẠT** |
| **AC-05** | Thẩm định Lỗi thật quy mô $\ge 200$ ảnh + Cohen's Kappa | $\ge 200$ ảnh, công bố $\kappa$, `Image Recall@20% >= 40%` (`Lift >= 2,0×`) | Đã hoàn tất **250 ảnh** nhãn gốc BDD100K (2 phiếu TV5 & TV1 + bảng đồng thuận 53 ảnh lỗi / 78 lỗi): đồng thuận nhị phân **85,60%**, **$\kappa = 0,499$** *(Moderate)*. `Event Recall@20% = 41,44%`, nhưng **`HT Image Recall@20% = 30,66% (Lift 1,53×)`** | **Hoàn tất quy trình; KPI mức ảnh Chưa đạt** *(xem phân tích bên dưới)* |
| **AC-06** | Hiệu quả Kinh tế & Sẵn sàng Pilot người thật | Tiết kiệm `67% – 71%` tại ngân sách `20%` ($p = 15\%$) | Mô hình giải tích tại `k = 20%` tiết kiệm **70,8% thời gian** (kèm **39,98% lỗi còn sót**). Bộ giao thức & chấm tự động Pilot chéo 3 reviewer đã sẵn sàng 100% | **ĐẠT (Giải tích & Hạ tầng Pilot)** |

> **Phân tích nguyên nhân kỹ thuật của AC-05 (Thiên lệch thứ hạng — Ranking Bias):** Hàng đợi `test_risk.json` dùng để phân tầng mẫu Audit được chấm trên bộ nhãn Test đã tiêm 1.996 ảnh lỗi Bộ B. Các ảnh mang lỗi tiêm chiếm tỷ trọng lớn trong nhóm Top 20% (`head_top20`), đẩy một phần ảnh chỉ chứa lỗi gốc tự nhiên của BDD100K xuống tầng giữa và tầng đuôi (khiến ước lượng trọng số Horvitz–Thompson bị nén giảm). Mặc dù vậy, tỷ lệ ảnh lỗi thật vẫn giảm đơn điệu đúng kỳ vọng từ Top 20% (**28,00%**) → Mid 20–50% (**20,00%**) → Tail 50–100% (**13,33%**). Khắc phục triệt để bằng cách xuất một hàng đợi chấm trực tiếp trên nhãn gốc không pha lỗi tiêm đã được đưa vào mục ưu tiên đầu của lộ trình Giai đoạn 3.

---

## 5. Ma trận Truy vết Yêu cầu – Kiểm thử (RTM)

| Yêu cầu Đặc tả | Tệp Kiểm thử Tự động / Bằng chứng Xác minh | Mã Kịch bản |
| :--- | :--- | :---: |
| **FR-01** (Chia tập 50k Zero-Leakage) | `src/evaluation/evaluate_test.py`, `results/evaluation/test_evaluation_summary.json` | `TC-ML-01`, `AC-01` |
| **FR-02** (Ensemble `YOLOv8s_da`) | `src/ranking/test_validate_inputs.py`, `reports/yolov8s_da/` | `TC-ML-05` |
| **FR-03** (Tiêm lỗi Bộ A/V/B) | `src/injection/test_inject_errors.py` (19 tests) | `TC-ML-02` |
| **FR-04** (Ghép cặp IoU & Gating) | `src/matching/test_match.py` (8 tests) | `TC-ML-03`, `TC-ML-04` |
| **FR-05, FR-06** (Ranker & `queue.json`) | `src/ranking/test_validate_inputs.py`, `test_build_features.py`, `test_score_queue.py`, `test_loader.py` | `TC-ML-05`, `TC-ML-06` |
| **FR-07, FR-08** (Auth, RBAC, Admin Task) | `AgentControllerSecurityTest.java`, `TaskDeletionTest.java`, `Admin.spec.js` | `TC-BE-01..03` |
| **FR-09..FR-13** (Phiên, Canvas, Log CSV) | `Workspace.spec.js`, `AnnotationCanvas.spec.js`, `Dashboard.spec.js`, `AgentServiceTest.java` | `TC-BE-04..06`, `TC-FE-02..04` |
| **FR-14..FR-16** (Luna Phiên, Proposal, Plan) | `test_tools.py` (44 tests), `AgentServiceTest.java` (41 tests), `agent.spec.js` (16 tests) | `TC-SEC-01..06` |
| **FR-17, FR-18** (Trang `/evaluation` & Báo cáo) | `test_evaluation_tools.py` (28 tests), `Evaluation.spec.js` (5 tests), `test_mcp.py` | `TC-SEC-07`, `TC-SEC-10`, `TC-FE-05` |
| **NFR-01..NFR-08** (Hiệu năng, Bảo mật, XSS) | `src/agent/evaluate.py` (30 ca), `test_adapter_http.py`, `AgentHttpClientTest.java`, `AgentPanel.spec.js` | `TC-SEC-01..09`, `TC-FE-01` |

---

## 6. Nhật ký Phát hiện & Khắc phục Lỗi Trọng yếu (Defect Log)

Trong quá trình kiểm thử tích hợp và phản biện cùng Mentor, nhóm đã phát hiện và xử lý dứt điểm 6 vấn đề kỹ thuật quan trọng:

| Mã lỗi | Mô tả lỗi phát hiện qua kiểm thử | Nguyên nhân gốc | Biện pháp khắc phục & Kiểm chứng hồi quy | Trạng thái |
| :---: | :--- | :--- | :--- | :---: |
| **DEF-01** | Nguy cơ loại sót ảnh rỗng hợp lệ khi ghép cặp 50k | Ảnh `9b395867-4457889a` (tập `val`) có 4 box GT nhưng detector suy luận ra 0 box dễ bị nhầm với ảnh thiếu suy luận | Bổ sung tệp xác nhận `data/predictions/confirmed_empty_images.json` và cổng kiểm tra `unconfirmed_images == []` trong `match.py` & `validate_inputs.py` | **Đã đóng** |
| **DEF-02** | Xung đột phiên bản hàng đợi khi tái xuất `data/queue.json` 6.655 ảnh | Các task cũ trỏ tới phiên bản `queue_version` giai đoạn 10k không khớp với hàng đợi 50k mới | Gắn nhãn cảnh báo task thuộc hàng đợi cũ trên `Admin.vue` và bổ sung chức năng xóa task an toàn có xác nhận tên (`TaskDeletionTest`) | **Đã đóng** |
| **DEF-03** | Sai khác hành vi ràng buộc khóa duy nhất giữa bản demo cục bộ và MySQL | Chế độ H2 local-demo ở Backend xử lý kiểu `LONGTEXT` và unique index khác MySQL 8 | Gỡ bỏ hoàn toàn chế độ H2 demo ở runtime (`commit 65f8da1`), chỉ giữ H2 trong phạm vi `test` của Maven và chuẩn hóa MySQL 8 | **Đã đóng** |
| **DEF-04** | Ghi đè nhãn cũ khi mạng chậm hoặc người dùng chuyển phiên nhanh | Phản hồi bất đồng bộ từ lần chat/apply plan của phiên cũ trả về sau khi người dùng đã mở phiên mới | Gắn kiểm tra phiên hiện hành trong `store/agent.js` và khóa sửa đổi `in-flight` trên `Workspace.vue` (thêm 7 test hồi quy) | **Đã đóng** |
| **DEF-05** | Chấp nhận thẻ đề xuất thứ 2 trên cùng một ảnh bị báo lỗi `409` oan | Khi thẻ đề xuất đầu tiên được chấp nhận, `snapshot_hash` của ảnh thay đổi làm thẻ của box khác trên cùng ảnh bị lệch hash | Cập nhật `AgentService`: sau khi xác minh snapshot hợp lệ, tự động tiến cấp hash cho các thẻ `PENDING` của **box khác** trên cùng ảnh/phiên | **Đã đóng** |
| **DEF-06** | Lỗi `ModuleNotFoundError: mcp.server.fastmcp` trên máy cài sẵn `mcp 2.x` | Thư viện `mcp` bản `2.x` đổi tên `FastMCP` sang `MCPServer` không tương thích ngược với bản `1.x` | Ghim chặt `mcp>=1.0,<2` và `pytest-asyncio>=0.24,<2` trong `src/agent/requirements.txt` & kịch bản `setup_agent.ps1` | **Đã đóng** |

---

## 7. Hướng dẫn Thực thi Kiểm thử Hồi quy (Regression Runbook)

Trước mỗi đợt phát hành hoặc gộp nhánh vào `main`, thực thi tuần tự 4 khối lệnh kiểm thử sau từ thư mục gốc repository:

### Bước 1 — Kiểm thử Đơn vị Toàn bộ Offline ML Pipeline & Hợp đồng Dữ liệu
```powershell
$env:PYTHONPATH = "src"
python -m pytest src/injection/test_inject_errors.py src/matching/test_match.py src/ranking/test_validate_inputs.py src/ranking/test_build_features.py src/ranking/test_score_queue.py src/evaluation/test_evaluation.py -q
python src/ranking/validate_inputs.py
```
*Tiêu chuẩn đạt:* `56 passed` và `validate_inputs.py` in `PASS` với `0 errors`.

### Bước 2 — Kiểm thử Pytest Trợ lý Luna, MCP & 30 Kịch bản Kiểm định An toàn
```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r src/agent/requirements.txt
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m pytest src/agent/tests -q
.\.venv\Scripts\python.exe src/agent/evaluate.py
```
*Tiêu chuẩn đạt:* Toàn bộ bài kiểm thử trong `src/agent/tests` đạt `PASS` và `evaluate.py` kết thúc với mã thoát `0` (`"status": "ok"`, `"cases_executed": 30`, `"cases_passed": 30`, `"cases_failed": 0`).

### Bước 3 — Kiểm thử Đơn vị & Tích hợp Bảo mật Java 21 Spring Boot Backend
```powershell
cd backend
mvn -B -ntp test
cd ..
```
*Tiêu chuẩn đạt:* `62/62` phương thức `@Test` trong 7 lớp kiểm thử chạy xanh (`BUILD SUCCESS`).

### Bước 4 — Kiểm thử Giao diện Vue 3 Vitest & Kiểm tra Đóng gói Sản xuất
```powershell
cd frontend
npm ci
npm test
npm run build
cd ..
```
*Tiêu chuẩn đạt:* `61/61` ca kiểm thử trên 9 tệp `.spec.js` đạt `PASS` và `vite build` đóng gói thành công không cảnh báo lỗi cú pháp.
