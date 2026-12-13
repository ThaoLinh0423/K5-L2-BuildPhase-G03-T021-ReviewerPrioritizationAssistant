# Kế hoạch phát triển nhanh công cụ bám biên

**Bản bàn giao ngày 13/12/2026** nằm trên nhánh `tool-bo-viền-pixel`, mã [9645681](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/commit/96456813c29d896018f1aa74ceb62c380ab6d5cb). Đã có chức năng của Phase 1–5. Xem [kết quả kiểm thử và cách chạy](ban-giao-tool-bo-vien-pixel.md) và [logic frontend, backend](logic_code.md). Việc đo với người dùng và thử trên MySQL thật vẫn còn mở.

**Luồng cần giữ** — Reviewer chọn gợi ý `MISSING` hoặc khung `LOOSE` rồi nhấn `R` hay chuột phải → **Bám biên**. Nếu chưa có gợi ý, nhấn `L` và khoanh vật thể. Khi thả chuột, công cụ tự tính đường viền. Nhấn `Enter` để áp dụng, `Ctrl+S` để lưu. Khi mở lại ảnh, mỗi vật thể có đúng một khung, đúng lớp và đúng vị trí.

## 1. Mốc Git và phạm vi bàn giao

| Mốc | Trạng thái ngày 13/12/2026 | Hệ quả |
| --- | --- | --- |
| [Nền 05e4aec](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/tree/05e4aec) | Tổ tiên chung của công cụ và main mới. Đã nhận `feature/reviewer-web`, `MatchingVal`, `tv1_yolov8_v2` và `tv3` | Công cụ chạy trên Vue/Konva, Spring Boot và MySQL với hàng đợi web 1.438 ảnh |
| [Nhánh công cụ](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/tree/tool-bo-vi%E1%BB%81n-pixel) | Tách từ `05e4aec`, có mã và tài liệu riêng | Kiểm thử theo đúng bộ ảnh và lược đồ kết quả của nhánh này |
| [main 10e7044](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/tree/10e7044) | Thêm 10 commit kể từ nền, gồm PR #15 và #16 | Hàng đợi web 6.655 ảnh. Công cụ chưa được gộp vào main |
| [feature/t021-hermes-quality-agent d0433a0](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/tree/d0433a0) | Đã có trên main mới | Luna có luồng ghi riêng. Bản này cũng bỏ H2 `local-demo` và cho admin xóa nhiệm vụ |
| [tv5/evaluation 3b8e67b](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/tree/3b8e67b) | Đã có trên main mới | Có bộ Pilot, Audit và công cụ phân tích. Việc đổi bộ ảnh cần một phiên làm việc phù hợp |

## 2. Ưu tiên tiếp theo cho một người làm việc với agent

Thời lượng dưới đây là ước tính cho khâu nghiệm thu. Người phát triển chọn dữ liệu và quyết định chất lượng đường viền. Agent chuẩn bị ca thử, chạy kiểm tra tự động, ghi số liệu và sửa lỗi có thể tái hiện. Làm tuần tự theo mức ưu tiên.

| Ưu tiên | Thời lượng | Agent chuẩn bị | Người phát triển chốt |
| --- | --- | --- | --- |
| P0 · Phase 0–2 | 2–3 giờ | Chạy bản bàn giao với MySQL thử nghiệm và 3 ca có ảnh thật, ghi lại JSON trước và sau | Lưu rồi đăng nhập lại. Kiểm ID, lớp, viền, hoàn tác, phiên ẩn AI và một vật thể tự phát hiện |
| P0 · Phase 4–5 | 2–3 giờ | Thử bác gợi ý, sửa một cung viền, lỗi mạng, xóa rõ viền, và client cũ. Đối chiếu DB với JSON xuất | Xác nhận một vật thể chỉ xuất hiện một lần và phiên khác không thấy dữ liệu sai |
| P1 · Phase 3 | 1 ngày | Lập danh sách 20 cặp, nhập manifest, kiểm tra số lượt và xuất CSV/JSON | Tự thao tác 40 vật thể, đối chiếu khung tham chiếu và chốt theo bảng ngưỡng ở mục 3 |
| P1 · Độ bền | 0,5–1 ngày | Tái hiện hai tab lưu đè và đề xuất kiểm tra phiên bản kết quả, đo tải lần đầu của OpenCV | Chọn cách giải quyết xung đột và xác nhận bản nháp được giữ khi lưu lỗi |
| Sau khi có quyết định tích hợp | Ước tính riêng | Đối chiếu các tệp cùng thay đổi với main, chạy lại test hiện có của cả hai bên | Kiểm ba ca Luna và tách dữ liệu nghiên cứu TV5 khỏi phiên review thường |

