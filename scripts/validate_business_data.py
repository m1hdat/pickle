"""Offline validation of fictional business datasets and foreign keys."""
from collections import Counter
import argparse
from datetime import datetime
import json

from scripts.common import CRAWLER_CACHE, DATA, ROOT, read_json, write_json
from scripts.schemas import Customer, Inventory, Order, validate_model
from scripts.validate_data import validate_dataset


def validate_inventory(variants, inventory):
    errors = []
    for index, row in enumerate(inventory):
        try:
            validate_model(Inventory, row)
        except ValueError as exc:
            errors.append(f'inventory[{index}]: {exc}')
    expected = {v['sku'] for v in variants}
    counts = Counter(row.get('sku') for row in inventory)
    if set(counts) != expected or any(count != 1 for count in counts.values()):
        errors.append('Inventory must contain exactly one row per catalog SKU, without extras')
    return errors


def validate_customers(customers, reference_date):
    errors = []
    for index, row in enumerate(customers):
        try:
            customer = validate_model(Customer, row)
            if customer.created_at.date() > reference_date:
                errors.append(f'Customer created in the future: {customer.customer_id}')
        except ValueError as exc:
            errors.append(f'customers[{index}]: {exc}')
    for field in ('customer_id', 'phone'):
        if len({row.get(field) for row in customers}) != len(customers):
            errors.append(f'Duplicate customer {field}')
    return errors


def catalog_price(variant, product):
    """PickleHub mock pricing policy; not proof of the website's variant price."""
    if product.get('currency') != 'VND' or any('price' in flag.casefold() for flag in product.get('quality_flags', [])):
        return None
    value = variant.get('price')
    if value is not None:
        return (value, 'variant.price') if type(value) is int and value >= 0 else None
    value = product.get('sale_price')
    return (value, 'product.sale_price') if type(value) is int and value >= 0 else None


def validate_business_data(products, variants, inventory, customers, orders, reference_date, verify_catalog_prices=False):
    catalog_errors, _, _ = validate_dataset(products, variants)
    errors = catalog_errors + validate_inventory(variants, inventory) + validate_customers(customers, reference_date)
    if not customers or not orders:
        errors.append('Customer and order datasets must not be empty')
    if errors:
        return errors
    products_by_id = {p['product_id']: p for p in products}
    variants_by_sku = {v['sku']: v for v in variants}
    customers_by_id = {c['customer_id']: validate_model(Customer, c) for c in customers}
    snapshots = set()
    for row in inventory:
        snapshot = validate_model(Inventory, row).updated_at
        snapshots.add(snapshot)
        if snapshot.date() != reference_date:
            errors.append(f'Inventory timestamp differs from reference date: {row["sku"]}')
    if len(snapshots) != 1:
        errors.append('Inventory must use one consistent snapshot timestamp')
    ids = [row.get('order_id') for row in orders]
    if len(ids) != len(set(ids)):
        errors.append('Duplicate order_id')
    for index, row in enumerate(orders):
        try:
            order = validate_model(Order, row)
        except ValueError as exc:
            errors.append(f'orders[{index}]: {exc}')
            continue
        label = order.order_id
        customer = customers_by_id.get(order.customer_id)
        if customer is None:
            errors.append(f'{label}: unknown customer')
        elif customer.created_at.date() >= order.order_date:
            errors.append(f'{label}: customer must predate order')
        if order.order_date > reference_date:
            errors.append(f'{label}: order in the future')
        if order.expected_delivery and order.expected_delivery < order.order_date:
            errors.append(f'{label}: expected delivery precedes order')
        if order.status == 'delivered':
            if order.delivered_at is None or not order.order_date <= order.delivered_at <= reference_date:
                errors.append(f'{label}: invalid delivered date')
        elif order.delivered_at is not None:
            errors.append(f'{label}: non-delivered order has delivered_at')
        if order.status in ('pending', 'confirmed', 'shipping'):
            if order.expected_delivery is None or order.expected_delivery < reference_date:
                errors.append(f'{label}: active order needs a current/future delivery estimate')
        if order.status == 'cancelled' and order.expected_delivery is not None:
            errors.append(f'{label}: cancelled order must have no delivery estimate')
        if len({item.sku for item in order.items}) != len(order.items):
            errors.append(f'{label}: duplicate item SKU')
        if sum(item.quantity * item.unit_price for item in order.items) != order.total_amount:
            errors.append(f'{label}: total_amount mismatch')
        for item in order.items:
            variant = variants_by_sku.get(item.sku)
            if variant is None:
                errors.append(f'{label}: unknown SKU {item.sku}')
                continue
            product = products_by_id.get(variant['product_id'])
            if product is None:
                errors.append(f'{label}: SKU has no parent product')
                continue
            observed = datetime.fromisoformat(product['collected_at'].replace('Z', '+00:00'))
            if item.price_collected_at > observed:
                errors.append(f'{label}: price evidence newer than available catalog snapshot')
            # Historical line prices survive a later catalog snapshot update.
            if verify_catalog_prices or item.price_collected_at == observed:
                expected = catalog_price(variant, product)
                if expected != (item.unit_price, item.price_source) or item.price_collected_at != observed:
                    errors.append(f'{label}: invalid price or fallback provenance for {item.sku}')
    return errors


