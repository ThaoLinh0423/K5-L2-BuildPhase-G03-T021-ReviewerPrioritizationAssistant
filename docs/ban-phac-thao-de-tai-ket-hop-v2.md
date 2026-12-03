# BẢN PHÁC THẢO ĐỀ TÀI (PHIÊN BẢN 2)
## HÀNG ĐỢI KIỂM DUYỆT THÔNG MINH CHO NHÃN XE TỰ HÀNH
*(Reviewer Prioritization Assistant for BDD100K)*

> **Thông điệp duy nhất:** Một phần ba thời gian, bắt hai phần ba số lỗi, và lỗi nguy hiểm được xem trước.
> **Ba lời hứa:** *Đúng thứ tự* (xếp hạng) · *Đúng chỗ* (overlay + mã lý do) · *Đúng mức* (thanh ngân sách + ước lượng lỗi còn sót).

---

## 1. Bối cảnh, Vấn đề và Mục tiêu

### 1.1. Vấn đề thực tế
Trong các dự án gán nhãn lớn như BDD100K, phần lớn nhãn do annotator hoặc pre-label model tạo ra đã chính xác. Với tỷ lệ lỗi giả định 15%, cứ 100 ảnh reviewer mở ra thì 85 ảnh không có gì để sửa. Duyệt tuần tự 100% khung hình vì vậy lãng phí phần lớn giờ công vào ảnh sạch.

### 1.2. Người dùng và bức tranh trước/sau
* **Người dùng:** Linh, reviewer của một nhóm gán nhãn, mỗi ngày phải duyệt vài trăm ảnh, và trưởng nhóm kiểm duyệt cần quyết định "đủ giờ duyệt bao nhiêu ảnh".
* **Hiện tại:** Linh mở ảnh theo thứ tự tệp, mất 10 giây cho mỗi ảnh sạch và khoảng 30 giây cho mỗi ảnh có lỗi. Không có gì cho biết nên nhìn vào đâu, cũng không biết khi nào nên dừng.
* **Sau khi có công cụ:** Linh mở hàng đợi đã xếp theo rủi ro. Ảnh đầu tiên có sẵn khung đỏ "nghi thiếu người đi bộ" kèm mã `MISSING`. Linh xử lý bằng phím tắt, và thanh ngân sách cho biết đã bắt được bao nhiêu lỗi, ước tính còn sót bao nhiêu.

### 1.3. Định vị
Đây **không** phải "mô hình phát hiện lỗi nhãn", mà là **hàng đợi review thông minh**. Bản chất bài toán là xếp hạng (**Ranking**) với nhãn nhiễu. Ràng buộc thật của kiểm duyệt là số giờ reviewer, nên thứ tự hàng đợi quyết định bao nhiêu lỗi lọt vào số giờ đó.

### 1.4. Ba giả thuyết nghiên cứu
* **H1:** Kết hợp đa tín hiệu cho `Recall@20%` vượt chọn ngẫu nhiên và vượt xếp hạng bằng một tín hiệu đơn lẻ (confidence, độ phức tạp cảnh).
* **H2:** Hệ thống giải thích (mã lý do + overlay) giúp giảm thời gian review trung bình trên mỗi ảnh.
* **H3:** Trọng số an toàn (`Impact Weight`) giúp reviewer bắt các lỗi nghiêm trọng (người đi bộ, vật thể ở gần) sớm hơn.

### 1.5. KPI mục tiêu
| Chỉ số | Mục tiêu | Ghi chú |
| :--- | :--- | :--- |
| `Recall@20%` (lỗi tiêm) | 60% – 75% | Giới hạn trên, vì lỗi tiêm dễ hơn lỗi thật. |
| `Recall@20%` (lỗi thật, tập audit) | Gấp **≥ 2 lần** ngẫu nhiên (≥ 40%) | Mức tối thiểu chấp nhận được. |
| Thời gian tiết kiệm (tính theo công thức) | Khoảng **67% – 71%** | Chỉ thành lập khi đi kèm cột "lỗi còn sót" 25% – 40%. |
| Thời gian tiết kiệm (đo thực tế qua pilot) | Báo cáo trung vị và khoảng | Gọi là quan sát ban đầu, không khẳng định ý nghĩa thống kê. |

> **Lưu ý:** Duyệt 20% ảnh **không** cho cùng chất lượng với duyệt 100%. Đây là một **đánh đổi** giữa giờ công và số lỗi còn sót. Phần còn sót được ước lượng bằng cách lấy mẫu phần đuôi hàng đợi.

---

