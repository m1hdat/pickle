"""Deterministic transformations over raw JSON; no network calls."""
import json
import math
import re

from scripts.common import BASE, DATA, CRAWLER_CACHE, canonical_url, read_json, stable_id, text, write_json
from scripts.schemas import Product, Variant, validate_model


def price(value):
    if value is None or value == '' or str(value).startswith('$'):
        return None
    if isinstance(value, bool):
        raise ValueError('Boolean price')
    if isinstance(value, (int, float)):
        if not math.isfinite(value) or value < 0 or int(value) != value:
            raise ValueError(f'Invalid VND price: {value}')
        return int(value)
    cleaned = re.sub(r'\s*(VND|VNĐ|₫|đ)\s*$', '', text(value), flags=re.I).strip()
    if re.fullmatch(r'\d{1,3}(?:[.,]\d{3})+|\d+', cleaned):
        return int(re.sub(r'[.,]', '', cleaned))
    raise ValueError(f'Unrecognized price: {value}')


def measurement(value, unit):
    if value is None or str(value).startswith('$'):
        return None
    if isinstance(value, bool):
        return None
    match = re.fullmatch(r'\s*(\d+(?:[.,]\d+)?)\s*(mm|cm|inches|inch|in|"|g|gr|gram|kg)?\s*', str(value), re.I)
    if not match:
        return None  # ranges and ambiguous prose must not become invented scalars
    number = float(match[1].replace(',', '.'))
    source_unit = (match[2] or unit).lower()
    factors = {'mm': {'mm': 1, 'cm': 10, 'inch': 25.4, 'inches': 25.4, 'in': 25.4, '"': 25.4},
               'g': {'g': 1, 'gr': 1, 'gram': 1, 'kg': 1000}}
    factor = factors.get(unit, {}).get(source_unit)
    return round(number * factor, 4) if factor is not None and number > 0 else None


def category_for(row):
    source = (text(row.get('source_category')) or '').casefold()
    name = (text(row.get('product_name')) or '').casefold()
    if name.startswith(('balo', 'ba lô')):
        return 'backpack'
    if source.startswith(('vot-', 'paddle')) or name.startswith('vợt '):
        return 'paddle'
    if source.startswith(('ball', 'bong')) or name.startswith('bóng '):
        return 'ball'
    if source.startswith(('shoe', 'giay')) or name.startswith('giày '):
        return 'shoe'
    if source.startswith(('apparel', 'quan-ao')) or name.startswith(('áo ', 'quần ', 'váy ')):
        return 'sportswear'
    if source.startswith('equipment-bags') or name.startswith(('túi ', 'bao vợt')):
        return 'bag'
    if source.startswith(('equipment-nets', 'equipment-training')) or name.startswith(('lưới ', 'máy bắn', 'dụng cụ tập')):
        return 'training_equipment'
    if source.startswith(('equipment', 'accessor', 'phu-kien')):
        return 'accessory'
    raise ValueError(f'Unmapped category: {source!r} for {name}')


def availability(value):
    mapping = {'instock': 'in_stock', 'outofstock': 'out_of_stock', 'preorder': 'preorder',
               'backorder': 'backorder', 'discontinued': 'discontinued'}
    if value is None:
        return None
    return mapping.get(str(value).rsplit('/', 1)[-1].casefold())


def color(value, product_name):
    cleaned = text(value)
    if not cleaned or cleaned.casefold() == (text(product_name) or '').casefold():
        return None
    aliases = {'grey': 'Xám', 'gray': 'Xám', 'black': 'Đen', 'white': 'Trắng',
               'red': 'Đỏ', 'pink': 'Hồng', 'yellow': 'Vàng', 'xám': 'Xám', 'đen': 'Đen',
               'trắng': 'Trắng', 'đỏ': 'Đỏ', 'hồng': 'Hồng', 'vàng': 'Vàng',
               'xanh ngọc': 'Xanh Ngọc', 'xanh bích': 'Xanh Bích', 'xanh đen': 'Xanh Đen'}
    return aliases.get(cleaned.casefold(), cleaned)


