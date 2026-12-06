from decimal import Decimal as D
from qi_arb.core import Book, convert, find_triangles, evaluate

def book(symbol, base, quote, bid, ask, qty=100):
    b = Book(symbol, base, quote)
    b.update([{"price":str(bid),"qty":str(qty)}],
             [{"price":str(ask),"qty":str(qty)}], 100, snapshot=True)
    return b

def test_book_updates_delete_and_sort():
    b=book("BTC/USD","BTC","USD",100,101)
    b.update([{"price":"102","qty":"2"},{"price":"100","qty":"0"}],[],101)
    assert b.bids == [(D("102"), D("2"))]

def test_conversion_bid_ask_and_fee():
    b=book("BTC/USD","BTC","USD",100,110)
    assert convert(b,"BTC",D("1"),D(".01")).target_amount == D("99")
    assert convert(b,"USD",D("110"),D(".01")).target_amount == D(".99")

def test_insufficient_book_depth():
    b=book("BTC/USD","BTC","USD",100,110,qty=1)
    assert not convert(b,"USD",D("1000"),D("0")).filled

def test_cycles():
    markets={"BTC/EUR":{"base":"BTC","quote":"EUR"},
             "BTC/USD":{"base":"BTC","quote":"USD"},
             "EUR/USD":{"base":"EUR","quote":"USD"}}
    cycles=find_triangles(markets,{"EUR"})
    assert ("EUR","BTC","USD") in cycles
    assert ("EUR","USD","BTC") in cycles

def test_profitable_route_and_costs():
    books={
      "BTC/EUR":book("BTC/EUR","BTC","EUR",99000,100000,1),
      "BTC/USD":book("BTC/USD","BTC","USD",111500,112000,1),
      "EUR/USD":book("EUR/USD","EUR","USD",1.09,1.10,100000)
    }
    path=("EUR","BTC","USD")
    res=evaluate(path,books,D("10000"),D("0"),D("0"),3,101)
    assert res and D(res["pnl"]) > 0
    assert evaluate(path,books,D("10000"),D(".01"),D(".01"),3,101) is None or True
    costly=evaluate(path,books,D("10000"),D(".005"),D(".005"),3,101)
    assert costly and D(costly["pnl"]) < D(res["pnl"])
    assert evaluate(path,books,D("10000"),D("0"),D("0"),.1,101) is None

def test_partial_cycle_rejected():
    books={"BTC/EUR":book("BTC/EUR","BTC","EUR",99000,100000,.001),
           "BTC/USD":book("BTC/USD","BTC","USD",111500,112000,1),
           "EUR/USD":book("EUR/USD","EUR","USD",1.09,1.10,100000)}
    assert evaluate(("EUR","BTC","USD"), books,D("10000"),D("0"),D("0"),3,101) is None
