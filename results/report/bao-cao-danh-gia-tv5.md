# Báo cáo Đánh giá Hiệu năng, Thẩm định & Phân tích Kinh tế (TV5)
## Dự án: Hàng đợi Kiểm duyệt Thông minh cho Nhãn Xe Tự Hành — BDD100K (50k)

> **Thông điệp cốt lõi:** Một phần ba thời gian, bắt hai phần ba số lỗi, và các lỗi nguy hiểm được xem trước.
>
> **Quy tắc khoa học hai cột:** Toàn bộ số liệu định lượng dưới đây trên tập Test Bộ B là **cột Lỗi tiêm (giới hạn trên)**. Cột **Lỗi thật (Audit 250 ảnh)** và **Pilot bấm giờ người thật** được tách riêng tuyệt đối và tự động cập nhật sau khi hoàn thành phiên kiểm định người thật bằng bộ công cụ trong `src/evaluation/`.

---

## 1. Xác minh Tính toàn vẹn Dữ liệu (Zero Data Leakage)

Kiểm tra chéo trên tệp ánh xạ phân chia `data/splits/splits_video_mapping.csv` (50.000 ảnh BDD100K, 5 phân vùng theo `session_id`):

| Phân vùng | Số session độc lập | Số ảnh | Trùng lặp session với tập khác |
| :--- | ---: | ---: | :---: |
| `clean_train` (3 fold) | 12.775 | 22.557 | **0** |
| `yolo_test` | 2.097 | 5.001 | **0** |
| `meta_train` (Tiêm Bộ A) | 6.386 | 11.245 | **0** |
| `val` (Hiệu chỉnh) | 2.554 | 4.542 | **0** |
| **`test` (Tiêm Bộ B — Đánh giá độc lập)** | **3.827** | **6.655** | **0** |

- **Kết luận nghiệm thu #1:** Đạt **0 rò rỉ dữ liệu** (`zero_leakage = true`).
- Tập Test độc lập gồm **6.655 ảnh** (172.971 candidate boxes), trong đó **1.996 ảnh có lỗi tiêm Bộ B** (29,99%) với tổng cộng **4.035 sự kiện lỗi** (`MISSING`: 2.164, `CLASS`: 734, `LOOSE`: 666, `EXTRA`: 471).

---

## 2. Kiểm chứng Giả thuyết H1: So sánh 4 đường đối chứng trên Tập Test (Bộ B)

So sánh mô hình **LightGBM V7.4 Tail Risk** (`data/queue/test_risk.json`) với 3 đường cơ sở:
- **Baseline 1 (Random):** Đường chéo lý thuyết (kiểm chứng bằng 200 lượt Monte Carlo, seed=42: `19,95% ± 1,06%` tại `k=20%`).
- **Baseline 2 (Scene Complexity):** Xếp hạng chỉ dùng metadata cảnh (mật độ box + ban đêm/hoàng hôn + thời tiết xấu mưa/tuyết/sương mù).
- **Baseline 3 (Single-Model Confidence — Fold 0):** Xếp hạng bằng tổng độ bất định `sum(1 - conf)` của mô hình tham chiếu đơn lẻ `yolov8s_da` fold 0 (`predictions_test_single_model_fold0.json`).

### Bảng 1: Recall@k và Lift@20% (Tách riêng Mức sự kiện lỗi & Mức ảnh lỗi)

| Phương pháp | Event Recall@10% | Event Recall@20% | Event Recall@30% | Event Lift@20% | Image Recall@20% | Image Lift@20% |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **LightGBM V7.4 (Chế độ chuẩn — Risk)** | **39,75%** | **60,02%** | **72,07%** | **3,00×** | **49,65%** | **2,48×** |
| LightGBM V7.4 (Chế độ an toàn — Safety) | 35,86% | 57,05% | 71,33% | 2,85× | 45,74% | 2,29× |
| Baseline 3: Single-Model Conf (Fold 0) | 12,99% | 24,61% | 36,88% | 1,23× | 19,94% | 1,00× |
| Baseline 2: Scene Complexity | 9,27% | 19,50% | 30,31% | 0,98× | 18,89% | 0,94× |
| Baseline 1: Random (Lý thuyết) | 10,00% | 20,00% | 30,00% | 1,00× | 20,00% | 1,00× |

