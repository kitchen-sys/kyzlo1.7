import httpx
import time
from dataclasses import dataclass
from typing import Optional, Any, Dict


@dataclass
class Quote:
    input_mint: str
    output_mint: str
    in_amount: int
    out_amount: int
    other_amount_threshold: int
    slippage_bps: int
    price_impact_pct: Optional[float]
    route_plan: list
    context_slot: int
    raw_response: dict


@dataclass
class SwapTransaction:
    swap_transaction: str
    last_valid_block_height: int


class JupiterError(Exception):
    pass


class JupiterClient:
    QUOTE_URL = "https://quote-api.jup.ag/v6/quote"
    SWAP_URL = "https://quote-api.jup.ag/v6/swap"
    PRICE_URL = "https://api.jup.ag/price/v2"
    def __init__(self, wallet_pubkey: str, timeout: int = 30, max_attempts: int = 3, backoff_seconds: list[int] | None = None):
        self.wallet_pubkey = wallet_pubkey
        self.timeout = timeout
        self.max_attempts = max_attempts
        self.backoff = backoff_seconds or [1, 2, 4]
        self._client = httpx.Client(timeout=timeout)

    def _request_with_retries(self, method: str, url: str, **kwargs) -> Dict[str, Any]:
        last_err: Optional[Exception] = None
        for attempt in range(1, self.max_attempts + 1):
            try:
                resp = self._client.request(method, url, **kwargs)
                # Attempt to parse JSON even on non-200 to surface API errors
                try:
                    data = resp.json()
                except Exception:
                    data = None

                if resp.status_code != 200:
                    # If API returned structured error, include it
                    err_msg = None
                    if isinstance(data, dict) and data.get('error'):
                        err_msg = data.get('error')
                    raise JupiterError(f"HTTP {resp.status_code} {url} - {err_msg or resp.text}")

                if data is None:
                    raise JupiterError(f"Invalid JSON response from {url}")

                return data
            except (httpx.HTTPError, JupiterError) as e:
                last_err = e
                if attempt < self.max_attempts:
                    delay = self.backoff[min(attempt - 1, len(self.backoff) - 1)]
                    time.sleep(delay)
                    continue
                raise

    def get_quote(self,
                  input_mint: str,
                  output_mint: str,
                  amount: int,
                  slippage_bps: int = 50) -> Quote:
        params = {
            "inputMint": input_mint,
            "outputMint": output_mint,
            "amount": str(amount),
            "slippageBps": slippage_bps,
        }
        try:
            data = self._request_with_retries('GET', self.QUOTE_URL, params=params)

            if not isinstance(data, dict):
                raise JupiterError('Malformed quote response')

            # Validate expected numeric fields
            try:
                in_amount = int(data.get('inAmount', 0))
                out_amount = int(data.get('outAmount', 0))
                other_amount_threshold = int(data.get('otherAmountThreshold', 0))
            except Exception as e:
                raise JupiterError(f"Invalid numeric field in quote: {e}")

            return Quote(
                input_mint=data.get('inputMint', input_mint),
                output_mint=data.get('outputMint', output_mint),
                in_amount=in_amount,
                out_amount=out_amount,
                other_amount_threshold=other_amount_threshold,
                slippage_bps=slippage_bps,
                price_impact_pct=self._parse_price_impact(data),
                route_plan=data.get('routePlan', []),
                context_slot=data.get('contextSlot', 0),
                raw_response=data
            )
        except Exception as e:
            # Normalize errors as JupiterError
            if isinstance(e, JupiterError):
                raise
            raise JupiterError(f"Unexpected error getting quote: {e}")

    def _parse_price_impact(self, data: dict) -> Optional[float]:
        pi = data.get('priceImpactPct')
        try:
            return float(pi) if pi is not None else None
        except Exception:
            return None

    def build_swap_transaction(self, quote: Quote) -> SwapTransaction:
        payload = {
            "quoteResponse": quote.raw_response,
            "userPublicKey": self.wallet_pubkey,
            "wrapAndUnwrapSol": True,
            "dynamicComputeUnitLimit": True,
            "prioritizationFeeLamports": "auto"
        }
        try:
            resp = self._client.post(self.SWAP_URL, json=payload)
            if resp.status_code != 200:
                raise JupiterError(f"Swap build failed: HTTP {resp.status_code}: {resp.text}")
            data = resp.json()
            if 'error' in data:
                raise JupiterError(f"Swap build error: {data['error']}")
            return SwapTransaction(
                swap_transaction=data.get('swapTransaction', ''),
                last_valid_block_height=data.get('lastValidBlockHeight', 0)
            )
        except httpx.HTTPError as e:
            raise JupiterError(f"HTTP error building swap: {e}")

    def get_price(self, mint: str, vs_mint: str = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v") -> Optional[float]:
        try:
            params = {"ids": mint, "vsToken": vs_mint}
            resp = self._client.get(self.PRICE_URL, params=params)
            if resp.status_code != 200:
                return None
            data = resp.json()
            price_data = data.get('data', {}).get(mint, {})
            price = price_data.get('price')
            return float(price) if price is not None else None
        except Exception:
            return None

    def close(self):
        try:
            self._client.close()
        except Exception:
            pass
