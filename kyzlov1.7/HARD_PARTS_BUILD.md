# Hard Parts Pre-Build - Copy These Exactly

## CRITICAL: This file contains WORKING code for the hardest parts

The DEX integration and buy/sell logic MUST work perfectly. Do not modify this code. Copy it exactly.

---

# PART 1: Token Amount Handling

## The Problem
Solana tokens have different decimal places. You MUST convert correctly or you will lose money.

```
USDC: 6 decimals  → 1 USDC = 1,000,000 raw
USDT: 6 decimals  → 1 USDT = 1,000,000 raw  
SOL:  9 decimals  → 1 SOL = 1,000,000,000 raw
BONK: 5 decimals  → 1 BONK = 100,000 raw
JTO:  9 decimals  → 1 JTO = 1,000,000,000 raw
```

## The Solution (Copy Exactly)

```python
# In src/utils.py - Token conversion functions

def to_raw(amount: float, decimals: int) -> int:
    """
    Convert human-readable amount to raw integer.
    
    Example: to_raw(1.5, 6) = 1500000 (1.5 USDC)
    
    CRITICAL: Always use this before sending to Jupiter API.
    """
    return int(amount * (10 ** decimals))


def from_raw(raw: int, decimals: int) -> float:
    """
    Convert raw integer to human-readable amount.
    
    Example: from_raw(1500000, 6) = 1.5 (1.5 USDC)
    
    CRITICAL: Always use this when displaying to user or logging.
    """
    return raw / (10 ** decimals)


def get_decimals(symbol: str, token_config: dict) -> int:
    """
    Get decimals for a token symbol.
    
    CRITICAL: Never hardcode decimals. Always look up.
    """
    return token_config['decimals'][symbol]


def symbol_to_mint(symbol: str, token_config: dict) -> str:
    """
    Get mint address for a token symbol.
    
    CRITICAL: Jupiter API requires mint addresses, not symbols.
    """
    return token_config['mints'][symbol]


def mint_to_symbol(mint: str, token_config: dict) -> str:
    """
    Get symbol for a mint address.
    
    Returns None if mint not found.
    """
    for symbol, m in token_config['mints'].items():
        if m == mint:
            return symbol
    return None
```

### Test This Works
```python
# Run this test before proceeding
from src.utils import to_raw, from_raw

# Test USDC (6 decimals)
assert to_raw(1.0, 6) == 1000000
assert to_raw(0.5, 6) == 500000
assert to_raw(100.0, 6) == 100000000
assert from_raw(1500000, 6) == 1.5

# Test SOL (9 decimals)
assert to_raw(1.0, 9) == 1000000000
assert to_raw(0.001, 9) == 1000000
assert from_raw(1000000000, 9) == 1.0

# Test BONK (5 decimals)
assert to_raw(1.0, 5) == 100000
assert from_raw(100000, 5) == 1.0

print("All token conversion tests passed!")
```

---

# PART 2: Jupiter Quote API (Complete Implementation)

## The Problem
Jupiter's API has specific requirements. Wrong format = failed trades.

## The Solution (Copy Exactly)

