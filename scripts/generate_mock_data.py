"""Deterministic fictional business data; never uses network or changes catalog."""
import argparse
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
import random

from scripts.common import DATA, read_json, write_json
from scripts.schemas import Customer, Inventory, Order, validate_model
from scripts.validate_business_data import catalog_price, validate_business_data
from scripts.validate_data import validate_dataset

DEFAULT_SEED = 2705
DEFAULT_REFERENCE_DATE = date(2026, 12, 13)
VIETNAM = timezone(timedelta(hours=7))
NORMAL_STOCK = {'paddle': (6, 16), 'ball': (20, 100), 'shoe': (6, 20),
                'sportswear': (6, 30), 'bag': (6, 16), 'backpack': (6, 12),
                'accessory': (15, 80), 'training_equipment': (6, 10)}


def snapshot_timestamp(reference_date):
    return datetime.combine(reference_date, time.min, tzinfo=VIETNAM).isoformat()


def generate_inventory(products, variants, seed, reference_date):
    product_by_id = {p['product_id']: p for p in products}
    by_category, by_product = defaultdict(list), defaultdict(list)
    for variant in sorted(variants, key=lambda v: v['sku']):
        by_category[product_by_id[variant['product_id']]['category']].append(variant['sku'])
        by_product[variant['product_id']].append(variant['sku'])
    quantities = {}
    for category, skus in sorted(by_category.items()):
        rng = random.Random(f'{seed}:inventory:{category}')
        zero, low = round(len(skus) * 0.15), round(len(skus) * 0.20)
        values = [0] * zero + [rng.randint(1, 5) for _ in range(low)]
        values += [rng.randint(*NORMAL_STOCK[category]) for _ in range(len(skus) - zero - low)]
        rng.shuffle(values)
        quantities.update(zip(skus, values))
    # Explicit demo anchors, selected deterministically without website availability.
    groups = sorted(by_product, key=lambda key: (len(by_product[key]), key))
    if groups:
        for sku in by_product[groups[0]]:
            quantities[sku] = 0  # completely out-of-stock product
    mixed = next((key for key in groups[1:] if len(by_product[key]) >= 2), None)
    if mixed:
        quantities[by_product[mixed][0]] = 0
        quantities[by_product[mixed][1]] = NORMAL_STOCK[product_by_id[mixed]['category']][0]
    available = next((key for key in groups[1:] if key != mixed), None)
    if available:
        for sku in by_product[available]:
            quantities[sku] = NORMAL_STOCK[product_by_id[available]['category']][0]
    timestamp = snapshot_timestamp(reference_date)
    return [validate_model(Inventory, {'sku': sku, 'quantity': quantity, 'updated_at': timestamp}).model_dump(mode='json')
            for sku, quantity in sorted(quantities.items())]


def load_catalog():
    products = read_json(DATA / 'products.json')
    variants = read_json(DATA / 'product_variants.json')
    if products is None or variants is None:
        raise FileNotFoundError('Expected data/products.json and data/product_variants.json')
    errors, _, _ = validate_dataset(products, variants)
    if errors or not products or not variants:
        raise ValueError(f'Invalid or empty catalog: {errors}')
    return products, variants


def generate_customers(count, seed, reference_date):
    if not 3 <= count <= 9999999:
        raise ValueError('Customer count must be between 3 and 9999999')
    rng = random.Random(f'{seed}:customers')
    surnames = ['Nguyễn', 'Trần', 'Lê', 'Phạm', 'Hoàng', 'Vũ', 'Đặng', 'Bùi', 'Đỗ', 'Hồ', 'Ngô', 'Dương']
    male = ['Minh Đức', 'Quang Huy', 'Tuấn Anh', 'Hoàng Nam', 'Đức Thành', 'Gia Bảo', 'Anh Khoa', 'Hữu Phúc']
    female = ['Thu Hà', 'Ngọc Linh', 'Mai Anh', 'Thanh Trúc', 'Thảo Vy', 'Khánh Ngân', 'Phương Thảo', 'Hồng Nhung']
    customers = []
    for index in range(1, count + 1):
        name = rng.choice(surnames) + ' ' + rng.choice(male if rng.randrange(2) else female)
        created = datetime.combine(reference_date - timedelta(days=rng.randint(185, 365)), time(9), tzinfo=VIETNAM)
        customers.append(validate_model(Customer, {
            'customer_id': f'C{index:03d}', 'full_name': name,
            'phone': f'000{index:07d}', 'created_at': created.isoformat(),
        }).model_dump(mode='json'))
    return customers


