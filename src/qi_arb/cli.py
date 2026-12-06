"""Live Kraken public market-data observer. No private API methods."""
import argparse
import asyncio
import json
import logging
import time
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import ccxt
import websockets

from .core import Book, evaluate, find_triangles

LOG = logging.getLogger("qi_arb")
WS = "wss://ws.kraken.com/v2"

def discover():
    exchange = ccxt.kraken({"enableRateLimit": True})
    markets = exchange.load_markets()
    # Kraken v2 WS symbols use XBT while CCXT normalizes to BTC.
    allowed = {}
    for symbol, m in markets.items():
        if not m.get("active", True) or not m.get("spot", False) or ":" in symbol:
            continue
        if m["base"] not in {"BTC","ETH","EUR","USD","USDC","USDT","GBP"}:
            continue
        if m["quote"] not in {"BTC","ETH","EUR","USD","USDC","USDT","GBP"}:
            continue
        ws_name = symbol.replace("BTC", "XBT")
        allowed[ws_name] = {"base": m["base"], "quote": m["quote"]}
    return allowed

def write_line(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, separators=(",", ":")) + "\n")

async def run(args):
    market_map = await asyncio.to_thread(discover)
    triangles = find_triangles(market_map, {"EUR", "USD", "USDC", "USDT"})
    needed_pairs = set()
    for a, b, c in triangles:
        needed_pairs |= {frozenset((a,b)), frozenset((b,c)), frozenset((c,a))}
    symbols = [s for s,m in market_map.items() if frozenset((m["base"],m["quote"])) in needed_pairs]
    if not symbols:
        raise RuntimeError("No matching Kraken markets discovered")
    LOG.info("Discovered %d symbols, %d candidate cycles", len(symbols), len(triangles))
    books = {s: Book(s, m["base"], m["quote"]) for s,m in market_map.items() if s in symbols}
    last_attempt = defaultdict(float)
    reconnect = 1
    while True:
        try:
            async with websockets.connect(WS, ping_interval=20, ping_timeout=20, max_size=8_000_000) as ws:
                for i in range(0, len(symbols), 10):
                    await ws.send(json.dumps({"method":"subscribe", "params":{"channel":"book",
                        "symbol":symbols[i:i+10], "depth":100}, "req_id":i//10+1}))
                reconnect = 1
                async for raw in ws:
                    message = json.loads(raw)
                    if message.get("success") is False:
                        LOG.error("Kraken subscription error: %s", message)
                        continue
                    if message.get("channel") != "book":
                        continue
                    now = time.time()
                    for datum in message.get("data", []):
                        symbol = datum.get("symbol")
                        book = books.get(symbol)
                        if book is None:
                            continue
                        book.update(datum.get("bids", []), datum.get("asks", []), now,
                                    datum.get("timestamp",""), message.get("type") == "snapshot")
                    if now - last_attempt["scan"] < args.scan_interval:
                        continue
                    last_attempt["scan"] = now
                    records = 0
                    for path in triangles:
                        result = evaluate(path, books, Decimal(str(args.notional)),
                                          Decimal(str(args.crypto_fee_bps))/10000,
                                          Decimal(str(args.fx_fee_bps))/10000,
                                          args.max_age, now)
                        if result is None:
                            continue
                        if Decimal(result["roi_pct"]) < Decimal(str(args.min_roi_pct)):
                            continue
                        result["timestamp_utc"] = datetime.fromtimestamp(now, timezone.utc).isoformat()
                        result["fee_assumptions_bps"] = {"crypto":args.crypto_fee_bps,"fx":args.fx_fee_bps}
                        write_line(Path(args.output), result)
                        records += 1
                        if now - last_attempt[tuple(path)] >= args.paper_cooldown:
                            write_line(Path(args.paper_output), {**result, "event":"paper_cycle_hypothetical",
                                "note":"Not executed; assumes all three legs could fill against one snapshot, no latency model"})
                            last_attempt[tuple(path)] = now
                    if records:
                        LOG.info("Recorded %d candidate paths", records)
        except (OSError, websockets.exceptions.WebSocketException, json.JSONDecodeError) as e:
            LOG.warning("WS disconnected (%s); retry in %ds", e, reconnect)
            # Never reuse stale books across a reconnect.
            for book in books.values():
                book.bids.clear()
                book.asks.clear()
                book.updated_at = 0
            await asyncio.sleep(reconnect)
            reconnect = min(reconnect*2, 60)

def main():
    parser = argparse.ArgumentParser(description="Kraken public orderbook arbitrage PAPER scanner")
    parser.add_argument("--notional", type=float, default=1000)
    parser.add_argument("--crypto-fee-bps", type=float, default=40,
                        help="Conservative fee assumption per crypto leg; verify Kraken NL account tier")
    parser.add_argument("--fx-fee-bps", type=float, default=20,
                        help="Fee assumption per FX/stable leg; verify account conditions")
    parser.add_argument("--min-roi-pct", type=float, default=0.01)
    parser.add_argument("--max-age", type=float, default=3)
    parser.add_argument("--scan-interval", type=float, default=0.5)
    parser.add_argument("--paper-cooldown", type=float, default=60)
    parser.add_argument("--output", default="data/opportunities.jsonl")
    parser.add_argument("--paper-output", default="data/paper_cycles.jsonl")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO)
    if args.notional <= 0 or not 0 <= args.crypto_fee_bps < 10000 or not 0 <= args.fx_fee_bps < 10000:
        parser.error("Notional and fees out of range")
    asyncio.run(run(args))

if __name__ == "__main__":
    main()