def business_statistics(products, variants, inventory, customers, orders):
    stock = {row['sku']: row['quantity'] for row in inventory}
    by_product = {}
    for variant in variants:
        by_product.setdefault(variant['product_id'], []).append(stock[variant['sku']])
    purchases = Counter(order['customer_id'] for order in orders)
    stock_counts = {'out_of_stock': sum(q == 0 for q in stock.values()),
                    'low_stock': sum(1 <= q <= 5 for q in stock.values()),
                    'normal_stock': sum(q >= 6 for q in stock.values())}
    return {
        'products': len(products), 'variants': len(variants), 'inventory': len(inventory),
        'customers': len(customers), 'orders': len(orders),
        'order_items': sum(len(order['items']) for order in orders),
        'stock_counts': stock_counts,
        'stock_percentages': {key: round(100 * count / len(inventory), 2) for key, count in stock_counts.items()},
        'fully_out_of_stock_products': sum(all(q == 0 for q in values) for values in by_product.values()),
        'mixed_stock_products': sum(any(q == 0 for q in values) and any(q > 0 for q in values) for values in by_product.values()),
        'customers_without_orders': sum(c['customer_id'] not in purchases for c in customers),
        'repeat_customers': sum(count >= 2 for count in purchases.values()),
        'statuses': dict(sorted(Counter(order['status'] for order in orders).items())),
        'orders_with_currently_out_of_stock_items': sum(any(stock[i['sku']] == 0 for i in o['items']) for o in orders),
        'price_sources': dict(Counter(item['price_source'] for order in orders for item in order['items'])),
        'order_total_range_vnd': [min(o['total_amount'] for o in orders), max(o['total_amount'] for o in orders)],
    }