SPEC_ALIASES = {
    'surface_material': ['surface_material', 'Chất liệu mặt', 'Mặt vợt', 'Bề mặt', 'Chất liệu bề mặt'],
    'core_material': ['core_material', 'Lõi vợt', 'Chất liệu lõi', 'Lõi'],
    'thickness_mm': ['thickness_mm', 'Độ dày', 'Độ dày lõi'],
    'weight_g': ['weight_g', 'Trọng lượng', 'Khối lượng'],
    'length_mm': ['length_mm', 'Chiều dài', 'Chiều dài vợt'],
    'width_mm': ['width_mm', 'Chiều rộng', 'Chiều rộng vợt'],
    'handle_length_mm': ['handle_length_mm', 'Chiều dài cán', 'Độ dài cán'],
    'grip_circumference_mm': ['grip_circumference_mm', 'Chu vi cán', 'Chu vi tay cầm'],
    'paddle_shape': ['paddle_shape', 'Hình dáng', 'Dáng vợt'],
    'balance': ['balance', 'Cân bằng', 'Điểm cân bằng'],
    'playing_style': ['playing_style', 'Lối chơi', 'Phong cách chơi'],
    'recommended_skill_level': ['recommended_skill_level', 'Trình độ', 'Đối tượng'],
    'upper_material': ['upper_material', 'Thân giày', 'Chất liệu thân giày', 'Chất liệu upper', 'Thân giày (upper)'],
    'outsole_material': ['outsole_material', 'Đế ngoài', 'Chất liệu đế'],
    'court_type': ['court_type', 'Mặt sân', 'Loại sân', 'Mặt sân phù hợp'],
    'indoor_or_outdoor': ['indoor_or_outdoor', 'Môi trường', 'Trong nhà/ngoài trời'],
    'material': ['material', 'Chất liệu', 'Vật liệu chính'],
    'hole_count': ['hole_count', 'Số lỗ'],
    'diameter_mm': ['diameter_mm', 'Đường kính'],
    'package_quantity': ['package_quantity', 'Quy cách đóng gói', 'Số lượng/hộp', 'Quy cách'],
}
PADDLE_FIELDS = list(SPEC_ALIASES)[:12]
SHOE_FIELDS = ['upper_material', 'outsole_material', 'court_type']
BALL_FIELDS = ['indoor_or_outdoor', 'material', 'hole_count', 'diameter_mm', 'package_quantity']


def specifications(row, category):
    source = {text(k).casefold(): v for k, v in row['specs'].items() if text(k)}
    fields = PADDLE_FIELDS if category == 'paddle' else SHOE_FIELDS if category == 'shoe' else BALL_FIELDS if category == 'ball' else []
    result, origins, flags = {}, {}, []
    for key in fields:
        found = next((alias for alias in SPEC_ALIASES[key] if alias.casefold() in source), None)
        value = source[found.casefold()] if found else None
        normalized = text(value)
        if key.endswith('_mm') or key == 'weight_g':
            explicit_units = found and (found.endswith(('_mm', '_g')) or
                                        re.search(r'(mm|cm|inch|\bg\b|kg|gram|gr\b|"\s*$)', str(value), re.I))
            normalized = measurement(value, 'g' if key == 'weight_g' else 'mm') if explicit_units else None
            if value is not None and normalized is None:
                flags.append(f'Unparsed measurement {key}: {text(value)}')
        elif key in ('hole_count', 'package_quantity'):
            match = re.fullmatch(r'(?:hộp\s+|ống\s+|bộ\s+)?(\d+)\s*(?:lỗ|quả|cái)?', normalized or '', re.I)
            normalized = int(match[1]) if match else None
        result[key] = normalized
        if found:
            origins[key] = 'source_specifications.' + found
    if category == 'paddle':
        dimensions = source.get('kích thước')
        if dimensions:
            for key, label in [('length_mm', 'dài'), ('width_mm', 'rộng')]:
                # Explicit axis labels only: do not guess order in 190 x 420mm.
                match = re.search(label + r'\s*(\d+(?:[.,]\d+)?)\s*(mm|cm|inch)\b', str(dimensions), re.I)
                if result[key] is None and match:
                    result[key] = measurement(match[1] + match[2], 'mm')
                    origins[key] = 'source_specifications.Kích thước; explicit ' + label + ' label'
    if category == 'ball' and result['indoor_or_outdoor'] is None:
        if row.get('source_category') in ('balls-outdoor', 'balls-indoor'):
            result['indoor_or_outdoor'] = row['source_category'].removeprefix('balls-')
            origins['indoor_or_outdoor'] = 'source_category exact balls-outdoor/balls-indoor taxonomy'
    if category == 'shoe':
        result['available_sizes'] = sorted({text(v['size']) for v in row['variants'] if text(v.get('size'))}) or None
        result['colors'] = sorted({c for v in row['variants'] if (c := color(v.get('color'), row['product_name']))}) or None
        origins.update({'available_sizes': 'explicit variant matrix size labels; not a stock guarantee',
                        'colors': 'explicit variant matrix color labels'})
    return result, origins, flags


