# Nguồn dữ liệu và chiến lược trích xuất

## Phạm vi và quyền truy cập

Nguồn: https://vinapickleball.vn/. Kiểm tra trực tiếp trong pha này: `robots.txt`, `/terms`, `/sitemap.xml`, trang chủ, danh mục vợt, bóng và sản phẩm Gamicy Burning T700. Bản HTML kiểm tra chỉ lưu cục bộ trong `data/raw/inspection/`, không đưa vào Git.

Robots hiện cho phép trang công khai nhưng chặn `/api/`, `/admin`, `/account`, `/orders/track`, `/cart`, `/checkout`, `/auth/`, `/login`, `/danh-gia/` và query `_rsc`, `color`, `size`. Pipeline phải kiểm tra robots trước cả request có cache; không gọi API nội bộ hoặc URL lựa chọn biến thể. Điều khoản `/terms`, mục 7, cấm thu thập tự động gây quá tải. Mục 6 bảo lưu bản quyền nội dung và yêu cầu dẫn nguồn khi trích dẫn. Đây không phải giấy phép mở cho toàn bộ website.

Chỉ thu thập thông tin sản phẩm công khai với request tuần tự, tối thiểu 3 giây giữa các request mạng, timeout, retry giới hạn và cache cục bộ. Không tải ảnh; chỉ giữ URL. Không lấy khách hàng, đánh giá cá nhân, đơn hàng hoặc số lượng kho thực tế. Không gọi FIT-AI, Qwen hay dịch vụ trả phí. Chỉ facts đã chuẩn hóa và URL nguồn được xem xét đưa vào Git; HTML, mô tả dài, FAQ và cache bị loại khỏi Git. Không khẳng định có quyền tái cấp phép nội dung nguồn.

## Cấu trúc đã xác minh

- Website dùng Next.js, trả HTML có nội dung server-rendered. Không cần Playwright để lấy dữ liệu mẫu.
- `/sitemap.xml` là sitemap index, có các sitemap riêng `sitemap-products.xml`, `sitemap-categories.xml`, cùng sitemap tin tức và hướng dẫn. Chỉ đọc hai nhánh sản phẩm và danh mục; không duyệt tin tức, sân, giải đấu hay học viện.
- Danh mục có JSON-LD `CollectionPage`, `ItemList`, breadcrumb và liên kết sản phẩm. Ưu tiên sitemap sản phẩm để không phụ thuộc số trang hoặc bộ lọc. Kiểm tra pagination và độ phủ bằng so sánh liên kết danh mục với sitemap; không tự tạo URL trang tiếp theo.
- Lần chạy thực tế: sitemap có 235 URL sản phẩm, 46 danh mục. ItemList của danh mục có 165 URL duy nhất, gồm 20 URL sản phẩm ngoài sitemap. Hợp hai nguồn discovery được 255 URL; cả 255 đều trích xuất thành công. Không thấy liên kết pagination trong 46 danh mục đã kiểm tra. Không suy ra đây là toàn bộ sản phẩm từng tồn tại trên website.
- Lần chạy thực tế: sitemap có 235 URL sản phẩm, 46 danh mục. ItemList của danh mục có 165 URL duy nhất, gồm 20 URL sản phẩm ngoài sitemap. Hợp hai nguồn discovery được 255 URL; cả 255 đều trích xuất thành công. Không thấy liên kết pagination trong 46 danh mục đã kiểm tra. Không suy ra đây là toàn bộ sản phẩm từng tồn tại trên website.
- Chi tiết có JSON-LD `Product`: tên, `sku`, thương hiệu, ảnh, giá hiện tại, tiền tệ và trạng thái `Offer.availability`.
- Đã xác minh ba trang khuyến mãi (Kaiwin Diamond Gen2 16mm, Kamito Alpha X-14mm và X-16mm): `initialProduct.price` là giá trước ưu đãi, còn JSON-LD là giá đang bán. Chỉ lấy giá gốc khi `initialPromo.price` khớp giá nhúng và `initialPromo.sale_price` khớp JSON-LD; HTML cũng hiển thị giá gốc gạch ngang. Không coi mọi chênh giá là giảm giá.
- HTML chứa `self.__next_f.push(...)` với `initialProduct`: mã số nguồn, category slug, `specs`, `variants`. Parse chuỗi JSON bằng JSON decoder, tuyệt đối không `eval` JavaScript.
- Biến thể có các trục `colors`, `sizes` và `matrix` ghi từng tổ hợp thực sự. Chỉ tạo hàng từ `matrix`; không nhân Cartesian. Số lượng `stock`, `stock_qty`, `ownStock` không được giữ; trạng thái tổng thể lấy từ JSON-LD. Biến thể thiếu trạng thái công khai riêng sẽ để null.
- Không thấy tài liệu API công khai trong các trang kiểm tra. Không dò endpoint. Host ảnh `api.vinapickleball.vn` không có nghĩa API sản phẩm được phép sử dụng.

