# TV5: rà soát ảnh độc lập

tv5-independent-2026-12-13

Đã xem đủ 250 ảnh theo thứ tự mù. Tìm thấy 37 khung bị lỗi hoặc vật thể bị thiếu nhãn trong 34 ảnh. Có 2 ảnh liên quan đến `person` hoặc `rider`. Ở 216 ảnh còn lại, không xác định được lỗi nào chắc chắn.

Mỗi ảnh được xem ở bản tạm rộng 768px có vẽ khung nhãn gốc, và được phóng to khi chưa chắc chắn. Lượt này không đọc mã nguồn, các lượt audit trước, điểm số, thứ hạng, bảng đồng thuận hay phiếu của TV1. Giá trị 0 nghĩa là không xác định được lỗi chắc chắn, không chứng minh rằng nhãn đã đầy đủ.

Ảnh thứ 1–90 lấy từ điểm lưu của chính lượt chạy này. Ảnh thứ 91–250 được xem ở phần chạy tiếp. Nhãn gốc và mã ảnh theo mẫu của TV5 và bộ nhãn gốc BDD100K. Có thể bỏ sót vật thể nhỏ, tối hoặc bị che. Lớp thay thế được đề xuất là nhận định của người rà soát.

Chỉ ghi lỗi chắc chắn của nhãn gốc, theo thứ tự ưu tiên MISSING > CLASS > EXTRA > LOOSE. Đánh dấu nghiêm trọng nếu lỗi liên quan đến `person` hoặc `rider`. Số lỗi là số khung bị lỗi hoặc số vật thể bị thiếu nhãn. Số thứ tự khung gốc bắt đầu từ 0; tọa độ pixel là gần đúng.

| Loại lỗi | Số ảnh có đây là lỗi chính | Số ảnh có chứa loại lỗi này |
|---|---:|---:|
| MISSING | 14 | 14 |
| CLASS | 16 | 16 |
| EXTRA | 4 | 5 |
| LOOSE | 0 | 0 |

Ở cột lỗi chính, mỗi ảnh chỉ được tính một lần. Ở cột cuối, một ảnh có thể được tính ở nhiều dòng.

## Các lỗi tìm thấy theo thứ tự mù

