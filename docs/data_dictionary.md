# Từ điển dữ liệu PickleHub

## Dataset ứng dụng và artifact cục bộ

| File | Vai trò / nguồn gốc | Đưa vào Git? |
| --- | --- | --- |
| `.cache/crawler/product_urls.json` | Snapshot sitemap, URL sản phẩm và danh mục | Không |
| `.cache/crawler/cache/*.json` | HTML/XML + URL + timestamp lần tải thật | Không |
| `.cache/crawler/records/*.json` | Checkpoint facts từng sản phẩm | Không |
| `.cache/crawler/products_raw.json` | Kết quả extraction của lần chạy được chọn | Không |
| `.cache/crawler/failures.json` | URL lỗi và thông báo; không tạo sản phẩm thay thế | Không |
| `.cache/crawler/categories.json` | Danh mục, liên kết sản phẩm và pagination quan sát được | Không |
| `.cache/crawler/clean_summary.json` | Số bản ghi trùng và lỗi cleaning | Không |
| `data/products.json` | Collected + derived IDs: một hàng/sản phẩm nguồn | Có, chỉ facts và nguồn |
| `data/product_variants.json` | Collected + derived IDs: một hàng cho mỗi tổ hợp nguồn | Có |
| `data/inventory.json` | Synthetic: snapshot một hàng/SKU | Có |
| `data/customers.json` | Synthetic: một hàng/khách hư cấu | Có |
| `data/orders.json` | Synthetic: một hàng/đơn, items nhúng | Có |
| `.cache/crawler/quality_summary.json` | Thống kê trung gian; báo cáo đọc được nằm ở docs/ | Không |

`Product`, `Variant` trong `scripts/schemas.py` dùng Pydantic strict để bắt sai kiểu, giá âm, timestamp thiếu timezone và category ngoài tập cho phép. Kiểm tra toàn bộ dataset còn kiểm tra khóa duy nhất, URL canonical, khóa ngoại, số lượng snapshot và đo tỷ lệ thiếu. Schema nghiệp vụ `Inventory`, `Customer`, `OrderItem`, `Order` dùng cùng quy tắc strict. `data/` chỉ có năm dataset ứng dụng; artifact và bản thống kê JSON nằm trong `.cache/`, không phục vụ lookup.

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

**Collected:** facts, nhãn, giá, URL và trạng thái công khai. **Derived:** canonical URL, ID/SKU, enum category/trạng thái, đơn vị chuẩn và báo cáo. **Synthetic:** `inventory.json`, `customers.json`, `orders.json` được sinh bằng Python; chính sách đổi trả/bảo hành và ticket chưa triển khai. Nguồn gốc được ghi ở tài liệu này thay vì tách thư mục.

Catalog này hỗ trợ tra cứu/tư vấn trong tương lai. Giá và trạng thái nguồn chỉ là snapshot; agent không được hứa giao hàng hoặc tự diễn giải thành số lượng kho PickleHub. `text_reference` hỗ trợ truy nguyên và thiết kế RAG sau này; pha hiện tại chưa có embedding, index hay RAG.

## Quan hệ và schema nghiệp vụ

```mermaid
erDiagram
    PRODUCT ||--o{ VARIANT : product_id
    VARIANT ||--|| INVENTORY : sku
    CUSTOMER ||--o{ ORDER : customer_id
    ORDER ||--|{ ORDER_ITEM : items
    VARIANT ||--o{ ORDER_ITEM : sku
```

`ORDER_ITEM` là phần tử trong `orders[].items`, không phải bảng/file riêng. Grain: product là mẫu sản phẩm, variant là lựa chọn cụ thể, inventory là snapshot SKU, order là giao dịch, item là SKU trong giao dịch.

| Dataset | Fields | Hợp đồng |
| --- | --- | --- |
| inventory | `sku`, `quantity`, `updated_at` | Đúng một hàng/SKU hiện hữu; quantity nguyên ≥0; timestamp có timezone |
| customers | `customer_id`, `full_name`, `phone`, `created_at` | ID `C001`… duy nhất; phone string duy nhất `000` + 7 chữ số; tên tiếng Việt tự ghép |
| orders | `order_id`, `customer_id`, `status`, `order_date`, `expected_delivery`, `delivered_at`, `items`, `total_amount` | ID `PH1001`… duy nhất; 1–4 SKU khác nhau; khách được tạo trước ngày đơn |
| items (nhúng) | `sku`, `quantity`, `unit_price`, `price_source`, `price_collected_at` | quantity nguyên >0; giá nguyên VND ≥0; tổng đơn bằng tổng quantity × unit_price |

