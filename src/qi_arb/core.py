"""Pure order-book execution and triangular-cycle functions (no order placement)."""
from __future__ import annotations
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, List, Tuple

D = Decimal

@dataclass
class Book:
    symbol: str
    base: str
    quote: str
    bids: List[Tuple[Decimal, Decimal]] = field(default_factory=list)
    asks: List[Tuple[Decimal, Decimal]] = field(default_factory=list)
    updated_at: float = 0.0
    exchange_time: str = ""

    def update(self, bids: list, asks: list, ts: float, exchange_time: str = "", snapshot: bool = False, depth: int = 100):
        def merge(old, entries, reverse):
            levels = {} if snapshot else dict(old)
            for x in entries:
                price, qty = D(str(x["price"])), D(str(x["qty"]))
                if qty <= 0:
                    levels.pop(price, None)
                else:
                    levels[price] = qty
            return sorted(levels.items(), reverse=reverse)[:depth]
        self.bids = merge(self.bids, bids, True)
        self.asks = merge(self.asks, asks, False)
        self.updated_at = ts
        self.exchange_time = exchange_time

@dataclass
class Fill:
    symbol: str
    source: str
    target: str
    source_amount: Decimal
    target_amount: Decimal
    fee: Decimal
    used_levels: int
    filled: bool

def convert(book: Book, source: str, amount: Decimal, fee_rate: Decimal) -> Fill:
    """Spend amount of source currency, walk real depth, deduct fee in output currency.
    If depth is insufficient, mark unfilled; never treat partial execution as an arbitrage.
    """
    if amount <= 0 or fee_rate < 0 or fee_rate >= 1:
        raise ValueError("Invalid notional or fee")
    remaining, output, used = amount, D("0"), 0
    if source == book.base:
        target = book.quote
        for price, qty in book.bids:
            take = min(remaining, qty)
            if take > 0:
                output += take * price
                remaining -= take
                used += 1
            if remaining <= D("0.000000000001"):
                break
    elif source == book.quote:
        target = book.base
        for price, qty in book.asks:
            cost = price * qty
            spend = min(remaining, cost)
            if spend > 0:
                output += spend / price
                remaining -= spend
                used += 1
            if remaining <= D("0.000000000001"):
                break
    else:
        raise ValueError("Source not in market")
    full = remaining <= D("0.000000000001")
    fee = output * fee_rate
    return Fill(book.symbol, source, target, amount, output - fee, fee, used, full)

def find_triangles(markets: dict, anchors: set[str]) -> list[tuple[str, str, str]]:
    """Enumerate directed three-conversion paths from fiat/stablecoin anchors."""
    graph: Dict[str, set[str]] = {}
    for symbol, market in markets.items():
        a, b = market["base"], market["quote"]
        graph.setdefault(a, set()).add(b)
        graph.setdefault(b, set()).add(a)
    out = set()
    for a in anchors & graph.keys():
        for b in graph[a]:
            for c in graph.get(b, ()):
                if c != a and a in graph.get(c, ()):
                    out.add((a, b, c))
    return sorted(out)

def evaluate(path: tuple[str, str, str], books: dict[str, Book],
             start: Decimal, fee_crypto: Decimal, fee_fx: Decimal,
             max_age_seconds: float, now: float) -> dict | None:
    book_by_pair = {}
    for book in books.values():
        book_by_pair[frozenset((book.base, book.quote))] = book
    amount = start
    legs = []
    for src, dst in zip(path, path[1:] + (path[0],)):
        book = book_by_pair.get(frozenset((src, dst)))
        if not book or not book.bids or not book.asks or now - book.updated_at > max_age_seconds:
            return None
        # Flat generic fee assumptions; user must verify Kraken NL tier.
        fx_like = (book.base in {"USD","EUR","GBP","CHF","CAD","AUD","USDT","USDC","DAI"} and
                   book.quote in {"USD","EUR","GBP","CHF","CAD","AUD","USDT","USDC","DAI"})
        leg = convert(book, src, amount, fee_fx if fx_like else fee_crypto)
        if not leg.filled:
            return None
        legs.append(dict(symbol=leg.symbol, source=src, target=dst,
                         input=str(amount), output=str(leg.target_amount),
                         fee_output=str(leg.fee), levels=leg.used_levels))
        amount = leg.target_amount
    pnl = amount - start
    return dict(path=list(path) + [path[0]], start=str(start), end=str(amount),
                pnl=str(pnl), roi_pct=str(pnl/start*100), legs=legs,
                at=now, mode="paper", executable_depth=True)
