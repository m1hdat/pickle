"""Discover products/categories from the verified public sitemap branches."""
import logging
import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup

from scripts.common import BASE, CRAWLER_CACHE, canonical_url, now, write_json
from scripts.http_client import Client, CrawlStopped
from scripts.product_parser import structured_nodes


def sitemap_urls(xml):
    root = ET.fromstring(xml)
    # Only top-level url/loc or sitemap/loc, never image:image/image:loc.
    namespace = root.tag.split('}')[0] + '}' if '}' in root.tag else ''
    return sorted({canonical_url(node.text.strip()) for item in root
                   for node in item if node.tag == namespace + 'loc' and node.text})


def discover(client):
    index, _ = client.get(BASE + '/sitemap.xml')
    branches = sitemap_urls(index)
    result = {}
    for kind in ('products', 'categories'):
        branch = BASE + f'/sitemap-{kind}.xml'
        if branch not in branches:
            raise ValueError(f'Expected sitemap branch not found: {branch}')
        body, timestamp = client.get(branch)
        result[kind] = sitemap_urls(body)
        result[kind + '_collected_at'] = timestamp
    if not result['products']:
        raise ValueError('Empty product sitemap')
    result['discovered_at'] = now()
    result['sitemap_url'] = BASE + '/sitemap.xml'
    write_json(CRAWLER_CACHE / 'product_urls.json', result)
    return result


def inspect_categories(client, discovery):
    """Audit pagination and listing coverage, without following filter links."""
    products = set(discovery['products'])
    output, failures = [], []
    for url in discovery['categories']:
        try:
            body, timestamp = client.get(url)
            soup = BeautifulSoup(body, 'html.parser')
            links = set()
            pagination = set()
            listed = set()
            for node in structured_nodes(soup):
                if node.get('@type') == 'ItemList':
                    for item in node.get('itemListElement', []):
                        candidate = item.get('url')
                        if candidate:
                            listed.add(canonical_url(candidate))
            for anchor in soup.select('a[href]'):
                href = anchor['href']
                try:
                    canonical = canonical_url(href)
                except ValueError:
                    continue
                if canonical in products:
                    links.add(canonical)
                if '?page=' in href or anchor.get('rel') == ['next']:
                    pagination.add(href)
            output.append({'url': url, 'collected_at': timestamp,
                           'heading': soup.h1.get_text(' ', strip=True) if soup.h1 else None,
                           'product_links': sorted(links), 'pagination_links': sorted(pagination),
                           'structured_product_urls': sorted(listed),
                           'listing_urls_missing_from_sitemap': sorted(listed - products)})
        except (PermissionError, CrawlStopped):
            raise
        except Exception as exc:
            failures.append({'url': url, 'error': str(exc)})
    write_json(CRAWLER_CACHE / 'categories.json', {'categories': output, 'failures': failures})
    return output


def main():
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    data = discover(Client())
    print(f'Discovered {len(data["products"])} products, {len(data["categories"])} categories')


if __name__ == '__main__':
    main()
