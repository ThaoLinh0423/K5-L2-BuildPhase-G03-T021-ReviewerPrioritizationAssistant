# LabelTriage — Reviewer Prioritization Assistant

**Hàng đợi kiểm duyệt thông minh cho nhãn xe tự hành — BDD100K (50.000 ảnh · Mã dự án `G03-T021`)**

**LabelTriage** giúp đội ngũ QA/Reviewer tập trung vào các khung hình có xác suất chứa lỗi nhãn cao hoặc tiềm ẩn rủi ro an toàn giao thông nghiêm trọng, thay vì duyệt tuần tự hàng chục nghìn ảnh sạch theo thứ tự tệp. Hệ thống kết hợp Ensemble **YOLOv8s_da** (3-fold OOF + COCO Domain Adaptation), ghép cặp không gian IoU hai lượt, Meta-Ranker **LightGBM V7.4 Tail Risk**, nền tảng Web kiểm duyệt **Java 21 Spring Boot + Vue 3 + Konva + MySQL** phản hồi dưới **200 ms** và **Trợ lý chất lượng Luna (T021 Quality Agent)** hoạt động theo kiến trúc **Zero-Direct-Write**.

> **Thông điệp cốt lõi:** Một phần ba thời gian, bắt hai phần ba số lỗi, và các lỗi nguy hiểm được xem trước.  
> **Ba cam kết sản phẩm:** *Đúng thứ tự* (xếp hạng đa tín hiệu) · *Đúng chỗ* (overlay 5 màu + mã lý do) · *Đúng mức* (thanh ngân sách + ước lượng minh bạch lỗi còn sót).

Repository: [ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant.git)

---

## Hệ thống Tài liệu Dự án (Documentation Hub)

| Hạng mục Tài liệu | Đường dẫn | Nội dung trọng tâm |
| :--- | :--- | :--- |
| **Sơ đồ Kiến trúc Hệ thống** | [`docs/so-do-kien-truc.md`](docs/so-do-kien-truc.md) | Bộ 6 sơ đồ Mermaid: C4 Context, Kiến trúc 4 tầng, Dòng chảy dữ liệu 50k Zero-Leakage, Tuần tự bảo mật Zero-Direct-Write của Luna, Component & Deployment |
| **Tài liệu Đặc tả & Thiết kế (SRS & SDD)** | [`docs/dac-ta-va-thiet-ke-he-thong.md`](docs/dac-ta-va-thiet-ke-he-thong.md) | 18 yêu cầu chức năng, 8 yêu cầu phi chức năng, thiết kế thuật toán 4 tầng, sơ đồ ER 10 bảng MySQL, máy trạng thái & danh mục REST/Loopback/MCP API |
| **Tài liệu Kiểm thử & Đảm bảo Chất lượng** | [`docs/tai-lieu-kiem-thu.md`](docs/tai-lieu-kiem-thu.md) | Chiến lược kiểm thử 5 tầng, thống kê **315 kịch bản tự động**, đặc tả Test Cases, Ma trận truy vết RTM, nghiệm thu hai cột & Defect Log |
| **Nhật ký Làm việc Theo Tuần** | [`docs/nhat-ky-tuan.md`](docs/nhat-ky-tuan.md) | Nhật ký phát triển của 5 thành viên (TV1–TV5), tiến độ Khởi động – Tuần 1 – Tuần 2, bảng đối soát 19 Pull Requests & bài học kinh nghiệm |
| **Phác thảo Đề tài & Phân công Nhóm** | [`docs/ban-phac-thao-de-tai-ket-hop-v2.md`](docs/ban-phac-thao-de-tai-ket-hop-v2.md) | Đề cương kỹ thuật v2, [`phan-cong-cong-viec-nhom-5.md`](docs/phan-cong-cong-viec-nhom-5.md) (RACI) và [`ban-giao-ghep.md`](docs/ban-giao-ghep.md) (Bàn giao dữ liệu 50k) |
| **Báo cáo Đánh giá Thực nghiệm TV5** | [`results/report/bao-cao-danh-gia-tv5.md`](results/report/bao-cao-danh-gia-tv5.md) | Kết quả kiểm chứng H1, H2, H3, 4 đường cong đối chứng, phân tích kinh tế & [`slide-outline-va-kich-ban-demo-3-phut.md`](results/report/slide-outline-va-kich-ban-demo-3-phut.md) |
| **Tài liệu Chuyên sâu Trợ lý Luna** | [`docs/agent/ARCHITECTURE.md`](docs/agent/ARCHITECTURE.md) | Ranh giới tin cậy, [`API_CONTRACT.md`](docs/agent/API_CONTRACT.md), [`MCP_TOOLS.md`](docs/agent/MCP_TOOLS.md), [`EVALUATION.md`](docs/agent/EVALUATION.md) và [`SETUP.md`](docs/agent/SETUP.md) |

---

## Mục lục

