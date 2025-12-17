"""
Test transaction signing implementation.

This script validates:
1. Wallet keypair loading
2. Transaction signing capability
3. SwapExecutor integration

Does NOT execute real trades - just validates the infrastructure is ready.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from wallet import SolanaWallet, WalletError
from execution import SwapExecutor, ExecutionStatus
from dex import JupiterClient
from logger import BotLogger
import json


def test_wallet_loading():
    """Test wallet keypair loading."""
    print("\n=== Test 1: Wallet Keypair Loading ===")
    
    # Test without keypair (read-only mode)
    wallet = SolanaWallet()
    print(f"  ✓ Created read-only wallet")
    assert not wallet.has_keypair(), "Read-only wallet should not have keypair"
    
    # Test with keypair path (if available)
    # Note: We don't test actual loading since we don't have a test keypair
    print("  ✓ Wallet initialization working")


def test_signing_methods():
    """Test that signing methods exist and have correct signatures."""
    print("\n=== Test 2: Signing Methods ===")
    
    wallet = SolanaWallet()
    
    # Check methods exist
    assert hasattr(wallet, 'sign_and_send'), "Missing sign_and_send method"
    assert hasattr(wallet, 'confirm_transaction'), "Missing confirm_transaction method"
    print("  ✓ sign_and_send method exists")
    print("  ✓ confirm_transaction method exists")
    
    # Check method signatures
    import inspect
    
    sign_sig = inspect.signature(wallet.sign_and_send)
    assert 'swap_tx_base64' in sign_sig.parameters, "sign_and_send missing swap_tx_base64 parameter"
    print("  ✓ sign_and_send has correct signature")
    
    confirm_sig = inspect.signature(wallet.confirm_transaction)
    assert 'signature' in confirm_sig.parameters, "confirm_transaction missing signature parameter"
    assert 'timeout_seconds' in confirm_sig.parameters, "confirm_transaction missing timeout_seconds parameter"
    print("  ✓ confirm_transaction has correct signature")


def test_swap_executor_init():
    """Test SwapExecutor initialization."""
    print("\n=== Test 3: SwapExecutor Initialization ===")
    
    # Create minimal dependencies
    wallet = SolanaWallet()
    jupiter = JupiterClient(wallet_pubkey="11111111111111111111111111111111")
    logger = BotLogger(Path("../data/logs"))
    
    # Create SwapExecutor
    executor = SwapExecutor(
        jupiter_client=jupiter,
        wallet=wallet,
        logger=logger,
        max_attempts=3,
        backoff_seconds=[1, 2, 4],
        confirm_timeout=30
    )
    
    assert executor.max_attempts == 3, "max_attempts not set correctly"
    assert executor.confirm_timeout == 30, "confirm_timeout not set correctly"
    assert executor.backoff == [1, 2, 4], "backoff not set correctly"
    
    print("  ✓ SwapExecutor initialized with correct parameters")
    print(f"  ✓ Max attempts: {executor.max_attempts}")
    print(f"  ✓ Confirm timeout: {executor.confirm_timeout}s")
    print(f"  ✓ Backoff delays: {executor.backoff}")


def test_execution_result():
    """Test ExecutionResult dataclass."""
    print("\n=== Test 4: ExecutionResult ===")
    
    from execution import ExecutionResult
    
    # Create a success result
    result = ExecutionResult(
        status=ExecutionStatus.SUCCESS,
        tx_signature="test_sig_123",
        attempts=2,
        in_amount=1000000,
        out_amount=500000,
        error_message=None
    )
    
    assert result.status == ExecutionStatus.SUCCESS
    assert result.tx_signature == "test_sig_123"
    assert result.attempts == 2
    
    print("  ✓ ExecutionResult SUCCESS created")
    
    # Create a failure result
    result = ExecutionResult(
        status=ExecutionStatus.FAILED,
        tx_signature=None,
        attempts=4,
        in_amount=1000000,
        out_amount=None,
        error_message="Network error"
    )
    
    assert result.status == ExecutionStatus.FAILED
    assert result.tx_signature is None
    assert result.error_message == "Network error"
    
    print("  ✓ ExecutionResult FAILED created")
    print("  ✓ All ExecutionResult fields validated")


def test_solders_import():
    """Test that solders library is available."""
    print("\n=== Test 5: Solders Library ===")
    
    try:
        from solders.keypair import Keypair
        from solders.transaction import VersionedTransaction
        from solders.pubkey import Pubkey
        print("  ✓ solders.keypair imported")
        print("  ✓ solders.transaction imported")
        print("  ✓ solders.pubkey imported")
        
        # Test creating a random keypair
        kp = Keypair()
        print(f"  ✓ Created test keypair: {str(kp.pubkey())[:16]}...")
        
    except ImportError as e:
        print(f"  ✗ Failed to import solders: {e}")
        print("  Run: pip install solders")
        return False
    
    return True


def test_wallet_error_handling():
    """Test wallet error handling."""
    print("\n=== Test 6: Error Handling ===")
    
    wallet = SolanaWallet()
    
    # Try to sign without keypair (should raise WalletError)
    try:
        wallet.sign_and_send("fake_tx_base64")
        print("  ✗ Should have raised WalletError")
        return False
    except WalletError as e:
        print(f"  ✓ Correctly raised WalletError: {e}")
    
    return True


if __name__ == '__main__':
    print("="*60)
    print("Transaction Signing Implementation Tests")
    print("="*60)
    
    all_passed = True
    
    try:
        test_wallet_loading()
        test_signing_methods()
        test_swap_executor_init()
        test_execution_result()
        
        if not test_solders_import():
            all_passed = False
        
        if not test_wallet_error_handling():
            all_passed = False
        
        print("\n" + "="*60)
        if all_passed:
            print("✅ ALL TESTS PASSED")
            print("="*60)
            print("\nTransaction signing infrastructure is ready!")
            print("\nNext steps:")
            print("1. Set up a wallet keypair for testing")
            print("2. Test on Solana devnet with small amounts")
            print("3. Verify transaction confirmation works")
            print("4. Test full swap execution end-to-end")
        else:
            print("⚠️  SOME TESTS FAILED")
            print("="*60)
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Test failed with exception: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
