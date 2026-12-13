"""Validate contracts and cross-record invariants; report observed statistics."""
from collections import Counter
import json
import math

from scripts.clean_products import BALL_FIELDS, PADDLE_FIELDS, SHOE_FIELDS
from scripts.common import DATA, CRAWLER_CACHE, ROOT, canonical_url, read_json, write_json
from scripts.schemas import Product, Variant, validate_model


def duplicates(values):
    return sum(count - 1 for count in Counter(values).values() if count > 1)


def validate_dataset(products, variants):
    errors, warnings = [], []
    for model, rows, label in ((Product, products, 'product'), (Variant, variants, 'variant')):
        for index, row in enumerate(rows):
            try:
                validate_model(model, row)
            except ValueError as exc:
                errors.append(f'{label}[{index}]: {exc}')
    duplicate_counts = {}
    for label, rows, field in [('product_ids', products, 'product_id'), ('skus', variants, 'sku'), ('urls', products, 'source_url')]:
        duplicate_counts[label] = duplicates([row.get(field) for row in rows])
        if duplicate_counts[label]:
            errors.append(f'Duplicate {label}: {duplicate_counts[label]}')
    duplicate_counts['name_brand'] = duplicates([(p.get('name', '').casefold(), (p.get('brand') or '').casefold()) for p in products])
    if duplicate_counts['name_brand']:
        warnings.append('Repeated name/brand pairs require review; may be different source products')
    ids = {row.get('product_id') for row in products}
    for row in variants:
        if row.get('product_id') not in ids:
            errors.append(f'Orphan variant {row.get("sku")}')
        value = row.get('thickness_mm')
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0):
            errors.append(f'Invalid variant thickness: {row.get("sku")}')
    for row in products:
        url = row.get('source_url', '')
        try:
            if canonical_url(url) != url:
                errors.append(f'Noncanonical product URL: {url}')
        except ValueError:
            errors.append(f'Invalid source URL: {url}')
        original, sale = row.get('original_price'), row.get('sale_price')
        if isinstance(original, (int, float)) and isinstance(sale, (int, float)) and sale > original:
            warnings.append(f'Sale price exceeds original: {row.get("product_id")}')
        for key, value in row.get('specifications', {}).items():
            if key.endswith('_mm') or key == 'weight_g':
                if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0):
                    errors.append(f'Invalid normalized unit {key}: {row.get("product_id")}')
        warnings.extend(f'{row.get("product_id")}: {flag}' for flag in row.get('quality_flags', []))
    return errors, warnings, duplicate_counts


def missing_rates(rows, fields):
    return {field: {'missing': sum(row.get(field) is None or row.get(field) == [] for row in rows),
                    'total': len(rows),
                    'percent': round(100 * sum(row.get(field) is None or row.get(field) == [] for row in rows) / len(rows), 2) if rows else None}
            for field in fields}


