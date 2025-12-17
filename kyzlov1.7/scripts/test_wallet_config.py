#!/usr/bin/env python3
"""
Test wallet configuration and loading.
Run: python scripts/test_wallet_config.py
"""
import sys
import json
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.wallet_loader import load_wallet_config, format_wallet_info, find_keypair_file
from src.wallet import SolanaWallet


def test_wallet_loading():
    """Test wallet configuration loading."""
    print("=" * 60)
    print("WALLET CONFIGURATION TEST")
    print("=" * 60)
    
    # Load settings
    settings_path = Path(__file__).parent.parent / 'config' / 'settings.json'
    if not settings_path.exists():
        print(f"ERROR: Settings file not found: {settings_path}")
        return False
    
    with open(settings_path) as f:
        settings = json.load(f)
    
    print(f"\nSettings loaded from: {settings_path}")
    
    # Test keypair discovery
    print("\n" + "=" * 60)
    print("STEP 1: Auto-Discovery Test")
    print("=" * 60)
    
    root_dir = Path(__file__).parent.parent
    discovered = find_keypair_file(root_dir)
    if discovered:
        print(f"✓ Found keypair file: {discovered}")
    else:
        print("○ No keypair file found (this is okay for testing)")
    
    # Test wallet config loading
    print("\n" + "=" * 60)
    print("STEP 2: Wallet Config Loading")
    print("=" * 60)
    
    keypair_path, wallet_pubkey = load_wallet_config(settings, root_dir)
    
    print(f"\nResult: {format_wallet_info(keypair_path, wallet_pubkey)}")
    
    if keypair_path:
        print(f"  Keypair path: {keypair_path}")
        print(f"  File exists: {keypair_path.exists()}")
        if keypair_path.exists():
            print(f"  File size: {keypair_path.stat().st_size} bytes")
    
    if wallet_pubkey:
        print(f"  Wallet pubkey: {wallet_pubkey}")
    
    # Test wallet initialization
    print("\n" + "=" * 60)
    print("STEP 3: Wallet Initialization")
    print("=" * 60)
    
    try:
        if keypair_path:
            wallet = SolanaWallet(keypair_path=keypair_path)
            print(f"✓ Wallet initialized with keypair")
            print(f"  Public key: {wallet.pubkey}")
            print(f"  Has signing capability: {wallet.has_keypair()}")
        elif wallet_pubkey:
            wallet = SolanaWallet()
            print(f"✓ Wallet initialized in read-only mode")
            print(f"  Public key: {wallet_pubkey}")
        else:
            print("○ No wallet configured - this is okay for dry-run mode")
            wallet = None
        
        if wallet:
            print("\n✓ Wallet ready for use")
        
    except Exception as e:
        print(f"\n✗ ERROR initializing wallet: {e}")
        return False
    
    # Summary
    print("\n" + "=" * 60)
    print("CONFIGURATION SUMMARY")
    print("=" * 60)
    
    print("\nConfiguration methods available:")
    print("  1. Environment variable: SOLANA_KEYPAIR_PATH")
    print("  2. Settings file: bot_identity.keypair_path")
    print("  3. Auto-discovery: *keypair.json in project root")
    print("  4. Read-only mode: bot_identity.wallet_pubkey")
    
    print("\nCurrent configuration:")
    if keypair_path:
        print(f"  ✓ Using keypair: {keypair_path.name}")
        print(f"  ✓ Signing enabled: YES")
    elif wallet_pubkey:
        print(f"  ✓ Using pubkey: {wallet_pubkey[:16]}...")
        print(f"  ○ Signing enabled: NO (read-only)")
    else:
        print(f"  ○ No wallet configured")
        print(f"  ○ Bot will use dry-run/simulation mode")
    
    print("\nTo configure a wallet:")
    print("  - Set $env:SOLANA_KEYPAIR_PATH = 'path\\to\\your-keypair.json'")
    print("  - Or place a *keypair.json file in the project root")
    print("  - Or edit config/settings.json")
    print("\nSee WALLET_CONFIG.md for detailed instructions.")
    
    print("\n" + "=" * 60)
    print("TEST COMPLETED SUCCESSFULLY")
    print("=" * 60)
    
    return True


if __name__ == '__main__':
    try:
        success = test_wallet_loading()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\nFATAL ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(2)
