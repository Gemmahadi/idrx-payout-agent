"""Textile FX v2 RFQ client (Celo mainnet, chain 42220).

Docs: https://docs.textilecredit.com/api/v2
  POST /v2/rfq/preview  — indicative price, no auth, no taker needed
  GET  /v2/rfq/levels   — per-pair price ladder, no auth
  POST /v2/rfq/request  — firm quote; keyless callers prove control of the
                          taker wallet with a short-lived TakerControl
                          signature (see taker_control_challenge).
                          Returns rfqId, claimToken, quote, transactions.
  POST /v2/rfq/{id}/submit — report the tx hash (X-Rfq-Claim header)
  GET  /v2/rfq/{id}     — status + settled amounts
  POST /v2/rfq/{id}/cancel — give a quote back

Amounts are strings in atomic (base) units. Rates are RAY-scaled (1e27).
USDT has 6 decimals, IDRX has 2 decimals (verified on-chain).

This module NEVER signs anything. `taker_control_challenge()` only builds
the challenge payload; the operator signs it in their own session and
passes the signature back to `request_firm_quote(..., taker_proof=...)`.
"""
import json
import os
import secrets
import time

from .config import CHAIN_ID, IDRX, TEXTILE_API, USDT
from .http import HttpError, request_json

PROOF_DOMAIN_NAME = "Textile Taker Control"
PROOF_DOMAIN_VERSION = "1"

# The Proof of Funds v2 text (accepted by Textile as an alternative to
# the EIP-712 TakerControl v1). Kept for reference; the agent defaults
# to the EIP-712 v1 challenge.
PROOF_OF_FUNDS_PURPOSE = (
    "Proves you control this wallet and its funds. "
    "Moves no funds and approves no transfer, trade or allowance."
)


class TextileError(Exception):
    """An error response from the Textile API (carries status + body)."""

    def __init__(self, status, body):
        self.status = status
        self.body = body
        super().__init__(f"Textile API HTTP {status}: {body!r}")


class ProofOfControlRequired(TextileError):
    """Raised when a firm quote needs a fresh takerProof signature.

    The exception carries the challenge the operator must sign:
    `challenge` is the dict from taker_control_challenge().
    """

    def __init__(self, body, challenge):
        super().__init__(401, body)
        self.challenge = challenge


def _post(url, payload, headers=None, timeout=75):
    try:
        _, body = request_json(url, method="POST", payload=payload,
                               headers=headers, timeout=timeout)
        return 200, body
    except HttpError as e:
        raise TextileError(e.status, e.body) from e


def _get(url, headers=None, timeout=30):
    try:
        _, body = request_json(url, method="GET", headers=headers, timeout=timeout)
        return 200, body
    except HttpError as e:
        raise TextileError(e.status, e.body) from e


def taker_control_challenge(taker, chain_id=CHAIN_ID):
    """Build the TakerControl challenge the taker wallet must sign.

    Returns a dict with everything the operator needs:
      - eip712: {domain, types, primaryType, message} for signTypedData
      - eip191_text: the same four fields rendered as text for
        personal_sign (valid 5 minutes instead of 60 seconds)
      - nonce / issuedAt: values to send back as takerProof
    The signature itself is NOT produced here — the operator signs in
    their own session and sends {nonce, issuedAt, signature} (plus
    "scheme": "eip191" for the text form) as takerProof.
    """
    nonce = "0x" + secrets.token_hex(32)
    issued_at = int(time.time() * 1000)  # Unix milliseconds
    message = {
        "taker": taker,
        "chainId": chain_id,
        "nonce": nonce,
        "issuedAt": issued_at,
    }
    eip191_text = "\n".join(
        [
            "Textile Taker Control",
            "Version: 1",
            "",
            "Sign to prove you control this wallet so Textile can request a firm",
            "quote for it. This does not approve any transfer, trade or allowance.",
            "",
            f"Wallet: {taker.lower()}",
            f"Chain: {chain_id}",
            f"Nonce: {nonce.lower()}",
            f"Issued at: {issued_at}",
        ]
    )
    return {
        "eip712": {
            "domain": {
                "name": PROOF_DOMAIN_NAME,
                "version": PROOF_DOMAIN_VERSION,
                "chainId": chain_id,
            },
            "types": {
                "TakerControl": [
                    {"name": "taker", "type": "address"},
                    {"name": "chainId", "type": "uint256"},
                    {"name": "nonce", "type": "bytes32"},
                    {"name": "issuedAt", "type": "uint256"},
                ]
            },
            "primaryType": "TakerControl",
            "message": message,
        },
        "eip191_text": eip191_text,
        "nonce": nonce,
        "issuedAt": issued_at,
        "taker": taker,
        "chainId": chain_id,
    }


