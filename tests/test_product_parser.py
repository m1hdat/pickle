"""Synthetic HTML only: no copyrighted page fixtures or live network."""
import json

import pytest

from scripts.clean_products import clean_record, measurement, price
from scripts.common import canonical_url, text
from scripts.discover_products import sitemap_urls
from scripts.product_parser import parse_product, parse_variants

URL = 'https://vinapickleball.vn/test-paddle.html'
STAMP = '2026-12-13T00:00:00+00:00'


def html_fixture(matrix=None):
    product = {'@type': 'Product', 'name': 'Vợt kiểm thử', 'sku': 'SOURCE-9', 'url': URL,
               'brand': {'name': 'Test Brand'}, 'image': [],
               'offers': {'price': 799000, 'priceCurrency': 'VND', 'availability': 'https://schema.org/InStock'}}
    embedded = {'id': 9, 'slug': 'test-paddle', 'category': 'paddles', 'price': 799000,
                'specs': {'Độ dày': '16 mm', 'Chiều dài': '40 cm', 'Trọng lượng': '200 - 220 g'},
                'stock_qty': 999, 'ownStock': {'total': 999},
                'variants': {'colors': [{'label': 'Đen'}, {'label': 'Trắng'}],
                             'sizes': [{'label': 'M'}, {'label': 'L'}],
                             'matrix': matrix if matrix is not None else [{'color': 'Đen', 'size': 'M', 'stock': 5},
                                                                         {'color': 'Trắng', 'size': 'L', 'stock': 0}]}}
    stream = 'b:' + json.dumps(['$', 'component', None, {'initialProduct': embedded}], ensure_ascii=False)
    return '<h1>Vợt kiểm thử</h1><script type="application/ld+json">' + json.dumps(product) + '</script><script>self.__next_f.push(' + json.dumps([1, stream]) + ')</script>'


@pytest.mark.parametrize('value,expected', [('799.000đ', 799000), ('1.500.000 ₫', 1500000),
                                         ('1,500,000 VND', 1500000), (0, 0), ('0đ', 0),
                                         (None, None), ('', None), ('$undefined', None)])
def test_price(value, expected):
    assert price(value) == expected


@pytest.mark.parametrize('value', [-1, '-200đ', True, 1.5, float('nan'), 'Liên hệ', '1.5 triệu', '799.00đ'])
def test_invalid_price(value):
    with pytest.raises(ValueError):
        price(value)


@pytest.mark.parametrize('value,unit,expected', [('16mm', 'mm', 16), ('16 mm', 'mm', 16),
                                             ('1,6 cm', 'mm', 16), ('4 inch', 'mm', 101.6),
                                             ('0.22 kg', 'g', 220), ('200 - 220 g', 'g', None),
                                             ('16 g', 'mm', None), (None, 'mm', None), ('0 mm', 'mm', None)])
def test_measurement(value, unit, expected):
    assert measurement(value, unit) == expected


def test_text_and_url_normalization():
    assert text('  Vo\u031b\u0323t &amp;  bóng\n') == 'Vợt & bóng'
    assert canonical_url('/test-paddle.html?utm_source=test#x') == URL
    assert canonical_url('http://vinapickleball.vn/test-paddle.html/') == URL
    with pytest.raises(ValueError):
        canonical_url('https://other.example/test-paddle.html')


def test_sitemap_dedup_and_image_exclusion():
    xml = '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1"><url><loc>' + URL + '</loc><image:image><image:loc>https://other.example/image.jpg</image:loc></image:image></url><url><loc>' + URL + '?utm_source=x</loc></url></urlset>'
    assert sitemap_urls(xml) == [URL]


def test_product_variants_no_cartesian_and_no_stock():
    raw = parse_product(html_fixture(), URL, STAMP)
    assert len(raw['variants']) == 2  # 2 explicit rows, not 4 color-size pairs
    assert 'stock' not in json.dumps(raw)
    product, variants = clean_record(raw)
    assert product['specifications']['thickness_mm'] == 16
    assert product['specifications']['length_mm'] == 400
    assert product['specifications']['weight_g'] is None
    assert product['quality_flags']
    assert variants[0]['source_availability'] is None
    assert variants[0]['price'] is None


