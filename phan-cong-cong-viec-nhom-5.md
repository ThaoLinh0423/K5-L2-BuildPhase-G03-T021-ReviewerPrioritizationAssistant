# Kế Hoạch Phân Công Công Việc Nhóm 5 Thành Viên
## Dự Án: Hệ Thống Trợ Lý Sàng Lọc & Ưu Tiên Kiểm Duyệt Nhãn Xe Tự Hành (BDD100K)

Tài liệu này xác lập cơ cấu tổ chức, ma trận trách nhiệm, quy chuẩn kỹ thuật và lộ trình thực thi chi tiết cho nhóm 5 thành viên nhằm hoàn thiện hệ thống hàng đợi kiểm duyệt thông minh dựa trên bản phác thảo kỹ thuật phiên bản 2.

---

## 1. Nguyên Tắc Điều Phối & Cơ Cấu Phối Hợp

Nhóm vận hành theo mô hình phát triển song song nhằm hạn chế tối đa tình trạng chờ đợi chéo giữa các mắt xích. Toàn bộ tiến trình tuân thủ ba nguyên tắc cốt lõi:

*   **Tách biệt tiến độ giao diện và thuật toán:** Đội ngũ phát triển giao diện người dùng sử dụng bộ dữ liệu giả lập ngay từ ngày đầu tiên, bảo đảm sản phẩm đầu cuối sẵn sàng trước khi nạp dữ liệu suy luận thực tế.
*   **Hợp đồng dữ liệu nhất quán:** Mọi khâu chuyển giao giữa các mô hình và giao diện đều thông qua định dạng cấu trúc tệp chuẩn, ngăn ngừa sai lệch schema tọa độ bounding box hoặc mã lỗi.
*   **Tiến độ tính toán tối ưu hóa:** Sử dụng tập con 10.000 ảnh từ BDD100K cùng biến thể YOLOv8n trên ba fold nội bộ để bảo đảm hoàn thành việc huấn luyện và trích xuất đặc trưng trong phạm vi thời gian cho phép.

---

## 2. Ma Trận Trách Nhiệm Chi Tiết (RACI Matrix)

Bảng dưới đây quy định rõ vai trò của từng thành viên đối với các hạng mục công việc:

*   **R (Responsible - Thực hiện chính):** Thành viên trực tiếp viết mã, vận hành và chịu trách nhiệm về chất lượng module.
*   **A (Accountable - Phê duyệt cuối cùng):** Thành viên chịu trách nhiệm tổng thể về tính tương thích của hạng mục.
*   **C (Consulted - Tham vấn chuyên môn):** Thành viên hỗ trợ cung cấp đầu vào hoặc phản biện giải pháp.
*   **I (Informed - Nhận thông tin bàn giao):** Thành viên tiếp nhận kết quả đầu ra để triển khai công đoạn tiếp theo.

