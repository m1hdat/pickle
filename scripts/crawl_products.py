"""Extract raw records with atomic per-product checkpoints and resume."""
import argparse
import logging

from scripts.common import CRAWLER_CACHE, read_json, stable_id, write_json
from scripts.http_client import Client, CrawlStopped
from scripts.product_parser import parse_product


def crawl(client, urls):
    records, failures = [], []
    for index, url in enumerate(urls, 1):
        checkpoint = CRAWLER_CACHE / 'records' / (stable_id('R', url) + '.json')
        try:
            # Always reparse cached HTML: fixes apply without another download.
            html, timestamp = client.get(url)
            record = parse_product(html, url, timestamp)
            write_json(checkpoint, record)
            records.append(record)
            logging.info('EXTRACT %d/%d %s', index, len(urls), url)
        except (PermissionError, CrawlStopped) as exc:
            failures.append({'url': url, 'error': str(exc), 'aborted': True})
            write_json(CRAWLER_CACHE / 'failures.json', failures)
            write_json(CRAWLER_CACHE / 'products_raw.json', records)
            write_json(CRAWLER_CACHE / 'crawl_summary.json', {'requested': len(urls), 'succeeded': len(records),
                                                   'failed': len(failures), 'aborted': True})
            raise
        except Exception as exc:
            logging.exception('FAILED %s', url)
            failures.append({'url': url, 'error': str(exc)})
        write_json(CRAWLER_CACHE / 'failures.json', failures)
    # Selected run is a snapshot; never mix old checkpoint rows into a new catalog.
    write_json(CRAWLER_CACHE / 'products_raw.json', records)
    write_json(CRAWLER_CACHE / 'crawl_summary.json', {'requested': len(urls), 'succeeded': len(records), 'failed': len(failures)})
    return records, failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', action='append', help='Explicit sample product URL; repeat for sample runs')
    parser.add_argument('--refresh', action='store_true')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    urls = args.url or read_json(CRAWLER_CACHE / 'product_urls.json')['products']
    _, failures = crawl(Client(refresh=args.refresh), list(dict.fromkeys(urls)))
    if failures:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