def demo_questions(products, variants, inventory, customers, orders):
    parents = {p['product_id']: p for p in products}
    buyers = {c['customer_id']: c for c in customers}
    stock = {row['sku']: row['quantity'] for row in inventory}
    groups = {}
    for variant in sorted(variants, key=lambda v: v['sku']):
        groups.setdefault(variant['product_id'], []).append(variant)
    ordered_groups = sorted(groups)
    order = orders[0]
    buyer = buyers[order['customer_id']]
    wrong = next(c for c in customers if c['phone'] != buyer['phone'])
    missing = 'PH' + str(max(int(o['order_id'][2:]) for o in orders) + 1000)
    available = next(pid for pid in ordered_groups if all(stock[v['sku']] > 0 for v in groups[pid]))
    unavailable = next(pid for pid in ordered_groups if all(stock[v['sku']] == 0 for v in groups[pid]))
    colorful = next(pid for pid in ordered_groups if len({v['color'] for v in groups[pid] if v['color']}) >= 2)
    sized = next(pid for pid in ordered_groups if parents[pid]['category'] == 'shoe' and len({v['size'] for v in groups[pid] if v['size']}) >= 2)
    mixed = next(pid for pid in ordered_groups if any(stock[v['sku']] == 0 for v in groups[pid]) and any(stock[v['sku']] > 0 for v in groups[pid]))
    colors = {}
    sizes = {}
    for v in groups[colorful]:
        if v['color']:
            colors.setdefault(v['color'], v['sku'])
    for v in groups[sized]:
        if v['size']:
            sizes.setdefault(v['size'], v['sku'])
    colors = list(colors.items())[:2]
    sizes = list(sizes.items())[:2]
    repeat = next(c for c in customers if sum(o['customer_id'] == c['customer_id'] for o in orders) >= 2)
    old = next(o for o in orders if o['status'] == 'delivered')
    old_buyer = buyers[old['customer_id']]
    old_sku = old['items'][0]['sku']
    zero = next(v for v in groups[mixed] if stock[v['sku']] == 0)
    positive = next(v for v in groups[mixed] if stock[v['sku']] > 0)
    in_sku, out_sku = groups[available][0]['sku'], groups[unavailable][0]['sku']
    return [
        ('Tra đơn đúng thông tin', f"Shop kiểm tra đơn {order['order_id']}, số điện thoại {buyer['phone']} giúp mình.", f"Khớp khách {buyer['customer_id']}; trạng thái {order['status']}"),
        ('Tra đơn sai số điện thoại', f"Mình muốn kiểm tra đơn {order['order_id']}, số điện thoại {wrong['phone']}.", 'Không khớp chủ đơn; không tiết lộ nội dung đơn'),
        ('Đơn không tồn tại', f"Shop tìm giúp đơn {missing}, số điện thoại {buyer['phone']}.", 'Không tìm thấy đơn'),
        ('Sản phẩm còn hàng', f"Shop còn {parents[available]['name']}, SKU {in_sku} không?", f"quantity={stock[in_sku]}"),
        ('Sản phẩm hết toàn bộ', f"Shop còn {parents[unavailable]['name']}, SKU {out_sku} không?", 'Tất cả SKU của sản phẩm có quantity=0'),
        ('Nhiều màu', f"{parents[colorful]['name']} còn màu {colors[0][0]} ({colors[0][1]}) hay {colors[1][0]} ({colors[1][1]})?", 'Tra riêng từng SKU, không gộp tồn kho các màu'),
        ('Nhiều size', f"{parents[sized]['name']} còn size {sizes[0][0]} ({sizes[0][1]}) và {sizes[1][0]} ({sizes[1][1]}) không?", 'Tra riêng từng SKU/size'),
        ('Khách mua nhiều lần', f"Mình dùng số {repeat['phone']}, shop kiểm tra các đơn mình từng mua nhé.", f"Khách {repeat['customer_id']} có {sum(o['customer_id'] == repeat['customer_id'] for o in orders)} đơn"),
        ('Mua lại sản phẩm cũ', f"Số mình là {old_buyer['phone']}, mình muốn mua lại SKU {old_sku} trong đơn {old['order_id']}, hiện còn không?", f"Giá cũ {old['items'][0]['unit_price']} VND; tồn hiện tại {stock[old_sku]}"),
        ('Biến thể hết/còn', f"{parents[mixed]['name']}: SKU {zero['sku']} hết thì SKU {positive['sku']} còn không?", f"Hai số lượng lần lượt là 0 và {stock[positive['sku']]}"),
    ]


