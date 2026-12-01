"""Official read-only OpenRouter free-tier catalog; NEVER performs inference.

Free endpoint availability/prices may change; this is discovery metadata only.
The API does not certify license or that model weights are open source.
"""
import json
import re
from decimal import Decimal, InvalidOperation
from urllib import request

URL = 'https://openrouter.ai/api/v1/models'
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
MODEL_ID = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}$')

class CloudCatalogError(Exception):
    pass

class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise CloudCatalogError('Provider redirect refused')

def _zero_price(value):
    try:
        number = Decimal(str(value))
        return number.is_finite() and number == 0
    except (InvalidOperation, TypeError, ValueError):
        return False

def parse_free_models(payload, limit=20):
    """List only explicitly free-tagged, zero-priced text models; metadata only."""
    if type(limit) is not int or not 1 <= limit <= 30:
        raise CloudCatalogError('Limit must be 1..30')
    if not isinstance(payload, dict) or not isinstance(payload.get('data'), list):
        raise CloudCatalogError('Unexpected provider response')
    results = []
    for model in payload['data'][:3500]:
        if not isinstance(model, dict):
            continue
        ident = model.get('id')
        price = model.get('pricing')
        if (not isinstance(ident,str) or not MODEL_ID.fullmatch(ident)
                or '..' in ident or '//' in ident
                or not ident.endswith(':free') or not isinstance(price, dict)
                or not _zero_price(price.get('prompt'))
                or not _zero_price(price.get('completion'))):
            continue
        # Optional pricing dimensions must not hide an additional positive fee.
        if any(not _zero_price(price[key]) for key in ('request', 'internal_reasoning')
               if key in price):
            continue
        entry = {
            'id': ident,
            'name': str(model.get('name') or ident)[:110],
            'context_length': model.get('context_length')
                if type(model.get('context_length')) is int else None,
            'input_price': '0',
            'output_price': '0',
            'open_source_license': 'unverified',
            'can_execute_in_devhub': False,
            'source': URL,
        }
        results.append(entry)
        if len(results) >= limit:
            break
    return {'source':'openrouter_free_catalog', 'models':results,
            'count':len(results), 'inference_enabled':False,
            'warning':'Free status and pricing are point-in-time metadata. '
                      'Free is not the same as open source/open weights. '
                      'No inference or credentials are used.'}

def fetch_free_models(limit=20, *, opener=None):
    """Fixed HTTPS URL, no credentials, redirects or arbitrary targets."""
    client = opener or request.build_opener(request.ProxyHandler({}), NoRedirect())
    req = request.Request(URL, headers={
        'Accept':'application/json', 'User-Agent':'DevHub/0.2.0-lab (read-only)'})
    try:
        with client.open(req, timeout=12) as response:
            data = response.read(MAX_RESPONSE_BYTES + 1)
    except (OSError, ValueError, CloudCatalogError) as exc:
        raise CloudCatalogError('OpenRouter catalog unavailable; no fallback cloud access') from exc
    if len(data) > MAX_RESPONSE_BYTES:
        raise CloudCatalogError('Provider catalog exceeds limit')
    try:
        payload = json.loads(data)
    except (ValueError, UnicodeDecodeError) as exc:
        raise CloudCatalogError('Invalid provider catalog JSON') from exc
    return parse_free_models(payload,limit)
