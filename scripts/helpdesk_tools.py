"""Read-only deterministic helpdesk lookups; no model SDK or tool-call loop."""
from functools import lru_cache
import hmac
import math
import re
import unicodedata

from pydantic import ValidationError

from scripts.common import DATA, read_json, text
from scripts.schemas import CheckInventoryArgs, Customer, Inventory, LookupOrderArgs, Order, Product, Variant, validate_model
from scripts.validate_business_data import catalog_price

MAX_CANDIDATES = 5


def result(ok, code, data=None, hint=None):
    return {'ok': ok, 'code': code, 'data': data, 'hint': hint}


def _safe_label(value):
    """Bound untrusted display labels; never include HTML or source descriptions."""
    if not isinstance(value, str):
        return None
    return re.sub(r'<[^>]*>|[<>]', '', text(value) or '')[:160] or None


@lru_cache(maxsize=1)
def _load_data():
    """Validate one local snapshot and build indexes once per process."""
    indexes = {}
    for filename, schema, key in [('products', Product, 'product_id'), ('product_variants', Variant, 'sku'),
                                  ('inventory', Inventory, 'sku'), ('customers', Customer, 'customer_id'),
                                  ('orders', Order, 'order_id')]:
        rows = read_json(DATA / f'{filename}.json')
        if not isinstance(rows, list):
            raise ValueError('Dataset must be an array')
        index = {}
        for row in rows:
            parsed = validate_model(schema, row).model_dump(mode='json')
            if parsed[key] in index:
                raise ValueError('Duplicate dataset key')
            index[parsed[key]] = parsed
        indexes[filename] = index
    products, variants = indexes['products'], indexes['product_variants']
    if not products or not variants or set(variants) != set(indexes['inventory']):
        raise ValueError('Incomplete catalog or inventory coverage')
    by_product = {key: [] for key in products}
    for variant in variants.values():
        by_product[variant['product_id']].append(variant)
    for rows in by_product.values():
        rows.sort(key=lambda row: row['sku'])
    phones = [customer['phone'] for customer in indexes['customers'].values()]
    if len(phones) != len(set(phones)):
        raise ValueError('Ambiguous customer phone')
    for order in indexes['orders'].values():
        if order['customer_id'] not in indexes['customers']:
            raise ValueError('Orphan order')
        skus = [item['sku'] for item in order['items']]
        if len(skus) != len(set(skus)) or any(sku not in variants for sku in skus):
            raise ValueError('Invalid order item references')
        if sum(item['quantity'] * item['unit_price'] for item in order['items']) != order['total_amount']:
            raise ValueError('Incorrect order total')
    indexes['by_product'] = by_product
    return indexes


def _thickness(variant, product):
    # Only an explicit normalized parent specification may fill a missing SKU value.
    value = variant['thickness_mm']
    if value is None:
        value = product['specifications'].get('thickness_mm')
    return value if type(value) in (int, float) and math.isfinite(value) and value > 0 else None


def _attributes(variant, product):
    return {'color': _safe_label(variant['color']), 'size': _safe_label(variant['size']),
            'thickness_mm': _thickness(variant, product)}


def _unavailable():
    return result(False, 'DATA_UNAVAILABLE', hint='Dữ liệu chưa sẵn sàng; vui lòng liên hệ hỗ trợ hoặc thử lại sau.')


def lookup_order(order_id=None, phone=None, **extra):
    """Verify order ID + phone independently, then return selected purchase facts."""
    try:
        args = LookupOrderArgs.model_validate({'order_id': order_id, 'phone': phone, **extra})
    except ValidationError:
        return result(False, 'INVALID_ARGUMENTS', hint='Chỉ cung cấp order_id (PH và ít nhất 4 chữ số), phone dạng chuỗi; giữ số 0 đầu.')
    try:
        data = _load_data()
        order = data['orders'].get(args.order_id)
        customer = data['customers'].get(order['customer_id']) if order else None
        if customer is None or not hmac.compare_digest(customer['phone'], args.phone):
            return result(False, 'ORDER_VERIFICATION_FAILED', hint='Kiểm tra lại mã đơn và số điện thoại đã đặt hàng.')
        items = []
        for item in order['items']:
            variant = data['product_variants'][item['sku']]
            product = data['products'][variant['product_id']]
            items.append({'sku': item['sku'], 'product_name': _safe_label(product['name']),
                          **_attributes(variant, product), 'quantity': item['quantity'], 'unit_price': item['unit_price']})
        return result(True, 'ORDER_FOUND', {
            'order_id': order['order_id'], 'status': order['status'], 'items': items,
            'total_amount': sum(item['quantity'] * item['unit_price'] for item in items), 'currency': 'VND',
            'order_date': order['order_date'], 'expected_delivery': order['expected_delivery'], 'delivered_at': order['delivered_at'],
        })
    except (OSError, ValueError, KeyError, TypeError):
        return _unavailable()


