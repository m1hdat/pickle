# Từ điển dữ liệu sản phẩm

## Phân tầng và hợp đồng

| File | Vai trò | Đưa vào Git? |
| --- | --- | --- |
| `.cache/crawler/product_urls.json` | Snapshot sitemap, URL sản phẩm và danh mục | Không |
| `.cache/crawler/cache/*.json` | HTML/XML + URL + timestamp lần tải thật | Không |
| `.cache/crawler/records/*.json` | Checkpoint facts từng sản phẩm | Không |
| `.cache/crawler/products_raw.json` | Kết quả extraction của lần chạy được chọn | Không |
| `.cache/crawler/failures.json` | URL lỗi và thông báo; không tạo sản phẩm thay thế | Không |
| `.cache/crawler/categories.json` | Danh mục, liên kết sản phẩm và pagination quan sát được | Không |
| `.cache/crawler/clean_summary.json` | Số bản ghi trùng và lỗi cleaning | Không |
| `data/products.json` | Một hàng cho mỗi sản phẩm nguồn | Có, chỉ facts và nguồn |
| `data/product_variants.json` | Một hàng cho mỗi tổ hợp có thật trong ma trận nguồn | Có |
| `.cache/crawler/quality_summary.json` | Thống kê trung gian; báo cáo đọc được nằm ở docs/ | Không |

`Product`, `Variant` trong `scripts/schemas.py` dùng Pydantic strict để bắt sai kiểu, giá âm, timestamp thiếu timezone và category ngoài tập cho phép. Kiểm tra toàn bộ dataset còn kiểm tra khóa duy nhất, URL canonical, khóa ngoại, số lượng snapshot và đo tỷ lệ thiếu. Không có khách hàng, đơn hàng hay số lượng tồn kho giả lập trong pha này.

## Sản phẩm – `products.json`

| Field | Kiểu | Nguồn / ý nghĩa |
| --- | --- | --- |
| `product_id` | string | Derived: `P` + 20 ký tự hex đầu SHA-256 của origin + `product` + ID nguồn; fallback URL canonical nếu thiếu ID |
| `source_product_id` | string/null | `initialProduct.id`, giữ ID website |
| `source_sku` | string/null | JSON-LD `Product.sku`; không coi là mã biến thể |
| `name` | string | JSON-LD `Product.name`, NFC, giữ dấu tiếng Việt |
| `brand` | string/null | JSON-LD brand; gộp khác biệt chữ hoa/thường theo thứ tự URL ổn định |
| `category` | enum | Derived từ category slug và tiền tố tên rõ ràng; không biết mapping thì reject |
| `subcategory` | string/null | Category slug nguyên nghĩa của nguồn, ví dụ `shoes-men` |
| `original_price` | int/null | `initialPromo.price`, chỉ khi khớp giá nhúng và giá sale của promo khớp JSON-LD; không tự coi giá hiện hành là giá gốc |
| `sale_price` | int/null | Giá hiện hành JSON-LD Offer.price, VND; tên field theo hợp đồng yêu cầu, không khẳng định đang giảm giá |
| `currency` | `VND`/null | Offer.priceCurrency; không đoán từ locale |
| `source_url` | URL | URL canonical nguồn; bỏ query/fragment, chuẩn HTTPS cùng host |
| `availability_status` | enum/null | Chuyển schema.org InStock/OutOfStock/PreOrder/BackOrder/Discontinued sang snake_case |
| `image_urls` | list URL | Chỉ tham chiếu ảnh từ JSON-LD; không tải hay commit ảnh |
| `collected_at` | ISO 8601 | UTC có offset từ lần tải HTTP; cache không đổi timestamp |
| `specifications` | object | Thông số ánh xạ theo danh mục, có thể null |
| `source_specifications` | object | Facts từ specs/bảng hai cột, giữ nhãn gốc để đối chiếu |
| `provenance` | object | `record_type=collected`, phương pháp, quy tắc thông số, `text_reference` là URL nguồn |
| `quality_flags` | list string | Ví dụ lệch giá JSON-LD/embedded, không parse được đơn vị |

Các category chuẩn: `paddle`, `ball`, `shoe`, `sportswear`, `bag`, `backpack`, `accessory`, `training_equipment`. Category nguồn được giữ riêng. Balo phân biệt bằng tiền tố “Balo”/“Ba lô”; nhóm `equipment-bags` còn lại là bag. `equipment-nets`/`equipment-training` là training_equipment; equipment khác là accessory. Các mục hỗ trợ thể thao trong catalog vẫn là sản phẩm, không phải bài viết về giải đấu.

## Biến thể – `product_variants.json`

| Field | Kiểu | Nguồn / ý nghĩa |
| --- | --- | --- |
| `sku` | string | Derived: `SKU` + 20 ký tự hex SHA-256 từ product_id và ID biến thể nguồn, hoặc JSON options với key được sort |
| `product_id` | string | Khóa ngoại đến products.json |
| `source_variant_id` | string/null | ID của hàng matrix nếu có; không tự tạo ID nguồn |
| `variant_name` | string/null | Tên riêng của hàng matrix nếu có |
| `color` | string/null | Chuẩn hóa nhãn màu; không tự suy ra từ ảnh |
| `size` | string/null | Nhãn nguồn, ví dụ `M`, `38`, `freesize`; không đổi size hệ EU/US |
| `thickness_mm` | number/null | Chỉ nếu hàng matrix cung cấp rõ trường này |
| `price` | int/null | Chỉ giá được khai báo trực tiếp cho hàng matrix, không mặc định giá sản phẩm |
| `source_availability` | enum/null | Chỉ trạng thái riêng được khai báo; không suy từ số lượng kho |
| `source_options` | object | Nhãn gốc `color`, `size`, `thickness_mm` dùng kiểm toán và tạo ID |