| Thứ tự | Mã ảnh | Loại lỗi | Số lỗi | Nghiêm trọng | Căn cứ |
|---:|---|---|---:|---|---|
| 2 | 31b8e096-7555b48b | CLASS | 1 | Không | Khung 1 `traffic sign` tại (1080,226)-(1279,517) bao chiếc ô tô lớn màu tối ở mép phải; đổi lớp thành `car`. |
| 6 | 9530facd-cbd5c2dc | MISSING | 1 | Không | Thêm `traffic sign` cho biển đỏ hạn chế đỗ/dừng xe nhìn rõ trên cột ở vỉa hè bên phải, khoảng (862,164)-(901,198); nhãn gốc không có khung biển báo nào. |
| 12 | 33af9f8a-e3e28193 | CLASS | 1 | Không | Khung 1 `traffic sign` bao chiếc ô tô lớn màu xám đi ngược chiều ở tiền cảnh bên trái; đổi nhãn thành `car`. |
| 35 | 1de8e6d4-110f2781 | CLASS | 1 | Không | Khung 13 `car` bao biển tên đường Elton St màu xanh lá treo trên cao ở góc trên bên phải; đổi lớp thành `traffic sign`. |
| 43 | 58bcc213-6cf6f0c3 | CLASS | 1 | Không | Khung 37 `traffic light` bao biển tròn đỏ DO NOT ENTER ở lối vào bãi xe bên phải; đổi nhãn thành `traffic sign`. |
| 71 | 8edb33ee-ec1bc2e0 | CLASS | 1 | Không | Khung 11 `traffic light` bao chiếc xe buýt lớn màu đỏ trắng dọc mép trái; đổi lớp thành `bus`. |
| 101 | 5123dde0-c273e0b4 | MISSING | 2 | Không | Thêm hai biển quy định đỗ xe xếp chồng trên cột bên phải, tại x1215-1270, y185-230 và y230-298. |
| 105 | 18ca3d6f-294d3c46 | CLASS | 1 | Có | Khung 6 `traffic light` bao một người đi bộ đang đứng trên vỉa hè bên phải, gần (1074,352). Đổi thành `person`. |
| 110 | 07006b61-9e46ac40 | CLASS | 1 | Không | Khung 2 `bicycle` ở lề phải bao một chiếc xe máy màu xanh lá có ốp đầu xe và gương. Đổi nhãn thành `motorcycle`. |
| 125 | 7d40cbe6-fb4d1d31 | CLASS | 1 | Không | Khung 6 `car` gần (820,397) bao một chiếc xe xích lô màu xanh dương có hai bánh sau hẹp, có nan hoa. Dùng `bicycle`. |
| 128 | 8abafb30-49e9c445 | EXTRA | 1 | Không | Xóa khung 0 `car` tại (560,581)-(563,590). Khung này nằm trên vệt phản chiếu ở nắp ca-pô của xe gắn camera. |
| 137 | b4b09f5b-11633a17 | CLASS | 1 | Không | Khung 3 `truck` phía trước, bên phải chiếc minivan, là xe buýt thành phố có bảng hiển thị tuyến ở đuôi xe. Đổi nhãn thành `bus`. |
| 138 | 367513dd-aea6e03e | EXTRA | 1 | Không | Xóa khung 10 `car` tại (0,15)-(101,159), nằm trên mặt sau của một tấm biển phía sau biển dừng. |
| 147 | 59c6f095-9de9e614 | CLASS | 2 | Không | Khung 2 và 3 `traffic sign` bao hai ô tô màu đỏ và màu tối đi ngược chiều, bên trái dải phân cách. Đổi nhãn cả hai thành `car`. |
| 156 | b8b9ffae-d3cb2bbd | CLASS | 1 | Không | Khung 15 `bus` bao một xe van chở hàng dịch vụ SunPower màu xanh dương, có giá nóc và cửa sau kín. Dùng `truck` cho xe van thương mại nóc cao này. |
| 163 | 7b6b5ad6-69575bf7 | CLASS | 1 | Không | Khung 4 `car` bao một xe nâng cần hạng nặng màu cam ở lề phải. Cần xem lại vì đây là thiết bị xây dựng, không thuộc lớp `car`. |
| 170 | 72fe8eee-d0d3e28f | MISSING | 1 | Không | Thêm biển cảnh báo hình thoi màu cam ngay bên trái đèn tín hiệu 1, khoảng (425,354). |
| 174 | 444bd1cc-7d5dfab3 | EXTRA | 1 | Có | Khung 3 `person` tại (327,372)-(342,378) đánh dấu một mảng nền hẹp phía trên người đang băng qua đường, người này đã có ở khung 2. Xóa khung 3. |
| 180 | 908545b7-aebc873a | MISSING | 1 | Không | Thêm `truck` cho thùng hàng màu trắng nhìn rõ phía sau chiếc taxi bên trái, khoảng (0,205)-(190,365). |
| 185 | 05a45cbf-ffa8ddde | CLASS | 1 | Không | Khung 10 `truck` ở ngoài cùng bên phải là đầu một xe buýt công cộng có bảng điểm đến phát sáng. Đổi nhãn thành `bus`. |
| 191 | 328e2c2d-0b1d0e47 | MISSING | 1 | Không | Thêm `truck` cho phần thùng xe màu xám nhìn thấy phía sau xe SUV 8, tại (545,340)-(655,420). Chi tiết cabin xe nâng chưa chắc chắn. |
| 203 | 639029db-6088438b | MISSING | 1 | Không | Thêm biển trạm xe buýt hình tròn trên cột ngay bên phải đèn tín hiệu 8, gần (260,341). |
| 205 | 0ddb2323-49cf0d76 | MISSING | 1 | Không | Thêm chiếc xe lớn màu trắng chỉ thấy một phần, có cửa sổ bên sáng đèn và đèn hiệu đỏ, ở ngoài cùng bên trái (0,335)-(34,420), có vẻ là xe buýt. Khung 16 nằm xa hơn về bên phải. |
| 207 | 1cf83ba4-706277ba | MISSING | 1 | Không | Thêm biển hạn chế đỗ xe trên tường gạch phía trên bên phải, tại (1180,28)-(1243,67). |
| 208 | 8c57f037-a694761f | MISSING | 1 | Không | Thêm biển No Stopping Any Time phía trên nhóm người đi bộ bên phải, tại (976,58)-(1017,112). |
| 214 | c85416bd-b4812a0c | EXTRA | 1 | Không | Xóa khung 24 `car` tại (782,454)-(785,463), nằm trên vạch trắng ở lề đường. |
| 215 | a88bcdcd-69ef03dd | MISSING | 1 | Không | Thêm đèn giao thông màu xanh dưới kết cấu trên cao, tại (420,123)-(434,165), phía trên và bên phải biển giới hạn chiều cao 10. |
| 220 | 5c295b82-0d89bbb6 | CLASS, EXTRA | 2 | Không | Khung 5 `traffic light` bao tấm biển màu cam phía trên biển tuyến đường 1-9. Đổi thành `traffic sign`. Xóa khung biển báo 8 quanh bảng quảng cáo phía sau cột. |
| 223 | 79062d5b-4935cc23 | MISSING | 1 | Không | Thêm biển hạn chế đỗ xe bên cạnh đèn mũi tên đỏ ở bên trái, tại (150,244)-(163,265). |
| 231 | b1d7b3ac-0bdb47dc | MISSING | 1 | Không | Thêm ô tô màu trắng phía sau các cọc ven đường, giữa khung `person` 16 và 15, tại (680,370)-(726,402). |
| 235 | 40c206d3-13f6f22c | MISSING | 1 | Không | Thêm `car` cho phần đuôi chiếc sedan màu bạc ở lối xe vào, dưới cầu thang, tại (438,430)-(476,478), bên phải khung 5. |
| 240 | 9a4c314c-f21397c4 | CLASS | 1 | Không | Khung 2 `car` ngay bên phải xe van màu vàng là xe có thùng trắng cao, cửa hàng hai cánh và đèn hiệu. Dùng `truck`. |
| 242 | 11502c6d-b66f8ffa | CLASS | 1 | Không | Khung 11 `bus` ở mép trái bao một xe đẩy bán đồ ăn có bảng thực đơn. Gán lớp `bus` là sai. |
| 246 | 1b02f4f3-7dfe3de4 | MISSING | 1 | Không | Thêm `bus` phía sau hai ô tô bên trái, tại (30,221)-(280,302). Nhìn thấy nóc trắng, cửa sổ và bảng tuyến EXPRESS phát sáng. |
