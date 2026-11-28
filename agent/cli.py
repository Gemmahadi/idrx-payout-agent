"""CLI for the IDRX Payout Agent. Read-only / dry-run only.

This CLI never signs or broadcasts anything. It fetches live quotes,
builds challenges and raw transactions, and writes them to out/ for
the operator to execute in their own session (see EXECUTION.md).

Usage (from the project root, venv active):
  python -m agent.cli preview 10        # live indicative quote, 10 USDT -> IDRX
  python -m agent.cli levels            # corridor price ladder
  python -m agent.cli challenge         # TakerControl challenge to sign
  python -m agent.cli register-tx       # raw ERC-8004 register tx -> out/
  python -m agent.cli plan 10           # full payout plan (dry-run) -> out/
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent import erc8004, payout  # noqa: E402
from agent.config import AGENT_JSON_URL, AGENT_WALLET  # noqa: E402
from agent.textile import TextileClient, taker_control_challenge  # noqa: E402


def _print(obj):
    print(json.dumps(obj, indent=2))


def main(argv=None):
    parser = argparse.ArgumentParser(description="IDRX Payout Agent CLI (dry-run)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("preview", help="live indicative quote USDT -> IDRX")
    p.add_argument("usdt", type=float, help="whole USDT to sell")

    sub.add_parser("levels", help="corridor price ladder (chain 42220)")
    sub.add_parser("challenge", help="TakerControl challenge for the operator to sign")

    p = sub.add_parser("register-tx", help="raw ERC-8004 register tx -> out/")
    p.add_argument("--uri", default=AGENT_JSON_URL, help="agentURI (default: live agent.json)")

    p = sub.add_parser("plan", help="plan one payout (dry-run) -> out/")
    p.add_argument("usdt", type=float, help="whole USDT to sell")
    p.add_argument("--recipient", default=None, help="freelancer wallet (default: placeholder)")

    args = parser.parse_args(argv)

    if args.cmd == "preview":
        client = TextileClient()
        data = client.preview(str(payout.usdt_to_base(args.usdt)))
        _print(
            {
                "sellUSDT": args.usdt,
                "status": data.get("status"),
                "buyIDRX": payout.idrx_base_to_whole(int(data["buyAmount"])),
                "buyAmountBase": data.get("buyAmount"),
                "feeBase": data.get("feeAmount"),
                "takerPays": data.get("takerPays"),
                "rateRay": data.get("rateRay"),
            }
        )
    elif args.cmd == "levels":
        client = TextileClient()
        pair = client.corridor()
        _print(pair or {"error": "USDT->IDRX corridor not listed"})
    elif args.cmd == "challenge":
        _print(taker_control_challenge(AGENT_WALLET))
    elif args.cmd == "register-tx":
        tx = erc8004.build_register_tx(args.uri)
        os.makedirs(payout.OUT_DIR, exist_ok=True)
        path = os.path.join(payout.OUT_DIR, "register-tx.json")
        with open(path, "w") as f:
            json.dump(tx, f, indent=2)
        _print({**tx, "writtenTo": path})
    elif args.cmd == "plan":
        plan = payout.plan_payout(
            args.usdt, recipient=args.recipient or payout.RECIPIENT
        )
        _print(
            {
                "sellUSDT": plan["usdtAmount"],
                "buyIDRX": plan["idrxOutWhole"],
                "recipient": plan["recipient"],
                "recipientNote": plan["recipientNote"],
                "writtenTo": os.path.join(payout.OUT_DIR, "plan.json"),
            }
        )


if __name__ == "__main__":
    main()
