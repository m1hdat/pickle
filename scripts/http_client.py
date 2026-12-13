"""Sequential, cached, same-origin requests with robots enforcement."""
import fnmatch
import hashlib
import logging
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import requests

from scripts.common import BASE, CRAWLER_CACHE, now, read_json, write_json

USER_AGENT = 'PickleHubAcademicCollector/0.1 (educational product facts; sequential cached requests)'
LOG = logging.getLogger(__name__)


class CrawlStopped(RuntimeError):
    """A site-wide signal: do not move on to another URL."""


def retry_after(value):
    if not value:
        return 0
    try:
        return max(0, float(value))
    except ValueError:
        return max(0, (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds())


class Client:
    def __init__(self, delay=3.0, refresh=False, offline=False):
        if delay < 3:
            raise ValueError('Minimum network delay is 3 seconds')
        if refresh and offline:
            raise ValueError('refresh and offline are mutually exclusive')
        self.delay, self.refresh, self.offline, self.last_request = delay, refresh, offline, 0.0
        self.session = requests.Session()
        self.session.headers['User-Agent'] = USER_AGENT
        robots, _ = self._fetch(BASE + '/robots.txt')
        self.robots = RobotFileParser()
        self.robots.parse(robots.splitlines())
        # urllib.robotparser does not support Google's wildcard syntax.
        self.disallow = []
        active = False
        for line in robots.splitlines():
            key, _, value = line.partition(':')
            if key.lower().strip() == 'user-agent':
                active = value.strip() == '*'
            elif active and key.lower().strip() == 'disallow' and value.strip():
                self.disallow.append(value.strip())
        self.delay = max(self.delay, self.robots.crawl_delay(USER_AGENT) or 0)

    def permitted(self, url):
        parts = urlsplit(url)
        if parts.scheme != 'https' or parts.netloc != 'vinapickleball.vn':
            return False
        path = parts.path + ('?' + parts.query if parts.query else '')
        blocked = any(fnmatch.fnmatchcase(path, rule + '*') for rule in self.disallow)
        return not blocked and self.robots.can_fetch(USER_AGENT, url)

    def get(self, url):
        if not self.permitted(url):
            raise PermissionError(f'Robots or origin policy blocks {url}')
        return self._fetch(url)

    def _fetch(self, url):
        path = CRAWLER_CACHE / 'cache' / (hashlib.sha256(url.encode()).hexdigest() + '.json')
        cached = read_json(path)
        if cached and not self.refresh:
            LOG.info('CACHE %s', url)
            return cached['body'], cached['collected_at']
        if self.offline:
            raise FileNotFoundError(f'Offline cache miss: {url}')
        for attempt in range(3):
            time.sleep(max(0, self.delay - (time.monotonic() - self.last_request)))
            self.last_request = time.monotonic()
            LOG.info('GET %s attempt=%d', url, attempt + 1)
            try:
                response = self.session.get(url, timeout=(10, 35), allow_redirects=False)
            except (requests.Timeout, requests.ConnectionError):
                if attempt == 2:
                    raise
                time.sleep(2 ** (attempt + 1))
                continue
            if response.status_code in (401, 403):
                raise PermissionError(f'Access denied {response.status_code}: {url}')
            if response.status_code in (429, 500, 502, 503, 504):
                if attempt == 2:
                    if response.status_code == 429:
                        raise CrawlStopped(f'Rate limit persists; stop and resume later: {url}')
                    response.raise_for_status()
                wait = max(2 ** (attempt + 1), retry_after(response.headers.get('Retry-After')))
                if wait > 60:
                    raise CrawlStopped(f'Retry-After {wait:.0f}s; stop and resume later: {url}')
                time.sleep(wait)
                continue
            # Never follow an unchecked redirect into a prohibited URL.
            if 300 <= response.status_code < 400:
                raise RuntimeError(f'Redirect requires review: {url} -> {response.headers.get("Location")}')
            response.raise_for_status()
            response.encoding = 'utf-8'
            title = response.text[:3000].lower()
            if '<title>just a moment' in title or '<title>access denied' in title:
                raise PermissionError(f'Access challenge detected: {url}')
            timestamp = now()
            write_json(path, {'url': url, 'collected_at': timestamp, 'body': response.text})
            return response.text, timestamp
        raise RuntimeError(f'Request failed: {url}')
