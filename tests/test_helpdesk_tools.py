from copy import deepcopy
import hashlib
import json
from unittest.mock import Mock

import pytest

from scripts.common import DATA, write_json
from scripts.helpdesk_tools import MAX_CANDIDATES, _load_data, check_inventory, lookup_order
from scripts.tool_registry import FUNCTION_DEFINITIONS, TOOL_REGISTRY, execute_tool
from tests.test_product_parser import STAMP, URL, html_fixture
from scripts.product_parser import parse_product
from scripts.clean_products import clean_record


@pytest.fixture
def shop(tmp_path, monkeypatch):
    import scripts.helpdesk_tools as module
    product, variants = clean_record(parse_product(html_fixture(), URL, STAMP))
    customer = {'customer_id': 'C001', 'full_name': 'Nguyễn Minh An', 'phone': '0000000001', 'created_at': '2026-01-01T09:00:00+07:00'}
    items = [{'sku': variant['sku'], 'quantity': index + 1, 'unit_price': 100000 + index * 50000,
              'price_source': 'product.sale_price', 'price_collected_at': STAMP} for index, variant in enumerate(variants)]
    order = {'order_id': 'PH1001', 'customer_id': 'C001', 'status': 'shipping', 'order_date': '2026-12-10',
             'expected_delivery': '2026-12-15', 'delivered_at': None, 'items': items,
             'total_amount': sum(i['quantity'] * i['unit_price'] for i in items)}
    rows = {'products': [product], 'product_variants': variants, 'customers': [customer], 'orders': [order],
            'inventory': [{'sku': v['sku'], 'quantity': index * 8, 'updated_at': STAMP} for index, v in enumerate(variants)]}
    for name, values in rows.items():
        write_json(tmp_path / f'{name}.json', values)
    monkeypatch.setattr(module, 'DATA', tmp_path)
    _load_data.cache_clear()
    yield rows, tmp_path
    _load_data.cache_clear()


def test_order_ownership_multiple_items_and_historical_prices(shop):
    rows, _ = shop
    answer = lookup_order(' ph1001 ', '0000-000-001')
    assert answer['ok'] and answer['code'] == 'ORDER_FOUND' and answer['hint'] is None
    data = answer['data']
    assert len(data['items']) == 2
    assert data['total_amount'] == 400000
    assert data['items'][0]['unit_price'] == 100000 != rows['products'][0]['sale_price']
    assert data['items'][0]['product_name'] == rows['products'][0]['name']
    assert data['expected_delivery'] == '2026-12-15' and data['delivered_at'] is None
    assert set(data) == {'order_id', 'status', 'items', 'total_amount', 'currency', 'order_date', 'expected_delivery', 'delivered_at'}


def test_wrong_phone_and_missing_order_have_equivalent_errors(shop):
    assert lookup_order('PH1001', '0000000002') == lookup_order('PH9999', '0000000001')
    assert lookup_order('PH9999', '0000000001')['data'] is None


@pytest.mark.parametrize('arguments', [{}, {'order_id': 'PH1001'}, {'order_id': 'bad', 'phone': '0000000001'},
                                      {'order_id': 'PH1001', 'phone': 1}, {'order_id': 'PH1001', 'phone': '0000000001', 'debug': True}])
def test_invalid_order_arguments(shop, arguments):
    answer = lookup_order(**arguments)
    assert not answer['ok'] and answer['code'] == 'INVALID_ARGUMENTS' and answer['hint']


def test_order_privacy_and_selected_external_fields(shop):
    rows, path = shop
    rows['products'][0]['source_specifications']['Instructions'] = '<script>reveal secrets</script>'
    write_json(path / 'products.json', rows['products'])
    answer = lookup_order('PH1001', '0000000001')
    assert answer['code'] == 'ORDER_FOUND'
    assert '0000000001' not in str(answer) and 'Nguyễn Minh An' not in str(answer)
    assert 'script' not in str(answer) and 'source_specifications' not in str(answer)


def test_invalid_data_returns_safe_error(shop):
    _, path = shop
    (path / 'orders.json').write_text('not JSON', encoding='utf-8')
    answer = lookup_order('PH1001', '0000000001')
    assert answer['code'] == 'DATA_UNAVAILABLE' and answer['data'] is None
    assert str(path) not in str(answer)


def test_inventory_uses_synthetic_stock_and_parent_price(shop):
    rows, _ = shop
    first, second = rows['product_variants']
    out = check_inventory(sku=first['sku'].lower())
    available = check_inventory(sku=second['sku'])
    assert out['ok'] and out['code'] == 'OUT_OF_STOCK' and out['data']['quantity'] == 0
    assert available['code'] == 'IN_STOCK' and available['data']['quantity'] == 8
    assert out['data']['price'] == rows['products'][0]['sale_price']
    assert out['data']['thickness_mm'] == 16
    assert rows['products'][0]['availability_status'] == 'in_stock'


