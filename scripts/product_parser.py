"""Extract factual product data from server HTML, never execute JavaScript."""
import json
import re

from bs4 import BeautifulSoup

from scripts.common import canonical_url


def structured_nodes(soup):
    def flatten(value):
        if isinstance(value, list):
            for child in value:
                yield from flatten(child)
        elif isinstance(value, dict):
            yield value
            yield from flatten(value.get('@graph', []))

    for script in soup.find_all('script', type='application/ld+json'):
        yield from flatten(json.loads(script.string or script.get_text()))


def embedded_field(soup, field):
    chunks = []
    decoder = json.JSONDecoder()
    for script in soup.find_all('script'):
        content = script.string or ''
        match = re.search(r'self\.__next_f\.push\((\[.*\])\)\s*;?$', content, re.S)
        if match:
            payload = json.loads(match.group(1))
            if len(payload) > 1 and payload[0] == 1 and isinstance(payload[1], str):
                chunks.append(payload[1])
    stream = ''.join(chunks)
    match = re.search('"' + re.escape(field) + r'"\s*:\s*', stream)
    if not match:
        return None
    value, _ = decoder.raw_decode(stream[match.end():])
    if value is not None and not isinstance(value, dict):
        raise ValueError(f'{field} is not an object')
    return value


def embedded_product(soup):
    return embedded_field(soup, 'initialProduct')


def parse_variants(value):
    if not isinstance(value, dict):
        return [], {}, ['Variant payload missing or not an object']
    axes = {}
    for key in ('colors', 'sizes'):
        axes[key] = [item.get('label') for item in value.get(key, []) if isinstance(item, dict)]
    rows = value.get('matrix')
    if not isinstance(rows, list):
        return [], axes, ['No explicit variant matrix; combinations not generated']
    variants = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('Malformed variant matrix row')
        variants.append({
            'source_variant_id': row.get('id'), 'variant_name': row.get('name'),
            'color': row.get('color'), 'size': row.get('size'),
            'thickness_mm': row.get('thickness_mm'), 'variant_price': row.get('price'),
            # Source quantities are deliberately not collected or interpreted as inventory.
            'availability_status': row.get('availability'),
        })
    return variants, axes, []


def parse_product(html, source_url, collected_at):
    soup = BeautifulSoup(html, 'html.parser')
    nodes = list(structured_nodes(soup))
    products = [node for node in nodes if node.get('@type') == 'Product']
    if len(products) != 1:
        raise ValueError(f'Expected one Product JSON-LD, got {len(products)}')
    ld = products[0]
    embedded = embedded_product(soup)
    if not embedded:
        raise ValueError('Missing verified initialProduct payload; review source layout')
    url = canonical_url(source_url)
    if canonical_url(ld.get('url', url)) != url:
        raise ValueError('Product URL mismatch')
    if canonical_url('/' + str(embedded['slug']) + '.html') != url:
        raise ValueError('Embedded product slug mismatch')
    offers = ld.get('offers', {})
    if isinstance(offers, list):
        if len(offers) != 1:
            raise ValueError('Multiple offers require review')
        offers = offers[0]
    brand = ld.get('brand')
    brand = brand.get('name') if isinstance(brand, dict) else brand
    images = ld.get('image', [])
    if isinstance(images, str):
        images = [images]
    # Never retain stock_qty, ownStock, stock counts, reviews or customer data.
    record = {
        'source_product_id': str(embedded['id']), 'source_sku': ld.get('sku'),
        'product_name': ld.get('name'), 'brand': brand,
        'source_category': embedded.get('category'), 'source_url': url,
        'currency': offers.get('priceCurrency'), 'price': offers.get('price'),
        'embedded_price': embedded.get('price'),
        'original_price': None, 'price_rule': 'JSON-LD Offer.price; no verified original price',
        'availability_status': offers.get('availability'), 'image_urls': images,
        'specs': embedded.get('specs') or {}, 'collected_at': collected_at,
        'variants': [], 'variant_axes': {}, 'parser_warnings': [],
    }
    # Table facts only. Longer source prose remains solely in the ignored HTML cache.
    for row in soup.select('table tr'):
        cells = row.find_all(['td', 'th'])
        if len(cells) == 2:
            record['specs'].setdefault(cells[0].get_text(' ', strip=True), cells[1].get_text(' ', strip=True))
    promo = embedded_field(soup, 'initialPromo')
    verified_promo = (promo and isinstance(promo.get('price'), (int, float))
                      and promo.get('price') == embedded.get('price')
                      and promo.get('sale_price') == offers.get('price')
                      and promo['price'] >= promo['sale_price'])
    if verified_promo:
        record['original_price'] = promo['price']
        record['price_rule'] = 'initialPromo.price=initialProduct.price; initialPromo.sale_price=JSON-LD Offer.price'
    elif embedded.get('price') != offers.get('price'):
        record['parser_warnings'].append('JSON-LD and embedded prices differ')
    record['variants'], record['variant_axes'], warnings = parse_variants(embedded.get('variants'))
    record['parser_warnings'].extend(warnings)
    return record
