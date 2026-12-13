# Logic công cụ bám biên và các điểm tích hợp với main

[Hướng dẫn chạy và kết quả thử](ban-giao-tool-bo-vien-pixel.md) · [Kế hoạch phát triển theo phase](ke-hoach-phat-trien-cong-cu-review.md)

**Phạm vi ngày 13/12/2026** — Nhánh `tool-bo-viền-pixel` tại [9645681](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/commit/96456813c29d896018f1aa74ceb62c380ab6d5cb) dùng `R` cho khung và tự tính sau khi thả vòng khoanh `L`. `Enter` áp dụng vào bộ nhớ. `Ctrl+S` gửi toàn bộ nhãn cuối của ảnh. Phép tính biên chạy trong trình duyệt.

| Phiên bản | Mã đã có | Điểm chưa ghép |
| --- | --- | --- |
| [Nền 05e4aec](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/tree/05e4aec) | Nguồn của nhánh công cụ và API review ở mục 1–2 | Các bảng mô tả nền dùng liên kết cố định ở commit này |
| [Nhánh công cụ 9645681](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/tree/9645681) | Bám biên, khoanh, tô sửa, đo thời gian, lưu quyết định và đa giác | Các mục 3–5, 7–8 mô tả phần đã viết. Dùng bộ 1.438 ảnh |
| [main 10e7044](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/tree/10e7044) | Đã gộp [Luna d0433a0](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/tree/d0433a0) và [TV5 3b8e67b](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/tree/3b8e67b). Hàng đợi web có 6.655 ảnh | Mục 6 và TV5 hướng dẫn tích hợp sau này. Chưa có bản chạy kết hợp với công cụ |

## 1. Phase 0 · Luồng nền ở 05e4aec

Ứng dụng chạy ở `frontend/` (Vue 3, Pinia, Vue Konva) và `backend/` (Java 21, Spring Boot, MySQL). Thư mục `app/` chứa bộ khung React/FastAPI riêng. Các đường dẫn Java viết gọn trong tài liệu nằm dưới `backend/src/main/java/com/reviewer/`.

