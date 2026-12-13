from urllib.robotparser import RobotFileParser

import pytest

from scripts.http_client import Client, retry_after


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
