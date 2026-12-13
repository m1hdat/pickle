"""Read-only deterministic helpdesk lookups; no model SDK or tool-call loop."""
from functools import lru_cache
import hmac
import math
import re

from pydantic import ValidationError

from scripts.common import DATA, read_json, text
from scripts.schemas import Customer, Inventory, LookupOrderArgs, Order, Product, Variant, validate_model


def result(ok, code, data=None, hint=None):
    return {'ok': ok, 'code': code, 'data': data, 'hint': hint}


def _safe_label(value):
    """Bound untrusted display labels; never include HTML or source descriptions."""
    return (text(re.sub(r'<[^>]*>', '', value)) or '')[:160] if isinstance(value, str) else None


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
