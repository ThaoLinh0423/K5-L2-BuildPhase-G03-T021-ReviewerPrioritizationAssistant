# Kế hoạch phát triển của thành viên 2 — Tiêm lỗi và ghép cặp bounding box

**Mốc bàn giao đầu tiên là cuối ngày 3.** TV3 cần một bảng ghi được cả vật thể nghi thiếu nhãn và nhãn nghi thừa để trích đặc trưng. TV4 cần ví dụ về năm trạng thái để vẽ overlay ngay từ ngày 1. TV2 chịu trách nhiệm về dữ liệu tiêm lỗi, phép ghép và mã lý do. TV3 phụ trách điểm rủi ro, TV4 phụ trách hiển thị, TV1 và TV5 phụ trách xác nhận lỗi thật.

## Điểm xuất phát

[Script tiêm lỗi](../src/injection/inject_errors.py) đã sinh nhãn và nhật ký trong [thư mục data/injected](../data/injected/). Hai tệp đầu vào khớp 10.001 `image_id`. Cột `split` quyết định ảnh thuộc bộ nào. Cột `fold` phục vụ huấn luyện YOLO trong `clean_train`.

| Bộ | Split | Seed | Ảnh có lỗi tiêm / tổng ảnh | MISSING | EXTRA | CLASS | LOOSE |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A · huấn luyện ranker | `meta_train` | 42 | 884 / 2.527 | 718 | 183 | 158 | 186 |
| B · đánh giá độc lập | `test` | 2026 | 431 / 1.438 | 303 | 85 | 129 | 129 |

Bốn cột cuối đếm sự kiện theo box. Mỗi ảnh được chọn nhận một loại lỗi và có thể mất nhiều box. Script ưu tiên xóa vật thể nhỏ hoặc bị che khuất, thêm nhãn trùng, đổi lớp giữa các cặp dễ nhầm, hoặc thu nhỏ box quanh tâm. Trên ảnh nhận `MISSING`, A nhắm xóa 10% và B nhắm 20% số box, làm tròn và xóa ít nhất một box. Với `LOOSE`, mức co mỗi chiều là 15–25% ở A và 25–35% ở B.

**Việc tiếp theo:** viết bộ ghép trên các ví dụ nhỏ và nhận tệp dự đoán ensemble từ TV1. Trong dự án hiện có nhãn sau tiêm và đáp án trước/sau cho cả hai bộ. Chưa có tệp dự đoán hoặc bảng ghép thật.

## Lịch làm việc 10 ngày