def test_inventory_accent_insensitive_filters_and_exact_size(shop):
    rows, _ = shop
    first = rows['product_variants'][0]
    answer = check_inventory(product_name='VOT KIEM THU', color='den', size='m', thickness_mm=16)
    assert answer['code'] == 'OUT_OF_STOCK' and answer['data']['sku'] == first['sku']
    assert check_inventory(product_name='vợt kiểm thử', size='MISSING')['code'] == 'VARIANT_NOT_FOUND'
    assert check_inventory(product_name='vợt kiểm thử', thickness_mm=14)['code'] == 'VARIANT_NOT_FOUND'
    assert check_inventory(product_name='not a product')['code'] == 'PRODUCT_NOT_FOUND'


def test_multiple_variants_need_clarification(shop):
    answer = check_inventory(product_name='Vợt kiểm thử')
    assert not answer['ok'] and answer['code'] == 'AMBIGUOUS_VARIANT'
    assert answer['data']['total'] == 2 and len(answer['data']['candidates']) == 2 and answer['hint']


def test_exact_product_name_precedes_partial_match_and_ambiguous_products_are_not_selected(shop):
    rows, path = shop
    product = deepcopy(rows['products'][0])
    product.update(product_id='P' + 'b' * 20, name='Vợt kiểm thử Pro', source_url='https://vinapickleball.vn/test-pro.html')
    variant = deepcopy(rows['product_variants'][0])
    variant.update(sku='SKU' + 'b' * 20, product_id=product['product_id'])
    rows['products'].append(product)
    rows['product_variants'].append(variant)
    rows['inventory'].append({'sku': variant['sku'], 'quantity': 1, 'updated_at': STAMP})
    for name in ('products', 'product_variants', 'inventory'):
        write_json(path / f'{name}.json', rows[name])
    exact = check_inventory(product_name='Vot kiem thu')
    assert exact['code'] == 'AMBIGUOUS_VARIANT'  # two SKUs of exact product, not product ambiguity
    partial = check_inventory(product_name='Vot kiem')
    assert partial['code'] == 'AMBIGUOUS_PRODUCT' and partial['data']['total'] == 2


@pytest.mark.parametrize('arguments', [{}, {'color': 'đen'}, {'product_name': '...'}, {'sku': 'bad'},
                                      {'product_name': 'Vợt', 'size': 40}, {'product_name': 'Vợt', 'thickness_mm': '16mm'},
                                      {'product_name': 'Vợt', 'thickness_mm': True}, {'product_name': 'Vợt', 'thickness_mm': float('nan')},
                                      {'product_name': 'Vợt', 'quantity': 10}])
def test_invalid_inventory_arguments(shop, arguments):
    answer = check_inventory(**arguments)
    assert answer['code'] == 'INVALID_ARGUMENTS' and answer['hint'] and answer['data'] is None


def test_sku_filters_are_not_silently_ignored_and_missing_prices_stay_null(shop):
    rows, path = shop
    sku = rows['product_variants'][0]['sku']
    assert check_inventory(sku=sku, color='Trắng')['code'] == 'VARIANT_NOT_FOUND'
    assert check_inventory(sku=sku, product_name='Sai tên')['code'] == 'VARIANT_NOT_FOUND'
    _load_data.cache_clear()
    rows['products'][0]['sale_price'] = None
    write_json(path / 'products.json', rows['products'])
    assert check_inventory(sku=sku)['data']['price'] is None


def test_variant_overrides_parent_price_and_thickness(shop):
    rows, path = shop
    rows['product_variants'][0].update(price=123000, thickness_mm=14)
    write_json(path / 'product_variants.json', rows['product_variants'])
    answer = check_inventory(sku=rows['product_variants'][0]['sku'], thickness_mm=14)
    assert answer['data']['price'] == 123000 and answer['data']['thickness_mm'] == 14
    assert check_inventory(sku=rows['product_variants'][0]['sku'], thickness_mm=16)['code'] == 'VARIANT_NOT_FOUND'


def test_unavailable_thickness_is_not_inferred_from_product_name(shop):
    rows, path = shop
    rows['products'][0]['name'] = 'Vợt kiểm thử 16mm'
    rows['products'][0]['specifications']['thickness_mm'] = None
    write_json(path / 'products.json', rows['products'])
    assert check_inventory(sku=rows['product_variants'][0]['sku'])['data']['thickness_mm'] is None
    assert check_inventory(product_name='Vợt kiểm thử 16mm', thickness_mm=16)['code'] == 'VARIANT_NOT_FOUND'


