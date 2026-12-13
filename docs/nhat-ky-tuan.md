# Nhật ký Làm việc Theo Tuần (Team Weekly Engineering Logs)
## Dự án: LabelTriage — Hàng đợi Kiểm duyệt Thông minh cho Nhãn Xe Tự Hành (BDD100K 50k)

> **Nhóm thực hiện:** Nhóm G03 — Đề tài `T021` (`K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant`)  
> **Cơ cấu đội ngũ:** 5 thành viên phối hợp song song theo ma trận RACI và Hợp đồng Dữ liệu (Data Contract) thống nhất.

---

## Mục lục

1. [Tổng quan Lộ trình & Các Mốc Bàn giao Chính](#1-tổng-quan-lộ-trình--các-mốc-bàn-giao-chính)
2. [Cơ cấu Nhóm & Vai trò Phụ trách](#2-cơ-cấu-nhóm--vai-trò-phụ-trách)
3. [Giai đoạn Khởi động (01/12/2026 – 02/12/2026): Định hình Đề tài & Thiết kế Kỹ thuật v2](#3-giai-đoạn-khởi-động-01122026--02122026-định-hình-đề-tài--thiết-kế-kỹ-thuật-v2)
4. [Tuần 1 (03/12/2026 – 07/12/2026): Pipeline End-to-End 10k & Bản Web Full-stack Đầu tiên](#4-tuần-1-03122026--07122026-pipeline-end-to-end-10k--bản-web-full-stack-đầu-tiên)
5. [Tuần 2 (08/12/2026 – 13/12/2026): Mở rộng 50k, Kiến trúc Spring Boot + Vue 3, Trợ lý Luna & Thẩm định TV5](#5-tuần-2-08122026--13122026-mở-rộng-50k-kiến-trúc-spring-boot--vue-3-trợ-lý-luna--thẩm-định-tv5)
6. [Bảng Đối soát Lịch sử Pull Request & Tích hợp Nhánh Chính](#6-bảng-đối-soát-lịch-sử-pull-request--tích-hợp-nhánh-chính)
7. [Tổng kết Vướng mắc Kỹ thuật, Bài học Kinh nghiệm & Hướng Tiếp theo](#7-tổng-kết-vướng-mắc-kỹ-thuật-bài-học-kinh-nghiệm--hướng-tiếp-theo)

---

## 1. Tổng quan Lộ trình & Các Mốc Bàn giao Chính

```mermaid
flowchart LR
    W0["Khởi động (01-02/12): Chốt bài toán Budgeted Ranking, Thiết kế v2, RACI & Data Contract"]
    W1A["Đầu Tuần 1 (03-04/12): Pipeline 10k, 3-Fold YOLOv8n, Tiêm lỗi A/B & Ghép cặp IoU (PR #1-#3)"]
    W1B["Cuối Tuần 1 (05-07/12): LightGBM Risk/Safety, Tiêm lỗi Bộ V & Web App v1 (PR #4-#9)"]
    W2A["Đầu Tuần 2 (08-10/12): Nâng cấp 50.000 ảnh YOLOv8s_da, LightGBM V7.4 & Spring Boot + Vue 3 (PR #10-#12)"]
    W2B["Giữa Tuần 2 (11-12/12): Tích hợp Web + Queue 50k, Bộ đánh giá TV5 & Trợ lý AI Luna (PR #14-#16)"]
    W2C["Cuối Tuần 2 (13/12): Hoàn tất Audit 250 ảnh thật, Bảng đồng thuận, Trang /evaluation & Hồ sơ nghiệm thu (PR #17-#19)"]

    W0 --> W1A --> W1B --> W2A --> W2B --> W2C
```

---

## 2. Cơ cấu Nhóm & Vai trò Phụ trách

| Mã TV | Vai trò Chuyên môn | Tài khoản Git đóng góp chính | Phạm vi sở hữu kỹ thuật (Ownership) |
| :---: | :--- | :--- | :--- |
| **TV1** | **Trưởng nhóm / Kỹ sư Thị giác Máy tính & Dữ liệu** | `ThaoLinh` / `ThaoLinh0423` | Phân vùng dữ liệu theo `session_id` (10k → 50k zero-leakage), huấn luyện 3-fold `YOLOv8n` / `YOLOv8s` / `YOLOv8s_da` (COCO RFS + FDA), xuất OOF/Ensemble, điều phối tích hợp nhánh `main` và đồng kiểm định Audit 250 ảnh. |
| **TV2** | **Kỹ sư Giả lập Nhiễu & Ghép cặp Không gian** | `dawn2819` | Kịch bản tiêm lỗi tái lập Bộ A / Bộ V / Bộ B (4 mã lỗi × 6 biến thể), thuật toán ghép cặp IoU 2 lượt, kiểm định ngưỡng `val` (`0,30/0,50/0,75`) và sinh dữ liệu overlay 5 màu. |
| **TV3** | **Kỹ sư Học máy Dạng bảng & Xếp hạng Rủi ro** | `VanQuyen11` | Thiết kế kho đặc trưng `box_features.sqlite` (140 đặc trưng LightGBM V7.4), huấn luyện & hiệu chuẩn `LightGBM`, tổng hợp Tail Risk & `Impact Weight`, xuất `test_risk.json` và `test_safety.json`. |
| **TV4** | **Kỹ sư Full-stack Web & Trợ lý Chất lượng AI** | `hoang`, `VanQuyen11` | Xây dựng ứng dụng Web `Java 21 Spring Boot + MySQL + Vue 3 + Konva`, quản trị task/phiên, hệ thống phím tắt `< 200 ms`, tích hợp **Trợ lý chất lượng Luna** (Hermes v1.0.2 MCP & Loopback Adapter) và trang `/evaluation`. |
| **TV5** | **Chuyên viên Đánh giá Thực nghiệm & Thẩm định** | `buitlinhcv-alt`, `dawn2819` | Kiểm định 4 đường đối chứng H1, đánh giá an toàn H3, mô hình kinh tế học, trích mẫu phân tầng Horvitz–Thompson 250 ảnh, rà soát độc lập nhãn gốc BDD100K, thiết kế Crossover Pilot 3 reviewer và biên soạn báo cáo nghiệm thu. |

---

## 3. Giai đoạn Khởi động (01/12/2026 – 02/12/2026): Định hình Đề tài & Thiết kế Kỹ thuật v2

### Mục tiêu giai đoạn
Thống nhất bài toán thực tiễn, chốt kiến trúc hệ thống không phụ thuộc tuần tự và khóa chặt hợp đồng dữ liệu giữa 5 thành viên trước khi viết mã.

### Công việc đã hoàn thành
- **Định vị lại bài toán cốt lõi:** Chuyển hướng từ ý tưởng "tự động sửa nhãn" (rủi ro làm hỏng nhãn đúng) sang **"Hàng đợi Kiểm duyệt Thông minh có Ràng buộc Ngân sách (Budgeted Ranking)"** với thông điệp xuyên suốt: *"Một phần ba thời gian, bắt hai phần ba số lỗi, và các lỗi nguy hiểm được xem trước"*.
- **Hoàn thiện bộ tài liệu thiết kế nền tảng:**
  - Bản phác thảo kỹ thuật phiên bản 2 (`docs/ban-phac-thao-de-tai-ket-hop-v2.md`): chốt 3 giả thuyết nghiên cứu (**H1, H2, H3**), 3 đường cơ sở đối chứng (*Random, Scene Complexity, Single-Model Confidence*) và nguyên tắc báo cáo minh bạch **hai cột độc lập** (*Lỗi tiêm* vs. *Lỗi thật*).
  - Kế hoạch phân công công việc 5 thành viên & ma trận RACI (`docs/phan-cong-cong-viec-nhom-5.md`) cùng đặc tả chi tiết cho pipeline ghép cặp TV2 (`docs/ke-hoach-phat-trien-tv2.md`).
- **Chốt Data Contract sớm:** Khóa định dạng tọa độ `xyxy_normalized`, 5 mã trạng thái (`MISSING`, `EXTRA`, `CLASS`, `LOOSE`, `OK`) và schema JSON hàng đợi để TV4 dựng giao diện song song ngay từ Ngày 1 bằng dữ liệu giả lập.

---

## 4. Tuần 1 (03/12/2026 – 07/12/2026): Pipeline End-to-End 10k & Bản Web Full-stack Đầu tiên

### Mục tiêu Tuần 1
Xây dựng bản chạy thông toàn diện từ đầu đến cuối (End-to-End MVP) trên tập con 10.001 ảnh BDD100K để kiểm chứng tính đúng đắn của toàn bộ chuỗi thuật toán và giao diện kiểm duyệt.

### Tiến độ chi tiết theo ngày
- **03/12/2026 — Khởi tạo Repository, Dữ liệu 10k, Tiêm lỗi & Huấn luyện YOLOv8n:**
  - Khởi tạo cấu trúc repository chuẩn, `.gitignore` và `README.md` (`commits 60bea42, 86ab764`).
  - **TV2** hoàn thành trích xuất phân vùng 10k, chuẩn hóa nhãn gốc `gt_annotations_10k.json` và lập trình module tiêm lỗi tự động `src/injection/inject_errors.py` kèm bộ unit tests (`commit b75a46e`, **PR #1**).
  - **TV1** hoàn thành kịch bản chia tập theo Video/Session ID không rò rỉ và huấn luyện xoay vòng 3-fold `YOLOv8n` trên Kaggle GPU (`commit 6a1b91d`, **PR #2**).
- **04/12/2026 — Thuật toán Ghép cặp Không gian IoU & Khung Ứng dụng Ban đầu:**
  - **TV2** hoàn thiện thuật toán ghép cặp 1-1 hai lượt theo IoU (`src/matching/match.py`), công cụ phân tích ngưỡng trên tập `val` (`analyze_val_thresholds.py` chốt bộ ngưỡng `0,30 / 0,50 / 0,75`) và xuất dữ liệu overlay (`commit 21befdf`, **PR #3**).
  - Cập nhật khung thư mục ứng dụng Web giai đoạn đầu tại `app/` (FastAPI + React/Vite) để kiểm tra luồng hiển thị (`commit 71985ec`).
- **05/12/2026 — Pipeline Đặc trưng, Meta-Ranker LightGBM & Hiệu chuẩn Xác suất:**
  - **TV3** hoàn thành module trích xuất đặc trưng mức box, notebook huấn luyện Kaggle `notebooks/tv3_train_lightgbm.ipynb` và xuất bộ hiện vật LightGBM đầu tiên (`commit c27162c`, **PR #4**).
  - **TV1 & TV2** bổ sung kịch bản tiêm lỗi riêng cho tập `val` (Bộ V) phục vụ hiệu chuẩn xác suất độc lập (`commit e8c6635`, **PR #5`) và đồng bộ chỉ số đánh giá `YOLOv8n` (`commit 61a5ef1`, **PR #8**).
  - **TV3** tích hợp bước hiệu chuẩn xác suất trên `val`, cài đặt công thức `Impact Weight` cho đối tượng giao thông nguy hiểm và xuất hai hàng đợi `risk` & `safety` (`commits d9d8c50, 6529c81`, **PR #6, PR #7**).
- **06/12/2026 – 07/12/2026 — Tích hợp Full-stack Web v1 & Chuẩn bị Mở rộng Quy mô 50k:**
  - **TV4** hoàn thành phiên bản ứng dụng Full-stack AI Reviewer Assistant đầu tiên, kết nối thành công dữ liệu hàng đợi với màn hình kiểm duyệt trực quan (`commit 06fa5c9`, **PR #9**).
  - **TV1** rà soát kết quả trên tập 10k, nhận thấy biến thể `YOLOv8n` trên 10k ảnh còn hạn chế về số lượng mẫu của các lớp hiếm (`rider`, `motorcycle`, `bicycle`, `bus`, `train`), từ đó khởi động kế hoạch nâng cấp lên **50.000 ảnh** kết hợp Domain Adaptation (`commit e00e9a8`).

### Tổng kết Đóng góp & Kết quả Tuần 1

| Thành viên | Sản phẩm bàn giao trong Tuần 1 | Trạng thái |
| :---: | :--- | :---: |
| **TV1** | Tập chia 10k theo Video/Session ID, 3 mô hình `YOLOv8n`, dự đoán OOF & Ensemble 10k | Hoàn thành 100% |
| **TV2** | Module tiêm lỗi Bộ A/V/B có unit tests, bộ ghép cặp IoU 2 lượt (`0,30/0,50/0,75`), tệp overlay | Hoàn thành 100% |
| **TV3** | Pipeline trích xuất đặc trưng, mô hình `LightGBM` đã hiệu chuẩn, hàng đợi `risk` & `safety` 10k | Hoàn thành 100% |
| **TV4** | Khung `app/` và phiên bản Full-stack Reviewer Web đầu tiên tích hợp dữ liệu hàng đợi | Hoàn thành 100% |
| **TV5** | Thiết kế khung chỉ số đánh giá 4 đường đối chứng, mô hình giải tích kinh tế & quy trình Audit mù | Hoàn thành 100% |

---

## 5. Tuần 2 (08/12/2026 – 13/12/2026): Mở rộng 50k, Kiến trúc Spring Boot + Vue 3, Trợ lý Luna & Thẩm định TV5

### Mục tiêu Tuần 2
Mở rộng quy mô dữ liệu gấp 5 lần lên **50.000 ảnh BDD100K**, nâng cấp toàn diện kiến trúc Web lên chuẩn sản xuất (`Java 21 Spring Boot + MySQL + Vue 3 + Konva`), tích hợp **Trợ lý chất lượng Luna**, giải quyết triệt để các góp ý chuyên môn của Mentor và hoàn tất kiểm định thực nghiệm hai cột (Test Bộ B & Audit 250 ảnh thật).

### Tiến độ chi tiết theo ngày
- **08/12/2026 — Bước nhảy Quy mô lên 50.000 Ảnh & Hạ tầng Dữ liệu Git LFS:**
  - **TV1 & TV2** hoàn tất phân vùng cố định **50.000 ảnh** (27.639 `session_id`, `0` rò rỉ giữa 5 tập), huấn luyện ensemble 3-fold `YOLOv8s_da` (áp dụng Repeat Factor Sampling + COCO Mask Bank + Fourier Domain Adaptation) và nâng cấp tiêm lỗi đồng bộ cho cả 3 tập `meta_train`, `val`, `test` (`commit 8e642bc`).
  - Thực thi ghép cặp toàn bộ **576.213 candidate boxes** (`0` ảnh `unconfirmed`), đóng gói kho đặc trưng `box_features.sqlite` (168,32 MB), lưu trữ 16 tệp dữ liệu lớn (~573 MB) qua **Git LFS** và biên soạn tài liệu bàn giao `docs/ban-giao-ghep.md` (`commits 8f26793, cdbcfbd, 736864b`).
- **09/12/2026 – 10/12/2026 — Tái kiến trúc Web Sang Spring Boot + Vue 3 & Ra mắt LightGBM V7.4:**
  - **TV4** thay thế và nâng cấp toàn diện Backend/Frontend chính sang **Java 21 + Spring Boot 3.5.16 + MySQL 8 + JWT** kết hợp **Vue 3 + Konva + Element Plus**, bổ sung quản trị phân công task cho Admin và không gian kiểm duyệt phím tắt (`commits 76384a3, ea533eb`, **PR #10**).
  - **TV1** hoàn thành bộ báo cáo chẩn đoán phân phối BDD100K, ablation Domain Adaptation và đánh giá lớp hiếm trên tập 50k (`reports/yolov8s_da/`, **PR #11**).
  - **TV3** huấn luyện trên 140 đặc trưng và tích hợp chính thức **LightGBM V7.4 Tail Risk**, xuất hai hàng đợi độc lập `test_risk.json` và `test_safety.json` trên 6.655 ảnh Test (`commits 505e39a, 475b8a7`, **PR #12**).
- **11/12/2026 — Hợp nhất Nhánh `main` giữa Web Full-stack và Hàng đợi LightGBM V7.4 50k:**
  - Gộp đồng bộ **PR #12** (LightGBM V7.4 Tail Risk) và **PR #10** (Spring Boot + Vue 3 Reviewer Web) vào nhánh `main` (`commits 332e706, 6545bd1`).
  - Chuẩn hóa kịch bản `scripts/import_ai.py` để chuyển đổi đầu ra xếp hạng của TV3 và dữ liệu overlay của TV2 thành tệp hợp nhất `data/queue.json` (Schema `2.1-real`) cho giao diện Web, đồng thời hỗ trợ tải ảnh và sinh phiếu kiểm định mù cho Audit 250 ảnh (`scripts/fetch_audit_images.py`, `scripts/make_audit_sheets.py`).
- **12/12/2026 — Bộ Đánh giá Khoa học TV5 & Ra mắt Trợ lý Chất lượng Luna:**
  - **TV5** hoàn thành toàn bộ bộ công cụ `src/evaluation/`, xuất 5 biểu đồ đối chứng chất lượng cao, xác nhận `Event Recall@20% = 60,02%` (`Lift = 3,00×`), trích xuất mẫu phân tầng tất định **250 ảnh** Audit (`seed = 2026`), dựng bộ **Crossover Pilot 3 reviewer** và viết báo cáo đánh giá TV5 (`commit 3b8e67b`, **PR #16**).
  - **TV4** cập nhật hoàn thiện Workspace & Task Management (**PR #14**), đồng thời thiết kế và tích hợp **Trợ lý chất lượng Luna (T021 Quality Agent)** theo kiến trúc **Zero-Direct-Write** chạy song song trên cả Hermes v1.0.2 (native plugin `t021_quality` + MCP stdio) và Python Loopback Adapter, kèm bộ 30 kịch bản kiểm định an toàn `evaluate.py` (`commits 0b20e60, 3c8e0d5, 02b526a`, **PR #15**).
- **13/12/2026 — Chốt Audit 250 Ảnh Thật, Không gian `/evaluation` & Hoàn thiện Hồ sơ Nghiệm thu:**
  - **TV4** tái xuất `data/queue.json` đồng bộ 6.655 ảnh Test (`commit 1bca26c`), gỡ bỏ chế độ H2 local-demo để chuẩn hóa hoàn toàn trên MySQL (`commit 65f8da1`) và bổ sung tính năng xóa review task an toàn có xác nhận tên cho Admin (`commit d0433a0`).
  - **TV5 và TV1** hoàn thành độc lập hai phiếu rà soát 250 ảnh thật trên nhãn gốc BDD100K (`commit db76f7f` / **PR #18**, `commit 16edf9a` / **PR #17**) và họp đối chiếu chốt bảng đồng thuận `results/audit/audit_consensus.csv` (`53/250` ảnh lỗi thật, `78` lỗi, độ đồng thuận `85,60%`, `Cohen's Kappa = 0,499`, `commit d92d294`).
  - **TV4** mở rộng Luna lên 10 công cụ (bổ sung 5 công cụ đánh giá TV5) và ra mắt trang trực quan hóa `/evaluation` cho phép xem biểu đồ, hỏi đáp trực tiếp với Luna và tải báo cáo tiếng Việt 8 mục (`commit 0bed5af`, **PR #19**).
  - **Cả nhóm** tổng rà soát kiểm thử tự động (315 kịch bản), hoàn thiện bộ sơ đồ kiến trúc, tài liệu đặc tả & thiết kế, tài liệu kiểm thử, nhật ký tuần và cập nhật tổng thể `README.md` (`commit e344a6e` & đợt hoàn thiện cuối kỳ).

---

## 6. Bảng Đối soát Lịch sử Pull Request & Tích hợp Nhánh Chính

| PR | Ngày gộp | Nhánh nguồn | Thành viên / Tác giả | Nội dung tích hợp chính vào `main` |
| :---: | :---: | :--- | :--- | :--- |
| **#2** | 03/12/2026 | `tv1-data-yolov8` | TV1 (`ThaoLinh`) | Phân vùng dữ liệu 10k không rò rỉ và huấn luyện 3-fold `YOLOv8n` |
| **#1** | 03/12/2026 | `tv2/error-injection` | TV2 (`dawn2819`) | Bộ nhãn gốc 10k và module tiêm lỗi tự động Bộ A / Bộ B |
| **#3** | 04/12/2026 | `tv2/matching` | TV2 (`dawn2819`) | Thuật toán ghép cặp IoU 2 lượt, phân tích ngưỡng `val` và tệp overlay |
| **#4** | 05/12/2026 | `tv3` | TV3 (`VanQuyen11`) | Pipeline trích xuất đặc trưng, notebook Kaggle và hiện vật LightGBM |
| **#5** | 05/12/2026 | `MatchingVal` | TV1 / TV2 (`ThaoLinh`) | Bổ sung kịch bản tiêm lỗi Bộ V cho tập `val` |
| **#6, #7** | 05/12/2026 | `tv3` | TV3 (`VanQuyen11`) | Hiệu chuẩn xác suất LightGBM, xuất hàng đợi `risk` & `safety` |
| **#8** | 05/12/2026 | `MatchingVal` | TV1 (`ThaoLinh`) | Cập nhật bảng chỉ số đánh giá detector `YOLOv8n` |
| **#9** | 06/12/2026 | `feature/reviewer-web` | TV4 (`hoang`) | Triển khai phiên bản Full-stack AI Reviewer Assistant đầu tiên |
| **#11** | 10/12/2026 | `tv1_yolov8_v2` | TV1 (`ThaoLinh0423`) | Pipeline 50.000 ảnh `YOLOv8s_da`, ghép cặp 576k ứng viên LFS & báo cáo Slice |
| **#12** | 11/12/2026 | `tv3` | TV3 (`VanQuyen11`) | Tích hợp `LightGBM V7.4 Tail Risk` (140 đặc trưng) & hàng đợi Test 6.655 ảnh |
| **#10** | 11/12/2026 | `feature/reviewer-web` | TV4 (`hoang`) | Nâng cấp nền tảng Web chính lên Java 21 Spring Boot + MySQL + Vue 3/Konva |
| **#14** | 12/12/2026 | `feature/reviewer-web` | TV4 (`hoang`, `VanQuyen11`) | Nâng cấp Workspace kiểm duyệt, phím tắt và quản lý phân công Task |
| **#16** | 13/12/2026 | `tv5/evaluation` | TV5 (`buitlinhcv-alt`) | Bộ đánh giá Test Bộ B, 5 biểu đồ đối chứng, gói Audit 250 ảnh & Crossover Pilot |
| **#15** | 13/12/2026 | `feature/t021-hermes-quality-agent` | TV4 (`VanQuyen11`) | Tích hợp Trợ lý chất lượng Luna (Hermes v1.0.2 MCP, Loopback Adapter & bảo mật) |
| **#17** | 13/12/2026 | `codex/tv1-real-image-audit` | TV1 (`dawn2819` / Nhóm) | Hoàn tất phiếu rà soát độc lập TV1 trên 250 ảnh thật BDD100K |
| **#18** | 13/12/2026 | `codex/tv5-real-image-audit` | TV5 (`dawn2819` / Nhóm) | Hoàn tất phiếu rà soát độc lập TV5 trên 250 ảnh thật BDD100K |
| **#19** | 13/12/2026 | `feature/t021-hermes-quality-agent` | TV4 (`VanQuyen11`) | Chốt bảng đồng thuận Audit, tích hợp 5 công cụ TV5 vào Luna & trang `/evaluation` |

---

## 7. Tổng kết Vướng mắc Kỹ thuật, Bài học Kinh nghiệm & Hướng Tiếp theo

### 7.1. Các Vướng mắc Kỹ thuật Lớn & Cách Nhóm Giải quyết
1. **Mất cân bằng lớp hiếm khi mở rộng lên 50.000 ảnh:** Các lớp `rider`, `bicycle`, `motorcycle`, `train` chiếm tỷ trọng rất nhỏ so với `car`. *Giải pháp:* TV1 thiết kế pipeline `YOLOv8s_da` kết hợp **Repeat Factor Sampling (RFS)** và ghép đối tượng từ **COCO Mask Bank** có làm mượt phổ tần số bằng **Fourier Domain Adaptation (FDA)**.
2. **Dung lượng tệp ghép cặp & đặc trưng vượt giới hạn Git thường (~573 MB):** 576.213 ứng viên JSONL và `box_features.sqlite` không thể commit trực tiếp. *Giải pháp:* Cấu hình `.gitattributes` với **Git LFS** song song với kịch bản tái tạo tất định 100% từ mã nguồn (`match.py` + `build_features.py`).
3. **Rủi ro AI tự ý sửa hỏng nhãn hoặc làm lộ gợi ý trong phiên đối chứng Pilot:** *Giải pháp:* TV4 thiết kế ranh giới **Zero-Direct-Write** tại tầng Java Spring Boot — khóa hoàn toàn Luna ở phiên `blind` (`HTTP 403`), bắt buộc xác nhận hai bước từ con người kèm kiểm tra mã băm snapshot SHA-256 (`HTTP 409` nếu dữ liệu đã thay đổi) và kiểm định bằng 30 kịch bản tự động `evaluate.py`.
4. **Phát hiện hiện tượng thiên lệch thứ hạng (Ranking Bias) khi đo lỗi thật trên hàng đợi cài lỗi:** Khi đối soát bảng đồng thuận Audit 250 ảnh, nhóm nhận thấy `HT Image Recall@20%` đạt `30,66%` (`Lift 1,53×`, thấp hơn ngưỡng mục tiêu `40%`) vì 1.996 ảnh có lỗi tiêm Bộ B chiếm nhiều vị trí ở Top 20%. *Giải pháp:* Nhóm tuyệt đối tuân thủ nguyên tắc minh bạch khoa học — giữ nguyên số đo trung thực, tách riêng chỉ số mức ảnh và mức sự kiện, đồng thời bổ sung cảnh báo giải thích nguyên nhân rõ ràng trên cả báo cáo, trang `/evaluation` và câu trả lời của Luna.

### 7.2. Bài học Kinh nghiệm của Nhóm (Retrospective)
- **Khóa Data Contract trước khi code** giúp cả 5 thành viên chạy song song gần như không xảy ra nghẽn cổ chai khi chuyển từ bộ 10k sang bộ 50k và khi thay đổi toàn bộ khung Web sang Spring Boot + Vue 3.
- **Kiểm thử tự động gắn liền với từng tính năng** (315 ca kiểm thử trên Python, Java, Vue) giúp việc gộp liên tiếp 19 Pull Request trong 11 ngày không làm gãy luồng demo hay rò rỉ dữ liệu.

### 7.3. Công việc Bàn giao sang Giai đoạn 3
1. Tổ chức cho 3 reviewer chạy đủ 6 phiên trên giao diện Web để thu thập CSV log thực tế cho `evaluate_pilot.py` (chốt số đo thực nghiệm H2).
2. Xuất thêm một bảng xếp hạng chạy trực tiếp trên nhãn gốc BDD100K (không pha lỗi tiêm Bộ B) để đo lường khách quan năng lực bắt lỗi tự nhiên không bị nén bởi lỗi cài.
3. Triển khai huấn luyện Detector v3 (`imgsz = 1280` tiled 2×2), bổ sung mã lỗi chuỗi thời gian `TEMPORAL` trên tập BDD100K MOT và khép kín vòng phản hồi học chủ động (*Active Learning Loop*) từ kết quả duyệt của reviewer.