## 2. Chiến lược Dữ liệu: Phân chia Cố định kết hợp K-Fold Clean-Train

Dữ liệu được chia cố định theo Video ID để tránh rò rỉ. Clean-Train có thêm K-fold nội bộ để các mô hình không bao giờ dự đoán trên ảnh đã dùng để học.

```text
                        [ DỮ LIỆU BDD100K ]
                                 │
                   (Phân chia cố định theo Video ID)
   ┌──────────────┬──────────────┼──────────────┬──────────────┐
   ▼              ▼              ▼              ▼
[Clean-Train] [Meta-Train]    [ Val ]        [ Test ]
  (~50%)        (~25%)        (~10%)         (~15%)
   │              │              │              │
 K-Fold nội bộ    │              │              │
 (K = 3)          ▼              ▼              ▼
   │         Tiêm lỗi Bộ A   Hiệu chỉnh xác   Tiêm lỗi Bộ B
   ▼         (30–40% ảnh)    suất, siêu       + Audit 200–300
 Huấn luyện                  tham số          ảnh lỗi thật
 K model YOLOv8n
   │
   ├──▶ Dự đoán Out-of-Fold cho chính Clean-Train
   └──▶ Ensemble dự đoán cho Meta-Train, Val, Test
```

### Quy chuẩn các tập dữ liệu
1. **Clean-Train (~50%):** Huấn luyện K mô hình YOLOv8n xoay vòng theo K fold video, xuất dự đoán out-of-fold cho chính nó, và tạo ensemble dự đoán cho các tập còn lại.
2. **Meta-Train (~25%):** Dành riêng để huấn luyện Meta-Ranker. Được tiêm lỗi Bộ A vào 30–40% số ảnh.
3. **Val (~10%):** Hiệu chỉnh xác suất (calibration) và tinh chỉnh siêu tham số.
4. **Test (~15%):** Đánh giá độc lập cuối cùng, với Bộ tiêm B và tập Audit lỗi thật.

### Phạm vi giai đoạn 1
* Dùng **tập con khoảng 10 nghìn ảnh**, **YOLOv8n**, **K = 3**.
* K-fold OOF trên toàn bộ Clean-Train thuộc giai đoạn 3.
* Out-of-fold **giảm** nguy cơ mô hình "đồng ý" với nhãn chỉ vì đã học thuộc ảnh đó. Nó **không loại bỏ** lỗi có hệ thống (ví dụ luôn bỏ sót vật nhỏ ở xa), và đây là một giới hạn đã biết.

---

## 3. Phân loại Lỗi (Taxonomy) và Cơ chế Tiêm Lỗi

Nhãn gốc BDD100K được coi là **tham chiếu có nhiễu**, không phải chuẩn tuyệt đối. Vì vậy kết luận cuối cùng dựa trên tập audit lỗi thật.

### 3.1. Bốn mã lỗi của giai đoạn 1
* **`MISSING`:** Có vật thể nhưng không có nhãn (xóa 10–20% box, tập trung vật nhỏ/bị che).
* **`EXTRA`:** Có nhãn nhưng không có vật thể (thêm box rác hoặc box trùng lặp).
* **`CLASS`:** Sai tên lớp (đổi các cặp dễ nhầm: `car` ↔ `truck`, `person` ↔ `rider`, `bus` ↔ `truck`).
* **`LOOSE`:** Sai lệch hình học (box bị tịnh tiến, co giãn, quá rộng hoặc quá chật).

> **Mở rộng (giai đoạn 3): `TEMPORAL`** (vật thể nhấp nháy, đứt quãng giữa các frame). Cần đối chiếu lại tài liệu BDD100K, vì tập detection chỉ có một khung hình cho mỗi video. TEMPORAL và đặc trưng chuỗi thời gian chỉ làm được trên tập con tracking (MOT), và có thể tái dùng công cụ soát ID tracking nếu đã có.