## 3. Phạm vi từng phase và tiêu chí nghiệm thu

Các mốc 25 giờ cho MVP (Phase 0–2) và 75 giờ cho cả công cụ là **dự toán ban đầu**, với khoảng 5 giờ tập trung mỗi ngày. Các mục dưới là hướng dẫn tái kiểm tra. Kết quả đã chạy có trong [bản bàn giao](ban-giao-tool-bo-vien-pixel.md).

### Phase 0 · Xác định bộ dữ liệu dùng cho demo

- **Bạn** chọn ba ảnh có một gợi ý `MISSING`, một khung `LOOSE` và một vật thể do reviewer tự phát hiện. Ghi lại ID, lớp và vị trí mong muốn.
- **Agent** kiểm tra `GET /api/v1/dataset`, `session.queue_version`, quyền truy cập, kích thước và ảnh gốc. Hàng đợi web hiện có 1.438 ảnh. Có thể dùng bộ này cho demo nếu tìm được ảnh khớp. Ở `main@10e7044` đã có tệp web 6.655 ảnh. Không dùng lẫn hai phiên bản.
- **Đạt khi** tài khoản reviewer mở đúng ảnh, vẽ tay, lưu và tải lại được nhãn. Nếu thiếu ảnh, dùng ảnh mẫu để làm phần tọa độ và ghi rõ ca thử thực tế còn chờ.

### Phase 1 · Chứng minh luồng từ pixel tới kết quả đã lưu

- **Agent** chạy lại GrabCut bằng OpenCV.js trong Web Worker, kiểm tra vùng cắt từ ảnh gốc, mặt nạ và khung bao. Thử nới vùng tìm kiếm khi khung cũ cắt mất một phần vật thể.
- **Bạn** chọn box có sẵn, bấm `R`, kiểm tra trước/sau khi zoom, thử `Esc`, `Enter`, `Ctrl+Z` và `Ctrl+S`. Phần xem trước phải giữ nguyên nhãn cho tới khi áp dụng.
- **Đạt khi** sau khi mở lại, khung đã sửa còn đúng ID và lớp. Chuyển ảnh hoặc đổi vật thể khi đang tính phải loại bỏ kết quả đến muộn. Khi tách nền thất bại vẫn chỉnh khung tay được.

### Phase 2 · Hoàn thành thao tác khoanh tay

| Ngày | Agent làm | Bạn nghiệm thu |
| --- | --- | --- |
| 3 | Thêm vòng khoanh khép kín, phân biệt **Tạo mới** và **Khoanh lại vật thể này**. Dùng tọa độ ảnh gốc | Khoanh khi phóng to và kéo ảnh. Sai lệch đổi hệ tọa độ tối đa 1 pixel |
| 4 | Nối chuột phải với cùng lệnh `R`. Lấy mẫu nền quanh vòng. Xử lý vòng rỗng, nét thiếu và vùng dính nhau | Khoanh người sát xe. Hủy hoặc khoanh lại khi vòng cắt mất một phần vật thể |
| 5 | Sửa chế độ ẩn AI, tích hợp lưu và hoàn tác một bước. Kiểm tra tắt/mở lại trang và lỗi mạng | Chạy checklist bên dưới rồi giữ bản demo chạy được trên nhánh công cụ |

- [ ] Chấp nhận `MISSING` chỉ thêm một nhãn. Hoàn tác khôi phục gợi ý.
- [ ] Khoanh vào vùng trống sinh đúng một ID mới. Sửa `LOOSE` giữ ID hiện có.
- [ ] Lưu gửi đủ nhãn của ảnh. Hủy nháp hoặc nhấn hoàn tác khi hết nét vẽ không xóa kết quả đã lưu trước đó.
- [ ] Phiên ẩn AI vẫn thấy nhãn gốc và nhãn reviewer vẽ. Ẩn các gợi ý và chức năng trợ giúp khi chạy đối chứng.
- [ ] Nếu bản demo có Luna, thực hiện đầy đủ ba ca tích hợp ở mục 4 trước khi bật đồng thời hai công cụ.

### Phase 3 · Tô sửa và đo lợi ích với một người

**Agent** thêm cọ Giữ/Loại, hoàn tác từng nét, tính lại sau mỗi lần nhả chuột và ghi thời gian theo từng vật thể. **Bạn** lấy 40 vật thể mới, ghép thành 20 cặp tương đồng về lớp, kích thước, ánh sáng và loại lỗi. Trong mỗi cặp, chọn ngẫu nhiên một ca vẽ tay và một ca bám biên. Xen kẽ thứ tự, giữ cùng điều kiện hiển thị. Thời gian tính cả lúc chờ, sửa và quay về vẽ tay.

