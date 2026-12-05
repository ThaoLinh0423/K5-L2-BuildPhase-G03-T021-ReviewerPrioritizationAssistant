# Reviewer Prioritization Assistant

### TV3: calibration và queue JSON

Chạy từ thư mục gốc repo:

```powershell
python -m pip install -r src/ranking/requirements.txt
python src/ranking/score_queue.py
python -m unittest discover -s src/ranking -p "test_*.py"
```

Pipeline dùng model và reference đặc trưng đã lưu, fit Isotonic Regression trên nhãn
lỗi tiêm Val, rồi chấm Test mà không dùng nhãn Test để fit. `models/lightgbm/calibrator.json`
lưu các ngưỡng nội suy tuyến tính (clip ngoài miền) và hash nguồn; cấu hình model gốc
vẫn mang trạng thái uncalibrated vì calibration là bước riêng.

Đầu ra: `data/queue/test_risk.json` và `data/queue/test_safety.json` là các mảng theo
schema TV4, sắp giảm dần theo điểm tương ứng; hòa điểm theo image_id. Điểm rủi ro
mặc định là Max xác suất box; dùng `--aggregation noisy_or` để đổi cách gộp.
Điểm ảnh chưa được hiệu chỉnh riêng. Điểm an toàn là tổng `p * impact`, có thể lớn hơn 1.
Impact dùng trọng số 3 cho person/pedestrian/rider, 1 cho lớp khác, nhân
`0.5 + 0.5 * near`; `near = (sqrt(diện tích box chuẩn hóa) + y đáy chuẩn hóa) / 2`.
Đây là xấp xỉ hình học, không phải khoảng cách đo được.

Box dùng tọa độ XYXY chuẩn hóa; màu và mô tả giữ từ matching. Đường dẫn ảnh tương đối
với `data/images`, lấy từ split mapping. Ảnh inference chưa xác nhận bị loại; ảnh
đã xác nhận nhưng không có ứng viên có điểm 0. Báo cáo trong
`results/ranking/queue_report.json` ghi số lượng, ảnh thiếu và Brier trên Val.
Brier này là chẩn đoán trên tập fit calibration, không phải đánh giá độc lập.
Xác suất phản ánh lỗi tiêm, chưa xác nhận độ tin cậy với lỗi tự nhiên của reviewer.


**Hàng đợi kiểm duyệt thông minh cho nhãn xe tự hành — BDD100K**

Hàng đợi ưu tiên giúp reviewer tập trung vào các ảnh có khả năng chứa lỗi nhãn cao, thay vì duyệt toàn bộ dữ liệu theo thứ tự tệp. Dự án kết hợp YOLOv8n, LightGBM và giao diện kiểm duyệt trực quan để đưa ra thứ tự review hợp lý, overlay nhiều màu, mã lý do và ước lượng ngân sách giờ công.

> **Thông điệp cốt lõi:** Một phần ba thời gian, bắt hai phần ba số lỗi, và các lỗi nguy hiểm được xem trước.

Repository: [ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant.git)

---

## Mục lục

