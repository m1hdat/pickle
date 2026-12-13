# Báo cáo chất lượng dữ liệu

Báo cáo sinh từ snapshot thực tế bằng `python -m scripts.validate_data`. Không sử dụng LLM.

- Khoảng thu thập (UTC): 2026-12-13T08:18:12.332440Z → 2026-12-13T08:35:25.006957Z.
- URL sản phẩm phát hiện: **255**.
- Trích xuất thành công: **255**; thất bại: **0**.
- Sản phẩm duy nhất: **255**; biến thể từ ma trận nguồn: **3169**.
- Trang danh mục kiểm tra: 46; lỗi danh mục: 0.
- URL sản phẩm trong ItemList danh mục: 165; bổ sung ngoài sitemap: 20.
- Lỗi validation: **0**; cảnh báo: **27**.

## Phân bố danh mục và khoảng giá

| Danh mục | Sản phẩm | Giá thấp nhất (VND) | Giá cao nhất (VND) |
| --- | ---: | ---: | ---: |
| accessory | 30 | 40000 | 693000 |
| backpack | 7 | 250000 | 1155000 |
| bag | 9 | 69000 | 580000 |
| ball | 13 | 50000 | 170000 |
| paddle | 43 | 723000 | 5149000 |
| shoe | 68 | 330000 | 3740000 |
| sportswear | 84 | 50000 | 340000 |
| training_equipment | 1 | 2350000 | 2350000 |

## Phân bố thương hiệu

| Thương hiệu | Sản phẩm |
| --- | ---: |
| (missing) | 15 |
| Beyono | 35 |
| Bulbal | 13 |
| Donex | 2 |
| Egan | 10 |
| Facolos | 5 |
| Gamicy | 4 |
| Geru | 2 |
| Iwin | 12 |
| Jogarbola | 15 |
| Just Play | 12 |
| Kaiwin | 16 |
| Kamito | 17 |
| Kingtek | 1 |
| Lefus | 4 |
| Lotto | 7 |
| Mira | 5 |
| PTA | 4 |
| Peak | 6 |
| Promax | 6 |
| Riki | 9 |
| Spinnix | 8 |
| Wika | 29 |
| Wilwol | 6 |
| Zocker | 12 |

## Tỷ lệ thiếu – Trường sản phẩm

| Trường | Thiếu / tổng | % |
| --- | ---: | ---: |
| source_product_id | 0 / 255 | 0.0 |
| source_sku | 0 / 255 | 0.0 |
| name | 0 / 255 | 0.0 |
| brand | 15 / 255 | 5.88 |
| category | 0 / 255 | 0.0 |
| subcategory | 0 / 255 | 0.0 |
| original_price | 250 / 255 | 98.04 |
| sale_price | 0 / 255 | 0.0 |
| currency | 0 / 255 | 0.0 |
| availability_status | 0 / 255 | 0.0 |
| image_urls | 0 / 255 | 0.0 |

## Tỷ lệ thiếu – Trường biến thể

| Trường | Thiếu / tổng | % |
| --- | ---: | ---: |
| source_variant_id | 3169 / 3169 | 100.0 |
| variant_name | 3169 / 3169 | 100.0 |
| color | 32 / 3169 | 1.01 |
| size | 0 / 3169 | 0.0 |
| thickness_mm | 3169 / 3169 | 100.0 |
| price | 3169 / 3169 | 100.0 |
| source_availability | 3169 / 3169 | 100.0 |

## Tỷ lệ thiếu – Thông số paddle

| Trường | Thiếu / tổng | % |
| --- | ---: | ---: |
| surface_material | 18 / 43 | 41.86 |
| core_material | 20 / 43 | 46.51 |
| thickness_mm | 22 / 43 | 51.16 |
| weight_g | 43 / 43 | 100.0 |
| length_mm | 32 / 43 | 74.42 |
| width_mm | 32 / 43 | 74.42 |
| handle_length_mm | 31 / 43 | 72.09 |
| grip_circumference_mm | 33 / 43 | 76.74 |
| paddle_shape | 38 / 43 | 88.37 |
| balance | 43 / 43 | 100.0 |
| playing_style | 42 / 43 | 97.67 |
| recommended_skill_level | 43 / 43 | 100.0 |

## Tỷ lệ thiếu – Thông số shoe

