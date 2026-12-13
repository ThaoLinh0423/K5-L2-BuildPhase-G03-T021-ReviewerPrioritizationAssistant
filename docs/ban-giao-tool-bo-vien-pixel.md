# Bàn giao công cụ bo viền pixel

**Ngày 13/12/2026** · [Nhánh tool-bo-viền-pixel](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/tree/tool-bo-vi%E1%BB%81n-pixel) · [Mã 9645681](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/commit/96456813c29d896018f1aa74ceb62c380ab6d5cb) · [Kế hoạch theo phase](ke-hoach-phat-trien-cong-cu-review.md) · [Logic và API](logic_code.md)

**Trạng thái** — Có thể chạy thử luồng bám biên trên ảnh thật. Đã build hai phía, chạy 22 kiểm thử tự động và thử trình duyệt với API mô phỏng. Cần nghiệm thu thêm luồng lưu qua Spring Boot và MySQL thật, đo 40 vật thể và thử tích hợp Luna trước khi đưa vào luồng review chung. Nhánh được bàn giao riêng, chưa merge vào `main`.

## 1. Phần đã làm

| Phase | Có trong nhánh | Cần nghiệm thu thêm |
| --- | --- | --- |
| 0 · Chuẩn bị | Đã đối chiếu 1.438 ID duy nhất, đủ 1.438 ảnh 1280 × 720 và 36.402 ứng viên ở máy thử | Cấp ảnh và nhiệm vụ đúng phiên bản cho môi trường nhận |
| 1 · Bám biên từ khung | Chọn khung hoặc gợi ý, dùng `R` hoặc chuột phải, xem trước, nới vùng, áp dụng hoặc hủy | Chọn thêm vật nhỏ, khuất, thiếu sáng và ảnh nền phức tạp |
| 2 · Khoanh tay | `L` tạo mới, **Khoanh lại** giữ ID đích. Thả chuột để tính trên vùng ảnh vừa vẽ | Kiểm tra zoom, kéo ảnh, mở lại phiên sau đăng nhập và phiên ẩn AI |
| 3 · Tô sửa và đo | `1` Giữ, `2` Loại, hoàn tác nét, nhập manifest, xuất CSV/JSON trong bảng đo | Chạy 20 cặp vẽ tay và bám biên. Chưa có kết luận tiết kiệm thời gian |
| 4 · Duyệt nghi vấn | `N` tới nghi vấn tiếp theo trong ảnh. Lưu `suggestion_decisions` theo ứng viên | Thử cùng tài khoản trên hai trình duyệt, ngắt mạng rồi lưu lại |
| 5 · Đa giác | `polygon` trên từng nhãn, chỉnh đoạn giữa hai điểm neo, bỏ viền, kiểm hình học phía Java | Kiểm xuất JSON trong Summary sau khi đổi lớp, kéo khung và sửa viền |

## 2. Chạy lại từ nhánh bàn giao

Dùng Git, JDK 21, Maven 3.9, MySQL và Node.js có npm. Bản thử dùng Node.js 24.11.1. Với máy mới, lấy riêng nhánh bằng lệnh sau.

```sh
git clone --single-branch --branch tool-bo-viền-pixel https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant.git reviewer-pixel
cd reviewer-pixel
```

1. Dùng `data/queue.json` đi kèm nhánh. Chuẩn bị riêng các JPEG BDD100K theo `images[].image_path` trong `data/images/`. Git bỏ qua ảnh. Kiểm tra nhanh tệp `data/images/09d0e634-7b5c9cdb.jpg`. SHA-256 của hàng đợi đã thử là `a981af52c41fd139411d90a021fb80945926aa1684fdf3f7e1e2b19736ef0b24`.
2. Chọn MySQL thử nghiệm riêng. Cấu hình `DB_URL`, `SPRING_DATASOURCE_USERNAME`, `SPRING_DATASOURCE_PASSWORD`, `JWT_SECRET` và `DATA_DIR` nếu dùng vị trí khác `../data`. Xem [application.yml](../backend/src/main/resources/application.yml). Hibernate dùng `ddl-auto: update`. Kiểm tra cột `review_results.suggestion_decisions LONGTEXT NULL` trước khi chạy frontend. Đa giác nằm trong JSON `corrected_labels`.
3. Từ thư mục gốc, chạy backend ở terminal thứ nhất. Dừng JAR cũ của chính môi trường thử nếu nó đang khóa tệp đích hoặc dùng cổng 8080.

```sh
cd backend
mvn package
mvn spring-boot:run
```

4. Mở terminal thứ hai tại gốc dự án. `npm ci` và `npm run build` tự chép OpenCV.js từ gói npm. Chạy kiểm thử bằng Node.