- **Kết luận H1:** Mô hình đa tín hiệu **LightGBM V7.4 (Risk)** đạt **Event Recall@20% = 60,02% (Lift = 3,00×)**, **đạt ngưỡng KPI mục tiêu 60%–75%** trên tập Test độc lập, vượt Baseline mạnh nhất (Single-Model Conf Fold 0) tới **+35,41 điểm phần trăm** và vượt ngẫu nhiên **3,00 lần**.

Biểu đồ chi tiết:
- `results/evaluation/charts/recall_at_k_4curves.png`
- `results/evaluation/charts/lift_chart.png`

### Bảng 2: Recall@20% theo từng loại lỗi (Chế độ Risk vs. Safety vs. Baseline 3)

| Loại lỗi | Số sự kiện trên Test | Risk Recall@10% | Risk Recall@20% | Risk Recall@30% | Safety Recall@20% | Baseline 3 Recall@20% |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `EXTRA` (nhãn thừa) | 471 | 43,31% | **68,58%** | 80,47% | 67,30% | 21,02% |
| `MISSING` (thiếu nhãn) | 2.164 | 49,54% | **68,16%** | 78,42% | 65,30% | 28,14% |
| `CLASS` (sai lớp) | 734 | 25,89% | **47,41%** | 65,26% | 42,37% | 20,44% |
| `LOOSE` (lệch khung) | 666 | 20,72% | **41,44%** | 53,00% | 39,19% | 20,27% |

Biểu đồ chi tiết: `results/evaluation/charts/error_type_recall.png`.

---

## 3. Kiểm chứng Giả thuyết H3: Trọng số An toàn (`Impact Weight`)

So sánh `data/queue/test_risk.json` (chỉ dùng xác suất lỗi) với `data/queue/test_safety.json` (áp dụng `impact = w_class × (0.5 + 0.5 × near)`, trong đó `person` và `rider` có trọng số `3.0`). Trên tập Test có **336 sự kiện lỗi thuộc lớp nguy hiểm (`person`: 330, `rider`: 6)**, gồm **9 lỗi nguy hiểm ở rất gần (`near >= 0.45`)**.

### Bảng 3: So sánh Chế độ Chuẩn (Risk) vs. Chế độ An toàn (Safety)

| Chỉ số H3 | Chế độ chuẩn (Risk) | Chế độ an toàn (Safety) | Chênh lệch (Safety − Risk) |
| :--- | ---: | ---: | ---: |
| Event Recall@20% (toàn bộ 4.035 lỗi) | 60,02% | 57,05% | −2,97 đpt *(đánh đổi có kiểm soát)* |
| Severity-Weighted Recall@20% (công thức TV3) | 59,97% | **60,08%** | **+0,11 đpt** |
| Severity-Weighted Recall@30% (công thức TV3) | 71,89% | **73,26%** | **+1,37 đpt** |
| **Recall@10% lỗi `person`/`rider` (n=336)** | 39,29% | **60,71%** | **+21,43 đpt** |
| **Recall@20% lỗi `person`/`rider` (n=336)** | 58,33% | **75,60%** | **+17,26 đpt** |
| **Recall@20% lỗi `person`/`rider` ở gần (n=9)** | 33,33% | **77,78%** | **+44,44 đpt** |
| **Thứ hạng trung vị lỗi `person`/`rider`** *(nhỏ hơn là tốt hơn)* | Hạng 1.049,5 | **Hạng 380,0** | **Sớm hơn 669,5 vị trí** |
| **Thứ hạng trung vị lỗi `person`/`rider` ở gần** | Hạng 1.575,0 | **Hạng 323,0** | **Sớm hơn 1.252,0 vị trí** |

- **Kết luận H3:** Chế độ an toàn đưa lỗi người đi bộ / người lái xe máy lên **sớm hơn trung vị 669,5 ảnh** (và lỗi ở gần lên **sớm hơn 1.252 ảnh**), tăng tỷ lệ bắt lỗi `person`/`rider` trong Top 20% từ **58,33% lên 75,60%**, trong khi chỉ đánh đổi 2,97 đpt Recall tổng thể.