| Trường | Thiếu / tổng | % |
| --- | ---: | ---: |
| upper_material | 27 / 68 | 39.71 |
| outsole_material | 24 / 68 | 35.29 |
| court_type | 67 / 68 | 98.53 |
| available_sizes | 0 / 68 | 0.0 |
| colors | 0 / 68 | 0.0 |

## Tỷ lệ thiếu – Thông số ball

| Trường | Thiếu / tổng | % |
| --- | ---: | ---: |
| indoor_or_outdoor | 11 / 13 | 84.62 |
| material | 12 / 13 | 92.31 |
| hole_count | 11 / 13 | 84.62 |
| diameter_mm | 12 / 13 | 92.31 |
| package_quantity | 10 / 13 | 76.92 |

## Trùng lặp và lỗi

```json
{
  "duplicates": {
    "product_ids": 0,
    "skus": 0,
    "urls": 0,
    "name_brand": 0
  },
  "cleaning": {
    "raw_records": 255,
    "duplicate_products_removed": 0,
    "duplicate_variants_removed": 0,
    "rejected": []
  },
  "errors": [],
  "warnings": [
    "P000726bdcdb4f2103e0d: Unparsed measurement weight_g: 225 ± 5g",
    "P145693a563e481986bc0: Unparsed measurement weight_g: 230 ± 5g",
    "P3266d16d7658f0596071: Unparsed measurement weight_g: 230 ± 5g",
    "P3266d16d7658f0596071: Unparsed measurement handle_length_mm: 13.5–14cm (Boxy Handle)",
    "P36b19d146c3a835e94d2: Unparsed measurement thickness_mm: 14mm – 16mm",
    "P36b19d146c3a835e94d2: Unparsed measurement weight_g: 230 ± 5g",
    "P36b19d146c3a835e94d2: Unparsed measurement handle_length_mm: 13.5cm (Octagonal Handle)",
    "P3fafe0840631b7c7bb0e: Unparsed measurement weight_g: 230 ± 10g",
    "P4dc4f5f390fb65265de4: Unparsed measurement weight_g: 221 – 232g",
    "P5141ac6263750ee6e711: Unparsed measurement weight_g: ~225 ± 5 g",
    "P5bafc95fccdd3d0fc87c: Unparsed measurement thickness_mm: 16mm (dòng Aspire có bản 13.3mm và 16mm)",
    "P5bafc95fccdd3d0fc87c: Unparsed measurement weight_g: Khoảng 230g",
    "P5bafc95fccdd3d0fc87c: Unparsed measurement handle_length_mm: Khoảng 14cm",
    "P7318c9a9c310ac99ff39: Unparsed measurement weight_g: Khoảng 230g",
    "P783ee1c056cdf9298212: Unparsed measurement weight_g: 225 ± 5g",
    "P7ca9e28fddb794f23779: Unparsed measurement weight_g: Khoảng 225 ± 5g",
    "P7fe873470125de43c0c9: Unparsed measurement weight_g: 230 ± 5g (bản 16mm)",
    "P7fe873470125de43c0c9: Unparsed measurement handle_length_mm: 130–135mm",
    "P8b9cc166b1168a91d63d: Unparsed measurement weight_g: 230 ± 5g",
    "Pa9ed6f2b157562ba0f1d: Unparsed measurement weight_g: Khoảng 225–235g",
    "Pa9ed6f2b157562ba0f1d: Unparsed measurement handle_length_mm: 14cm (cấu trúc TPU + metallic layer)",
    "Pa9fb67aa4a79920b345a: Unparsed measurement weight_g: 228 ± 5g",
    "Pac2821c7e29c34ee63bc: Unparsed measurement weight_g: ~225 ± 5 g",
    "Pb115afaf261ddaf8f882: Unparsed measurement weight_g: 225 ± 5g",
    "Pbd531b41b4f64bfe2224: Unparsed measurement weight_g: 230 ± 10g",
    "Pc4cbc0b54db09617d8f7: Unparsed measurement weight_g: 225 – 235g",
    "Pdefd8f5484e8c2c4cea3: Unparsed measurement weight_g: 230 ± 10g"
  ]
}
```

## Giới hạn và cách diễn giải