def report(products, variants):
    errors, warnings, duplicate_counts = validate_dataset(products, variants)
    discovery = read_json(CRAWLER_CACHE / 'product_urls.json', {})
    failures = read_json(CRAWLER_CACHE / 'failures.json', [])
    crawl = read_json(CRAWLER_CACHE / 'crawl_summary.json', {})
    cleaning = read_json(CRAWLER_CACHE / 'clean_summary.json', {})
    if not products:
        errors.append('Empty product dataset')
    if crawl.get('requested') != len(discovery.get('products', [])):
        errors.append('Crawl snapshot does not cover discovered product URLs')
    if crawl.get('succeeded', 0) + crawl.get('failed', 0) != crawl.get('requested'):
        errors.append('Inconsistent crawl counters')
    if failures or cleaning.get('rejected'):
        errors.append('Unresolved extraction or cleaning failures')
    if len(products) + cleaning.get('duplicate_products_removed', 0) != crawl.get('succeeded'):
        errors.append('Processed product count does not match extraction snapshot')
    category_counts = Counter(p['category'] for p in products)
    brand_counts = Counter(p['brand'] or '(missing)' for p in products)
    ranges = {}
    for category in sorted(category_counts):
        prices = [p['sale_price'] for p in products if p['category'] == category and p['sale_price'] is not None]
        ranges[category] = {'min': min(prices) if prices else None, 'max': max(prices) if prices else None, 'priced_products': len(prices)}
    fields = ['source_product_id', 'source_sku', 'name', 'brand', 'category', 'subcategory', 'original_price',
              'sale_price', 'currency', 'availability_status', 'image_urls']
    missing = missing_rates(products, fields)
    spec_missing = {}
    for category, keys in [('paddle', PADDLE_FIELDS), ('shoe', SHOE_FIELDS + ['available_sizes', 'colors']), ('ball', BALL_FIELDS)]:
        spec_missing[category] = missing_rates([p['specifications'] for p in products if p['category'] == category], keys)
    variant_missing = missing_rates(variants, ['source_variant_id', 'variant_name', 'color', 'size', 'thickness_mm', 'price', 'source_availability'])
    audit = read_json(CRAWLER_CACHE / 'categories.json', {})
    listed = {url for category in audit.get('categories', []) for url in category.get('structured_product_urls', [])}
    if listed - {p['source_url'] for p in products}:
        errors.append('Category ItemList URLs missing from processed catalog')
    summary = {'discovered_urls': len(discovery.get('products', [])), 'extracted_products': crawl.get('succeeded', 0),
               'failed_extractions': len(failures), 'unique_products': len(products), 'variants': len(variants),
               'category_counts': dict(sorted(category_counts.items())), 'brand_counts': dict(sorted(brand_counts.items())),
               'missing_rates': missing, 'spec_missing_rates': spec_missing, 'variant_missing_rates': variant_missing,
               'duplicate_counts': duplicate_counts, 'cleaning': cleaning, 'price_ranges_vnd': ranges,
               'errors': errors, 'warnings': warnings,
               'category_pages_audited': len(audit.get('categories', [])), 'category_failures': audit.get('failures', []),
               'category_structured_urls': len(listed), 'additional_listing_urls': discovery.get('additional_listing_urls', []),
               'collected_at_min': min((p['collected_at'] for p in products), default=None),
               'collected_at_max': max((p['collected_at'] for p in products), default=None)}
    write_json(CRAWLER_CACHE / 'quality_summary.json', summary)
    lines = ['# Báo cáo chất lượng dữ liệu', '',
             'Báo cáo sinh từ snapshot thực tế bằng `python -m scripts.validate_data`. Không sử dụng LLM.', '',
             f'- Khoảng thu thập (UTC): {summary["collected_at_min"]} → {summary["collected_at_max"]}.',
             f'- URL sản phẩm phát hiện: **{summary["discovered_urls"]}**.',
             f'- Trích xuất thành công: **{summary["extracted_products"]}**; thất bại: **{summary["failed_extractions"]}**.',
             f'- Sản phẩm duy nhất: **{len(products)}**; biến thể từ ma trận nguồn: **{len(variants)}**.',
             f'- Trang danh mục kiểm tra: {summary["category_pages_audited"]}; lỗi danh mục: {len(summary["category_failures"])}.',
             f'- URL sản phẩm trong ItemList danh mục: {len(listed)}; bổ sung ngoài sitemap: {len(summary["additional_listing_urls"])}.',
             f'- Lỗi validation: **{len(errors)}**; cảnh báo: **{len(warnings)}**.', '',
             '## Phân bố danh mục và khoảng giá', '', '| Danh mục | Sản phẩm | Giá thấp nhất (VND) | Giá cao nhất (VND) |', '| --- | ---: | ---: | ---: |']
    for category, count in sorted(category_counts.items()):
        lines.append(f'| {category} | {count} | {ranges[category]["min"]} | {ranges[category]["max"]} |')
    lines += ['', '## Phân bố thương hiệu', '', '| Thương hiệu | Sản phẩm |', '| --- | ---: |']
    lines += [f'| {key} | {count} |' for key, count in sorted(brand_counts.items())]
    for title, rates in [('Trường sản phẩm', missing), ('Trường biến thể', variant_missing)] + [(f'Thông số {c}', r) for c, r in spec_missing.items()]:
        lines += ['', f'## Tỷ lệ thiếu – {title}', '', '| Trường | Thiếu / tổng | % |', '| --- | ---: | ---: |']
        lines += [f'| {key} | {value["missing"]} / {value["total"]} | {value["percent"]} |' for key, value in rates.items()]
    lines += ['', '## Trùng lặp và lỗi', '', '```json', json.dumps({'duplicates': duplicate_counts, 'cleaning': cleaning, 'errors': errors, 'warnings': warnings}, ensure_ascii=False, indent=2), '```', '',
              '## Giới hạn và cách diễn giải', '',
              '- Độ phủ dựa trên sitemap sản phẩm tại thời điểm chạy; không chứng minh đã tìm được sản phẩm không được website công bố trong sitemap.',
              '- Giá là giá hiện hành từ JSON-LD, chưa mặc định là giá giảm. `original_price` chỉ lấy từ initialPromo khi cả giá gốc và giá sale khớp initialProduct/JSON-LD.',
              '- Trường thiếu là null. Thông số chỉ parse từ bảng/specs có nhãn rõ ràng; không suy diễn từ kiến thức sản phẩm hoặc văn bản quảng cáo.',
              '- Trạng thái sản phẩm không phải số lượng kho PickleHub. Giá/trạng thái biến thể thiếu được giữ null, không kế thừa ngầm trạng thái tổng thể.',
              '- Nhãn màu đôi khi là tên sản phẩm: giữ nhãn gốc trong source_options và đặt color=null nếu trùng tên. Không tự dịch các màu mơ hồ.',
              '- Không công bố mô tả dài, FAQ, HTML hay ảnh. Bản quyền nguồn vẫn thuộc chủ sở hữu. Text reference hiện là URL; RAG chưa được triển khai.',
              '- Xem kiểm tra đối chiếu và vấn đề cụ thể của snapshot trong [collection_review.md](collection_review.md).', '',
              '## Ví dụ record đã qua validation', '']
    examples = {}
    for p in products:
        examples.setdefault(p['category'], p)
    for cat, p in sorted(examples.items()):
        lines += [f'- `{cat}`: [{p["name"]}]({p["source_url"]}), ID `{p["product_id"]}`, giá {p["sale_price"]} VND.']
    destination = ROOT / 'docs/data_quality_report.md'
    destination.parent.mkdir(parents=True, exist_ok=True)
    previous = destination.read_text(encoding='utf-8') if destination.exists() else ''
    marker = '<!-- BUSINESS_DATA_START -->'
    business_section = '\n\n' + marker + previous.split(marker, 1)[1] if marker in previous else ''
    destination.write_text(('\n'.join(lines) + business_section).rstrip() + '\n', encoding='utf-8')
    print(f'Validation: errors={len(errors)}, warnings={len(warnings)}; products={len(products)}, variants={len(variants)}')
    return summary


def main():
    summary = report(read_json(DATA / 'products.json', []), read_json(DATA / 'product_variants.json', []))
    if summary['errors']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
