# TV1 — Rà soát độc lập 250 ảnh

Đây là lượt đánh theo thứ tự `blind_order` trong mẫu TV1. Tôi đã xem đủ 250 ảnh JPG có vẽ khung gốc từ `gt_annotations_50k.json`. Tôi chỉ dùng ảnh, nhãn gốc, mẫu TV1 và hướng dẫn audit. Tôi không xem kết quả lượt trước, phiếu khác, điểm rủi ro hay thứ hạng.

## Cách đọc phiếu

Tôi xem từng nhóm tối đa bốn ảnh, mỗi ảnh thu về 768 × 432 px với khung màu theo lớp. Tôi kiểm tra lại những vùng khó phân biệt bằng cách phóng to ảnh gốc không có khung và đối chiếu tên lớp, tọa độ khi cần. Số sau dấu # trong ghi chú chỉ vị trí khung trong danh sách `boxes` của ảnh, bắt đầu từ 1. Với đối tượng thiếu, ghi chú mô tả vị trí trên ảnh.

Tôi chỉ ghi lỗi khi có bằng chứng thị giác rõ. Tôi giữ nguyên các trường hợp khó phân loại như xe van, xe bán tải hoặc đối tượng bị che nhiều. Tôi chọn lỗi chính theo thứ tự MISSING, CLASS, EXTRA, LOOSE và đánh dấu nghiêm trọng nếu lỗi liên quan đến người đi bộ hoặc người lái xe hai bánh. Ảnh OK có phần ghi chú và danh sách lỗi để trống.

## Kết quả

Tôi ghi nhận 52 ảnh có lỗi trên 250 ảnh đã xem, trong đó 8 ảnh có lỗi liên quan đến người. Tổng số khung lỗi hoặc cần bổ sung là 85.

| Lỗi chính | Số ảnh |
| --- | ---: |
| OK | 198 |
| MISSING | 32 |
| CLASS | 15 |
| EXTRA | 5 |
| LOOSE | 0 |

Ở ảnh thứ 71, khung #12 bao quanh xe buýt nhưng mang nhãn đèn tín hiệu. Ở ảnh thứ 105, khung #7 bao quanh người đứng bên phải nhưng cũng mang nhãn đèn tín hiệu. Ảnh thứ 185 có cả lỗi lớp và khung #12 quá rộng theo chiều dọc nên được tính vào CLASS.

Số đếm là mức tối thiểu có thể xác nhận trong các cảnh đông, chẳng hạn dãy xe đạp ở ảnh thứ 26. Ảnh tối, nhòe hoặc bị che khuất có thể còn lỗi chưa phát hiện. Các số liệu mô tả riêng mẫu TV1, chưa áp dụng trọng số phân tầng.