- Độ phủ dựa trên sitemap sản phẩm tại thời điểm chạy; không chứng minh đã tìm được sản phẩm không được website công bố trong sitemap.
- Giá là giá hiện hành từ JSON-LD, chưa mặc định là giá giảm. `original_price` chỉ lấy từ initialPromo khi cả giá gốc và giá sale khớp initialProduct/JSON-LD.
- Trường thiếu là null. Thông số chỉ parse từ bảng/specs có nhãn rõ ràng; không suy diễn từ kiến thức sản phẩm hoặc văn bản quảng cáo.
- Trạng thái sản phẩm không phải số lượng kho PickleHub. Giá/trạng thái biến thể thiếu được giữ null, không kế thừa ngầm trạng thái tổng thể.
- Nhãn màu đôi khi là tên sản phẩm: giữ nhãn gốc trong source_options và đặt color=null nếu trùng tên. Không tự dịch các màu mơ hồ.
- Không công bố mô tả dài, FAQ, HTML hay ảnh. Bản quyền nguồn vẫn thuộc chủ sở hữu. Text reference hiện là URL; RAG chưa được triển khai.
- Xem kiểm tra đối chiếu và vấn đề cụ thể của snapshot trong [collection_review.md](collection_review.md).

## Ví dụ record đã qua validation

- `accessory`: [Cúp Pha Lê Pickleball BG-09C (Size B)](https://vinapickleball.vn/cup-pha-le-pickleball-bg-09c-size-b.html), ID `P0370c9dc9a97188965b7`, giá 480000 VND.
- `backpack`: [Balo Bulbal PowerX](https://vinapickleball.vn/balo-bulbal-powerx.html), ID `P5994b86315c575d9f5b8`, giá 1155000 VND.
- `bag`: [Túi đựng vợt Pickleball Wika](https://vinapickleball.vn/tui-dung-vot-pickleball-wika.html), ID `P16654fd1e5d1c1f85701`, giá 80000 VND.
- `ball`: [Bóng thi đấu pickleball 40L Kaiwin](https://vinapickleball.vn/bong-thi-dau-pickleball-40l-kaiwin.html), ID `P011e740cfe6dbfe8e947`, giá 169000 VND.
- `paddle`: [Vợt Pickleball Kamito Dominus](https://vinapickleball.vn/vot-pickleball-kamito-dominus.html), ID `P000726bdcdb4f2103e0d`, giá 3255000 VND.
- `shoe`: [Giày Beyono Pick](https://vinapickleball.vn/giay-beyono-pick.html), ID `P0441d8b2abcd136fe629`, giá 670000 VND.
- `sportswear`: [Áo Thể Thao Bulbal Phonix Nữ](https://vinapickleball.vn/ao-the-thao-bulbal-phonix-nu.html), ID `P01caed2e225dfbe4e50a`, giá 198000 VND.
- `training_equipment`: [Bộ tập đa năng Kingtek K-SpinX Pro](https://vinapickleball.vn/bo-tap-da-nang-kingtek-k-spinx-pro.html), ID `P3ef93110ea210bc1f5b9`, giá 2350000 VND.

<!-- BUSINESS_DATA_START -->
## Dữ liệu nghiệp vụ giả lập – thống kê thực đo

Ngày tham chiếu: `2026-12-13`. Số liệu tính từ năm JSON trong `data/`.

| Chỉ số | Số lượng |
| --- | ---: |
| products | 255 |
| variants | 3169 |
| inventory | 3169 |
| customers | 100 |
| orders | 250 |
| order_items | 648 |
| customers_without_orders | 15 |
| repeat_customers | 73 |
| fully_out_of_stock_products | 4 |
| mixed_stock_products | 163 |
| orders_with_currently_out_of_stock_items | 81 |

| Tồn kho | SKU | % |
| --- | ---: | ---: |
| out_of_stock | 475 | 14.99 |
| low_stock | 632 | 19.94 |
| normal_stock | 2062 | 65.07 |

| Trạng thái đơn | Số lượng |
| --- | ---: |
| cancelled | 17 |
| confirmed | 37 |
| delivered | 131 |
| pending | 22 |
| shipping | 43 |

Nguồn giá dòng đơn: `{'product.sale_price': 648}`. Khoảng tổng đơn: `[135000, 14364000]` VND.

Tất cả khách/đơn/số lượng kho là giả lập. Giá lịch sử được gán từ catalog snapshot, không phải dữ liệu giao dịch thực tế của website. Không trừ tồn kho hiện tại bằng các đơn lịch sử. Validator kiểm tra schema, uniqueness, khóa ngoại, coverage SKU, tổng tiền, trạng thái và thời gian.
<!-- BUSINESS_DATA_END -->