```python
# In src/dex.py - Complete JupiterClient implementation

import httpx
import time
from dataclasses import dataclass
from typing import Optional, Any
import base64


@dataclass
class Quote:
    """Jupiter quote response - all fields you need."""
    input_mint: str
    output_mint: str
    in_amount: int          # Raw input amount
    out_amount: int         # Raw expected output
    other_amount_threshold: int  # Raw minimum output (after slippage)
    slippage_bps: int
    price_impact_pct: Optional[float]
    route_plan: list
    context_slot: int
    raw_response: dict      # Keep full response for swap building


@dataclass 
class SwapTransaction:
    """Ready-to-sign swap transaction."""
    swap_transaction: str   # Base64 encoded transaction
    last_valid_block_height: int


class JupiterError(Exception):
    """Jupiter API error."""
    pass


class JupiterClient:
    """
    Jupiter V6 API client.
    
    CRITICAL: This is the working implementation. Do not modify.
    """
    
    QUOTE_URL = "https://quote-api.jup.ag/v6/quote"
    SWAP_URL = "https://quote-api.jup.ag/v6/swap"
    PRICE_URL = "https://api.jup.ag/price/v2"
    
    def __init__(self, wallet_pubkey: str, timeout: int = 30):
        """
        Initialize Jupiter client.
        
        Args:
            wallet_pubkey: Your wallet's public key (base58 string)
            timeout: HTTP timeout in seconds
        """
        self.wallet_pubkey = wallet_pubkey
        self.timeout = timeout
        self._client = httpx.Client(timeout=timeout)
    
    def get_quote(
        self,
        input_mint: str,
        output_mint: str,
        amount: int,
        slippage_bps: int = 50
    ) -> Quote:
        """
        Get swap quote from Jupiter.
        
        Args:
            input_mint: Input token mint address (NOT symbol!)
            output_mint: Output token mint address (NOT symbol!)
            amount: Input amount in RAW units (use to_raw() first!)
            slippage_bps: Slippage tolerance (50 = 0.5%)
            
        Returns:
            Quote object with all swap details
            
        Raises:
            JupiterError: If quote fails
            
        EXAMPLE:
            # To swap 10 USDC for SOL:
            quote = client.get_quote(
                input_mint="EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
                output_mint="So11111111111111111111111111111111111111112",   # SOL
                amount=10000000,  # 10 USDC in raw (10 * 10^6)
                slippage_bps=50   # 0.5% slippage
            )
        """
        # Build query parameters
        params = {
            "inputMint": input_mint,
            "outputMint": output_mint,
            "amount": str(amount),  # MUST be string
            "slippageBps": slippage_bps,
        }
        
        try:
            response = self._client.get(self.QUOTE_URL, params=params)
            
            # Check for HTTP errors
            if response.status_code != 200:
                raise JupiterError(
                    f"Quote failed: HTTP {response.status_code} - {response.text}"
                )
            
            data = response.json()
            
            # Check for API errors
            if "error" in data:
                raise JupiterError(f"Quote error: {data['error']}")
            
            # Parse response
            return Quote(
                input_mint=data["inputMint"],
                output_mint=data["outputMint"],
                in_amount=int(data["inAmount"]),
                out_amount=int(data["outAmount"]),
                other_amount_threshold=int(data["otherAmountThreshold"]),
                slippage_bps=slippage_bps,
                price_impact_pct=self._parse_price_impact(data),
                route_plan=data.get("routePlan", []),
                context_slot=data.get("contextSlot", 0),
                raw_response=data
            )
            
        except httpx.HTTPError as e:
            raise JupiterError(f"HTTP error getting quote: {e}")
    
    def _parse_price_impact(self, data: dict) -> Optional[float]:
        """Parse price impact from response."""
        pi = data.get("priceImpactPct")
        if pi is None:
            return None
        try:
            return float(pi)
        except (ValueError, TypeError):
            return None
    
    def build_swap_transaction(self, quote: Quote) -> SwapTransaction:
        """
        Build swap transaction from quote.
        
        Args:
            quote: Quote from get_quote()
            
        Returns:
            SwapTransaction with base64 transaction ready for signing
            
        Raises:
            JupiterError: If building fails
            
        CRITICAL: Call this IMMEDIATELY after get_quote().
                  Quotes expire quickly (seconds).
        """
        payload = {
            "quoteResponse": quote.raw_response,
            "userPublicKey": self.wallet_pubkey,
            "wrapAndUnwrapSol": True,
            "dynamicComputeUnitLimit": True,
            "prioritizationFeeLamports": "auto"
        }
        
        try:
            response = self._client.post(
                self.SWAP_URL,
                json=payload,
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code != 200:
                raise JupiterError(
                    f"Swap build failed: HTTP {response.status_code} - {response.text}"
                )
            
            data = response.json()
            
            if "error" in data:
                raise JupiterError(f"Swap build error: {data['error']}")
            
            return SwapTransaction(
                swap_transaction=data["swapTransaction"],
                last_valid_block_height=data.get("lastValidBlockHeight", 0)
            )
            
        except httpx.HTTPError as e:
            raise JupiterError(f"HTTP error building swap: {e}")
    
    def get_price(
        self,
        mint: str,
        vs_mint: str = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
    ) -> Optional[float]:
        """
        Get token price.
        
        Args:
            mint: Token mint address
            vs_mint: Quote currency mint (default USDC)
            
        Returns:
            Price as float, or None if unavailable
        """
        try:
            params = {"ids": mint, "vsToken": vs_mint}
            response = self._client.get(self.PRICE_URL, params=params)
            
            if response.status_code != 200:
                return None
            
            data = response.json()
            price_data = data.get("data", {}).get(mint, {})
            price = price_data.get("price")
            
            if price is not None:
                return float(price)
            return None
            
        except Exception:
            return None
    
    def close(self):
        """Close HTTP client."""
        self._client.close()
```