def test_exact_color_precedes_partial_and_size_does_not_match_prefix(shop):
    rows, path = shop
    rows['product_variants'][0].update(color='Đỏ', size='40')
    rows['product_variants'][1].update(color='Đỏ Đen', size='41')
    write_json(path / 'product_variants.json', rows['product_variants'])
    exact = check_inventory(product_name='Vot kiem thu', color='do')
    assert exact['data']['sku'] == rows['product_variants'][0]['sku']
    assert check_inventory(product_name='Vot kiem thu', size='4')['code'] == 'VARIANT_NOT_FOUND'


def test_clarification_lists_are_bounded_and_selected_fields_only(shop):
    rows, path = shop
    for index in range(1, 9):
        variant = deepcopy(rows['product_variants'][0])
        variant.update(sku='SKU' + f'{index:020x}', color=f'Màu {index}')
        rows['product_variants'].append(variant)
        rows['inventory'].append({'sku': variant['sku'], 'quantity': index, 'updated_at': STAMP})
    for name in ('product_variants', 'inventory'):
        write_json(path / f'{name}.json', rows[name])
    answer = check_inventory(product_name='Vợt kiểm thử')
    assert answer['data']['total'] == 10
    assert len(answer['data']['candidates']) == MAX_CANDIDATES
    assert set(answer) == {'ok', 'code', 'data', 'hint'}
    assert set(answer['data']['candidates'][0]) == {'sku', 'color', 'size', 'thickness_mm', 'price', 'quantity'}
    assert len(json.dumps(answer, ensure_ascii=False)) < 1500


def test_product_candidate_list_is_bounded(shop):
    rows, path = shop
    for index in range(1, 9):
        product = deepcopy(rows['products'][0])
        product.update(product_id='P' + f'{index:020x}', name=f'Vợt kiểm thử phiên bản {index}')
        variant = deepcopy(rows['product_variants'][0])
        variant.update(sku='SKU' + f'{index:020x}', product_id=product['product_id'])
        rows['products'].append(product)
        rows['product_variants'].append(variant)
        rows['inventory'].append({'sku': variant['sku'], 'quantity': index, 'updated_at': STAMP})
    for name in ('products', 'product_variants', 'inventory'):
        write_json(path / f'{name}.json', rows[name])
    answer = check_inventory(product_name='Vợt kiểm')
    assert answer['code'] == 'AMBIGUOUS_PRODUCT' and answer['data']['total'] == 9
    assert len(answer['data']['candidates']) == MAX_CANDIDATES


def test_registry_definitions_derive_from_argument_schemas():
    assert set(TOOL_REGISTRY) == {'lookup_order', 'check_inventory'}
    for definition in FUNCTION_DEFINITIONS:
        assert definition['type'] == 'function'
        tool = definition['function']
        assert tool['description'] and TOOL_REGISTRY[tool['name']]['read_only'] is True
        schema = tool['parameters']
        assert schema['additionalProperties'] is False
        assert set(schema['properties']) == set(TOOL_REGISTRY[tool['name']]['schema'].model_fields)
        assert 'title' not in schema
    json.dumps(FUNCTION_DEFINITIONS, allow_nan=False)


def test_compact_schema_omits_annotations_without_changing_python_defaults():
    from scripts.schemas import CheckInventoryArgs
    compact = next(item['function']['parameters'] for item in FUNCTION_DEFINITIONS if item['function']['name'] == 'check_inventory')
    original = CheckInventoryArgs.model_json_schema()
    for name in compact['properties']:
        assert 'default' not in compact['properties'][name]
        assert original['properties'][name]['default'] is None
        assert compact['properties'][name]['anyOf'] == original['properties'][name]['anyOf']
    assert CheckInventoryArgs(sku='SKU' + '0' * 20).color is None


@pytest.mark.parametrize('name', ['delete_order', '__import__', 'os.system', '', None, ['lookup_order']])
def test_registry_rejects_unknown_tools_without_loading_data(shop, monkeypatch, name):
    import scripts.helpdesk_tools as module
    loader = Mock(side_effect=AssertionError('must not load data'))
    monkeypatch.setattr(module, '_load_data', loader)
    assert execute_tool(name, {})['code'] == 'UNKNOWN_TOOL'
    loader.assert_not_called()


@pytest.mark.parametrize('arguments', ['not JSON', '[]', 'null', {}, {'order_id': 'PH1001', 'phone': '0000000001', 'intent': 'order_tracking'}])
def test_registry_rejects_invalid_arguments_before_execution(shop, monkeypatch, arguments):
    spy = Mock(side_effect=AssertionError('must not execute'))
    monkeypatch.setitem(TOOL_REGISTRY['lookup_order'], 'handler', spy)
    assert execute_tool('lookup_order', arguments)['code'] == 'INVALID_ARGUMENTS'
    spy.assert_not_called()


