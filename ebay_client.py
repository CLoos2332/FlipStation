"""Small, read-only eBay Browse API client for FlipStation.

Only active listings are available through this public Buy API endpoint. Sold-history
access is intentionally not represented as an API feature; eBay Product Research /
Terapeak access is account- and program-dependent.
"""
from __future__ import annotations
import base64
import ctypes
import json
import os
import urllib.parse
import urllib.request
import urllib.error
from urllib.parse import urlparse
from ctypes import wintypes
from pathlib import Path

TOKEN_URL = 'https://api.ebay.com/identity/v1/oauth2/token'
SEARCH_URL = 'https://api.ebay.com/buy/browse/v1/item_summary/search'
SCOPE = 'https://api.ebay.com/oauth/api_scope'

class EbayAPIError(RuntimeError):
    pass

class DATA_BLOB(ctypes.Structure):
    _fields_ = [('cbData', wintypes.DWORD), ('pbData', ctypes.POINTER(ctypes.c_byte))]

def _blob(data: bytes):
    buf = ctypes.create_string_buffer(data)
    return DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_byte))), buf

def protect_windows_secret(value: str) -> bytes:
    """Encrypt a string with Windows DPAPI for the current Windows user."""
    if os.name != 'nt':
        raise OSError('Credential encryption is supported only on Windows.')
    raw, keepalive = _blob(value.encode('utf-8'))
    out = DATA_BLOB()
    crypt = ctypes.windll.crypt32
    crypt.CryptProtectData.argtypes = [ctypes.POINTER(DATA_BLOB), wintypes.LPCWSTR, ctypes.POINTER(DATA_BLOB), wintypes.LPVOID, wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(DATA_BLOB)]
    crypt.CryptProtectData.restype = wintypes.BOOL
    ctypes.windll.kernel32.LocalFree.argtypes = [wintypes.LPVOID]
    if not crypt.CryptProtectData(ctypes.byref(raw), 'FlipStation eBay credential', None, None, None, 0, ctypes.byref(out)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)

def unprotect_windows_secret(value: bytes) -> str:
    if os.name != 'nt':
        raise OSError('Credential decryption is supported only on Windows.')
    raw, keepalive = _blob(value)
    out = DATA_BLOB()
    crypt = ctypes.windll.crypt32
    crypt.CryptUnprotectData.argtypes = [ctypes.POINTER(DATA_BLOB), ctypes.POINTER(wintypes.LPWSTR), ctypes.POINTER(DATA_BLOB), wintypes.LPVOID, wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(DATA_BLOB)]
    crypt.CryptUnprotectData.restype = wintypes.BOOL
    ctypes.windll.kernel32.LocalFree.argtypes = [wintypes.LPVOID]
    if not crypt.CryptUnprotectData(ctypes.byref(raw), None, None, None, None, 0, ctypes.byref(out)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(out.pbData, out.cbData).decode('utf-8')
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)

def save_credentials(path: str | Path, client_id: str, client_secret: str):
    payload = json.dumps({'client_id': client_id.strip(), 'client_secret': client_secret.strip()}).encode('utf-8')
    encrypted = protect_windows_secret(payload.decode('utf-8'))
    Path(path).write_bytes(encrypted)

def load_credentials(path: str | Path):
    data = unprotect_windows_secret(Path(path).read_bytes())
    obj = json.loads(data)
    if not obj.get('client_id') or not obj.get('client_secret'):
        raise EbayAPIError('Saved eBay credentials are incomplete.')
    return obj['client_id'], obj['client_secret']

def _request(url: str, data=None, headers=None, timeout=20):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method='POST' if data is not None else 'GET')
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return json.loads(response.read(2_000_000).decode('utf-8'))
    except urllib.error.HTTPError as exc:
        body = exc.read(1200).decode('utf-8', 'replace')
        raise EbayAPIError(f'eBay API returned HTTP {exc.code}: {body}') from exc
    except urllib.error.URLError as exc:
        raise EbayAPIError(f'Could not reach eBay: {exc.reason}') from exc

def get_app_token(client_id: str, client_secret: str) -> str:
    basic = base64.b64encode(f'{client_id}:{client_secret}'.encode()).decode()
    body = urllib.parse.urlencode({'grant_type': 'client_credentials', 'scope': SCOPE}).encode()
    result = _request(TOKEN_URL, body, {'Authorization': f'Basic {basic}', 'Content-Type': 'application/x-www-form-urlencoded'})
    token = result.get('access_token')
    if not token:
        raise EbayAPIError('eBay did not return an application access token.')
    return token

def normalize_active_listing(item: dict) -> dict | None:
    """Normalize one Browse API result; reject unusable or unsafe records."""
    if not isinstance(item, dict):
        return None
    price_obj = item.get('price') or {}
    try:
        price = float(price_obj.get('value'))
    except (AttributeError, TypeError, ValueError, OverflowError):
        return None
    if not __import__('math').isfinite(price) or price <= 0:
        return None
    currency = str(price_obj.get('currency') or '').upper()
    if len(currency) != 3 or not currency.isalpha():
        return None

    shipping = None
    for option in item.get('shippingOptions') or []:
        if not isinstance(option, dict):
            continue
        cost = option.get('shippingCost') or {}
        try:
            if cost.get('value') is not None:
                candidate = float(cost['value'])
                if __import__('math').isfinite(candidate) and candidate >= 0:
                    shipping = candidate
                    break
        except (AttributeError, TypeError, ValueError, OverflowError):
            continue
        if option.get('shippingCostType') == 'FREE':
            shipping = 0.0
            break

    url = str(item.get('itemWebUrl') or '')
    parsed = urlparse(url)
    if parsed.scheme not in ('http', 'https') or not parsed.netloc:
        url = ''
    image = str((item.get('image') or {}).get('imageUrl') or '')
    image_parsed = urlparse(image)
    if image_parsed.scheme not in ('http', 'https') or not image_parsed.netloc:
        image = ''
    return {
        'title': str(item.get('title') or '(untitled)').strip()[:500],
        'price': price,
        'currency': currency,
        'shipping': shipping,
        'total_price': price + shipping if shipping is not None else None,
        'condition': str(item.get('condition') or item.get('conditionId') or 'Unknown')[:100],
        'url': url,
        'item_id': str(item.get('itemId') or '')[:160],
        'image': image,
    }


def search_active_listings(token: str, query: str, limit: int = 30):
    """Return normalized active asking-price listings, cheapest known landed cost first.

    Listings with unknown shipping are retained for research but sorted after listings
    whose item-plus-shipping total is known. This is not sold-price evidence.
    """
    query = str(query or '').strip()
    if not query:
        raise EbayAPIError('Enter a product name or SKU before searching.')
    params = urllib.parse.urlencode({'q': query[:200], 'limit': max(1, min(int(limit), 50)), 'sort': 'price'})
    data = _request(f'{SEARCH_URL}?{params}', headers={'Authorization': f'Bearer {token}', 'X-EBAY-C-MARKETPLACE-ID': 'EBAY_US', 'Accept': 'application/json'}, timeout=25)
    rows = []
    seen = set()
    for item in data.get('itemSummaries', []):
        row = normalize_active_listing(item)
        if row is None:
            continue
        identity = row['item_id'] or (row['url'] or row['title'])
        if identity in seen:
            continue
        seen.add(identity)
        rows.append(row)
    rows.sort(key=lambda row: (row['total_price'] is None, row['total_price'] if row['total_price'] is not None else row['price']))
    return rows
