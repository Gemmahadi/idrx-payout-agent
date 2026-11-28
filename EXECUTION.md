# EXECUTION.md — operator session (parent only)

All signing happens HERE, in the operator session, with the agent wallet
key. The subagent never read, copied, or used the key. Every transaction
below was prepared as raw data only.

Prerequisites before executing anything:
1. **Faucet landed** — wallet `0xbd6dFc70f7A7093859f54A0479a333aCe1de31cC`
   must hold CELO (gas) + USD₮. Last check 29 Nov 02:32 WIB: **0 CELO /
   0 USD₮ / 0 IDRX, nonce 0 — faucet NOT landed yet.**
2. **Real recipient** — a freelancer wallet outside the team. The plan
   currently uses the zero-address placeholder and refuses a live payout
   to it. Set `IDRX_RECIPIENT=<real address>` and re-run `plan`.

## 1. ERC-8004 registration (do first — needs only gas)

Raw transaction (also in `out/register-tx.json`, live gas estimate):

| field | value |
|---|---|
| from | `0xbd6dFc70f7A7093859f54A0479a333aCe1de31cC` |
| to (Identity Registry) | `0x8004A169FB4a3325136EB29fA0ceB6D2e539a432` |
| data | `0xf2c298be0000000000000000000000000000000000000000000000000000000000000020000000000000000000000000000000000000000000000000000000000000003668747470733a2f2f67656d6d61776f726b732e7765622e69642f696472782d7061796f75742d6167656e742f6167656e742e6a736f6e00000000000000000000` |
| value | 0 |
| chainId | 42220 |
| gas (live estimate) | 180443 |
| gasPrice (at build time) | 202500000000 wei (202.5 gwei) → cost ≈ 0.0365 CELO |

This calls `register(string)` with tokenURI
`https://gemmaworks.web.id/idrx-payout-agent/agent.json`.

After broadcast, read the **`Registered` event on the receipt** for the
agentId (the `register()` return value is unreliable). Then:
1. Add `"registrations": [{"agentId": <id>, "registry": "0x8004A169FB4a3325136EB29fA0ceB6D2e539a432"}]` to `agent.json`.
2. Re-deploy `agent.json` to `/var/www/gemmaworks/idrx-payout-agent/` (rsync, chmod 644).
3. Update `app/status.json` (`erc8004.registered: true`, `agentId`, `txHash`) and re-deploy.
4. If the file ever needs changing after that, use `setAgentURI(agentId, newURI)` on the same registry (`agent/erc8004.py` builds that calldata too).

## 2. First payout (after faucet + recipient)

Re-generate the plan fresh in the operator session (the TakerControl
challenge in `out/challenge.json` is time-limited — 60 s for the EIP-712
form — so it is stale by now):

```bash
cd ~/workspace/prize-runs/agents-open-business
IDRX_RECIPIENT=<real freelancer wallet> ./venv/bin/python -m agent.cli plan 10
```

Then, in order:
1. **Sign the TakerControl challenge** (`out/challenge.json`, EIP-712 typed
   data, domain `Textile Taker Control` v1, chainId 42220) with the agent
   key. This proves wallet control; it approves nothing.
2. **Firm quote:** `POST /rfq/request` with the plan's `firmQuoteRequestBody`
   + `takerProof` (signature). Store `rfqId`, `claimToken`,
   `transactions.approval`, `transactions.swap`, `quote.takerPays`.
   (Helper: `agent/textile.py: request_firm_quote`.)
3. **Approval tx:** send `transactions.approval` as-is (plain `approve`,
   UNTAGGED). If the current USD₮ allowance is non-zero, reset it to 0 first.
4. **Swap tx:** send `transactions.swap` with the attribution suffix
   appended to `data` (helper: `agent/attribution.py: tag_data`).
   Suffix for `celo_c3ece60ffbbf`:
   `0x63656c6f5f633365636536306666626266110080218021802180218021802180218021`
5. **Submit:** `POST /rfq/{id}/submit` with header `X-Rfq-Claim: <claimToken>`
   and body `{"transactionHash": "<swap tx hash>"}`; poll `GET /rfq/{id}`
   until `completed`.
6. **Payout tx:** rebuild `out/payout-transfer-tx.json` from the firm
   quote's `buyAmount` (the file now holds the indicative-preview amount
   18,423,042 base = 184,230.42 IDRX for 10 USD₮), then send the IDRX
   `transfer(recipient, amount)` with the attribution suffix appended.
7. **Update the app:** write the payout (amounts, recipient, tx hashes)
   into `app/status.json` (`lastPayout`) and re-deploy, so the live app
   shows the real completed payout.

## 3. Verify the attribution tag on-chain

After the first tagged transaction, verify with the @celo/attribution-tags
SDK (`tools/attribution/`): parse the tx input data — it must round-trip to
`{codes: ["celo_c3ece60ffbbf"], schemaId: 0}`. Note: the issued tag does NOT
match `codeFromRepo("Gemmahadi/idrx-payout-agent")` (`celo_0c471925f95c`)
or `codeFromHostname("gemmaworks.web.id")` (`celo_06f5c8513dbc`) — the
issued code is authoritative.
