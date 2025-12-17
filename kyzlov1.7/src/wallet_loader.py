"""
Wallet loader utility - handles loading keypair from environment variable or file.
"""
import os
from pathlib import Path
from typing import Optional, Tuple
from glob import glob


def find_keypair_file(directory: Path = None) -> Optional[Path]:
    """
    Find a keypair JSON file in the specified directory.
    Looks for any file ending with 'keypair.json'.
    
    Args:
        directory: Directory to search (default: current directory)
        
    Returns:
        Path to keypair file or None if not found
    """
    if directory is None:
        directory = Path.cwd()
    
    # Search for *keypair.json files
    pattern = str(directory / "*keypair.json")
    matches = glob(pattern)
    
    if matches:
        return Path(matches[0])  # Return first match
    
    # Also check in config directory
    config_dir = directory / "config"
    if config_dir.exists():
        pattern = str(config_dir / "*keypair.json")
        matches = glob(pattern)
        if matches:
            return Path(matches[0])
    
    return None


def load_wallet_config(settings: dict, root_dir: Path = None) -> Tuple[Optional[Path], Optional[str]]:
    """
    Load wallet configuration from settings and environment.
    
    Priority order:
    1. SOLANA_KEYPAIR_PATH environment variable
    2. bot_identity.keypair_path in settings
    3. Auto-discover *keypair.json in root directory
    4. bot_identity.wallet_pubkey in settings (read-only mode)
    
    Args:
        settings: Bot settings dictionary
        root_dir: Root directory for auto-discovery (default: current directory)
        
    Returns:
        Tuple of (keypair_path, wallet_pubkey)
        - If keypair_path is set, it will be used for signing
        - If only wallet_pubkey is set, wallet will be read-only
    """
    if root_dir is None:
        root_dir = Path.cwd()
    
    keypair_path = None
    wallet_pubkey = None
    
    # 1. Check environment variable
    env_keypair = os.environ.get('SOLANA_KEYPAIR_PATH')
    if env_keypair:
        path = Path(env_keypair).expanduser().resolve()
        if path.exists() and path.name.endswith('keypair.json'):
            keypair_path = path
            print(f"Using keypair from environment: {keypair_path}")
            return keypair_path, None
        else:
            print(f"Warning: SOLANA_KEYPAIR_PATH set but file not found or invalid: {env_keypair}")
    
    # 2. Check settings for keypair_path
    bot_identity = settings.get('bot_identity', {})
    settings_keypair = bot_identity.get('keypair_path', '').strip()
    if settings_keypair:
        path = Path(settings_keypair).expanduser().resolve()
        if path.exists():
            keypair_path = path
            print(f"Using keypair from settings: {keypair_path}")
            return keypair_path, None
        else:
            print(f"Warning: keypair_path in settings not found: {path}")
    
    # 3. Auto-discover keypair file
    discovered = find_keypair_file(root_dir)
    if discovered:
        keypair_path = discovered
        print(f"Auto-discovered keypair: {keypair_path}")
        return keypair_path, None
    
    # 4. Fall back to wallet_pubkey (read-only mode)
    if 'wallet_pubkey' in bot_identity:
        wallet_pubkey = bot_identity['wallet_pubkey']
        print(f"Using read-only mode with pubkey: {wallet_pubkey[:8]}...")
        return None, wallet_pubkey
    
    print("Warning: No wallet configuration found. Set SOLANA_KEYPAIR_PATH, add keypair_path to settings, or place a *keypair.json file in the project root.")
    return None, None


def format_wallet_info(keypair_path: Optional[Path], pubkey: Optional[str]) -> str:
    """Format wallet info for display."""
    if keypair_path:
        return f"Keypair: {keypair_path.name} (signing enabled)"
    elif pubkey:
        return f"Pubkey: {pubkey[:8]}...{pubkey[-8:]} (read-only)"
    else:
        return "No wallet configured"