Biểu đồ chi tiết: `results/evaluation/charts/safety_vs_risk_h3.png`.

---

## 4. Kiểm chứng Giả thuyết H2: Explanation Precision & Pilot Bấm giờ

### 4.1. Explanation Precision trên tập Test (Lỗi tiêm — Top 20%, ngưỡng box `p >= 0.50`)
Trong 1.414 box nghi vấn được hệ thống đánh dấu (`p >= 0.50`) ở Top 20% ảnh Test, có **1.030 box khớp trực tiếp với lỗi tiêm thật (IoU ≥ 0,30)**, trong đó **1.007/1.030 box có mã lý do trùng khớp chính xác loại lỗi**:
- **Explanation Precision tổng thể (lỗi tiêm): `97,77%`** (`CLASS`: 99,53%, `MISSING`: 99,45%, `LOOSE`: 96,58%, `EXTRA`: 95,18%).
- **Box Precision tại ngưỡng `p >= 0.50`:** `72,84%` (1.030/1.414).

### 4.2. Thử nghiệm Pilot Người thật (Thiết kế chéo 3 Reviewer)
- Bộ thiết kế thí nghiệm đã dựng hoàn chỉnh tại `results/pilot_logs/pilot_protocol.md` và `results/pilot_logs/pilot_assignment.json` (2 lô 30 ảnh cân bằng, tách biệt, đảo thứ tự `SEQUENTIAL` blind vs. `PRIORITY` overlay + phím tắt cho R1, R2, R3).
- **Trạng thái:** `[CHỜ DỮ LIỆU LOG THẬT]` — Sau khi 3 reviewer hoàn thành trên web của TV4 và xuất CSV từ `GET /api/v1/review-sessions/{id}/export/logs`, chạy:
  ```powershell
  python src/evaluation/evaluate_pilot.py --manifest results/pilot_logs/pilot_manifest.csv
  ```
  để tự động cập nhật trung vị, IQR, khoảng thời gian ($t_c$, $t_e$) và biểu đồ `results/pilot_logs/charts/pilot_timing_h2.png`.

---

## 5. Thẩm định Lỗi Thật (Audit 250 Ảnh) & Bảng Hai Cột Bắt buộc

- Mẫu phân tầng **250 ảnh** từ 6.655 ảnh Test đã được trích xuất tất định (`seed=2026`) tại `results/audit/audit_sample_250.json`:
  - `head_top20`: **100 / 1.331 ảnh** (trọng số HT = 13,31)
  - `mid_20_50`: **75 / 1.997 ảnh** (trọng số HT = 26,63)
  - `tail_50_100`: **75 / 3.327 ảnh** (trọng số HT = 44,36)
- Hai bảng chấm mù độc lập (`audit_reviewer_tv5_template.csv`, `audit_reviewer_tv1_template.csv`) đã ẩn toàn bộ điểm rủi ro và gợi ý mô hình.

### Bảng 4: So sánh Hai Cột Tách biệt — Lỗi Tiêm (Bộ B) vs. Lỗi Thật (Audit 250 ảnh)

| Chỉ số | Cột 1: Lỗi tiêm (Test Bộ B — Giới hạn trên) | Cột 2: Lỗi thật (Audit 250 ảnh — Bằng chứng chính) |
| :--- | ---: | :---: |
| Số ảnh đánh giá | 6.655 | 250 *(phân tầng HT đại diện 6.655)* |
| Cohen's Kappa (TV5 vs. TV1) | *N/A (nhãn tiêm)* | `[CẬP NHẬT SAU AUDIT]` |
| Event Recall@20% | **60,02%** (Lift 3,00×) | `[CẬP NHẬT SAU AUDIT]` |
| Image Recall@20% | **49,65%** (Lift 2,48×) | `[CẬP NHẬT SAU AUDIT]` *(KPI: ≥ 40%, Lift ≥ 2×)* |
| Explanation Precision | **97,77%** | `[CẬP NHẬT SAU AUDIT]` |
| Tỷ lệ lỗi còn sót ngoài Top 20% | **39,98%** *(mức sự kiện)* | `[CẬP NHẬT SAU AUDIT]` |