| Chỉ số thử nghiệm | Ngưỡng đề xuất |
| --- | --- |
| Trung vị thời gian sửa một vật thể | Giảm ít nhất 20% so với vẽ tay |
| Trung vị IoU giữa khung cuối và khung tham chiếu | Giảm tối đa 0,02 |
| Phải bỏ bám biên để vẽ lại | Tối đa 5/20 lượt bám biên |
| Từ lúc nhấn `R` tới khi hiện viền sau lượt tải đầu | Ít nhất 95% lượt trong 1 giây trên máy thử |
| Mất nhãn, tạo trùng hoặc lưu nhầm ảnh | 0 ca |

Nếu tốc độ chỉ cải thiện trên ảnh có nền rõ, giữ công cụ ở menu chuột phải và ghi lại các ca thất bại. Dùng phép đo này để chọn hướng phát triển tiếp. TV5 đo thời gian cả ảnh và dùng thiết kế thử nghiệm riêng.

### Phase 4 · Duyệt nhanh và lưu quyết định

**Agent** thêm `N` để chuyển giữa các nghi vấn chưa xử lý trong cùng ảnh theo `error_probability`. Gọi lại `selectRow()` và `reveal()`. Lưu quyết định nhận nguyên, sửa rồi nhận hoặc bác bỏ cùng kết quả ảnh. Lưu riêng ID gợi ý nguồn và ID nhãn cuối để hỗ trợ Luna. Vẫn đọc được kết quả cũ.

**Bạn nghiệm thu** bằng ba nghi vấn trên một ảnh. Hoàn tác một quyết định, bấm `N`, lưu rồi mở phiên bằng trình duyệt khác. Kiểm tra cả gợi ý đã bác và trường hợp gửi lại sau lỗi mạng. Phím `N` phải giữ nguyên thứ tự ảnh mà reviewer hoặc Luna đã thiết lập.

### Phase 5 · Lưu đa giác và chỉnh một đoạn

**Agent** kiểm tra việc lưu `polygon` tùy chọn cạnh khung bao, kiểm tra hình học, cho chọn hai điểm neo rồi thay đoạn giữa chúng. **Bạn** thử sửa riêng gương xe, giữ nguyên phần viền còn lại, đổi lớp, kéo khung, hoàn tác và xuất JSON. Kiểm tra cả trường hợp đổi viền trong khi bốn cạnh khung vẫn giữ nguyên.

## 4. Những việc cần làm khi ghép nhánh

### Luna · Kiểm tra trước khi dùng chung

1. **Hai thứ tự nhận cùng một gợi ý.** Web dùng ID `"3"`, Luna có thể thêm `"agent-3"`. Thử bám biên trước rồi gọi Luna, sau đó thử ngược lại trên phiên sạch. Sau mỗi lượt chỉ có một nhãn.
2. **Nháp và thay đổi từ Luna.** Khi còn vòng khoanh hoặc bản xem trước, chặn nhận đề xuất, áp dụng hoặc hủy kế hoạch có thể đổi ảnh. Gõ `R`, `N`, `Enter`, `Esc` trong chat không tác động canvas.
3. **Dữ liệu đã lưu.** Xác minh Java và Python dùng cùng hàng đợi. Sau khi sửa viền, đề xuất cũ phải bị từ chối. Nhận đề xuất đổi lớp phải giữ đường viền. Thử thêm phiên ẩn AI.

### TV5 · Chuẩn bị riêng cho Pilot và Audit

Đối chiếu theo `image_id` cho thấy hàng đợi nhánh công cụ chỉ có **1/60 ảnh Pilot** và **4/250 ảnh Audit**. Cả hai danh sách đều có đủ ID trong `data/queue.json` của `main@10e7044` với 6.655 ảnh. Trước khi chạy đánh giá cần chuẩn bị đúng nguồn nhãn, cấp lô theo danh sách ID, cho phép nhiều reviewer độc lập nhận cùng ảnh trong nghiên cứu và kiểm tra log sau hoàn tác. Xem [quy tắc tích hợp TV5](logic_code.md#tv5).

## 5. Mẫu giao việc tiếp theo cho coding agent

> Từ nhánh tool-bo-viền-pixel, đọc bản bàn giao và logic_code.md. Dùng MySQL thử nghiệm riêng với bộ 1.438 ảnh. Tái hiện MISSING, LOOSE, khoanh mới và phiên blind. Lưu rồi tải lại, đối chiếu JSON, kiểm tra một lượt bác gợi ý và sửa cung đa giác. Báo phiên bản hàng đợi, ID ảnh, các ca đạt hoặc lỗi và bước tái hiện. Giữ nguyên main.
