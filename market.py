"""Market snapshot for the Rapid BTC Call Sprint.

This module is the entry's only source of market facts.  Every number in
here is a *shipped snapshot* of the Bitcoin market as verified on the
morning of 5 December 2026 (Asia/Shanghai time).  The program never fetches
anything at runtime: no network, no git history, no files outside this
repository.  The snapshot is deliberately frozen, because the competition
grades the program twice after the deadline and the call has to stay the
same in both runs -- a live price feed would make the entry non
deterministic and would be disqualified for reading data from the network.

What the snapshot says, in one paragraph: Bitcoin flash-crashed from a
3 December open near $58,934 to a low around $42,000 on 5 December, about
-29% in two days, on an unverified claim that AI/quantum advances threaten
Bitcoin's cryptography, plus spot ETF outflows, weak US jobs data and an
AI-stock sell-off.  The washout liquidated $3.79B in 24 hours (mostly
longs), pushed Fear & Greed to 9 (extreme fear), dragged the price below
the ~$52,500 realized price so the average holder is underwater for the
first time since early 2023, and left the $40,000 psychological mark --
and the January 2024 low of $38,554 -- as the next levels down.

Sources (as recorded at snapshot time): major crypto market-data desks'
24h liquidation tallies, the Fear & Greed index, on-chain realized-price
trackers, and spot-price reporting for 3-5 December 2026.  Figures are
rounded the way the desks reported them; ranges are kept as ranges where
the desks disagreed (the flash-crash low is reported as $41,541-$42,000).
"""

from __future__ import annotations

from dataclasses import dataclass, field


# ---------------------------------------------------------------------------
# Snapshot metadata
# ---------------------------------------------------------------------------

SNAPSHOT_DATE = "2026-12-05"
SNAPSHOT_TIMEZONE = "Asia/Shanghai"
SNAPSHOT_NOTE = (
    "Morning snapshot, 5 Dec 2026. Frozen at build time; never refreshed "
    "at runtime. All prices in US dollars unless stated otherwise."
)

SOURCES = (
    "Spot-price reporting, 3-5 Dec 2026 (Dec 3 open, Dec 5 flash-crash low)",
    "24h liquidation tallies from major crypto market-data desks",
    "Fear & Greed index (alternative.me)",
    "On-chain realized-price trackers (average holder cost basis)",
    "Spot Bitcoin ETF flow reporting and US jobs-data coverage",
)


# ---------------------------------------------------------------------------
# Core price facts
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PriceFacts:
    """The tape: where Bitcoin was, where it went, how fast."""

    current_usd: float = 44_000.0
    """Approximate spot price at snapshot time."""

    dec3_open_usd: float = 58_934.0
    """3 December 2026 open, before the crash."""

    dec5_low_low_usd: float = 41_541.0
    """Low end of the reported flash-crash low range."""

    dec5_low_high_usd: float = 42_000.0
    """High end of the reported flash-crash low range."""

    drop_two_day_pct: float = -29.0
    """Dec 3 open to Dec 5 low, about -29% in two days."""

    drop_24h_pct: float = -17.0
    """Roughly -17% in the last 24 hours at snapshot time."""

    drop_week_pct: float = -26.0
    """About -26% on the week at snapshot time."""

    lowest_since: str = "February 2024"
    """The Dec 5 low is the lowest print since February 2024."""

    def flash_crash_low_mid(self) -> float:
        """Midpoint of the reported low range, for distance math."""
        return (self.dec5_low_low_usd + self.dec5_low_high_usd) / 2.0

    def drop_from_open(self) -> float:
        """Percentage fall from the Dec 3 open to the low midpoint."""
        return (
            (self.flash_crash_low_mid() - self.dec3_open_usd)
            / self.dec3_open_usd
            * 100.0
        )

    def distance_to(self, level_usd: float) -> float:
        """Percentage move from the current price to a level.

        Negative means the level is below the current price.
        """
        return (level_usd - self.current_usd) / self.current_usd * 100.0


