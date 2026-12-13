"""Run discovery, extraction, cleaning, validation and category audit sequentially."""
import argparse
import logging

from scripts.clean_products import clean
from scripts.common import BASE, CRAWLER_CACHE, write_json
from scripts.crawl_products import crawl
from scripts.discover_products import discover, inspect_categories
from scripts.http_client import Client
from scripts.review_samples import main as review
from scripts.validate_data import main as validate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--refresh', action='store_true', help='Download a fresh snapshot including robots and terms')
    group.add_argument('--offline', action='store_true', help='Require cached pages; never access network')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    client = Client(refresh=args.refresh, offline=args.offline)
    # Preserve terms evidence on every snapshot; human interpretation is documented.
    terms, _ = client.get(BASE + '/terms')
    if 'Thu thập dữ liệu tự động gây quá tải' not in terms:
        raise RuntimeError('Terms changed or cannot be verified; review /terms before continuing')
    discovered = discover(client)
    categories = inspect_categories(client, discovered)
    listed = {url for category in categories for url in category['structured_product_urls']}
    discovered['additional_listing_urls'] = sorted(listed - set(discovered['products']))
    discovered['products'] = sorted(set(discovered['products']) | listed)
    write_json(CRAWLER_CACHE / 'product_urls.json', discovered)
    _, failures = crawl(client, discovered['products'])
    summary = clean()
    validate()
    review()
    if failures or summary['rejected']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