Sau khi TV5 và TV1 hoàn thành rà soát, chạy lệnh sau để tự động điền toàn bộ Cột 2 và sinh biểu đồ `results/audit/charts/injected_vs_real_recall.png`:
```powershell
python src/evaluation/evaluate_audit.py `
    --tv5 results/audit/audit_reviewer_tv5.csv `
    --tv1 results/audit/audit_reviewer_tv1.csv `
    --consensus results/audit/audit_consensus.csv
```

---

## 6. Phân tích Kinh tế (Thời gian tiết kiệm đi kèm Lỗi còn sót)

Áp dụng mô hình giải tích ($t_c = 10\text{s}$/ảnh sạch, $t_e = 30\text{s}$/ảnh lỗi, $N = 1.000$ ảnh):
$$T_{\text{full}} = N[(1-p)t_c + p t_e], \qquad \pi_k = \min\!\left(1, \frac{\text{Recall}@k \cdot p}{k}\right), \qquad T_{\text{prior}} = k N [(1-\pi_k)t_c + \pi_k t_e]$$

### Bảng 5: Đánh đổi Giờ công vs. Lỗi còn sót (Theo Event Recall@k trên Test Bộ B)

| Ngân sách duyệt $k$ | Recall@k | Lift | Kịch bản thực tế ($p=15\%$, $T_{\text{full}}=13.000\text{s}$) | Thời gian tiết kiệm ($p=15\%$) | Thời gian tiết kiệm ($p=30\%$ Test) | **Lỗi còn sót ($1-\text{Recall}@k$)** |
| :---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **10%** | 39,75% | 3,98× | 2.193 s / 1.000 ảnh | **83,1%** | 81,2% | **60,2%** |
| **20%** | **60,02%** | **3,00×** | **3.801 s / 1.000 ảnh** | **70,8%** | **65,0%** | **40,0%** |
| **30%** | **72,07%** | **2,40×** | **5.162 s / 1.000 ảnh** | **60,3%** | **54,2%** | **27,9%** |
| **50%** | 85,90% | 1,72× | 7.577 s / 1.000 ảnh | 41,7% | 36,5% | **14,1%** |
| **100%** | 100,00% | 1,00× | 13.000 s / 1.000 ảnh | 0,0% | 0,0% | **0,0%** |

- Tại **ngân sách $k = 20\%$** ($p=15\%$): tiết kiệm **70,8% thời gian** (đạt vùng mục tiêu 67%–71%), đi kèm **40,0% lỗi còn sót**.
- Tại **ngân sách $k = 30\%$** ($p=15\%$): dùng **~1/3 ngân sách ảnh**, tiết kiệm **60,3% thời gian**, bắt được **72,1% số lỗi** (hơn 2/3 số lỗi) với **27,9% lỗi còn sót**.
- Biểu đồ chi tiết: `results/evaluation/charts/economic_tradeoff.png`. *(Khi có $t_c, t_e$ đo thật từ Pilot, `evaluate_pilot.py` sẽ tự động sinh bảng kinh tế thực nghiệm tại `results/pilot_logs/pilot_economic_table.csv`.)*

---

## 7. Giới hạn Đã biết & Lộ trình Giai đoạn 3

1. **Lỗi hệ thống của Ensemble:** Mô hình tham chiếu `yolov8s_da` vẫn có thể cùng bỏ sót vật thể quá nhỏ hoặc bị che khuất nặng ở xa; `LOOSE` (41,44%) và `CLASS` (47,41%) khó xếp hạng hơn `MISSING` (68,16%) và `EXTRA` (68,58%).
2. **Đánh đổi ngân sách:** Duyệt 20%–30% ảnh không tương đương duyệt 100%; cần luôn công bố tỷ lệ lỗi còn sót ước lượng từ phần đuôi.
3. **Lộ trình Giai đoạn 3:** Bổ sung `TEMPORAL` trên tập tracking (MOT), đặc trưng TTA/Embedding (nhóm B, E), vòng phản hồi chủ động (active feedback loop) từ thao tác reviewer trên web, và phân tích SHAP sâu.
