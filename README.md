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