| Ngày | Công việc của TV2 | Bàn giao hoặc cách xác nhận |
| --- | --- | --- |
| 1 | Thống nhất với TV1 khóa ảnh, hệ tọa độ và cách biểu diễn ảnh có 0 dự đoán. Cùng TV3 chốt khóa từng box. Gửi TV4 một ảnh mẫu hoặc dữ liệu giả minh họa đủ năm trạng thái. | TV3 đọc được hàng thiếu một phía. TV4 vẽ đúng cả vị trí lẫn màu khi đổi kích thước ảnh. |
| 2 | Dùng kết quả A/B đã có. Chạy lại `python src/injection/inject_errors.py` từ thư mục gốc khi cần tái tạo. Đối chiếu số ảnh, số sự kiện và trường trước/sau với bảng trên. | Cùng seed cho cùng nhãn. Áp nhật ký lên nhãn ban đầu khôi phục đúng nhãn sau tiêm. |
| 3 | Cài ghép Greedy một-một và bộ sinh mã lý do. Kiểm thử bằng ví dụ tính tay, sau đó chạy với ensemble TV1 trên nhãn A, Val gốc và B. | Giao TV3 bảng ghép đầu tiên cùng mô tả các cột. Nếu dự đoán thật đến muộn, giao bảng ví dụ trước và ghi rõ nguồn dữ liệu. |
| 4 | Cùng TV3 kiểm tra cách nối đáp án A vào từng ứng viên và thống kê lỗi bị bỏ sót. Cùng TV4 đối chiếu overlay với nhãn trên ảnh. | TV3 sử dụng được box chỉ có dự đoán. TV4 hiển thị đúng box của cả `MISSING` và `EXTRA`. |
| 5 | Theo một ảnh thật từ đầu ra TV1 qua bảng ghép, hàng đợi của TV3 tới màn hình TV4. Chuẩn bị thêm ca thiếu nhãn người đi bộ cho demo. | Chạy trọn một phiên review trên dữ liệu thật, overlay được tính trước. |
| 6 | Chạy bộ ghép với **nhãn gốc** cho danh sách ảnh audit do TV5 cấp. Chuẩn bị bảng đối chiếu theo ảnh và vị trí cho thời điểm hai reviewer đã chốt kết quả. | Có thể truy ngược từng cảnh báo về box. TV1 và TV5 thực hiện audit độc lập trên 200–300 ảnh. |
| 7 | Đối chiếu mã lý do với kết quả audit đã thống nhất. Lập bảng số cảnh báo đúng, sai và ví dụ nhầm theo loại lỗi. | Giao TV5 bảng Explanation Precision có tử số, mẫu số và số liệu riêng cho lỗi tiêm và lỗi thật. |
| 8 | Hỗ trợ pilot do TV5 chủ trì. Ghi lại ảnh và box khi reviewer báo sai vị trí, màu hoặc mô tả. | TV2 tái hiện được từng vấn đề thuộc bộ ghép hoặc dữ liệu overlay. |
| 9 | Soạn cùng TV5 ví dụ ghép đúng và ví dụ thất bại. Ghi lại phiên bản tham số đã dùng cho kết quả báo cáo. | Mỗi ví dụ có `image_id`, hai phía của phép ghép, IoU và kết luận của reviewer nếu có. |
| 10 | Diễn tập đoạn demo với TV1 và TV4. Bàn giao mã nguồn, cấu hình, bảng ghép và bảng đánh giá cho TV5 đóng gói. | Từ một ảnh trên giao diện, nhóm giải thích được vì sao box có mã đó và tái tạo được kết quả. |

## Quy tắc ghép và vẽ overlay

Đầu vào TV1 gồm `image_id`, `bbox` dạng XYXY chuẩn hóa [0, 1], `category_name`, `confidence` và `model_variance`. Ghép trong từng ảnh. Với A/B dùng nhãn sau tiêm làm phía nhãn. Với Val và audit dùng nhãn gốc. Kiểm tra danh sách ảnh đã suy luận để phân biệt ảnh có 0 dự đoán với ảnh còn thiếu kết quả.

**Phương án triển khai đề xuất.** Xếp cặp theo IoU giảm dần và ghép một-một ở IoU ≥ 0,50, xét vị trí trước khi xét lớp để bắt được `CLASS`. Khi bằng IoU, dùng thứ tự chỉ số nhãn rồi chỉ số dự đoán để kết quả tái lập. Thử ngưỡng khớp chặt 0,75 và một lượt ghép bổ sung các box còn dư, cùng lớp, ở 0,30 ≤ IoU < 0,50 để nhận diện `LOOSE`. Kiểm tra hai ngưỡng đề xuất trên Val và cố định trước khi đánh giá Test. Ngưỡng chuẩn 0,50 lấy từ tài liệu phân công.

| Điều kiện sau khi ghép | Trạng thái | Overlay cho TV4 |
| --- | --- | --- |
| Chỉ còn dự đoán | `MISSING` | Đỏ, vẽ tại box dự đoán để reviewer kiểm tra vật thể có bị bỏ sót. |
| Chỉ còn nhãn | `EXTRA` | Cam, vẽ tại box nhãn để reviewer kiểm tra nhãn thừa. |
| Ghép ở IoU ≥ 0,50 và hai lớp khác nhau | `CLASS` | Vàng, vẽ box nhãn và ghi rõ lớp nhãn cùng lớp dự đoán. |
| Ghép cùng lớp, IoU dưới ngưỡng khớp chặt | `LOOSE` | Tím, vẽ box nhãn và cung cấp box dự đoán để đối chiếu độ lệch. |
| Ghép cùng lớp, IoU đạt ngưỡng khớp chặt | `OK` | Xanh lá, vẽ box nhãn. |

