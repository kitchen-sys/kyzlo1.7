import httpx
import json
import os
import time
import base64
from pathlib import Path
from dataclasses import dataclass
from typing import Optional
import base58
from solders.keypair import Keypair
from solders.transaction import VersionedTransaction
from solders.pubkey import Pubkey


class WalletError(Exception):
    pass


@dataclass
class TokenBalance:
    mint: str
    symbol: str
    raw_amount: int
    ui_amount: float
    decimals: int


class SolanaWallet:
    def __init__(self, rpc_url: str = "https://api.mainnet-beta.solana.com", keypair_path: Optional[Path] = None):
        """
        Initialize Solana wallet.
        
        Args:
            rpc_url: Solana RPC endpoint
            keypair_path: Path to keypair JSON file (optional)
        """
        self.rpc_url = rpc_url
        self._client = httpx.Client(timeout=30)
        self._keypair: Optional[Keypair] = None
        self._pubkey: Optional[str] = None
        
        if keypair_path:
            self._load_keypair(keypair_path)
    
    def _load_keypair(self, path: Path) -> None:
        """Load keypair from JSON file using solders library."""
        try:
            with open(path, 'r') as f:
                data = json.load(f)
            
            # Keypair JSON is an array of 64 bytes
            if isinstance(data, list) and len(data) == 64:
                keypair_bytes = bytes(data)
                # Use solders to create keypair from bytes
                self._keypair = Keypair.from_bytes(keypair_bytes)
                # Get public key as base58 string
                self._pubkey = str(self._keypair.pubkey())
            else:
                raise WalletError("Invalid keypair format")
        except Exception as e:
            raise WalletError(f"Failed to load keypair from {path}: {e}")
    
    @property
    def pubkey(self) -> Optional[str]:
        """Get wallet public key."""
        return self._pubkey
    
    def has_keypair(self) -> bool:
        """Check if wallet has a loaded keypair for signing."""
        return self._keypair is not None

    def _rpc_call(self, method: str, params: list):
        payload = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        resp = self._client.post(self.rpc_url, json=payload, headers={"Content-Type": "application/json"})
        if resp.status_code != 200:
            raise WalletError(f"RPC error HTTP {resp.status_code}")
        data = resp.json()
        if 'error' in data:
            raise WalletError(f"RPC error: {data['error']}")
        return data.get('result')

    def get_sol_balance(self, pubkey: str) -> float:
        result = self._rpc_call('getBalance', [pubkey])
        lamports = result.get('value', 0)
        return lamports / 1_000_000_000

    def get_token_balance(self, owner_pubkey: str, mint: str, decimals: int) -> TokenBalance:
        # getTokenAccountsByOwner
        result = self._rpc_call(
            'getTokenAccountsByOwner',
            [owner_pubkey, {"mint": mint}, {"encoding": "jsonParsed"}]
        )
        total_raw = 0
        for acc in result.get('value', []):
            try:
                parsed = acc['account']['data']['parsed']['info']
                amt = int(parsed['tokenAmount']['amount'])
                total_raw += amt
            except Exception:
                continue
        return TokenBalance(mint=mint, symbol='', raw_amount=total_raw, ui_amount=total_raw / (10 ** decimals), decimals=decimals)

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
        if not self.has_keypair():
            raise WalletError("Cannot sign transaction: no keypair loaded")
        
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
        try:
            self._client.close()
        except Exception:
            pass
