/* IDRX Payout Agent — live app logic.
 *
 * Live quote: POST /idrx-payout-agent/api/rfq/preview — a same-origin
 * nginx proxy for the Textile FX v2 API (the API sends no CORS headers,
 * so the browser cannot call it directly).
 * If the quote call fails, the app falls back to a clearly labelled
 * DEMO quote derived from the last verified live rate (1 USDT =
 * 18,423.05 IDRX, captured 2026-11-29 02:24 WIB).
 * Balances / registration state come from status.json, which the
 * operator updates after each on-chain execution.
 */
(function () {
  "use strict";

  var USDT = "0x48065fbBE25f71C9282ddf5e1cD6D6A887483D5e";
  var IDRX = "0x18Bc5bcC660cf2B9cE3cd51a404aFe1a0cBD3C22";
  // Same-origin proxy (nginx) for the Textile FX v2 API — the API sends
  // no CORS headers, so the browser app cannot call it directly.
  var API = "/idrx-payout-agent/api/rfq/preview";
  var DEMO_RATE_IDRX_PER_USDT = 18423.05; // last verified live rate
  var DEMO_FEE_BPS = 2; // ~0.02% observed

  var $ = function (id) { return document.getElementById(id); };

  function fmtIDR(base) { return (base / 100).toLocaleString("en-US", { maximumFractionDigits: 2 }); }

  function renderStatus(s) {
    $("bal-celo").textContent = s.balances.celo + " CELO";
    $("bal-usdt").textContent = s.balances.usdt + " USDT";
    $("bal-idrx").textContent = s.balances.idrx + " IDRX";
    $("status-updated").textContent = "Updated " + s.updatedAt + " — " + s.balances.note;
    if (s.erc8004.registered) {
      $("erc-id").textContent = "#" + s.erc8004.agentId;
      $("erc-badge").textContent = "ERC-8004: agent #" + s.erc8004.agentId;
    }
    if (s.lastPayout) {
      var p = s.lastPayout;
      $("last-payout").innerHTML =
        p.usdt + " USDT → " + p.idrx + " IDRX to " +
        "<code>" + p.recipient.slice(0, 6) + "…" + p.recipient.slice(-4) + "</code>" +
        (p.txHash ? ' — <a href="https://celoscan.io/tx/' + p.txHash + '" target="_blank" rel="noopener">tx</a>' : "");
    }
  }

  function renderFlow(steps) {
    var flow = $("flow");
    var list = $("flow-steps");
    list.innerHTML = "";
    steps.forEach(function (st) {
      var li = document.createElement("li");
      li.className = st.done ? "done" : "pending";
      li.textContent = (st.done ? "✓ " : "○ ") + st.label +
        (st.txHash ? " — tx " + st.txHash.slice(0, 10) + "…" : " — pending execution");
      list.appendChild(li);
    });
    flow.hidden = false;
  }

  function flowSteps() {
    return [
      { label: "Client pays USDt to the agent wallet", done: false },
      { label: "Firm RFQ quote from Textile FX (bound to agent wallet)", done: false },
      { label: "Approve USDt to the Textile reactor", done: false },
      { label: "Swap USDt → IDRX on-chain (attribution-tagged)", done: false },
      { label: "Pay freelancer in IDRX (attribution-tagged)", done: false },
    ];
  }

  async function getQuote() {
    var btn = $("quote-btn");
    var out = $("quote-out");
    var amount = parseFloat($("amount").value);
    if (!amount || amount < 1 || amount > 100) {
      out.innerHTML = '<p class="muted">Enter an amount between 1 and 100 USDt.</p>';
      return;
    }
    btn.disabled = true;
    btn.textContent = "Quoting…";
    out.innerHTML = '<p class="muted">Asking Textile FX for a live price…</p>';
    var sellBase = String(Math.round(amount * 1e6));
    try {
      var resp = await fetch(API, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ chainId: 42220, sellToken: USDT, buyToken: IDRX, sellAmount: sellBase }),
      });
      var body = await resp.json();
      if (!resp.ok || body.data.status !== "preview") throw new Error("no_quote");
      var d = body.data;
      var buyWhole = parseInt(d.buyAmount, 10) / 100;
      out.innerHTML =
        '<p class="big">' + amount + " USDT → " + buyWhole.toLocaleString("en-US") + " IDRX</p>" +
        "<table>" +
        "<tr><td>Rate</td><td>1 USDT ≈ " + (buyWhole / amount).toLocaleString("en-US") + " IDRX</td></tr>" +
        "<tr><td>Protocol fee</td><td>" + (parseInt(d.feeAmount, 10) / 1e6) + " USDT</td></tr>" +
        "<tr><td>You pay</td><td>" + (parseInt(d.takerPays, 10) / 1e6) + " USDT</td></tr>" +
        "<tr><td>Source</td><td>live Textile FX RFQ preview</td></tr>" +
        "</table>";
      renderFlow(flowSteps());
    } catch (e) {
      var buyWhole = amount * DEMO_RATE_IDRX_PER_USDT;
      var fee = amount * DEMO_FEE_BPS / 10000;
      out.innerHTML =
        '<p><span class="demo-tag">DEMO QUOTE</span> <span class="muted">— live API unreachable from this browser; rate from the last verified live quote.</span></p>' +
        '<p class="big">' + amount + " USDT → " + buyWhole.toLocaleString("en-US") + " IDRX</p>" +
        "<table>" +
        "<tr><td>Rate</td><td>1 USDT ≈ " + DEMO_RATE_IDRX_PER_USDT.toLocaleString("en-US") + " IDRX</td></tr>" +
        "<tr><td>Protocol fee</td><td>≈ " + fee.toFixed(4) + " USDT</td></tr>" +
        "<tr><td>Source</td><td>demo (last live rate 2026-11-29 02:24 WIB)</td></tr>" +
        "</table>";
      renderFlow(flowSteps());
    } finally {
      btn.disabled = false;
      btn.textContent = "Get live quote";
    }
  }

  $("quote-btn").addEventListener("click", getQuote);

  fetch("status.json")
    .then(function (r) { return r.json(); })
    .then(renderStatus)
    .catch(function () {
      $("status-updated").textContent = "status.json unavailable — showing defaults.";
    });
})();
