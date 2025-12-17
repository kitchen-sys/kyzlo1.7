"""
Execution layer: DryRunExecutor and SwapExecutor with transaction signing.
DryRunExecutor simulates swap execution without signing or network calls.
SwapExecutor performs real swaps with signing and confirmation.
"""
from dataclasses import dataclass
from typing import List, Dict, Any, Optional
from enum import Enum
import time

from dex import JupiterClient, JupiterError, SwapTransaction as JupiterSwapTx
from logger import BotLogger
from utils import get_backoff_delay, RetryExhausted
from wallet import WalletError


class ExecutionStatus(Enum):
    """Status of a swap execution attempt."""
    SUCCESS = "success"
    FAILED = "failed"
    TIMEOUT = "timeout"


@dataclass
class ExecutionResult:
    """Result of swap execution attempt."""
    status: ExecutionStatus
    tx_signature: Optional[str]
    attempts: int
    in_amount: int
    out_amount: Optional[int]
    error_message: Optional[str]


@dataclass
class SimulatedSwap:
    route: List[str]
    in_amount: float
    out_amount: float
    timestamp: float
    details: dict


class DryRunExecutor:
    """Simulates swap execution deterministically based on a quote function.

    The `quote_fn(route, amount)` should return a dict with `out_amount` numeric.
    """

    def __init__(self, quote_fn):
        self.quote_fn = quote_fn

    def execute_swap(self, route: List[str], amount: float, metadata: Optional[dict] = None) -> SimulatedSwap:
        q = self.quote_fn(route, amount)
        out_amount = float(q.get('out_amount', 0.0))
        sim = SimulatedSwap(route=route, in_amount=float(amount), out_amount=out_amount, timestamp=time.time(), details={'metadata': metadata or {}, 'quote': q})
        return sim