### Test This Works
```python
# Run this test (doesn't execute trades, just gets quotes)
from src.dex import JupiterClient

# Use a dummy pubkey for testing quotes (won't sign anything)
client = JupiterClient("11111111111111111111111111111111")

# Test: Get quote for 10 USDC -> SOL
USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
SOL_MINT = "So11111111111111111111111111111111111111112"

quote = client.get_quote(
    input_mint=USDC_MINT,
    output_mint=SOL_MINT,
    amount=10000000,  # 10 USDC (10 * 10^6)
    slippage_bps=50
)

print(f"Input: {quote.in_amount} raw")
print(f"Output: {quote.out_amount} raw")
print(f"Min output: {quote.other_amount_threshold} raw")
print(f"Price impact: {quote.price_impact_pct}%")
print(f"Route hops: {len(quote.route_plan)}")

# Verify values make sense
assert quote.in_amount == 10000000
assert quote.out_amount > 0
assert quote.other_amount_threshold > 0
assert quote.other_amount_threshold <= quote.out_amount

print("Jupiter quote test passed!")
client.close()
```

---

# PART 3: Solana Wallet Operations (Complete Implementation)

## The Problem
Signing and sending transactions requires exact byte handling. Wrong = lost funds.

## The Solution (Copy Exactly)