def generate_orders(products, variants, inventory, customers, count, seed, reference_date):
    if count < 5:
        raise ValueError('At least 5 orders are needed to represent all five statuses')
    rng = random.Random(f'{seed}:orders')
    parents = {p['product_id']: p for p in products}
    eligible = {v['sku']: (v, catalog_price(v, parents[v['product_id']]))
                for v in sorted(variants, key=lambda v: v['sku'])
                if catalog_price(v, parents[v['product_id']]) is not None}
    if not eligible:
        raise ValueError('No SKU with resolved VND price')
    customers = sorted(customers, key=lambda c: c['customer_id'])
    active_count = max(2, len(customers) - max(1, round(len(customers) * 0.15)))
    active = customers[:active_count]
    out_of_stock = sorted(row['sku'] for row in inventory if row['quantity'] == 0 and row['sku'] in eligible)
    if not out_of_stock:
        raise ValueError('No priced out-of-stock SKU for historical-order scenario')
    anchor_sku = out_of_stock[0]
    statuses = ['delivered', 'shipping', 'pending', 'confirmed', 'cancelled']
    orders = []
    for index in range(count):
        status = statuses[index] if index < 5 else rng.choices(statuses, weights=[55, 15, 10, 12, 8])[0]
        if status == 'delivered':
            order_date = reference_date - timedelta(days=rng.randint(10, 120))
            expected = order_date + timedelta(days=rng.randint(3, 7))
            delivered = order_date + timedelta(days=rng.randint(2, 7))
        elif status == 'cancelled':
            order_date = reference_date - timedelta(days=rng.randint(1, 120))
            expected = delivered = None
        else:
            max_age = {'pending': 1, 'confirmed': 2, 'shipping': 6}[status]
            order_date = reference_date - timedelta(days=rng.randint(0, max_age))
            expected = reference_date + timedelta(days=rng.randint(0 if status == 'shipping' else 2, 5))
            delivered = None
        size = rng.randint(1, min(4, len(eligible)))
        skus = rng.sample(list(eligible), size)
        if index < 2:
            skus = [anchor_sku] + [sku for sku in skus if sku != anchor_sku][:size - 1]
        items = []
        for sku in skus:
            variant, (unit_price, price_source) = eligible[sku]
            product = parents[variant['product_id']]
            items.append({'sku': sku, 'quantity': rng.randint(1, 4 if product['category'] == 'ball' else 2),
                          'unit_price': unit_price, 'price_source': price_source,
                          'price_collected_at': product['collected_at']})
        # First two orders deliberately belong to the same repeat buyer.
        customer = active[0] if index < 2 else active[index - 1] if index - 1 < len(active) else rng.choice(active)
        order = {'order_id': f'PH{1001 + index}', 'customer_id': customer['customer_id'],
                 'status': status, 'order_date': order_date.isoformat(),
                 'expected_delivery': expected.isoformat() if expected else None,
                 'delivered_at': delivered.isoformat() if delivered else None,
                 'items': items, 'total_amount': sum(item['quantity'] * item['unit_price'] for item in items)}
        orders.append(validate_model(Order, order).model_dump(mode='json'))
    return orders


def generate_business_data(products, variants, seed=DEFAULT_SEED, reference_date=DEFAULT_REFERENCE_DATE, customer_count=100, order_count=250):
    errors, _, _ = validate_dataset(products, variants)
    if errors or not products or not variants:
        raise ValueError(f'Invalid or empty catalog: {errors}')
    inventory = generate_inventory(products, variants, seed, reference_date)
    customers = generate_customers(customer_count, seed, reference_date)
    orders = generate_orders(products, variants, inventory, customers, order_count, seed, reference_date)
    errors = validate_business_data(products, variants, inventory, customers, orders, reference_date, verify_catalog_prices=True)
    if errors:
        raise ValueError(errors)
    return {'inventory': inventory, 'customers': customers, 'orders': orders}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=DEFAULT_SEED)
    parser.add_argument('--reference-date', type=date.fromisoformat, default=DEFAULT_REFERENCE_DATE)
    parser.add_argument('--customers', type=int, default=100)
    parser.add_argument('--orders', type=int, default=250)
    args = parser.parse_args()
    products, variants = load_catalog()
    datasets = generate_business_data(products, variants, args.seed, args.reference_date, args.customers, args.orders)
    # All three datasets are fully validated in memory before any output is replaced.
    for name, rows in datasets.items():
        write_json(DATA / f'{name}.json', rows)
    print('Generated ' + ', '.join(f'{name}={len(rows)}' for name, rows in datasets.items()))


if __name__ == '__main__':
    main()
