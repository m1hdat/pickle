"""Offline validation of fictional business datasets and foreign keys."""
from collections import Counter

from scripts.schemas import Customer, Inventory, validate_model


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
