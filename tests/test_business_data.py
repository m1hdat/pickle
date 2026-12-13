from copy import deepcopy
from datetime import date
import hashlib
import sys

import pytest

from scripts.common import DATA, read_json, write_json
from scripts.generate_mock_data import DEFAULT_REFERENCE_DATE, generate_business_data
from scripts.validate_business_data import catalog_price, demo_questions, validate_business_data


@pytest.fixture(scope='module')
def catalog():
    return read_json(DATA / 'products.json'), read_json(DATA / 'product_variants.json')


@pytest.fixture(scope='module')
def generated(catalog):
    return generate_business_data(*catalog)


def errors(catalog, rows, **kwargs):
    return validate_business_data(*catalog, rows['inventory'], rows['customers'], rows['orders'], DEFAULT_REFERENCE_DATE, **kwargs)


def test_default_generated_relationships_and_demo_coverage(catalog, generated):
    assert errors(catalog, generated, verify_catalog_prices=True) == []
    products, variants = catalog
    stock = {r['sku']: r['quantity'] for r in generated['inventory']}
    assert len(stock) == len(variants)
    assert any(q == 0 for q in stock.values()) and any(1 <= q <= 5 for q in stock.values()) and any(q >= 6 for q in stock.values())
    assert len(generated['customers']) == 100 and len(generated['orders']) == 250
    buyers = {o['customer_id'] for o in generated['orders']}
    assert len(buyers) < 100
    assert set(o['status'] for o in generated['orders']) == {'pending', 'confirmed', 'shipping', 'delivered', 'cancelled'}
    assert any(stock[i['sku']] == 0 for o in generated['orders'] for i in o['items'])
    questions = demo_questions(products, variants, generated['inventory'], generated['customers'], generated['orders'])
    assert len(questions) == 10 and len(set(q[1] for q in questions)) == 10
    first, second = generated['orders'][:2]
    assert first['status'] == 'delivered' and first['customer_id'] == second['customer_id']
    assert first['items'][0]['sku'] == second['items'][0]['sku']


@pytest.mark.parametrize('mutation', ['missing_inventory', 'extra_inventory', 'duplicate_inventory', 'negative_stock', 'boolean_stock',
                                     'duplicate_customer', 'duplicate_phone', 'non_test_phone', 'invalid_name', 'naive_timestamp',
                                     'unknown_customer', 'unknown_sku', 'duplicate_order', 'duplicate_item',
                                     'zero_quantity', 'boolean_quantity', 'negative_price', 'wrong_total', 'invalid_status',
                                     'future_order', 'customer_after_order', 'early_expected_delivery', 'undelivered_delivered',
                                     'missing_delivered_date', 'future_delivered_date', 'cancelled_delivered',
                                     'wrong_fallback', 'wrong_price', 'future_price_evidence', 'inconsistent_inventory_timestamp'])
def test_reject_invalid_business_records(catalog, generated, mutation):
    rows = deepcopy(generated)
    inventory, customers, orders = rows['inventory'], rows['customers'], rows['orders']
    delivered = orders[0]
    shipping = next(o for o in orders if o['status'] == 'shipping')
    cancelled = next(o for o in orders if o['status'] == 'cancelled')
    if mutation == 'missing_inventory': inventory.pop()
    elif mutation == 'extra_inventory': inventory.append({'sku': 'SKU' + '0' * 20, 'quantity': 1, 'updated_at': inventory[0]['updated_at']})
    elif mutation == 'duplicate_inventory': inventory.append(deepcopy(inventory[0]))
    elif mutation == 'negative_stock': inventory[0]['quantity'] = -1
    elif mutation == 'boolean_stock': inventory[0]['quantity'] = True
    elif mutation == 'duplicate_customer': customers.append(deepcopy(customers[0]))
    elif mutation == 'duplicate_phone': customers[1]['phone'] = customers[0]['phone']
    elif mutation == 'non_test_phone': customers[0]['phone'] = '0912345678'
    elif mutation == 'invalid_name': customers[0]['full_name'] = '   '
    elif mutation == 'naive_timestamp': customers[0]['created_at'] = '2026-01-01T09:00:00'
    elif mutation == 'unknown_customer': delivered['customer_id'] = 'C999999'
    elif mutation == 'unknown_sku': delivered['items'][0]['sku'] = 'SKU' + '0' * 20
    elif mutation == 'duplicate_order': orders.append(deepcopy(delivered))
    elif mutation == 'duplicate_item': delivered['items'] = [deepcopy(delivered['items'][0])] * 2
    elif mutation == 'zero_quantity': delivered['items'][0]['quantity'] = 0
    elif mutation == 'boolean_quantity': delivered['items'][0]['quantity'] = True
    elif mutation == 'negative_price': delivered['items'][0]['unit_price'] = -1
    elif mutation == 'wrong_total': delivered['total_amount'] += 1
    elif mutation == 'invalid_status': delivered['status'] = 'paid'
    elif mutation == 'future_order': delivered['order_date'] = '2027-01-01'
    elif mutation == 'customer_after_order': customers[0]['created_at'] = '2026-12-13T09:00:00+07:00'
    elif mutation == 'early_expected_delivery': delivered['expected_delivery'] = '2020-01-01'
    elif mutation == 'undelivered_delivered': shipping['delivered_at'] = shipping['order_date']
    elif mutation == 'missing_delivered_date': delivered['delivered_at'] = None
    elif mutation == 'future_delivered_date': delivered['delivered_at'] = '2027-01-01'
    elif mutation == 'cancelled_delivered': cancelled['delivered_at'] = cancelled['order_date']
    elif mutation == 'wrong_fallback': delivered['items'][0]['price_source'] = 'variant.price'
    elif mutation == 'wrong_price':
        delivered['items'][0]['unit_price'] += 1
        delivered['total_amount'] = sum(i['quantity'] * i['unit_price'] for i in delivered['items'])
    elif mutation == 'future_price_evidence': delivered['items'][0]['price_collected_at'] = '2027-01-01T00:00:00Z'
    elif mutation == 'inconsistent_inventory_timestamp': inventory[0]['updated_at'] = '2026-12-12T00:00:00+07:00'
    assert errors(catalog, rows), mutation


