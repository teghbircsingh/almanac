"""What a list of entries adds up to: shares, cost, cash and gains.

Exact fractions are used throughout, so nothing is lost to rounding. Shares bought first are sold
first (FIFO), which is what US brokers assume unless told otherwise.
"""

from dataclasses import dataclass, field
from datetime import date
from fractions import Fraction

KINDS = ("buy", "sell", "deposit", "withdrawal", "dividend", "interest", "fee", "split")
EXTERNAL = ("deposit", "withdrawal")  # money crossing the edge of the portfolio
# On one day a split comes first, because trades that day are already in new shares.
ORDER = {"split": 0, "deposit": 1, "dividend": 2, "interest": 2, "fee": 2, "buy": 3, "sell": 4,
         "withdrawal": 5}  # fmt: skip
ROUNDING = Fraction(1, 1000)  # brokers round fractional shares, so allow this much
SAME_SPLIT_DAYS = 30


class LedgerError(ValueError):
    """The entries contradict each other. The message is safe to show."""

    def __init__(self, message: str, entry_id: int | None = None):
        super().__init__(message)
        self.entry_id = entry_id


@dataclass(frozen=True)
class Entry:
    id: int
    kind: str
    day: str
    amount: Fraction  # change in cash, fees included
    security_id: int | None = None
    quantity: Fraction = Fraction(0)
    fees: Fraction = Fraction(0)


@dataclass(frozen=True)
class Split:
    """A split from the price source: ratio is new shares for each old one."""

    security_id: int
    day: str
    ratio: Fraction


@dataclass
class Lot:
    day: str
    shares: Fraction
    cost: Fraction


@dataclass
class Income:
    realized: Fraction = Fraction(0)
    dividends: Fraction = Fraction(0)


def apart(a: str, b: str) -> int:
    return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)


@dataclass
class Book:
    """Entries replayed in order. `advance` moves forward to the end of a day."""

    entries: list[Entry]
    splits: list[Split] = field(default_factory=list)
    tracks_cash: bool = True

    def __post_init__(self) -> None:
        self.lots: dict[int, list[Lot]] = {}
        self.income: dict[int | None, Income] = {}
        self.cash = self.interest = self.fees = self.trade_fees = Fraction(0)
        self.flows: list[tuple[str, Fraction]] = []  # money put in is plus, taken out is minus
        self.lowest_cash: tuple[str, Fraction] | None = None  # first day below zero
        events = [((s.day, 0, 0), s) for s in self.splits]
        events += [((e.day, ORDER[e.kind], e.id), e) for e in self.entries]
        self._events = sorted(events, key=lambda pair: pair[0])
        self._next = 0

    def advance(self, day: str | None = None) -> "Book":
        """Apply everything up to and including `day`, or everything there is."""
        while self._next < len(self._events):
            (when, *_), event = self._events[self._next]
            if day is not None and when > day:
                break
            self._split(event) if isinstance(event, Split) else self._apply(event)
            self._next += 1
            last_today = self._next == len(self._events) or self._events[self._next][0][0] != when
            if last_today and self.lowest_cash is None and self.cash <= Fraction(-1, 100):
                self.lowest_cash = (when, self.cash)
        return self

    def shares(self, security_id: int) -> Fraction:
        return sum((lot.shares for lot in self.lots.get(security_id, [])), Fraction(0))

    def cost(self, security_id: int) -> Fraction:
        return sum((lot.cost for lot in self.lots.get(security_id, [])), Fraction(0))

    def held(self) -> list[int]:
        return [s for s in self.lots if self.shares(s) > Fraction(1, 10000)]

    def put_in(self) -> Fraction:
        """Everything put in, minus everything taken out."""
        return sum((amount for _, amount in self.flows), Fraction(0))

    def _split(self, split: Split) -> None:
        for lot in self.lots.get(split.security_id, []):
            lot.shares *= split.ratio

    def _recorded_split(self, e: Entry) -> None:
        # The price source's version is exact and has the right day, so it wins.
        if any(s.security_id == e.security_id and apart(s.day, e.day) <= SAME_SPLIT_DAYS
               for s in self.splits):  # fmt: skip
            return
        before = self.shares(e.security_id)
        if before <= 0 or before + e.quantity <= 0:
            raise LedgerError(f"The split on {e.day} needs shares held before it.", e.id)
        self._split(Split(e.security_id, e.day, (before + e.quantity) / before))

    def _apply(self, e: Entry) -> None:
        if e.kind == "split":
            return self._recorded_split(e)
        if e.kind in EXTERNAL:
            if self.tracks_cash:
                self.cash += e.amount
                self.flows.append((e.day, e.amount))
            return None
        income = self.income.setdefault(e.security_id, Income())
        if e.kind == "buy":
            self.lots.setdefault(e.security_id, []).append(Lot(e.day, e.quantity, -e.amount))
            self.trade_fees += e.fees
        elif e.kind == "sell":
            income.realized += e.amount - self._take(e)
            self.trade_fees += e.fees
        elif e.kind == "dividend":
            income.dividends += e.amount
        elif e.kind == "interest":
            self.interest += e.amount
        else:
            self.fees -= e.amount
        if self.tracks_cash:
            self.cash += e.amount
        elif e.amount:
            self.flows.append((e.day, -e.amount))
        return None

    def _take(self, e: Entry) -> Fraction:
        """Remove sold shares, oldest first, and return what they had cost."""
        held = self.shares(e.security_id)
        if e.quantity > held + ROUNDING:
            raise LedgerError(
                f"This sells {float(e.quantity):g} shares on {e.day}, but only "
                f"{float(held):g} were held then.", e.id)  # fmt: skip
        left, cost = min(e.quantity, held), Fraction(0)
        lots = self.lots.get(e.security_id, [])
        while left > 0:
            lot = lots[0]
            part = min(left, lot.shares)
            share_of_cost = lot.cost * part / lot.shares
            cost += share_of_cost
            lot.cost -= share_of_cost
            lot.shares -= part
            left -= part
            if lot.shares == 0:
                lots.pop(0)
        return cost
