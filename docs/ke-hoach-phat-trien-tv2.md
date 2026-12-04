# Kế hoạch TV2 sau bàn giao ensemble của TV1

**Cập nhật ngày 04/12/2026.** TV2 đã có đủ dự đoán để ghép dữ liệu. Bộ ghép đã chạy trên Meta-Train, Val và Test. Việc ưu tiên là bàn giao bảng hiện tại cho TV3 và TV4, đồng thời nhờ TV1 xác minh ba ảnh vắng bản ghi. Sau đó TV2 kiểm tra ngưỡng trên Val và chấm mã cảnh báo trên ảnh audit cùng TV5.

## 1. Tiến độ thực tế

| Phần việc | Bằng chứng | Trạng thái |
| --- | --- | --- |
| Dữ liệu và mô hình của TV1 | Nhánh `main` tại `86ab764` có split 10.001 ảnh, GT chuẩn hóa 10 lớp, ba trọng số YOLOv8n, OOF cho Clean-Train, ensemble cho Meta-Train/Val/Test và dự đoán fold 0 cho baseline Test. | Ba tệp ensemble cục bộ khớp từng tệp trên Git. Đây là đầu vào cho bộ ghép. [Bản bàn giao TV1](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/tree/86ab764421231a6c4f36a0be1187402433789c4d/data/predictions) |
| Tiêm lỗi của TV2 | Bộ A dùng seed 42, tiêm trên 884/2.527 ảnh Meta-Train. Bộ B dùng seed 2026, tiêm trên 431/1.438 ảnh Test. Mỗi bộ có nhãn sau tiêm và nhật ký trước/sau của bốn loại lỗi. | Đã có trên `main`. [Dữ liệu tiêm](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/tree/86ab764421231a6c4f36a0be1187402433789c4d/data/injected) |
| Ghép, nối đáp án và sinh overlay | Có bảng ứng viên, bảng đáp án, thống kê từng sự kiện, cấu hình lưu theo lần chạy và ví dụ thật đủ năm trạng thái. Tám ca kiểm thử đạt. | Đã tích hợp vào `src/matching/` và xuất kết quả tại `data/matching/`. [Mã ghép](../src/matching/match.py) · [Kiểm thử](../src/matching/test_match.py) · [Cấu hình](../data/matching/run_config.json) · [Mẫu overlay](../data/matching/overlay_examples.json) |
| Kiểm tra ngưỡng trên Val | Đã khảo sát hai phía ngưỡng `0,30` và `0,75`, cảnh đông vật thể (`≥ 25` nhãn) và đối chiếu chéo Bộ A (giữ Bộ B độc lập). Trung vị 24, trung bình 25,39 cảnh báo/ảnh trên Val. | Đã xuất báo cáo và 25 mẫu cho reviewer; giữ cấu hình `(0,30 / 0,50 / 0,75)`. [Phân tích ngưỡng](../src/matching/analyze_val_thresholds.py) · [Báo cáo Val](../data/matching/val_threshold_report.json) · [Mẫu kiểm tra](../data/matching/val_review_samples.json) |
| Tích hợp và audit | TV3 cần xác nhận đọc được bảng, TV4 cần kiểm tra overlay trên giao diện. Chế độ xử lý audit và danh sách 3 ảnh chờ TV1 đã xuất sẵn. | Chờ kiểm tra tích hợp, phản hồi 3 ảnh từ TV1 ([unconfirmed_images.json](../data/matching/unconfirmed_images.json)), danh sách ảnh audit và đáp án thống nhất của TV1/TV5. |

| Lần chạy | Nguồn nhãn đem ghép | Số ảnh | Dự đoán ensemble | Tổng hàng / ứng viên dùng được |
| --- | --- | ---: | ---: | ---: |
| [Meta-Train · A](../data/matching/meta_train/summary.json) | Nhãn sau tiêm A | 2.527 | 67.882 | 79.528 / 79.525 |
| [Val](../data/matching/val/summary.json) | Nhãn gốc | 1.006 | 27.126 | 31.848 / 31.832 |
| [Test · B](../data/matching/test/summary.json) | Nhãn sau tiêm B | 1.438 | 38.493 | 45.036 / 45.036 |

## 2. Logic từ nhãn và dự đoán đến mã lý do

