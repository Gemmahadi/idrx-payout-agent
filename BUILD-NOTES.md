# BUILD-NOTES — IDRX Payout Agent (Agents Open for Business)

Built 29 Nov 2026, phase 1. Deadline submit: **7 Dec 2026 16:00 WIB**.

## What works (verified)

- **Agent code (Python, 11/11 tests pass)** — `agent/`:
  - Textile FX v2 client (`textile.py`): live preview, levels, corridor
    check, firm-quote request with TakerControl proof (EIP-712 + eip191),
    submit/status/cancel. All HTTP via curl subprocess (urllib is
    unreliable through the VM's rotating-token egress proxy).
  - Attribution (`attribution.py`): suffix for `celo_c3ece60ffbbf`
    computed with the official @celo/attribution-tags SDK and byte-verified
    by round-trip parse; `tag_data()` appends it to any calldata.
  - ERC-8004 (`erc8004.py`): `register(string)` / `setAgentURI(uint256,string)`
    calldata builders; live gas estimation against the registry works
    (180,443 gas for register).
  - Payout planner (`payout.py` + CLI): dry-run plan, challenge, transfer
    tx with the tag already appended. `execute_plan()` deliberately raises
    `NotImplementedError` — signing belongs to the operator session only.
  - Limits: max 100 USD₮ per payout, 500 USD₮/day, min 1 USD₮.
- **Live quote, verified end-to-end:** 10 USD₮ → 184,230.42 IDRX
  (rate 1 USD₮ ≈ 18,423.05 IDRX, fee 0.1999 USD₮) via Textile preview,
  checked both from the VM (curl) and from the browser (through the
  same-origin proxy).
- **Live app:** https://gemmaworks.web.id/idrx-payout-agent/ — all files
  HTTP 200 with a browser UA (index, app.js, styles.css, status.json,
  agent.json, logo). Quote in the browser is LIVE (no demo fallback in
  the recording; 0 console errors). Statuses are honest: balances 0,
  ERC-8004 "not registered yet", payout steps "pending execution".
- **Same-origin proxy for Textile:** nginx `location /idrx-payout-agent/api/`
  → `https://api.textilecredit.com/v2/` (added 29 Nov, config tested with
  `nginx -t`, reloaded; backup at
  `/etc/nginx/sites-available/gemmaworks.bak-idrx-20261129`). Needed because
  the Textile API sends no CORS headers. One gotcha hit while adding it:
  `$remote_addr` etc. inside a double-quoted ssh command get expanded by
  the LOCAL shell — the snippet was written to a file and scp'd instead.
- **ERC-8004 registration file:** `agent.json` live at
  https://gemmaworks.web.id/idrx-payout-agent/agent.json (no
  `registrations` yet — filled in after the register tx, per the docs).
- **Demo video + screenshots:** `demo/idrx-payout-demo.mp4` (1280×720,
  H.264, 14.9 s, 215 KB) + `demo/work/shot-01..04.png`, recorded live from
  the deployed app with Playwright under Xvfb (CatchLog pattern).
- **Repo:** https://github.com/Gemmahadi/idrx-payout-agent (this push).

## What's pending (not built yet / blocked)

1. **Faucet not landed** — wallet `0xbd6dFc70f7A7093859f54A0479a333aCe1de31cC`
   is 0 CELO / 0 USD₮ / 0 IDRX, nonce 0 (checked 29 Nov 02:32 WIB).
   Faucet codes: CELO `PM2M4C`, USD₮ `QXO4ND`. Without CELO there is no
   gas for the ERC-8004 registration or any swap/payout.
2. **ERC-8004 registration not executed** — raw tx ready in
   `out/register-tx.json`; instructions in `EXECUTION.md`. After it lands,
   read agentId from the `Registered` event, update `agent.json`
   `registrations`, re-deploy `agent.json` + `app/status.json`.
3. **Real freelancer recipient not sourced** — code uses the zero-address
   placeholder and refuses a live payout to it. Set `IDRX_RECIPIENT` and
   re-run `plan` before executing a payout.
4. **First on-chain swap + payout not executed** — needs (1) + (3).
   Steps in `EXECUTION.md` §2. The challenge in `out/challenge.json` is
   stale by execution time (60 s validity) — regenerate with `plan`.
5. **Video not uploaded to YouTube yet** — file is `demo/idrx-payout-demo.mp4`;
   upload Unlisted to the Gemma Hadi channel for the submission video URL.
6. **Attribution tag not yet verified on-chain** — verify with the SDK
   (`tools/attribution/`) after the first tagged tx.

## Step 2 submission checklist (loops.house)

- [x] Screenshot of the agent/app running — `demo/work/shot-02-quote.png`
      (live quote) + shot-01/03/04
- [x] Live app URL — https://gemmaworks.web.id/idrx-payout-agent/
- [ ] Video URL — upload `demo/idrx-payout-demo.mp4` to YouTube (Unlisted)
- [ ] ERC-8004 agent ID — after executing `out/register-tx.json`
- [ ] First real payout tx hashes (approve + swap + IDRX transfer) —
      after faucet + recipient; then update `app/status.json` so the live
      app shows them
- [ ] Submit Step 2 on loops.house (final send → Adi's check first)

## Key facts

- Agent wallet: `0xbd6dFc70f7A7093859f54A0479a333aCe1de31cC`
- Attribution tag: `celo_c3ece60ffbbf` (issued; does NOT match the
  repo/hostname-derived codes — issued code is authoritative)
- USD₮ (Celo): `0x48065fbBE25f71C9282ddf5e1cD6D6A887483D5e`, 6 decimals
- IDRX (Celo): `0x18Bc5bcC660cf2B9cE3cd51a404aFe1a0cBD3C22`, 2 decimals
- Textile LimitOrderReactor: `0xa9AA0a64769cBed4d3B1Ceb4Df01CdE915C235b3`
- ERC-8004 Identity Registry: `0x8004A169FB4a3325136EB29fA0ceB6D2e539a432`
- ERC-8004 Reputation Registry: `0x8004BAa17C55a88189AE136b182e5fdA19dE9b63`
- Textile corridor: USD₮→IDRX min 1, max 391,078,065,262 base units;
  quotes live ~60 s; max 4 outstanding RFQs; keyless grant ~12 h per IP.
- Private key: NEVER read/copied/used by the agent. File
  `wallet-key.txt` (0600) is gitignored and stays out of the repo.
