# IDRX Payout Agent

Agent that pays Indonesian freelancers in **IDRX** (Indonesian rupiah stablecoin on Celo).

**Agents Open for Business hackathon — Track 1: Stablecoin Corridors (Textile FX).**

- **Live app:** https://gemmaworks.web.id/idrx-payout-agent/
- **ERC-8004 registration file:** https://gemmaworks.web.id/idrx-payout-agent/agent.json
- **Demo video:** `demo/idrx-payout-demo.mp4` (1280×720, 15 s, live quote from the deployed app)
- **Agent wallet (Celo mainnet):** `0xbd6dFc70f7A7093859f54A0479a333aCe1de31cC`
- **Attribution tag (on every counted transaction):** `celo_c3ece60ffbbf`

## How it works

1. A client pays the agent in USD₮ on Celo mainnet.
2. The agent gets a quote from Textile FX and converts USD₮ → IDRX onchain.
3. The agent pays the freelancer in IDRX — a real payout to a wallet outside the team.
4. Every counted transaction carries the hackathon attribution tag, and the agent is registered on ERC-8004.

## Status (29 Nov 2026)

- ✅ Agent code (Python): Textile FX v2 RFQ flow, attribution tagging, ERC-8004 calldata builder, dry-run payout planner. 11/11 tests pass.
- ✅ Live app deployed + verified (HTTP 200), live Textile quote in the browser via a same-origin nginx proxy (the Textile API sends no CORS headers).
- ✅ Demo video + screenshots recorded from the live app.
- ⏳ Faucet not landed yet (wallet 0 CELO / 0 USD₮ as of 29 Nov 02:32 WIB) — ERC-8004 registration and the first on-chain swap/payout wait for it. See `EXECUTION.md` for the ready-to-sign raw transactions.
- ⏳ Real freelancer recipient still being sourced — code uses a clearly-marked placeholder (zero address) and refuses a live payout to it.

See `BUILD-NOTES.md` for the full status and the Step 2 submission checklist.

## Run the agent (dry-run, no signing)

```bash
python3 -m venv venv && ./venv/bin/pip install -r requirements.txt
./venv/bin/python -m agent.cli preview 10      # live Textile preview quote
./venv/bin/python -m agent.cli register-tx     # ERC-8004 register() raw tx -> out/register-tx.json
./venv/bin/python -m agent.cli plan 10         # payout dry-run plan -> out/plan.json
./venv/bin/python -m unittest discover -s tests
```

All HTTP goes through `curl` (the VM egress proxy breaks urllib). No
private key is ever read by this code — signing happens only in the
operator session, from the raw transactions in `out/`.

## Layout

- `agent/` — Python agent (config, Textile v2 client, attribution, ERC-8004, payout planner, CLI)
- `app/` — static web app deployed to gemmaworks.web.id/idrx-payout-agent/
- `tests/` — unit + live tests
- `demo/` — demo video, screenshots, recording script
- `agent.json` — ERC-8004 registration file
- `EXECUTION.md` — raw transactions + operator instructions
- `BUILD-NOTES.md` — build status + submission checklist

## License

Apache-2.0