- [Bối cảnh](#bối-cảnh)
- [Mục tiêu](#mục-tiêu)
- [Giải pháp](#giải-pháp)
- [Dữ liệu và chiến lược phân chia](#dữ-liệu-và-chiến-lược-phân-chia)
- [Phân loại lỗi](#phân-loại-lỗi)
- [Kiến trúc hệ thống](#kiến-trúc-hệ-thống)
- [Trợ lý chất lượng Luna (T021 Quality Agent)](#trợ-lý-chất-lượng-luna-t021-quality-agent)
- [Đánh giá và kết quả thực nghiệm](#đánh-giá-và-kết-quả-thực-nghiệm)
- [Giao diện Web và không gian đánh giá](#giao-diện-web-và-không-gian-đánh-giá)
- [Kiểm thử và đảm bảo chất lượng](#kiểm-thử-và-đảm-bảo-chất-lượng)
- [Kế hoạch triển khai và nhật ký tuần](#kế-hoạch-triển-khai-và-nhật-ký-tuần)
- [Phân công nhóm](#phân-công-nhóm)
- [Hợp đồng dữ liệu](#hợp-đồng-dữ-liệu)
- [Cấu trúc repository](#cấu-trúc-repository)
- [Hướng dẫn cài đặt và chạy nhanh](#hướng-dẫn-cài-đặt-và-chạy-nhanh)
- [Tiêu chí nghiệm thu](#tiêu-chí-nghiệm-thu)
- [Thiết lập Git và GitHub](#thiết-lập-git-và-github)

---

## Bối cảnh

Trong các dự án gán nhãn quy mô lớn như BDD100K (50.000 ảnh, 990.759 bounding box), phần lớn ảnh không chứa lỗi cần sửa. Nếu tỷ lệ lỗi thực tế quanh mức 15%–18%, duyệt tuần tự 100 ảnh khiến reviewer dành hơn 80% số lượt mở ảnh cho các khung hình đã sạch.

Dự án không đặt mục tiêu thay thế hoàn toàn con người bằng bộ sửa nhãn tự động thiếu kiểm soát. Chúng tôi xây dựng **hàng đợi kiểm duyệt thông minh** dưới dạng bài toán xếp hạng có giải thích (*Explainable Budgeted Ranking*), đặt trong ràng buộc thực tế là ngân sách giờ công của reviewer và sự giám sát cuối cùng của con người.

### Trước khi triển khai

- Reviewer mở ảnh tuần tự theo thứ tự tệp.
- Thời gian mở và kiểm tra một ảnh sạch khoảng 10 giây; xử lý một ảnh có lỗi khoảng 30 giây.
- Không có cơ chế chỉ ra ảnh nào nên xem trước, vùng nào nghi vấn hoặc khi nào nên dừng theo ngân sách giờ công.

### Sau khi triển khai

- Hàng đợi được xếp sẵn theo điểm rủi ro (`STANDARD` / `risk_score`) hoặc điểm ưu tiên an toàn (`SAFETY` / `safety_score`).
- Overlay 5 màu chỉ rõ vị trí bounding box nghi vấn kèm tự động phóng to (*auto-zoom*).
- Mã lý do giải thích trực tiếp loại bất đồng: `MISSING`, `EXTRA`, `CLASS`, `LOOSE` (hoặc `OK`).
- Thanh ngân sách và trang `/evaluation` ước tính tức thời số lỗi bắt được, tỷ lệ lỗi còn sót và thời gian tiết kiệm.
- Trợ lý chất lượng **Luna** giải thích điểm rủi ro, lọc ảnh nghi vấn trong phạm vi phiên, lập kế hoạch duyệt theo ngân sách phút/% và đề xuất thẻ sửa nhãn chờ reviewer xác nhận hai bước.

---

## Mục tiêu

### Bài toán

Sắp xếp ảnh theo khả năng chứa lỗi nhãn trong giới hạn thời gian duyệt, đồng thời hiển thị vị trí, loại lỗi và công cụ hỗ trợ để reviewer thao tác nhanh, chính xác và an toàn.

### Ba giả thuyết nghiên cứu

| Giả thuyết | Nội dung |
| --- | --- |
| **H1** | Kết hợp đa tín hiệu đạt `Recall@20%` cao hơn chọn ngẫu nhiên và xếp hạng bằng một tín hiệu đơn lẻ |
| **H2** | Overlay màu, mã lý do và hệ thống phím tắt giúp giảm thời gian review trung bình trên mỗi ảnh |
| **H3** | Trọng số an toàn (`Impact Weight`) giúp các lỗi nghiêm trọng như người đi bộ hoặc người lái xe hai bánh ở gần xuất hiện sớm hơn |

### KPI mục tiêu

| Chỉ số | Mục tiêu |
| --- | --- |
| `Recall@20%` trên lỗi tiêm (giới hạn trên) | 60%–75% |
| `Recall@20%` trên lỗi thật qua audit (mức ảnh) | Gấp ít nhất 2 lần ngẫu nhiên (`Lift >= 2,0×`), tối thiểu 40% |
| Thời gian tiết kiệm (mô hình giải tích) | Khoảng 67%–71% (tại ngân sách duyệt 20%, $p = 15\%$, luôn đi kèm cột lỗi còn sót) |
| Pilot người thật | Báo cáo trung vị, IQR và khoảng quan sát theo thiết kế chéo 3 reviewer |

> **Nguyên tắc minh bạch khoa học:** Duyệt 20%–30% ảnh không tương đương duyệt 100%. Tỷ lệ lỗi còn sót luôn được báo cáo song hành cùng thời gian tiết kiệm, và số liệu **lỗi tiêm (giới hạn trên)** luôn tách riêng tuyệt đối khỏi **lỗi thật (audit trên nhãn gốc BDD100K)**.

---

## Giải pháp

Hệ thống vận hành theo kiến trúc **4 tầng khép kín** (chi tiết tại [`docs/dac-ta-va-thiet-ke-he-thong.md`](docs/dac-ta-va-thiet-ke-he-thong.md)):

1. **Tầng 1 — Dữ liệu 50k Zero-Leakage & Ensemble Detector:** Ensemble 3 mô hình `YOLOv8s_da` (huấn luyện 3-fold xoay vòng với Repeat Factor Sampling + COCO Mask Bank + Fourier Domain Adaptation cho lớp hiếm) dự đoán box, lớp, độ tự tin và độ đồng thuận giữa các fold.
2. **Tầng 2 — Ghép cặp Không gian IoU Hai lượt:** Ghép cặp 1-1 giữa nhãn hiện tại và dự đoán ensemble (`IoU >= 0,50` bất kể lớp để bắt `CLASS`, `0,30 <= IoU < 0,50` cùng lớp để giữ `LOOSE`, ngưỡng chặt `0,75`) sinh **576.213 candidate boxes** cùng dữ liệu overlay 5 màu.
3. **Tầng 3 — Meta-Ranker LightGBM & Tổng hợp Hai Chế độ:** Mô hình **LightGBM V7.4 Tail Risk** (140 đặc trưng) dự đoán xác suất lỗi từng candidate box đã hiệu chuẩn trên tập `val`, sau đó tổng hợp lên mức ảnh theo hai chế độ:
   - **Chế độ chuẩn (`STANDARD` / Risk):** tổng hợp theo **Tail Risk** trên nhóm box có xác suất lỗi cao nhất trong ảnh (hỗ trợ đối chứng với `Noisy-OR` và `Max`).
   - **Chế độ an toàn (`SAFETY` / Impact Weight):** tổng hợp $\sum \hat{p}_i \cdot w_{\text{impact}, i}$, với $w_{\text{impact}} = w_{\text{class}} \cdot (0{,}5 + 0{,}5 \cdot \text{near})$, ưu tiên nhóm đối tượng dễ tổn thương (`person`, `rider` có $w_{\text{class}} = 3{,}0$) và vật thể ở gần camera.
4. **Tầng 4 — Ứng dụng Web Kiểm duyệt & Trợ lý Luna:** Giao diện Web nạp sẵn hàng đợi pre-computed (`data/queue.json`, 6.655 ảnh Test) chuyển khung hình dưới **200 ms**, tích hợp trợ lý chất lượng **Luna** trong ranh giới phân quyền và kiểm tra SHA-256 của Java Spring Boot.

---

## Dữ liệu và chiến lược phân chia

Từ mốc khởi tạo Tuần 1 trên 10.001 ảnh (`YOLOv8n`, `K = 3`), hệ thống trên nhánh `main` đã mở rộng lên **50.000 ảnh BDD100K** (990.759 GT boxes) chuẩn hóa 10 lớp giao thông (`person`, `rider`, `bicycle`, `motorcycle`, `car`, `bus`, `truck`, `train`, `traffic light`, `traffic sign`), chia thành **5 phân vùng hoàn toàn độc lập theo `session_id`** (27.639 sessions, **`0` trùng lặp session giữa các tập**):

| Phân vùng | Số session | Số ảnh | Tỷ lệ | Mục đích |
| --- | ---: | ---: | ---: | --- |
| **`clean_train`** | 12.775 | 22.557 | 45,1% | Huấn luyện 3-fold `YOLOv8s_da` (`K = 3`); xuất dự đoán out-of-fold (OOF) |
| **`yolo_test`** | 2.097 | 5.001 | 10,0% | Đánh giá độc lập chất lượng detector và độ phủ các lớp hiếm (80% cảnh khó / 20% dễ) |
| **`meta_train`** | 6.386 | 11.245 | 22,5% | Tiêm lỗi **Bộ A** (287.325 ứng viên, 4.706 dương tính); huấn luyện LightGBM Meta-Ranker |
| **`val`** | 2.554 | 4.542 | 9,1% | Tiêm lỗi **Bộ V** (115.917 ứng viên, 1.593 dương tính); kiểm chuẩn ngưỡng IoU & hiệu chỉnh xác suất |
| **`test`** | 3.827 | 6.655 | 13,3% | Tiêm lỗi **Bộ B** (172.971 ứng viên, 4.035 sự kiện lỗi) & trích mẫu phân tầng **250 ảnh** audit lỗi thật trên nhãn gốc |

---

## Phân loại lỗi

| Mã lỗi | Ý nghĩa | Màu overlay | Hành động đề xuất tương ứng |
| --- | --- | --- | --- |
| `MISSING` | Có vật thể trong ảnh nhưng nhãn hiện tại bỏ sót | Đỏ | `ADD_BOX` |
| `EXTRA` | Có bounding box nhãn nhưng không có vật thể tương ứng | Cam / Xám | `REMOVE_BOX` |
| `CLASS` | Khớp vị trí vật thể nhưng gán sai tên lớp | Vàng | `CHANGE_CLASS` |
| `LOOSE` | Đúng lớp nhưng khung hình học lệch / quá rộng / quá hẹp | Tím | `EDIT_BOX` |
| `OK` | Nhãn và dự đoán đồng thuận, không nghi ngờ lỗi | Xanh lá | `NONE` |

Ba bộ tiêm lỗi độc lập (4 loại × 6 biến thể con, tái lập 100% theo seed) được sử dụng cho pipeline huấn luyện và đánh giá:
- **Bộ A (`meta_train`):** xây dựng nhãn mục tiêu huấn luyện Meta-Ranker.
- **Bộ V (`val`):** kiểm định ngưỡng ghép cặp IoU, thống kê Laplace và hiệu chỉnh xác suất (*calibration*).
- **Bộ B (`test`):** phân phối và tham số độc lập để kiểm định khách quan giới hạn trên của mô hình xếp hạng.

Thẩm định thực tế dựa trên **mẫu phân tầng 250 ảnh** trích từ 6.655 ảnh `test` (`seed = 2026`), rà soát độc lập trên **nhãn gốc BDD100K** (`gt_annotations_50k.json`), đối chiếu hai phiếu độc lập TV5 và TV1, chốt bảng đồng thuận và tính hệ số **Cohen's Kappa**.

---

## Kiến trúc hệ thống

Bộ 6 sơ đồ kiến trúc đầy đủ (C4 Context, Container 4 Tầng, Data Lineage 50k, Sequence Bảo mật Zero-Direct-Write, Component & Deployment) được trình bày chi tiết tại [`docs/so-do-kien-truc.md`](docs/so-do-kien-truc.md).

```mermaid
flowchart TD
    subgraph Offline["TẦNG 1-3: OFFLINE ML & RANKING PIPELINE (Python)"]
        D1["BDD100K 50.000 ảnh (5 tập độc lập theo session_id) + Nhãn hiện tại"]
        D2["Ensemble 3-Fold YOLOv8s_da (COCO RFS + FDA)"]
        D3["Ghép cặp IoU 2 lượt (0.30/0.50/0.75) -> 172.971 Candidate Boxes (Test) + Overlays 5 màu"]
        D4["LightGBM V7.4 Meta-Ranker (140 đặc trưng) + Hiệu chuẩn Val"]
        D5["Tổng hợp Mức ảnh: Tail Risk (test_risk.json) & Impact Weight (test_safety.json)"]
        D6["scripts/import_ai.py -> data/queue.json (Schema 2.1-real, 6.655 ảnh Test)"]
        D1 --> D2 --> D3 --> D4 --> D5 --> D6
    end

    subgraph Online["TẦNG 4: WEB APP KIỂM DUYỆT & TRỢ LÝ CHẤT LƯỢNG LUNA"]
        FE["Vue 3.5 + Vite 6 + Pinia + Konva Canvas + ECharts (:5173)"]
        BE["Java 21 / Spring Boot 3.5.16 + JWT HS256 (:8080 - Cổng phân quyền & ghi DB duy nhất)"]
        DB[("MySQL 8.0 (10 bảng nghiệp vụ & kiểm vết)")]
        HM["Hermes v1.0.2 (:8642, Plugin t021_quality - Đúng 10 công cụ, 0 built-ins)"]
        PY["agent.mcp_server (stdio MCP) & Python Loopback Adapter (:8765)"]

        FE <-->|"REST Bearer JWT"| BE
        BE <-->|"JPA / JDBC"| DB
        BE <-->|"Loopback HTTP / context_token ngắn hạn"| HM
        HM <-->|"MCP stdio"| PY
        BE <-->|"Fallback & Overview (X-Adapter-Key)"| PY
        PY -->|"Snapshot & Trace nội bộ (X-Agent-Service-Key)"| BE
    end

    D6 -->|"Nạp sẵn vào RAM (< 200 ms)"| BE
    D6 -->|"Chỉ đọc (Read-only)"| PY
```

### Nhóm đặc trưng xếp hạng

| Nhóm | Nội dung | Trạng thái trên `main` |
| --- | --- | --- |
| **A** | IoU, bất đồng lớp nhãn/model, box thừa/thiếu, độ tự tin, đồng thuận fold & phương sai ensemble | Đã tích hợp (`LightGBM V7.4` — 140 đặc trưng) |
| **D** | Diện tích chuẩn hóa, tỷ lệ khung hình, tọa độ tâm/đáy, chỉ số độ gần hình học (`near`) | Đã tích hợp |
| **C** | Ngữ cảnh ảnh: thời điểm (`timeofday`), thời tiết (`weather`), loại cảnh (`scene`), mật độ vật thể | Đã tích hợp |
| **B, E, F** | Phương sai TTA, khoảng cách embedding, tính nhất quán chuỗi thời gian (`TEMPORAL` MOT) | Lộ trình Giai đoạn 3 |

---

## Trợ lý chất lượng Luna (T021 Quality Agent)

**Luna** (`src/agent/`, package Java `com.reviewer.agent`, giao diện `AgentPanel.vue` & `LunaBot.vue`) là trợ lý kiểm duyệt và phân tích đánh giá được thiết kế theo kiến trúc **Zero-Direct-Write**:

- **Hai chế độ vận hành linh hoạt:**
  - `AGENT_MODE=hermes`: Kết nối Hermes v1.0.2 (`127.0.0.1:8642`) thông qua native plugin `t021_quality` (kiểm tra bắt buộc qua `GET /v1/toolsets` chỉ bật đúng 10 công cụ T021, tắt toàn bộ built-in tools như terminal/file/web) gọi sang `agent.mcp_server` qua giao thức MCP stdio.
  - `AGENT_MODE=fallback`: Chạy hoàn toàn tất định qua Python Loopback HTTP Adapter (`127.0.0.1:8765`) mà không phụ thuộc LLM bên ngoài.
- **Ranh giới an toàn dữ liệu nghiêm ngặt:**
  - Python MCP và HTTP Adapter **không có công cụ ghi cơ sở dữ liệu** và không bao giờ đọc tệp đáp án lỗi tiêm (`*_error_truth.json`).
  - Mọi truy vấn trong phiên review nhận `context_token` ngẫu nhiên ngắn hạn (TTL 240s, thu hồi ngay trong khối `finally`), chỉ đọc được đúng phạm vi ảnh của phiên hiện tại qua `/internal/agent/snapshot` và bị **từ chối (`HTTP 403`)** trong phiên duyệt mù (`blind session`) hoặc trong quá trình chạy Pilot.
  - Mọi đề xuất sửa nhãn (`suggest_correction`) hay sắp xếp lại hàng đợi (`optimize_budget`) đều lưu ở trạng thái `PENDING`. Nhãn chỉ được ghi vào MySQL khi reviewer bấm xác nhận và mã băm SHA-256 của snapshot nhãn chưa bị thay đổi (`HTTP 409 Conflict` nếu stale).

### Danh sách 10 công cụ được phê duyệt (`t021_quality`)

| Nhóm | Công cụ | Chức năng chính |
| --- | --- | --- |
| **Phiên kiểm duyệt** *(Reviewer `USER`)* | `explain_risk` | Giải thích điểm rủi ro/an toàn của ảnh hoặc box, trạng thái xử lý (`open`/`addressed`/`ok`) và ưu tiên các box nghi vấn |
| | `audit_dataset` | Lọc và xếp hạng ảnh trong phạm vi phiên theo lớp, mã lỗi (`MISSING`, `EXTRA`, `CLASS`, `LOOSE`) và trạng thái đã duyệt |
| | `optimize_budget` | Lập kế hoạch chọn tập con ảnh theo `%`, ngân sách phút hoặc số ảnh tối đa dựa trên tốc độ duyệt trung vị thực tế |
| | `suggest_correction` | Tạo thẻ đề xuất `ADD_BOX`, `REMOVE_BOX`, `CHANGE_CLASS`, `EDIT_BOX` gắn với mã băm snapshot SHA-256 để reviewer duyệt |
| | `generate_report` | Tổng hợp tiến độ phiên kiểm duyệt, mật độ lỗi xác nhận và thời gian trung vị mỗi ảnh từ snapshot của Java |
| **Không gian đánh giá TV5** *(`USER` & `ADMIN` tại `/evaluation`)* | `evaluation_results` | Tra cứu kết quả đánh giá tập Test 6.655 ảnh theo chủ đề (`overview`, `recall`, `error_types`, `safety`, `explanation`, `leakage`) |
| | `economic_tradeoff` | Mô phỏng đánh đổi ngân sách (% hoặc giờ công), thời gian tiết kiệm và lỗi còn sót trên toàn bộ 6.655 ảnh Test |
| | `audit_progress` | Theo dõi tiến độ & kết quả thẩm định 250 ảnh nhãn gốc (hai phiếu TV5 và TV1 nhóm đã chốt, bảng đồng thuận, Cohen's Kappa, HT Recall) |
| | `pilot_progress` | Kiểm tra tính hợp lệ và thống kê thời gian trung vị / IQR từ 6 tệp log của thí nghiệm Pilot chéo 3 reviewer |
| | `evaluation_report` | Sinh báo cáo tổng hợp tiếng Việt 8 mục (`bao-cao-tv5-nhap.md`) tách biệt hai cột lỗi tiêm và lỗi thật để tải xuống |

---

## Đánh giá và kết quả thực nghiệm

Toàn bộ kết quả định lượng tuân thủ nguyên tắc **hai cột tách biệt**: cột **Lỗi tiêm (Test Bộ B — Giới hạn trên)** và cột **Lỗi thật (Audit phân tầng 250 ảnh trên nhãn gốc BDD100K)**. Chi tiết xem tại [`results/report/bao-cao-danh-gia-tv5.md`](results/report/bao-cao-danh-gia-tv5.md) hoặc trực tiếp trên trang `/evaluation`.

### 1. Kiểm chứng H1 — So sánh với 3 Baseline trên tập Test 6.655 ảnh (Lỗi tiêm Bộ B)

Tập `test` độc lập gồm **6.655 ảnh** (172.971 candidate boxes), chứa **1.996 ảnh có lỗi tiêm Bộ B** (29,99%) với **4.035 sự kiện lỗi** (`MISSING`: 2.164, `CLASS`: 734, `LOOSE`: 666, `EXTRA`: 471):

| Phương pháp | Event Recall@10% | Event Recall@20% | Event Recall@30% | Event Lift@20% | Image Recall@20% | Image Lift@20% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **LightGBM V7.4 (Chế độ chuẩn — Risk)** | **39,75%** | **60,02%** | **72,07%** | **3,00×** | **49,65%** | **2,48×** |
| LightGBM V7.4 (Chế độ an toàn — Safety) | 35,86% | 57,05% | 71,33% | 2,85× | 45,74% | 2,29× |
| Baseline 3: Single-Model Conf (`yolov8s_da` Fold 0) | 12,99% | 24,61% | 36,88% | 1,23× | 19,94% | 1,00× |
| Baseline 2: Scene Complexity (mật độ + đêm + thời tiết) | 9,27% | 19,50% | 30,31% | 0,98× | 18,89% | 0,94× |
| Baseline 1: Random (lý thuyết / Monte Carlo) | 10,00% | 20,00% | 30,00% | 1,00× | 20,00% | 1,00× |

- **Theo loại lỗi tại `k = 20%` (Chế độ Risk V7.4):** `EXTRA` đạt **68,58%**, `MISSING` đạt **68,16%**, `CLASS` đạt **47,41%**, `LOOSE` đạt **41,44%**.

### 2. Kiểm chứng H3 — Hiệu quả của Trọng số An toàn (`Safety` vs. `Risk`)

Trên 336 sự kiện lỗi thuộc lớp nguy hiểm (`person`: 330, `rider`: 6), bao gồm 9 lỗi ở cự ly rất gần (`near >= 0,45`):

| Chỉ số H3 | Chế độ chuẩn (`Risk`) | Chế độ an toàn (`Safety`) | Chênh lệch |
| --- | ---: | ---: | ---: |
| Event Recall@20% (toàn bộ 4.035 lỗi) | 60,02% | 57,05% | −2,97 đpt |
| Recall@10% lỗi `person` / `rider` ($n = 336$) | 39,29% | **60,71%** | **+21,43 đpt** |
| Recall@20% lỗi `person` / `rider` ($n = 336$) | 58,33% | **75,60%** | **+17,26 đpt** |
| Recall@20% lỗi `person` / `rider` ở gần ($n = 9$) | 33,33% | **77,78%** | **+44,44 đpt** |
| Thứ hạng trung vị lỗi `person` / `rider` *(nhỏ hơn là sớm hơn)* | Hạng 1.049,5 | **Hạng 380,0** | **Sớm hơn 669,5 vị trí** |
| Thứ hạng trung vị lỗi `person` / `rider` ở gần | Hạng 1.575,0 | **Hạng 323,0** | **Sớm hơn 1.252,0 vị trí** |

### 3. Thẩm định Lỗi thật trên Nhãn gốc BDD100K (Audit phân tầng 250 ảnh) & Bảng Hai Cột

Mẫu phân tầng tất định **250 ảnh** (`seed = 2026`: 100 ảnh tầng `head_top20`, 75 ảnh tầng `mid_20_50`, 75 ảnh tầng `tail_50_100`) được đối chiếu trên **nhãn gốc BDD100K** từ hai phiếu TV5 và TV1 nhóm đã chốt (`audit_reviewer_tv5.csv`: 34/250 ảnh lỗi, 37 lỗi; `audit_reviewer_tv1.csv`: 52/250 ảnh lỗi, 85 lỗi) cùng bảng đồng thuận hoàn chỉnh (`audit_consensus.csv`: **53/250 ảnh có lỗi thật**, tổng cộng **78 lỗi** — gồm 26 ảnh lỗi chính `MISSING`, 20 `CLASS`, 6 `EXTRA`, 1 `LOOSE`, 197 `OK`; 6 ảnh có lỗi nghiêm trọng liên quan `person`/`rider`). Tỷ lệ lỗi thật giảm đều theo tầng xếp hạng: Top 20% (`28,00%`) → Mid 20–50% (`20,00%`) → Tail 50–100% (`13,33%`), tương ứng tỷ lệ ảnh lỗi thật ước lượng toàn tập đạt **18,27%**.

| Chỉ số | Cột 1: Lỗi tiêm (Test Bộ B — Giới hạn trên) | Cột 2: Lỗi thật (Audit 250 ảnh — Bảng đồng thuận) |
| --- | ---: | ---: |
| Quy mô đánh giá | 6.655 ảnh (1.996 ảnh lỗi, 4.035 lỗi) | 250 ảnh phân tầng HT (53 ảnh lỗi, 78 lỗi) |
| Đồng thuận nhị phân & Cohen's Kappa | *N/A (nhãn tiêm)* | **85,60%** · **$\kappa = 0{,}499$** *(Trung bình / Moderate)* |
| **Image Recall@20%** & **Image Lift@20%** | **49,65%** (Lift **2,48×**) | **30,66%** (Lift **1,53×**) *(KPI ảnh: $\ge 40\%$, Lift $\ge 2{,}0\times$ → **Chưa đạt**)* |
| **Event Recall@20%** | **60,02%** (Lift **3,00×**) | **41,44%** *(không dùng để xét KPI mức ảnh)* |
| **Event Recall@30%** / **Image Recall@30%** | **72,07%** (Event) | **51,38%** (Event) / **41,61%** (Image) |
| Explanation Precision | **97,77%** *(mức box, Top 20%, $p \ge 0{,}50$)* | **56,60%** *(30/53 ảnh lỗi khớp mã lý do chính)* |
| Tỷ lệ lỗi còn sót ngoài Top 20% | **39,98%** *(mức sự kiện)* | **69,34%** *(mức ảnh theo trọng số HT)* |

> **Lưu ý thiên lệch thứ hạng (Ranking Bias Caveat):** Thứ hạng hàng đợi (`test_risk.json`) được tính trên bộ nhãn Test đã cài lỗi Bộ B, nên các ảnh chứa lỗi tiêm chiếm nhiều vị trí ở nhóm đầu và làm lệch giảm ước lượng `Recall@k` lỗi thật theo trọng số Horvitz–Thompson khi đo trên nhãn gốc BDD100K.

### 4. Phân tích Kinh tế & Trạng thái Pilot Bấm giờ (H2)

- **Phân tích kinh tế lý thuyết** ($N = 6.655$ hoặc chuẩn hóa trên $1.000$ ảnh, giả định $p = 15\%$, $t_c = 10\text{s}$/ảnh sạch, $t_e = 30\text{s}$/ảnh lỗi, tính theo Event Recall trên Test):
  - **Ngân sách duyệt 20%:** Tiết kiệm **70,8% thời gian** (đạt vùng mục tiêu 67%–71%), bắt **60,02% sự kiện lỗi**, đi kèm **39,98% lỗi còn sót**.
  - **Ngân sách duyệt 30% (~1/3 lượng ảnh):** Tiết kiệm **60,3% thời gian**, bắt **72,07% sự kiện lỗi** (hơn 2/3 số lỗi), đi kèm **27,93% lỗi còn sót**.
- **Pilot người thật (H2):** Giao thức thiết kế chéo 3 reviewer × 2 lô 30 ảnh cân bằng (`SEQUENTIAL` mù `blind = true` đối chứng với chế độ ưu tiên có overlay + phím tắt, **tắt Luna** trong suốt quá trình chạy pilot) đã thiết lập tại [`results/pilot_logs/pilot_protocol.md`](results/pilot_logs/pilot_protocol.md), sẵn sàng tự động tổng hợp trung vị & IQR ngay khi nạp đủ 6 tệp CSV log phiên duyệt.

---

## Giao diện Web và không gian đánh giá

Ứng dụng Web chính (`frontend/` + `backend/`) cung cấp đầy đủ luồng nghiệp vụ cho cả Reviewer (`USER`) và Quản trị viên (`ADMIN`):

- **Trang chủ & Xác thực (`/`, `/login`, `/register`):** Đăng nhập/đăng ký JWT `HS256`, điều hướng theo vai trò.
- **Bảng điều khiển Reviewer (`/dashboard`) & Lịch sử (`/history`):** Nhận task kiểm duyệt được giao (hiển thị nhãn `Blind` rõ ràng cho task đối chứng), theo dõi tiến độ phiên đang mở hoặc xem lại các phiên đã hoàn thành.
- **Không gian Kiểm duyệt (`/review/:id`):**
  - Canvas tương tác `Konva` (`AnnotationCanvas.vue`) hiển thị overlay 5 màu, tự động phóng to vùng nghi vấn, thêm/sửa/đổi lớp/xóa bounding box và hệ thống phím tắt tốc độ cao (`A`, `E`, `D`, `Space`, `Ctrl+S`).
  - Hỗ trợ đầy đủ 3 chế độ hàng đợi (`STANDARD` theo rủi ro, `SAFETY` theo trọng số an toàn, `SEQUENTIAL` theo thứ tự gốc) cùng cờ phiên mù (`blind`) phục vụ đối chứng Pilot.
  - Tích hợp ngăn chat & thẻ đề xuất của **Trợ lý chất lượng Luna** (`AgentPanel.vue`, `LunaBot.vue`) để giải thích rủi ro, xem trước kế hoạch ngân sách và áp dụng sửa nhãn có kiểm soát xung đột.
- **Màn tổng kết phiên (`/summary/:id`):** Thống kê số ảnh đã duyệt, lỗi xác nhận, thời gian trung bình và xuất tệp log CSV phục vụ phân tích Pilot.
- **Không gian Đánh giá TV5 (`/evaluation`):** Mở cho cả `USER` và `ADMIN` (không cần tạo phiên review), trực quan hóa bảng tổng quan thực nghiệm, biểu đồ ECharts 4 đường `Recall@k`, so sánh hai cột Lỗi tiêm vs. Lỗi thật (Audit 250 ảnh), bảng đánh đổi kinh tế, tiến độ Pilot, hỏi đáp trực tiếp với Luna trên dữ liệu đánh giá và nút tải báo cáo tiếng Việt `bao-cao-tv5-nhap.md`.
- **Quản trị (`/admin`):** Tạo, phân công, theo dõi và xóa an toàn các review task theo dải ảnh.

### Kịch bản demo 3 phút

Chi tiết dàn ý slide và kịch bản trình diễn xem tại [`results/report/slide-outline-va-kich-ban-demo-3-phut.md`](results/report/slide-outline-va-kich-ban-demo-3-phut.md):

| Thời điểm | Nội dung |
| ---: | --- |
| 0:00 | Minh họa chế độ duyệt tuần tự gặp nhiều ảnh sạch liên tiếp |
| 0:30 | Chuyển sang hàng đợi ưu tiên (`STANDARD` / `SAFETY`), mở ảnh rủi ro cao với overlay màu và mã `MISSING` / `CLASS` |
| 1:00 | Xử lý nhanh chuỗi ảnh bằng phím tắt và xác nhận thẻ đề xuất sửa nhãn từ trợ lý Luna |
| 1:45 | Mở trang `/evaluation`, điều chỉnh ngân sách 10%–30% và đối chiếu biểu đồ `Recall@k` 4 đường + H3 Safety |
| 2:15 | Trình bày minh bạch bảng hai cột (Lỗi tiêm Bộ B vs. Audit 250 ảnh nhãn gốc) và tỷ lệ lỗi còn sót |
| 2:40 | Tổng kết giới hạn thiên lệch thứ hạng và lộ trình Giai đoạn 3 |

---

## Kiểm thử và đảm bảo chất lượng

Hệ thống được bảo vệ bởi **315 kịch bản kiểm thử và kiểm định tự động** trải rộng trên cả 4 tầng kỹ thuật. Tài liệu đặc tả kiểm thử, ma trận truy vết yêu cầu (RTM) và nhật ký xử lý lỗi xem chi tiết tại [`docs/tai-lieu-kiem-thu.md`](docs/tai-lieu-kiem-thu.md):

| Khối kiểm thử | Công cụ / Môi trường | Quy mô | Nội dung bảo chứng chất lượng |
| :--- | :--- | ---: | :--- |
| **Offline ML & Data Contract** | `pytest` (`src/{injection,matching,ranking,evaluation}`) | **56 ca** | Tính tất định tiêm lỗi, ghép cặp 2 lượt IoU, hợp đồng dữ liệu 576.213 ứng viên (`0 errors`), công thức HT Audit & Kinh tế học |
| **Luna Agent & MCP Unit/Async** | `pytest` + `pytest-asyncio` (`src/agent/tests/`) | **106 ca** | Logic 10 công cụ MCP, khóa đồng thuận 2 phiếu Audit, bảo toàn hash `results/`, giới hạn payload & concurrency Adapter |
| **Đánh giá An toàn Tất định** | `python src/agent/evaluate.py` | **30 ca** | 18 ca smoke trực tiếp trên `data/queue.json` (6.655 ảnh) + 9 ca chống Path Traversal / Prompt Injection / Unauthorized Write + 3 ca fixture |
| **Java Spring Boot Backend** | JUnit 5 + Spring Security Test (`backend/src/test/`) | **62 ca** | RBAC `USER`/`ADMIN`, chặn phiên `blind` (`403`), kiểm chứng Hermes 10 tools / 0 built-ins, khóa SHA-256 chống ghi đè stale (`409`), che giấu secret |
| **Vue 3 Frontend SPA** | Vitest + Vue Test Utils (`frontend/src/**/*.spec.js`) | **61 ca** | Chống XSS khung chat, khóa sửa canvas khi phê duyệt, cô lập phím tắt, bỏ phản hồi trễ khi đổi phiên, chịu lỗi từng phần trên `/evaluation` |

---

## Kế hoạch triển khai và nhật ký tuần

Nhật ký chi tiết từng ngày, đóng góp của từng thành viên và bảng đối soát toàn bộ **19 Pull Requests** được ghi chép đầy đủ tại [`docs/nhat-ky-tuan.md`](docs/nhat-ky-tuan.md):

### Khởi động & Tuần 1 (01/12 – 07/12/2026) — Thiết kế v2 & Pipeline End-to-End 10k (Hoàn thành)
- Chốt định vị bài toán **Budgeted Ranking**, Bản phác thảo v2, ma trận RACI 5 thành viên và Data Contract JSON (`01–02/12`).
- Phân vùng 10.001 ảnh không rò rỉ, huấn luyện 3-fold `YOLOv8n`, xây dựng module tiêm lỗi Bộ A/V/B, ghép cặp IoU 2 lượt (`0,30/0,50/0,75`), huấn luyện `LightGBM` xuất hàng đợi `risk`/`safety` và chạy thông bản Web v1 (`PR #1` → `PR #9`).

### Tuần 2 (08/12 – 13/12/2026) — Mở rộng 50k, Spring Boot + Vue 3, Luna Agent & Thẩm định TV5 (Hoàn thành trên `main`)
- Mở rộng gấp 5 lần lên **50.000 ảnh BDD100K** (`0` rò rỉ trên 27.639 `session_id`), huấn luyện 3-fold `YOLOv8s_da` (COCO RFS + FDA), ghép cặp 576.213 ứng viên qua Git LFS (`08/12`).
- Nâng cấp kiến trúc Web chính lên **Java 21 Spring Boot + MySQL 8 + Vue 3 + Konva** và tích hợp **LightGBM V7.4 Tail Risk** (140 đặc trưng, xuất hàng đợi 6.655 ảnh Test) (`09–11/12`, `PR #10` → `PR #12`).
- Hoàn thiện bộ đánh giá khoa học TV5 (5 biểu đồ đối chứng, kinh tế học), tích hợp **Trợ lý chất lượng Luna** (10 công cụ MCP trên Hermes v1.0.2 & Python Adapter), trang `/evaluation` và hoàn tất hai đợt rà soát độc lập + chốt bảng đồng thuận **Audit 250 ảnh thật trên nhãn gốc BDD100K** (`12–13/12`, `PR #14` → `PR #19`).

### Giai đoạn 3 — Mở rộng nâng cao (Lộ trình tiếp theo)
- Thu thập đủ 6 phiên CSV log từ 3 reviewer trên Web để chốt số đo thời gian thực nghiệm H2 qua `evaluate_pilot.py`.
- Xuất bảng xếp hạng chạy trực tiếp trên nhãn gốc không pha lỗi tiêm để khử thiên lệch thứ hạng cho chỉ số lỗi thật, đồng thời huấn luyện Detector v3 (`imgsz = 1280` tiled 2×2).
- Mở rộng mã lỗi chuỗi thời gian `TEMPORAL` (BDD100K MOT), đặc trưng TTA / Embedding (nhóm B, E, F) và khép kín vòng phản hồi học chủ động (*Active Learning Loop*) từ thao tác reviewer.

---

## Phân công nhóm

| Thành viên | Trách nhiệm chính |
| --- | --- |
| **TV1 — Lead & Vision** | Phân chia 50k ảnh theo `session_id` (0 rò rỉ), huấn luyện 3-fold `YOLOv8n` / `YOLOv8s` / `YOLOv8s_da` (RFS + FDA), xuất OOF/Ensemble, đồng kiểm định mẫu Audit 250 ảnh |
| **TV2 — Injection & Match** | Tiêm lỗi có kiểm soát Bộ A (`meta_train`), Bộ V (`val`), Bộ B (`test`), ghép cặp IoU 2 lượt, kiểm định ngưỡng `val`, sinh mã lý do và dữ liệu overlay 5 màu |
| **TV3 — Ranker & Score** | Thiết kế kho đặc trưng `box_features.sqlite` (140 đặc trưng V7.4), huấn luyện & hiệu chuẩn LightGBM Tail Risk, công thức `Impact Weight`, xuất `test_risk.json` và `test_safety.json` |
| **TV4 — Full-stack UI & Agent** | Ứng dụng Web Java 21 Spring Boot + MySQL + Vue 3/Konva, quản trị task, trang `/evaluation` và tích hợp Trợ lý chất lượng Luna (Hermes v1.0.2 MCP / Python Loopback Adapter) |
| **TV5 — Audit & Evaluation** | Kiểm định 4 đường đối chứng, H1/H2/H3, phân tích kinh tế, thiết kế mẫu phân tầng Audit 250 ảnh & Pilot chéo 3 người, đồng kiểm định Audit và biên soạn báo cáo nghiệm thu |

---

## Hợp đồng dữ liệu

### 1. Mẫu dự đoán box từ Ensemble Detector (`data/predictions/*.json`)

```json
{
  "image_id": "06e4a00e-9ed56776",
  "bbox": [0.412, 0.318, 0.504, 0.612],
  "category_name": "person",
  "confidence": 0.92,
  "model_variance": 0.03
}
```

### 2. Mẫu hàng đợi giao diện Web & Luna Agent (`data/queue.json` — Schema `2.1-real`)

```json
{
  "schema_version": "2.1-real",
  "dataset": "BDD100K",
  "split": "test",
  "coordinate_format": "xyxy_normalized",
  "total_images": 6655,
  "images": [
    {
      "image_id": "06e4a00e-9ed56776",
      "image_path": "images/06e4a00e-9ed56776.jpg",
      "width": 1280,
      "height": 720,
      "original_order": 0,
      "risk_score": 0.87,
      "safety_score": 1.94,
      "calibrated_probability": null,
      "metadata": {
        "weather": "clear",
        "scene": "city street",
        "timeofday": "daytime",
        "risk_rank": 1,
        "safety_rank": 1,
        "score_status": "calibrated_on_injected_val"
      },
      "boxes": [
        {
          "box_id": "0",
          "status": "MISSING",
          "error_probability": 0.91,
          "impact_weight": 2.13,
          "original": null,
          "predicted": {
            "category": "person",
            "coordinates": [0.412, 0.318, 0.504, 0.612],
            "confidence": 0.92
          },
          "description": "Mô hình phát hiện vật thể nhưng nhãn không tồn tại."
        }
      ]
    }
  ]
}
```

---

## Cấu trúc repository

```text
.
├── README.md                                             # Tổng quan dự án, kiến trúc, kết quả & hướng dẫn vận hành
├── .env.example                                          # Mẫu biến môi trường cho Backend, Adapter & Hermes
├── backend/                                              # Backend chính: Java 21 + Spring Boot 3.5.16 + MySQL 8 + JWT
│   ├── pom.xml
│   ├── .env.example
│   └── src/
│       ├── main/java/com/reviewer/
│       │   ├── controller/                               # AuthController, TaskController, ReviewController
│       │   ├── service/                                  # AuthService, TaskService, QueueService, ReviewService
│       │   ├── entity/, repository/, dto/, enums/        # 6 bảng nghiệp vụ kiểm duyệt & mô hình miền
│       │   └── agent/                                    # Ranh giới bảo mật Luna, 4 bảng Agent, HermesClient, PythonToolClient
│       └── test/java/com/reviewer/                       # 62 bài kiểm thử JUnit 5 & Spring Security
├── frontend/                                             # Frontend chính: Vue 3.5 + Vite 6.4 + Pinia + Element Plus + Konva
│   ├── package.json
│   └── src/
│       ├── components/                                   # AnnotationCanvas.vue, AgentPanel.vue, LunaBot.vue (+ Vitest specs)
│       ├── pages/                                        # Landing, Auth, Dashboard, Workspace, Summary, History, Admin, Evaluation
│       └── services/ & store/                            # REST client, Pinia stores (auth, review, agent) & 61 Vitest cases
├── src/                                                  # Mã nguồn Python: Offline ML Pipeline, Đánh giá TV5 & Luna Agent
│   ├── injection/                                        # Tiêm lỗi tự động Bộ A/V/B & 19 unit tests (TV2)
│   ├── matching/                                         # Ghép cặp IoU 2 lượt, phân tích ngưỡng Val & 8 unit tests (TV2)
│   ├── ranking/                                          # Đặc trưng V7.4 (140 chiều), kiểm định đầu vào, chấm điểm hàng đợi & 23 unit tests (TV3)
│   ├── evaluation/                                       # Đánh giá Test Bộ B, lấy mẫu/chấm Audit 250 ảnh, Pilot & 6 unit tests (TV5)
│   └── agent/                                            # Luna (T021 Quality Agent): MCP server, HTTP adapter, 10 tools & evaluate.py
│       ├── hermes/                                       # Cấu hình Hermes v1.0.2, system_prompt.md & native plugin t021_quality
│       └── tests/                                        # 106 bài kiểm thử tất định & bất đồng bộ cho MCP, Adapter, Tools
├── data/                                                 # Dữ liệu phân chia, nhãn, dự đoán, bảng ghép & hàng đợi Web
│   ├── splits/                                           # splits_video_mapping.csv (50k ảnh, 5 tập), splits_summary.json
│   ├── annotations/                                      # gt_annotations_10k.json, gt_annotations_50k.json
│   ├── predictions/                                      # OOF/Ensemble YOLOv8s_da, Fold 0 single-model & điểm LightGBM
│   ├── injected/                                         # Dữ liệu tiêm lỗi & đáp án Bộ A (meta_train), Bộ V (val), Bộ B (test)
│   ├── matching/                                         # candidates, targets, events, overlays cho meta_train / val / test (LFS)
│   ├── features/                                         # Kho đặc trưng box_features.sqlite (LFS)
│   ├── queue/                                            # test_risk.json & test_safety.json (TV3 xuất)
│   └── queue.json                                        # Hàng đợi hợp nhất 6.655 ảnh Test (Schema 2.1-real) cho Web & Luna
├── models/                                               # Trọng số mô hình & cấu hình đóng băng (YOLOv8n, YOLOv8s, YOLOv8s_da, LightGBM)
├── notebooks/                                            # Notebook huấn luyện Kaggle GPU (TV1 YOLOv8n/v2/v3/DA & TV3 LightGBM)
├── reports/
│   └── yolov8s_da/                                       # Chẩn đoán phân phối BDD100K, ablation DA & đánh giá lớp hiếm (TV1)
├── results/                                              # Kết quả thực nghiệm, biểu đồ PNG, phiếu Audit 250 ảnh & giao thức Pilot
│   ├── ranking/                                          # Báo cáo kiểm định đầu vào, độ quan trọng đặc trưng & thống kê hàng đợi
│   ├── evaluation/                                       # Bảng số liệu & 5 biểu đồ PNG (4 đường Recall@k, Lift, H3, Kinh tế)
│   ├── audit/                                            # Mẫu 250 ảnh, hai phiếu TV5 & TV1 đã chốt, audit_consensus.csv & ghi chú
│   ├── pilot_logs/                                       # Giao thức, phân công lô ảnh & mẫu manifest cho Pilot chéo 3 reviewer
│   └── report/                                           # Báo cáo đánh giá TV5 & kịch bản slide/demo 3 phút
├── docs/                                                 # Trung tâm tài liệu kỹ thuật & quản lý dự án
│   ├── so-do-kien-truc.md                                # Bộ 6 sơ đồ kiến trúc hệ thống (Mermaid C4, Data Flow, Security, Deployment)
│   ├── dac-ta-va-thiet-ke-he-thong.md                    # Tài liệu đặc tả yêu cầu & thiết kế chi tiết hệ thống (SRS & SDD)
│   ├── tai-lieu-kiem-thu.md                              # Tài liệu kiểm thử & đảm bảo chất lượng (315 kịch bản, RTM, Defect Log)
│   ├── nhat-ky-tuan.md                                   # Nhật ký làm việc theo tuần của nhóm & đối soát 19 Pull Requests
│   ├── ban-phac-thao-de-tai-ket-hop-v2.md                # Bản phác thảo đề tài kỹ thuật phiên bản 2
│   ├── phan-cong-cong-viec-nhom-5.md                     # Kế hoạch phân công công việc & ma trận RACI 5 thành viên
│   ├── ke-hoach-phat-trien-tv2.md & ban-giao-ghep.md     # Thiết kế chi tiết & biên bản bàn giao bảng ghép 50k
│   └── agent/                                            # ARCHITECTURE, API_CONTRACT, MCP_TOOLS, SETUP, EVALUATION của Luna
├── scripts/                                              # Script hợp nhất queue.json, chuẩn bị Audit, cài đặt Luna & chạy Web
└── app/                                                  # Khung Web App FastAPI + React/Vite độc lập từ giai đoạn khởi tạo
```

---

## Hướng dẫn cài đặt và chạy nhanh

### 1. Chạy Web App chính (Spring Boot + MySQL + Vue 3 + Trợ lý Luna)

Yêu cầu môi trường: **Java 21**, **Maven 3.9+**, **MySQL 8+**, **Node.js 18+**, **Python 3.11+**. Xem hướng dẫn chi tiết tại [`docs/agent/SETUP.md`](docs/agent/SETUP.md).

#### Bước 1 — Cài đặt môi trường Python cho Luna Adapter / MCP

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r src/agent/requirements.txt
```

#### Bước 2 — Khởi chạy Python Loopback Adapter (`127.0.0.1:8765`)

```powershell
$env:PYTHONPATH = "src"
$env:T021_ADAPTER_HOST = "127.0.0.1"
$env:T021_ADAPTER_PORT = "8765"
$env:T021_ADAPTER_KEY = "<random-adapter-secret>"
$env:T021_INTERNAL_URL = "http://127.0.0.1:8080"
$env:T021_INTERNAL_KEY = "<random-internal-secret>"
.\.venv\Scripts\python.exe -m agent.adapter
```

#### Bước 3 — Khởi chạy Java Spring Boot Backend (`127.0.0.1:8080`)

- **Chế độ tất định (`fallback`, không cần cài Hermes):**
  ```powershell
  $env:DB_PASSWORD = "<mysql-password>"
  $env:JWT_SECRET = "<base64-32-byte-secret>"
  $env:AGENT_ADAPTER_KEY = "<random-adapter-secret>"
  $env:AGENT_INTERNAL_KEY = "<random-internal-secret>"
  .\scripts\run_web_live.ps1 -Mode fallback
  ```
- **Chế độ LLM trực tiếp (`hermes` qua Hermes v1.0.2 tại `127.0.0.1:8642`):** Cài đặt profile `t021-quality` cùng plugin `src/agent/hermes/plugins/t021_quality` theo [`docs/agent/SETUP.md`](docs/agent/SETUP.md), sau đó chạy `.\scripts\run_web_live.ps1 -Mode hermes`.

*(Trên Linux/macOS có thể đặt biến môi trường tương ứng theo `.env.example` và chạy `cd backend && mvn spring-boot:run`.)*

#### Bước 4 — Khởi chạy Vue 3 Frontend (`http://localhost:5173`)

```powershell
cd frontend
npm ci
npm run dev
```

### 2. Tái tạo các bước trong Offline ML & Evaluation Pipeline

- **TV1 (Huấn luyện Detector & Chia tập 50k trên Kaggle GPU):** Chạy [`notebooks/tv1_bdd100k_build_balanced_50k_dataset.ipynb`](notebooks/tv1_bdd100k_build_balanced_50k_dataset.ipynb) và [`notebooks/tv1_bdd100k_coco_da_pipeline.ipynb`](notebooks/tv1_bdd100k_coco_da_pipeline.ipynb).
- **TV2 (Tiêm lỗi Bộ A/V/B & Ghép cặp IoU):**
  ```bash
  python src/injection/inject_errors.py
  python -B src/matching/test_match.py
  python src/matching/match.py
  python src/matching/analyze_val_thresholds.py
  ```
- **TV3 (Kiểm định hợp đồng dữ liệu, Trích đặc trưng & Xuất hàng đợi `test_risk.json` / `test_safety.json`):**
  ```bash
  python src/ranking/validate_inputs.py
  python src/ranking/build_features.py
  python src/ranking/score_queue.py
  python scripts/import_ai.py .
  ```
- **TV5 (Chạy trọn bộ Đánh giá Test Bộ B, Thẩm định Audit 250 ảnh & Phân tích Pilot):**
  ```bash
  python src/evaluation/run_all.py
  ```

### 3. Kiểm thử tự động toàn hệ thống (315 kịch bản)

```powershell
# 1. Kiểm thử đơn vị toàn bộ Offline ML Pipeline (56 tests)
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m pytest src/injection/test_inject_errors.py src/matching/test_match.py src/ranking/test_validate_inputs.py src/ranking/test_build_features.py src/ranking/test_score_queue.py src/evaluation/test_evaluation.py -q

# 2. Kiểm thử Python Agent, MCP & Evaluation Tools (106 tests) + 30 kịch bản an toàn tất định
.\.venv\Scripts\python.exe -m pytest src/agent/tests -q
.\.venv\Scripts\python.exe src/agent/evaluate.py

# 3. Kiểm thử Java 21 Spring Boot Backend (62 tests)
cd backend
mvn -B -ntp test

# 4. Kiểm thử Vue 3 Frontend Vitest (61 tests) & đóng gói production
cd ..\frontend
npm test
npm run build
```

### 4. Chạy khung Web App độc lập giai đoạn khởi tạo (`app/` — FastAPI + React)

Xem hướng dẫn riêng tại [`app/README.md`](app/README.md).

---

## Tiêu chí nghiệm thu

1. **Không rò rỉ dữ liệu:** Đã xác minh `0` trùng lặp `session_id` giữa cả 5 phân vùng trên 50.000 ảnh BDD100K (`zero_leakage = true`).
2. **Đồ thị đối chứng trên tập Test độc lập:** Đủ 4 đường đối chứng (LightGBM V7.4 vs. Single-Model Conf vs. Scene Complexity vs. Random) cùng đường chế độ Safety trên tập Test 6.655 ảnh (`Event Recall@20% = 60,02%`, `Lift = 3,00×`).
3. **Thẩm định lỗi thật quy mô $\ge 200$ ảnh:** Hoàn thành rà soát độc lập và chốt bảng đồng thuận trên mẫu phân tầng **250 ảnh** nhãn gốc BDD100K, công bố đầy đủ `Cohen's Kappa = 0,499`, `HT Image Recall@20% = 30,66% (Lift 1,53×)`, kết luận KPI minh bạch và giải thích thiên lệch thứ hạng.
4. **Hiệu năng & An toàn giao diện:** Giao diện nạp dữ liệu pre-computed dưới 200 ms ở môi trường cục bộ; trợ lý Luna đảm bảo cơ chế xác nhận hai bước, kiểm tra mã băm snapshot SHA-256 và vượt qua toàn bộ 30/30 kịch bản kiểm định an toàn.
5. **Trình diễn trọn vẹn:** Kịch bản demo 3 phút từ hàng đợi kiểm duyệt, phím tắt, trợ lý Luna đến bảng phân tích `/evaluation` vận hành liền mạch.

---

## Thiết lập Git và GitHub

Repository được liên kết đến:

```text
https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant.git
```

Sau khi clone hoặc khởi tạo dự án, cấu hình Git LFS và remote chuẩn:

```bash
git lfs install
git remote add origin https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant.git
git branch -M main
git push -u origin main
```
