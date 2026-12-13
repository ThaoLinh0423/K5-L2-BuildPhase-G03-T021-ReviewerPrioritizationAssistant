# Tài liệu Đặc tả Yêu cầu & Thiết kế Hệ thống (SRS & SDD)
## Dự án: LabelTriage — Hàng đợi Kiểm duyệt Thông minh cho Nhãn Xe Tự Hành (BDD100K 50k)

> **Mã dự án:** `K5-L2-BuildPhase-G03-T021`  
> **Phiên bản tài liệu:** `2.1` (Đồng bộ mã nguồn nhánh `main` — Pipeline 50.000 ảnh, Spring Boot 3.5.16, Vue 3.5 & Trợ lý Chất lượng Luna)

---

## Mục lục

1. [Giới thiệu & Phạm vi Hệ thống](#1-giới-thiệu--phạm-vi-hệ-thống)
2. [Đặc tả Yêu cầu Chức năng (Functional Requirements)](#2-đặc-tả-yêu-cầu-chức-năng-functional-requirements)
3. [Đặc tả Yêu cầu Phi chức năng (Non-Functional Requirements)](#3-đặc-tả-yêu-cầu-phi-chức-năng-non-functional-requirements)
4. [Thiết kế Chi tiết Thuật toán & Pipeline Học máy](#4-thiết-kế-chi-tiết-thuật-toán--pipeline-học-máy)
5. [Thiết kế Cơ sở Dữ liệu Quan hệ (MySQL 8.0 & ER Diagram)](#5-thiết-kế-cơ-sở-dữ-liệu-quan-hệ-mysql-80--er-diagram)
6. [Thiết kế Máy trạng thái Nghiệp vụ (State Machines)](#6-thiết-kế-máy-trạng-thái-nghiệp-vụ-state-machines)
7. [Đặc tả Giao diện Lập trình (REST API, Loopback & MCP Contracts)](#7-đặc-tả-giao-diện-lập-trình-rest-api-loopback--mcp-contracts)
8. [Thiết kế Giao diện Người dùng & Trải nghiệm Kiểm duyệt (Frontend)](#8-thiết-kế-giao-diện-người-dùng--trải-nghiệm-kiểm-duyệt-frontend)

---

## 1. Giới thiệu & Phạm vi Hệ thống

### 1.1. Mục đích và Định vị Bài toán
Trong các dự án gán nhãn thị giác máy tính cho xe tự hành quy mô lớn (như BDD100K với 50.000 ảnh và 990.759 bounding box), tỷ lệ ảnh thực sự chứa lỗi thường chỉ chiếm khoảng 15%–18%. Việc rà soát tuần tự theo thứ tự tệp khiến đội ngũ QA tiêu tốn phần lớn ngân sách giờ công vào các ảnh đã sạch.

**LabelTriage (Reviewer Prioritization Assistant)** không nhằm tự động ghi đè nhãn không qua kiểm soát, mà giải quyết bài toán **Xếp hạng Ưu tiên có Ràng buộc Ngân sách và Có Giải thích (Explainable Budgeted Ranking)** theo ba nguyên lý:
- **Đúng thứ tự:** Đưa các ảnh có xác suất sai nhãn cao hoặc chứa rủi ro an toàn giao thông nghiêm trọng lên đầu hàng đợi.
- **Đúng chỗ:** Khoanh vùng trực quan từng bounding box nghi vấn bằng overlay 5 màu kèm mã lý do cụ thể (`MISSING`, `EXTRA`, `CLASS`, `LOOSE`, `OK`).
- **Đúng mức:** Cung cấp công cụ lập kế hoạch theo ngân sách (`%` hoặc số phút) đi kèm ước lượng minh bạch số lỗi bắt được, thời gian tiết kiệm và tỷ lệ lỗi còn sót.

### 1.2. Phân loại Tác nhân (Actors)

| Tác nhân | Mã vai trò | Quyền hạn & Trách nhiệm chính |
| :--- | :---: | :--- |
| **Reviewer (Kiểm duyệt viên)** | `USER` | Nhận task được giao, mở phiên kiểm duyệt (`SEQUENTIAL`, `STANDARD`, `SAFETY`), xem overlay, sửa nhãn trên Canvas Konva, dùng phím tắt, tương tác với trợ lý Luna (trong phiên thường), phê duyệt/từ chối đề xuất sửa nhãn, xuất log phiên và truy cập trang `/evaluation`. |
| **Trưởng nhóm QA / Quản trị viên** | `ADMIN` | Toàn quyền xem danh sách người dùng, tạo review task theo dải chỉ số hàng đợi, phân công cho reviewer, xóa task (có xác nhận tên), giám sát tiến độ và truy cập trang phân tích `/evaluation` (bị chặn `403` đối với các API sửa nhãn của `USER`). |
| **Kỹ sư ML & Kiểm định viên** | `CLI / Ops` | Vận hành pipeline huấn luyện ngoại tuyến (`YOLOv8s_da`, tiêm lỗi, ghép cặp IoU, `LightGBM`), xuất `data/queue.json`, thực hiện chấm mù Audit 250 ảnh và tổng hợp số liệu thực nghiệm TV5. |

### 1.3. Thuật ngữ Kỹ thuật
- **OOF (Out-of-Fold):** Dự đoán của mô hình fold $k$ trên phần dữ liệu không nằm trong tập huấn luyện của chính fold đó.
- **Candidate Box:** Cặp ghép giữa một nhãn hiện tại và một dự đoán từ ensemble, hoặc một box đơn lẻ không có đối ứng (sinh ra `MISSING` hoặc `EXTRA`).
- **VRU (Vulnerable Road Users):** Nhóm đối tượng tham gia giao thông dễ tổn thương (`person`, `rider`, mở rộng `bicycle`, `motorcycle`).
- **Blind Session:** Phiên kiểm duyệt mù phục vụ đối chứng thực nghiệm Pilot — ẩn toàn bộ điểm rủi ro, màu gợi ý AI và khóa hoàn toàn trợ lý Luna (`HTTP 403`).
- **Snapshot Hash (SHA-256):** Mã băm trạng thái nhãn hiện tại của ảnh trước thời điểm trợ lý Luna thực thi công cụ, dùng để phát hiện và chặn ghi đè dữ liệu cũ (`HTTP 409 Conflict`).

---

## 2. Đặc tả Yêu cầu Chức năng (Functional Requirements)

### 2.1. Phân hệ Offline ML & Chuẩn bị Hàng đợi (`src/`, `scripts/`)

| Mã YC | Tên yêu cầu | Mô tả đặc tả chi tiết |
| :---: | :--- | :--- |
| **FR-01** | Phân vùng dữ liệu Zero-Leakage | Chia 50.000 ảnh BDD100K (10 lớp chuẩn hóa) thành 5 tập cố định theo `session_id` (`clean_train`, `yolo_test`, `meta_train`, `val`, `test`) đảm bảo `0` trùng lặp session giữa bất kỳ hai tập nào. |
| **FR-02** | Suy luận Ensemble Detector | Huấn luyện xoay vòng 3 mô hình `YOLOv8s_da` trên `clean_train` (kết hợp Repeat Factor Sampling và Fourier Domain Adaptation), xuất dự đoán OOF và dự đoán hợp nhất Ensemble (`bbox`, `category_name`, `confidence`, `model_variance`, `num_models_agreed`). |
| **FR-03** | Tiêm lỗi có kiểm soát | Sinh dữ liệu nhãn nhiễu có seed tái lập cho 4 loại lỗi (`MISSING`, `EXTRA`, `CLASS`, `LOOSE` × 6 biến thể con) với 3 bộ tham số độc lập: Bộ A (`meta_train`), Bộ V (`val`), Bộ B (`test`). |
| **FR-04** | Ghép cặp không gian & Mã lý do | Ghép 1-1 hai lượt theo IoU (`0,30 / 0,50 / 0,75`) giữa nhãn hiện tại và dự đoán ensemble để xuất `candidates.jsonl`, `targets.jsonl`, `events.jsonl` và `overlays.jsonl` 5 màu. |
| **FR-05** | Chấm điểm & Xếp hạng hai chế độ | Trích xuất đặc trưng mức box vào `box_features.sqlite`, huấn luyện `LightGBM`, hiệu chuẩn xác suất trên `val`, tổng hợp điểm mức ảnh ra hai hàng đợi: `test_risk.json` (Tail Risk) và `test_safety.json` (nhân `Impact Weight`). |
| **FR-06** | Hợp nhất hợp đồng dữ liệu Web | Kịch bản `scripts/import_ai.py` kiểm tra tính hợp lệ và đóng gói kết quả xếp hạng thành `data/queue.json` (Schema `2.1-real`, 6.655 ảnh Test) kèm mã phiên bản hàng đợi (`queue_version`). |

### 2.2. Phân hệ Ứng dụng Web Kiểm duyệt (`backend/`, `frontend/`)

| Mã YC | Tên yêu cầu | Mô tả đặc tả chi tiết |
| :---: | :--- | :--- |
| **FR-07** | Xác thực & Phân quyền RBAC | Hỗ trợ đăng ký (`/api/v1/auth/register`), đăng nhập (`/api/v1/auth/login`) băm mật khẩu bằng `BCrypt`, cấp JWT `HS256` (`issuer = reviewlab`) và phân tách quyền truy cập giữa `USER` và `ADMIN`. |
| **FR-08** | Quản trị & Phân công Task | Cho phép `ADMIN` tạo `ReviewTask` theo khoảng chỉ số ảnh `[start_index, end_index]` gắn với một `USER`, đảm bảo một ảnh trong cùng `queue_version` không bị giao trùng lặp qua bảng `review_task_images`, và hỗ trợ xóa task kèm xác nhận tên. |
| **FR-09** | Quản lý Phiên Kiểm duyệt | Cho phép `USER` mở phiên (`ReviewSession`) trên task được giao với chế độ `SEQUENTIAL`, `STANDARD` (Risk) hoặc `SAFETY`, cấu hình `budget_percent` và cờ `blind` (chế độ duyệt mù). Mỗi task tại một thời điểm chỉ có tối đa một phiên `ACTIVE`. |
| **FR-10** | Không gian Canvas Konva & Phím tắt | Hiển thị khung hình độ phân giải gốc với lớp phủ bounding box 5 màu, tự động phóng to vùng nghi vấn, cho phép thêm/xóa/đổi lớp/kéo chỉnh khung hình học và thao tác nhanh bằng bàn phím (`A`, `E`, `D`, `Space`, `Ctrl+S`). |
| **FR-11** | Lưu Kết quả, Hoàn tác & Bấm giờ | Lưu kết quả duyệt từng ảnh (`CONFIRMED`, `EDITED`, `SKIPPED`) cùng nhãn sau chỉnh sửa, danh sách lỗi xác nhận, thời gian thao tác (`duration_ms`), hỗ trợ hoàn tác (`DELETE .../results/{image}`) và ghi nhật ký sự kiện chi tiết (`review_logs`). |
| **FR-12** | Thanh Ngân sách & Dự báo Kinh tế | Cho phép điều chỉnh ngân sách duyệt (`5%–100%`), tính toán tức thời số ảnh mục tiêu, tiến độ hoàn thành, thời gian đã dùng và ước lượng đánh đổi giờ công / lỗi còn sót. |
| **FR-13** | Tổng kết Phiên & Xuất CSV Log | Màn hình `/summary/:id` tổng hợp số ảnh đã duyệt, mật độ lỗi phát hiện, thời gian trung bình và xuất tệp CSV chuẩn (`GET .../export/logs`) phục vụ chấm tự động thí nghiệm Pilot. |

### 2.3. Phân hệ Trợ lý Chất lượng Luna & Không gian Đánh giá TV5 (`src/agent/`, `com.reviewer.agent`)

| Mã YC | Tên yêu cầu | Mô tả đặc tả chi tiết |
| :---: | :--- | :--- |
| **FR-14** | Hỏi đáp Giải thích & Lọc Phiên | Trợ lý Luna hỗ trợ giải thích điểm rủi ro mức ảnh/box (`explain_risk`), lọc danh sách ảnh nghi vấn trong phạm vi phiên (`audit_dataset`) và báo cáo tiến độ thực tế (`generate_report`) thông qua `Hermes v1.0.2` hoặc `Fallback Adapter`. |
| **FR-15** | Đề xuất Sửa nhãn Xác nhận Hai bước | Công cụ `suggest_correction` sinh thẻ đề xuất (`ADD_BOX`, `REMOVE_BOX`, `CHANGE_CLASS`, `EDIT_BOX`) ở trạng thái `PENDING`. Nhãn chỉ được lưu vào MySQL khi reviewer bấm **Chấp nhận** và snapshot SHA-256 của ảnh chưa bị thay đổi. |
| **FR-16** | Lập Kế hoạch Ngân sách Thông minh | Công cụ `optimize_budget` chọn tập con ảnh tối ưu theo `%`, số phút hoặc số ảnh dựa trên tốc độ duyệt trung vị thực tế (không tự bịa thời gian mặc định), cho phép xem trước (`preview`), áp dụng sắp xếp lại phiên (`apply`) hoặc hủy (`cancel`). |
| **FR-17** | Không gian Đánh giá TV5 (`/evaluation`) | Cung cấp trang trực quan hóa độc lập cho cả `USER` và `ADMIN` hiển thị 4 đường cong đối chứng `Recall@k`, so sánh H3 Safety, bảng hai cột Lỗi tiêm vs. Audit 250 ảnh nhãn gốc, kinh tế học, tiến độ Pilot và khung chat hỏi đáp trực tiếp với Luna trên dữ liệu TV5. |
| **FR-18** | Xuất Báo cáo Nghiệm thu Tiếng Việt | Công cụ `evaluation_report` sinh văn bản Markdown UTF-8 chuẩn 8 mục (`bao-cao-tv5-nhap.md`) tách biệt rõ lỗi tiêm và lỗi thật kèm cảnh báo thiên lệch thứ hạng để tải trực tiếp về trình duyệt. |

---

## 3. Đặc tả Yêu cầu Phi chức năng (Non-Functional Requirements)

| Mã YC | Thuộc tính chất lượng | Chỉ tiêu & Cơ chế đảm bảo kỹ thuật |
| :---: | :--- | :--- |
| **NFR-01** | Hiệu năng phản hồi giao diện | Thời gian nạp dữ liệu ảnh và vẽ overlay khi chuyển khung hình đạt **`< 200 ms`** trên môi trường cục bộ nhờ nạp sẵn `data/queue.json` vào bộ nhớ (`QueueService`) và tiền tải khung hình kế tiếp. |
| **NFR-02** | Kiểm soát đồng thời & Chống quá tải | Giới hạn tối đa **`4` yêu cầu Agent đồng thời** bằng `Semaphore` tại Java Backend và Python Adapter (trả `HTTP 429` khi bận); giới hạn kích thước payload Adapter `<= 1 MB`; timeout chặt chẽ (`20s` cho Fallback, `180s` cho Hermes, `210s` ở trình duyệt). |
| **NFR-03** | Bảo mật Zero-Direct-Write | Tiến trình Python MCP và Adapter không chứa driver MySQL, không có công cụ ghi tệp/DB và không đọc `*_error_truth.json`. Hermes bị kiểm tra bắt buộc qua `GET /v1/toolsets` phải có đúng 10 công cụ T021 và `0` công cụ hệ thống (terminal/file/web) trước mỗi yêu cầu. |
| **NFR-04** | Toàn vẹn dữ liệu & Chống ghi đè | Mọi thao tác chấp nhận đề xuất hoặc áp dụng kế hoạch đều khóa phiên (`lockActiveSession`) và so khớp mã băm SHA-256 của nhãn hiện tại với snapshot lúc sinh đề xuất; trả `HTTP 409 Conflict` nếu dữ liệu đã cũ (`proposal_stale`). |
| **NFR-05** | Bảo vệ thông tin bí mật | Xác thực khóa nội bộ (`X-Agent-Service-Key`, `X-Adapter-Key`) bằng phép so sánh hằng thời gian (*constant-time comparison*); thu hồi `context_token` ngay trong khối `finally`; tự động biên tập xóa (*redact*) mọi khóa bí mật và token khỏi phản hồi lỗi lẫn bảng `agent_audit`. |
| **NFR-06** | Chống tấn công giao diện (XSS) | Mọi nội dung văn bản từ mô hình hoặc dữ liệu nhãn trong `AgentPanel.vue` và `AnnotationCanvas.vue` được render thuần văn bản (plain-text escaping), ngăn chặn hoàn toàn thực thi mã HTML/JavaScript độc hại. |
| **NFR-07** | Tính tái lập khoa học | Mọi bước chia tập, tiêm lỗi, lấy mẫu Audit 250 ảnh (`seed = 2026`) và mô phỏng Monte Carlo (`seed = 42`) đều tất định 100%, cho phép tái tạo chính xác bảng ghép 576.213 ứng viên từ mã nguồn. |
| **NFR-08** | Khả năng chịu lỗi từng phần | Endpoint `GET /api/v1/agent/evaluation/overview` cô lập từng phần (`overview`, `recall`, `error_types`, `economics`, `audit`, `pilot`): nếu một phần thiếu dữ liệu hoặc lỗi, các phần còn lại vẫn hiển thị bình thường và cho phép thử lại riêng lẻ. |

---

## 4. Thiết kế Chi tiết Thuật toán & Pipeline Học máy

### 4.1. Chiến lược Chia tập 5 Phân vùng & Detector `YOLOv8s_da`
Bộ dữ liệu 50.000 ảnh BDD100K (990.759 GT boxes trên 10 lớp: `person`, `rider`, `bicycle`, `motorcycle`, `car`, `bus`, `truck`, `train`, `traffic light`, `traffic sign`) được nhóm theo `session_id` (27.639 phiên video độc lập) trước khi phân tầng vào 5 tập:
- `clean_train`: 22.557 ảnh (12.775 sessions) — chia tiếp thành 3 fold nội bộ theo `session_id` để huấn luyện 3 mô hình `YOLOv8s_da`.
- `yolo_test`: 5.001 ảnh (2.097 sessions, cấu trúc 80% cảnh khó / 20% cảnh dễ) — đánh giá độc lập chất lượng detector và độ phủ lớp hiếm.
- `meta_train`: 11.245 ảnh (6.386 sessions) — tiêm lỗi Bộ A, sinh 287.325 candidate boxes (4.706 dương tính).
- `val`: 4.542 ảnh (2.554 sessions) — tiêm lỗi Bộ V, sinh 115.917 candidate boxes (1.593 dương tính).
- `test`: 6.655 ảnh (3.827 sessions) — tiêm lỗi Bộ B, sinh 172.971 candidate boxes (3.040 ứng viên dương tính ứng với 4.035 sự kiện lỗi).

Để khắc phục mất cân bằng lớp nghiêm trọng trên giao thông đô thị, pipeline `YOLOv8s_da` áp dụng **Repeat Factor Sampling (RFS)** cho các lớp hiếm (`rider`, `bicycle`, `motorcycle`, `bus`, `train`) kết hợp ngân hàng mặt nạ **COCO Mask Bank** và **Fourier Domain Adaptation (FDA)** nhằm làm mượt phổ tần số ánh sáng khi ghép đối tượng. Suy luận ensemble vận hành ở `imgsz = 640`, `infer_conf = 0.25`, `infer_iou = 0.60`, `ensemble_iou_thresh = 0.50` (đạt Precision `64,21%`, Recall `68,28%`, F1 `66,18%` trên tập `test` gốc).

### 4.2. Thiết kế Thuật toán Ghép cặp Không gian Hai lượt (`src/matching/match.py`)
Cho tập nhãn hiện tại $L = \{b_1^L, \dots, b_m^L\}$ và tập dự đoán ensemble $P = \{b_1^P, \dots, b_n^P\}$ trên cùng một khung hình (bộ ngưỡng chuẩn `0,30 / 0,50 / 0,75` đã kiểm định trên tập `val`):
1. **Lượt 1 (Ghép mạnh bất kể lớp — Bắt lỗi `CLASS`):** Sắp xếp mọi cặp $(b_i^L, b_j^P)$ có $\text{IoU} \ge 0{,}50$ theo thứ tự IoU giảm dần (phân xử hòa tất định theo chỉ số box) và ghép 1-1 tham lam.
   - Nếu khác lớp: gán trạng thái **`CLASS`** (màu vàng).
   - Nếu cùng lớp: nếu $\text{IoU} < 0{,}75$ gán **`LOOSE`** (màu tím), ngược lại gán **`OK`** (màu xanh lá).
2. **Lượt 2 (Ghép yếu cùng lớp — Giữ lỗi `LOOSE` lệch nhiều):** Với các box chưa được ghép sau Lượt 1, ghép 1-1 các cặp **cùng lớp** có $0{,}30 \le \text{IoU} < 0{,}50$ và gán trạng thái **`LOOSE`**.
3. **Xử lý phần dư:**
   - Mọi dự đoán $b_j^P$ không có nhãn đối ứng được gán **`MISSING`** (màu đỏ).
   - Mọi nhãn $b_i^L$ không có dự đoán đối ứng được gán **`EXTRA`** (màu cam/xám).

### 4.3. Thiết kế Đặc trưng & Tổng hợp Điểm Xếp hạng (`src/ranking/`)
- **Không gian đặc trưng (`box_features.sqlite` — 140 đặc trưng LightGBM V7.4):** Tổ hợp **Nhóm A** (IoU, chênh lệch xác suất lớp, trạng thái bất đồng, độ tự tin trung bình, phương sai tọa độ và số fold đồng thuận trong ensemble), **Nhóm D** (diện tích chuẩn hóa, tỷ lệ khung hình `aspect_ratio`, vị trí tâm và đáy khung hình, chỉ số độ gần `near`) và **Nhóm C** (mật độ vật thể trong khung hình, phân phối lớp lân cận, thuộc tính `weather`, `scene`, `timeofday`).
- **Tổng hợp điểm từ mức Box lên mức Ảnh:** Gọi $\hat{p}_i \in [0, 1]$ là xác suất lỗi đã hiệu chuẩn trên tập `val` của ứng viên thứ $i$ trong ảnh:
  - **Chế độ Chuẩn (`STANDARD` / Risk Mode):** Sử dụng tổng hợp **Tail Risk** tập trung vào nhóm ứng viên có xác suất rủi ro cao nhất trong ảnh (hỗ trợ đối chứng trực tiếp với toán tử `Max` $\max_i \hat{p}_i$ và `Noisy-OR` $1 - \prod_i (1 - \hat{p}_i)$).
  - **Chế độ An toàn (`SAFETY` / Safety Mode):** Nhân trọng số tác động an toàn theo lớp và độ gần hình học trước khi tổng hợp:
    $$w_{\text{impact}, i} = w_{\text{class}}(c_i) \cdot \left(0{,}5 + 0{,}5 \cdot \text{near}_i\right), \qquad S_{\text{safety}} = \sum_{i} \hat{p}_i \cdot w_{\text{impact}, i}$$
    trong đó $w_{\text{class}} = 3{,}0$ cho `person`, `rider`; $2{,}0$ cho `bicycle`, `motorcycle`; $1{,}5$ cho `car`, `bus`, `truck`; và $1{,}0$ cho các lớp biển báo/đèn tín hiệu.

### 4.4. Mô hình Kinh tế học Giải tích
Với quy mô $N$ ảnh, tỷ lệ lỗi thực tế $p$, thời gian kiểm tra một ảnh sạch $t_c$ (mặc định $10\text{s}$) và thời gian xử lý một ảnh lỗi $t_e$ (mặc định $30\text{s}$), khi duyệt tỷ lệ ngân sách $k \in (0, 1]$:

$$T_{\text{full}} = N \left[(1 - p) t_c + p t_e\right], \qquad \pi_k = \min\!\left(1,\ \frac{\text{Recall}@k \cdot p}{k}\right), \qquad T_{\text{prior}}(k) = k N \left[(1 - \pi_k) t_c + \pi_k t_e\right]$$

Tỷ lệ thời gian tiết kiệm đạt $\left(1 - T_{\text{prior}}(k) / T_{\text{full}}\right)$ và luôn được công bố song hành cùng tỷ lệ lỗi còn sót $\left(1 - \text{Recall}@k\right)$.

---

## 5. Thiết kế Cơ sở Dữ liệu Quan hệ (MySQL 8.0 & ER Diagram)

Hệ thống Backend sử dụng cơ sở dữ liệu quan hệ **MySQL 8.0** (`reviewer_db`, chuẩn thời gian UTC, chiến lược đặt tên JSON `snake_case`) gồm **10 bảng** chia làm hai miền: **6 bảng Nghiệp vụ Kiểm duyệt** và **4 bảng Kiểm vết & Giao dịch Trợ lý Luna**.

### 5.1. Sơ đồ Thực thể – Liên kết (ER Diagram)

```mermaid
erDiagram
    USERS ||--o{ REVIEW_TASKS : "duoc_giao_hoac_tao"
    USERS ||--o{ REVIEW_SESSIONS : "thuc_hien"
    USERS ||--o{ AGENT_AUDIT : "truy_van"
    USERS ||--o{ AGENT_PROPOSALS : "so_huu"
    USERS ||--o{ AGENT_PLANS : "lap_ke_hoach"
    USERS ||--o{ AGENT_FEEDBACK : "danh_gia"

    REVIEW_TASKS ||--|{ REVIEW_TASK_IMAGES : "chua_danh_sach_anh"
    REVIEW_TASKS ||--o{ REVIEW_SESSIONS : "khoi_tao_phien"

    REVIEW_SESSIONS ||--o{ REVIEW_RESULTS : "luu_ket_qua"
    REVIEW_SESSIONS ||--o{ REVIEW_LOGS : "ghi_nhat_ky"
    REVIEW_SESSIONS ||--o{ AGENT_PROPOSALS : "sinh_de_xuat"
    REVIEW_SESSIONS ||--o{ AGENT_PLANS : "ap_dung_ke_hoach"

    USERS {
        BIGINT id PK
        VARCHAR username UK
        VARCHAR password_hash
        VARCHAR role
    }

    REVIEW_TASKS {
        BIGINT id PK
        VARCHAR name
        BIGINT assigned_to FK
        BIGINT created_by FK
        VARCHAR queue_version
        VARCHAR dataset_version
        INT start_index
        INT end_index
        LONGTEXT traceability
        INSTANT created_at
    }

    REVIEW_TASK_IMAGES {
        BIGINT id PK
        BIGINT task_id FK
        VARCHAR queue_version
        VARCHAR image_id
        INT assigned_order
    }

    REVIEW_SESSIONS {
        BIGINT id PK
        BIGINT user_id FK
        BIGINT task_id FK
        BIGINT active_task_id UK
        BIGINT active_plan_id
        VARCHAR reviewer_code
        VARCHAR dataset_version
        VARCHAR queue_version
        VARCHAR mode
        VARCHAR status
        INT budget_percent
        BOOLEAN blind
        LONGTEXT agent_plan
        LONGTEXT traceability
        INSTANT created_at
        INSTANT completed_at
    }

    REVIEW_RESULTS {
        BIGINT id PK
        BIGINT session_id FK
        BIGINT final_task_id
        VARCHAR image_id
        VARCHAR review_mode
        VARCHAR review_status
        INT image_rank
        BIGINT duration_ms
        LONGTEXT original_labels
        LONGTEXT corrected_labels
        LONGTEXT confirmed_errors
        INSTANT reviewed_at
    }

    REVIEW_LOGS {
        BIGINT id PK
        BIGINT session_id FK
        VARCHAR image_id
        VARCHAR action
        BIGINT duration_ms
        LONGTEXT event_data
        INSTANT created_at
    }

    AGENT_AUDIT {
        BIGINT id PK
        VARCHAR request_id
        BIGINT session_id
        BIGINT user_id FK
        VARCHAR mode
        VARCHAR status
        BIGINT latency_ms
        LONGTEXT message
        LONGTEXT response
        LONGTEXT traces
        INSTANT created_at
    }

    AGENT_PROPOSALS {
        BIGINT id PK
        BIGINT session_id FK
        BIGINT user_id FK
        VARCHAR image_id
        VARCHAR box_id
        VARCHAR action
        VARCHAR status
        VARCHAR queue_version
        VARCHAR base_hash
        VARCHAR snapshot_hash
        LONGTEXT proposed_labels
        LONGTEXT confirmed_errors
        LONGTEXT evidence
        INSTANT created_at
        INSTANT decided_at
    }

    AGENT_PLANS {
        BIGINT id PK
        BIGINT session_id FK
        BIGINT user_id FK
        VARCHAR queue_version
        VARCHAR status
        INT percent
        LONGTEXT image_ids
        LONGTEXT evidence
        INSTANT created_at
        INSTANT applied_at
    }

    AGENT_FEEDBACK {
        BIGINT id PK
        BIGINT session_id
        BIGINT user_id FK
        VARCHAR request_id
        BOOLEAN helpful
        VARCHAR comment
        INSTANT created_at
    }
```

### 5.2. Ràng buộc Toàn vẹn Cốt lõi trong CSDL
1. **Chống giao trùng ảnh giữa các Task (`review_task_images`):** Ràng buộc duy nhất kép `UNIQUE(queue_version, image_id)` và `UNIQUE(task_id, image_id)` đảm bảo mỗi ảnh trong cùng một phiên bản hàng đợi chỉ thuộc về một task duy nhất.
2. **Đơn nhất phiên đang mở trên mỗi Task (`review_sessions`):** Cột `active_task_id` mang ràng buộc `UNIQUE` (chỉ khác `NULL` khi `status = ACTIVE`, được giải phóng về `NULL` khi phiên chuyển sang `COMPLETED`), ngăn chặn hai phiên cùng sửa một task song song.
3. **Đơn nhất kết quả duyệt trên mỗi ảnh (`review_results`):** Ràng buộc `UNIQUE(session_id, image_id)` và `UNIQUE(final_task_id, image_id)` đảm bảo không sinh bản ghi trùng khi reviewer lưu nhiều lần hoặc chấp nhận nhiều thẻ đề xuất trên cùng một ảnh.
4. **Không gian tên Sentinel cho Đánh giá TV5 (`agent_audit`, `agent_feedback`):** Các lượt chat và phản hồi trên trang `/evaluation` sử dụng giá trị đặc biệt `session_id = 0` gắn với `user_id` của người gọi mà không cần tạo dòng giả trong `review_sessions`.

---

## 6. Thiết kế Máy trạng thái Nghiệp vụ (State Machines)

### 6.1. Vòng đời Thẻ Đề xuất Sửa nhãn (`AgentProposal`) và Kế hoạch Ngân sách (`AgentPlan`)

```mermaid
stateDiagram-v2
    direction LR

    state "Vòng đời AgentProposal" as PropFlow {
        [*] --> PENDING: "Callback suggest_correction hợp lệ (gắn snapshot SHA-256)"
        PENDING --> ACCEPTED: "POST /proposals/{id}/accept (SHA-256 khớp -> ghi ReviewResult)"
        PENDING --> REJECTED: "POST /proposals/{id}/reject (Không chạm ReviewResult)"
        PENDING --> CONFLICT_409: "Nhãn ảnh đã bị sửa ngoài luồng (proposal_stale)"
    }

    state "Vòng đời AgentPlan" as PlanFlow {
        [*] --> PLAN_PENDING: "POST /sessions/{id}/plan/preview"
        PLAN_PENDING --> APPLIED: "POST /plans/{id}/apply (Gắn active_plan_id & xếp lại queue)"
        PLAN_PENDING --> CANCELLED: "POST /plans/{id}/cancel"
        APPLIED --> SUPERSEDED: "Áp dụng một kế hoạch mới hơn trên cùng phiên"
        APPLIED --> CANCELLED: "POST /plans/{id}/cancel (Khôi phục thứ tự gốc của phiên)"
    }
```

---

## 7. Đặc tả Giao diện Lập trình (REST API, Loopback & MCP Contracts)

### 7.1. Danh mục Public REST API (`http://127.0.0.1:8080`)

| Nhóm | Phương thức & Đường dẫn | Quyền truy cập | Chức năng & Mã phản hồi chính |
| :--- | :--- | :---: | :--- |
| **Hệ thống** | `GET /health` | Công khai | Kiểm tra trạng thái sống của Spring Boot (`{"status":"UP"}`). |
| **Xác thực** | `POST /api/v1/auth/register` | Công khai | Đăng ký tài khoản mới (`201 Created`, trả JWT). |
| | `POST /api/v1/auth/login` | Công khai | Đăng nhập nhận Bearer JWT (`200 OK` / `401 Unauthorized`). |
| | `GET /api/v1/auth/me` | `USER`, `ADMIN` | Trả thông tin định danh `{id, username, role}`. |
| **Quản trị Task** | `GET /api/v1/tasks` | `USER`, `ADMIN` | Liệt kê danh sách task (lọc theo người được giao với `USER`, toàn bộ với `ADMIN`). |
| | `POST /api/v1/admin/tasks` | `ADMIN` | Tạo review task mới theo khoảng chỉ số ảnh (`201 Created`). |
| | `DELETE /api/v1/admin/tasks/{id}?confirm_name=...` | `ADMIN` | Xóa an toàn review task cùng dữ liệu liên quan (`204 No Content` / `400` / `409`). |
| | `GET /api/v1/admin/users` | `ADMIN` | Danh sách tài khoản reviewer phục vụ giao việc. |
| **Phiên Kiểm duyệt** | `GET /api/v1/dataset` | `USER`, `ADMIN` | Thông tin phiên bản `data/queue.json`, `schema_version`, `total_images`. |
| | `POST /api/v1/review-sessions` | `USER` | Khởi tạo hoặc tiếp tục phiên kiểm duyệt trên task (`201 Created`). |
| | `GET /api/v1/review-sessions` | `USER` | Danh sách lịch sử các phiên kiểm duyệt có phân trang. |
| | `GET /api/v1/review-sessions/{id}` | `USER` | Chi tiết cấu hình và trạng thái phiên kiểm duyệt. |
| | `PATCH /api/v1/review-sessions/{id}/settings` | `USER` | Đổi chế độ xếp hạng (`sequential`, `standard`, `safety`) hoặc `budget_percent`. |
| | `PATCH /api/v1/review-sessions/{id}/complete` | `USER` | Đóng phiên kiểm duyệt (`COMPLETED`) và giải phóng `active_task_id`. |
| | `GET /api/v1/review-sessions/{id}/queue` | `USER` | Lấy danh sách ảnh đã sắp xếp trong phạm vi phiên (có hỗ trợ `active_plan_id`). |
| | `GET /api/v1/review-sessions/{id}/images/{image}` | `USER` | Lấy metadata, điểm rủi ro và danh sách boxes của ảnh (ẩn gợi ý nếu `blind = true`). |
| | `GET /api/v1/review-sessions/{id}/images/{image}/file` | `USER` | Tải tệp nhị phân JPG của khung hình từ `data/images/`. |
| | `POST /api/v1/review-sessions/{id}/results` | `USER` | Lưu quyết định duyệt (`confirmed`, `edited`, `skipped`), nhãn mới và `duration_ms`. |
| | `DELETE /api/v1/review-sessions/{id}/results/{image}` | `USER` | Hoàn tác kết quả duyệt của một ảnh (`204 No Content`). |
| | `GET /api/v1/review-sessions/{id}/budget` & `/progress` | `USER` | Thống kê ngân sách, ước lượng lỗi và tiến độ thực thi phiên. |
| | `POST` / `GET /api/v1/review-sessions/{id}/logs` | `USER` | Ghi nhận và truy vấn log sự kiện thao tác từng khung hình. |
| | `GET /api/v1/review-sessions/{id}/export/logs` | `USER` | Xuất tệp `text/csv` toàn bộ nhật ký bấm giờ của phiên phục vụ Pilot. |
| **Trợ lý Luna (Phiên)** | `GET /api/v1/agent/health` | `USER`, `ADMIN` | Kiểm tra sẵn sàng thực tế của Adapter `:8765` và Hermes `:8642` (không lộ khóa). |
| | `POST /api/v1/agent/chat` | `USER` *(non-blind)* | Chat có ngữ cảnh ảnh/box & tối đa 6 lượt lịch sử (`200`, `403`, `409`, `429`, `503`). |
| | `GET /api/v1/agent/sessions/{sessionId}/proposals` | `USER` *(non-blind)* | Lấy tối đa 20 thẻ đề xuất sửa nhãn của phiên. |
| | `POST /api/v1/agent/proposals/{id}/accept` & `/reject` | `USER` *(non-blind)* | Chấp nhận (kiểm tra SHA-256, ghi DB, hỗ trợ `duration_ms`) hoặc từ chối đề xuất. |
| | `POST /api/v1/agent/sessions/{sessionId}/plan/preview` | `USER` *(non-blind)* | Xem trước kế hoạch chọn ảnh theo ngân sách `%` / phút / số lượng. |
| | `POST /api/v1/agent/plans/{id}/apply` & `/cancel` | `USER` *(non-blind)* | Áp dụng kế hoạch vào hàng đợi phiên hoặc hủy kế hoạch đang hoạt động. |
| | `POST /api/v1/agent/feedback` | `USER`, `ADMIN` | Gửi đánh giá hữu ích (`helpful`, `comment`) cho lượt trả lời (`session_id = 0` cho `/evaluation`). |
| **Đánh giá TV5** | `GET /api/v1/agent/evaluation/overview` | `USER`, `ADMIN` | Tổng hợp tất định 6 khối dữ liệu thực nghiệm TV5 qua Adapter. |
| | `POST /api/v1/agent/evaluation/chat` | `USER`, `ADMIN` | Hỏi đáp với Luna trên 5 công cụ đánh giá TV5 (phạm vi sentinel `session_id = 0`). |
| | `GET /api/v1/agent/evaluation/report` | `USER`, `ADMIN` | Sinh nội dung báo cáo Markdown tiếng Việt 8 mục (`bao-cao-tv5-nhap.md`). |

### 7.2. Loopback Internal API & Python Adapter Contract
- **Java Internal Callback (`127.0.0.1:8080/internal/agent/*`):** Yêu cầu đồng thời header `X-Agent-Service-Key` (so khớp hằng thời gian, trả `403` nếu sai) và `X-Agent-Context-Token` (trả `401` nếu hết hạn/không hợp lệ):
  - `GET /internal/agent/snapshot`: Trả phạm vi `allowed_image_ids`, nhãn hiện tại, danh sách ảnh đã duyệt, `positive_durations_ms` và `snapshot_hash` (hoặc `{"scope": "evaluation"}` cho trang `/evaluation`).
  - `POST /internal/agent/trace`: Ghi vết thực thi công cụ thật vào `AgentTraceStore` và đăng ký kết quả / đề xuất đã xác thực vào `AgentCallbackStore`.
- **Python Loopback HTTP Adapter (`127.0.0.1:8765`):** Xác thực bằng `X-Adapter-Key`; cung cấp `GET /health` và `POST /execute` để chạy tất định 10 công cụ nghiệp vụ mà không phụ thuộc LLM ngoài.

---

## 8. Thiết kế Giao diện Người dùng & Trải nghiệm Kiểm duyệt (Frontend)

### 8.1. Kiến trúc Trang và Điều hướng (`frontend/src/`)
Ứng dụng SPA xây dựng trên **Vue 3 Composition API + Vue Router 4 + Pinia 3**:
- `/` (`Landing.vue`): Trang giới thiệu giải pháp và dẫn nhập nhanh.
- `/login`, `/register` (`Auth.vue`): Biểu mẫu xác thực người dùng.
- `/dashboard` (`Dashboard.vue`): Danh sách task được giao (hiển thị huy hiệu `Blind` rõ ràng cho các task đối chứng Pilot) và quản lý phiên đang mở.
- `/review/:id` (`Workspace.vue`): Không gian làm việc trung tâm tích hợp `AnnotationCanvas.vue` (Konva 2D) và ngăn kéo trợ lý `AgentPanel.vue` / linh vật SVG `LunaBot.vue`.
- `/summary/:id` (`Summary.vue`): Thống kê kết thúc phiên và nút xuất CSV log bấm giờ.
- `/history` (`History.vue`): Tra cứu lịch sử các phiên kiểm duyệt đã thực hiện.
- `/evaluation` (`Evaluation.vue`): Bảng điều khiển phân tích khoa học TV5 với biểu đồ ECharts tương tác, bảng đối chiếu hai cột, bảng kinh tế học, tiến độ Audit/Pilot, khung hỏi đáp Luna ở chế độ `evaluation` và nút tải báo cáo tiếng Việt.
- `/admin` (`Admin.vue`): Giao diện dành riêng cho `ADMIN` để tạo, phân công và xóa review task.

### 8.2. Quy ước Trực quan 5 Mã Trạng thái & Phím tắt Tốc độ Cao

| Mã trạng thái | Màu hiển thị Overlay | Ý nghĩa kỹ thuật | Hành động đề xuất của Luna | Phím tắt / Thao tác trên Workspace |
| :---: | :---: | :--- | :---: | :--- |
| **`MISSING`** | Đỏ | Ensemble phát hiện vật thể nhưng nhãn hiện tại bỏ sót | `ADD_BOX` | Vẽ thêm box / Xác nhận thẻ đề xuất Luna |
| **`EXTRA`** | Cam / Xám | Có bounding box nhãn nhưng không có vật thể tương ứng | `REMOVE_BOX` | Phím `D` / `Delete` xóa box đang chọn |
| **`CLASS`** | Vàng | Khớp vị trí IoU cao nhưng bất đồng danh mục lớp | `CHANGE_CLASS` | Phím `E` đổi nhãn lớp đối tượng |
| **`LOOSE`** | Tím | Đúng lớp đối tượng nhưng khung bao lệch / quá rộng / quá hẹp | `EDIT_BOX` | Kéo neo Konva tinh chỉnh khung bao |
| **`OK`** | Xanh lá | Nhãn hiện tại và dự đoán đồng thuận | `NONE` | Phím `A` xác nhận ảnh đạt, `Space` chuyển ảnh, `Ctrl+S` lưu nháp |

> **Cơ chế An toàn Tương tác Bất đồng bộ trên Giao diện:** Khi reviewer mở hộp thoại xác nhận đề xuất hoặc đang chờ phản hồi phê duyệt/áp dụng kế hoạch (`in-flight lock`), `Workspace.vue` tự động khóa thao tác sửa canvas, hủy phê duyệt nếu phát hiện bản nháp chưa lưu (`dirty draft`), giữ nguyên ngữ cảnh khung hình gốc của câu hỏi ngay cả khi người dùng đã chuyển sang ảnh khác, và cô lập hoàn toàn phím tắt kiểm duyệt khi con trỏ đang nằm trong khung chat của Luna.