```sh
cd frontend
npm ci
node --test src/services/refine.test.mjs src/services/phase3Metrics.test.mjs src/services/polygon.test.mjs src/services/suggestionDecisions.test.mjs
npm run build
npm run dev
```

5. Mở [giao diện local](http://localhost:5173). Vite chuyển `/api` đến cổng 8080. Đăng nhập bằng tài khoản có nhiệm vụ review đang hoạt động, đối chiếu `GET /api/v1/dataset` và `session.queue_version`. Nếu chưa có nhiệm vụ, dùng tài khoản quản trị giao lô có ảnh mẫu rồi tạo phiên reviewer ở chế độ standard, bật hỗ trợ AI. Phiên ẩn AI chỉ dùng thao tác tay.

## 3. Kịch bản demo và kết quả kiểm tra

Trên ảnh `09d0e634-7b5c9cdb`, chọn xe `MISSING #4` rồi nhấn `R`. Dùng `1` hoặc `2` để tô và chờ tính xong. Nếu có nhiều vùng rời, chọn **Chỉ vùng chính** để giữ một đa giác hoặc giữ khung bao chung. Nhấn `Enter` để áp dụng. `Ctrl+S` mới lưu toàn ảnh. Tải lại và kiểm tra chỉ có một nhãn xe `"4"` cùng viền đã chốt. Thử tiếp `LOOSE #3` và `L` trên một vùng khác. Với nhãn đã có viền, chọn **Sửa viền**, chọn hai điểm neo, vẽ lại cung, kiểm tra rồi áp dụng.

| Kiểm tra đã chạy | Kết quả |
| --- | --- |
| Frontend | 17/17 test đạt. Vite build thành công, có cảnh báo gói JavaScript chính vượt 500 kB |
| Backend | 5/5 test `ReviewServiceTest` đạt với phụ thuộc mô phỏng. Maven đóng gói được JAR trong thư mục tạm. Đối chiếu đủ 33 tệp nguồn và cấu hình với checkout vì JAR cũ đang chạy |
| Worker và ảnh thật | Ảnh tổng hợp 64 × 64 cho khung đúng từ (20, 18) đến (43, 45). Hai vùng thật trên ảnh demo cho một viền mỗi vùng, lần lượt 46 đỉnh ở #4 và 34 đỉnh ở #3. Đây là kết quả chạy thử, chưa đo độ chính xác với mặt nạ chuẩn |
| Chromium với bản build, ảnh thật và API mô phỏng | `R` → `Enter` → `Ctrl+S` gửi đúng một nhãn #4, quyết định `modified/refine`. Tải lại còn 46 đỉnh. Khoanh bằng `L` tạo ID mới và thời gian đo gồm cả lúc vẽ |
| Tình huống lỗi | Trong Chromium, giữ phản hồi cọ ở trạng thái chờ rồi nhấn `Enter`, viền cũ không được áp dụng. Mô phỏng lỗi tính lại, áp dụng được viền đã khôi phục. Test Java xác nhận client cũ xóa nhãn còn gắn quyết định sẽ nhận `409` và không ghi kết quả hoặc log |

## 4. Giới hạn và việc cần làm khi tích hợp

- Bản này tách từ [05e4aec](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/tree/05e4aec). [main 10e7044](https://github.com/ThaoLinh0423/K5-L2-BuildPhase-G03-T021-ReviewerPrioritizationAssistant/tree/10e7044) đã nhận Luna và TV5 qua PR #15 và #16. Hàng đợi mới có 6.655 ảnh và 172.971 ứng viên. Hai bộ chỉ trùng 119 ID, ảnh demo ở trên vắng trong bộ mới. Tạo nhiệm vụ và phiên mới khi đổi dữ liệu.
- Bảy tệp được sửa ở cả hai phía gồm `.gitignore`, `backend/pom.xml`, `backend/src/main/java/com/reviewer/service/ReviewService.java`, `frontend/package.json`, `frontend/package-lock.json`, `frontend/src/pages/Workspace.vue` và `frontend/src/components/AnnotationCanvas.vue`. Khi được phép tích hợp, ưu tiên kiểm tra Luna ghi cùng ứng viên, đổi lớp giữ viền và không làm mất nháp khi đổi thứ tự ảnh.
- Worker nạp `/vendor/opencv.js` từ gốc website. Với đường dẫn con, cần kiểm tra URL đó. GrabCut giảm kích thước vùng lớn trước khi tính, có thể bỏ chi tiết mảnh. Định dạng hiện lưu một vòng ngoài cho mỗi nhãn.
- Dữ liệu đo Phase 3 nằm trong `localStorage` của trình duyệt. Xuất tệp trước khi đổi máy hoặc xóa dữ liệu trang. Tránh sửa cùng kết quả trên hai tab vì backend chưa đối chiếu phiên bản của từng lần sửa.
