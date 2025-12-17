"""Mocked unit tests for src.dex.JupiterClient without network access.
Run: python scripts/test_dex_mocked.py
"""
from pathlib import Path
import sys
import json

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

from dex import JupiterClient, JupiterError, SwapTransaction


class FakeResponse:
    def __init__(self, status_code=200, json_data=None, text=''):
        self.status_code = status_code
        self._json = json_data
        self.text = text or (json.dumps(json_data) if json_data is not None else '')

    def json(self):
        if self._json is None:
            raise ValueError('No JSON')
        return self._json


class FakeClient:
    def __init__(self, resp: FakeResponse):
        self._resp = resp
        self.last_request = None

    def request(self, method, url, **kwargs):
        self.last_request = (method, url, kwargs)
        return self._resp

    def post(self, url, json=None, **kwargs):
        self.last_request = ('POST', url, {'json': json, **kwargs})
        return self._resp

    def get(self, url, params=None, **kwargs):
        self.last_request = ('GET', url, {'params': params, **kwargs})
        return self._resp


def test_get_quote_success():
    data = {
        'inputMint': 'IN',
        'outputMint': 'OUT',
        'inAmount': '1000',
        'outAmount': '900',
        'otherAmountThreshold': '850',
        'priceImpactPct': '0.12',
        'routePlan': [{'legs': []}],
        'contextSlot': 12345
    }
    resp = FakeResponse(status_code=200, json_data=data)
    client = JupiterClient('PUB', max_attempts=1)
    client._client = FakeClient(resp)

    q = client.get_quote('IN', 'OUT', 1000, slippage_bps=50)
    assert q.in_amount == 1000
    assert q.out_amount == 900
    assert q.other_amount_threshold == 850
    assert abs((q.price_impact_pct or 0) - 0.12) < 1e-9
    print('test_get_quote_success passed')


def test_get_quote_non_json():
    resp = FakeResponse(status_code=200, json_data=None, text='not-json')
    client = JupiterClient('PUB', max_attempts=1)
    client._client = FakeClient(resp)
    try:
        client.get_quote('IN', 'OUT', 1000)
        print('test_get_quote_non_json failed: expected JupiterError')
    except JupiterError:
        print('test_get_quote_non_json passed')


def test_get_quote_http_error():
    data = {'error': 'bad things'}
    resp = FakeResponse(status_code=500, json_data=data)
    client = JupiterClient('PUB', max_attempts=1)
    client._client = FakeClient(resp)
    try:
        client.get_quote('IN', 'OUT', 1000)
        print('test_get_quote_http_error failed: expected JupiterError')
    except JupiterError:
        print('test_get_quote_http_error passed')


def test_build_swap_transaction_success():
    data = {'swapTransaction': 'BASE64TX', 'lastValidBlockHeight': 999}
    resp = FakeResponse(status_code=200, json_data=data)
    client = JupiterClient('PUB', max_attempts=1)
    # build_swap_transaction uses _client.post directly
    client._client = FakeClient(resp)

    # Create a minimal Quote-like object
    class Q:
        def __init__(self):
            self.raw_response = {'dummy': True}

    q = Q()
    st = client.build_swap_transaction(q)
    assert isinstance(st, SwapTransaction)
    assert st.swap_transaction == 'BASE64TX'
    assert st.last_valid_block_height == 999
    print('test_build_swap_transaction_success passed')


def test_get_price_parsing():
    mint = 'So1111'
    data = {'data': {mint: {'price': '123.45'}}}
    resp = FakeResponse(status_code=200, json_data=data)
    client = JupiterClient('PUB', max_attempts=1)
    client._client = FakeClient(resp)
    price = client.get_price(mint)
    assert abs(price - 123.45) < 1e-6
    print('test_get_price_parsing passed')


if __name__ == '__main__':
    test_get_quote_success()
    test_get_quote_non_json()
    test_get_quote_http_error()
    test_build_swap_transaction_success()
    test_get_price_parsing()
