from copy import deepcopy

import pytest

from scripts.clean_products import clean_record
from scripts.product_parser import parse_product
from scripts.validate_data import validate_dataset
from tests.test_product_parser import STAMP, URL, html_fixture


def dataset():
    product, variants = clean_record(parse_product(html_fixture(), URL, STAMP))
    return [product], variants


def test_valid_dataset():
    assert validate_dataset(*dataset())[0] == []


@pytest.mark.parametrize('field,value', [('sale_price', -1), ('sale_price', '100'), ('sale_price', True),
                                      ('category', 'news'), ('name', '  '), ('name', '123'),
                                      ('collected_at', '2026-12-13T00:00:00'), ('source_url', 'https://evil.example/x')])
def test_invalid_product(field, value):
    products, variants = dataset()
    products[0][field] = value
    assert validate_dataset(products, variants)[0]


def test_duplicates_and_referential_integrity():
    products, variants = dataset()
    products.append(deepcopy(products[0]))
    variants.append(deepcopy(variants[0]))
    variants[0]['product_id'] = 'P' + '0' * 20
    errors, _, counts = validate_dataset(products, variants)
    assert counts['product_ids'] == counts['urls'] == counts['skus'] == 1
    assert any('Orphan' in e for e in errors)


def test_invalid_units_and_price_inconsistency():
    products, variants = dataset()
    products[0]['specifications']['length_mm'] = '40 cm'
    products[0]['original_price'] = 100
    errors, warnings, _ = validate_dataset(products, variants)
    assert any('Invalid normalized unit' in e for e in errors)
    assert any('Sale price exceeds original' in w for w in warnings)