- [Bối cảnh](#bối-cảnh)
- [Mục tiêu](#mục-tiêu)
- [Giải pháp](#giải-pháp)
- [Dữ liệu và chiến lược phân chia](#dữ-liệu-và-chiến-lược-phân-chia)
- [Phân loại lỗi](#phân-loại-lỗi)
- [Kiến trúc hệ thống](#kiến-trúc-hệ-thống)
- [Đánh giá](#đánh-gia)
- [Giao diện demo](#giao-diện-demo)
- [Kế hoạch triển khai](#kế-hoạch-triển-khai)
- [Phân công nhóm](#phân-công-nhóm)
- [Hợp đồng dữ liệu](#hợp-đồng-dữ-liệu)
- [Cấu trúc repository](#cấu-trúc-repository)
- [Tiêu chí nghiệm thu](#tiêu-chí-nghiệm-thu)
- [Thiết lập Git và GitHub](#thiết-lập-git-và-github)

---

## Bối cảnh

Trong các dự án gán nhãn quy mô lớn như BDD100K, phần lớn ảnh không chứa lỗi cần sửa. Nếu tỷ lệ lỗi giả định là 15%, duyệt tuần tự 100 ảnh có thể khiến reviewer dành phần lớn thời gian cho 85 ảnh sạch.

Dự án không đặt mục tiêu thay thế mô hình phát hiện lỗi nhãn. Chúng tôi xây dựng **hàng đợi review thông minh** bằng bài toán xếp hạng, với ràng buộc thực tế là ngân sách giờ reviewer.

### Hiện tại

- Reviewer mở ảnh theo thứ tự tệp.
- Thời gian mở một ảnh sạch khoảng 10 giây.
- Thời gian xử lý một ảnh có lỗi khoảng 30 giây.
- Không có cơ chế cho biết ảnh nào nên xem trước hoặc khi nào nên dừng.

### Sau khi triển khai

- Hàng đợi được xếp theo điểm rủi ro.
- Overlay chỉ rõ vị trí nghi vấn.
- Mã lý do giải thích loại lỗi: `MISSING`, `EXTRA`, `CLASS`, `LOOSE`.
- Thanh ngân sách ước tính số lỗi bắt được, số lỗi còn sót và thời gian cần dùng.

## Mục tiêu

### Bài toán

Sắp xếp ảnh theo khả năng chứa lỗi nhãn trong giới hạn thời gian duyệt, đồng thời hiển thị vị trí và loại lỗi để reviewer thao tác nhanh.

### Ba giả thuyết

| Giả thuyết | Nội dung |
| --- | --- |
| **H1** | Kết hợp đa tín hiệu đạt `Recall@20%` cao hơn chọn ngẫu nhiên và xếp hạng bằng một tín hiệu đơn lẻ |
| **H2** | Overlay và mã lý do giúp giảm thời gian review trung bình trên mỗi ảnh |
| **H3** | Trọng số an toàn giúp các lỗi nghiêm trọng như người đi bộ hoặc vật thể gần xuất hiện sớm hơn |

### KPI mục tiêu

| Chỉ số | Mục tiêu |
| --- | --- |
| `Recall@20%` trên lỗi tiêm | 60%–75% |
| `Recall@20%` trên lỗi thật qua audit | Gấp ít nhất 2 lần ngẫu nhiên, tối thiểu 40% |
| Thời gian tiết kiệm | Khoảng 67%–71% |
| Pilot người thật | Báo cáo trung vị và khoảng quan sát |

> Duyệt 20% ảnh không tương đương duyệt 100%. Mức lỗi còn sót phải luôn được báo cáo cùng thời gian tiết kiệm.

## Giải pháp

Luồng xử lý gồm hai tầng:

1. **Mức box:** Ensemble YOLOv8n dự đoán box, lớp và confidence; ghép kết quả với nhãn hiện tại theo IoU.
2. **Mức ảnh:** LightGBM chấm xác suất lỗi từng box; Noisy-OR hoặc Max tổng hợp thành điểm rủi ro mức ảnh.

Điểm mức ảnh được dùng để tạo hàng đợi. Hệ thống có hai chế độ:

- **Chế độ chuẩn:** xếp theo xác suất lỗi `P(lỗi)`.
- **Chế độ an toàn:** xếp theo `P(lỗi) × impact`, trong đó trọng số tập trung vào các lớp và khoảng cách nguy hiểm.

## Dữ liệu và chiến lược phân chia

Dữ liệu BDD100K được chia cố định theo `video_id` để tránh rò rỉ.

| Tập | Tỷ lệ | Mục đích |
| --- | ---: | --- |
| **Clean-Train** | ~50% | Huấn luyện 3 mô hình YOLOv8n bằng K-fold; tạo dự đoán out-of-fold |
| **Meta-Train** | ~25% | Huấn luyện LightGBM meta-ranker; tiêm lỗi Bộ A |
| **Val** | ~10% | Hiệu chỉnh xác suất và tinh chỉnh siêu tham số |
| **Test** | ~15% | Tiêm lỗi Bộ B và đánh giá độc lập; thực hiện audit lỗi thật |

Phạm vi giai đoạn 1 sử dụng tập con khoảng 10.000 ảnh, mô hình YOLOv8n và `K = 3`.

## Phân loại lỗi

| Mã lỗi | Ý nghĩa |
| --- | --- |
| `MISSING` | Có vật thể trong ảnh nhưng không có nhãn |
| `EXTRA` | Có nhãn nhưng không có vật thể tương ứng |
| `CLASS` | Sai tên lớp |
| `LOOSE` | Sai lệch hình học của bounding box |

Hai bộ tiêm lỗi được sử dụng:

- **Bộ A:** cho `Meta-Train`, xây dựng dữ liệu huấn luyện.
- **Bộ B:** cho `Test`, sử dụng phân phối và tham số khác để đánh giá độc lập.

Kết quả cuối dựa trên audit 200–300 ảnh lỗi thật. Hai reviewer kiểm tra độc lập, thống nhất kết quả và tính Cohen's Kappa.

## Kiến trúc hệ thống

```text
Nhãn hiện tại + khung hình
          │
          ▼
Ensemble YOLOv8n ×3
          │
          ▼
Ghép cặp IoU và trích đặc trưng box
  - Nhóm A: bất đồng nhãn/model
  - Nhóm D: hình học
  - Nhóm C: bối cảnh, nếu còn thời gian
          │
          ▼
Meta-Ranker LightGBM mức box
          │
          ▼
Tổng hợp Noisy-OR/Max mức ảnh
          │
          ▼
Hàng đợi + mã lý do + overlay
          │
          ▼
Giao diện kiểm duyệt + ngân sách
```

### Quy tắc mã lý do

| Tình huống | Mã lý do | Màu overlay |
| --- | --- | --- |
| Mô hình dự đoán nhưng nhãn không tồn tại | `MISSING` | Đỏ |
| Nhãn tồn tại nhưng không có dự đoán tương ứng | `EXTRA` | Xám/Cam |
| Vị trí khớp nhưng sai lớp | `CLASS` | Vàng |
| Cùng lớp nhưng IoU thấp | `LOOSE` | Tím |
| Không nghi ngờ lỗi | `OK` | Xanh |

### Nhóm đặc trưng

| Nhóm | Nội dung | Giai đoạn |
| --- | --- | --- |
| A | IoU, lệch lớp, box thừa/thiếu, phương sai ensemble | 1 |
| D | Tỷ lệ khung hình và kích thước bất thường | 1 |
| C | Độ sáng, độ mờ, thời tiết, mật độ vật thể | 1–2 nếu có đủ thời gian |
| B | TTA variance, entropy phân phối lớp | 3 |
| E | Khoảng cách embedding | 3 |
| F | Tính nhất quán chuỗi thời gian | 3 |

## Đánh giá

### Baseline

- Chọn ngẫu nhiên.
- Xếp theo độ phức tạp cảnh.
- Xếp theo confidence của một mô hình tham chiếu đơn lẻ.
- Ablation để đánh giá đóng góp từng nhóm đặc trưng.

### Chỉ số chính

- `Recall@k` tại k = 10%, 20%, 30%.
- Lift so với ngẫu nhiên tại 20%.
- Recall có trọng số mức nghiêm trọng.
- Thứ hạng trung vị của lỗi người đi bộ hoặc lỗi nguy hiểm.
- Thời gian trung vị mỗi ảnh từ pilot.
- Explanation Precision trên tập audit.
- Hai cột số riêng: lỗi tiêm và lỗi thật.

## Giao diện demo

Giao diện web cần cung cấp:

- Hàng đợi ảnh theo điểm rủi ro giảm dần.
- Overlay bounding box nhiều màu.
- Phím tắt xác nhận, sửa, xóa và chuyển ảnh.
- Tự động phóng to vùng nghi vấn.
- Thanh ngân sách điều chỉnh tỷ lệ ảnh review.
- Ước tính lỗi bắt được, lỗi còn sót và thời gian.
- Màn tổng kết phiên làm việc.

Giao diện chỉ đọc dữ liệu pre-computed, không chạy suy luận real-time. Mục tiêu tải và chuyển khung hình dưới 200 ms.

### Kịch bản demo 3 phút

| Thời điểm | Nội dung |
| ---: | --- |
| 0:00 | Minh họa chế độ duyệt tuần tự và ảnh sạch liên tiếp |
| 0:30 | Mở ảnh ưu tiên nhất, overlay đỏ, mã `MISSING` |
| 1:00 | Xử lý nhanh 4–5 ảnh bằng phím tắt |
| 1:45 | Điều chỉnh thanh ngân sách từ 10% đến 30% |
| 2:15 | So sánh kết quả với duyệt tuần tự |
| 2:40 | Nêu giới hạn và lộ trình giai đoạn 3 |

## Kế hoạch triển khai

### Giai đoạn 1 — Ngày 1–5

- Chia dữ liệu theo Video ID và K-fold.
- Viết script tiêm lỗi Bộ A và Bộ B.
- Huấn luyện 3 YOLOv8n và xuất dự đoán OOF/ensemble.
- Trích đặc trưng Nhóm A và D.
- Huấn luyện LightGBM và gộp điểm mức ảnh.
- Dựng giao diện hàng đợi, overlay và phím tắt.

### Giai đoạn 2 — Ngày 6–10

- Tinh chỉnh Impact Weight trên tập Val.
- Thực hiện audit 200–300 ảnh lỗi thật.
- Tổ chức pilot 3 người theo thiết kế chéo.
- Tích hợp thanh ngân sách và màn tổng kết.
- Vẽ đường Recall@k, Lift Chart và phân tích kinh tế.
- Diễn tập demo 3 phút.

### Giai đoạn 3

- Thêm TEMPORAL, TTA, embedding và đặc trưng ngữ cảnh.
- Mở rộng K-fold OOF.
- Xây dựng vòng phản hồi từ thao tác reviewer.
- Phân tích SHAP và cải thiện mô hình.

## Phân công nhóm

Nhóm gồm 5 thành viên:

| Thành viên | Trách nhiệm chính |
| --- | --- |
| **TV1 — Lead & Vision** | Video split, Clean-Train, YOLOv8n, kịch bản demo |
| **TV2 — Injection & Match** | Tiêm lỗi, IoU matching, mã lý do và overlay |
| **TV3 — Ranker & Score** | Đặc trưng box, LightGBM, điểm ảnh và Impact Weight |
| **TV4 — Full-stack UI** | Giao diện web, phím tắt, ngân sách và hiệu năng |
| **TV5 — Audit & Evaluation** | Audit lỗi thật, Cohen's Kappa, pilot, recall và báo cáo |

## Hợp đồng dữ liệu

### Mẫu dự đoán box

```json
{
  "image_id": "image_identifier",
  "bbox": [x_min, y_min, x_max, y_max],
  "category_name": "person",
  "confidence": 0.92,
  "model_variance": 0.03
}
```

### Mẫu hàng đợi giao diện

```json
{
  "image_path": "path/to/image.jpg",
  "risk_score": 0.87,
  "safety_score": 0.94,
  "boxes": [
    {
      "coordinates": [100, 120, 180, 260],
      "status": "MISSING",
      "color_code": "#FF0000",
      "description": "Mô hình phát hiện vật thể nhưng nhãn không tồn tại."
    }
  ]
}
```

## Cấu trúc repository

```text
.
├── README.md
├── .gitignore
├── docs/                                                 # Tài liệu đề tài, phân công & kế hoạch chi tiết
│   ├── ban-phac-thao-de-tai-ket-hop-v2.md                # Bản phác thảo kỹ thuật phiên bản 2
│   ├── phan-cong-cong-viec-nhom-5.md                     # Ma trận RACI, lộ trình 10 ngày & Data Contract
│   ├── ke-hoach-phat-trien-tv2.md                        # Kế hoạch triển khai tiêm lỗi & ghép cặp (TV2)
│   └── ban-giao-ghep.md                                  # Hướng dẫn chạy & cấu trúc bảng ghép IoU (TV2)
├── data/                                                 # Toàn bộ dữ liệu trung gian & bàn giao (không trùng lặp)
│   ├── splits/                                           # Phân vùng cố định theo session_id / video_id (TV1)
│   │   ├── splits_video_mapping.csv                      # Ánh xạ 10.001 ảnh -> split (4 tập) & fold (K=3)
│   │   └── splits_summary.json                           # Thống kê & cấu hình phân chia tập
│   ├── annotations/                                      # Nhãn gốc BDD100K 2D đã chuẩn hóa 10 lớp (TV1)
│   │   └── gt_annotations_10k.json
│   ├── predictions/                                      # Dự đoán OOF & Ensemble từ YOLOv8n (TV1 → TV2)
│   │   ├── predictions_clean_train_oof.json
│   │   ├── predictions_meta_train_ensemble.json
│   │   ├── predictions_val_ensemble.json
│   │   ├── predictions_test_ensemble.json
│   │   └── predictions_test_single_model_fold0.json      # Phục vụ Baseline 3 (confidence đơn mô hình)
│   ├── injected/                                         # Dữ liệu tiêm lỗi Bộ A (meta_train), Bộ V (val) & Bộ B (test) (TV2)
│   │   ├── meta_train_noisy.json
│   │   ├── meta_train_error_truth.json
│   │   ├── val_noisy.json
│   │   ├── val_error_truth.json
│   │   ├── test_noisy.json
│   │   └── test_error_truth.json
│   ├── matching/                                         # Bảng ghép IoU, overlay, đáp án và kiểm tra ngưỡng (TV2 → TV3/TV4/TV5)
│   │   ├── meta_train/                                   # candidates, targets, events, overlays, images, summary
│   │   ├── val/
│   │   ├── test/
│   │   ├── run_config.json
│   │   ├── overlay_examples.json
│   │   ├── val_threshold_report.json
│   │   ├── val_review_samples.json
│   │   └── unconfirmed_images.json
│   └── queue/                                            # Hàng đợi JSON đầu ra cho Web App đọc (TV3 → TV4)
├── models/                                               # Trọng số & chỉ số huấn luyện mô hình
│   ├── yolov8n/                                          # 3 mô hình YOLOv8n xoay vòng trên clean_train (TV1)
│   │   ├── yolov8n_fold0_best.pt
│   │   ├── yolov8n_fold1_best.pt
│   │   ├── yolov8n_fold2_best.pt
│   │   └── yolov8n_3fold_metrics.csv
│   └── lightgbm/                                         # Trọng số Meta-Ranker LightGBM & calibrator (TV3)
├── notebooks/                                            # Notebook huấn luyện & thử nghiệm trên Kaggle/Colab
│   └── tv1_bdd100k_split_and_train_yolov8n.ipynb         # Chia tập 10k ảnh, train 3-fold YOLOv8n & xuất OOF/Ensemble
├── src/                                                  # Mã nguồn Offline ML Pipeline (Python)
│   ├── injection/
│   │   └── inject_errors.py                              # Script tiêm lỗi tự động Bộ A & Bộ B (TV2)
│   ├── matching/                                         # Ghép cặp IoU, kiểm tra ngưỡng Val & unit tests (TV2)
│   │   ├── match.py
│   │   ├── test_match.py
│   │   └── analyze_val_thresholds.py
│   └── ranking/                                          # Đặc trưng Nhóm A/D, LightGBM, Noisy-OR & Impact Weight (TV3)
├── app/                                                  # Ứng dụng Web kiểm duyệt: FastAPI + React/Vite (TV4)
│   ├── README.md                                         # Hướng dẫn chạy server Backend & Frontend
│   ├── backend/                                          # FastAPI Server (đọc data/queue/, phục vụ data/images/)
│   │   ├── requirements.txt
│   │   ├── .env.example
│   │   └── app/
│   │       ├── main.py
│   │       ├── config.py
│   │       ├── schemas.py
│   │       ├── routers/
│   │       └── services/
│   └── frontend/                                         # React + Vite (src/ nằm gọn trong app/frontend/src/)
│       ├── package.json
│       ├── vite.config.js                                # Proxy /api và /images -> http://127.0.0.1:8000
│       ├── index.html
│       ├── .env.example
│       └── src/
│           ├── main.jsx
│           ├── App.jsx
│           ├── api/
│           ├── components/
│           ├── hooks/
│           └── styles/
└── results/                                              # Kết quả thực nghiệm, audit & báo cáo (TV5)
    └── pilot_logs/                                       # Log bấm giờ phiên kiểm duyệt Pilot
```

### Quy ước phân trách nhiệm theo thư mục

| Thư mục | Thành viên phụ trách | Nội dung |
| --- | --- | --- |
| `notebooks/`, `data/splits/`, `data/annotations/`, `data/predictions/`, `models/yolov8n/` | **TV1** | Chia tập 10k ảnh theo session, train 3-fold YOLOv8n, xuất OOF & Ensemble |
| `src/injection/`, `src/matching/`, `data/injected/`, `data/matching/` | **TV2** | Tiêm lỗi Bộ A/B, thuật toán ghép cặp IoU, mã lý do & overlay |
| `src/ranking/`, `models/lightgbm/`, `data/queue/` | **TV3** | Trích đặc trưng Nhóm A & D, huấn luyện LightGBM, calibration, Noisy-OR/Max & Impact Weight |
| `app/backend/`, `app/frontend/` | **TV4** | Ứng dụng web FastAPI + React (hàng đợi ưu tiên, overlay, phím tắt, Budget Slider, tổng kết phiên) |
| `results/` | **TV5** | Tập audit lỗi thật, log pilot (`results/pilot_logs/`), biểu đồ Recall@k, Lift Chart, bảng kinh tế & slide |

### Chạy nhanh các module đã có

- **TV1 (Kaggle GPU):** Upload [notebooks/tv1_bdd100k_split_and_train_yolov8n.ipynb](notebooks/tv1_bdd100k_split_and_train_yolov8n.ipynb), gắn dataset `solesensei/solesensei_bdd100k` và chạy toàn bộ để tái tạo `data/splits/`, `data/annotations/`, `data/predictions/` và `models/yolov8n/`.
- **TV2 (Tái tạo dữ liệu tiêm lỗi Bộ A & B):**
  ```bash
  python src/injection/inject_errors.py
  ```
- **TV2 (Kiểm thử, ghép cặp IoU & kiểm tra ngưỡng Val):**
  ```bash
  python -B src/matching/test_match.py
  python src/matching/match.py
  python src/matching/analyze_val_thresholds.py
  ```
- **TV4 (Chạy Web App FastAPI + React — xem chi tiết tại [app/README.md](app/README.md)):**
  ```bash
  # Terminal 1 — Backend (http://127.0.0.1:8000)
  cd app/backend
  pip install -r requirements.txt
  uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

  # Terminal 2 — Frontend (http://localhost:5173)
  cd app/frontend
  npm install
  npm run dev
  ```

## Tiêu chí nghiệm thu

1. Không có rò rỉ dữ liệu giữa các fold hoặc tập theo Video ID.
2. Test tập đủ 4 đường đối chứng trên cùng đồ thị Recall@k.
3. Audit ít nhất 200 ảnh có Cohen's Kappa và recall lỗi thật vượt 2 lần chọn ngẫu nhiên.
4. Giao diện nạp và hiển thị ảnh cùng box dưới 200 ms trong môi trường cục bộ.
5. Demo 3 phút chạy trơn, không phát sinh gián đoạn kỹ thuật.

## Thiết lập Git và GitHub

Repository được liên kết đến:

```text
https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant.git
```

Sau khi khởi tạo hoặc clone dự án, remote thường được đặt bằng:

```bash
git remote add origin https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant.git
git branch -M main
git push -u origin main
```