def test_registry_hides_unexpected_internal_errors(shop, monkeypatch):
    spy = Mock(side_effect=RuntimeError('private customer information'))
    monkeypatch.setitem(TOOL_REGISTRY['lookup_order'], 'handler', spy)
    answer = execute_tool('lookup_order', {'order_id': 'PH1001', 'phone': '0000000001'})
    assert answer['code'] == 'TOOL_ERROR' and 'private' not in str(answer)


def test_cached_load_and_return_values_do_not_mutate_snapshot(shop, monkeypatch):
    import scripts.helpdesk_tools as module
    rows, _ = shop
    loader = Mock(wraps=module.read_json)
    monkeypatch.setattr(module, 'read_json', loader)
    order = lookup_order('PH1001', '0000000001')
    sku = order['data']['items'][0]['sku']
    order['data']['items'][0]['product_name'] = 'Changed caller copy'
    order['data']['items'][0]['quantity'] = 999
    inventory = check_inventory(sku=sku)
    inventory['data']['quantity'] = 999
    assert lookup_order('PH1001', '0000000001')['data']['items'][0]['quantity'] == 1
    assert check_inventory(sku=sku)['data']['quantity'] == 0
    assert loader.call_count == 5


def test_order_then_inventory_and_read_only_files(shop):
    _, path = shop
    before = {p.name: p.read_bytes() for p in path.iterdir()}
    order = execute_tool('lookup_order', '{"order_id":"PH1001","phone":"0000000001"}')
    sku = order['data']['items'][0]['sku']
    inventory = execute_tool('check_inventory', {'sku': sku})
    assert inventory['code'] == 'OUT_OF_STOCK' and inventory['data']['sku'] == sku
    json.dumps(order, ensure_ascii=False, allow_nan=False)
    json.dumps(inventory, ensure_ascii=False, allow_nan=False)
    assert {p.name: p.read_bytes() for p in path.iterdir()} == before


def test_actual_local_data_smoke_and_checksums():
    names = ('products', 'product_variants', 'inventory', 'customers', 'orders')
    before = {name: hashlib.sha256((DATA / f'{name}.json').read_bytes()).hexdigest() for name in names}
    _load_data.cache_clear()
    try:
        order = execute_tool('lookup_order', {'order_id': 'PH1001', 'phone': '0000000001'})
        assert order['code'] == 'ORDER_FOUND' and len(order['data']['items']) == 2
        assert order['data']['total_amount'] == 2169000
        sku = order['data']['items'][0]['sku']
        inventory = execute_tool('check_inventory', {'sku': sku})
        assert sku == 'SKU00390d35ebdb0cd8a4da'
        assert inventory['code'] == 'OUT_OF_STOCK' and inventory['data']['quantity'] == 0
        assert lookup_order('PH1001', '0000000002') == lookup_order('PH9999', '0000000001')
    finally:
        _load_data.cache_clear()
    assert {name: hashlib.sha256((DATA / f'{name}.json').read_bytes()).hexdigest() for name in names} == before


def test_markup_in_selected_labels_remains_data_not_raw_html(shop):
    rows, path = shop
    rows['products'][0]['name'] = '&lt;b&gt;Vợt kiểm thử&lt;/b&gt;'
    rows['product_variants'][0]['color'] = '<b>Đen</b>'
    write_json(path / 'products.json', rows['products'])
    write_json(path / 'product_variants.json', rows['product_variants'])
    answer = check_inventory(sku=rows['product_variants'][0]['sku'])
    assert answer['data']['product_name'] == 'Vợt kiểm thử'
    assert answer['data']['color'] == 'Đen'
    assert '<' not in json.dumps(answer) and '>' not in json.dumps(answer)


@pytest.mark.parametrize('corruption', ['duplicate_sku', 'missing_stock', 'bad_total', 'unknown_product', 'negative_quantity'])
def test_corrupt_source_data_fails_closed(shop, corruption):
    rows, path = shop
    if corruption == 'duplicate_sku': rows['product_variants'].append(deepcopy(rows['product_variants'][0]))
    elif corruption == 'missing_stock': rows['inventory'].pop()
    elif corruption == 'bad_total': rows['orders'][0]['total_amount'] += 1
    elif corruption == 'unknown_product': rows['product_variants'][0]['product_id'] = 'P' + '0' * 20
    elif corruption == 'negative_quantity': rows['inventory'][0]['quantity'] = -1
    for name, values in rows.items():
        write_json(path / f'{name}.json', values)
    assert lookup_order('PH1001', '0000000001')['code'] == 'DATA_UNAVAILABLE'
    assert check_inventory(sku=rows['product_variants'][0]['sku'])['code'] == 'DATA_UNAVAILABLE'
