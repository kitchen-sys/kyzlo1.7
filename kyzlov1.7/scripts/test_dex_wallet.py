from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

from dex import JupiterClient
from wallet import SolanaWallet


def test_price_and_rpc():
    j = JupiterClient('11111111111111111111111111111111')
    # This may return None if API unreachable
    price = j.get_price('So11111111111111111111111111111111111111112')
    print('SOL price (USDC):', price)
    j.close()

    w = SolanaWallet()
    try:
        bal = w.get_sol_balance('11111111111111111111111111111111')
        print('Balance call OK:', bal)
    except Exception as e:
        print('RPC call failed (may be network):', e)
    w.close()


if __name__ == '__main__':
    test_price_and_rpc()