| Hạng Mục Công Việc | TV 1 (Lead & Vision) | TV 2 (Injection & Match) | TV 3 (Ranker & Score) | TV 4 (Full-stack UI) | TV 5 (Audit & Eval) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Phân chia Video Split & K-Fold Clean-Train | **R / A** | C | I | I | I |
| Xây dựng kịch bản tiêm lỗi (Bộ A & Bộ B) | C | **R / A** | C | I | I |
| Huấn luyện 3 mô hình YOLOv8n & Xuất OOF / Ensemble | **R / A** | C | I | I | I |
| Thuật toán ghép cặp IoU & Gán mã lỗi trực quan | I | **R / A** | C | I | C |
| Trích xuất ma trận đặc trưng mức box (Nhóm A & D) | I | C | **R / A** | I | I |
| Huấn luyện LightGBM & Tổng hợp điểm mức ảnh | I | I | **R / A** | I | C |
| Cài đặt chế độ Trọng số an toàn (Impact Weight) | C | I | **R / A** | C | C |
| Xây dựng ứng dụng Web & Tối ưu tải ảnh (< 200ms) | I | I | I | **R / A** | C |
| Tích hợp Thanh ngân sách kiểm duyệt (Budget Slider) | I | I | C | **R / A** | C |
| Thực hiện Audit độc lập 200–300 ảnh lỗi thật | C | I | I | I | **R / A** |
| Đo lường độ đồng thuận liên định tính (Cohen's Kappa) | **R** | I | I | I | **R / A** |
| Tổ chức thử nghiệm Pilot bấm giờ người thật | C | C | C | C | **R / A** |
| Tính toán chỉ số kinh tế, vẽ Lift Chart & Recall@k | I | I | C | I | **R / A** |
| Kịch bản Demo 3 phút & Trình chiếu báo cáo | **R / A** | C | C | C | **R** |

---

## 3. Bản Mô Tả Công Việc Chi Tiết Từng Thành Viên

### Thành Viên 1: Trưởng Nhóm / Kỹ Sư Thị Giác Máy Tính & Dữ Liệu
*   **Nhiệm vụ trọng tâm:** Quản trị toàn bộ luồng dữ liệu gốc, thiết lập phân vùng dữ liệu video độc lập và huấn luyện hệ thống mô hình tham chiếu out-of-fold.
*   **Các đầu việc cụ thể:**
    1.  Thu thập và chuẩn hóa tập con 10.000 ảnh từ BDD100K 2D Detection.
    2.  Lập trình kịch bản chia tập cố định theo Video ID: Clean-Train (~50%), Meta-Train (~25%), Val (~10%), Test (~15%).
    3.  Chia tiếp tập Clean-Train thành 3 fold nội bộ theo Video ID để phục vụ huấn luyện xoay vòng.
    4.  Cấu hình và huấn luyện 3 mô hình YOLOv8n xoay vòng nhằm triệt tiêu hiện tượng vòng lặp tự xác nhận (self-confirmation bias).
    5.  Thực hiện suy luận để trích xuất dự đoán out-of-fold cho Clean-Train và dự đoán ensemble (trung bình bounding box và confidence) cho các tập còn lại.
    6.  Tham gia cùng Thành viên 5 trong đợt kiểm định độc lập tập audit lỗi thật.
*   **Sản phẩm bàn giao:**
    *   Kho dữ liệu đã phân vùng kèm tệp ánh xạ danh sách `video_id` tương ứng từng tập.
    *   Ba tệp trọng số huấn luyện của YOLOv8n.
    *   Tệp dữ liệu lưu trữ toàn bộ bounding box, nhãn dự đoán và điểm tin cậy của mô hình tham chiếu.

### Thành Viên 2: Kỹ Sư Giả Lập Nhiễu & Ghép Cặp Không Gian
*   **Nhiệm vụ trọng tâm:** Thiết kế kịch bản sinh lỗi có kiểm soát trên nhãn và xây dựng thuật toán ghép cặp không gian giữa nhãn hiện tại và dự đoán tham chiếu.
*   **Các đầu việc cụ thể:**
    1.  Lập trình công cụ tiêm lỗi tự động với 4 dạng sai sót:
        *   `MISSING`: Xóa 10–20% bounding box thực tế, tập trung vào đối tượng nhỏ hoặc bị che khuất một phần.
        *   `EXTRA`: Thêm box giả định ngẫu nhiên hoặc tạo box trùng lặp vị trí.
        *   `CLASS`: Đổi nhãn giữa các cặp danh mục tương đồng cao (`car` ↔ `truck`, `person` ↔ `rider`, `bus` ↔ `truck`).
        *   `LOOSE`: Tịnh tiến tọa độ tâm hoặc thay đổi kích thước box từ 15% đến 35%.
    2.  Thiết lập hai bộ tham số tiêm lỗi riêng biệt: Bộ A dùng cho tập Meta-Train và Bộ B (với phân phối nhiễu khác biệt) dùng cho tập Test.
    3.  Cài đặt thuật toán Hungarian hoặc Greedy Matching dựa trên chỉ số giao thoa (IoU) với ngưỡng chuẩn 0.5 để ghép cặp từng nhãn gốc với dự đoán của YOLO.
    4.  Xác định quy tắc gán nhãn trạng thái và màu sắc lớp phủ trực quan (overlay) phục vụ hiển thị trên giao diện: Đỏ cho thiếu nhãn, Cam cho thừa nhãn, Vàng cho sai nhãn lớp, Tím cho lệch tọa độ, Xanh lá cho nhãn chuẩn xác.
*   **Sản phẩm bàn giao:**
    *   Mã nguồn sinh lỗi tự động với khả năng tái lập thông qua seed cố định.
    *   Tập dữ liệu ground truth nhãn lỗi cho Meta-Train và Test.
    *   Bảng ma trận ghép cặp chứa trạng thái so khớp của từng bounding box.

### Thành Viên 3: Kỹ Sư Học Máy Dạng Bảng & Chấm Điểm Rủi Ro
*   **Nhiệm vụ trọng tâm:** Trích xuất các tín hiệu rủi ro đa chiều, xây dựng mô hình xếp hạng LightGBM và thiết lập cơ chế tổng hợp điểm số kèm trọng số an toàn.
*   **Các đầu việc cụ thể:**
    1.  Lập trình trích xuất vector đặc trưng mức box từ kết quả ghép cặp:
        *   *Nhóm A (Tín hiệu bất đồng):* Giá trị IoU, độ lệch điểm tin cậy, chênh lệch phân phối lớp, độ phân tán dự đoán giữa ba mô hình YOLO.
        *   *Nhóm D (Tín hiệu hình học):* Tỷ lệ khung hình (aspect ratio) bất thường, diện tích chuẩn hóa quá bé hoặc quá lớn so với mặt bằng chung.
    2.  Huấn luyện mô hình phân loại nhị phân / xếp hạng LightGBM trên tập Meta-Train để dự đoán xác suất có lỗi của từng box.
    3.  Thực hiện hiệu chuẩn xác suất (Isotonic Regression hoặc Platt Scaling) trên tập Val nhằm đưa điểm số về dải xác suất tin cậy.
    4.  Cài đặt hàm tổng hợp điểm từ mức box lên mức ảnh thông qua toán tử Noisy-OR và toán tử Max.
    5.  Lập trình công thức tính trọng số an toàn:
        $$\text{impact} = w_{\text{lớp}} \cdot (0{,}5 + 0{,}5 \cdot \text{gần})$$
        trong đó lớp người đi bộ và người điều khiển phương tiện nhận trọng số 3.0.
    6.  Xuất toàn bộ kết quả điểm số, thứ tự hàng đợi và thông tin bounding box nghi vấn ra tệp cấu trúc tĩnh phục vụ giao diện.
*   **Sản phẩm bàn giao:**
    *   Bảng dữ liệu đặc trưng dạng bảng (tabular dataset).
    *   Tệp mô hình LightGBM đã hiệu chuẩn.
    *   Tệp dữ liệu tổng hợp hoàn chỉnh chứa toàn bộ thông tin hàng đợi ưu tiên.

### Thành Viên 4: Kỹ Sư Phát Triển Giao Diện Người Dùng & Trải Nghiệm
*   **Nhiệm vụ trọng tâm:** Thiết kế và xây dựng ứng dụng web kiểm duyệt tập trung vào hiệu năng thao tác, trực quan hóa vùng nghi vấn và quản trị ngân sách thời gian.
*   **Các đầu việc cụ thể:**
    1.  Xây dựng giao diện trên nền tảng Streamlit hoặc kết hợp FastAPI với React.
    2.  Thiết lập cơ chế đọc dữ liệu tính toán trước (pre-computed json) nhằm bảo đảm tốc độ chuyển đổi khung hình dưới 200 mili-giây, không tính toán mô hình thời gian thực.
    3.  Lập trình màn hình kiểm duyệt chính với các thành phần:
        *   Hàng đợi danh sách ảnh xếp theo điểm rủi ro giảm dần kèm chỉ số nguy cơ.
        *   Khung ảnh trung tâm có lớp phủ đồ họa màu sắc phân biệt theo mã lỗi, tích hợp tính năng tự động phóng to (auto-zoom) vào bounding box nghi vấn.
        *   Hệ thống phím tắt bàn phím: Phím [A] xác nhận nhãn đạt, Phím [E] mở bảng chỉnh sửa, Phím [D] xóa box thừa, Phím [Space] chuyển ảnh kế tiếp.
    4.  Xây dựng thanh trượt ngân sách kiểm duyệt (Budget Slider) cho phép người dùng điều chỉnh tỷ lệ ảnh muốn duyệt (từ 5% đến 100%) và hiển thị trực quan số lỗi ước tính bắt được cùng tỷ lệ lỗi tồn đọng.
    5.  Thiết lập màn hình tổng kết phiên làm việc: đếm tổng số ảnh đã duyệt, số lỗi thực tế phát hiện, thời gian trung bình mỗi ảnh và ước lượng tỷ lệ hoàn thành mục tiêu.
*   **Sản phẩm bàn giao:**
    *   Ứng dụng web hoạt động ổn định, không giật lag.
    *   Kịch bản kiểm thử giao diện bảo đảm tương thích trên các trình duyệt tiêu chuẩn.

### Thành Viên 5: Chuyên Viên Đánh Giá Chất Lượng, Thẩm Định & Báo Cáo
*   **Nhiệm vụ trọng tâm:** Xây dựng bộ chuẩn đối soát lỗi thực tế, tổ chức thực nghiệm đo lường hiệu quả kinh tế và tổng hợp báo cáo khoa học.
*   **Các đầu việc cụ thể:**
    1.  Trích xuất ngẫu nhiên phân tầng 200–300 ảnh từ tập Test đại diện cho các điều kiện ánh sáng (ngày/đêm), thời tiết và mật độ giao thông.
    2.  Cùng Thành viên 1 thực hiện rà soát độc lập toàn bộ nhãn gốc có sẵn trên tập ảnh này để ghi nhận các lỗi thực tế ngoài đời.
    3.  Họp thống nhất các điểm bất đồng giữa hai người và tính toán chỉ số Cohen's Kappa để chứng minh độ khách quan của tập audit.
    4.  Tổ chức đợt thử nghiệm Pilot có kiểm soát trên tối thiểu ba người dùng thực tế:
        *   Áp dụng thiết kế chéo (crossover design): mỗi người kiểm duyệt một nửa theo thứ tự tuần tự truyền thống và một nửa theo hàng đợi ưu tiên có hỗ trợ trực quan.
        *   Ghi nhận tự động thời gian thao tác bấm nút trên từng khung hình.
    5.  Tổng hợp dữ liệu thực nghiệm, tính toán chỉ số Recall@20%, vẽ 4 đường cong đối chứng trên biểu đồ Recall@k và biểu đồ gia tăng lũy tích (Lift Chart).
    6.  Lập bảng phân tích kinh tế so sánh thời gian tiết kiệm đối chiếu với tỷ lệ lỗi còn sót.
    7.  Biên soạn bộ slide báo cáo chính thức và điều phối diễn tập kịch bản demo 3 phút.
*   **Sản phẩm bàn giao:**
    *   Tệp ground truth tập audit lỗi thật kèm báo cáo chỉ số Cohen's Kappa.
    *   Tệp dữ liệu log thời gian thực nghiệm Pilot.
    *   Tập hợp mã nguồn vẽ biểu đồ hiệu năng và bảng số liệu phân tích kinh tế.
    *   Bộ slide thuyết trình hoàn chỉnh và kịch bản thuyết minh bảo vệ đề tài.

---

## 4. Lộ Trình Triển Khai 10 Ngày (Hai Giai Đoạn)

### Giai Đoạn 1: Xây Dựng Bản Chạy Thông Hệ Thống (Ngày 1 Đến Ngày 5)
Mục tiêu là hoàn thành phiên bản tối thiểu (MVP) có thể vận hành thông suốt từ khâu dữ liệu thô đến màn hình thao tác kiểm duyệt.

*   **Ngày 1:**
    *   TV1 cắt trích 10.000 ảnh từ BDD100K, hoàn tất chia video split 4 tập và 3 fold nội bộ trong Clean-Train.
    *   TV2 hoàn thành cấu trúc thư mục và tài liệu đặc tả 4 mã lỗi.
    *   TV4 dựng khung giao diện web cơ bản với dữ liệu giả định.
    *   TV3 và TV5 chuẩn bị môi trường tính toán và biểu mẫu ghi nhận lỗi.
*   **Ngày 2:**
    *   TV2 viết và chạy script tiêm lỗi có kiểm soát cho Meta-Train (Bộ A) và Test (Bộ B).
    *   TV1 thiết lập môi trường huấn luyện YOLOv8n trên các fold dữ liệu.
    *   TV4 hoàn thiện hiển thị lớp phủ màu sắc bounding box trên giao diện.
*   **Ngày 3:**
    *   TV1 huấn luyện hoàn tất 3 mô hình YOLOv8n, xuất dữ liệu dự đoán out-of-fold và ensemble.
    *   TV2 tiếp nhận kết quả dự đoán từ TV1, chạy thuật toán ghép cặp IoU và gán mã lý do trực quan.
    *   TV5 trích xuất tập mẫu 200–300 ảnh từ Test phục vụ công tác audit.
*   **Ngày 4:**
    *   TV3 tiếp nhận bảng ghép cặp từ TV2, trích xuất bảng đặc trưng Nhóm A và D, tiến hành huấn luyện LightGBM và gộp điểm mức ảnh.
    *   TV4 bổ sung tính năng điều hướng bằng phím tắt trên giao diện web.
    *   TV1 và TV5 bắt đầu phiên rà soát độc lập trên tập mẫu 200 ảnh.
*   **Ngày 5:**
    *   TV3 xuất tệp kết quả điểm số toàn diện của tập dữ liệu kiểm thử.
    *   TV4 nạp dữ liệu từ TV3 vào giao diện, hoàn thành phiên bản chạy thông đầu tiên và kiểm thử toàn bộ luồng thao tác.

### Giai Đoạn 2: Hoàn Thiện Thực Nghiệm, Đánh Giá & Báo Cáo (Ngày 6 Đến Ngày 10)
Mục tiêu là thu thập đầy đủ bằng chứng khoa học định lượng, đo lường thời gian thực tế và tinh chỉnh kịch bản bảo vệ.

*   **Ngày 6:**
    *   TV3 bổ sung module tính Trọng số an toàn (Impact Weight), xuất thêm hàng đợi ở chế độ ưu tiên an toàn.
    *   TV1 và TV5 hoàn tất rà soát 200 ảnh audit, chốt kết quả thống nhất và tính chỉ số Cohen's Kappa.
    *   TV4 tích hợp thanh trượt ngân sách kiểm duyệt vào giao diện.
*   **Ngày 7:**
    *   TV4 hoàn thiện màn hình tổng kết phiên và cơ chế ghi nhận log thời gian tự động.
    *   TV3 chạy kiểm thử mô hình trên tập audit 200 ảnh thật để đo lường độ chính xác thực tế.
    *   TV2 kiểm tra lại phân phối mã lỗi và độ chính xác của các mã giải thích (Explanation Precision).
*   **Ngày 8:**
    *   TV5 chủ trì tổ chức phiên thử nghiệm Pilot bấm giờ thực tế với ít nhất 3 người tham gia theo thiết kế chéo.
    *   TV4 giám sát vận hành hệ thống web trong suốt quá trình thử nghiệm.
    *   Cả nhóm tổng kết dữ liệu thô từ đợt pilot.
*   **Ngày 9:**
    *   TV5 tổng hợp dữ liệu pilot, tính toán thời gian tiết kiệm thực tế, vẽ 4 đường cong Recall@k và biểu đồ Lift Chart.
    *   TV3 và TV1 chạy các đường đối chứng cơ sở (Ngẫu nhiên, Độ phức tạp ảnh, Điểm tin cậy đơn lẻ).
    *   TV5 hoàn thiện bảng số liệu kinh tế và dự thảo cấu trúc slide báo cáo.
*   **Ngày 10:**
    *   Cả nhóm tổ chức diễn tập khớp kịch bản demo 3 phút: từ minh họa sự lãng phí của cách làm tuần tự, chuyển sang hàng đợi ưu tiên, xử lý bằng phím tắt, thao tác thanh ngân sách đến tổng kết phiên.
    *   TV1 rà soát toàn bộ luận điểm kỹ thuật và chuẩn bị phần phản biện.
    *   TV5 đóng gói toàn bộ slide, biểu đồ và mã nguồn bàn giao.

---

## 5. Quy Chuẩn Giao Tiếp Dữ Liệu Kỹ Thuật (Data Contract)

Để bảo đảm tính liên tục giữa các thành viên, dữ liệu chuyển giao giữa các công đoạn bắt buộc tuân theo định dạng cấu trúc chuẩn.

### Cấu Trúc Bàn Giao Tọa Độ & Dự Đoán (TV1 sang TV2)
Mỗi đối tượng dự đoán được lưu trữ dưới dạng danh sách các phần tử:
*   `image_id`: Chuỗi định danh khung hình.
*   `bbox`: Danh sách 4 tọa độ chuẩn hóa `[x_min, y_min, x_max, y_max]`.
*   `category_name`: Tên lớp đối tượng được nhận diện.
*   `confidence`: Điểm tin cậy của mô hình tham chiếu (từ 0.0 đến 1.0).
*   `model_variance`: Độ phân tán tọa độ giữa các mô hình trong ensemble.

### Cấu Trúc Bàn Giao Hàng Đợi Hoàn Chỉnh (TV3 sang TV4)
Tệp tổng hợp phục vụ giao diện chứa danh sách các khung hình đã xếp thứ tự:
*   `image_path`: Đường dẫn tương đối đến tệp ảnh cục bộ.
*   `risk_score`: Điểm rủi ro tổng hợp của khung hình (từ 0.0 đến 1.0).
*   `safety_score`: Điểm rủi ro sau khi áp dụng trọng số an toàn.
*   `boxes`: Danh sách các bounding box cần hiển thị, mỗi box bao gồm:
    *   `coordinates`: Tọa độ vẽ khung `[x_min, y_min, x_max, y_max]`.
    *   `status`: Một trong các trạng thái `OK`, `MISSING`, `EXTRA`, `CLASS`, `LOOSE`.
    *   `color_code`: Mã màu hiển thị tương ứng.
    *   `description`: Chuỗi văn bản mô tả ngắn gọn lý do nghi vấn phục vụ reviewer.

---

## 6. Tiêu Chí Nghiệm Thu Nội Bộ (Definition of Done)

Một hạng mục chỉ được xác nhận hoàn thành khi đáp ứng trọn vẹn các yêu cầu kỹ thuật sau:

1.  **Tính toàn vẹn của dữ liệu:** Không xảy ra hiện tượng rò rỉ hình ảnh giữa các fold hoặc giữa các tập dữ liệu video đã phân chia.
2.  **Độ bao phủ của chỉ số:** Kết quả thực nghiệm trên tập Test có đủ 4 đường đối chứng trên cùng một đồ thị Recall@k.
3.  **Bằng chứng thực tế:** Tập audit lỗi thật có số lượng tối thiểu 200 ảnh, có báo cáo chỉ số thỏa thuận Cohen's Kappa và tỷ lệ phát hiện lỗi trên tập này vượt tối thiểu gấp 2 lần so với chọn ngẫu nhiên.
4.  **Hiệu năng giao diện:** Ứng dụng web nạp và hiển thị khung hình kèm toàn bộ bounding box trong thời gian dưới 200 mili-giây trên môi trường thử nghiệm cục bộ.
5.  **Tính sẵn sàng của kịch bản:** Kịch bản demo 3 phút được thực hiện trơn tru mà không phát sinh lỗi kỹ thuật hay gián đoạn đường truyền.
