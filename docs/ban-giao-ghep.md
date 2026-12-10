# Bàn giao bảng ghép TV2 — bộ dữ liệu 50k (`yolov8s_da`)

> **Bộ dữ liệu đang dùng: 50.000 ảnh (BDD100K 50k + COCO Domain Adaptation), model `yolov8s_da`.**
> Mọi số liệu dưới đây là số **thật** đo trên bộ 50k, không phải bộ 10k cũ.

## 1. Chạy lại toàn bộ pipeline (từ thư mục gốc, Python 3, chỉ cần thư viện chuẩn)

```powershell
python -B src/injection/test_inject_errors.py
python -B src/matching/test_match.py

python src/injection/inject_errors.py `
    --gt data/annotations/gt_annotations_50k.json `
    --splits data/splits/splits_video_mapping.csv `
    --output data/injected

python src/matching/match.py `
    --gt data/annotations/gt_annotations_50k.json `
    --confirmed-empty data/predictions/confirmed_empty_images.json

python src/matching/analyze_val_thresholds.py `
    --gt data/annotations/gt_annotations_50k.json `
    --confirmed-empty data/predictions/confirmed_empty_images.json

python src/ranking/validate_inputs.py
python src/ranking/build_features.py
```

Hai nhóm tệp dẫn xuất **rất lớn** được đẩy lên Git bằng **Git LFS** (nhánh `tv1_yolov8_v2`), đồng thời **tái tạo được 100% – tất định** bằng hai lệnh cuối ở trên:

| Tệp | Kích thước | Lấy về |
| --- | ---: | --- |
| `data/matching/{meta_train,val,test}/{candidates,targets,events,images,overlays}.jsonl` | ~405 MB (15 tệp) | `git lfs install` + `git pull` |
| `data/features/box_features.sqlite` | 168,32 MB | `git lfs install` + `git pull` |

**TV3 lấy toàn bộ dữ liệu bàn giao (bao gồm cả tệp LFS):**

```powershell
git lfs install                # chỉ cần 1 lần cho mỗi máy
git checkout tv1_yolov8_v2
git pull origin tv1_yolov8_v2  # tải cả 16 tệp LFS (~573 MB)
```

Nếu chưa cài Git LFS hoặc không muốn tải 573 MB, vẫn có thể tái tạo y hệt bằng `python src/matching/match.py ...` và `python src/ranking/build_features.py` như mục 1.

## 2. Đầu vào đã chốt (nguồn: TV1, model `yolov8s_da`)

| Tệp | Nội dung |
| --- | --- |
| `data/annotations/gt_annotations_50k.json` | GT 50.000 ảnh, 990.759 box, 10 lớp, tọa độ XYXY chuẩn hóa |
| `data/splits/splits_video_mapping.csv` | 50.000 dòng, khớp `image_id`/`split`/`num_boxes` 100% với GT |
| `data/splits/splits_summary.json` | Thống kê 5 tập của bộ 50k + cấu hình `yolov8s_da` |
| `data/predictions/predictions_{meta_train,val,test}_ensemble.json` | Ensemble 3 fold, đúng 6 khóa Data Contract |
| `data/predictions/confirmed_empty_images.json` | 1 ảnh: `9b395867-4457889a` (tập `val`, 4 box GT, AI trả 0 box) |
| `data/predictions/predictions_clean_train_oof.json` | OOF cho Clean-Train (TV1 dùng để so sánh) |
| `data/injected/injection_summary_50k.json` | Báo cáo chỉ số tiêm lỗi 3 tập |
| `data/injected/{meta_train,val,test}_noisy.json` | Nhãn sau tiêm |
| `data/injected/{meta_train,val,test}_error_truth.json` | Nhật ký đáp án tiêm (4 loại × 6 biến thể con) |

**Quy mô 3 tập dùng cho LightGBM (đã kiểm chứng, `0` ảnh `unconfirmed`):**

| Tập | Ảnh | Session | Box GT | Box dự đoán | Ứng viên | Dương tính `is_injected=1` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `meta_train` | 11.245 | 6.386 | 221.685 | 235.921 | 287.325 | 4.706 |
| `val` | 4.542 | 2.554 | 89.347 | 95.182 | 115.917 | 1.593 |
| `test` | 6.655 | 3.827 | 133.415 | 141.863 | 172.971 | 3.040 |
| **Tổng** | **22.442** | **12.767** | **444.447** | **472.966** | **576.213** | **9.339** |

`clean_train` (22.557 ảnh / 3 fold) và `yolo_test` (5.001 ảnh, 80% khó / 20% dễ) **không** dùng cho LightGBM và **không** tiêm lỗi.

## 3. Kiểm tra Data Contract trước khi train (bắt buộc)

```powershell
python src/ranking/validate_inputs.py
```

Kết quả đã chạy trên bộ 50k (lưu tại `results/ranking/input_validation.json`):

```
meta_train: 287325/287325 usable, 4706 positive, 282619 negative, 0 errors
val:        115917/115917 usable, 1593 positive, 114324 negative, 0 errors
test:       172971/172971 usable, 3040 positive, 169931 negative, 0 errors
PASS
```

Điều kiện nghiệm thu: **`0 errors`** và **`excluded_candidates = 0`** trên cả 3 tập. Nếu một tệp `.jsonl` thiếu hoặc cũ, lệnh này báo lỗi ngay — chạy lại `match.py` rồi `build_features.py` theo mục 1.

## 4. ⚠️ Các tệp 10k CŨ — KHÔNG dùng cho bộ 50k

Các tệp dưới đây được sinh từ **bộ 10k và `yolov8n`** (ngày 03–06/12), **chưa** được train lại trên 50k. TV3 **phải bỏ qua** và train lại từ `box_features.sqlite` mới:

| Tệp cũ | Trạng thái |
| --- | --- |
| `models/lightgbm/**` (model, calibrator, config) | 10k — train lại |
| `data/predictions/lightgbm/**` | 10k — train lại |
| `data/splits/lightgbm_split_assignments.csv` | 10k — tạo lại |
| `results/ranking/lightgbm/**` | 10k — train lại |
| `data/queue/**`, `data/queue.json` | 10k — tạo lại |
| `results/ranking/queue_report.json` | 10k — tạo lại |
| `data/annotations/gt_annotations_10k.json` | Giữ để tham chiếu lịch sử |

Chỉ hai tệp sau là **số liệu 50k đã xác nhận** và được phép dùng ngay:
- `results/ranking/input_validation.json`
- `data/splits/splits_summary.json`

## 5. Đọc kết quả ghép

Mỗi thư mục split trong `data/matching/` chứa JSON Lines, mỗi dòng một bản ghi UTF-8. Chỉ số box bắt đầu từ 0 và tính trong từng ảnh. Khóa nối bảng ứng viên với đáp án là bộ ba `(split, image_id, candidate_index)` trong cùng lần chạy, cùng nguồn nhãn.

| Tệp | Người dùng | Cách dùng |
| --- | --- | --- |
| `images.jsonl` | Cả nhóm | Một dòng cho mỗi ảnh, kể cả ảnh rỗng. Kiểm tra số box và trạng thái suy luận trước khi dùng. |
| `candidates.jsonl` | TV3 | Một hàng cho mỗi cặp hoặc mỗi box dư. Chỉ số, lớp và box vắng ở một phía nhận `null`. |
| `targets.jsonl` | TV3, TV5 | Nối cột `is_injected` làm nhãn đích (train `meta_train`, calibrate/tune `val`, đánh giá `test`). Giá trị 0 = ứng viên không nối với sự kiện tiêm đã biết. |
| `events.jsonl` | TV3, TV5 | Một dòng cho mỗi sự kiện tiêm. `unlinked` = chưa nối được, `wrong_status` = có ứng viên nhưng sai mã. |
| `overlays.jsonl` | TV4 | Một dòng cho mỗi ảnh; `coordinates` là XYXY chuẩn hóa. Ví dụ 5 trạng thái: `overlay_examples.json`. |
| `summary.json` | TV5 | Tổng ảnh/box, cảnh báo, số đúng, precision theo loại + `config` ngưỡng lần chạy. |
| `run_config.json` | Cả nhóm | Ngưỡng (`match_iou`, `weak_iou`, `tight_iou`, `eval_iou`), đường dẫn đầu vào, danh sách `unconfirmed`. |

**Quy tắc ghép (đã kiểm chuẩn trên `val`, giữ nguyên `(0,30 / 0,50 / 0,75)`).** Ghép 1-1 ở IoU ≥ 0,50 trước, theo IoU giảm dần rồi theo chỉ số hai phía để phân xử hoà. Ghép tiếp hai box cùng lớp còn dư ở `0,30 ≤ IoU < 0,50`. Hai box cùng lớp đã ghép nhận `LOOSE` khi IoU < 0,75. Cảnh báo: `MISSING` (đỏ), `EXTRA` (cam), `CLASS` (vàng), `LOOSE` (tím), `OK` (xanh lá).

## 6. Chấm lỗi tiêm (trước bước xếp hạng)

Tử số = cảnh báo đúng đối tượng **và** đúng loại. Mẫu số = toàn bộ cảnh báo khác `OK` trên ảnh có trạng thái suy luận xác định. `EXTRA` tạo bằng sao chép box thì đáp án chỉ đích danh bản sao theo `noisy_index`.

Kết quả trên bộ 50k (`data/matching/*/summary.json`):

| Tập | Cảnh báo | Đúng loại & vị trí | Explanation Precision |
| --- | ---: | ---: | ---: |
| `meta_train` | 198.846 | 4.016 | **2,02%** |
| `val` | 80.194 | 1.381 | **1,72%** |
| `test` | 119.858 | 2.574 | **2,15%** |

Theo từng loại/biến thể (tỉ lệ nối đúng): `EXTRA/bg_fp` **100%**, `EXTRA/exact_dup` 89–96%, `EXTRA/near_dup` 81–86%, `CLASS` 69–74%, `LOOSE` 64–78%, `MISSING` 54–56% (phần còn lại là `unlinked` do AI cũng bỏ sót vật thể bị xoá).

> Chỉ số này đo khả năng **giải thích lỗi tiêm ở mức box**, **không** phải Recall@20% của hàng đợi. Recall hàng đợi và độ đúng trên audit cần phép đánh giá riêng (mục 7).

## 7. Ảnh audit và xác nhận rỗng

- Bộ 50k có **`0` ảnh `unconfirmed`**: mọi ảnh của 3 tập đều có bản ghi dự đoán, trừ `9b395867-4457889a` đã được TV1 xác nhận suy luận ra 0 box (`confirmed_empty_images.json`). Vì vậy `unconfirmed_images.json` là **mảng rỗng**.
- Khi TV5 có danh sách ảnh `test` dùng cho audit: `--audit-ids <ids.json>` (mảng chuỗi).
- Khi có đáp án thống nhất: thêm `--audit-truth <truth.json>` (ánh xạ mỗi ID tới danh sách `{error_type, bbox}`; ảnh sạch nhận `[]`). Chế độ này xuất bảng riêng trong `data/matching/audit/`, ghép cảnh báo trên nhãn gốc với lỗi reviewer cùng loại, IoU ≥ 0,50, 1-1.
- Dùng `--output <thư_mục>` để giữ kết quả của từng đợt.
