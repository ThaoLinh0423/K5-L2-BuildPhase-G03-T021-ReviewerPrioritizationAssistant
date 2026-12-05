# Bàn giao bảng ghép TV2

Chạy từ thư mục gốc bằng Python 3. Thư viện chuẩn đủ để chạy cả bộ ghép và kiểm thử.

```powershell
python -B src/matching/test_match.py
python src/matching/match.py
python src/matching/analyze_val_thresholds.py
```

Ba tệp trong `data/predictions/` lấy từ [bản bàn giao ensemble của TV1](../data/predictions). Nhãn gốc và sáu tệp tiêm khớp với bản trên `main`. A (`meta_train`), V (`val`) và B (`test`) dùng nhãn sau tiêm. Chế độ audit dùng nhãn gốc.

## Đọc kết quả

Mỗi thư mục split trong [data/matching](../data/matching/) chứa JSON Lines, mỗi dòng là một bản ghi UTF-8. Chỉ số box bắt đầu từ 0 và tính trong từng ảnh. Khóa nối của bảng ứng viên với đáp án là bộ ba `(split, image_id, candidate_index)` trong cùng lần chạy, cùng nguồn nhãn.

| Tệp | Người dùng | Cách dùng |
| --- | --- | --- |
| `images.jsonl` | Cả nhóm | Một dòng cho mỗi ảnh, kể cả ảnh rỗng. Kiểm tra số box và trạng thái suy luận trước khi dùng. |
| `candidates.jsonl` | TV3 | Một hàng cho mỗi cặp hoặc mỗi box dư. Chỉ số, lớp và box vắng ở một phía nhận giá trị null. Chọn các hàng có trạng thái suy luận đã xác định. |
| `targets.jsonl` | TV3, TV5 | Với A và V, nối cột `is_injected` làm nhãn đích (train và calibrate/tune). Với B, dùng để đánh giá sau khi chốt mô hình. Giá trị 0 biểu thị ứng viên không nối với sự kiện tiêm đã biết. |
| `events.jsonl` | TV3, TV5 | Một dòng cho mỗi sự kiện tiêm hoặc lỗi audit. Tra ngược `event_index` trong danh sách đáp án của ảnh. `unlinked` là sự kiện chưa nối được, `wrong_status` là có ứng viên nhưng sai mã. |
| `overlays.jsonl` | TV4 | Một dòng cho mỗi ảnh. `coordinates` là XYXY chuẩn hóa, nhân với kích thước ảnh hiển thị ở bước vẽ. Ví dụ thật của đủ năm trạng thái ở [overlay_examples.json](../data/matching/overlay_examples.json). |
| `summary.json` | TV5 | Tổng số ảnh, box, cảnh báo đã đối chiếu, số đúng, precision theo loại và toàn bộ kèm `config` ngưỡng lần chạy. |
| `run_config.json` | Cả nhóm | Cấu hình ngưỡng (`match_iou`, `weak_iou`, `tight_iou`, `eval_iou`), đường dẫn đầu vào và danh sách ảnh `unconfirmed` cho lần chạy. |
| `val_threshold_report.json` | TV2, TV3, TV5 | Kết quả kiểm tra ngưỡng `0,30` / `0,75` trên Val (cả cảnh đông vật thể) và đối chiếu chéo `meta_train` (giữ Test độc lập). |
| `val_review_samples.json` | TV2, Reviewer | 25 mẫu Val (5 mẫu/nhóm) ở hai phía `0,30`, `0,75` và ca chồng lấp cảnh đông vật thể để reviewer đối chiếu trực tiếp. |
| `unconfirmed_images.json` | TV1 | Danh sách chi tiết 3 ảnh vắng bản ghi dự đoán kèm nhãn GT để TV1 kiểm tra log suy luận. |

**Quy tắc dùng trong lần chạy này.** Ghép một-một ở IoU ≥ 0,50 trước, theo IoU giảm dần rồi theo chỉ số hai phía để phân xử hòa. Ghép tiếp hai box cùng lớp còn dư ở 0,30 ≤ IoU < 0,50. Hai box cùng lớp đã ghép nhận mã LOOSE khi IoU < 0,75. Mọi dự đoán trong tệp TV1 đều được xét. Bộ ngưỡng `(0,30 / 0,50 / 0,75)` đã được kiểm tra trên Val (đối chiếu chéo A, giữ B độc lập) tại [val_threshold_report.json](../data/matching/val_threshold_report.json) và hỗ trợ tùy chỉnh qua `--weak-iou`, `--match-iou`, `--tight-iou`, `--eval-iou`.

**Chấm lỗi tiêm.** EXTRA, CLASS và LOOSE xác định đúng đối tượng qua chỉ số nhãn sau tiêm. MISSING yêu cầu dự đoán dư cùng lớp chồng lên box đã xóa với IoU ≥ 0,50. Cả hai phía đều chỉ được dùng một lần. Tử số là cảnh báo đúng đối tượng và đúng loại. Mẫu số gồm toàn bộ cảnh báo khác OK trên ảnh có trạng thái suy luận xác định, trước bước xếp hạng hoặc lọc cảnh báo của TV3. Với EXTRA được tạo bằng cách sao chép box, đáp án chỉ đích danh bản sao theo `noisy_index`.

## Ảnh chờ xác nhận và audit

Ba ảnh vắng bản ghi ensemble có `inference="unconfirmed"`. Các box nhãn của chúng vẫn có hàng trong bảng, với `status=null`. Nếu TV1 xác nhận ảnh đã chạy và trả về 0 box, truyền danh sách JSON các ID đó bằng `--confirmed-empty <file.json>`. Nếu ảnh thiếu suy luận, bổ sung kết quả TV1 vào tệp ensemble tương ứng và chạy lại.

Khi TV5 có danh sách ảnh Test dùng cho audit, truyền `--audit-ids <ids.json>` (mảng chuỗi). Khi có đáp án thống nhất, thêm `--audit-truth <truth.json>`. Tệp đáp án ánh xạ mỗi ID đã duyệt tới danh sách đối tượng có `error_type` và `bbox` XYXY chuẩn hóa. Ảnh đã duyệt sạch nhận danh sách rỗng. Mã phải thuộc bốn loại lỗi. Chế độ này xuất bảng riêng trong `data/matching/audit/`, ghép cảnh báo trên nhãn gốc với lỗi reviewer cùng loại, IoU ≥ 0,50, một-một. Dùng `--output <thư_mục>` để giữ kết quả của từng đợt.
