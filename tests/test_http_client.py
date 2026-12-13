from urllib.robotparser import RobotFileParser

import pytest

from scripts.http_client import Client, retry_after
from scripts.common import write_json
import hashlib


def test_robots_wildcards_and_same_origin():
    client = Client.__new__(Client)
    rules = ['User-agent: *', 'Allow: /', 'Disallow: /api/', 'Disallow: /*?color=', 'Disallow: /*&size=']
    client.robots = RobotFileParser()
    client.robots.parse(rules)
    client.disallow = ['/api/', '/*?color=', '/*&size=']
    assert client.permitted('https://vinapickleball.vn/test.html')
    for url in ['https://vinapickleball.vn/api/products', 'https://vinapickleball.vn/test.html?color=red',
                'https://vinapickleball.vn/test.html?page=1&size=M', 'https://api.vinapickleball.vn/products']:
        assert not client.permitted(url)
        with pytest.raises(PermissionError):
            client.get(url)


def test_retry_after():
    assert retry_after('30') == 30
    assert retry_after(None) == 0
    assert retry_after('Wed, 01 Jan 2020 00:00:00 GMT') == 0


def test_offline_cache_preserves_collection_time(tmp_path, monkeypatch):
    import scripts.http_client as module
    monkeypatch.setattr(module, 'CRAWLER_CACHE', tmp_path)
    url = 'https://vinapickleball.vn/test.html'
    path = tmp_path / 'cache' / (hashlib.sha256(url.encode()).hexdigest() + '.json')
    write_json(path, {'body': 'cached', 'collected_at': '2026-12-01T00:00:00+00:00'})
    client = Client.__new__(Client)
    client.refresh = False
    client.offline = True
    assert client._fetch(url) == ('cached', '2026-12-01T00:00:00+00:00')
    with pytest.raises(FileNotFoundError):
        client._fetch(url + '/missing')


def test_retry_then_cache_and_redirect_refusal(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import scripts.http_client as module
    monkeypatch.setattr(module, 'CRAWLER_CACHE', tmp_path)
    monkeypatch.setattr(module.time, 'sleep', lambda _: None)
    client = Client.__new__(Client)
    client.refresh = False
    client.offline = False
    client.last_request = 0
    client.delay = 3
    responses = iter([
        SimpleNamespace(status_code=429, headers={'Retry-After': '3'}),
        SimpleNamespace(status_code=200, headers={}, text='product page', raise_for_status=lambda: None),
    ])
    client.session = SimpleNamespace(get=lambda *a, **kw: next(responses))
    assert client._fetch('https://vinapickleball.vn/test.html')[0] == 'product page'
    # Subsequent read must use cache rather than calling exhausted iterator.
    assert client._fetch('https://vinapickleball.vn/test.html')[0] == 'product page'
    client.session = SimpleNamespace(get=lambda *a, **kw: SimpleNamespace(status_code=302, headers={'Location': '/account'}))
    with pytest.raises(RuntimeError, match='Redirect requires review'):
        client._fetch('https://vinapickleball.vn/redirect')


def test_long_retry_after_stops_instead_of_retrying_early(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import scripts.http_client as module
    monkeypatch.setattr(module, 'CRAWLER_CACHE', tmp_path)
    monkeypatch.setattr(module.time, 'sleep', lambda _: None)
    client = Client.__new__(Client)
    client.refresh, client.offline, client.last_request, client.delay = False, False, 0, 3
    client.session = SimpleNamespace(get=lambda *a, **kw: SimpleNamespace(status_code=429, headers={'Retry-After': '120'}))
    with pytest.raises(RuntimeError, match='stop and resume later'):
        client._fetch('https://vinapickleball.vn/test.html')


def test_rate_limit_aborts_entire_product_run(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import scripts.crawl_products as module
    from scripts.http_client import CrawlStopped
    monkeypatch.setattr(module, 'CRAWLER_CACHE', tmp_path)
    calls = []

    def get(url):
        calls.append(url)
        raise CrawlStopped('rate limit')

    with pytest.raises(CrawlStopped):
        module.crawl(SimpleNamespace(get=get), ['first', 'second'])
    assert calls == ['first']
    assert (tmp_path / 'failures.json').exists()
