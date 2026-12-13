"""Compare a deterministic category sample with cached server-rendered HTML."""
from collections import defaultdict
import hashlib

from bs4 import BeautifulSoup

from scripts.common import PROCESSED, RAW, ROOT, read_json


def main():
    products = read_json(PROCESSED / 'products.json')
    variants = read_json(PROCESSED / 'product_variants.json')
    selected = {}
    for product in sorted(products, key=lambda p: p['source_url']):
        selected.setdefault(product['category'], product)
    rows = []
    for category, product in sorted(selected.items()):
        cache = RAW / 'cache' / (hashlib.sha256(product['source_url'].encode()).hexdigest() + '.json')
        evidence = read_json(cache)
        soup = BeautifulSoup(evidence['body'], 'html.parser')
        headings = [h.get_text(' ', strip=True) for h in soup.select('h1')]
        prices = {int(x['data-product-price']) for x in soup.select('[data-product-price]')}
        name_ok = product['name'] in headings
        price_ok = product['sale_price'] in prices
        variant_count = sum(v['product_id'] == product['product_id'] for v in variants)
        rows.append(f'| {category} | [{product["name"]}]({product["source_url"]}) | {product["sale_price"]} | {name_ok} | {price_ok} | {variant_count} |')
        if not name_ok or not price_ok:
            raise ValueError(f'Rendered sample mismatch: {product["source_url"]}; headings={headings}; prices={prices}')
    path = ROOT / 'docs/collection_review.md'
    path.write_text('\n'.join([
        '# Đối chiếu mẫu thu thập', '',
        'Kiểm tra bằng `python -m scripts.review_samples`, sử dụng HTML HTTP đã cache, không tải lại trang. '
        'Lấy URL nhỏ nhất theo thứ tự chữ trong mỗi danh mục. So sánh tên với h1 và giá JSON-LD với thuộc tính data-product-price trên HTML hiển thị. '
        'Đây là đối chiếu giữa hai biểu diễn cùng nguồn, không xác nhận giá giao dịch hay tồn kho ngoài đời.', '',
        '| Danh mục | Trang nguồn | Giá VND | Tên khớp h1 | Giá khớp HTML | Số biến thể |',
        '| --- | --- | ---: | --- | --- | ---: |', *rows, '',
        '## Thử nghiệm trước khi mở rộng', '',
        'Đã chạy riêng Gamicy Burning T700, sau đó mẫu năm sản phẩm: Gamicy Burning T700, Kaiwin K - PRO 48, '
        'Giày Beyono Pick, Áo Beyono Champ CB11 Nam và Balo Bulbal PowerX. Cả năm trích xuất thành công. '
        'Mẫu cho thấy ma trận chứa tổ hợp thật; nhãn màu bóng có thể là tên sản phẩm; giá và trạng thái riêng biến thể thường thiếu. '
        'Các trường thiếu giữ null. Mẫu năm sản phẩm trước khi mở rộng có 61 hàng biến thể.', '',
        '## Vấn đề đã xử lý và giới hạn', '',
        '- Sitemap có image:loc: chỉ lấy url/loc thuộc namespace sitemap, không coi URL ảnh là sản phẩm.',
        '- Không sinh Cartesian màu × size; không dùng stock để tạo số lượng tồn kho PickleHub.',
        '- Bỏ nhãn màu trùng tên sản phẩm khỏi trường color, vẫn giữ source_options để kiểm toán.',
        '- Phạm vi sản phẩm theo sitemap; kiểm tra danh mục/pagination riêng trong data/raw/categories.json. '
        'Không crawl query màu/size hay bài tư vấn để bù thiếu thông số.',
        '- Không diễn giải model name (T700, 48, 16) thành vật liệu, số lỗ hoặc độ dày khi thiếu nhãn thông số tương ứng.',
        '- Đã đối chiếu thêm Kaiwin Diamond Gen2 16mm: giá 2.990.000 VND, giá gốc 3.442.000 VND; '
        'Kamito Alpha X-14mm và X-16mm: giá 4.050.000 VND, giá gốc 4.560.000 VND. '
        'Cả ba khớp JSON-LD, initialPromo và giá gạch ngang trên HTML cache.',
        '- Thiếu thông số trong trường đã chuẩn hóa không chứng minh trang không đề cập trong văn xuôi. '
        'Parser bảo thủ chỉ lấy bảng/specs có nhãn; source_specifications giữ facts chưa ánh xạ.',
        '- Chưa kiểm thử bằng trình duyệt có JavaScript hoặc xác nhận độc lập với chủ website. '
        'Không xem ma trận kích cỡ là cam kết còn hàng từng lựa chọn.', '',
    ]).rstrip() + '\n', encoding='utf-8')
    print(f'PASS: {len(rows)} category samples matched rendered names and prices')


if __name__ == '__main__':
    main()