def _fold(value):
    normalized = unicodedata.normalize('NFD', (_safe_label(value) or '').casefold().replace('đ', 'd'))
    return ' '.join(''.join(char for char in normalized if not unicodedata.combining(char)).split())


def _match(rows, value, get_label, partial=True):
    query = _fold(value)
    if not query:
        return []
    exact = [row for row in rows if _fold(get_label(row)) == query]
    return exact or ([row for row in rows if query in _fold(get_label(row))] if partial else [])


def _stock_view(variant, product, inventory):
    pricing = catalog_price(variant, product)
    return {'sku': variant['sku'], **_attributes(variant, product),
            'price': pricing[0] if pricing else None, 'quantity': inventory[variant['sku']]['quantity']}


def check_inventory(sku=None, product_name=None, color=None, size=None, thickness_mm=None, **extra):
    """Find an exact SKU or clarify product/variant choices; synthetic stock is authoritative."""
    try:
        args = CheckInventoryArgs.model_validate({'sku': sku, 'product_name': product_name, 'color': color,
                                                'size': size, 'thickness_mm': thickness_mm, **extra})
    except ValidationError:
        return result(False, 'INVALID_ARGUMENTS', hint='Cung cấp sku đầy đủ hoặc product_name (ít nhất 3 ký tự); color/size là chuỗi, thickness_mm là số dương. Không thêm tham số khác.')
    try:
        data = _load_data()
        if args.sku:
            variant = data['product_variants'].get(args.sku)
            if variant is None:
                return result(False, 'VARIANT_NOT_FOUND', hint='Kiểm tra SKU hoặc tìm bằng tên sản phẩm.')
            product = data['products'][variant['product_id']]
            if args.product_name and not _match([product], args.product_name, lambda p: p['name']):
                return result(False, 'VARIANT_NOT_FOUND', hint='SKU không khớp tên sản phẩm; kiểm tra lại bộ lọc.')
            products = [product]
            variants = [variant]
        else:
            products = _match(list(data['products'].values()), args.product_name, lambda p: p['name'])
            products.sort(key=lambda p: p['product_id'])
            if not products:
                return result(False, 'PRODUCT_NOT_FOUND', hint='Kiểm tra tên sản phẩm hoặc cung cấp SKU.')
            if len(products) > 1:
                candidates = [{'product_name': _safe_label(p['name']), 'sku': data['by_product'][p['product_id']][0]['sku']}
                              for p in products[:MAX_CANDIDATES] if data['by_product'][p['product_id']]]
                return result(False, 'AMBIGUOUS_PRODUCT', {'candidates': candidates, 'total': len(products)},
                              'Nêu tên sản phẩm đầy đủ hoặc chọn một SKU gợi ý.')
            product = products[0]
            variants = data['by_product'][product['product_id']]
        if args.color:
            variants = _match(variants, args.color, lambda v: v['color'])
        if args.size:
            variants = _match(variants, args.size, lambda v: v['size'], partial=False)
        if args.thickness_mm is not None:
            variants = [v for v in variants if _thickness(v, product) == args.thickness_mm]
        if not variants:
            return result(False, 'VARIANT_NOT_FOUND', hint='Không có lựa chọn khớp; kiểm tra màu, size, độ dày hoặc bỏ bớt bộ lọc.')
        if len(variants) > 1:
            return result(False, 'AMBIGUOUS_VARIANT', {
                'product_name': _safe_label(product['name']), 'currency': product['currency'], 'total': len(variants),
                'candidates': [_stock_view(v, product, data['inventory']) for v in variants[:MAX_CANDIDATES]],
            }, 'Chọn SKU hoặc bổ sung màu, size, độ dày; mỗi SKU có tồn kho riêng.')
        found = _stock_view(variants[0], product, data['inventory'])
        return result(True, 'IN_STOCK' if found['quantity'] > 0 else 'OUT_OF_STOCK',
                      {'product_name': _safe_label(product['name']), 'currency': product['currency'], **found})
    except (OSError, ValueError, KeyError, TypeError):
        return _unavailable()
