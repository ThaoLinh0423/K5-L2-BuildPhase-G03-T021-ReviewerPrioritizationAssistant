# Quy trình Thử nghiệm Pilot Bấm giờ Người thật (Thiết kế chéo — H2)

## 1. Mục tiêu
Đo thời gian thực tế mỗi ảnh sạch ($t_c$) và ảnh có lỗi ($t_e$) giữa 2 chế độ:
- **Chế độ đối chứng (`SEQUENTIAL`, `blind=true`):** duyệt tuần tự theo thứ tự tệp, **không có overlay** gợi ý lỗi.
- **Chế độ đề xuất (`PRIORITY`, `blind=false`):** duyệt theo hàng đợi rủi ro, có **overlay nhiều màu + mã lý do + phím tắt**.

*Lưu ý khoa học:* Với 3 người tham gia, kết quả Pilot được báo cáo dưới dạng **trung vị và khoảng (IQR / min–max)** như một **quan sát ban đầu**, không tuyên bố ý nghĩa thống kê.

## 2. Lịch phân công thiết kế chéo (3 Reviewer × 2 Lô × 30 ảnh)
Mỗi lô (`A` và `B`) gồm **30 ảnh** (9 ảnh lỗi + 21 ảnh sạch), hoàn toàn tách biệt nhau (`pilot_batches.csv`).

| Reviewer | Phiên 1 (làm trước) | Phiên 2 (làm sau — nghỉ 5 phút giữa 2 phiên) |
| :---: | :--- | :--- |
| **R1** | Lô A — `SEQUENTIAL` (`blind=true`) → lưu `R1_batchA_sequential.csv` | Lô B — `PRIORITY` (`blind=false`) → lưu `R1_batchB_priority.csv` |
| **R2** | Lô A — `PRIORITY` (`blind=false`) → lưu `R2_batchA_priority.csv` | Lô B — `SEQUENTIAL` (`blind=true`) → lưu `R2_batchB_sequential.csv` |
| **R3** | Lô B — `SEQUENTIAL` (`blind=true`) → lưu `R3_batchB_sequential.csv` | Lô A — `PRIORITY` (`blind=false`) → lưu `R3_batchA_priority.csv` |

## 3. Các bước vận hành trên Web của TV4
1. Khởi chạy backend & frontend của TV4 (đảm bảo đã nạp thư mục ảnh BDD100K và `data/queue/test_risk.json`).
2. Trước khi bấm giờ thật, cho mỗi reviewer làm quen **5 ảnh nháp** (không tính vào log) để biết các phím tắt (`A`, `E`, `D`, `Space`).
3. Tạo phiên review theo đúng bảng phân công ở mục 2; yêu cầu reviewer xử lý liên tục không ngắt quãng trong mỗi phiên (30 ảnh ≈ 5–10 phút).
4. Kết thúc mỗi phiên, xuất CSV log trực tiếp từ API của TV4:
   ```text
   GET /api/v1/review-sessions/{session_id}/export/logs
   ```
   Lưu 6 tệp CSV vào thư mục `results/pilot_logs/` theo đúng tên trong `pilot_manifest_template.csv` (đổi tên thành `pilot_manifest.csv`).

## 4. Chạy phân tích tự động sau khi có log
```powershell
python src/evaluation/evaluate_pilot.py --manifest results/pilot_logs/pilot_manifest.csv
```
Script sẽ tự động:
- Tính **trung vị, IQR, min–max** thời gian mỗi ảnh (tổng, ảnh sạch $t_c$, ảnh lỗi $t_e$) cho cả 2 chế độ.
- Thay trực tiếp $t_c, t_e$ đo thật từ Pilot vào **Mô hình kinh tế** và xuất `pilot_summary.json`, `pilot_economic_table.csv` và biểu đồ `results/pilot_logs/charts/pilot_timing_h2.png`.
