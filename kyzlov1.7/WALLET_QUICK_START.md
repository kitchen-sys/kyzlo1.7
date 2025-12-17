# Wallet Setup Quick Reference

## 🚀 Quickest Setup (Development)

Just place your keypair file in the project root with any name ending in `keypair.json`:

```
kyzlov1.7/
├── my-wallet-keypair.json    ← Put your keypair here
├── src/
└── config/
```

Then run:
```powershell
python -m src.cli --dry-run --one-shot
```

## 🔐 Production Setup (Recommended)

**PowerShell:**
```powershell
# Set environment variable (persists for session)
$env:SOLANA_KEYPAIR_PATH = "C:\path\to\your-keypair.json"

# Run bot
python -m src.cli
```

**Add to PowerShell profile for permanent setting:**
```powershell
# Edit profile
notepad $PROFILE

# Add this line:
$env:SOLANA_KEYPAIR_PATH = "C:\secure\location\prod-keypair.json"
```

## 📋 Test Your Configuration

```powershell
# Run wallet configuration test
python scripts/test_wallet_config.py
```

## 🔍 Configuration Priority

1. `$env:SOLANA_KEYPAIR_PATH` ← **Highest priority**
2. `config/settings.json` → `bot_identity.keypair_path`
3. Auto-discover `*keypair.json` in project root
4. Auto-discover `*keypair.json` in config/
5. `config/settings.json` → `bot_identity.wallet_pubkey` (read-only)

## 📝 Example Keypair Names (All Valid)

Any filename ending in `keypair.json` works:
- `keypair.json`
- `my-wallet-keypair.json`
- `trading-bot-keypair.json`
- `dev-keypair.json`
- `mainnet-keypair.json`

## ⚠️ Security Checklist

- [ ] Never commit keypair files to git
- [ ] Use different wallets for dev/test/prod
- [ ] Keep keypairs outside the project directory in production
- [ ] Use environment variables for sensitive paths
- [ ] Test with small amounts first

## 🧪 Dry-Run Mode (No Wallet Needed)

```powershell
# Run without any wallet configured (simulation only)
python -m src.cli --dry-run --one-shot
```

## 📚 Full Documentation

See [WALLET_CONFIG.md](WALLET_CONFIG.md) for complete details.