1. **Chọn đúng ảnh và nguồn nhãn.** Dùng `image_id` và split từ TV1. Với audit, lấy danh sách con của Test rồi ghép lại ensemble với **nhãn gốc**. Mỗi ảnh có một dòng trong `images.jsonl`, kể cả ảnh rỗng.
2. **Kiểm tra trạng thái suy luận.** Tệp ensemble chứa một dòng cho mỗi box. Ảnh vắng bản ghi được đánh dấu `unconfirmed` cho tới khi TV1 có bằng chứng. Box nhãn của các ảnh này vẫn được lưu với `status=null`. Khi TV1 xác nhận suy luận thành công và trả về 0 box, các nhãn trên ảnh mới đủ điều kiện phát cảnh báo thừa.
3. **Ghép một-một trong từng ảnh.** Tính IoU từ tọa độ XYXY chuẩn hóa. Xét cặp có IoU ≥ 0,50 theo thứ tự giảm dần, bất kể lớp, để bắt được sai lớp. Sau đó xét các box dư cùng lớp có 0,30 ≤ IoU < 0,50. Mỗi box chỉ dùng một lần. Khi hòa điểm, ưu tiên chỉ số nhãn rồi chỉ số dự đoán nhỏ hơn.
4. **Sinh mã và chọn tọa độ vẽ.** TV2 xuất mã, màu, tọa độ và mô tả theo bảng dưới. TV4 nhân tọa độ chuẩn hóa với kích thước vùng ảnh hiển thị đúng một lần.
5. **Nối đáp án sau khi sinh ứng viên.** Với EXTRA, CLASS và LOOSE, truy sự kiện bằng `image_id` và `noisy_index`. Với MISSING, đối chiếu box gốc đã xóa với dự đoán dư cùng lớp, IoU ≥ 0,50, một-một. Sự kiện thiếu ứng viên vẫn có dòng trong `events.jsonl`. TV3 dùng `targets.jsonl` của A để lấy nhãn huấn luyện. Nhật ký tiêm chỉ phục vụ tạo nhãn đích và đánh giá.

| Điều kiện | Mã | Overlay |
| --- | --- | --- |
| Còn dự đoán, thiếu box nhãn tương ứng | MISSING | Đỏ, vẽ tại dự đoán |
| Còn box nhãn, thiếu dự đoán tương ứng | EXTRA | Cam, vẽ tại nhãn |
| Khớp vị trí ở IoU ≥ 0,50, hai lớp khác nhau | CLASS | Vàng, vẽ tại nhãn và ghi hai lớp |
| Đã ghép cùng lớp, IoU < 0,75 | LOOSE | Tím, vẽ tại nhãn |
| Đã ghép cùng lớp, IoU ≥ 0,75 | OK | Xanh lá, vẽ tại nhãn |

## 3. Kế hoạch tiếp theo và điều kiện nghiệm thu

