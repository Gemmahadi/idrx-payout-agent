"""Live integration tests (need internet: Textile API + Celo RPC).

Run: venv/bin/python -m unittest tests.test_preview_live -v
These hit the real Textile preview endpoint and the Forno RPC — they
only READ (preview quote, price levels, token decimals, wallet
balances). No signing, no transactions.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent.config import AGENT_WALLET, IDRX, USDT  # noqa: E402
from agent.erc8004 import _rpc, register_calldata  # noqa: E402
from agent.textile import TextileClient  # noqa: E402


class TestLivePreview(unittest.TestCase):
    def test_preview_10_usdt(self):
        client = TextileClient()
        data = client.preview("10000000")  # 10 USDT
        self.assertEqual(data.get("status"), "preview")
        buy = int(data["buyAmount"])
        self.assertGreater(buy, 0)
        # Sanity: 10 USDT should buy roughly Rp150k-200k of IDRX
        # (IDRX has 2 decimals, so whole IDR = buy / 100).
        self.assertGreater(buy / 100, 100_000)
        self.assertLess(buy / 100, 250_000)

    def test_corridor_listed(self):
        client = TextileClient()
        pair = client.corridor()
        self.assertIsNotNone(pair, "USDT->IDRX corridor not listed")
        self.assertEqual(pair["sellDecimals"], 6)
        self.assertEqual(pair["buyDecimals"], 2)
        self.assertLessEqual(int(pair["minSellAmount"]), 1_000_000)

    def test_token_decimals_onchain(self):
        def decimals(token):
            res = _rpc(
                "eth_call",
                [{"to": token, "data": "0x313ce567"}, "latest"],
            )
            return int(res, 16)

        self.assertEqual(decimals(USDT), 6)
        self.assertEqual(decimals(IDRX), 2)

    def test_register_calldata_shape(self):
        uri = "https://gemmaworks.web.id/idrx-payout-agent/agent.json"
        data = register_calldata(uri)
        raw = bytes.fromhex(data[2:])
        # selector (4) + offset (32) + length (32) + data padded to 32B words
        import math

        expected = 4 + 32 + 32 + math.ceil(len(uri.encode()) / 32) * 32
        self.assertEqual(len(raw), expected)
        # The URI bytes are at the tail, followed only by zero padding
        # (ABI encoding pads strings to a 32-byte boundary).
        idx = raw.find(uri.encode())
        self.assertGreater(idx, 0)
        self.assertTrue(all(b == 0 for b in raw[idx + len(uri.encode()) :]))

    def test_agent_wallet_funding_state(self):
        # Informational: prints the current funding state; never fails.
        bal = int(_rpc("eth_getBalance", [AGENT_WALLET, "latest"]), 16)
        print(f"\nagent CELO balance: {bal / 1e18}")
        print(f"agent nonce: {int(_rpc('eth_getTransactionCount', [AGENT_WALLET, 'latest']), 16)}")


if __name__ == "__main__":
    unittest.main()