def clean_record(row):
    url = canonical_url(row['source_url'])
    source_id = text(row.get('source_product_id'))
    product_id = stable_id('P', BASE + '|product|' + (source_id or url))
    category = category_for(row)
    specs, origins, flags = specifications(row, category)
    product = {
        'product_id': product_id, 'source_product_id': source_id,
        'source_sku': text(row.get('source_sku')), 'name': text(row['product_name']),
        'brand': text(row.get('brand')), 'category': category, 'subcategory': text(row.get('source_category')),
        'original_price': price(row.get('original_price')), 'sale_price': price(row.get('price')),
        'currency': text(row.get('currency')), 'source_url': url,
        'availability_status': availability(row.get('availability_status')),
        'image_urls': list(dict.fromkeys(row.get('image_urls', []))), 'collected_at': row['collected_at'],
        'specifications': specs, 'source_specifications': {text(k): text(v) for k, v in row['specs'].items() if text(k)},
        'provenance': {'record_type': 'collected', 'extraction': 'JSON-LD + server-embedded initialProduct + tables',
                       'specification_rules': origins, 'price_rule': row.get('price_rule'), 'text_reference': url},
        'quality_flags': list(row.get('parser_warnings', [])) + flags,
    }
    variants = []
    for variant in row['variants']:
        options = {key: text(variant.get(key)) for key in ('color', 'size', 'thickness_mm')}
        variant_id = text(variant.get('source_variant_id'))
        identity = 'id:' + variant_id if variant_id else 'options:' + json.dumps(options, sort_keys=True, ensure_ascii=False)
        cleaned = {
            'sku': stable_id('SKU', product_id + '|variant|' + identity), 'product_id': product_id,
            'source_variant_id': text(variant.get('source_variant_id')), 'variant_name': text(variant.get('variant_name')),
            'color': color(variant.get('color'), row['product_name']), 'size': text(variant.get('size')),
            'thickness_mm': measurement(variant.get('thickness_mm'), 'mm'),
            'price': price(variant.get('variant_price')), 'source_availability': availability(variant.get('availability_status')),
            'source_options': options,
        }
        variants.append(validate_model(Variant, cleaned).model_dump(mode='json'))
    return validate_model(Product, product).model_dump(mode='json'), variants


def clean():
    raw = read_json(CRAWLER_CACHE / 'products_raw.json')
    if raw is None:
        raise FileNotFoundError('Run crawl_products first')
    products, variants, rejected = {}, {}, []
    duplicate_products = duplicate_variants = 0
    brands = {}
    for row in sorted(raw, key=lambda r: r['source_url']):
        try:
            product, rows = clean_record(row)
            brand = product['brand']
            if brand:
                product['brand'] = brands.setdefault(brand.casefold(), brand)
            if product['product_id'] in products:
                if products[product['product_id']] != product:
                    raise ValueError('Conflicting product ID')
                duplicate_products += 1
                continue
            pending = {}
            for variant in rows:
                existing = variants.get(variant['sku']) or pending.get(variant['sku'])
                if existing:
                    if existing != variant:
                        raise ValueError('Conflicting variant ID')
                    duplicate_variants += 1
                pending[variant['sku']] = variant
            products[product['product_id']] = product
            variants.update(pending)
        except (ValueError, TypeError, KeyError) as exc:
            rejected.append({'url': row.get('source_url'), 'error': str(exc)})
    write_json(DATA / 'products.json', sorted(products.values(), key=lambda p: p['product_id']))
    write_json(DATA / 'product_variants.json', sorted(variants.values(), key=lambda v: v['sku']))
    summary = {'raw_records': len(raw), 'duplicate_products_removed': duplicate_products,
               'duplicate_variants_removed': duplicate_variants, 'rejected': rejected}
    write_json(CRAWLER_CACHE / 'clean_summary.json', summary)
    print(f'Cleaned {len(products)} products, {len(variants)} variants; rejected={len(rejected)}')
    return summary


if __name__ == '__main__':
    if clean()['rejected']:
        raise SystemExit(1)
