# Four-phase roadmap and validation gates

## Phase 1 — Discovery (initial prototype)
- CCXT public `load_markets()` for dynamically discovered Kraken spot pairs.
- Kraken WebSocket v2 public L2 books; EUR/USD/GBP, BTC/ETH and stablecoin routes.
- Three-leg directed cycle enumeration, order-book VWAP depth, cost-inclusive paper estimates.
- JSONL evidence (opportunities and hypothetical paper cycles).

**Limitations at this stage:** no order-book checksum validation; no minimum order size/precision validation; no account-specific fees or Dutch market access assertions. Scan observations are not executable results. Reconnections reset in-memory books. Snapshots can be inconsistent across sequential WS updates.

## Phase 2 — 7–30 day observation
- Deploy 24/7 on a network-connected host with durable volumes.
- Add WS checksum validation and REST snapshot recovery; inspect clock drift and timestamp lag.
- Store ALL observations, including non-profitable cycles, plus book age, uptime, dropped packets and heartbeats.
- De-duplicate correlated opportunities into continuous episodes with start/end time and peak ROI.
- Calculate opportunity frequency, duration, available executable size, profit after account-verified fees, and fill sensitivity.
- Measure feed and process uptime; require adequate coverage before any conclusion.

## Phase 3 — Realistic paper execution
- Sequential market-order simulator and pre-funded near-simultaneous alternative.
- Latency distribution, simulated partial fills, market minimums, precision, failed orders and unwind costs.
- Track realized **simulated** P&L separately from instantaneous theoretical spread.
- Sensitivity to capital, fees, network delay and book erosion.
- At least 7–30 days credible paper observations with published assumptions before proposing funded trading.

## Phase 4 — Controlled execution (NOT IMPLEMENTED)
- Requires user approval, strategy risk review, Kraken NL eligibility/fee verification.
- Enforce size limits, daily drawdown limits, kill switch, and manual enable.
- Absolutely no private trading API or order placement in Phases 1–3.

## Key trust boundary
A profitable three-leg snapshot is NOT proof all legs could fill. This scanner is research-only.