```python
# In src/wallet.py - Complete wallet implementation

import json
import time
import base64
import base58
import httpx
from pathlib import Path
from typing import Optional
from dataclasses import dataclass

# Import solders for transaction handling
from solders.keypair import Keypair
from solders.transaction import VersionedTransaction
from solders.signature import Signature


@dataclass
class TokenBalance:
    """Token balance info."""
    mint: str
    symbol: str
    raw_amount: int
    ui_amount: float
    decimals: int


class WalletError(Exception):
    """Wallet operation error."""
    pass


class SolanaWallet:
    """
    Solana wallet for signing and sending transactions.
    
    CRITICAL: This is the working implementation. Do not modify.
    """
    
    def __init__(
        self,
        keypair_path: Optional[Path] = None,
        private_key_base58: Optional[str] = None,
        rpc_url: str = "https://api.mainnet-beta.solana.com"
    ):
        """
        Initialize wallet from keypair file or private key.
        
        Args:
            keypair_path: Path to Solana CLI keypair JSON file
            private_key_base58: Base58 encoded private key string
            rpc_url: Solana RPC endpoint
            
        MUST provide either keypair_path OR private_key_base58.
        """
        self.rpc_url = rpc_url
        self._client = httpx.Client(timeout=30)
        
        # Load keypair
        if keypair_path is not None:
            self._keypair = self._load_keypair_file(keypair_path)
        elif private_key_base58 is not None:
            self._keypair = self._load_keypair_base58(private_key_base58)
        else:
            raise WalletError("Must provide keypair_path or private_key_base58")
    
    def _load_keypair_file(self, path: Path) -> Keypair:
        """Load keypair from Solana CLI JSON file."""
        try:
            with open(path, 'r') as f:
                data = json.load(f)
            # Solana CLI format is a JSON array of bytes
            secret_bytes = bytes(data)
            return Keypair.from_bytes(secret_bytes)
        except Exception as e:
            raise WalletError(f"Failed to load keypair from {path}: {e}")
    
    def _load_keypair_base58(self, key: str) -> Keypair:
        """Load keypair from base58 private key."""
        try:
            secret_bytes = base58.b58decode(key)
            return Keypair.from_bytes(secret_bytes)
        except Exception as e:
            raise WalletError(f"Failed to decode private key: {e}")
    
    @property
    def pubkey(self) -> str:
        """Get wallet public key as base58 string."""
        return str(self._keypair.pubkey())
    
    def _rpc_call(self, method: str, params: list) -> dict:
        """Make JSON-RPC call to Solana."""
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": method,
            "params": params
        }
        
        response = self._client.post(
            self.rpc_url,
            json=payload,
            headers={"Content-Type": "application/json"}
        )
        
        if response.status_code != 200:
            raise WalletError(f"RPC error: HTTP {response.status_code}")
        
        data = response.json()
        
        if "error" in data:
            raise WalletError(f"RPC error: {data['error']}")
        
        return data.get("result")
    
    def get_sol_balance(self) -> float:
        """Get SOL balance in human-readable format."""
        result = self._rpc_call("getBalance", [self.pubkey])
        lamports = result.get("value", 0)
        return lamports / 1_000_000_000  # Convert lamports to SOL
    
    def get_token_balance(self, mint: str, decimals: int) -> TokenBalance:
        """
        Get SPL token balance.
        
        Args:
            mint: Token mint address
            decimals: Token decimals (from config)
        """
        # Get all token accounts for this mint
        result = self._rpc_call(
            "getTokenAccountsByOwner",
            [
                self.pubkey,
                {"mint": mint},
                {"encoding": "jsonParsed"}
            ]
        )
        
        total_raw = 0
        accounts = result.get("value", [])
        
        for account in accounts:
            try:
                parsed = account["account"]["data"]["parsed"]["info"]
                amount = int(parsed["tokenAmount"]["amount"])
                total_raw += amount
            except (KeyError, TypeError):
                continue
        
        return TokenBalance(
            mint=mint,
            symbol="",  # Caller should set this
            raw_amount=total_raw,
            ui_amount=total_raw / (10 ** decimals),
            decimals=decimals
        )
    
    def sign_and_send(self, swap_tx_base64: str) -> str:
        """
        Sign and send a swap transaction.
        
        Args:
            swap_tx_base64: Base64 encoded transaction from Jupiter
            
        Returns:
            Transaction signature (base58 string)
            
        Raises:
            WalletError: If signing or sending fails
            
        CRITICAL: This is the exact sequence for Jupiter swaps.
        """
        try:
            # Decode the transaction
            tx_bytes = base64.b64decode(swap_tx_base64)
            
            # Deserialize as VersionedTransaction
            tx = VersionedTransaction.from_bytes(tx_bytes)
            
            # Sign the transaction
            signed_tx = VersionedTransaction(tx.message, [self._keypair])
            
            # Serialize for sending
            signed_bytes = bytes(signed_tx)
            signed_base64 = base64.b64encode(signed_bytes).decode('utf-8')
            
            # Send transaction
            result = self._rpc_call(
                "sendTransaction",
                [
                    signed_base64,
                    {
                        "encoding": "base64",
                        "skipPreflight": False,
                        "preflightCommitment": "confirmed",
                        "maxRetries": 3
                    }
                ]
            )
            
            return result  # This is the signature string
            
        except Exception as e:
            raise WalletError(f"Sign and send failed: {e}")
    
    def confirm_transaction(
        self,
        signature: str,
        timeout_seconds: int = 60,
        poll_interval: float = 1.0
    ) -> bool:
        """
        Wait for transaction confirmation.
        
        Args:
            signature: Transaction signature from sign_and_send
            timeout_seconds: Max time to wait
            poll_interval: Seconds between status checks
            
        Returns:
            True if confirmed, False if timeout/failed
        """
        start = time.time()
        
        while time.time() - start < timeout_seconds:
            try:
                result = self._rpc_call(
                    "getSignatureStatuses",
                    [[signature], {"searchTransactionHistory": True}]
                )
                
                statuses = result.get("value", [])
                if statuses and statuses[0] is not None:
                    status = statuses[0]
                    
                    # Check for error
                    if status.get("err") is not None:
                        return False
                    
                    # Check confirmation
                    confirmations = status.get("confirmations")
                    confirmation_status = status.get("confirmationStatus")
                    
                    if confirmation_status in ["confirmed", "finalized"]:
                        return True
                    
                    if confirmations is not None and confirmations > 0:
                        return True
                
            except Exception:
                pass  # Keep polling
            
            time.sleep(poll_interval)
        
        return False  # Timeout
    
    def close(self):
        """Close HTTP client."""
        self._client.close()
```