class SwapExecutor:
    """
    Real swap executor with automatic retry and transaction signing.
    
    CRITICAL RULES:
    1. Get FRESH quote on EVERY attempt (quotes expire in seconds)
    2. Never retry with same quote
    3. Exponential backoff between retries
    4. Log every attempt for debugging
    """

    def __init__(
        self,
        jupiter_client: JupiterClient,
        wallet,
        logger: Optional[BotLogger] = None,
        max_attempts: int = 4,
        backoff_seconds: Optional[List[int]] = None,
        confirm_timeout: int = 60
    ):
        """
        Initialize real swap executor.
        
        Args:
            jupiter_client: JupiterClient instance
            wallet: SolanaWallet instance with keypair loaded
            logger: BotLogger for logging
            max_attempts: Max retry attempts (default 4)
            backoff_seconds: Delay per attempt [1,2,4,8]
            confirm_timeout: Seconds to wait for confirmation
        """
        self.jupiter = jupiter_client
        self.wallet = wallet
        self.logger = logger
        self.max_attempts = max_attempts
        self.backoff = backoff_seconds or [1, 2, 4, 8]
        self.confirm_timeout = confirm_timeout

    def execute_swap(
        self,
        route: List[str],
        amount_raw: int,
        slippage_bps: int = 50,
        metadata: Optional[dict] = None
    ) -> ExecutionResult:
        """
        Execute a swap with retry on failure.
        
        Args:
            route: List of mint addresses (input → output)
            amount_raw: Input amount in RAW units (integer)
            slippage_bps: Slippage tolerance in basis points
            metadata: Optional metadata for logging
            
        Returns:
            ExecutionResult with status and details
            
        CRITICAL: This is the main entry point for all swaps.
        """
        input_mint = route[0]
        output_mint = route[-1]
        last_error = None
        
        for attempt in range(1, self.max_attempts + 1):
            try:
                result = self._single_attempt(
                    input_mint=input_mint,
                    output_mint=output_mint,
                    amount_raw=amount_raw,
                    slippage_bps=slippage_bps,
                    attempt=attempt,
                    route=route
                )
                
                if result.status == ExecutionStatus.SUCCESS:
                    return result
                
                last_error = result.error_message
                
            except Exception as e:
                last_error = str(e)
                if self.logger:
                    self.logger.log_error(
                        context="execution.swap",
                        attempt=attempt,
                        error_code="EXCEPTION",
                        error_message=last_error
                    )
            
            # Backoff before retry (except on last attempt)
            if attempt < self.max_attempts:
                delay = self._get_backoff(attempt)
                print(f"Retrying swap (attempt {attempt + 1}/{self.max_attempts}) after {delay}s: {last_error}")
                time.sleep(delay)
        
        # All attempts failed
        return ExecutionResult(
            status=ExecutionStatus.FAILED,
            tx_signature=None,
            attempts=self.max_attempts,
            in_amount=amount_raw,
            out_amount=None,
            error_message=f"All {self.max_attempts} attempts failed: {last_error}"
        )
    
    def _single_attempt(
        self,
        input_mint: str,
        output_mint: str,
        amount_raw: int,
        slippage_bps: int,
        attempt: int,
        route: List[str]
    ) -> ExecutionResult:
        """
        Single swap attempt.
        
        CRITICAL SEQUENCE:
        1. Get fresh quote
        2. Build transaction
        3. Sign and send
        4. Wait for confirmation
        """
        
        # Step 1: Get FRESH quote (never reuse quotes!)
        print(f"[Attempt {attempt}] Getting fresh quote...")
        quote = self.jupiter.get_quote(
            input_mint=input_mint,
            output_mint=output_mint,
            amount=amount_raw,
            slippage_bps=slippage_bps
        )
        
        # Log the quote
        if self.logger:
            self.logger.log_quote(
                pair=f"{input_mint[:8]}...→{output_mint[:8]}...",
                path=route,
                hops=len(quote.route_plan),
                expected_out=quote.out_amount,
                min_out=quote.other_amount_threshold,
                slippage_bps=slippage_bps,
                price_impact_bps=(quote.price_impact_pct or 0) * 100
            )
        
        # Step 2: Build transaction (must be immediate after quote)
        print(f"[Attempt {attempt}] Building transaction...")
        swap_tx = self.jupiter.build_swap_transaction(quote)
        
        # Step 3: Sign and send
        print(f"[Attempt {attempt}] Signing and sending...")
        try:
            signature = self.wallet.sign_and_send(swap_tx.swap_transaction)
            print(f"[Attempt {attempt}] Sent: {signature}")
        except WalletError as e:
            print(f"[Attempt {attempt}] Sign/send failed: {e}")
            if self.logger:
                self.logger.log_error(
                    context="execution.sign",
                    attempt=attempt,
                    error_code="SIGN_ERROR",
                    error_message=str(e)
                )
            return ExecutionResult(
                status=ExecutionStatus.FAILED,
                tx_signature=None,
                attempts=attempt,
                in_amount=quote.in_amount,
                out_amount=None,
                error_message=f"Sign/send failed: {e}"
            )
        
        # Step 4: Wait for confirmation
        print(f"[Attempt {attempt}] Waiting for confirmation...")
        confirmed = self.wallet.confirm_transaction(
            signature=signature,
            timeout_seconds=self.confirm_timeout
        )
        
        if confirmed:
            print(f"[Attempt {attempt}] CONFIRMED!")
            if self.logger:
                self.logger.log_trade(
                    action='SWAP',
                    base_stable=None,
                    asset=None,
                    entry_time=time.time(),
                    exit_time=None,
                    entry_cost_base=None,
                    exit_base_out=None,
                    pnl_pct=None,
                    path_used=route,
                    attempts=attempt,
                    tx_signature=signature,
                    status='CONFIRMED'
                )
            return ExecutionResult(
                status=ExecutionStatus.SUCCESS,
                tx_signature=signature,
                attempts=attempt,
                in_amount=quote.in_amount,
                out_amount=quote.out_amount,
                error_message=None
            )
        else:
            print(f"[Attempt {attempt}] Timeout waiting for confirmation")
            if self.logger:
                self.logger.log_error(
                    context="execution.confirm",
                    attempt=attempt,
                    error_code="TIMEOUT",
                    error_message=f"Transaction not confirmed in {self.confirm_timeout}s",
                    tx_signature=signature
                )
            return ExecutionResult(
                status=ExecutionStatus.TIMEOUT,
                tx_signature=signature,
                attempts=attempt,
                in_amount=quote.in_amount,
                out_amount=None,
                error_message="Confirmation timeout"
            )
    
    def _get_backoff(self, attempt: int) -> int:
        """Get backoff delay for attempt number."""
        idx = min(attempt - 1, len(self.backoff) - 1)
        return self.backoff[idx]


