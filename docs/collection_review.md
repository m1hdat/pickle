# Đối chiếu mẫu thu thập

Kiểm tra bằng `python -m scripts.review_samples`, sử dụng HTML HTTP đã cache, không tải lại trang. Lấy URL nhỏ nhất theo thứ tự chữ trong mỗi danh mục. So sánh tên với h1 và giá JSON-LD với thuộc tính data-product-price trên HTML hiển thị. Đây là đối chiếu giữa hai biểu diễn cùng nguồn, không xác nhận giá giao dịch hay tồn kho ngoài đời.

| Danh mục | Trang nguồn | Giá VND | Tên khớp h1 | Giá khớp HTML | Số biến thể |
| --- | --- | ---: | --- | --- | ---: |
| accessory | [Băng Chặn Mồ Hôi TAY iWin Keepa IWR505](https://vinapickleball.vn/bang-chan-mo-hoi-tay-iwin-keepa-iwr505.html) | 50000 | True | True | 4 |
| backpack | [Balo Bulbal PowerX](https://vinapickleball.vn/balo-bulbal-powerx.html) | 1155000 | True | True | 3 |
| bag | [Túi đeo chéo Bulbal Nova Pro](https://vinapickleball.vn/tui-deo-cheo-bulbal-nova-pro.html) | 297000 | True | True | 3 |
| ball | [Bóng pickleball Kaiwin K - PRO 48](https://vinapickleball.vn/bong-pickleball-kaiwin-k-pro-48.html) | 130000 | True | True | 1 |
| paddle | [Vợt Pickleball Beyono PRIME T700](https://vinapickleball.vn/vot-pickleball-beyono-prime-t700.html) | 2030000 | True | True | 3 |
| shoe | [Giày Beyono Pick](https://vinapickleball.vn/giay-beyono-pick.html) | 670000 | True | True | 40 |
| sportswear | [Áo Beyono Champ CB11 Nam](https://vinapickleball.vn/ao-beyono-champ-cb11-nam.html) | 214000 | True | True | 15 |
| training_equipment | [Bộ tập đa năng Kingtek K-SpinX Pro](https://vinapickleball.vn/bo-tap-da-nang-kingtek-k-spinx-pro.html) | 2350000 | True | True | 5 |

## Thử nghiệm trước khi mở rộng

Đã chạy riêng Gamicy Burning T700, sau đó mẫu năm sản phẩm: Gamicy Burning T700, Kaiwin K - PRO 48, Giày Beyono Pick, Áo Beyono Champ CB11 Nam và Balo Bulbal PowerX. Cả năm trích xuất thành công. Mẫu cho thấy ma trận chứa tổ hợp thật; nhãn màu bóng có thể là tên sản phẩm; giá và trạng thái riêng biến thể thường thiếu. Các trường thiếu giữ null. Mẫu năm sản phẩm trước khi mở rộng có 61 hàng biến thể.

## Vấn đề đã xử lý và giới hạn

- Sitemap có image:loc: chỉ lấy url/loc thuộc namespace sitemap, không coi URL ảnh là sản phẩm.
- Không sinh Cartesian màu × size; không dùng stock để tạo số lượng tồn kho PickleHub.
- Bỏ nhãn màu trùng tên sản phẩm khỏi trường color, vẫn giữ source_options để kiểm toán.
- Phạm vi sản phẩm theo sitemap; kiểm tra danh mục/pagination riêng trong .cache/crawler/categories.json. Không crawl query màu/size hay bài tư vấn để bù thiếu thông số.
- Không diễn giải model name (T700, 48, 16) thành vật liệu, số lỗ hoặc độ dày khi thiếu nhãn thông số tương ứng.
- Đã đối chiếu thêm Kaiwin Diamond Gen2 16mm: giá 2.990.000 VND, giá gốc 3.442.000 VND; Kamito Alpha X-14mm và X-16mm: giá 4.050.000 VND, giá gốc 4.560.000 VND. Cả ba khớp JSON-LD, initialPromo và giá gạch ngang trên HTML cache.
- Thiếu thông số trong trường đã chuẩn hóa không chứng minh trang không đề cập trong văn xuôi. Parser bảo thủ chỉ lấy bảng/specs có nhãn; source_specifications giữ facts chưa ánh xạ.
- Chưa kiểm thử bằng trình duyệt có JavaScript hoặc xác nhận độc lập với chủ website. Không xem ma trận kích cỡ là cam kết còn hàng từng lựa chọn.
