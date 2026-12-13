# Hướng dẫn Audit Độc lập 250 Ảnh Lỗi Thật (TV5 & TV1)

## 1. Mục tiêu
Xây dựng bộ chuẩn đối soát **lỗi nhãn thật ngoài đời** trên **nhãn gốc BDD100K** (KHÔNG dùng nhãn tiêm) cho **250 ảnh phân tầng** trích từ **6.655 ảnh Test**, phục vụ:
- Tính độ đồng thuận **Cohen's Kappa** giữa TV5 và TV1.
- Đo **Recall@20% lỗi thật** (KPI tối thiểu: ≥ 2 lần ngẫu nhiên, tức ≥ 40%).
- Đo **Explanation Precision** (tỷ lệ mã lý do khớp loại lỗi thật) và ước lượng tỷ lệ lỗi còn sót ở phần đuôi.

## 2. Cơ cấu mẫu phân tầng (`audit_sample_250.json`)
| Tầng hàng đợi | Khoảng hạng Test | Tổng số ảnh tầng | Số ảnh lấy mẫu | Trọng số Horvitz-Thompson |
| :--- | :---: | ---: | ---: | ---: |
| `head_top20` (Đầu 20%) | 1 – 1331 | 1331 | 100 | 13.31 |
| `mid_20_50` (Giữa 20–50%) | 1332 – 3328 | 1997 | 75 | 26.6267 |
| `tail_50_100` (Đuôi 50–100%) | 3329 – 6655 | 3327 | 75 | 44.36 |

*Lưu ý chống thiên kiến (Blind Review):* File chấm của TV5 và TV1 đã được xáo trộn thứ tự (`blind_order`) và **ẩn hoàn toàn** `risk_score`, `risk_rank`, `model_top_reason`.

## 3. Quy trình thực hiện 4 bước
1. **TV5** sao chép `audit_reviewer_tv5_template.csv` → `audit_reviewer_tv5.csv` và tự rà soát độc lập toàn bộ 250 ảnh (xem ảnh `.jpg` kèm nhãn gốc BDD100K).
2. **TV1** sao chép `audit_reviewer_tv1_template.csv` → `audit_reviewer_tv1.csv` và rà soát độc lập, **không trao đổi** với TV5 trong lúc chấm.
3. Chạy lệnh kiểm tra bất đồng & tính Cohen's Kappa:
   ```powershell
   python src/evaluation/evaluate_audit.py --tv5 results/audit/audit_reviewer_tv5.csv --tv1 results/audit/audit_reviewer_tv1.csv
   ```
   Script sẽ tự xuất danh sách các ảnh bất đồng ra `results/audit/audit_disagreements.csv`.
4. TV5 và TV1 họp thống nhất các ảnh bất đồng, điền kết quả cuối vào `results/audit/audit_consensus.csv`, rồi chạy lại:
   ```powershell
   python src/evaluation/evaluate_audit.py `
       --tv5 results/audit/audit_reviewer_tv5.csv `
       --tv1 results/audit/audit_reviewer_tv1.csv `
       --consensus results/audit/audit_consensus.csv
   ```

## 4. Quy ước điền cột trong file CSV
| Cột | Giá trị hợp lệ | Giải thích |
| :--- | :--- | :--- |
| `has_real_error` | `0` hoặc `1` | `1` nếu nhãn gốc BDD100K có ít nhất 1 lỗi thật; `0` nếu ảnh sạch |
| `primary_error_type` | `OK`, `MISSING`, `EXTRA`, `CLASS`, `LOOSE` | Nếu `has_real_error=0` điền `OK`; nếu có nhiều lỗi, chọn lỗi nghiêm trọng nhất (`MISSING > CLASS > EXTRA > LOOSE`) |
| `all_error_types` | Chuỗi ngăn cách bằng `;` | Ví dụ: `MISSING;CLASS` (để trống nếu `OK`) |
| `has_critical_error` | `0` hoặc `1` | `1` nếu có lỗi thật liên quan đến `person` hoặc `rider` |
| `error_count` | Số nguyên ≥ 0 | Tổng số box bị lỗi thật trong ảnh |
| `notes` | Văn bản tự do | Ghi chú ngắn (ví dụ: "thiếu 1 người đi bộ góc phải") |