## Phương pháp

Dùng Requests + BeautifulSoup + `xml.etree.ElementTree`. JSON-LD là nguồn facts chính; JSON nhúng bổ sung category/specs/ma trận biến thể mà JSON-LD không có. Parser phải báo lỗi khi không có `Product`, khi dữ liệu nhúng sai định dạng hoặc lệch mã, thay vì lặng lẽ tạo dữ liệu giả. HTML là giao diện có thể thay đổi: kiểm thử offline dùng snippet tổng hợp, còn kiểm tra thực tế đối chiếu mẫu với trang nguồn.

Discovery → extraction raw → cleaning offline → IDs ổn định → validation → báo cáo. Giữ raw riêng cho phép sửa quy tắc mà không tải lại website. Timestamp phản ánh thời điểm HTTP lấy trang, không gán lại thời gian hiện tại khi đọc cache. Mỗi lần làm mới dữ liệu là một snapshot; website có thể thay đổi nên tái lập offline dựa trên snapshot cục bộ, không đảm bảo website bất biến.

Chi tiết quy tắc và kết quả thực thi được bổ sung trong `data_dictionary.md` và `data_quality_report.md` sau khi chạy pipeline.

## Bằng chứng thực thi và tái lập

- Đã thử một sản phẩm, sau đó năm sản phẩm ở năm danh mục trước khi thu thập toàn bộ.
- Đã đối chiếu tên/giá của tám mẫu đại diện với h1 và data-product-price trong HTML; xem `collection_review.md`. Đã kiểm tra thêm ba trang khuyến mãi và sửa cách tách giá gốc/giá đang bán.
- Bộ test offline cuối: **54 passed**, chặn mọi request thật trong test bằng fixture. Bao gồm giá Việt Nam, đơn vị, null, URL/sitemap, ma trận biến thể, ID ổn định, schema, khóa ngoại, retry, robots và ghi atomic trên Windows.
- Đã chạy `python -m scripts.run_pipeline --offline` thành công sau cleaning cuối. SHA-256 trước/sau giống hệt cho cả ba file processed và hai báo cáo (`data_quality_report.md`, `collection_review.md`). Đây là bằng chứng idempotency trên cùng snapshot, không phải cam kết website không đổi.
- SHA-256 `products.json`: `2366255b3e5d4ff4fe26c6664ed086688d5d0bb44ebe4d045b0fea5720216382`.
- SHA-256 `product_variants.json`: `f7905b325d332b5201126031262606df87c8505ebd8c33745c81fd52eec24d7b`.

Có thể kiểm tra lại bằng `Get-FileHash data/processed/*.json -Algorithm SHA256`, chạy pipeline offline rồi so kết quả. Cache chỉ nằm tại máy đã crawl; người clone repository cần tải nguồn một lần trước khi replay. Khi website/điều khoản hoặc parser thay đổi, phải kiểm tra lại độ phủ và mẫu nguồn.

## Bằng chứng thực thi và tái lập

- Đã thử một sản phẩm, sau đó năm sản phẩm ở năm danh mục trước khi thu thập toàn bộ.
- Đã đối chiếu tên/giá của tám mẫu đại diện với h1 và data-product-price trong HTML; xem `collection_review.md`. Đã kiểm tra thêm ba trang khuyến mãi và sửa cách tách giá gốc/giá đang bán.
- Bộ test offline cuối: **54 passed**, chặn mọi request thật trong test bằng fixture. Bao gồm giá Việt Nam, đơn vị, null, URL/sitemap, ma trận biến thể, ID ổn định, schema, khóa ngoại, retry, robots và ghi atomic trên Windows.
- Đã chạy `python -m scripts.run_pipeline --offline` thành công sau cleaning cuối. SHA-256 trước/sau giống hệt cho cả ba file processed và hai báo cáo (`data_quality_report.md`, `collection_review.md`). Đây là bằng chứng idempotency trên cùng snapshot, không phải cam kết website không đổi.
- SHA-256 `products.json`: `2366255b3e5d4ff4fe26c6664ed086688d5d0bb44ebe4d045b0fea5720216382`.
- SHA-256 `product_variants.json`: `f7905b325d332b5201126031262606df87c8505ebd8c33745c81fd52eec24d7b`.

Có thể kiểm tra lại bằng `Get-FileHash data/processed/*.json -Algorithm SHA256`, chạy pipeline offline rồi so kết quả. Cache chỉ nằm tại máy đã crawl; người clone repository cần tải nguồn một lần trước khi replay. Khi website/điều khoản hoặc parser thay đổi, phải kiểm tra lại độ phủ và mẫu nguồn.