| Ưu tiên | TV2 làm gì, phối hợp với ai | Khi nào có thể bàn giao |
| --- | --- | --- |
| 1 · Bàn giao ngay | Cung cấp cho TV3 bảng ứng viên A/Val/B cùng bảng đáp án A. Cùng TV3 nối theo `split, image_id, candidate_index` trong cùng lần chạy và cùng nguồn nhãn. Chuẩn bị đưa mã ghép, kiểm thử, hướng dẫn chạy và mẫu kết quả vào nhánh tích hợp của nhóm. | TV3 đọc đủ 79.525 ứng viên A dùng được, giữ được hàng chỉ có một phía và tái tạo được dữ liệu từ bản TV1 đã chốt. |
| 1 · Xác minh song song | Nhờ TV1 tra log theo ID hoặc suy luận lại ba ảnh liệt kê bên dưới. Nếu xác nhận 0 box, dùng tùy chọn `--confirmed-empty`. Nếu có dự đoán, bổ sung vào đúng tệp ensemble rồi chạy lại. | Mỗi ID có kết luận truy được về lần suy luận. Đối soát lại số nhãn, dự đoán và ứng viên trước khi cập nhật TV3. |
| 2 · Kiểm tra ngưỡng | Đã chạy khảo sát trên Val + đối chiếu chéo Bộ A (giữ Bộ B độc lập): giữ `0,30 / 0,50 / 0,75` (`800/1.845` cặp yếu trên Val chồng ≥ 0,15 với box GT khác; hạ `0,75 → 0,70` giảm LOOSE trên Val nhưng làm Bộ A mất ca LOOSE ở đuôi `[0,70, 0,7225]`). Cần nhờ reviewer soi mẫu trong `val_review_samples.json` khi có ảnh gốc. | Đã có bằng chứng Val (`val_threshold_report.json`), mẫu đối chiếu (`val_review_samples.json`) và lưu cấu hình theo lần chạy (`run_config.json`, `summary.json`). Dành đáp án B cho đánh giá cuối. |
| 2 · Tích hợp giao diện | Cùng TV4 mở ảnh thật đại diện đủ năm mã, thử đổi kích thước hiển thị và kiểm tra box dự đoán ở ca thiếu nhãn. Cùng TV3 theo một ảnh từ dòng ứng viên tới vị trí trong hàng đợi. | Reviewer tìm được đúng vật thể từ overlay. Truy ngược được `image_id`, chỉ số box và lý do của từng cảnh báo. |
| 3 · Audit và báo cáo | Khi TV5 cấp danh sách 200–300 ảnh, chạy chế độ audit trên nhãn gốc. Khi TV1/TV5 chốt đáp án độc lập rồi thống nhất, ghép cảnh báo với lỗi cùng loại và đúng vị trí (IoU ≥ 0,50). | Bàn giao TV5 tử số, mẫu số và Explanation Precision theo từng mã và toàn bộ. Trình bày riêng lỗi tiêm và lỗi thật. Chọn một ca đúng và một ca bỏ sót để giải thích lúc demo. |

## 4. Các điểm TV2 cần lưu ý

- **Ba ảnh chờ TV1.** Meta-Train có `23ef1ac8-2c4b1a6d`. Val có `24642aa6-8c90af76` và `24642aa6-f4e80450`. Tổng cộng 19 hàng nhãn được giữ để truy vết và loại khỏi phép chấm. Test có bản ghi dự đoán cho đủ 1.438 ảnh.
- **MISSING phụ thuộc vào dự đoán còn dư.** Sau ghép, A tìm được ứng viên cho 327/718 box bị xóa, còn 391 sự kiện chưa nối. B tìm được 163/303, còn 140. Báo cáo cả hai số để TV3 và TV5 thấy giới hạn của tập ứng viên.
- **LOOSE dễ bị hiểu thành thừa và thiếu.** Trên B, 73/129 box tiêm LOOSE có IoU trước/sau tiêm dưới 0,50. Lượt ghép bổ sung giữ được các cặp cùng lớp chồng lấp yếu. Với ensemble thật, 82/129 sự kiện B nhận đúng mã LOOSE, 47 sự kiện có ứng viên nhưng sai mã. Khi phân tích, phân biệt IoU gốc–sau tiêm với IoU nhãn–dự đoán.
- **Đọc đúng chỉ số.** Trước bước xếp hạng, A có 688/64.237 cảnh báo đúng theo nhật ký tiêm (1,07%), B có 403/36.169 (1,11%). Mẫu số là toàn bộ cảnh báo khác OK đủ điều kiện. Chỉ số này đo khả năng giải thích lỗi tiêm ở mức box. Recall@20% của hàng đợi và độ đúng trên audit cần phép đánh giá riêng.
- **Giữ nghĩa của dữ liệu.** Tọa độ hoặc IoU vắng ở một phía nhận `null`. Trường `model_variance` của TV1 lưu độ phân tán tọa độ. Đọc kèm `num_models_agreed` vì một box do một mô hình đóng góp cũng có thể mang giá trị phân tán bằng 0.
- **Kiểm tra sau mỗi lần chạy lại.** Với từng ảnh đã xác nhận suy luận, số cặp cộng số nhãn dư phải bằng số nhãn, số cặp cộng số dự đoán dư phải bằng số dự đoán. Chạy lại các ca box trùng, khác lớp, sát ngưỡng, ảnh rỗng và ảnh chưa xác nhận. [Lệnh chạy, cấu trúc bảng và định dạng audit](ban-giao-ghep.md)

**Căn cứ phân công.** [Phân công nhóm](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/86ab764/docs/phan-cong-cong-viec-nhom-5.md) · [Phác thảo kỹ thuật](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/86ab764/docs/ban-phac-thao-de-tai-ket-hop-v2.md) · [README dự án](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/86ab764/README.md).
