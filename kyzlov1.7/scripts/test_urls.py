#!/usr/bin/env python3
"""Check external service URLs (Jupiter quote/swap/price and Solana RPC).
Run: python scripts/test_urls.py
"""
import json
import sys
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parent.parent
TOKENS = ROOT / 'config' / 'tokens.json'


def load_tokens():
    if not TOKENS.exists():
        print('Missing tokens.json')
        sys.exit(2)
    return json.loads(TOKENS.read_text())


def check_quote(jupiter_url, usdc_mint, sol_mint):
    params = {
        'inputMint': usdc_mint,
        'outputMint': sol_mint,
        'amount': str(1000000),
        'slippageBps': 50
    }
    try:
        r = httpx.get(jupiter_url, params=params, timeout=10.0)
        print('QUOTE', r.status_code)
        try:
            print('QUOTE body keys:', list(r.json().keys()) if r.text else 'empty')
        except Exception:
            print('QUOTE: non-json response')
    except Exception as e:
        print('QUOTE ERROR', e)


def check_price(price_url, mint):
    params = {'ids': mint}
    try:
        r = httpx.get(price_url, params=params, timeout=10.0)
        print('PRICE', r.status_code)
        try:
            data = r.json()
            print('PRICE data keys:', list(data.keys()))
        except Exception:
            print('PRICE: non-json response')
    except Exception as e:
        print('PRICE ERROR', e)


def check_swap(swap_url):
    # Minimal body to elicit a structured response
    payload = {
        'quoteResponse': {},
        'userPublicKey': '11111111111111111111111111111111',
        'wrapAndUnwrapSol': True
    }
    try:
        r = httpx.post(swap_url, json=payload, timeout=10.0)
        print('SWAP', r.status_code)
        try:
            print('SWAP keys:', list(r.json().keys()) if r.text else 'empty')
        except Exception:
            print('SWAP: non-json response')
    except Exception as e:
        print('SWAP ERROR', e)


def check_rpc(rpc_url):
    try:
        r = httpx.post(rpc_url, json={"jsonrpc":"2.0","id":1,"method":"getHealth","params":[]}, timeout=10.0)
        print('RPC getHealth', r.status_code)
        try:
            print('RPC body keys:', list(r.json().keys()))
        except Exception:
            print('RPC: non-json response')
    except Exception as e:
        print('RPC ERROR', e)


def main():
    tokens = load_tokens()
    mints = tokens['mints']
    usdc = mints['USDC']
    sol = mints['SOL']

    QUOTE_URL = 'https://quote-api.jup.ag/v6/quote'
    SWAP_URL = 'https://quote-api.jup.ag/v6/swap'
    PRICE_URL = 'https://api.jup.ag/price/v2'
    RPC_URL = 'https://api.mainnet-beta.solana.com'

    print('Checking Jupiter QUOTE')
    check_quote(QUOTE_URL, usdc, sol)
    print('\nChecking Jupiter PRICE')
    check_price(PRICE_URL, sol)
    print('\nChecking Jupiter SWAP')
    check_swap(SWAP_URL)
    print('\nChecking Solana RPC')
    check_rpc(RPC_URL)


if __name__ == '__main__':
    main()