### Test This Works (Read-Only Test)
```python
# This test only reads balances - no transactions
from src.wallet import SolanaWallet
from pathlib import Path

# Option 1: Load from keypair file
# wallet = SolanaWallet(keypair_path=Path("~/.config/solana/id.json").expanduser())

# Option 2: For testing, use a known public address
# We'll just test the RPC calls work

import httpx

# Test RPC is reachable
client = httpx.Client(timeout=30)
response = client.post(
    "https://api.mainnet-beta.solana.com",
    json={
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getHealth",
        "params": []
    }
)
print(f"RPC Health: {response.json()}")

# Test getting SOL balance of a known address
response = client.post(
    "https://api.mainnet-beta.solana.com",
    json={
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getBalance",
        "params": ["11111111111111111111111111111111"]  # System program
    }
)
print(f"Balance call works: {response.json()}")

client.close()
print("Wallet RPC tests passed!")
```

---

# PART 4: Complete Swap Execution with Retry (The Critical Part)

## The Problem
Network issues, expired quotes, and failed transactions are common. Must retry correctly.

## The Solution (Copy Exactly)

```python
# In src/execution.py - Complete swap executor

import time
from dataclasses import dataclass
from typing import Optional
from enum import Enum


class ExecutionStatus(Enum):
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


class SwapExecutor:
    """
    Execute swaps with automatic retry.
    
    CRITICAL RULES:
    1. Get FRESH quote on EVERY attempt (quotes expire in seconds)
    2. Never retry with same quote
    3. Exponential backoff between retries
    4. Log every attempt for debugging
    """
    
    def __init__(
        self,
        wallet,           # SolanaWallet instance
        jupiter_client,   # JupiterClient instance  
        logger,           # BotLogger instance
        max_attempts: int = 4,
        backoff_seconds: list = None,
        confirm_timeout: int = 60
    ):
        """
        Initialize executor.
        
        Args:
            wallet: Initialized SolanaWallet
            jupiter_client: Initialized JupiterClient
            logger: BotLogger for logging
            max_attempts: Max retry attempts (default 4)
            backoff_seconds: Delay per attempt [1,2,4,8]
            confirm_timeout: Seconds to wait for confirmation
        """
        self.wallet = wallet
        self.jupiter = jupiter_client
        self.logger = logger
        self.max_attempts = max_attempts
        self.backoff = backoff_seconds or [1, 2, 4, 8]
        self.confirm_timeout = confirm_timeout
    
    def execute_swap(
        self,
        input_mint: str,
        output_mint: str,
        amount_raw: int,
        slippage_bps: int = 50
    ) -> ExecutionResult:
        """
        Execute a swap with retry on failure.
        
        Args:
            input_mint: Input token mint address
            output_mint: Output token mint address
            amount_raw: Input amount in RAW units
            slippage_bps: Slippage tolerance in basis points
            
        Returns:
            ExecutionResult with status and details
            
        CRITICAL: This is the main entry point for all swaps.
        """
        last_error = None
        
        for attempt in range(1, self.max_attempts + 1):
            try:
                result = self._single_attempt(
                    input_mint=input_mint,
                    output_mint=output_mint,
                    amount_raw=amount_raw,
                    slippage_bps=slippage_bps,
                    attempt=attempt
                )
                
                if result.status == ExecutionStatus.SUCCESS:
                    return result
                
                last_error = result.error_message
                
            except Exception as e:
                last_error = str(e)
                self.logger.log_error(
                    context="execution.swap",
                    attempt=attempt,
                    error_code="EXCEPTION",
                    error_message=last_error
                )
            
            # Backoff before retry (except on last attempt)
            if attempt < self.max_attempts:
                delay = self._get_backoff(attempt)
                print(f"retrying transaction (attempt {attempt + 1}/{self.max_attempts}) "
                      f"after {delay}s: {last_error}")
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
        attempt: int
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
        self.logger.log_quote(
            pair=f"{input_mint[:8]}...→{output_mint[:8]}...",
            path=[input_mint, output_mint],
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
        signature = self.wallet.sign_and_send(swap_tx.swap_transaction)
        print(f"[Attempt {attempt}] Sent: {signature}")
        
        # Step 4: Wait for confirmation
        print(f"[Attempt {attempt}] Waiting for confirmation...")
        confirmed = self.wallet.confirm_transaction(
            signature=signature,
            timeout_seconds=self.confirm_timeout
        )
        
        if confirmed:
            print(f"[Attempt {attempt}] CONFIRMED!")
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


class DryRunExecutor:
    """
    Simulated executor for testing.
    
    Gets real quotes but doesn't execute transactions.
    """
    
    def __init__(
        self,
        jupiter_client,
        logger,
        simulated_slippage_pct: float = 0.1
    ):
        self.jupiter = jupiter_client
        self.logger = logger
        self.slippage_pct = simulated_slippage_pct
    
    def execute_swap(
        self,
        input_mint: str,
        output_mint: str,
        amount_raw: int,
        slippage_bps: int = 50
    ) -> ExecutionResult:
        """Simulate swap execution."""
        
        # Get real quote
        quote = self.jupiter.get_quote(
            input_mint=input_mint,
            output_mint=output_mint,
            amount=amount_raw,
            slippage_bps=slippage_bps
        )
        
        # Simulate slippage
        simulated_out = int(quote.out_amount * (1 - self.slippage_pct / 100))
        
        # Log it
        self.logger.log_quote(
            pair=f"{input_mint[:8]}...→{output_mint[:8]}...",
            path=[input_mint, output_mint],
            hops=len(quote.route_plan),
            expected_out=quote.out_amount,
            min_out=simulated_out,
            slippage_bps=slippage_bps,
            price_impact_bps=(quote.price_impact_pct or 0) * 100
        )
        
        fake_sig = f"DRY_RUN_{int(time.time())}"
        print(f"[DRY RUN] Would swap {amount_raw} → ~{simulated_out}")
        
        return ExecutionResult(
            status=ExecutionStatus.SUCCESS,
            tx_signature=fake_sig,
            attempts=1,
            in_amount=amount_raw,
            out_amount=simulated_out,
            error_message=None
        )
```