def test_axes_without_matrix_do_not_fabricate_variants():
    rows, axes, warnings = parse_variants({'colors': [{'label': 'Đen'}], 'sizes': [{'label': 'M'}]})
    assert rows == [] and warnings and axes['colors'] == ['Đen']


def test_parser_fails_closed_on_missing_product_or_corrupt_script():
    with pytest.raises(ValueError):
        parse_product('<h1>Access challenge</h1>', URL, STAMP)
    with pytest.raises(ValueError):
        parse_product(html_fixture().replace('initialProduct', 'other'), URL, STAMP)


def test_stable_identifiers_survive_reordering_and_price_changes():
    raw = parse_product(html_fixture(), URL, STAMP)
    original, variants = clean_record(raw)
    raw['variants'].reverse()
    raw['price'] = 800000
    raw['source_url'] += '?tracking=x'
    raw['product_name'] = 'Vợt đổi tên'
    product2, variants2 = clean_record(raw)
    assert original['product_id'] == product2['product_id']
    assert {v['sku'] for v in variants} == {v['sku'] for v in variants2}
    assert len({v['sku'] for v in variants}) == 2


def test_placeholder_color_retains_original_label():
    raw = parse_product(html_fixture([{'color': 'Vợt kiểm thử', 'size': 'freesize'}]), URL, STAMP)
    _, variants = clean_record(raw)
    assert variants[0]['color'] is None
    assert variants[0]['source_options']['color'] == 'Vợt kiểm thử'


def test_unlabelled_units_are_not_guessed():
    raw = parse_product(html_fixture(), URL, STAMP)
    raw['specs'] = {'Chiều dài': '40', 'thickness_mm': 16}
    product, _ = clean_record(raw)
    assert product['specifications']['length_mm'] is None
    assert product['specifications']['thickness_mm'] == 16


def test_verified_promotion_original_and_discounted_price():
    html = html_fixture()
    # JSON-LD current price remains 799000, embedded list price becomes 900000.
    soup_marker = '<script>self.__next_f.push('
    before, after = html.split(soup_marker, 1)
    payload = json.loads(after.removesuffix(')</script>'))
    payload[1] = payload[1].replace('"price": 799000', '"price": 900000')
    payload[1] = payload[1].replace('"initialProduct":', '"initialPromo": {"price": 900000, "sale_price": 799000}, "initialProduct":')
    html = before + soup_marker + json.dumps(payload) + ')</script>'
    raw = parse_product(html, URL, STAMP)
    assert raw['original_price'] == 900000
    assert raw['price'] == 799000
    assert raw['parser_warnings'] == []


def test_explicit_dimension_labels_not_ambiguous_dimension_order():
    raw = parse_product(html_fixture(), URL, STAMP)
    raw['specs'] = {'Kích thước': 'Dài 425mm, rộng 185mm'}
    product, _ = clean_record(raw)
    assert product['specifications']['length_mm'] == 425
    assert product['specifications']['width_mm'] == 185
    raw['specs'] = {'Kích thước': '190 x 420mm'}
    product, _ = clean_record(raw)
    assert product['specifications']['length_mm'] is None


def test_ball_package_and_category_derived_environment():
    raw = parse_product(html_fixture(), URL, STAMP)
    raw['source_category'] = 'balls-outdoor'
    raw['product_name'] = 'Bóng kiểm thử'
    raw['specs'] = {'Quy cách': 'Hộp 3 quả', 'Số lỗ': '48 lỗ'}
    product, _ = clean_record(raw)
    assert product['specifications']['package_quantity'] == 3
    assert product['specifications']['hole_count'] == 48
    assert product['specifications']['indoor_or_outdoor'] == 'outdoor'