@pytest.mark.parametrize('variant_price,parent_price,currency,expected', [
    (120, 100, 'VND', (120, 'variant.price')), (None, 100, 'VND', (100, 'product.sale_price')),
    (None, None, 'VND', None), (None, 0, 'VND', (0, 'product.sale_price')),
    (True, 100, 'VND', None), ('120', 100, 'VND', None), (None, -1, 'VND', None),
    (None, 100, None, None), (None, 100, 'USD', None),
])
def test_price_selection(variant_price, parent_price, currency, expected):
    assert catalog_price({'price': variant_price}, {'sale_price': parent_price, 'currency': currency}) == expected


def test_unresolved_price_flag_is_excluded():
    assert catalog_price({'price': None}, {'sale_price': 100, 'currency': 'VND', 'quality_flags': ['JSON-LD and embedded prices differ']}) is None


def test_reproducible_without_mutating_catalog(catalog, generated):
    before = deepcopy(catalog)
    assert generate_business_data(*catalog) == generated
    assert generate_business_data(list(reversed(catalog[0])), list(reversed(catalog[1]))) == generated
    assert catalog == before
    assert generate_business_data(*catalog, seed=1) != generated


def test_configurable_counts_and_reference_date(catalog):
    reference = date(2027, 2, 1)
    rows = generate_business_data(*catalog, seed=13, reference_date=reference, customer_count=12, order_count=20)
    assert len(rows['customers']) == 12 and len(rows['orders']) == 20
    assert validate_business_data(*catalog, rows['inventory'], rows['customers'], rows['orders'], reference) == []
    minimal = generate_business_data(*catalog, customer_count=3, order_count=5)
    assert len(minimal['orders']) == 5


def test_historical_prices_survive_new_catalog_snapshot(catalog, generated):
    products, variants = deepcopy(catalog)
    for product in products:
        product['sale_price'] += 1000
        product['collected_at'] = '2026-12-14T00:00:00Z'
    assert errors((products, variants), generated) == []
    assert errors((products, variants), generated, verify_catalog_prices=True)


def test_orders_exclude_unpriced_products_but_inventory_keeps_their_skus(catalog):
    products, variants = deepcopy(catalog)
    excluded = products[0]['product_id']
    products[0]['sale_price'] = None
    rows = generate_business_data(products, variants)
    excluded_skus = {v['sku'] for v in variants if v['product_id'] == excluded}
    ordered = {item['sku'] for order in rows['orders'] for item in order['items']}
    assert not ordered.intersection(excluded_skus)
    assert excluded_skus <= {row['sku'] for row in rows['inventory']}


def test_no_resolved_prices_refuses_order_generation(catalog):
    products, variants = deepcopy(catalog)
    for product in products:
        product['sale_price'] = None
    with pytest.raises(ValueError, match='No SKU with resolved VND price'):
        generate_business_data(products, variants)


def test_cli_writes_no_outputs_if_validation_fails(catalog, tmp_path, monkeypatch):
    import scripts.generate_mock_data as module
    for filename in ('inventory.json', 'customers.json', 'orders.json'):
        write_json(tmp_path / filename, [{'preserve': filename}])
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    monkeypatch.setattr(module, 'DATA', tmp_path)
    monkeypatch.setattr(module, 'load_catalog', lambda: catalog)
    monkeypatch.setattr(module, 'validate_business_data', lambda *a, **kw: ['forced validation failure'])
    monkeypatch.setattr(sys, 'argv', ['generate_mock_data'])
    with pytest.raises(ValueError, match='forced validation failure'):
        module.main()
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


def test_real_generation_is_byte_reproducible(catalog, tmp_path, monkeypatch):
    import scripts.generate_mock_data as module
    monkeypatch.setattr(module, 'DATA', tmp_path)
    monkeypatch.setattr(module, 'load_catalog', lambda: catalog)
    monkeypatch.setattr(sys, 'argv', ['generate_mock_data'])
    module.main()
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in tmp_path.iterdir()}
    module.main()
    assert {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in tmp_path.iterdir()} == before


def test_catalog_report_preserves_business_section_idempotently(catalog, tmp_path, monkeypatch):
    import scripts.validate_data as module
    docs = tmp_path / 'docs'
    docs.mkdir()
    report = docs / 'data_quality_report.md'
    section = '<!-- BUSINESS_DATA_START -->\nGiữ thống kê giả lập.\n<!-- BUSINESS_DATA_END -->'
    report.write_text('Previous report\n\n' + section + '\n', encoding='utf-8')
    monkeypatch.setattr(module, 'ROOT', tmp_path)
    monkeypatch.setattr(module, 'CRAWLER_CACHE', tmp_path / '.cache/crawler')
    module.report(*catalog)
    before = report.read_bytes()
    assert section in report.read_text(encoding='utf-8')
    module.report(*catalog)
    assert report.read_bytes() == before
