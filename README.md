# Qi Kraken — intra-exchange arbitrage research

**Status: Phase 1 prototype — paper only.** This project uses public Kraken market data, has no exchange credentials and never submits orders.

## Start

Requires Python 3.10+ and internet connectivity.

```bash
git checkout feature/kraken-nl-paper-arbitrage
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
pytest -q
qi-arb --notional 1000 --crypto-fee-bps 40 --fx-fee-bps 20
```

The scanner discovers available spot markets using CCXT public REST, then subscribes to public Kraken WebSocket v2 order-book streams. It evaluates three-leg routes using current bids, asks, order-book depth and configured fee assumptions.

Candidate signals are recorded in `data/opportunities.jsonl`. Throttled hypothetical conversions are recorded in `data/paper_cycles.jsonl`. These are **not executed paper fills** and do not yet include order latency, partial fills, market minimums or exchange clock skew. No profitable opportunities have been verified by this implementation yet.

The fee parameters are only assumptions; verify the precise fee schedule and availability applicable to your Kraken Netherlands account. This implementation does not validate Kraken checksum, market limits or per-account market eligibility; do not use it to trade.

## Four-phase roadmap

See [docs/ROADMAP.md](docs/ROADMAP.md): (1) live discovery, (2) 7–30 day validation, (3) realistic sequential and pre-funded paper trading, (4) gated live execution subject to explicit approval. The current prototype is **Phase 1 only**.

## Live browser dashboard (Phase 1)

The dashboard uses the Kraken public WebSocket v2 instrument and L2 book feeds directly. No credentials or backend are needed. It discovers online pairs from BTC, ETH, EUR, USD, GBP, CHF, CAD, AUD, JPY, USDC and EURC; it intentionally excludes USDT. The allowlist is not proof of individual account eligibility.

Run locally:
```bash
python -m http.server 8765 --directory dashboard
# Open http://localhost:8765
```

Alternatively, generate one portable HTML file using Node.js 22+:
```bash
node dashboard/build.mjs qi-kraken-dashboard.html
# Open qi-kraken-dashboard.html in a recent Chromium-based browser.
```

The dashboard ranks 3- and 4-leg closed loops using actual bids and asks, walking 10 levels of depth, minimum quantity/cost checks, CRC32 book validation, freshness checks (10 seconds), editable fee assumptions and a per-leg latency/slippage buffer. Mid-price gaps are distinct from gross depth-adjusted and net estimated returns. It does not round all quantities to trading increments or simulate actual latency, fills or inventory. No real trades.

```bash
node --test dashboard/engine.test.mjs
node dashboard/live-test.mjs 30
```

Initial real-data evidence: [30-second live run](docs/validation/live-2026-12-06.json). The observed values are historical, not current quotes. No positive estimated net route was observed at the default fee assumptions. The initial settings are 80 bps crypto, 20 bps FX/stablecoin, 2 bps extra buffer per leg; verify account-specific fees before drawing conclusions.
