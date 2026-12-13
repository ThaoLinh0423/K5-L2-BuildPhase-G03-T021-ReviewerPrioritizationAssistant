# TV1: audit nhãn gốc trên ảnh thật

## Phạm vi và cách thực hiện

- Nhánh cơ sở: `origin/main` tại commit `10e7044`.
- Rà soát đủ `250/250` ảnh trong `audit_reviewer_tv1_template.csv` theo `blind_order`, đối chiếu ảnh JPEG gốc tại `data/images/audit/` (tải từ `dronefreak/BDD100K`) với khung nhãn gốc trong `data/annotations/gt_annotations_50k.json` và 63 contact sheet. Ảnh gốc và contact sheet chỉ giữ cục bộ, không đưa vào Git.
- Toàn bộ ghi chú trong `audit_reviewer_tv1.csv` mang tiền tố `[AI]` để nhóm phân biệt lượt rà soát bằng AI khi diễn giải độ đồng thuận liên định tính:
  - Các ảnh `1–156` và `169–224` được tổng hợp từ lượt rà soát chi tiết ban đầu theo 3 phần.
  - Các ảnh còn lại (`157–168` và `225–250`, 38 ảnh) được đọc trực tiếp trên ảnh gốc, contact sheet và vùng phóng đại từng box nghi vấn.

## Thống kê kết quả TV1

- Tổng số ảnh đã chấm: `250` (`135` ảnh `OK`, `115` ảnh có lỗi thật; tổng `187` box lỗi; `11` ảnh có lỗi liên quan `person`/`rider`).
- Phân bố theo `primary_error_type`: `OK`: `135`, `MISSING`: `73`, `CLASS`: `25`, `EXTRA`: `15`, `LOOSE`: `2`.
- Phân bố theo từng loại xuất hiện trong `all_error_types`: `MISSING`: `73`, `CLASS`: `35`, `EXTRA`: `25`, `LOOSE`: `5`.
- Đối chiếu với `audit_reviewer_tv5.csv`:
  - Khớp cả `4/4` ảnh TV5 gắn lỗi (`52 CLASS`, `57 CLASS`, `62 CLASS`, `138 EXTRA`).
  - Ghi nhận thêm `111` ca khác biệt (chủ yếu `MISSING` biển báo/đèn/xe nhỏ hoặc bị che một phần) được lưu riêng tại `tv1_ai_disagreements.csv` để TV1 và TV5 họp chốt `audit_consensus.csv`.
  - Độ đồng thuận nhị phân và theo loại chính: `55.6%` (`binary_cohen_kappa = 0.0375`, `primary_type_cohen_kappa = 0.0497`).