class TradingInterface:
    """Simple wrapper that converts symbols to mints/decimals and calls an executor.

    token_map: dict mapping symbol -> {'mint':..., 'decimals': int}
    executor: DryRunExecutor or SwapExecutor
    """

    def __init__(self, executor, token_map: Dict[str, Dict[str, Any]]):
        self.executor = executor
        self.token_map = token_map

    def _to_raw(self, symbol: str, amount: float) -> int:
        info = self.token_map.get(symbol)
        if not info:
            raise KeyError(f"unknown token symbol: {symbol}")
        decimals = int(info.get('decimals', 9))
        return int(round(amount * (10 ** decimals)))

    def _from_raw(self, symbol: str, raw: int) -> float:
        info = self.token_map.get(symbol)
        decimals = int(info.get('decimals', 9))
        return float(raw) / (10 ** decimals)

    def buy(self, src_symbol: str, dst_symbol: str, amount: float, route: Optional[List[str]] = None):
        """Buy `dst_symbol` using `src_symbol` amount. `amount` is in source units (float).
        If `route` is provided it should be a list of symbols; otherwise build direct route.
        Returns executor result.
        """
        if src_symbol not in self.token_map or dst_symbol not in self.token_map:
            raise KeyError("unknown token symbol")
        # build route as symbol list if not provided
        if route is None:
            route = [src_symbol, dst_symbol]
        # convert route symbols to mints
        mint_route = [self.token_map[s]['mint'] if s in self.token_map else s for s in route]
        # If executor is DryRunExecutor, pass human amount (for backwards compatible tests).
        if isinstance(self.executor, DryRunExecutor):
            return self.executor.execute_swap(mint_route, float(amount), metadata={'type': 'buy', 'src': src_symbol, 'dst': dst_symbol})
        # Otherwise convert to raw integer amount and call SwapExecutor
        amount_raw = self._to_raw(src_symbol, amount)
        return self.executor.execute_swap(mint_route, amount_raw, metadata={'type': 'buy', 'src': src_symbol, 'dst': dst_symbol})

    def sell(self, src_symbol: str, dst_symbol: str, amount: float, route: Optional[List[str]] = None):
        """Sell `src_symbol` for `dst_symbol`. Amount is in source symbol units."""
        if src_symbol not in self.token_map or dst_symbol not in self.token_map:
            raise KeyError("unknown token symbol")
        if route is None:
            route = [src_symbol, dst_symbol]
        mint_route = [self.token_map[s]['mint'] if s in self.token_map else s for s in route]
        if isinstance(self.executor, DryRunExecutor):
            return self.executor.execute_swap(mint_route, float(amount), metadata={'type': 'sell', 'src': src_symbol, 'dst': dst_symbol})
        amount_raw = self._to_raw(src_symbol, amount)
        return self.executor.execute_swap(mint_route, amount_raw, metadata={'type': 'sell', 'src': src_symbol, 'dst': dst_symbol})

    def sell_all(self, src_symbol: str, dst_symbol: str, balance_amount: float, route: Optional[List[str]] = None):
        """Sell all balance of src_symbol for dst_symbol."""
        return self.sell(src_symbol, dst_symbol, balance_amount, route)
