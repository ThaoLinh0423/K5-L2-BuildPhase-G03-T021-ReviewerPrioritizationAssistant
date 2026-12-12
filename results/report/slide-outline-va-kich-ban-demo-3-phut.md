# Dàn ý Bộ Slide Báo cáo (12 Slide) & Kịch bản Demo 3 Phút (TV5)

> **3 Điểm nhấn xuyên suốt khi trình bày:**
> 1. **Đặt đúng bài toán:** Xếp hạng gắn ngân sách giờ công — mọi chỉ số kỹ thuật đều quy đổi ra *giờ công tiết kiệm* đi kèm *lỗi còn sót*.
> 2. **Chứng minh có kiểm soát:** 3 giả thuyết (H1, H2, H3), 3 baseline, 0 rò rỉ dữ liệu, tách riêng 2 cột lỗi tiêm vs. lỗi thật.
> 3. **Công cụ chạy thật:** Hàng đợi + overlay nhiều màu + phím tắt + thanh ngân sách + tổng kết phiên demo mượt trong 3 phút.

---

## Phần A — Dàn ý Chi tiết 12 Slide

| Slide | Tiêu đề | Nội dung chính & Số liệu thật | Biểu đồ / Minh họa đính kèm |
| :---: | :--- | :--- | :--- |
| **1** | **Trang bìa** | *Reviewer Prioritization Assistant* — Hàng đợi kiểm duyệt thông minh cho nhãn xe tự hành (BDD100K 50k). Tagline: *"Một phần ba thời gian, bắt hai phần ba số lỗi, và lỗi nguy hiểm được xem trước."* | Ảnh chụp màn hình giao diện web |
| **2** | **Vấn đề & Định vị** | Với 85% ảnh sạch, duyệt tuần tự lãng phí giờ công (10s/ảnh sạch, 30s/ảnh lỗi). Bài toán thực tế là **Ranking dưới ràng buộc ngân sách giờ reviewer**, không thay thế người duyệt. | Bức tranh Trước vs. Sau của reviewer |
| **3** | **Ba Giả thuyết & KPI** | **H1** (đa tín hiệu vượt 3 baseline), **H2** (overlay + mã lý do giảm thời gian duyệt), **H3** (trọng số an toàn đẩy lỗi người đi bộ lên sớm). KPI: Lỗi tiêm 60–75%, Lỗi thật ≥ 2× random. | Bảng H1–H3 & KPI |
| **4** | **Chiến lược Dữ liệu 50k & Zero Leakage** | 50.000 ảnh BDD100K chia cố định theo `session_id`: `clean_train` (22.557), `yolo_test` (5.001), `meta_train` (11.245 — Bộ A), `val` (4.542), `test` (6.655 — Bộ B). Xác minh **0 session trùng lặp**. | Sơ đồ 5 phân vùng + bảng kiểm tra leakage |
| **5** | **Kiến trúc 2 Tầng (Box → Image)** | Tầng 1: Ensemble 3× `yolov8s_da` + IoU Matching + LightGBM V7.4 (140 đặc trưng) chấm xác suất từng box. Tầng 2: Tail-Risk tổng hợp mức ảnh + `Impact Weight` + 4 mã lý do (`MISSING`, `EXTRA`, `CLASS`, `LOOSE`). | Sơ đồ pipeline + bảng màu overlay |
| **6** | **Kết quả H1: Recall@k & Lift (Test 6.655 ảnh)** | **LightGBM V7.4 (Risk):** Event `Recall@20% = 60,02%` (**Lift = 3,00×**, đạt KPI), `Recall@30% = 72,07%`. Vượt Single-Model Conf (`24,61%`), Scene Complexity (`19,50%`), Random (`20,00%`). | `results/evaluation/charts/recall_at_k_4curves.png` & `lift_chart.png` |
| **7** | **Phân tích theo Loại lỗi & Explanation Precision** | `EXTRA` 68,58%, `MISSING` 68,16%, `CLASS` 47,41%, `LOOSE` 41,44%. Mã lý do đạt **Explanation Precision = 97,77%** (1.007/1.030 box khớp trong Top 20%, `p >= 0.5`). | `results/evaluation/charts/error_type_recall.png` |
| **8** | **Kết quả H3: Trọng số An toàn (Risk vs. Safety)** | Lỗi `person`/`rider` (n=336) được đẩy lên **sớm hơn trung vị 669,5 vị trí** (hạng 1.049,5 → **380,0**); Recall@20% lỗi `person`/`rider` tăng từ **58,33% → 75,60%** (+17,3 đpt), lỗi gần tăng **33,3% → 77,8%**. Đánh đổi tổng thể chỉ −2,97 đpt. | `results/evaluation/charts/safety_vs_risk_h3.png` |
| **9** | **Bằng chứng Lỗi Thật (Audit 250 ảnh) & Pilot (H2)** | Bảng **2 cột tách biệt** (Lỗi tiêm Bộ B vs. Lỗi thật Audit 250 ảnh phân tầng + Cohen's Kappa) + kết quả **Pilot thiết kế chéo 3 reviewer** (trung vị & khoảng thời gian/ảnh, ghi rõ *quan sát ban đầu*). | `results/audit/charts/injected_vs_real_recall.png` & `results/pilot_logs/charts/pilot_timing_h2.png` *(sau khi điền số thật)* |
| **10** | **Phân tích Kinh tế: Giờ công vs. Lỗi còn sót** | Với $p=15\%, t_c=10\text{s}, t_e=30\text{s}$: tại $k=20\%$ tiết kiệm **70,8% thời gian** (còn sót 40,0% lỗi); tại $k=30\%$ tiết kiệm **60,3% thời gian** và bắt **72,1% lỗi** (còn sót 27,9%). | `results/evaluation/charts/economic_tradeoff.png` |
| **11** | **Demo Trực tiếp (3 phút)** | Minh họa thực tế trên Web App (đọc dữ liệu pre-computed < 200ms): Tuần tự → Hàng đợi An toàn → Phím tắt → Thanh ngân sách → Tổng kết phiên. | Live Web App (+ video quay dự phòng) |
| **12** | **Giới hạn & Lộ trình Giai đoạn 3** | Nêu thẳng giới hạn (lỗi hệ thống của ensemble trên vật nhỏ, `LOOSE`/`CLASS` khó hơn, trade-off phần đuôi). Lộ trình GĐ3: `TEMPORAL` (MOT), TTA/Embedding, Active Feedback Loop, SHAP. | Bảng lộ trình GĐ3 |

---

## Phần B — Kịch bản Demo Trực tiếp 3 Phút (Khớp từng giây & Mã ảnh thật)

> **Chuẩn bị trước giờ diễn (15 phút trước khi lên sân khấu):**
> - Khởi chạy Backend + Frontend cục bộ với `data/queue/test_safety.json` và `data/queue/test_risk.json` (tốc độ nạp < 200 ms).
> - Kiểm tra sẵn 1 video quay màn hình dự phòng (phòng sự cố mạng/máy chiếu).
> - Ghi sẵn danh sách 4 ảnh thật từ Top 10 của `test_safety.json` (chứa đủ cả 4 loại lỗi `MISSING`, `CLASS`, `LOOSE`, `EXTRA`):
>   1. **`2c8d8db2-a9237f49.jpg`** (Hạng Safety #2, daytime/clear): **6 lỗi `MISSING` — trong đó 5 người đi bộ (`person`/`rider`) bị thiếu nhãn!**
>   2. **`8a7772a5-631d8cda.jpg`** (Hạng Safety #3, daytime/snowy): **6 `MISSING` (3 `person`/`rider`) + 1 `CLASS`**
>   3. **`8ded9eb9-c663ab6a.jpg`** (Hạng Safety #4, daytime/snowy): **6 `MISSING` (4 `person`/`rider`) + 1 `LOOSE`**
>   4. **`7eb315b6-98a543cf.jpg`** (Hạng Safety #7, daytime/overcast): **6 `MISSING` (2 `person`/`rider`) + 1 `EXTRA`**

| Mốc thời gian | Thao tác trên màn hình | Lời thuyết minh gợi ý |
| :---: | :--- | :--- |
| **0:00 – 0:30** | Mở chế độ **Tuần tự (`SEQUENTIAL`, ẩn overlay)**. Bấm lướt nhanh 4–5 ảnh liên tiếp không có lỗi. | *"Đây là cách kiểm duyệt truyền thống: reviewer mở ảnh theo thứ tự tệp. 5 ảnh liên tiếp hoàn toàn sạch — mất gần một phút chỉ để xác nhận không có gì cần sửa."* |
| **0:30 – 1:00** | Chuyển sang **Hàng đợi Ưu tiên (Chế độ An toàn — `Safety`)**. Mở ngay ảnh **`2c8d8db2-a9237f49.jpg`** (Hạng #2). Chỉ vào các khung **đỏ `MISSING`** quanh người đi bộ đang tự zoom. | *"Khi bật hàng đợi an toàn, ngay ảnh đầu tiên hệ thống khoanh đỏ 5 người đi bộ bị thiếu nhãn (`MISSING`). Nhờ trọng số an toàn, lỗi người đi bộ xuất hiện sớm hơn trung vị gần 670 ảnh."* |
| **1:00 – 1:45** | Dùng **phím tắt bàn phím** (`A`, `E`, `D`, `Space`) xử lý nhanh liên tiếp 3 ảnh tiếp theo: `8a7772a5-631d8cda.jpg` (`MISSING` + `CLASS` vàng), `8ded9eb9-c663ab6a.jpg` (`LOOSE` tím), `7eb315b6-98a543cf.jpg` (`EXTRA` cam). | *"Reviewer không cần tìm lỗi toàn ảnh — overlay màu và mã lý do có độ chính xác giải thích gần 98% trên tập kiểm thử, kết hợp phím tắt giúp chuyển ảnh dưới 200 mili-giây."* |
| **1:45 – 2:15** | Kéo **Thanh ngân sách (Budget Slider)** từ `10%` → `20%` → `30%`. Đọc trực tiếp con số lỗi ước tính bắt được, lỗi còn sót và thời gian cần dùng. | *"Trưởng nhóm có thể điều chỉnh trực tiếp theo giờ công đang có: ở mức 20% tiết kiệm ~71% thời gian và bắt 60% lỗi; tăng lên 30% bắt hơn 72% số lỗi, đồng thời luôn hiển thị minh bạch tỷ lệ lỗi còn sót."* |
| **2:15 – 2:40** | Mở **Màn hình Tổng kết Phiên** & chuyển về Slide 10 (đối chiếu tuần tự vs. hàng đợi ưu tiên). | *"Cuối phiên, hệ thống tự tổng hợp ảnh đã duyệt, lỗi đã bắt và thời gian thực tế, xuất log CSV phục vụ đánh giá và huấn luyện vòng phản hồi."* |
| **2:40 – 3:00** | Chuyển sang **Slide 12 (Giới hạn & Lộ trình GĐ3)** và kết thúc đúng giờ. | *"Chúng tôi không giấu hạn chế: duyệt một phần luôn có đánh đổi phần đuôi và các lỗi lệch khung khó hơn thiếu nhãn. Giai đoạn 3 sẽ mở rộng sang chuỗi thời gian MOT và vòng phản hồi từ chính thao tác reviewer."* |

---

## Phần C — Gợi ý Trả lời Phản biện Hội đồng (Q&A)

1. **"Tại sao Event Recall@20% (60,02%) khác Image Recall@20% (49,65%)?"**
   - Vì trong tập Test Bộ B có 819 ảnh chứa *nhiều lỗi cùng lúc* (multi-error images, trung bình 2,02 lỗi/ảnh lỗi). Mô hình Tail-Risk ưu tiên đưa các ảnh chứa nhiều lỗi nghiêm trọng lên đầu trước — rất có lợi trong thực tế vì sửa 1 ảnh bắt được 3–6 lỗi cùng lúc. Chúng tôi báo cáo minh bạch cả hai mức.
2. **"Duyệt 20% ảnh mà còn sót 40% lỗi thì có chấp nhận được không?"**
   - Chúng tôi định vị đây là **bài toán phân bổ ngân sách có kiểm soát**, không thay thế duyệt 100%. Nếu dự án yêu cầu độ sạch cao hơn, thanh ngân sách cho phép nâng lên 30% (bắt 72,1% lỗi, vẫn tiết kiệm > 60% thời gian) hoặc bật chế độ Safety để ưu tiên bắt trước 75,6% lỗi người đi bộ ngay trong 20% đầu.
3. **"Lỗi tiêm có dễ hơn lỗi thật không?"**
   - Có — đó là lý do chúng tôi gọi kết quả Bộ B là *giới hạn trên* và tách riêng hoàn toàn cột **Audit 250 ảnh lỗi thật** có hai người chấm mù độc lập kèm chỉ số Cohen's Kappa để kiểm chứng độ tổng quát ngoài đời thực.