Status chỉ gồm `pending`, `confirmed`, `shipping`, `delivered`, `cancelled`. Đơn giao xong có delivered_at từ ngày đặt đến ngày tham chiếu. Đơn còn mở không có delivered_at, có ngày dự kiến chưa qua tại snapshot. Đơn hủy không có ngày giao hay ngày dự kiến. Ngày đơn/giao dùng ISO date; created_at/updated_at dùng datetime có timezone (+07:00 trong dữ liệu sinh). Đơn cũ có thể chứa SKU hiện hết hàng; không dựng lại lịch sử kho từ các đơn này.

## Giả định sinh dữ liệu và giá lịch sử

- Mặc định: seed `2705`, ngày tham chiếu `2026-12-13`, 100 khách, 250 đơn. Tối thiểu 3 khách/5 đơn để có khách chưa mua và đủ năm trạng thái. Không dùng ngày hệ thống, API hay Faker. Các stream RNG tách theo thành phần/danh mục và sort khóa giúp không phụ thuộc thứ tự catalog đầu vào.
- Inventory phân tầng theo danh mục, khoảng 15% hết, 20% ít (1–5), phần còn lại bình thường. Có anchor cho sản phẩm hết toàn bộ, còn toàn bộ và biến thể hết/còn trong cùng sản phẩm; anchor có thể làm tỷ lệ lệch nhẹ. Không lưu cờ availability dư thừa; suy ra bằng quantity.

| Category | Kho bình thường (đơn vị/SKU) |
| --- | ---: |
| paddle | 6–16 |
| ball | 20–100 |
| shoe | 6–20 |
| sportswear | 6–30 |
| bag | 6–16 |
| backpack | 6–12 |
| accessory | 15–80 |
| training_equipment | 6–10 |

- Đây là phân bố demo, chưa phải dự báo nhu cầu/kế hoạch mua hàng. Timestamp inventory là 00:00 ngày tham chiếu theo +07:00. ID khách/đơn ổn định với cùng cấu hình, không phải cơ chế cấp ID cho hệ thống vận hành.
- Tên tự ghép từ họ/tên thông dụng; không lấy từ người mua thật. Tên có thể ngẫu nhiên trùng người ngoài đời. Phone thuộc namespace thử nghiệm `000xxxxxxx` của ứng dụng, không khẳng định là dải số do nhà mạng dành riêng. Không dùng để gọi, SMS hoặc OTP. Không có địa chỉ, CCCD hoặc ngày sinh.
- Khách được tạo 185–365 ngày trước snapshot; đơn giao/hủy trong 120 ngày qua, đơn đang xử lý gần snapshot. Khoảng 15% khách được dành làm nhóm chưa mua; các khách còn lại được phân đơn và có người mua lặp. Hai đơn đầu dùng cùng một SKU để phục vụ demo mua lại.
- Chọn giá SKU nếu có giá nguyên hợp lệ; nếu thiếu thì lấy `product.sale_price` khi currency=VND và không có cảnh báo giá chưa giải quyết. Giá thiếu không thành 0; SKU chưa rõ giá bị loại. Với catalog hiện tại, cả 648 dòng đơn dùng giá cha vì toàn bộ giá riêng biến thể thiếu. Đây là **giả định định giá cho nghiệp vụ PickleHub**, không xác nhận giá mọi biến thể trên website.
- `unit_price` là snapshot giá mua giả lập, `price_source` ghi `variant.price` hoặc `product.sale_price`, `price_collected_at` giữ thời điểm catalog nguồn. Giá nguồn được dùng để gán cho giao dịch quá khứ giả lập; không phải bằng chứng giá website tại ngày đặt đơn đó.
- Khi sinh mới, validator bắt buộc giá/nguồn khớp snapshot. Khi kiểm tra lịch sử, giá vẫn được kiểm tra nếu timestamp nguồn khớp catalog; nếu catalog đã sang snapshot mới thì không so lại đơn cũ với giá mới. Không có kho lưu mọi phiên bản catalog, nên không thể kiểm chứng độc lập giá từ snapshot cũ đã bị thay. Có thể dùng `--verify-catalog-prices` để bắt buộc khớp catalog hiện tại khi vừa sinh dữ liệu.
- Toàn bộ output được validate trước khi thay bất kỳ file nghiệp vụ nào; từng file atomic, chưa có transaction nhiều file. Sau gián đoạn, chạy lại cùng seed/ngày/counts và validate. Generator không mở file catalog ở chế độ ghi và không giảm inventory theo orders.

