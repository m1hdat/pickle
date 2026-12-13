"""Offline validation of fictional business datasets and foreign keys."""
from collections import Counter
from datetime import datetime

from scripts.schemas import Customer, Inventory, Order, validate_model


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
    errors = validate_inventory(variants, inventory) + validate_customers(customers, reference_date)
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
            # Historical line prices survive a later catalog snapshot update.
            if verify_catalog_prices or item.price_collected_at == observed:
                expected = catalog_price(variant, product)
                if expected != (item.unit_price, item.price_source) or item.price_collected_at != observed:
                    errors.append(f'{label}: invalid price or fallback provenance for {item.sku}')
    return errors