| Điểm nối hiện có | Trách nhiệm và chi tiết cần giữ |
| --- | --- |
| [scripts/import_ai.py](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/05e4aec/scripts/import_ai.py#L19) → [QueueService.java](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/05e4aec/backend/src/main/java/com/reviewer/service/QueueService.java#L5) | Bộ chuyển đổi ghi `queue.json` dạng `xyxy_normalized`. Spring đọc từ `DATA_DIR` (mặc định `../data`) khi khởi động, tính SHA-256 từ nội dung tệp và dùng làm phiên bản hàng đợi. |
| [frontend/src/main.js](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/05e4aec/frontend/src/main.js) → [pages/Workspace.vue](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/05e4aec/frontend/src/pages/Workspace.vue#L373) | Route `/review/:id` nhận ID phiên. Workspace gọi `store.load()` rồi `go()`. Admin, phiên thiếu nhiệm vụ hoặc đã kết thúc được chuyển tới tổng kết. |
| [store/review.js](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/05e4aec/frontend/src/store/review.js#L3) | `useReview()` lưu phiên, hàng đợi và tiến độ. `detail(imageId)` lấy đồng thời chi tiết ảnh và kết quả cũ. `save(data)` chỉ cập nhật cặp `image_id`, `review_status` trong `store.results`. |
| [services/api.js](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/05e4aec/frontend/src/services/api.js) → [AnnotationCanvas.vue](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/05e4aec/frontend/src/components/AnnotationCanvas.vue#L82) | `imageBlob(sessionId, id)` tải ảnh có xác thực. Canvas tạo `bitmap` từ Blob, phát `loaded` theo thời gian tải. Workspace đặt `ready` sau khi ảnh tải xong. |
| [ReviewController.java](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/05e4aec/backend/src/main/java/com/reviewer/controller/ReviewController.java#L15) → [ReviewService.java](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/05e4aec/backend/src/main/java/com/reviewer/service/ReviewService.java#L24) | Server kiểm tra phiên, ảnh thuộc nhiệm vụ và phiên bản hàng đợi. Khi lưu, server tự lấy nhãn gốc, ghi kết quả và log trong cùng giao dịch. |
| [ReviewResult.java](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/05e4aec/backend/src/main/java/com/reviewer/entity/ReviewResult.java#L3) → [Summary.vue](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/05e4aec/frontend/src/pages/Summary.vue#L1) | Bảng `review_results` lưu ba danh sách JSON dưới dạng `LONGTEXT`. Summary đọc danh sách kết quả đầy đủ, đếm `confirmed_errors`, tính thời gian mỗi ảnh và xuất JSON. |

### Kiểm tra dữ liệu trước khi bắt đầu

Tại `05e4aec`, `data/queue.json` có 1.438 ảnh và 36.402 ứng viên. [Bản xuất của pipeline](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/05e4aec/results/ranking/queue_report.json#L2) có 6.655 ảnh và 172.971 ứng viên. Mỗi lần thử dùng một bộ `queue.json` và ảnh tương ứng. Kiểm tra `GET /api/v1/dataset`, đối chiếu `version` với `session.queue_version`, rồi kiểm tra kích thước ảnh tải về với `item.width`, `item.height`. Nếu thay hàng đợi, khởi động lại backend và tạo nhiệm vụ, phiên phù hợp với phiên bản mới.

Hai mẫu tra được trong hàng đợi web là `37eac3cc-7feb95a9` có `MISSING` ở ID `"3"`, `"4"` và `1e47a961-461cecd8` có `LOOSE` ở ID `"0"`. Cả hai ID mẫu đều vắng trong hàng đợi Test 6.655 ảnh. Khi đổi dữ liệu, tìm ứng viên mới theo trạng thái trong chính hàng đợi vừa nạp. Chọn thêm một vùng trống do reviewer tự phát hiện để thử đường tạo mới.

## 2. Hợp đồng API hiện có

Axios dùng `VITE_API_BASE_URL` hoặc `/api/v1`, tự gắn Bearer token. Trong mã Vue, ghép hậu tố với `sessionPath(store.session.id)` và mã hóa ID ảnh bằng `encodeURIComponent`. Bảng dưới dùng đường dẫn tương đối sau `/api/v1/review-sessions/{id}`.

| Phương thức và hậu tố | Nơi gọi | Kết quả |
| --- | --- | --- |
| `GET /queue?page=0&size=20` | `store.more()` | `content`, `total_elements`, `has_more`. Mỗi trang tối đa 20 ảnh |
| `GET /progress` | `store.load()` | Trạng thái từng ảnh phục vụ danh sách bên trái |
| `GET /images/{image}` | `store.detail()` | `image_id`, kích thước, `original_labels` và các gợi ý `boxes` khi được phép |
| `GET /results/{image}` | `store.detail()` | Kết quả đã lưu. Khi chưa có, service trả `null`, thân HTTP có thể rỗng |
| `GET /images/{image}/file` | `imageBlob()` | Byte ảnh gốc. `image_path` được xử lý ở server |
| `POST /results` | `saveReview()` → `store.save()` | Tạo hoặc cập nhật kết quả cho cặp phiên và ảnh, trả kết quả đầy đủ |
| `DELETE /results/{image}` | `undoResult()` | Ghi `UNDO_RESULT`, xóa toàn bộ kết quả hiện tại của ảnh, trả 204 |
| `POST /logs` | `store.event()` | Nhận `image_id`, `action`, `duration_ms`. Chỉ chấp nhận `OPEN`, `EDIT`, `UNDO`, `NAVIGATE`, `LOAD` |
| `GET /results` và `GET /export/logs` | Summary | Kết quả toàn phiên và log CSV |

### Ví dụ lưu một vật thể bị sót

Ảnh `37eac3cc-7feb95a9` có kích thước 1280 × 720. Hàng sau trích từ `boxes` trong Git. ID nằm ở **cấp ngoài** của ứng viên.

```json
{
  "box_id": "3",
  "status": "MISSING",
  "original": null,
  "predicted": {
    "category": "car",
    "coordinates": [0.258233, 0.372999, 0.415377, 0.494467],
    "confidence": 0.827738
  }
}
```

Giả sử reviewer đã áp dụng một khung mới cho xe `"3"` và tự đánh dấu lỗi `MISSING`. Đây là body mẫu hợp lệ về cấu trúc cho `POST /results`. Ba nhãn đầu lấy từ dữ liệu gốc. Khung thứ tư và thời gian là số minh họa. Gợi ý `"4"` chưa được nhận nên chưa xuất hiện trong nhãn cuối.

```json
{
  "image_id": "37eac3cc-7feb95a9",
  "review_status": "edited",
  "duration_ms": 8420,
  "corrected_labels": [
    {"box_id":"0","category":"car","coordinates":[0.707182,0.355537,0.999241,0.581193],"confidence":null},
    {"box_id":"1","category":"car","coordinates":[0.028169,0.370106,0.301326,0.510933],"confidence":null},
    {"box_id":"2","category":"traffic sign","coordinates":[0.930952,0.008325,0.999691,0.205967],"confidence":null},
    {"box_id":"3","category":"car","coordinates":[0.2625,0.375,0.40625,0.4875]}
  ],
  "confirmed_errors": [{"box_id":"3","code":"MISSING"}],
  "suggestion_decisions": [{"box_id":"3","label_id":"3","decision":"modified","source":"refine"}]
}
```

- [ResultRequest.java](../backend/src/main/java/com/reviewer/dto/ResultRequest.java) nhận `imageId`, `reviewStatus`, `durationMs`, `correctedLabels`, `confirmedErrors` và `suggestionDecisions` tùy chọn. Jackson dùng `SNAKE_CASE`. Các mảng dùng `JsonNode` nên các khóa bên trong như `box_id` được truyền đúng tên.
- ID của nhãn là chuỗi, duy nhất trong ảnh và có thể là `"0"`. `coordinates` là bốn số hữu hạn trong [0, 1] với `x1 < x2`, `y1 < y2`. Dùng danh sách `classes` trong Workspace khớp với danh sách ở `ReviewService.save()`. Giữ nguyên lớp đang sửa, kể cả các tên `bike`, `motor`, `bicycle`, `motorcycle` được hỗ trợ.
- Workspace hiện gửi `confirmed` hoặc `edited`. API còn nhận `skipped`. `duration_ms` là thời gian hoạt động của ảnh, tính bằng mili giây và không âm. `confirmed_errors` chứa các lỗi người dùng xác nhận bằng `setErrors()`. Backend hiện kiểm tra mã thuộc `MISSING | EXTRA | CLASS | LOOSE`. Một lỗi `EXTRA` có thể tham chiếu nhãn đã xóa.
- Server trả thêm `review_mode`, `image_rank`, `reviewed_at`, `original_labels`. Khi tải lại, `reset(old)` ưu tiên `old.corrected_labels` và `old.confirmed_errors`. Mảng nhãn rỗng đã lưu là kết quả hợp lệ.

## 3. Phase 1–2 · Frontend trên nhánh công cụ

### Phân công xử lý

| Tệp | Thành phần nền | Thành phần của công cụ |
| --- | --- | --- |
| `frontend/src/pages/Workspace.vue` | `labels`, `errors`, `resolvedAI`, `selected`, `objects`, `tool`, `history`, `canEdit`, `key()` | Giữ `refineDraft`, điều phối `startRefine()`, `applyRefine()`, `cancelRefine()`. Đặt nút cạnh công cụ vẽ và trong dòng vật thể phù hợp |
| [AnnotationCanvas.vue](../frontend/src/components/AnnotationCanvas.vue) | `bitmap`, `pos()`, `rect()`, `fit()`, `focus()`, `reveal()` | Vẽ vòng, contour, cọ và đa giác. Phát `lasso-end`, `context-menu`, `stroke-end`, `poly-anchor-pick` và `poly-segment-end`. Xuất `readCrop(roi)` cho Workspace |
| [refine.js](../frontend/src/services/refine.js) | — | Dựng và nới vùng cắt, quản lý yêu cầu, chuyển RGBA sang Worker, hủy hoặc trả lỗi khi quá 10 giây |
| [refine.worker.js](../frontend/src/workers/refine.worker.js) | — | Nạp OpenCV.js, tính GrabCut, lọc vùng và trả kết quả theo mã yêu cầu. Giải phóng bộ nhớ ảnh sau mỗi lượt |
| `frontend/src/store/review.js` | `detail()`, `save()`, `event()` | Giữ tiến độ ở Pinia. Mặt nạ và nét nháp chỉ sống trong Workspace đang mở |

Trong template hiện tại, `:resolved-ai="resolvedAI"` truyền tới prop `resolvedAi`. Giữ cách viết này. `draft` bên trong Canvas đang phục vụ kéo hình chữ nhật, dùng trạng thái riêng cho vòng khoanh. Đặt `tool` thành `lasso` khi vẽ tự do để tránh kéo toàn bộ stage. Lớp phủ xem trước đặt `listening: false` để nhận đúng sự kiện bên dưới.

### Chọn nguồn và giữ đúng ID

| Tình huống | Vùng bắt đầu | Khi áp dụng |
| --- | --- | --- |
| `MISSING` chưa có nhãn | `row.ai.predicted.coordinates` và lớp dự đoán | Thêm nhãn bằng `row.id`, đánh dấu gợi ý đã xử lý |
| `LOOSE` còn nhãn | Ưu tiên `row.label.coordinates`, có thể nới vùng theo khung dự đoán | Thay hình học trên nhãn cùng ID, giữ lớp reviewer đã chọn |
| Khung đã kéo tay hoặc gợi ý đã nhận | Dùng `row.label` hiện tại | Thay hình học tại chỗ, giữ ID và các trường khác |
| Khoanh mới trên vùng trống | Vòng kín và lớp từ hộp chọn `drawClass` | Tạo ID bằng cơ chế của `add()` đúng một lần khi áp dụng |
| Khoanh lại một gợi ý đang chọn | Lệnh **Khoanh lại vật thể này** gắn rõ ID đích | Dùng ID đích, tránh tạo thêm một nhãn cho cùng vật thể |

Tách lệnh **Tạo mới** khỏi **Khoanh lại**. Khi bắt đầu tạo mới, xóa liên kết với lựa chọn cũ. Dòng chỉ còn mã lỗi sau khi xóa nhãn không còn đủ dữ liệu để bám biên. `CLASS` và `EXTRA` tiếp tục dùng thao tác đổi lớp hoặc xóa đang có.

### Vòng đời bản nháp

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Drawing: Khoanh tự do
    Drawing --> Computing: Thả vòng hợp lệ
    Idle --> Selected: Chọn khung
    Selected --> Computing: R hoặc Bám biên
    Computing --> Preview: Kết quả đúng yêu cầu
    Computing --> Selected: Lần đầu thất bại
    Computing --> Preview: Khôi phục khi tính lại thất bại
    Preview --> Computing: Thêm nét Giữ hoặc Loại
    Preview --> Edited: Enter
    Preview --> Selected: Esc
    Selected --> Idle: Hủy vùng chọn
    Computing --> Idle: Đổi ảnh hoặc hủy
    Edited --> Idle: Lưu thành công
    Edited --> Edited: Lưu thất bại
```

- `refineDraft` giữ ID phiên, `image_id`, ID đích hoặc mã nháp tạo mới, lớp, vòng khoanh, nét cọ, phiên bản đầu vào và kết quả xem trước. Mỗi lần tính tăng một số thứ tự riêng. `requestId` trong `go()` và `token` trong Canvas hiện chỉ bảo vệ tải chi tiết và tải ảnh.
- Lúc nhận kết quả **và** lúc nhấn `Enter`, so lại phiên, ảnh, ID đích, phiên bản đầu vào và số thứ tự. Đổi đích, sửa khung nguồn, vẽ lại, hủy, `reset()` hoặc unmount phải vô hiệu hóa yêu cầu cũ. Chỉ yêu cầu mới nhất được phép kết thúc trạng thái đang tính.
- `hasActiveDraft` bao gồm cả `refineDraft` và `polyEdit`. Trong lúc tính, `preview` được đặt về `null`. Khóa cọ, nút Áp dụng, thao tác hoàn tác nét và kiểm tra `draft.computing` khi nhấn `Enter`. Khi tính lại thất bại, khôi phục vùng cắt, nét và viền cũ với `requestSeq` và `requestId` mới nhất để bản xem trước vẫn áp dụng được.
- `key(e)` xử lý `R` và menu chuột phải gọi cùng `startRefine()`. `L` bắt đầu khoanh mới. `handleLassoEnd()` đi thẳng vào `executeRefine()`. `Esc` bỏ nháp, `Ctrl/Cmd+Z` lùi nét hoặc hủy nháp nếu hết nét. Giao diện chặn lưu và xóa khi còn bản xem trước. Khi ghép Luna cần giữ bộ lọc `.agent-widget`.

### Áp dụng nguyên tử trong Workspace

Trong [Workspace.vue](../frontend/src/pages/Workspace.vue), `applyRefine()` thực hiện các bước sau.

1. Kiểm tra quyền sửa, `preview`, `computing` và `isCurrent(draft)`. Kiểm tra lớp, hình học, ID đích và việc ứng viên `MISSING` đã được nhận hay chưa.
2. Chọn tất cả vùng hoặc chỉ vùng chính. Nếu có đúng một contour hợp lệ, [polygon.js](../frontend/src/services/polygon.js) tạo đa giác chuẩn hóa và khung khít. Trường hợp còn lại dùng khung bao và ghi nhận việc bỏ đa giác cũ.
3. `existing` thay đúng phần tử ở ID hiện hữu. `missing` thêm bằng ID gợi ý. `new` sinh ID qua `createManualId()` khi áp dụng. Chỉ gọi `snapshot()` một lần cho cả nhãn và quyết định.
4. Nếu sửa từ ứng viên, ghi `modified/refine`. Vật thể tự tạo không sinh quyết định cho AI. `setErrors()` vẫn do reviewer chọn riêng. Chốt lượt đo và dọn bản nháp.

**Chế độ ẩn AI** — Canvas hiển thị `labels` bên ngoài điều kiện `!blind` và chỉ vẽ `predictions` trong phiên có hỗ trợ. Backend dùng ID trung tính như `label-1`, bỏ `boxes`. Công cụ bám biên, `N` và các lệnh dựa vào gợi ý bị ẩn. Đo Phase 3 với hai nhóm cùng điều kiện hiển thị.

## 4. Phase 1–3 · Tính viền từ pixel ảnh gốc

### Tọa độ và phép tính

1. Lấy điểm từ `pos()` dùng `stage.getRelativePointerPosition()`. Điểm đã ở hệ tọa độ của ảnh đang vẽ. Không chia thêm cho zoom hoặc trừ offset lần nữa. Kiểm tra kích thước thật của `bitmap` khớp với metadata trước khi đọc pixel.
2. Tính vùng cắt ROI từ khung hoặc vòng khoanh, cộng một dải nền xung quanh và chặn trong biên ảnh. Làm tròn xuống ở trái/trên, lên ở phải/dưới. Dùng canvas phụ đọc `bitmap` gốc để tránh lấy chữ hoặc màu của overlay. Trừ gốc ROI khi đưa điểm vào thuật toán.
3. Với vòng khoanh, đặt phần ngoài vòng là nền chắc chắn, phần trong là vật thể có thể có. Với khung bị cắt, nới vùng tìm kiếm trước khi gán nền. Ghi đè mẫu chắc chắn theo nét **Giữ** và **Loại**, nét sau thắng khi chồng nhau. Kiểm tra đủ mẫu nền và vật thể. Nếu thiếu, trả về để reviewer nới vùng hoặc tô thêm.
4. Chạy [GrabCut với mặt nạ khởi tạo](https://docs.opencv.org/4.x/d8/d83/tutorial_py_grabcut.html). Giữ pixel thuộc vật thể chắc chắn hoặc có khả năng thuộc vật thể. Giới hạn kết quả theo vòng khoanh. Nếu có nhiều vùng tách rời, ưu tiên vùng chứa điểm Giữ, hoặc yêu cầu chọn vùng khi còn mơ hồ. Vùng rỗng, sai kích thước hoặc vượt thời gian đều giữ nguyên nhãn trước khi tính.
5. Vẽ mặt nạ theo gốc ROI. Khung bao dùng biên phải và dưới **loại trừ**. Với chỉ số pixel cục bộ lớn nhất là `maxX`, `maxY`, cộng 1 trước khi chuẩn hóa. Viền xem trước dùng pixel ảnh gốc, khung lưu dùng tọa độ chuẩn hóa.

```js
function normalizedBounds(roi, bounds, width, height) {
  return [
    (roi.x + bounds.minX) / width,
    (roi.y + bounds.minY) / height,
    (roi.x + bounds.maxX + 1) / width,
    (roi.y + bounds.maxY + 1) / height
  ]
}
```

Ví dụ trên ảnh 1280 × 720, gốc ROI là `(320, 260)`. Mặt nạ chiếm các cột 16–199 và hàng 10–90, tính cả hai đầu. Khung theo pixel là `[336, 270, 520, 351]`. Kết quả `[0.2625, 0.375, 0.40625, 0.4875]` khớp nhãn `"3"` ở mục 2.

### Giao tiếp với Web Worker

Gói `@techstark/opencv-js` được khóa ở `5.0.0-release.1`. [sync-opencv.mjs](../frontend/scripts/sync-opencv.mjs) chép thư viện vào `public/vendor` khi cài, chạy dev hoặc build. Worker nạp `/vendor/opencv.js` từ gốc website. Không có endpoint `/refine`. Mặc định Worker thu nhỏ cạnh dài về tối đa 240 pixel để chạy 3 vòng GrabCut, rồi đưa mặt nạ về kích thước vùng cắt. Kết quả vì vậy là ước lượng theo pixel, cần xem lại ở vật nhỏ và chi tiết mảnh.

| Dữ liệu | Quy ước |
| --- | --- |
| Đầu vào chung | `request_id`, `roi: {x,y,width,height}`, `outline` là danh sách cặp tọa độ cục bộ của vòng hoặc bốn góc khung, `strokes` là danh sách `{mode, points, radius}`. Điểm và bán kính tính bằng pixel ROI. `mode` là `keep` hoặc `remove` |
| Worker trong trình duyệt | Nhận thêm pixel RGBA của ROI. Chuyển sang ảnh ba kênh cho GrabCut. Trả mặt nạ hoặc đường viền cục bộ và `bounds` từ pixel mặt nạ. Thu hồi bộ nhớ OpenCV khi hoàn tất hoặc lỗi |
| Nhiều thành phần | Lọc theo nét Giữ nếu có vùng phù hợp, sắp giảm dần theo diện tích. Trả `componentCount`, `primaryBounds` và `primaryContours`. Chọn **Chỉ vùng chính** để giữ một đa giác hoặc dùng khung bao chung |
| Đầu ra dùng chung | `request_id`, `bounds: {minX,minY,maxX,maxY}`, `contours` là các đường viền theo pixel cục bộ. Bộ điều phối cộng gốc ROI một lần và tính `preview.coordinates`. Lệnh tính viền chỉ tạo bản xem trước |

### Đo ở Phase 3

[phase3Metrics.js](../frontend/src/services/phase3Metrics.js) và [Phase3BenchmarkDrawer.vue](../frontend/src/components/Phase3BenchmarkDrawer.vue) lưu lượt đo, manifest trong `localStorage` và xuất CSV/JSON. Khi khoanh mới, `startLassoNew()` đặt mốc đầu. `handleLassoEnd()` dùng lại lượt đo qua `finishingLasso` nên `total_ms` bao gồm thời gian vẽ. Ghi riêng độ trễ lần đầu, cọ, lần tính lại, phương pháp hoàn tất, IoU nếu có khung tham chiếu. `duration_ms` của API vẫn đo cả ảnh. Trước khi kết luận, kiểm đủ 20 cặp và đối chiếu lượt bỏ dở vì hàm tổng hợp loại `abandoned`.

## 5. Lưu, khôi phục và xử lý lỗi

- [`saveReview()`](../frontend/src/pages/Workspace.vue) xác định `edited` qua quyết định, trạng thái đã xử lý, lỗi, số nhãn, lớp, tọa độ và đa giác. Lưu thành công mới xóa `history` và đặt `lastSaved`. Khi mất phản hồi, frontend đọc lại kết quả và dùng `remoteMatchesPayload()` trước khi báo đồng bộ. Nếu dữ liệu khác, giữ bản sửa để thử lại.
- [`ReviewService.save()`](../backend/src/main/java/com/reviewer/service/ReviewService.java) khóa phiên của người dùng, kiểm tra trạng thái, phiên bản, ảnh thuộc nhiệm vụ và kết quả đã chốt ở phiên trước. Khóa duy nhất là `(session_id, image_id)` và `(final_task_id, image_id)`. Với `skipped`, `finalTaskId` là null.
- Nếu mất phản hồi sau khi gửi, đọc lại `GET /results/{image}` và đối chiếu trạng thái, nhãn và lỗi trước khi gửi lại. Một lần lưu lặp có thể thêm log dù chỉ có một dòng kết quả. Khi sửa từ hai tab, khóa phiên tuần tự hóa ghi nhưng chưa phát hiện bản sửa bắt nguồn từ dữ liệu cũ.
- Phân biệt hoàn tác nét cọ, hoàn tác thay đổi ở `history` và `undoResult()`. Hàm cuối dùng `lastSaved`, có thể là ảnh vừa xem trước đó. Khi còn nháp, chặn cả nút và phím đi vào `undoResult()`. Muốn hoàn tác kết quả đã lưu phải chỉ đúng ảnh và cho reviewer biết thao tác này xóa cả kết quả.
- `400` cho dữ liệu sai, `401` đi qua xử lý đăng nhập hiện tại, `403/404` khi ảnh hoặc phiên không truy cập được, `409` khi phiên, phiên bản hoặc kết quả xung đột. Hiện thông báo từ `message(error)`. Khi gặp xung đột, giữ bản sửa để đối chiếu trước khi nạp lại, tránh tự gửi đè.

## 6. Khi ghép Luna · Hai đường ghi trên cùng một ảnh

### Hành vi đã có trên nhánh Hermes

| Luồng | ID và dữ liệu | Thời điểm ghi |
| --- | --- | --- |
| Workspace → `accept(row)` | Dùng ID ứng viên, ví dụ `"3"`. Hành động nhận khung không tự thêm mã lỗi | Tạo snapshot trên trình duyệt. Reviewer bấm lưu sau |
| [Luna → `agentPreview()`](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/d0433a0/frontend/src/pages/Workspace.vue#L432) | Gán `agentProposal` từ `proposed_labels[0]` hoặc dựng dấu `REMOVE` | Chỉ vẽ lên canvas |
| [Luna → `agentApprove()`](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/d0433a0/frontend/src/pages/Workspace.vue#L382) | `POST /api/v1/agent/proposals/{id}/accept` với `session_id`. [Java](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/d0433a0/backend/src/main/java/com/reviewer/agent/AgentService.java#L933) thêm nhãn `"agent-3"` cho `ADD_BOX`, ghi lỗi theo ID nguồn `"3"` | Gọi `ReviewService.save()` ngay sau khi reviewer xác nhận. Trả về `result` và đặt proposal thành `ACCEPTED` |
| Luna → `agentReject()` | `POST /api/v1/agent/proposals/{id}/reject` đổi trạng thái proposal | Chỉ bác đề xuất Luna. Đây là quyết định riêng với việc bác cảnh báo gốc trong Workspace |

[Java kiểm tra đề xuất](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/d0433a0/backend/src/main/java/com/reviewer/agent/AgentService.java#L835) theo đúng bằng chứng của từng mã. `MISSING → ADD_BOX`, `LOOSE → EDIT_BOX`, `CLASS → CHANGE_CLASS`, `EXTRA → REMOVE_BOX`. Nhãn đề xuất chỉ nhận đúng ba khóa `box_id`, `category`, `coordinates`. Với `ADD_BOX` và `EDIT_BOX`, tọa độ đề xuất phải khớp dự đoán. Đường biên đã được reviewer chỉnh đi qua `applyRefine()` rồi `saveReview()`. Giữ nguyên kiểm tra bằng chứng của Luna.

### Thiết kế chống trùng khi bật đồng thời

Dùng khóa liên kết **(phiên, ảnh, ID ứng viên nguồn)**. ID nhãn đầu ra có thể khác ID nguồn. Chỉ áp dụng quy tắc hai ID cho ứng viên `MISSING` tồn tại trong đúng ảnh. Không cắt tiền tố tùy ý trên nhãn thủ công.

| Nhãn tìm thấy cho nguồn `"3"` | Xử lý đề xuất |
| --- | --- |
| Chưa có, chưa quyết định | Cho phép chọn một trong hai luồng. Khi một bên đã ghi, kiểm tra lại ở bên còn lại |
| Chỉ có `"3"` | Dùng nhãn này để sửa. Ngăn Luna tạo thêm `"agent-3"` |
| Chỉ có `"agent-3"` | Đánh dấu gợi ý `"3"` đã xử lý. Khi bám biên trên nhãn đó, đặt `targetId = "agent-3"`, `kind = "existing"`, giữ `candidateId = "3"` |
| Cả hai ID | Báo xung đột và cho reviewer chọn nhãn giữ lại. Không tự xóa một nhãn dựa vào thứ tự |
| Đã bác cảnh báo nguồn | Bỏ qua khi duyệt bằng `N`. Muốn xử lý lại phải mở lại quyết định nguồn |

- **Vue** kiểm tra lúc khôi phục, tạo danh sách `objects`, nhận gợi ý và áp dụng. Dùng `candidateId` khi liên hệ Luna và ghi lỗi của gợi ý, dùng `targetId` để sửa đúng phần tử trong `labels`. Cập nhật cả `resolvedAI` khi server trả kết quả chấp nhận. Việc kiểm tra ID là bước ưu tiên trước khi có lưu quyết định ở Phase 4.
- **Python** mở rộng [`suggest_correction()`](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/d0433a0/src/agent/tools.py#L524) để xem cả hai ID trong `current_annotations`. **Java** kiểm tra tương tự khi kiểm tra bằng chứng và khi dựng [`proposalRequest()`](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/d0433a0/backend/src/main/java/com/reviewer/agent/AgentService.java#L951) dưới khóa phiên. Ở `ReviewService.save()`, từ chối trường hợp lưu đồng thời hai nhãn cho cùng nguồn. Để tránh ghi đè từ hai tab, nên thêm kiểm tra phiên bản kết quả khi mở rộng API lưu.
- **Bản nháp và chat.** Duy trì riêng `draft` của công cụ vẽ box, `refineDraft` của bám biên và `agentProposal` của Luna. Trong [`AgentPanel`](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/d0433a0/frontend/src/pages/Workspace.vue#L596), mở rộng `dirty` thành `history.length > 0 || hasActiveRefine`. Khi bắt đầu bám biên, ẩn xem trước Luna. Khi còn nháp, chặn xem đề xuất khác và kiểm tra lại trước lẫn sau hộp xác nhận của `agentApprove()`, `agentApplyPlan()`. Chặn cả `agentCancelPlan()` khi hủy kế hoạch đã áp dụng vì hàm này có thể gọi `go(0, true)`.
- **Chế độ ẩn AI.** [Canvas trên Hermes](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/d0433a0/frontend/src/components/AnnotationCanvas.vue#L100) vẫn đặt vòng nhãn tay dưới `!blind` và vẽ `proposal` bên ngoài điều kiện này. Hiển thị nhãn tay trong cả hai chế độ, đặt dự đoán và lớp Luna dưới điều kiện `!blind`. Các phím của Workspace bỏ qua sự kiện từ `.agent-widget`.
- **Đề xuất cũ.** [`acceptProposal()`](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/d0433a0/backend/src/main/java/com/reviewer/agent/AgentService.java#L487) kiểm tra phiên, quyền, trạng thái `PENDING`, phiên bản hàng đợi và hash ảnh trước khi lưu. Nếu nhận `409 proposal_stale`, tải lại dữ liệu đã lưu sau khi giải quyết nháp, rồi yêu cầu đề xuất mới. Xóa kết quả ảnh bằng `undoResult()` không tự đưa proposal đã nhận về trạng thái chờ.

### Cùng nguồn dữ liệu cho Java và Python

Spring đọc `DATA_DIR/queue.json`. [Loader Python](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/d0433a0/src/agent/loader.py#L11) mặc định đọc `data/queue.json` dưới gốc repo và có bộ nhớ đệm. Khi đổi `DATA_DIR` cho Java, cần trỏ adapter và MCP vào cùng tệp hoặc chuẩn bị đúng tệp tại vị trí mặc định của Python. Khởi động lại các tiến trình sau khi thay dữ liệu. Đối chiếu SHA-256 trên cùng byte tệp, số ảnh và vài cặp ID ảnh/ứng viên. `queue_digest()` của Python băm mô hình đã chuẩn hóa, còn `QueueService.version()` băm byte tệp.

Từ `65f8da1`, Hermes đã bỏ H2 `local-demo`. Trên main mới dùng MySQL và tạo nhiệm vụ thử với đúng hàng đợi.

[Schema Python](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/d0433a0/src/agent/models.py#L155) yêu cầu `schema_version = "2.1-real"`, `coordinate_format = "xyxy_normalized"` và kiểm tra trường dư. Giữ các trường quyết định, viền và số liệu thử nghiệm ở kết quả review.

## 7. Phase 4 · Chuyển nghi vấn và lưu quyết định

**Phím N.** Lọc `objects.value` còn `row.ai`, bỏ `OK` và ID đã xử lý. Sắp xếp bản sao theo `error_probability` giảm dần, dùng ID để phân xử khi bằng điểm. Duyệt tiếp từ lựa chọn hiện tại, quay vòng khi cần. Gọi `selectRow(row)` để dùng lại `canvas.reveal()`. Hết nghi vấn thì báo hoàn tất trong ảnh. Chặn phím khi đang nhập, mở hộp thoại, còn nháp hoặc ở phiên ẩn AI.

[suggestionDecisions.js](../frontend/src/services/suggestionDecisions.js) phục hồi quyết định từ server. Với bản ghi cũ chưa có trường này, `restoreAI(old)` đọc các ID đã xử lý theo khóa `reviewlab:resolved-ai:${sessionId}:${imageId}`. Dữ liệu cũ không phân biệt nhận và bác.

Ví dụ `suggestion_decisions` trong `POST /results` khi reviewer sửa xe `"3"` và bác thêm gợi ý `"4"`.

```json
{
  "suggestion_decisions": [
    {"box_id":"3","label_id":"3","decision":"modified","source":"refine"},
    {"box_id":"4","label_id":null,"decision":"dismissed","source":"reviewer"}
  ]
}
```

Trong mảng này, `box_id` luôn là ID ứng viên nguồn. `label_id` là ID nhãn sau xử lý, có thể là `"agent-3"` cho `ADD_BOX` đã nhận từ Luna, hoặc null nếu không có nhãn cuối. Trường nguồn mô tả cách tạo ra quyết định hiện tại.

1. Frontend giữ quyết định theo ID trong Workspace. `accepted` khi dùng nguyên gợi ý, `modified` khi chỉnh rồi nhận, `dismissed` khi bác. Nguồn gồm `prediction`, `refine`, `reviewer`, `luna`. Gắn quyết định vào cùng `snapshot()` với nhãn, cập nhật khi sửa lại hoặc hoàn tác. Một nhãn mới do reviewer tự phát hiện không có ID gợi ý.
2. [ReviewResult.java](../backend/src/main/java/com/reviewer/entity/ReviewResult.java) có cột `suggestion_decisions LONGTEXT` cho phép null. `ReviewService.save()` lưu và ghi log cùng giao dịch. Đưa backend hỗ trợ trường mới lên trước frontend.
3. `validateSuggestionDecisions()` kiểm tra ID nguồn duy nhất, thuộc đúng ảnh, khác `OK` và giá trị hợp lệ. `label_id` phải có trong `corrected_labels`. Cho phép null khi bác hoặc khi nhận xóa `EXTRA`. Phiên ẩn AI chỉ nhận danh sách trống hoặc thiếu trường. Quyết định độc lập với `confirmed_errors`.
4. Server bỏ khóa khi bản ghi cũ chưa có dữ liệu. Mảng trả về, kể cả `[]`, được ưu tiên. Khi gửi thiếu trường hoặc null, server giữ quyết định cũ và trả `409` nếu nhãn được tham chiếu đã bị xóa. Client mới gửi mảng cập nhật hoặc `[]` để xóa rõ ràng.
5. Nếu ghép Hermes, cập nhật lệnh `new ResultRequest(...)` tại [`AgentService.java`](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/d0433a0/backend/src/main/java/com/reviewer/agent/AgentService.java#L984) và mọi nơi khởi tạo DTO. Gộp quyết định Luna vào trạng thái mới nhất trong giao dịch chấp nhận. Đưa quyết định vào [`captureImageSnapshot()`](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/d0433a0/backend/src/main/java/com/reviewer/agent/AgentService.java#L1007) theo thứ tự ổn định, để việc chỉ đổi quyết định cũng làm mất hiệu lực đề xuất cũ. Khi `agentApprove()` nhận kết quả, phục hồi cả quyết định theo cùng quy tắc với `reset(old)`.

## 8. Phase 5 · Lưu và chỉnh đa giác

Nhánh công cụ hỗ trợ `polygon` tùy chọn trong từng phần tử của `corrected_labels`. Ví dụ một nhãn với các đỉnh theo thứ tự quanh viền, không lặp lại đỉnh đầu ở cuối.

```json
{
  "box_id": "3",
  "category": "car",
  "coordinates": [0.2625, 0.375, 0.40625, 0.4875],
  "polygon": [[0.2625, 0.425], [0.30, 0.375], [0.39, 0.375], [0.40625, 0.4875], [0.2625, 0.4875]]
}
```

- Từ viền cục bộ, cộng gốc ROI, đổi sang tọa độ chuẩn hóa ảnh và tính lại khung bao từ min/max các đỉnh. Phân biệt đỉnh liên tục với chỉ số pixel bao gồm hai đầu ở mục 4. Với nhiều vùng rời, yêu cầu chọn thành phần hoặc chỉ lưu khung. Tránh ghép các vùng rời thành một vòng.
- Canvas cho chọn hai điểm neo, chỉ rõ cung cần thay và xem trước đoạn mới. Workspace lưu một mốc hoàn tác cho cả thao tác. So sánh cả `polygon` khi tính trạng thái chỉnh sửa và khi khôi phục. Khi kéo hoặc co giãn khung có đa giác, áp dụng cùng phép biến đổi cho các đỉnh rồi kiểm tra lại.
- `ReviewService.save()` gọi `validateAndPrepareLabels()` để kiểm tra mỗi cặp điểm hữu hạn trong [0, 1], ít nhất ba đỉnh phân biệt, diện tích dương, đường không tự cắt, tối đa 512 đỉnh và khung khớp đa giác trong sai số 1 pixel ảnh gốc. Đọc nhãn chỉ có khung như trước.
- Với nhãn đã có đa giác mà client gửi lại thiếu trường, giữ đa giác cũ nếu khung trùng. Nếu khung thay đổi và client bỏ mất viền, yêu cầu tải lại bằng client hỗ trợ hoặc gửi `polygon: null` để bỏ viền rõ ràng. Kiểm tra lại đường xuất JSON từ Summary.

- Trên nhánh Hermes, [`replaceBox()`](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/d0433a0/backend/src/main/java/com/reviewer/agent/AgentService.java#L962) đang thay cả nhãn bằng ba trường đề xuất. Khi triển khai, `CHANGE_CLASS` chỉ cập nhật lớp trên bản sao nhãn hiện tại. Với `EDIT_BOX` có viền sẵn, yêu cầu reviewer chọn biến đổi viền theo khung hoặc bỏ viền có xác nhận. Nếu chưa có lựa chọn, giữ bản gốc và chặn ghi. `polygon` thuộc `corrected_labels` nên đã tham gia hash ảnh của Luna.

## TV5

### Chọn đúng bộ ảnh và nhãn

Đối chiếu bằng tập `image_id` từ các tệp Git, tính mỗi ảnh một lần. Các con số dưới đây đo mức trùng ID. Việc kiểm tra ảnh có trên đĩa và nhãn có đúng phiên bản là bước riêng khi chạy.

| Danh sách | Số ID | Web công cụ, 1.438 ảnh | Web `main@10e7044`, 6.655 ảnh |
| --- | ---: | ---: | ---: |
| Hàng đợi web tại `05e4aec` | 1.438 | 1.438 | 119 |
| [Pilot TV5](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/3b8e67b/results/pilot_logs/pilot_batches.csv) | 60 | 1 | 60 |
| [Audit TV5](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/3b8e67b/results/audit/audit_sample_250.csv) | 250 | 4 | 250 |

- **Pilot trên lỗi tiêm.** `main@10e7044` đã có đủ ID trong tệp web. Khi cần tái tạo từ đầu, `test_risk.json` chứa các dòng xếp hạng với `candidate_index`. Web cần `images[].boxes[]` có `box_id`, `original`, `predicted`. Tải đủ Git LFS cho `data/matching/test/candidates.jsonl`, đối chiếu file điểm và đầu vào cùng phiên bản. Từ gốc checkout có dữ liệu pipeline, chạy `python scripts/import_ai.py . --out <thu_muc_thu_rieng>` sau khi thay phần trong ngoặc bằng đường dẫn đích. Script ghi `queue.json` và `required-images.txt`. Cung cấp riêng các ảnh thật theo `image_path` trong thư mục đích. Đối soát 60 ID trước khi tạo lô.
- **Audit trên lỗi tự nhiên.** [Hướng dẫn TV5](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/3b8e67b/results/audit/audit_guidelines.md#L3) yêu cầu nhãn BDD gốc, trong khi `import_ai.py` đọc `test_noisy.json`. Chế độ blind chỉ ẩn gợi ý, nhãn vẫn lấy từ hàng đợi đang nạp. Dùng nhãn gốc cho màn hình audit, giữ thứ tự mù và ẩn kết quả người khác. [Bộ lấy mẫu](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/3b8e67b/src/evaluation/sample_audit.py#L82) sử dụng thứ hạng của hàng đợi Test. Khi cần đánh giá hệ thống chạy trên nhãn gốc, chạy lại ghép và xếp hạng với nhãn gốc rồi cố định mẫu và trọng số phù hợp.
- **Giao việc.** [TaskService.create()](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/05e4aec/backend/src/main/java/com/reviewer/service/TaskService.java#L60) nhận dải chỉ số liên tục. [ReviewTaskImage](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/05e4aec/backend/src/main/java/com/reviewer/entity/ReviewTaskImage.java#L3) ràng buộc duy nhất `(queue_version, image_id)`. Pilot cần ba reviewer chấm hai lô A/B, Audit cần hai người chấm độc lập cùng ảnh. Đề xuất bảng phân công nghiên cứu riêng theo đợt, reviewer, lô và ID ảnh. Dùng danh sách đã chỉ định để kiểm tra quyền, lấy ảnh và sắp thứ tự theo từng phiên. Giữ quy tắc chống giao trùng cho công việc thường ngày.

### Ghép log web với bộ phân tích

[Thiết kế Pilot](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/3b8e67b/results/pilot_logs/pilot_protocol.md#L11) gồm hai lô 30 ảnh và sáu phiên. Ánh xạ phiên web `sequential` có `blind=true` thành `SEQUENTIAL` trong manifest. Phiên `standard` theo Risk có `blind=false` tương ứng `PRIORITY`. Gửi đúng enum web khi tạo phiên. Không gộp `safety` hoặc thứ tự do kế hoạch Luna thay đổi vào nhóm này. Cố định danh sách, thứ tự và công cụ được phép dùng trước khi đo.

CSV từ `GET /api/v1/review-sessions/{id}/export/logs` có `session_id,image_id,action,duration_ms,created_at,event_data`. [`parse_session_csv()`](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/3b8e67b/src/evaluation/evaluate_pilot.py#L49) đang bỏ qua `UNDO_RESULT` và `SKIPPED` nhưng có thể giữ bản chốt cũ. Một dòng `EDIT` có thời lượng dương cũng có thể được chọn. Đề xuất tái dựng kết quả cuối theo thứ tự xuất của mỗi phiên trước khi tính trung vị.

```python
def final_review_rows(rows):
    latest = {}
    for row in rows:
        if not row["image_id"]:
            continue
        key = (row["session_id"], row["image_id"])
        action = row["action"].strip().upper()
        if action in {"UNDO_RESULT", "SKIPPED"}:
            latest.pop(key, None)
        elif action in {"CONFIRMED", "EDITED"}:
            latest[key] = row
    return latest
```

Sau khi chọn bản cuối, kiểm tra đủ 30 ID đúng lô, không lẫn phiên và báo riêng các dòng thiếu thời lượng hoặc có `duration_ms <= 0`. Không thay thời gian thiếu bằng lần lưu cũ. Nếu thu log trên Hermes, việc nhận đề xuất có thể dùng lại thời lượng đã lưu hoặc ghi 0 khi chưa có kết quả. Cần xử lý riêng trước khi dùng để ước tính thời gian.

Phép thử một người ở Phase 3 ghi thời gian **từng vật thể**. TV5 dùng thời gian **cả ảnh** theo lô. Giữ tệp đo của công cụ tách khỏi manifest của Pilot để cả hai phép đo có đúng đơn vị.

## Kiểm tra tích hợp trước khi bàn giao

| Ca thử | Kết quả mong đợi |
| --- | --- |
| Nhận khung `"3"` trên ảnh mẫu ở mục 2 | Sau reload còn ba nhãn gốc và đúng một xe mới. Gợi ý `"4"` vẫn xử lý được |
| Khoanh mới hoặc sửa `LOOSE` khi đã zoom và pan | Tạo mới chỉ sinh một ID. Sửa giữ ID và lớp. Sai lệch chuyển tọa độ tối đa 1 pixel |
| Chuyển ảnh, đổi đích, tính lại hoặc nhấn `Esc` khi đang xử lý | Kết quả cũ không vẽ lên ảnh mới, không tự sửa nhãn |
| Hoàn tác khi đã hết nét nháp | Không phát `DELETE /results/{image}`. Sau áp dụng, một lần hoàn tác khôi phục nhãn và trạng thái gợi ý |
| Phiên `sequential` ẩn AI | Thấy nhãn trung tính và khung tự vẽ. Không hiện gợi ý, nút hoặc phím xử lý AI |
| Mất mạng sau khi lưu, thử lại, mở phiên trên trình duyệt khác | Đối chiếu bản lưu trước khi gửi lại. Từ Phase 4, khôi phục cả gợi ý đã bác |
| Chỉ chỉnh đoạn viền, giữ nguyên khung | Từ Phase 5, kết quả là `edited`, mở lại và xuất JSON còn đa giác |
| Nhãn trùng ID, khung đảo cạnh, phiên đã đóng, ảnh ngoài nhiệm vụ | Từ chối đúng trường hợp, không ghi một phần kết quả |
| Luna nhận trước hoặc bám biên trước cùng `MISSING` | Chỉ tồn tại một nhãn. Với nhãn Luna, giữ ID đầu ra khi sửa tiếp |
| Luna đang mở chat, có nháp hoặc sắp đổi thứ tự ảnh | Phím chat không tác động canvas. Không mất nháp khi duyệt hoặc hủy kế hoạch |
| Đổi lớp bằng Luna trên nhãn có đa giác | Giữ các đỉnh và thuộc tính hiện có. Bác đề xuất cũ khi dữ liệu ảnh đã đổi |
| TV5 có chuỗi `EDITED → UNDO_RESULT` hoặc `CONFIRMED → SKIPPED` | Không tính ảnh đã rút khỏi kết quả. Mỗi ảnh đã chốt chỉ đóng góp một lần |

### Chạy kiểm tra theo checkout

| Checkout | Lệnh khi triển khai | Lưu ý |
| --- | --- | --- |
| `tool-bo-viền-pixel` | Trong `frontend/` chạy `npm ci`, bốn tệp `node --test` theo [bản bàn giao](ban-giao-tool-bo-vien-pixel.md) và `npm run build`. Trong `backend/` chạy `mvn package` với JDK 21 | Kiểm thêm phiên thật với MySQL và ảnh được giao |
| Có Luna | Thêm `npm test` trong frontend, `mvn test` trong backend và `python -m pytest src/agent/tests -q` tại gốc sau khi cài phụ thuộc | Mở rộng [Workspace.spec.js](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/d0433a0/frontend/src/pages/Workspace.spec.js#L165), [AnnotationCanvas.spec.js](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/d0433a0/frontend/src/components/AnnotationCanvas.spec.js#L29) và [AgentServiceTest.java](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/blob/d0433a0/backend/src/test/java/com/reviewer/agent/AgentServiceTest.java#L538). Test dùng mock cần bổ sung thao tác trên ảnh thật |
| Có TV5 | `python -m unittest discover -s src/evaluation -p test_evaluation.py` tại gốc, sau khi cài các thư viện đánh giá | Kiểm tra parser trên các ca hủy, lưu lại, sai lô, thiếu thời gian trước khi chạy với manifest thật |

Ghi lại commit, phiên bản hàng đợi, ID ảnh và kết quả từng ca. Các lệnh trên dành cho lúc triển khai chức năng hoặc ghép nhánh.