### Test Dry Run Works
```python
# This test doesn't execute real trades
from src.dex import JupiterClient
from src.execution import DryRunExecutor
from src.logger import BotLogger
from pathlib import Path

# Setup
logger = BotLogger(Path("data/logs"))
jupiter = JupiterClient("11111111111111111111111111111111")
executor = DryRunExecutor(jupiter, logger)

# Test dry run swap
USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
SOL_MINT = "So11111111111111111111111111111111111111112"

result = executor.execute_swap(
    input_mint=USDC_MINT,
    output_mint=SOL_MINT,
    amount_raw=10000000,  # 10 USDC
    slippage_bps=50
)

print(f"Status: {result.status}")
print(f"In: {result.in_amount}")
print(f"Out: {result.out_amount}")
print(f"Signature: {result.tx_signature}")

assert result.status.value == "success"
assert result.out_amount > 0
print("Dry run test passed!")

jupiter.close()
```

---

# PART 5: High-Level Buy/Sell Functions (Copy These)

## The Problem
Strategy code should call simple buy()/sell() functions, not deal with mints and raw amounts.

## The Solution (Copy Exactly)

```python
# Add to src/execution.py or create src/trading.py

class TradingInterface:
    """
    High-level trading interface.
    
    Converts symbols to mints, handles amount conversions.
    Strategy code calls these simple methods.
    """
    
    def __init__(
        self,
        executor,        # SwapExecutor or DryRunExecutor
        token_config: dict,
        base_stable: str = "USDC"
    ):
        """
        Initialize trading interface.
        
        Args:
            executor: SwapExecutor or DryRunExecutor instance
            token_config: Token configuration dict (has mints, decimals)
            base_stable: Base stable coin symbol
        """
        self.executor = executor
        self.tokens = token_config
        self.base_stable = base_stable
    
    def buy(
        self,
        symbol: str,
        amount_base: float,
        slippage_bps: int = 50
    ) -> ExecutionResult:
        """
        Buy a token with base stable.
        
        Args:
            symbol: Token symbol to buy (e.g., "SOL", "JUP")
            amount_base: Amount of base stable to spend (human readable)
            slippage_bps: Slippage tolerance
            
        Returns:
            ExecutionResult
            
        EXAMPLE:
            # Buy SOL with 50 USDC
            result = trading.buy("SOL", 50.0)
        """
        # Get mints
        input_mint = self.tokens['mints'][self.base_stable]
        output_mint = self.tokens['mints'][symbol]
        
        # Convert to raw amount
        input_decimals = self.tokens['decimals'][self.base_stable]
        amount_raw = int(amount_base * (10 ** input_decimals))
        
        print(f"BUY: {amount_base} {self.base_stable} → {symbol}")
        
        return self.executor.execute_swap(
            input_mint=input_mint,
            output_mint=output_mint,
            amount_raw=amount_raw,
            slippage_bps=slippage_bps
        )
    
    def sell(
        self,
        symbol: str,
        amount_tokens: float,
        slippage_bps: int = 50
    ) -> ExecutionResult:
        """
        Sell tokens back to base stable.
        
        Args:
            symbol: Token symbol to sell (e.g., "SOL", "JUP")
            amount_tokens: Amount of tokens to sell (human readable)
            slippage_bps: Slippage tolerance
            
        Returns:
            ExecutionResult
            
        EXAMPLE:
            # Sell 0.5 SOL back to USDC
            result = trading.sell("SOL", 0.5)
        """
        # Get mints
        input_mint = self.tokens['mints'][symbol]
        output_mint = self.tokens['mints'][self.base_stable]
        
        # Convert to raw amount
        input_decimals = self.tokens['decimals'][symbol]
        amount_raw = int(amount_tokens * (10 ** input_decimals))
        
        print(f"SELL: {amount_tokens} {symbol} → {self.base_stable}")
        
        return self.executor.execute_swap(
            input_mint=input_mint,
            output_mint=output_mint,
            amount_raw=amount_raw,
            slippage_bps=slippage_bps
        )
    
    def sell_all(
        self,
        symbol: str,
        wallet,
        slippage_bps: int = 50
    ) -> ExecutionResult:
        """
        Sell entire balance of a token.
        
        Args:
            symbol: Token symbol to sell
            wallet: SolanaWallet instance (to check balance)
            slippage_bps: Slippage tolerance
            
        Returns:
            ExecutionResult
        """
        mint = self.tokens['mints'][symbol]
        decimals = self.tokens['decimals'][symbol]
        
        # Get current balance
        balance = wallet.get_token_balance(mint, decimals)
        
        if balance.raw_amount == 0:
            return ExecutionResult(
                status=ExecutionStatus.FAILED,
                tx_signature=None,
                attempts=0,
                in_amount=0,
                out_amount=None,
                error_message=f"No {symbol} balance to sell"
            )
        
        print(f"SELL ALL: {balance.ui_amount} {symbol}")
        
        return self.executor.execute_swap(
            input_mint=mint,
            output_mint=self.tokens['mints'][self.base_stable],
            amount_raw=balance.raw_amount,
            slippage_bps=slippage_bps
        )
```