Các trạng thái trên là lý do nghi vấn. Ví dụ, YOLO có thể bỏ sót một người đã được gán nhãn đúng và làm xuất hiện cảnh báo `EXTRA`. Khi chấm mã, TV2 đối chiếu với nhật ký tiêm hoặc kết quả audit theo nguồn tương ứng.

## Hợp đồng bàn giao

- **TV2 → TV3.** Mỗi hàng ứng viên có `image_id`, `split`, nguồn nhãn (gốc hoặc sau tiêm), chỉ số và tọa độ hai phía, lớp hai phía, `iou`, `confidence`, `model_variance` và `status`. Dùng `null` cho phía vắng mặt và cho IoU khi không có cặp. Tọa độ hỗ trợ tính đặc trưng hình học nhóm D. IoU, lớp và phương sai phục vụ nhóm A.
- **Đáp án cho TV3 và TV5.** Nối `CLASS`, `LOOSE` và `EXTRA` với box sau tiêm bằng `image_id` và `noisy_index`. Với `MISSING`, dùng box `before` trong nhật ký để đối chiếu vị trí với ứng viên chỉ có dự đoán. Ghi riêng số box bị xóa mà bộ ghép không tạo được ứng viên. Các trường đáp án dùng làm nhãn đích A hoặc để chấm B. Chỉ dùng dữ liệu quan sát được khi sinh đặc trưng và overlay.
- **TV2 → TV4 qua đầu ra hàng đợi của TV3.** Cung cấp `coordinates`, `status`, `color_code` và `description` cho mỗi overlay. Thống nhất với TV4 giữ tọa độ chuẩn hóa đến bước vẽ, nhân x với chiều rộng và y với chiều cao hiển thị đúng một lần. TV3 bổ sung điểm và thứ tự ảnh.
- **TV2 → TV5.** Bàn giao mã cảnh báo, vị trí và bảng đếm. Trên audit, Explanation Precision bằng số cảnh báo đúng vị trí và đúng loại theo reviewer chia cho tổng số cảnh báo đã được reviewer đối chiếu. Báo cáo theo từng mã và toàn bộ. Ghi rõ trường hợp mẫu số bằng 0.

## Ca kiểm thử trước khi bàn giao bảng ghép

1. Dùng hai box trùng tọa độ nhưng khác lớp. Kết quả phải là một hàng `CLASS`. Dùng hai nhãn trùng và một dự đoán cùng lớp để kiểm tra có đúng một nhãn dư.
2. Dùng một ảnh chỉ có nhãn, một ảnh chỉ có dự đoán và một ảnh rỗng cả hai phía. Giữ đủ ID ảnh trong kết quả tổng hợp, mỗi box chỉ thuộc tối đa một hàng.
3. Kiểm tra IoU ngay dưới, bằng và ngay trên từng ngưỡng. Với một cặp cùng lớp lệch nhẹ, xác nhận quy tắc `LOOSE` cho cùng kết quả khi chạy lại.
4. Đối soát theo ảnh: số cặp + số nhãn dư bằng tổng số nhãn, số cặp + số dự đoán dư bằng tổng số dự đoán. Sai lệch phải truy được về `image_id`.
5. Cùng TV4 mở một ảnh thật có chiều rộng khác chiều cao, đổi kích thước hiển thị và kiểm tra box vẫn bám đúng vật thể. Cùng TV5 xác nhận nguồn nhãn gốc cho mọi ảnh audit.

**Tài liệu đối chiếu.** [Phân công nhóm, mục 3–5](./phan-cong-cong-viec-nhom-5.md) · [Phác thảo đề tài, mục 3, 4.1, 5 và 7](./ban-phac-thao-de-tai-ket-hop-v2.md) · [README, kiến trúc và hợp đồng dữ liệu](../README.md).