Chỉ tạo biến thể từ `variants.matrix`. Có các trục màu và size nhưng không có matrix thì không sinh tổ hợp, đồng thời ghi cảnh báo. SKU không phụ thuộc vị trí discovery, giá, timestamp hay tên sản phẩm. Nếu ID nguồn hoặc nhãn cấu thành identity thay đổi, SKU có thể thay đổi; đây không phải hệ thống nhận diện ngữ nghĩa qua các lần đổi nhãn của website. SHA-256 rút gọn còn 80 bit; validation vẫn bắt collision và uniqueness.

## Thông số theo danh mục

- **Paddle:** `surface_material`, `core_material`, `thickness_mm`, `weight_g`, `length_mm`, `width_mm`, `handle_length_mm`, `grip_circumference_mm`, `paddle_shape`, `balance`, `playing_style`, `recommended_skill_level`.
- **Shoe:** `available_sizes`, `colors`, `upper_material`, `outsole_material`, `court_type`. `available_sizes` là các nhãn lựa chọn có trong ma trận, không bảo đảm mọi size còn hàng. Chuẩn hóa thuộc tính từ nhãn bảng như `Chất liệu upper`, `Thân giày (upper)`, `Đế ngoài`.
- **Ball:** `indoor_or_outdoor`, `material`, `hole_count`, `diameter_mm`, `package_quantity`. Không lấy “48” trong tên model để suy thành số lỗ.
- **Nhóm khác:** facts có nhãn được giữ trong `source_specifications`; không ép dung tích túi hay chất liệu áo vào schema vợt.

Danh sách alias thực thi trong `SPEC_ALIASES` của `scripts/clean_products.py`; mỗi thông số đã ánh xạ có tham chiếu nhãn gốc trong `provenance.specification_rules`. Không khẳng định các trường thiếu là không tồn tại trong văn xuôi nguồn: parser hiện ưu tiên nhãn rõ ràng, không khai thác tự do văn bản mô tả.

Quy tắc bổ sung đã kiểm thử: kích thước có nhãn tường minh như `Dài 425mm, rộng 185mm` được tách thành chiều dài/rộng; `190 x 420mm` chưa rõ thứ tự thì không đoán. Với bóng, `Quy cách: Hộp 3 quả` cho package_quantity=3; chỉ category nguồn chính xác `balls-outdoor`/`balls-indoor` mới được dùng để suy ra outdoor/indoor. Mọi quy tắc này được ghi trong provenance.

## Quy tắc cleaning xác định được

1. Unicode NFC, giải HTML entities, gộp whitespace; giữ dấu và tên gốc. Giá trị rỗng/`$undefined` thành null, không thành 0.
2. Giá: `799.000đ` → 799000; `1.500.000 ₫` → 1500000; chấp nhận chuỗi nhóm nghìn rõ ràng và số nguyên VND. Giá âm, boolean, NaN, giá thập phân VND hoặc văn bản không parse được sẽ reject; 0 tường minh vẫn là 0.
3. Đơn vị: số vô hướng `16 mm`/`16mm` → 16; cm → mm nhân 10; inch → mm nhân 25.4; kg → g nhân 1000. Giá trị khoảng như `200–220 g` giữ raw, normalized=null và cảnh báo. Không lấy trung điểm. Số không có đơn vị chỉ chấp nhận khi key nguồn kết thúc bằng `_mm`/`_g`; nhãn như `Chiều dài` với giá trị `40` chưa rõ đơn vị thì normalized=null. Không giải nghĩa số trong tên model.
4. Màu: alias tường minh như grey/gray → Xám, black → Đen; giữ màu không biết và nhãn màu ghép. Nhãn trùng toàn bộ tên sản phẩm → color=null, giữ source_options.
5. URL: chỉ host `vinapickleball.vn`, bỏ query/fragment và dấu `/` cuối. Sitemap được dedup bằng canonical URL; image:loc không phải URL sản phẩm. Không dùng query canonicalization để truy cập URL màu/size bị robots chặn.
6. Sort theo URL và ID để file ổn định. Bản ghi trùng ID giống hệt được bỏ và đếm; trùng ID khác facts bị reject. Ma trận trùng hàng được dedup theo SKU và đếm; giá trị mâu thuẫn bị reject.
7. Kiểm tra mọi biến thể có product_id tồn tại. Không đưa bản ghi lỗi vào catalog để đạt đủ số lượng.

## Ranh giới collected / derived / synthetic

**Collected:** facts, nhãn, giá, URL và trạng thái công khai. **Derived:** canonical URL, ID/SKU, enum category/trạng thái, đơn vị chuẩn và báo cáo. **Synthetic:** chưa tạo; tồn kho, khách hàng, đơn hàng và chính sách PickleHub thuộc pha sau và phải có nhãn riêng.

Catalog này hỗ trợ tra cứu/tư vấn trong tương lai. Giá và trạng thái nguồn chỉ là snapshot; agent không được hứa giao hàng hoặc tự diễn giải thành số lượng kho PickleHub. `text_reference` hỗ trợ truy nguyên và thiết kế RAG sau này; pha hiện tại chưa có embedding, index hay RAG.
