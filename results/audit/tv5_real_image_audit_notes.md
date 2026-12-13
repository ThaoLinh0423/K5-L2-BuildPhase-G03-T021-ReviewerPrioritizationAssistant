# TV5: audit nhãn gốc trên ảnh thật

## Phạm vi và cách thực hiện

- Nhánh cơ sở: `origin/main` tại commit `10e7044`.
- Xem đủ 250/250 ảnh trong `audit_reviewer_tv5_template.csv` theo `blind_order`, không xem điểm rủi ro hay thứ hạng của mô hình khi chấm.
- Ảnh JPEG gốc lấy theo `image_id` từ [bản sao BDD100K trên Hugging Face](https://huggingface.co/datasets/dronefreak/BDD100K). Các ảnh chỉ lưu cục bộ tại `data/images/audit/`, không đưa vào Git.
- Đối chiếu ảnh với các box nhãn gốc trong `data/annotations/gt_annotations_50k.json`. Tạo 63 contact sheet bốn ảnh để rà soát, rồi mở ảnh đơn lẻ cho các trường hợp nghi ngờ.
- Kết quả độc lập của TV5: `audit_reviewer_tv5.csv`. Đây chưa phải nhãn consensus; chưa tính Cohen's kappa hoặc KPI khi chưa có file TV1.

## Các ảnh được gắn lỗi

| Blind order | Image ID | Loại | Căn cứ |
| ---: | --- | --- | --- |
| 52 | `5c295b82-89599e71` | CLASS | Jeep Wrangler bên trái dải phân cách được gắn `truck`; là SUV. |
| 57 | `472815e4-616d7138` | CLASS | Xe shuttle chở khách màu trắng đỗ bên trái được gắn `truck`; phù hợp `bus`. |
| 62 | `834e32d4-797c5a80` | CLASS | Xe bưu chính dạng step van bên trái được gắn `car`; là xe tải giao hàng. |
| 138 | `367513dd-aea6e03e` | EXTRA | Box `car` tại x=0.000–0.079, y=0.021–0.221 bao biển quảng cáo ở góc trái trên, không có xe. |

Các phương tiện khác có hình dạng van ở ranh giới `car`/`truck` không được gắn lỗi nếu ảnh không đủ căn cứ kết luận. Ảnh tối, vật thể nhỏ ở xa hoặc bị che một phần vẫn là giới hạn của audit thủ công này.