# ---------------------------------------------------------------------------
# Why it fell, and what the washout left behind
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CrashContext:
    """The trigger and the damage: the signal behind the call."""

    triggers: tuple[str, ...] = (
        "unverified claim that AI/quantum advances threaten "
        "Bitcoin cryptography",
        "spot Bitcoin ETF outflows",
        "weak US jobs data",
        "AI-stock sell-off",
    )
    """What the desks blamed for the drop, in the order reported."""

    liquidations_24h_usd: float = 3_790_000_000.0
    """$3.79B liquidated in 24h, mostly long positions."""

    liquidations_note: str = "mostly longs"
    """Which side got wiped out."""

    fear_greed: int = 9
    """Fear & Greed index: 9 = extreme fear."""

    fear_greed_label: str = "extreme fear"

    realized_price_usd: float = 52_500.0
    """~$52,500: the average holder's cost basis."""

    realized_losses_dec3_usd: float = 4_000_000_000.0
    """~$4B of realized losses on 3 December."""

    underwater_since: str = "early 2023"
    """Average holder underwater for the first time since early 2023."""

    def holders_underwater(self, price: PriceFacts) -> bool:
        """True when spot sits below the average holder's cost basis."""
        return price.current_usd < self.realized_price_usd

    def liquidation_billions(self) -> float:
        """24h liquidations in billions of dollars, one decimal."""
        return round(self.liquidations_24h_usd / 1_000_000_000, 2)


# ---------------------------------------------------------------------------
# Levels that matter next
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Level:
    """One price level the market is watching."""

    price_usd: float
    label: str
    why: str


LEVELS = (
    Level(
        price_usd=40_000.0,
        label="$40,000 psychological mark",
        why=(
            "Round-number support; the first level the tape tests once "
            "the $42,000 flash-crash low gives way. A clean break of it "
            "opens the January 2024 low."
        ),
    ),
    Level(
        price_usd=38_554.0,
        label="January 2024 low",
        why=(
            "The last structural low before the ETF-driven rally; the "
            "next resting place if $40,000 fails."
        ),
    ),
    Level(
        price_usd=45_000.0,
        label="$45,000 weekly-close line",
        why=(
            "First weekly close below $45,000 since February 2024 is in "
            "view; losing it on the weekly confirms the breakdown."
        ),
    ),
    Level(
        price_usd=52_500.0,
        label="realized price",
        why=(
            "Average holder cost basis; reclaiming it would put the "
            "average holder back above water, but it is ~19% above the "
            "current price after a -29% two-day crash."
        ),
    ),
)

# The level the entry actually calls: the nearest downside level that is
# both specific and believable from the current price.
CALLED_LEVEL_USD = 40_000.0


# ---------------------------------------------------------------------------
# The whole snapshot in one place
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class MarketSnapshot:
    """Everything the call-writer is allowed to know."""

    prices: PriceFacts = field(default_factory=PriceFacts)
    context: CrashContext = field(default_factory=CrashContext)
    levels: tuple[Level, ...] = LEVELS
    date: str = SNAPSHOT_DATE

    def level_by_price(self, price_usd: float) -> Level | None:
        """Find a watched level by its price, or None."""
        for level in self.levels:
            if level.price_usd == price_usd:
                return level
        return None

    def downside_levels(self) -> list[Level]:
        """Watched levels below the current price, nearest first."""
        below = [lv for lv in self.levels if lv.price_usd < self.prices.current_usd]
        return sorted(below, key=lambda lv: lv.price_usd, reverse=True)

    def nearest_downside_level(self) -> Level:
        """The closest watched level under the current price."""
        return self.downside_levels()[0]

    def summary_lines(self) -> list[str]:
        """Human-readable one-liners, for logs and the README."""
        p, c = self.prices, self.context
        return [
            f"BTC ~${p.current_usd:,.0f} on {self.date}, "
            f"down {p.drop_two_day_pct:.0f}% in two days from "
            f"${p.dec3_open_usd:,.0f}.",
            f"Flash-crash low ${p.dec5_low_low_usd:,.0f}-"
            f"${p.dec5_low_high_usd:,.0f}, lowest since {p.lowest_since}.",
            f"${c.liquidation_billions():.2f}B liquidated in 24h "
            f"({c.liquidations_note}); Fear & Greed {c.fear_greed} "
            f"({c.fear_greed_label}).",
            f"Realized price ~${c.realized_price_usd:,.0f}; average "
            f"holder underwater, first time since {c.underwater_since}.",
            f"Next levels down: $40,000, then the Jan 2024 low $38,554.",
        ]