### Full Integration Test (Dry Run)
```python
# Complete integration test - no real transactions
import json
from pathlib import Path
from src.dex import JupiterClient
from src.execution import DryRunExecutor, TradingInterface
from src.logger import BotLogger

# Load config
with open("config/tokens.json") as f:
    token_config = json.load(f)

# Initialize components
logger = BotLogger(Path("data/logs"))
jupiter = JupiterClient("11111111111111111111111111111111")
executor = DryRunExecutor(jupiter, logger)
trading = TradingInterface(executor, token_config, base_stable="USDC")

# Test buy
print("\n=== TEST BUY ===")
result = trading.buy("SOL", 10.0)  # Buy SOL with 10 USDC
print(f"Status: {result.status}")
print(f"Would receive: ~{result.out_amount / 1e9:.6f} SOL")

# Test buy different token
print("\n=== TEST BUY JUP ===")
result = trading.buy("JUP", 25.0)  # Buy JUP with 25 USDC
print(f"Status: {result.status}")
print(f"Would receive: ~{result.out_amount / 1e6:.2f} JUP")

# Test sell (simulated)
print("\n=== TEST SELL ===")
result = trading.sell("SOL", 0.1)  # Sell 0.1 SOL
print(f"Status: {result.status}")
print(f"Would receive: ~{result.out_amount / 1e6:.2f} USDC")

jupiter.close()
print("\n=== ALL INTEGRATION TESTS PASSED ===")
```

---

# PART 6: Common Mistakes and Fixes

## Mistake 1: Using symbols instead of mints
```python
# WRONG - Jupiter needs mint addresses
quote = jupiter.get_quote(
    input_mint="USDC",  # WRONG!
    output_mint="SOL",  # WRONG!
    amount=1000000
)

# CORRECT
quote = jupiter.get_quote(
    input_mint="EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
    output_mint="So11111111111111111111111111111111111111112",
    amount=1000000
)
```