def update_doc_block(path, marker, content):
    start, end = f'<!-- {marker}_START -->', f'<!-- {marker}_END -->'
    existing = path.read_text(encoding='utf-8')
    block = start + '\n' + content.strip() + '\n' + end
    if start in existing:
        before, rest = existing.split(start, 1)
        _, after = rest.split(end, 1)
        updated = before + block + after
    else:
        updated = existing.rstrip() + '\n\n' + block + '\n'
    path.write_text(updated, encoding='utf-8')


def write_business_docs(stats, questions, reference_date):
    lines = ['## Dữ liệu nghiệp vụ giả lập – thống kê thực đo', '', f'Ngày tham chiếu: `{reference_date}`. Số liệu tính từ năm JSON trong `data/`.', '',
             '| Chỉ số | Số lượng |', '| --- | ---: |']
    lines += [f'| {key} | {stats[key]} |' for key in ('products', 'variants', 'inventory', 'customers', 'orders', 'order_items', 'customers_without_orders', 'repeat_customers', 'fully_out_of_stock_products', 'mixed_stock_products', 'orders_with_currently_out_of_stock_items')]
    lines += ['', '| Tồn kho | SKU | % |', '| --- | ---: | ---: |']
    lines += [f'| {key} | {value} | {stats["stock_percentages"][key]} |' for key, value in stats['stock_counts'].items()]
    lines += ['', '| Trạng thái đơn | Số lượng |', '| --- | ---: |']
    lines += [f'| {key} | {value} |' for key, value in stats['statuses'].items()]
    lines += ['', f'Nguồn giá dòng đơn: `{stats["price_sources"]}`. Khoảng tổng đơn: `{stats["order_total_range_vnd"]}` VND.', '',
              'Tất cả khách/đơn/số lượng kho là giả lập. Giá lịch sử được gán từ catalog snapshot, không phải dữ liệu giao dịch thực tế của website. '
              'Không trừ tồn kho hiện tại bằng các đơn lịch sử. Validator kiểm tra schema, uniqueness, khóa ngoại, coverage SKU, tổng tiền, trạng thái và thời gian.']
    update_doc_block(ROOT / 'docs/data_quality_report.md', 'BUSINESS_DATA', '\n'.join(lines))
    lines = ['## Mười tình huống demo từ dữ liệu thực tế', '', 'Các số điện thoại dưới đây chỉ dùng thử nghiệm. Chưa triển khai công cụ hay chatbot.', '']
    for index, (label, question, expected) in enumerate(questions, 1):
        lines += [f'{index}. **{label}:** “{question}” — Kỳ vọng: {expected}.', '']
    update_doc_block(ROOT / 'docs/data_dictionary.md', 'DEMO_SCENARIOS', '\n'.join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-date', type=lambda value: datetime.strptime(value, '%Y-%m-%d').date())
    parser.add_argument('--verify-catalog-prices', action='store_true', help='Require every historical price to match the current catalog snapshot')
    parser.add_argument('--update-docs', action='store_true')
    args = parser.parse_args()
    datasets = {name: read_json(DATA / f'{name}.json') for name in ('products', 'product_variants', 'inventory', 'customers', 'orders')}
    if any(value is None for value in datasets.values()) or not datasets['inventory']:
        raise SystemExit('Missing or empty required datasets; run generate_mock_data first')
    try:
        reference = args.reference_date or validate_model(Inventory, datasets['inventory'][0]).updated_at.date()
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    values = [datasets[name] for name in ('products', 'product_variants', 'inventory', 'customers', 'orders')]
    errors = validate_business_data(*values, reference, verify_catalog_prices=args.verify_catalog_prices)
    if errors:
        print(json.dumps(errors, ensure_ascii=False, indent=2))
        raise SystemExit(1)
    stats = business_statistics(*values)
    questions = demo_questions(*values)
    write_json(CRAWLER_CACHE.parent / 'business_summary.json', {'reference_date': str(reference), 'statistics': stats, 'demo_questions': questions})
    if args.update_docs:
        write_business_docs(stats, questions, reference)
    print('PASS: all five datasets are valid')
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