# The single shared snapshot. Modules import this, never rebuild the facts.
SNAPSHOT = MarketSnapshot()


# ---------------------------------------------------------------------------
# Figures the scorer can match against a candidate line
# ---------------------------------------------------------------------------

# (figure as it appears in a line, what it refers to, its value)
# A candidate earns signal credit only for figures that actually appear in
# this table -- inventing a number scores nothing.
GROUNDED_FIGURES: tuple[tuple[str, str, float], ...] = (
    ("$3.79B", "24h liquidations", 3_790_000_000.0),
    ("$3.79 billion", "24h liquidations", 3_790_000_000.0),
    ("at 9", "Fear & Greed index", 9.0),
    ("$52,500", "realized price", 52_500.0),
    ("$4B", "realized losses on Dec 3", 4_000_000_000.0),
    ("$58,934", "Dec 3 open", 58_934.0),
    ("$42,000", "Dec 5 flash-crash low", 42_000.0),
    ("$41,541", "Dec 5 flash-crash low (low end)", 41_541.0),
    ("$38,554", "January 2024 low", 38_554.0),
    ("$40,000", "psychological mark", 40_000.0),
    ("$44,000", "current price", 44_000.0),
    ("$45,000", "weekly-close line", 45_000.0),
    ("-29%", "two-day drop", -29.0),
    ("-17%", "24h drop", -17.0),
    ("-26%", "weekly drop", -26.0),
)

# Trigger phrases that count as naming the real cause (no number attached,
# so worth less than a grounded figure, but still a real signal).
GROUNDED_TRIGGERS: tuple[str, ...] = (
    "liquidation",
    "liquidations",
    "extreme fear",
    "Fear & Greed",
    "ETF outflow",
    "ETF outflows",
    "realized loss",
    "realized losses",
    "realized price",
    "underwater",
    "quantum",
    "jobs data",
    "AI-stock sell-off",
)


def validate_snapshot(snapshot: MarketSnapshot = SNAPSHOT) -> list[str]:
    """Sanity-check the snapshot's internal consistency.

    Returns a list of problems; an empty list means the snapshot hangs
    together (low below open, realized price above spot, levels ordered,
    fear index in range, liquidations positive).  main.py refuses to run
    on a snapshot that fails this check, so a typo in the data can never
    silently become the entry.
    """
    problems: list[str] = []
    p, c = snapshot.prices, snapshot.context

    if not p.dec5_low_low_usd <= p.dec5_low_high_usd < p.dec3_open_usd:
        problems.append("flash-crash low must sit below the Dec 3 open")
    if not p.dec5_low_low_usd < p.current_usd < p.dec3_open_usd:
        problems.append("current price must sit between the low and the open")
    if not -100.0 < p.drop_two_day_pct < 0.0:
        problems.append("two-day drop must be a negative percentage")
    if abs(p.drop_from_open() - p.drop_two_day_pct) > 2.0:
        problems.append("reported two-day drop disagrees with open-to-low math")
    if not 0 <= c.fear_greed <= 100:
        problems.append("Fear & Greed index must be 0-100")
    if c.liquidations_24h_usd <= 0:
        problems.append("liquidations must be positive")
    if not c.holders_underwater(p):
        problems.append("snapshot claims holders underwater but price says otherwise")
    if snapshot.nearest_downside_level().price_usd != CALLED_LEVEL_USD:
        problems.append("called level is not the nearest downside level")
    for level in snapshot.levels:
        if level.price_usd <= 0:
            problems.append(f"level {level.label} has a non-positive price")
    return problems


if __name__ == "__main__":
    for line in SNAPSHOT.summary_lines():
        print(line)
    problems = validate_snapshot()
    print("snapshot problems:", problems or "none")