class TextileClient:
    """Minimal client for the Textile FX v2 RFQ API."""

    def __init__(self, api_base=TEXTILE_API, chain_id=CHAIN_ID):
        self.api_base = api_base.rstrip("/")
        self.chain_id = chain_id

    def preview(self, sell_amount_base, sell_token=USDT, buy_token=IDRX):
        """Indicative price for an exact input size. No auth needed.

        sell_amount_base: string of atomic units, e.g. "1000000" = 1 USDT.
        Returns the `data` dict: status, sellAmount, buyAmount,
        feeAmount, takerPays, rateRay, availableSellAmount.
        """
        _, body = _post(
            f"{self.api_base}/rfq/preview",
            {
                "chainId": self.chain_id,
                "sellToken": sell_token,
                "buyToken": buy_token,
                "sellAmount": str(sell_amount_base),
            },
            timeout=30,
        )
        return body["data"]

    def levels(self):
        """Per-pair price ladder for this chain. No auth needed."""
        _, body = _get(f"{self.api_base}/rfq/levels?chainId={self.chain_id}")
        return body["data"]

    def corridor(self, sell_token=USDT, buy_token=IDRX):
        """The levels entry for one pair, or None if the pair is not listed."""
        for pair in self.levels()["pairs"]:
            if (
                pair["sellToken"].lower() == sell_token.lower()
                and pair["buyToken"].lower() == buy_token.lower()
            ):
                return pair
        return None

    def request_firm_quote(
        self, sell_amount_base, taker, taker_proof=None, sell_token=USDT, buy_token=IDRX
    ):
        """Request a firm quote bound to `taker`.

        taker_proof: {"nonce", "issuedAt", "signature"} (and optionally
        "scheme": "eip191") as produced by signing the challenge from
        taker_control_challenge(). On the first call without a live
        grant the API answers 401 proof_of_control_required — this method
        raises ProofOfControlRequired carrying a fresh challenge to sign.
        Returns the `data` dict: rfqId, claimToken, status, quote,
        transactions {approval, swap}, routing. Store claimToken with
        the quote — it is returned once and authorizes submit/status.
        """
        payload = {
            "chainId": self.chain_id,
            "sellToken": sell_token,
            "buyToken": buy_token,
            "sellAmount": str(sell_amount_base),
            "taker": taker,
        }
        if taker_proof:
            payload["takerProof"] = taker_proof
        try:
            _, body = _post(f"{self.api_base}/rfq/request", payload, timeout=75)
        except TextileError as e:
            reason = (e.body.get("error") or {}).get("details", {}).get("reason")
            if e.status == 401 and reason == "proof_of_control_required":
                raise ProofOfControlRequired(
                    e.body, taker_control_challenge(taker, self.chain_id)
                ) from e
            raise
        return body["data"]

    def submit_tx(self, rfq_id, tx_hash, claim_token):
        """Report the broadcast swap tx hash. Header: X-Rfq-Claim."""
        _, body = _post(
            f"{self.api_base}/rfq/{rfq_id}/submit",
            {"txHash": tx_hash},
            headers={"X-Rfq-Claim": claim_token},
            timeout=30,
        )
        return body["data"]

    def get_status(self, rfq_id, claim_token):
        """RFQ status + settled amounts once filled."""
        _, body = _get(
            f"{self.api_base}/rfq/{rfq_id}",
            headers={"X-Rfq-Claim": claim_token},
            timeout=30,
        )
        return body["data"]

    def cancel(self, rfq_id, claim_token):
        """Give back a quote that will not be taken."""
        _, body = _post(
            f"{self.api_base}/rfq/{rfq_id}/cancel",
            {},
            headers={"X-Rfq-Claim": claim_token},
            timeout=30,
        )
        return body["data"]