### 3.2. Hai tầng kiểm chứng
* **Tập tiêm lỗi (Bộ A cho Meta-Train, Bộ B cho Test):** Khác nhau về phân phối và tham số để mô hình không học thuộc quy luật của script tiêm. Số trên tập này chỉ là **giới hạn trên**.
* **Tập Audit lỗi thật (200–300 ảnh):** Lấy mẫu phân tầng theo điểm rủi ro (đầu, giữa, đuôi hàng đợi). Hai reviewer kiểm tra độc lập và báo cáo độ đồng thuận (Cohen's kappa). Đây là **bằng chứng chính** của đề tài.
* **Quy tắc báo cáo:** Luôn đặt hai cột số (lỗi tiêm, lỗi thật) cạnh nhau, không gộp. Khoảng cách giữa hai cột là một phát hiện, không phải điểm yếu cần giấu.

---

## 4. Quy trình Xử lý 2 Tầng (Box-level → Image-level)

Quy trình 2 tầng giúp vừa chấm điểm vừa khoanh vùng được vị trí lỗi để vẽ overlay.

```text
[ Khung hình & Nhãn hiện tại ]
              │
              ▼
    [ Ensemble YOLOv8n ×3 ] ──▶ Dự đoán Box, Lớp, Confidence
              │
              ▼
   [ Ghép cặp IoU & Trích xuất Đặc trưng Mức Box ]
   • Nhóm A: Bất đồng nhãn vs. ensemble (IoU, lệch lớp, box thừa/thiếu, phương sai ensemble)
   • Nhóm D: Hình học (tỷ lệ khung hình, kích thước bất thường)
   • (Nếu dư giờ) Nhóm C: Bối cảnh (độ sáng/tối, độ mờ, mật độ vật thể)
              │
              ▼
   [ TẦNG 1: Meta-Ranker mức box (LightGBM) ]
   Dự đoán P(lỗi) cho từng box
              │
              ▼
   [ TẦNG 2: Tổng hợp lên mức ảnh ]
   Noisy-OR hoặc Max trên các box, có tùy chọn Impact Weight
              │
              ▼
   [ Hàng đợi ưu tiên + Mã lý do (theo luật) + Overlay ]
              │
              ▼
   [ Giao diện kiểm duyệt: xác nhận / sửa / bỏ qua, có bấm giờ ]
```

### 4.1. Mã lý do sinh trực tiếp từ kết quả ghép cặp IoU
| Tình huống ghép cặp | Mã lý do | Màu overlay |
| :--- | :--- | :--- |
| Mô hình dự đoán nhưng không có nhãn | `MISSING` | Đỏ |
| Có nhãn nhưng không có dự đoán tương ứng | `EXTRA` | Xám/Cam |
| Box khớp vị trí nhưng lệch lớp | `CLASS` | Vàng |
| Box khớp lớp nhưng IoU thấp | `LOOSE` | Tím |
| Nhãn hiện tại, không nghi lỗi | — | Xanh |

SHAP không dùng để sinh mã lý do. SHAP giải thích đặc trưng chứ không trả ra loại lỗi, nên chỉ dùng ở giai đoạn 3 để phân tích sâu.

### 4.2. Trọng số an toàn (`Impact Weight`)
Khi không có độ sâu, "vật thể ở gần" được xấp xỉ bằng kích thước và vị trí box:

$$\text{impact} = w_{\text{lớp}} \cdot \left(0{,}5 + 0{,}5 \cdot \text{gần}\right), \qquad \text{gần} = f(\text{diện tích box},\ y_{\text{đáy}} / H)$$

| Nhóm lớp | `w_lớp` (đề xuất ban đầu) |
| :--- | :---: |
| `person`, `rider` | 3,0 |
| `bicycle`, `motorcycle` | 2,0 |
| `car`, `bus`, `truck` | 1,5 |
| Các lớp còn lại | 1,0 |

Bảng trọng số được tinh chỉnh trên tập Val. Vì nhân `impact` có thể làm `Recall@20%` giảm, hệ thống có **hai chế độ xếp hạng**:
* **Chế độ chuẩn:** Chỉ dùng `P(lỗi)`, đo bằng recall thường (H1).
* **Chế độ an toàn:** `P(lỗi) × impact`, đo bằng recall có trọng số nghiêm trọng (H3).

---

## 5. Khung Đánh giá Hiệu năng và Mô hình Kinh tế

### 5.1. Mốc đối chứng (Baselines)
* **Baseline 1:** Ngẫu nhiên (đường chéo đối chứng).
* **Baseline 2:** Sắp xếp theo độ phức tạp của cảnh (độ tối, mật độ vật thể).
* **Baseline 3:** Sắp xếp theo confidence của mô hình tham chiếu đơn lẻ.
* **Ablation:** Bật/tắt 2–3 nhóm đặc trưng (A, D, C) để chứng minh đóng góp của từng nhóm.

### 5.2. Bộ chỉ số
| Chỉ số | Giả thuyết | Cách đọc |
| :--- | :---: | :--- |
| Đường cong `Recall@k`, 4 đường | H1 | Mô hình đầy đủ so với 3 baseline, đọc tại k = 10%, 20%, 30%. |
| Lift so với ngẫu nhiên tại 20% | H1 | KPI 60–75% tương đương 3–3,75 lần. Mức tối thiểu trên audit: 2 lần. |
| Recall có trọng số nghiêm trọng | H3 | Mỗi lỗi nhân trọng số lớp và khoảng cách, so sánh bật/tắt impact. |
| Thứ hạng trung vị của lỗi người đi bộ | H3 | Lỗi nghiêm trọng xuất hiện sớm hơn bao nhiêu vị trí. |
| Thời gian trung vị mỗi ảnh, hai chế độ | H2 | Từ pilot thiết kế chéo, báo cáo trung vị và khoảng. |
| **Explanation Precision** | H2 | Trên tập audit: tỷ lệ mã lý do hiển thị trùng loại lỗi reviewer xác nhận. |
| Hai cột số: lỗi tiêm và lỗi thật | Tất cả | Không gộp. Khoảng cách giữa hai cột là một kết quả. |

### 5.3. Mô hình giải tích (đã tính lại)
$$T_{\text{full}} = N \cdot \left[ (1 - p) \cdot t_c + p \cdot t_e \right]$$
$$T_{\text{prior}} = k \cdot N \cdot \left[ (1 - \pi_k) \cdot t_c + \pi_k \cdot t_e \right], \qquad \pi_k = \frac{\text{Recall}@k \cdot p}{k}$$

Tham số ví dụ: $p = 15\%$, $t_c = 10\text{s}$, $t_e = 30\text{s}$, $k = 20\%$, nên $T_{\text{full}} = 13N$ giây.

| Recall@20% | $\pi_k$ | $T_{\text{prior}}$ (giây) | Thời gian tiết kiệm | Lỗi còn sót |
| :---: | :---: | :---: | :---: | :---: |
| 60% | 45% | 3,8N | ≈ 71% | 40% |
| 70% | 52,5% | 4,1N | ≈ 68% | 30% |
| 75% | 56% | 4,25N | ≈ 67% | 25% |

* Cột "lỗi còn sót" **phải luôn đi cùng** cột tiết kiệm.
* Recall càng cao thì mức tiết kiệm giảm nhẹ, vì ảnh lỗi tốn nhiều thời gian sửa hơn ảnh sạch.
* Các con số trên là kết quả tính từ tham số giả định. Con số cuối cùng phải thay bằng kết quả đo thật từ pilot.

### 5.4. Pilot người thật
* 2–3 reviewer, mỗi người làm **cả hai chế độ** (tuần tự và hàng đợi ưu tiên có overlay), **đảo thứ tự** giữa các người để tránh hiệu ứng quen tay.
* Ghi nhận thời gian bấm xác nhận/sửa lỗi, báo cáo **trung vị và khoảng**.
* Gọi đây là **quan sát ban đầu**, vì mẫu quá nhỏ cho kết luận thống kê.

---

## 6. Giao diện và Kịch bản Demo

Giao diện là phần người chấm nhìn thấy và nhớ nhất. **Chốt một công nghệ ngay ngày 1** và dựng khung bằng dữ liệu giả, song song với việc huấn luyện mô hình.

| Thành phần | Yêu cầu |
| :--- | :--- |
| **Hàng đợi** | Danh sách ảnh theo điểm rủi ro, mỗi dòng có điểm, nhãn mã lý do và mức nghiêm trọng. |
| **Khung ảnh** | Overlay nhiều màu như mục 4.1, box nghi lỗi tự phóng to khi mở ảnh. |
| **Thao tác** | Phím tắt xác nhận/sửa/bỏ qua, tự chuyển ảnh kế tiếp, hoàn tác một bước. |
| **Tốc độ** | Tải sẵn 3 ảnh kế tiếp, chuyển ảnh dưới 200 ms, **không suy luận trực tiếp**: điểm và overlay được tính trước. |
| **Thanh ngân sách** | Kéo tỷ lệ ảnh sẽ duyệt, hiển thị số lỗi ước tính bắt được, lỗi còn sót và thời gian. |
| **Tiến độ** | Số lỗi đã bắt, ước tính lỗi còn lại, thời gian đã dùng. |
| **Tổng kết phiên** | So sánh với duyệt tuần tự: thời gian, số lỗi, lỗi nghiêm trọng bắt sớm. |

### Kịch bản demo 3 phút
| Thời điểm | Nội dung |
| :---: | :--- |
| 0:00 | Chế độ tuần tự, lướt 5 ảnh liên tiếp không có lỗi. Nêu vấn đề. |
| 0:30 | Chuyển sang hàng đợi ưu tiên. Ảnh đầu tiên: thiếu nhãn người đi bộ, box đỏ, mã `MISSING`. |
| 1:00 | Xử lý nhanh 4–5 ảnh bằng phím tắt, mỗi ảnh một loại lỗi khác nhau. |
| 1:45 | Kéo thanh ngân sách từ 10% đến 30%, đọc số lỗi ước tính bắt được. |
| 2:15 | Màn tổng kết phiên: so sánh với duyệt tuần tự. |
| 2:40 | Một slide giới hạn và lộ trình giai đoạn 3. |

*Chuẩn bị dự phòng:* tính trước toàn bộ điểm và overlay, giao diện chỉ đọc tệp kết quả, và có sẵn video demo.

---

## 7. Lộ trình Thực hiện: 3 Giai đoạn

### Giai đoạn 1 (ngày 1–5): Bản chạy thông từ đầu đến cuối
* Tập con ~10 nghìn ảnh, chia 4 tập theo Video ID, K-fold K = 3.
* Viết script tiêm lỗi (Bộ A, Bộ B) cho 4 mã lỗi.
* Huấn luyện YOLOv8n ×3, xuất OOF và ensemble.
* Đặc trưng nhóm A + D, baseline ngẫu nhiên và heuristic, LightGBM mức box, gộp điểm lên mức ảnh.
* Mã lý do theo luật, giao diện hàng đợi + overlay + phím tắt, đường cong recall so với 3 baseline.
* **Mốc cuối ngày 5:** demo chạy trọn một phiên review trên dữ liệu thật.

### Giai đoạn 2 (ngày 6–10): Bằng chứng và độ hoàn thiện
* Impact Weight (bảng trọng số), tinh chỉnh trên Val.
* Audit 200–300 ảnh lỗi thật (chạy song song với hoàn thiện giao diện).
* Pilot bấm giờ thiết kế chéo.
* Thanh ngân sách review, màn tổng kết phiên, ablation 2–3 nhóm đặc trưng.
* Slide và diễn tập demo (hai ngày cuối chỉ dành cho pilot và diễn tập).

### Giai đoạn 3 (sau cuộc thi): Cải thiện mô hình
* `TEMPORAL` và đặc trưng chuỗi thời gian trên tập tracking.
* Embedding và TTA (nhóm B, E), nhóm C nếu chưa kịp.
* K-fold OOF toàn bộ Clean-Train.
* Vòng phản hồi: dùng thao tác của reviewer để huấn luyện lại mô hình.
* SHAP cho phân tích sâu.
* Trình bày như lộ trình, không cam kết số.

---

## 8. Ba Điểm Nhấn Khi Báo Cáo

1. **Đặt đúng bài toán:** Đây là bài toán xếp hạng gắn với ngân sách giờ công, nên mỗi chỉ số kỹ thuật đều quy đổi được ra thời gian và số lỗi còn sót.
2. **Chứng minh có kiểm soát:** Ba giả thuyết, ba baseline, hai tầng kiểm chứng (lỗi tiêm và lỗi thật), và các giới hạn được nêu rõ thay vì giấu đi.
3. **Một công cụ chạy được:** Hàng đợi, overlay, mã lý do, thanh ngân sách và tổng kết phiên tạo thành một màn demo 3 phút kết thúc bằng con số giờ công đo thật.

---

## Phụ lục A. Sáu nhóm đặc trưng (đầy đủ, triển khai theo giai đoạn)

| Nhóm | Nội dung | Giai đoạn |
| :---: | :--- | :---: |
| **A** | Bất đồng nhãn vs. ensemble: IoU, lệch lớp, box thừa/thiếu, phương sai ensemble | 1 |
| **D** | Hình học: tỷ lệ khung hình dị thường, kích thước bất thường | 1 |
| **C** | Bối cảnh: độ sáng/tối, độ mờ, thời tiết, mật độ vật thể | 1–2 (nếu dư giờ) |
| **B** | Độ bất định: phương sai TTA, entropy phân phối lớp | 3 |
| **E** | Khoảng cách embedding | 3 |
| **F** | Tính nhất quán chuỗi thời gian (cần tập tracking) | 3 |

## Phụ lục B. Chi tiết kỹ thuật chia tập
Sơ đồ K-fold nội bộ, cơ chế OOF và việc tách Bộ tiêm A/B được mô tả ở mục 2 và 3. Khi mở rộng giai đoạn 3 lên toàn bộ Clean-Train, tăng K lên 5 nếu tài nguyên GPU cho phép.
