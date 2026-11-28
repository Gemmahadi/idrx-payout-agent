"""Configuration for the IDRX Payout Agent.

Agents Open for Business hackathon (Celo) — Track 1: Stablecoin Corridors
(Textile FX). The agent converts a client's USDt into IDRX and pays an
Indonesian freelancer in IDRX.

No private key is ever read or used by this code. All on-chain transactions
are prepared as raw transaction data and executed by the operator (parent
session), which holds the key.
"""
import os

CHAIN_ID = 42220
CHAIN_NAME = "Celo Mainnet"
RPC_URL = os.environ.get("CELO_RPC_URL", "https://forno.celo.org")

AGENT_WALLET = "0xbd6dFc70f7A7093859f54A0479a333aCe1de31cC"
AGENT_NAME = "IDRX Payout Agent"
REPO_URL = "https://github.com/Gemmahadi/idrx-payout-agent"
LIVE_APP_URL = "https://gemmaworks.web.id/idrx-payout-agent/"
AGENT_JSON_URL = LIVE_APP_URL + "agent.json"

# Tokens on Celo mainnet (checksummed addresses from the hackathon brief).
USDT = "0x48065fbBE25f71C9282ddf5e1cD6D6A887483D5e"   # 6 decimals
IDRX = "0x18Bc5bcC660cf2B9cE3cd51a404aFe1a0cBD3C22"   # 2 decimals
USDT_DECIMALS = 6
IDRX_DECIMALS = 2

TEXTILE_API = "https://api.textilecredit.com/v2"
# LimitOrderReactor from the hackathon brief. The firm quote returns the
# actual reactor address in quote.reactor — always use that, not this.
TEXTILE_REACTOR = "0xa9AA0a64769cBed4d3B1Ceb4Df01CdE915C235b3"

# ERC-8004 registries on Celo mainnet (docs.celo.org/build/agents/8004).
IDENTITY_REGISTRY = "0x8004A169FB4a3325136EB29fA0ceB6D2e539a432"
REPUTATION_REGISTRY = "0x8004BAa17C55a88189AE136b182e5fdA19dE9b63"

# Attribution tag issued at enrollment (loops.house). It must ride the
# calldata of every transaction we want counted. NOTE: this code is NOT
# what codeFromRepo("Gemmahadi/idrx-payout-agent") derives
# (that gives celo_0c471925f95c) and NOT what codeFromHostname
# ("gemmaworks.web.id") derives (celo_06f5c8513dbc) — it was assigned by
# the program, so the issued value is authoritative. Verify on-chain
# after the first tagged transaction with attribution.verify_tx().
ATTRIBUTION_CODE = "celo_c3ece60ffbbf"

# Agent-side guardrails (independent of any model decision).
MAX_USDT_PER_PAYOUT = 100   # whole USDt per single payout
MAX_USDT_PER_DAY = 500      # whole USDt per day
MIN_USDT_PER_PAYOUT = 1     # Textile corridor dollar floor is $1

# Recipient: PLACEHOLDER until a real freelancer wallet outside the team
# is named. The zero address is used deliberately so a live payout can
# never be sent to it by accident — payout.py refuses to execute a live
# transfer to the placeholder. Set IDRX_RECIPIENT to override.
RECIPIENT_PLACEHOLDER = "0x0000000000000000000000000000000000000000"
RECIPIENT = os.environ.get("IDRX_RECIPIENT", RECIPIENT_PLACEHOLDER)
