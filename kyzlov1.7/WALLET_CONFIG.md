# Wallet Configuration Guide

## Overview

The bot supports multiple ways to configure your Solana wallet for trading:

1. **Environment Variable** (Recommended for production)
2. **Settings File**
3. **Auto-Discovery** (Convenient for development)
4. **Read-Only Mode** (For testing/monitoring)

---

## Configuration Methods

### Method 1: Environment Variable (Recommended)

Set the `SOLANA_KEYPAIR_PATH` environment variable to point to your keypair file:

**Windows PowerShell:**
```powershell
$env:SOLANA_KEYPAIR_PATH = "C:\Users\YourName\.config\solana\my-keypair.json"
python -m src.cli --dry-run
```

**Windows CMD:**
```cmd
set SOLANA_KEYPAIR_PATH=C:\Users\YourName\.config\solana\my-keypair.json
python -m src.cli --dry-run
```

**Linux/Mac:**
```bash
export SOLANA_KEYPAIR_PATH=~/.config/solana/my-keypair.json
python -m src.cli --dry-run
```

### Method 2: Settings File

Edit `config/settings.json` and add your keypair path:

```json
{
  "bot_identity": {
    "wallet_name": "my_wallet",
    "base_stable": "USDC",
    "keypair_path": "/path/to/your-keypair.json",
    "wallet_pubkey": ""
  },
  ...
}
```

### Method 3: Auto-Discovery

Simply place any file ending with `keypair.json` in your project root or `config/` directory:

```
kyzlov1.7/
├── my-wallet-keypair.json    ← Will be auto-discovered
├── config/
│   ├── trading-keypair.json  ← Also checked here
│   └── settings.json
└── src/
```

The bot will automatically find and use the first `*keypair.json` file it finds.

### Method 4: Read-Only Mode

For testing or monitoring without signing transactions, just provide the public key:

```json
{
  "bot_identity": {
    "wallet_name": "readonly",
    "base_stable": "USDC",
    "keypair_path": "",
    "wallet_pubkey": "YourPublicKeyHere..."
  }
}
```

---

## Priority Order

The bot checks in this order (first match wins):

1. `SOLANA_KEYPAIR_PATH` environment variable
2. `bot_identity.keypair_path` in settings.json
3. Auto-discovered `*keypair.json` file in project root
4. Auto-discovered `*keypair.json` file in config/ directory
5. `bot_identity.wallet_pubkey` in settings.json (read-only)

---

## Keypair File Format

Your keypair JSON file should be a Solana standard keypair format (64-byte array):

```json
[123,45,67,89,...]  // 64 numbers total
```

This is the same format used by:
- Solana CLI (`solana-keygen new`)
- Phantom wallet exports
- Solflare wallet exports

---

## Security Best Practices

### ✅ DO:
- Keep keypair files outside the git repository
- Use environment variables in production
- Set restrictive file permissions (chmod 600 on Linux/Mac)
- Use different wallets for testing vs production
- Store large funds in a separate cold wallet

### ❌ DON'T:
- Commit keypair files to git
- Share keypair files
- Use your main wallet for testing
- Store keypairs in publicly accessible locations

---

## Testing Your Configuration

Run this command to verify your wallet is loaded correctly:

```powershell
python -c "from src.wallet_loader import load_wallet_config; from pathlib import Path; import json; settings = json.load(open('config/settings.json')); kp, pk = load_wallet_config(settings, Path.cwd()); print(f'Keypair: {kp}'); print(f'Pubkey: {pk}')"
```

Expected output:
```
Using keypair from environment: C:\path\to\your-keypair.json
Keypair: C:\path\to\your-keypair.json
Pubkey: None
```

Or for read-only mode:
```
Using read-only mode with pubkey: YourPub...
Keypair: None
Pubkey: YourPublicKeyHere...
```

---

## Creating a New Keypair

If you don't have a Solana keypair yet:

### Using Solana CLI:
```bash
solana-keygen new --outfile ~/.config/solana/my-keypair.json
```

### Using Python (for testing only):
```python
# WARNING: Only for testing! Not cryptographically secure!
import json
from pathlib import Path

# Generate random keypair (simplified - use Solana CLI for real wallets)
import secrets
keypair = [secrets.randbelow(256) for _ in range(64)]

output_path = Path("test-keypair.json")
with open(output_path, 'w') as f:
    json.dump(keypair, f)

print(f"Test keypair created: {output_path}")
```

---

## Troubleshooting

### "No wallet configuration found"
- Check that your keypair file exists and ends with `keypair.json`
- Verify the path in settings.json or environment variable
- Check file permissions (you need read access)

### "Invalid keypair format"
- Ensure the JSON file is an array of exactly 64 numbers
- Verify the file isn't corrupted
- Try exporting a fresh keypair from your wallet

### "Warning: Using placeholder for dry-run mode"
- This is normal if you haven't configured a wallet yet
- The bot will run in simulation mode without real transactions
- Configure a wallet using one of the methods above when ready

---

## Example Configuration

**Development setup (auto-discovery):**
```
# Just drop a keypair file in the project:
kyzlov1.7/dev-keypair.json

# Run the bot:
python -m src.cli --dry-run --one-shot
```

**Production setup (environment variable):**
```powershell
# Set once in your PowerShell profile or deployment script:
$env:SOLANA_KEYPAIR_PATH = "C:\secure\location\prod-keypair.json"

# Run the bot:
python -m src.cli
```

**Testing setup (read-only):**
```json
// config/settings.json
{
  "bot_identity": {
    "wallet_pubkey": "11111111111111111111111111111111111111111111"
  }
}
```

---

## Next Steps

After configuring your wallet:

1. **Verify Configuration**: Run the test command above
2. **Test with Dry-Run**: Use `--dry-run` flag to simulate trades
3. **Fund Your Wallet**: Add SOL for gas + tokens for trading
4. **Start Small**: Begin with minimal position sizes
5. **Monitor Carefully**: Watch logs and state files

For live trading setup, see [LIVE_TRADING.md](LIVE_TRADING.md) (coming soon).
