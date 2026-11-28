"""ERC-8004 agent identity (Celo mainnet).

Identity Registry: 0x8004A169FB4a3325136EB29fA0ceB6D2e539a432
  register(string tokenURI) — nonpayable, mints an ERC-721 whose
  tokenURI is the agent registration file. The agent wallet is set to
  the address that sent the transaction.
  setAgentURI(uint256 agentId, string newURI) — point the registry at
  an updated file (e.g. after adding the agentId to `registrations`).

This module only BUILDS the raw transactions (to / data / value /
gas). It never signs anything — the operator signs and broadcasts in
their own session. The agentId is only known once the registration is
mined: read it from the `Registered` event on the receipt.

Registration file order (docs.celo.org/build/agents/8004): publish the
file WITHOUT `registrations` first, register, then update the file with
the returned agentId. Our file lives at
https://gemmaworks.web.id/idrx-payout-agent/agent.json so updating it
does not change the URI.
"""
import json

from eth_abi import encode as abi_encode
from eth_hash.auto import keccak

from .config import (
    AGENT_JSON_URL,
    AGENT_NAME,
    AGENT_WALLET,
    CHAIN_ID,
    IDENTITY_REGISTRY,
    LIVE_APP_URL,
    REPO_URL,
    RPC_URL,
)
from .http import request_json

REGISTER_SELECTOR = keccak(b"register(string)")[:4]
SET_AGENT_URI_SELECTOR = keccak(b"setAgentURI(uint256,string)")[:4]


def register_calldata(agent_uri):
    """Calldata for register(string agentURI)."""
    return "0x" + (REGISTER_SELECTOR + abi_encode(["string"], [agent_uri])).hex()


def set_agent_uri_calldata(agent_id, new_uri):
    """Calldata for setAgentURI(uint256 agentId, string newURI)."""
    return "0x" + (
        SET_AGENT_URI_SELECTOR + abi_encode(["uint256", "string"], [agent_id, new_uri])
    ).hex()


def _rpc(method, params, rpc_url=RPC_URL, timeout=30):
    _, body = request_json(
        rpc_url,
        method="POST",
        payload={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
        timeout=timeout,
    )
    if "error" in body:
        raise RuntimeError(f"RPC error for {method}: {body['error']}")
    return body["result"]


def estimate_register_gas(agent_uri, from_address=AGENT_WALLET, rpc_url=RPC_URL):
    """eth_estimateGas for the register call (returns int gas)."""
    result = _rpc(
        "eth_estimateGas",
        [
            {
                "from": from_address,
                "to": IDENTITY_REGISTRY,
                "data": register_calldata(agent_uri),
                "value": "0x0",
            }
        ],
        rpc_url=rpc_url,
    )
    return int(result, 16)


def gas_price(rpc_url=RPC_URL):
    """Current gas price in wei (int)."""
    return int(_rpc("eth_gasPrice", [], rpc_url=rpc_url), 16)


def build_register_tx(agent_uri=AGENT_JSON_URL, from_address=AGENT_WALLET, rpc_url=RPC_URL):
    """Raw (unsigned) register transaction, ready for the operator.

    Returns a dict with from/to/data/value/chainId/gas/gasPrice. The
    operator signs it (their key, their session) and broadcasts it.
    Gas is estimated live; if estimation fails (e.g. wallet unfunded)
    a conservative fallback is included and flagged.
    """
    data = register_calldata(agent_uri)
    try:
        gas = estimate_register_gas(agent_uri, from_address, rpc_url)
        gas_estimated = True
    except Exception as exc:  # wallet unfunded / RPC hiccup — do not fail
        gas = 300_000
        gas_estimated = False
        estimate_error = str(exc)
    else:
        estimate_error = None
    try:
        price = gas_price(rpc_url)
    except Exception:
        price = 200_000_000_000  # 200 gwei fallback (observed 2026-11-29)
    tx = {
        "from": from_address,
        "to": IDENTITY_REGISTRY,
        "data": data,
        "value": 0,
        "chainId": CHAIN_ID,
        "gas": gas,
        "gasPrice": price,
        "gasEstimatedLive": gas_estimated,
        "estimateError": estimate_error,
        "agentURI": agent_uri,
        "note": (
            "Sign with the agent wallet key in the OPERATOR session, "
            "broadcast, then read agentId from the Registered event on "
            "the receipt and update agent.json `registrations`."
        ),
    }
    return tx


def agent_registration_json(agent_id=None):
    """The ERC-8004 registration file content (served as agent.json).

    Publish WITHOUT `registrations` first; after the on-chain register
    returns the agentId, republish with:
      "registrations": [{"agentRegistry":
        "eip155:42220:0x8004A169FB4a3325136EB29fA0ceB6D2e539a432",
        "agentId": <id>}]
    """
    doc = {
        "name": AGENT_NAME,
        "description": (
            "IDRX Payout Agent — pays Indonesian freelancers in IDRX "
            "(Indonesian rupiah stablecoin on Celo). A client pays the "
            "agent in USDt; the agent converts USDt to IDRX on Textile FX "
            "and pays the freelancer in IDRX. Built for the Agents Open "
            "for Business hackathon, Track 1: Stablecoin Corridors."
        ),
        "image": LIVE_APP_URL + "idrx-logo.png",
        "services": [
            {
                "name": "IDRX Payout Agent (web app)",
                "type": "web",
                "endpoint": LIVE_APP_URL,
            },
            {
                "name": "Agent wallet",
                "type": "wallet",
                "endpoint": f"eip155:{CHAIN_ID}:{AGENT_WALLET}",
            },
            {
                "name": "Source code",
                "type": "web",
                "endpoint": REPO_URL,
            },
        ],
        "registrations": (
            [
                {
                    "agentRegistry": f"eip155:{CHAIN_ID}:{IDENTITY_REGISTRY}",
                    "agentId": agent_id,
                }
            ]
            if agent_id is not None
            else []
        ),
        "x402Support": False,
    }
    return doc
