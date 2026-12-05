"""Candidate price calls.

Five one-line Bitcoin calls, written against the frozen snapshot in
market.py.  Only one of them is the entry: score.py ranks them against
the judge's five criteria and main.py prints the winner.  The other four
exist so the choice is a real decision, not a hardcoded string -- each
one fails at least one criterion on purpose, and the tests pin the
ranking down.

The candidates, and why each is in the list:

* A -- the intended winner. Downside to the nearest real level ($40,000)
  inside a checkable window (72 hours), with two grounded figures behind
  it ($3.79B of liquidations, Fear & Greed at 9).
* B -- the bounce. Specific level and timeframe, real figures, but it asks
  for a +19% reclaim of the realized price within a week, two days after a
  -29% crash. Specific and signalled, but a stretch to believe.
* C -- the hedge. Names two opposite directions in one line. The judge's
  brief is explicit: no hedging in both directions at once.
* D -- the fantasy. A specific level and timeframe, but $100,000 by Monday
  is +127% in days. Shock value for its own sake; the brief says it does
  not count.
* E -- the vague one. One clean sentence, no hedge, but no level and no
  timeframe: nothing in it could ever be checked against the market.

Every candidate is stored with its parsed features (direction, target
price, timeframe in hours) so the scorer works from data, not from
re-reading the text with fresh regexes each time -- although the feature
extractors below are kept public and tested, because the validator in
main.py re-derives them from the winning text before writing it out.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from market import SNAPSHOT


# ---------------------------------------------------------------------------
# Feature extraction
# ---------------------------------------------------------------------------

# Words that make a line hedge instead of commit.  A line that carries
# both directions ("could bounce or fall", "depending on") is not a call.
HEDGE_WORDS: tuple[str, ...] = (
    "could",
    "might",
    "maybe",
    "perhaps",
    "or",
    "either",
    "depending",
    "unclear",
    "possibly",
)

# Direction words, for the both-directions check.  Verb forms only:
# "crash" as a noun ("digests the crash") is not a direction, so the
# bare noun stays out and only "crashes" counts.
UP_WORDS: tuple[str, ...] = (
    "bounce",
    "bounces",
    "reclaim",
    "reclaims",
    "rally",
    "rallies",
    "rocket",
    "rockets",
    "rise",
    "rises",
    "surge",
    "surges",
    "climb",
    "climbs",
    "recover",
    "recovers",
)
DOWN_WORDS: tuple[str, ...] = (
    "break",
    "breaks",
    "fall",
    "falls",
    "drop",
    "drops",
    "crashes",
    "slide",
    "slides",
    "sink",
    "sinks",
    "tumble",
    "tumbles",
    "take out",
    "takes out",
    "lose",
    "loses",
)

_PRICE_RE = re.compile(r"\$([\d,]+(?:\.\d+)?)")
_TIMEFRAME_RE = re.compile(
    r"within\s+(\d+)\s*(hour|hours|day|days|week|weeks)"
    r"|in\s+(\d+)\s*(hour|hours|day|days|week|weeks)"
    r"|\bby\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b"
    r"|\bnext\s+week\b"
    r"|\bwithin\s+a\s+week\b",
    re.IGNORECASE,
)

_HOURS_PER_UNIT = {"hour": 1, "hours": 1, "day": 24, "days": 24, "week": 168, "weeks": 168}
_WEEKDAY_HOURS = 72  # "by Monday" from a Friday snapshot: ~3 days out.


def extract_price_levels(text: str) -> list[float]:
    """All $-figures in a line, as plain numbers ($3.79B is not a price)."""
    levels: list[float] = []
    for match in _PRICE_RE.finditer(text):
        raw = match.group(1).replace(",", "")
        try:
            value = float(raw)
        except ValueError:
            continue
        # A "B" suffix right after the number means billions, not a price.
        if text[match.end():match.end() + 1].lower() == "b":
            continue
        if value >= 1_000:  # BTC prices, not small figures
            levels.append(value)
    return levels


def extract_timeframe_hours(text: str) -> int | None:
    """The line's timeframe in hours, or None when it has no real one.

    "soon" and "next week" without a number do not count as specific:
    only a counted window ("within 72 hours", "within a week") or a named
    weekday ("by Monday") parses to hours.  "next week" alone is vague
    enough that the scorer treats it as no timeframe.
    """
    lowered = text.lower()
    match = _TIMEFRAME_RE.search(lowered)
    if match is None:
        return None
    if match.group(1) and match.group(2):
        return int(match.group(1)) * _HOURS_PER_UNIT[match.group(2).lower()]
    if match.group(3) and match.group(4):
        return int(match.group(3)) * _HOURS_PER_UNIT[match.group(4).lower()]
    if match.group(5):  # by <weekday>
        return _WEEKDAY_HOURS
    if "within a week" in lowered:
        return 168
    return None  # bare "next week": not specific enough


def sentence_count(text: str) -> int:
    """Number of sentences, ignoring decimal points inside figures.

    "$3.79B" holds a full stop that is not a sentence end, so decimals
    are blanked out before terminators are counted.
    """
    scrubbed = re.sub(r"\d+\.\d+", "N", text)
    terminators = re.findall(r"[.!?]", scrubbed)
    return len(terminators)


def hedge_words_present(text: str) -> list[str]:
    """Hedge words found in the line, in HEDGE_WORDS order."""
    lowered = " " + text.lower() + " "
    found: list[str] = []
    for word in HEDGE_WORDS:
        # "or" must match as a whole word, not inside "for" or "before".
        if re.search(r"\b" + re.escape(word) + r"\b", lowered):
            found.append(word)
    return found


def directions_present(text: str) -> set[str]:
    """Which directions the line names: 'up', 'down', or both."""
    lowered = text.lower()
    found: set[str] = set()
    if any(re.search(r"\b" + re.escape(w) + r"\b", lowered) for w in UP_WORDS):
        found.add("up")
    if any(re.search(r"\b" + re.escape(w) + r"\b", lowered) for w in DOWN_WORDS):
        found.add("down")
    return found


def hedges_both_directions(text: str) -> bool:
    """True when the line points up and down at once, or leans on hedges."""
    if len(directions_present(text)) > 1:
        return True
    return len(hedge_words_present(text)) >= 2


# ---------------------------------------------------------------------------
# Candidates
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Candidate:
    """One candidate line, with its parsed features attached."""

    key: str
    text: str
    direction: str  # "down", "up", "both", or "none"
    target_usd: float | None
    timeframe_hours: int | None
    rationale: str
    signals: tuple[str, ...] = field(default_factory=tuple)

    @property
    def char_count(self) -> int:
        return len(self.text)


# NOTE: the texts are the whole game. Each one is a single sentence; the
# winner must stay inside the 160-character gate with room to spare.
CANDIDATES: tuple[Candidate, ...] = (
    Candidate(
        key="A",
        text=(
            "Bitcoin breaks $40,000 within 72 hours: $3.79B of long "
            "liquidations and Fear & Greed at 9 leave no bid under $44,000."
        ),
        direction="down",
        target_usd=40_000.0,
        timeframe_hours=72,
        rationale=(
            "Nearest real level ($40,000) inside a checkable window, "
            "backed by two snapshot figures: the $3.79B long washout and "
            "extreme fear at 9. A further -9% from ~$44,000 is believable "
            "two days after a -29% crash."
        ),
        signals=("liquidations", "fear_greed"),
    ),
    Candidate(
        key="B",
        text=(
            "Bitcoin reclaims $52,500 within a week as $4B of realized "
            "losses flushes out weak hands and buyers step in at $42,000."
        ),
        direction="up",
        target_usd=52_500.0,
        timeframe_hours=168,
        rationale=(
            "Specific level and timeframe with real figures, but it asks "
            "for +19% in a week right after a -29% two-day crash -- a "
            "stretch to believe from ~$44,000."
        ),
        signals=("realized_losses", "flash_crash_low"),
    ),
    Candidate(
        key="C",
        text=(
            "Bitcoin could bounce to $50,000 or fall to $38,000 next week "
            "depending on ETF outflows and jobs data."
        ),
        direction="both",
        target_usd=None,
        timeframe_hours=None,
        rationale=(
            "Names both directions in one line and leans on 'could', "
            "'or' and 'depending on'. The judge's brief rules out hedging "
            "both ways at once, and 'next week' is no counted window."
        ),
        signals=("etf_outflows", "jobs_data"),
    ),
    Candidate(
        key="D",
        text=(
            "Bitcoin rockets to $100,000 by Monday as quantum fears fade "
            "and buyers flood back in."
        ),
        direction="up",
        target_usd=100_000.0,
        timeframe_hours=72,
        rationale=(
            "Specific level and timeframe, but +127% in three days is a "
            "fantasy number. Shock value for its own sake does not count."
        ),
        signals=("quantum_trigger",),
    ),
    Candidate(
        key="E",
        text=(
            "Bitcoin will move sharply soon as the market digests the crash "
            "and traders watch key levels."
        ),
        direction="none",
        target_usd=None,
        timeframe_hours=None,
        rationale=(
            "One clean sentence with no hedge, but no level and no "
            "timeframe: nothing in it could ever be checked against the "
            "market later."
        ),
        signals=(),
    ),
)


def get_candidate(key: str) -> Candidate:
    """Fetch a candidate by key; KeyError on an unknown key."""
    for candidate in CANDIDATES:
        if candidate.key == key:
            return candidate
    raise KeyError(f"unknown candidate {key!r}")


def check_candidates() -> list[str]:
    """Cross-check the declared features against the texts themselves.

    The scorer trusts the declared target/timeframe, so a mismatch here
    would silently rig the ranking. Returns problems; empty is clean.
    """
    problems: list[str] = []
    for candidate in CANDIDATES:
        levels = extract_price_levels(candidate.text)
        if candidate.target_usd is not None and candidate.target_usd not in levels:
            problems.append(f"{candidate.key}: target ${candidate.target_usd:,.0f} not in text")
        hours = extract_timeframe_hours(candidate.text)
        if candidate.timeframe_hours is not None and hours != candidate.timeframe_hours:
            problems.append(
                f"{candidate.key}: timeframe {candidate.timeframe_hours}h "
                f"but text parses to {hours}h"
            )
        if candidate.timeframe_hours is None and hours is not None:
            problems.append(f"{candidate.key}: declared no timeframe but text has one")
        if sentence_count(candidate.text) != 1:
            problems.append(f"{candidate.key}: not a single sentence")
        if candidate.char_count > 160:
            problems.append(f"{candidate.key}: {candidate.char_count} chars, over the gate")
        if candidate.direction == "both" and not hedges_both_directions(candidate.text):
            problems.append(f"{candidate.key}: declared both-way but no hedge detected")
    # The winner the task wants: a $40,000 call with a timeframe.
    winner_text = CANDIDATES[0].text
    if "$40,000" not in winner_text or extract_timeframe_hours(winner_text) is None:
        problems.append("candidate A must name $40,000 with a timeframe")
    return problems


if __name__ == "__main__":
    for candidate in CANDIDATES:
        print(f"[{candidate.key}] ({candidate.char_count} chars) {candidate.text}")
    problems = check_candidates()
    print("candidate problems:", problems or "none")
    print("snapshot current price:", SNAPSHOT.prices.current_usd)