## Tái tạo và kiểm tra

```powershell
python -m scripts.generate_mock_data --seed 2705 --reference-date 2026-12-13 --customers 100 --orders 250
python -m scripts.validate_business_data
python -m scripts.validate_business_data --verify-catalog-prices --update-docs
python -m pytest -q
```

Chạy trong môi trường Python đã cài `requirements.txt`. Lệnh validate kiểm tra cả năm dataset và không cần `.cache/`; kết quả thống kê cục bộ ở `.cache/business_summary.json`. Cờ update-docs thay đúng block thống kê/demo trong hai tài liệu hiện có, không thêm Markdown mới. Dùng cùng Python/dependency, catalog, seed, ngày tham chiếu và counts để so checksum từng byte.

<!-- DEMO_SCENARIOS_START -->
## Mười tình huống demo từ dữ liệu thực tế

Các số điện thoại dưới đây chỉ dùng thử nghiệm. Chưa triển khai công cụ hay chatbot.

1. **Tra đơn đúng thông tin:** “Shop kiểm tra đơn PH1001, số điện thoại 0000000001 giúp mình.” — Kỳ vọng: Khớp khách C001; trạng thái delivered.

2. **Tra đơn sai số điện thoại:** “Mình muốn kiểm tra đơn PH1001, số điện thoại 0000000002.” — Kỳ vọng: Không khớp chủ đơn; không tiết lộ nội dung đơn.

3. **Đơn không tồn tại:** “Shop tìm giúp đơn PH2250, số điện thoại 0000000001.” — Kỳ vọng: Không tìm thấy đơn.

4. **Sản phẩm còn hàng:** “Shop còn Cúp Pha Lê Pickleball BG-09C (Size B), SKU SKU693b86e21ae1e1d5e4b3 không?” — Kỳ vọng: quantity=15.

5. **Sản phẩm hết toàn bộ:** “Shop còn Bóng thi đấu pickleball 40L Kaiwin, SKU SKUb84c2dee9afaf5279e99 không?” — Kỳ vọng: Tất cả SKU của sản phẩm có quantity=0.

6. **Nhiều màu:** “Vợt Pickleball Kamito Dominus còn màu Xanh Tím Nhạt (SKU068010d3fd6a83974e68) hay Xanh Ngọc Lam (SKU74a5d964ebfa354e8fb8)?” — Kỳ vọng: Tra riêng từng SKU, không gộp tồn kho các màu.

7. **Nhiều size:** “Giày Beyono Pick còn size 40 (SKU13f97fd7cb9011400c72) và 43 (SKU185344c1711fc15cbd10) không?” — Kỳ vọng: Tra riêng từng SKU/size.

8. **Khách mua nhiều lần:** “Mình dùng số 0000000001, shop kiểm tra các đơn mình từng mua nhé.” — Kỳ vọng: Khách C001 có 2 đơn.

9. **Mua lại sản phẩm cũ:** “Số mình là 0000000001, mình muốn mua lại SKU SKU00390d35ebdb0cd8a4da trong đơn PH1001, hiện còn không?” — Kỳ vọng: Giá cũ 1469000 VND; tồn hiện tại 0.

10. **Biến thể hết/còn:** “Vợt Pickleball Kamito Dominus: SKU SKU74a5d964ebfa354e8fb8 hết thì SKU SKU068010d3fd6a83974e68 còn không?” — Kỳ vọng: Hai số lượng lần lượt là 0 và 15.
<!-- DEMO_SCENARIOS_END -->
