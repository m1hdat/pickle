"""Small shared primitives; paths are independent of the working directory."""
import hashlib
import html
import json
import os
import re
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://vinapickleball.vn'
CRAWLER_CACHE = ROOT / '.cache/crawler'
DATA = ROOT / 'data'


def now():
    return datetime.now(timezone.utc).isoformat()


def text(value):
    if value is None or str(value).startswith('$'):
        return None
    cleaned = re.sub(r'\s+', ' ', unicodedata.normalize('NFC', html.unescape(str(value)))).strip()
    return cleaned or None


def canonical_url(url):
    parts = urlsplit(urljoin(BASE + '/', url))
    if parts.hostname != 'vinapickleball.vn' or parts.scheme not in {'http', 'https'} or parts.port not in (None, 80, 443):
        raise ValueError(f'Out-of-scope URL: {url}')
    if parts.username or parts.password:
        raise ValueError('URL credentials are forbidden')
    return urlunsplit(('https', 'vinapickleball.vn', parts.path.rstrip('/') or '/', '', ''))


def stable_id(prefix, value):
    return prefix + hashlib.sha256(unicodedata.normalize('NFC', value).encode('utf-8')).hexdigest()[:20]


def read_json(path, default=None):
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else default


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    # Windows readers/indexers can briefly deny replacement; keep atomic writes.
    for attempt in range(6):
        try:
            os.replace(temporary, path)
            break
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(0.05 * 2 ** attempt)
