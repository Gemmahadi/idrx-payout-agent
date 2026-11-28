"""Payout flow orchestration (dry-run by default).

Flow for one payout:
  1. Preview the USDt -> IDRX price on Textile (no auth).
  2. Request a firm quote (needs a TakerControl signature by the agent
     wallet — the operator signs the challenge; see textile.py).
  3. Approve `takerPays` of USDt to the quote reactor (USDT-style:
     reset a non-zero allowance to zero first).
  4. Send the swap transaction (Textile's transactions.swap) with the
     attribution suffix appended to its data.
  5. Report the tx hash to Textile (/rfq/{id}/submit) and poll status.
  6. Transfer the received IDRX to the freelancer (ERC-20 transfer,
     attribution suffix appended).

This module prepares every step as data. NOTHING here signs or
broadcasts: `plan_payout()` writes the plan + raw transactions to
out/ for the operator, and `execute_plan()` only runs when the
operator injects a signer object (their key, their session).
"""
import json
import os

from eth_abi import encode as abi_encode

from . import attribution
from .config import (
    AGENT_WALLET,
    CHAIN_ID,
    IDRX,
    IDRX_DECIMALS,
    MAX_USDT_PER_DAY,
    MAX_USDT_PER_PAYOUT,
    MIN_USDT_PER_PAYOUT,
    RECIPIENT,
    RECIPIENT_PLACEHOLDER,
    USDT,
    USDT_DECIMALS,
)
from .textile import TextileClient, taker_control_challenge

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "out")

APPROVE_SELECTOR = bytes.fromhex("095ea7b3")
TRANSFER_SELECTOR = bytes.fromhex("a9059cbb")


def usdt_to_base(whole_usdt):
    """Whole USDt -> atomic units (6 decimals)."""
    return int(whole_usdt * (10 ** USDT_DECIMALS))


def idrx_base_to_whole(raw):
    """IDRX atomic units (2 decimals) -> whole IDR."""
    return raw / (10 ** IDRX_DECIMALS)


def approve_calldata(spender, amount_base):
    """ERC-20 approve(spender, amount) calldata (UNTAGGED — per Textile)."""
    return "0x" + (
        APPROVE_SELECTOR + abi_encode(["address", "uint256"], [spender, amount_base])
    ).hex()


def transfer_calldata(to, amount_base, tag=True):
    """ERC-20 transfer(to, amount) calldata, attribution-tagged by default."""
    data = "0x" + (
        TRANSFER_SELECTOR + abi_encode(["address", "uint256"], [to, amount_base])
    ).hex()
    return attribution.tag_data(data) if tag else data


def build_transfer_tx(to, amount_base, from_address=AGENT_WALLET, tag=True):
    """Raw (unsigned) IDRX transfer transaction, ready for the operator."""
    return {
        "from": from_address,
        "to": IDRX,
        "data": transfer_calldata(to, amount_base, tag=tag),
        "value": 0,
        "chainId": CHAIN_ID,
        "gas": 120_000,  # conservative for a tagged ERC-20 transfer
        "note": "IDRX payout transfer. Attribution suffix appended."
        if tag
        else "IDRX payout transfer.",
    }


def plan_payout(usdt_amount, recipient=RECIPIENT, client=None):
    """Plan one payout. Dry-run: no signing, no broadcasting.

    Returns a plan dict and writes plan.json + the request body +
    challenge into out/. The firm quote + on-chain steps need the
    operator: sign the challenge, call request_firm_quote with the
    proof, then execute the approval / swap / payout transactions.
    """
    if usdt_amount < MIN_USDT_PER_PAYOUT:
        raise ValueError(f"amount below minimum {MIN_USDT_PER_PAYOUT} USDT")
    if usdt_amount > MAX_USDT_PER_PAYOUT:
        raise ValueError(
            f"amount above per-payout cap {MAX_USDT_PER_PAYOUT} USDT"
        )
    if recipient.lower() == RECIPIENT_PLACEHOLDER.lower():
        recipient_note = (
            "PLACEHOLDER recipient (zero address) — a live payout to this "
            "address is refused. Set IDRX_RECIPIENT to a real freelancer "
            "wallet outside the team before executing."
        )
    else:
        recipient_note = "Real recipient supplied."

    client = client or TextileClient()
    sell_base = usdt_to_base(usdt_amount)
    preview = client.preview(str(sell_base))
    if preview.get("status") != "preview":
        raise RuntimeError(f"Textile preview failed: {preview!r}")
    buy_base = int(preview["buyAmount"])
    plan = {
        "agentWallet": AGENT_WALLET,
        "recipient": recipient,
        "recipientNote": recipient_note,
        "usdtAmount": usdt_amount,
        "sellAmountBase": str(sell_base),
        "preview": preview,
        "idrxOutWhole": idrx_base_to_whole(buy_base),
        "idrxOutBase": str(buy_base),
        "feeBase": preview.get("feeAmount"),
        "rateRay": preview.get("rateRay"),
        "nextSteps": [
            "1. Operator signs the TakerControl challenge "
            "(out/challenge.json) with the agent wallet key.",
            "2. Call request_firm_quote with the takerProof; store "
            "claimToken + transactions.",
            "3. Send approval tx (Textile transactions.approval) — "
            "reset USDT allowance to 0 first if non-zero.",
            "4. Send swap tx (Textile transactions.swap) with the "
            "attribution suffix appended to data.",
            "5. POST the swap tx hash to /rfq/{id}/submit, poll status.",
            "6. Send the IDRX transfer tx (out/payout-transfer-tx.json) "
            "to the recipient with the attribution suffix appended.",
        ],
        "challenge": taker_control_challenge(AGENT_WALLET),
        "firmQuoteRequestBody": {
            "chainId": CHAIN_ID,
            "sellToken": USDT,
            "buyToken": IDRX,
            "sellAmount": str(sell_base),
            "taker": AGENT_WALLET,
        },
    }
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "plan.json"), "w") as f:
        json.dump(plan, f, indent=2)
    with open(os.path.join(OUT_DIR, "challenge.json"), "w") as f:
        json.dump(plan["challenge"], f, indent=2)
    payout_tx = build_transfer_tx(recipient, buy_base)
    payout_tx["note"] += (
        " DRY-RUN: amounts come from the indicative preview; rebuild "
        "from the firm quote's buyAmount before executing."
        if recipient.lower() == RECIPIENT_PLACEHOLDER.lower()
        else " DRY-RUN: rebuild from the firm quote's buyAmount before executing."
    )
    with open(os.path.join(OUT_DIR, "payout-transfer-tx.json"), "w") as f:
        json.dump(payout_tx, f, indent=2)
    plan["payoutTransferTx"] = payout_tx
    return plan


def execute_plan(plan, signer, client=None, rpc_url=None):
    """Execute a planned payout with an operator-injected signer.

    `signer` must provide:
      - signer.address (str)
      - signer.sign_transaction(tx_dict) -> bytes (signed raw tx)
      - signer.send_raw_transaction(raw_bytes, rpc_url) -> tx hash str
    The signer is created in the OPERATOR session (their key, their
    machine). This function never sees a private key.
    """
    raise NotImplementedError(
        "Live execution runs in the operator session: import this module "
        "there, build the signer from the agent key, then call "
        "execute_plan(plan, signer). See EXECUTION.md."
    )