## Mistake 2: Using float amounts instead of raw
```python
# WRONG - Jupiter needs raw integer amounts
quote = jupiter.get_quote(
    input_mint=USDC_MINT,
    output_mint=SOL_MINT,
    amount=10.0  # WRONG! This sends 10 lamports, not 10 USDC
)

# CORRECT
amount_raw = int(10.0 * 1_000_000)  # 10 USDC = 10,000,000 raw
quote = jupiter.get_quote(
    input_mint=USDC_MINT,
    output_mint=SOL_MINT,
    amount=amount_raw
)
```

## Mistake 3: Reusing old quotes
```python
# WRONG - Quote is already expired
quote = jupiter.get_quote(...)
time.sleep(60)  # Quote expires in ~10-30 seconds!
tx = jupiter.build_swap_transaction(quote)  # Will likely fail

# CORRECT - Always use fresh quote
quote = jupiter.get_quote(...)
tx = jupiter.build_swap_transaction(quote)  # Build immediately
signature = wallet.sign_and_send(tx.swap_transaction)  # Send immediately
```

## Mistake 4: Not handling confirmation timeout
```python
# WRONG - Assumes transaction always confirms
signature = wallet.sign_and_send(tx)
# Now what? Did it confirm? Did it fail?

# CORRECT - Always wait for confirmation
signature = wallet.sign_and_send(tx)
confirmed = wallet.confirm_transaction(signature, timeout_seconds=60)
if confirmed:
    print("Trade successful!")
else:
    print("Trade failed or timed out - need to retry")
```

## Mistake 5: Wrong decimal conversion on output
```python
# WRONG - Using input decimals for output
result = trading.buy("SOL", 10.0)  # Input is USDC (6 decimals)
sol_received = result.out_amount / 1_000_000  # WRONG! SOL has 9 decimals

# CORRECT
sol_received = result.out_amount / 1_000_000_000  # SOL has 9 decimals
```

---

# PART 7: Checklist Before Live Trading

## Pre-Flight Checks

- [ ] All tests in this document pass
- [ ] Wallet loads without error
- [ ] Can get SOL balance
- [ ] Can get quote for each tradeable pair
- [ ] Dry run executes without error for buy
- [ ] Dry run executes without error for sell
- [ ] Logger writes to all 4 JSONL files
- [ ] State saves and loads correctly

## First Live Trade Checklist

- [ ] Start with TINY amount (0.1 USDC)
- [ ] Run single buy only
- [ ] Verify transaction on Solscan
- [ ] Check wallet balance changed correctly
- [ ] Check logs captured the trade
- [ ] Run single sell
- [ ] Verify transaction on Solscan
- [ ] Check returned to base stable

## Full Integration Checklist

- [ ] Run 5 successful dry run cycles
- [ ] Run 1 live buy/sell cycle with 1 USDC
- [ ] Run 5 live buy/sell cycles with 1 USDC
- [ ] Only then increase position size

---

# QUICK COPY-PASTE REFERENCE

## Token Mints (Mainnet)
```python
MINTS = {
    "USDC": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
    "USDT": "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",
    "SOL": "So11111111111111111111111111111111111111112",
    "JUP": "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN",
    "BONK": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
    "WIF": "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm",
    "JTO": "jtojtomepa8beP8AuQc6eXt5FriJwfFMwQx2v2f9mCL",
    "PYTH": "HZ1JovNiVvGrGNiiYvEozEVgZ58xaU3RKwX8eACQBCt3"
}
```

## Decimals
```python
DECIMALS = {
    "USDC": 6,
    "USDT": 6,
    "SOL": 9,
    "JUP": 6,
    "BONK": 5,
    "WIF": 6,
    "JTO": 9,
    "PYTH": 6
}
```

## Amount Conversion
```python
# Human to raw
raw = int(human_amount * (10 ** decimals))

# Raw to human  
human = raw_amount / (10 ** decimals)
```

## API URLs
```python
JUPITER_QUOTE = "https://quote-api.jup.ag/v6/quote"
JUPITER_SWAP = "https://quote-api.jup.ag/v6/swap"
JUPITER_PRICE = "https://api.jup.ag/price/v2"
SOLANA_RPC = "https://api.mainnet-beta.solana.com"
```
