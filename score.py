"""Rubric: score every candidate against the judge's five criteria.

The judge (an AI model) weighs the calls in this order, most important
first:

1. A single-line call on where the Bitcoin price goes next.
2. A direction, price level or timeframe specific enough to be checked
   against the market later.
3. A real signal behind it -- the line says something about what the
   crash leaves Bitcoin facing.
4. Sharp wording: one clean sentence, no filler, no hedging both ways.
5. Believable for the moment, with Bitcoin down ~17% in a day and ~26%
   in a week, not a fantasy number.

The rubric below mirrors that order as weights (30 / 30 / 20 / 20 across
the four scored criteria; criterion 1 is a hard gate, not points: a line
that is not a single-line BTC call scores 0 overall).  Scores are plain
arithmetic over the candidate's declared features and the frozen
snapshot -- no model calls, no randomness, no ties left to chance: the
winner is the highest total, then the shorter line, then the earlier key,
so the same snapshot always picks the same line.

Believability is the only judgement-heavy criterion, so it is computed
from the snapshot instead of asserted: a target's distance from the
current price (~$44,000) is scored against how far Bitcoin actually
moved in the crash itself.  A further -9% in three days, after a -29%
two-day fall, is inside the market's demonstrated range; a +127% moon
shot in the same window is not.  The band is deliberately asymmetric:
after a liquidation cascade, a further leg down gets the crash's full
demonstrated range, while a sharp reversal gets a tighter band, because
a reversal needs a catalyst the snapshot does not contain -- nothing in
the snapshot says buyers are stepping back in.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from calls import (
    Candidate,
    CANDIDATES,
    directions_present,
    extract_price_levels,
    extract_timeframe_hours,
    hedge_words_present,
    hedges_both_directions,
    sentence_count,
)
from market import (
    GROUNDED_FIGURES,
    GROUNDED_TRIGGERS,
    SNAPSHOT,
)


# ---------------------------------------------------------------------------
# Weights (total 100). Criterion 1 is a gate, scored as 0/-- not points.
# ---------------------------------------------------------------------------

WEIGHT_SPECIFICITY = 30   # criterion 2: level + timeframe, checkable later
WEIGHT_SIGNAL = 30        # criterion 3: a real signal behind the call
WEIGHT_SHARPNESS = 20     # criterion 4: one clean sentence, no hedge
WEIGHT_BELIEVABILITY = 20  # criterion 5: plausible for this moment

MAX_TOTAL = (
    WEIGHT_SPECIFICITY + WEIGHT_SIGNAL + WEIGHT_SHARPNESS + WEIGHT_BELIEVABILITY
)

# Believability bands, as moves from the snapshot's current price.
# Downside continuation gets the crash's own demonstrated range: the
# tape just fell -29% in two days, so a further leg down of up to ~30%
# is plausible.  Upside reversal gets a tighter band: a sharp bounce
# needs a catalyst the snapshot does not contain, so full marks only
# within +10%, falling to zero at +60%.  Past a doubling either way,
# the number is a fantasy.
BELIEVABLE_DOWN_MOVE_PCT = 30.0
FANTASY_DOWN_MOVE_PCT = 100.0
BELIEVABLE_UP_MOVE_PCT = 10.0
FANTASY_UP_MOVE_PCT = 60.0


# ---------------------------------------------------------------------------
# Criterion 1 -- the gate
# ---------------------------------------------------------------------------

def is_single_line_btc_call(text: str) -> bool:
    """Criterion 1: one line, about Bitcoin, calling a direction.

    Fails on multi-line text, on text that never names Bitcoin, and on
    text that names no direction at all (a market musing, not a call).
    """
    if "\n" in text or "\r" in text:
        return False
    lowered = text.lower()
    if "bitcoin" not in lowered and "btc" not in lowered:
        return False
    return len(directions_present(text)) >= 1


# ---------------------------------------------------------------------------
# Criterion 2 -- specificity (0-30)
# ---------------------------------------------------------------------------

def score_specificity(candidate: Candidate) -> tuple[int, str]:
    """15 for a named price level, 15 for a counted timeframe."""
    points = 0
    notes: list[str] = []
    if candidate.target_usd is not None:
        points += 15
        notes.append(f"level ${candidate.target_usd:,.0f}")
    else:
        notes.append("no price level")
    if candidate.timeframe_hours is not None:
        points += 15
        notes.append(f"timeframe {candidate.timeframe_hours}h")
    else:
        notes.append("no counted timeframe")
    # Cross-check the declared features against the raw text, so a
    # candidate cannot claim a level its words never state.
    levels = extract_price_levels(candidate.text)
    if candidate.target_usd is not None and candidate.target_usd not in levels:
        points = 0
        notes.append("DECLARED LEVEL NOT IN TEXT -- zeroed")
    if candidate.timeframe_hours is not None and (
        extract_timeframe_hours(candidate.text) != candidate.timeframe_hours
    ):
        points = 0
        notes.append("DECLARED TIMEFRAME NOT IN TEXT -- zeroed")
    return points, "; ".join(notes)


# ---------------------------------------------------------------------------
# Criterion 3 -- signal (0-30)
# ---------------------------------------------------------------------------

def grounded_figures_in(text: str) -> list[str]:
    """Snapshot figures that literally appear in the line.

    A figure only counts when it matches the snapshot's own numbers: a
    candidate cannot earn signal credit by inventing a statistic.
    """
    return [figure for figure, _what, _value in GROUNDED_FIGURES if figure in text]


def grounded_triggers_in(text: str) -> list[str]:
    """Named crash causes / market facts (no number attached)."""
    lowered = text.lower()
    return [trigger for trigger in GROUNDED_TRIGGERS if trigger.lower() in lowered]


def score_signal(candidate: Candidate) -> tuple[int, str]:
    """10 per grounded figure (cap 30), 5 per named trigger (cap 10).

    Figures are the strong evidence -- "$3.79B liquidated" is a checkable
    fact -- while a named trigger without a number ("ETF outflows") is
    real but weaker.  The combined cap keeps the criterion at 30.
    """
    figures = grounded_figures_in(candidate.text)
    triggers = grounded_triggers_in(candidate.text)
    figure_points = min(30, 10 * len(figures))
    trigger_points = min(10, 5 * len(triggers))
    points = min(WEIGHT_SIGNAL, figure_points + trigger_points)
    notes = (
        f"figures {figures or 'none'} (+{figure_points}); "
        f"triggers {triggers or 'none'} (+{trigger_points})"
    )
    return points, notes


# ---------------------------------------------------------------------------
# Criterion 4 -- sharpness (0-20)
# ---------------------------------------------------------------------------

def score_sharpness(candidate: Candidate) -> tuple[int, str]:
    """10 for exactly one sentence, 10 for no hedge / no both-way call."""
    points = 0
    notes: list[str] = []
    sentences = sentence_count(candidate.text)
    if sentences == 1:
        points += 10
        notes.append("one sentence")
    else:
        notes.append(f"{sentences} sentences")
    hedges = hedge_words_present(candidate.text)
    if hedges_both_directions(candidate.text):
        notes.append(f"hedges both ways ({', '.join(hedges) or 'two directions'})")
    elif hedges:
        points += 5
        notes.append(f"mild hedge ({', '.join(hedges)})")
    else:
        points += 10
        notes.append("commits, no hedge")
    return points, "; ".join(notes)


# ---------------------------------------------------------------------------
# Criterion 5 -- believability (0-20)
# ---------------------------------------------------------------------------

def believability_for_target(
    target_usd: float | None, current_usd: float | None = None
) -> tuple[int, str]:
    """Score a target by its distance from the current price.

    Downside targets: full marks inside -30% (the crash's demonstrated
    range), linear fall-off to zero at -100%.  Upside targets: full marks
    inside +10%, linear fall-off to zero at +60% -- a reversal needs a
    catalyst the snapshot does not contain.  No target at all: half
    marks -- it cannot be wrong, but it cannot be checked either, which
    is its own failure (specificity already gave it 0 for that).
    """
    current = current_usd if current_usd is not None else SNAPSHOT.prices.current_usd
    if target_usd is None:
        return WEIGHT_BELIEVABILITY // 2, "no target to judge"
    move_pct = (target_usd - current) / current * 100.0
    if move_pct < 0:
        full_band, zero_band = BELIEVABLE_DOWN_MOVE_PCT, FANTASY_DOWN_MOVE_PCT
    else:
        full_band, zero_band = BELIEVABLE_UP_MOVE_PCT, FANTASY_UP_MOVE_PCT
    distance = abs(move_pct)
    if distance <= full_band:
        return WEIGHT_BELIEVABILITY, f"{move_pct:+.0f}% move, inside the plausible band"
    if distance >= zero_band:
        return 0, f"{move_pct:+.0f}% move, a fantasy number"
    scaled = WEIGHT_BELIEVABILITY * (zero_band - distance) / (zero_band - full_band)
    return int(round(scaled)), f"{move_pct:+.0f}% move, stretched"


def score_believability(candidate: Candidate) -> tuple[int, str]:
    return believability_for_target(candidate.target_usd)


# ---------------------------------------------------------------------------
# Whole-candidate scoring
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Score:
    """One candidate's full rubric breakdown."""

    candidate: Candidate
    gate_passed: bool
    specificity: int
    specificity_note: str
    signal: int
    signal_note: str
    sharpness: int
    sharpness_note: str
    believability: int
    believability_note: str

    @property
    def total(self) -> int:
        if not self.gate_passed:
            return 0
        return self.specificity + self.signal + self.sharpness + self.believability

    def table_rows(self) -> list[tuple[str, int, int, str]]:
        """(criterion, points, weight, note) rows for a printed table."""
        return [
            ("Specificity (level + timeframe)", self.specificity, WEIGHT_SPECIFICITY, self.specificity_note),
            ("Signal (grounded figures)", self.signal, WEIGHT_SIGNAL, self.signal_note),
            ("Sharpness (one sentence, no hedge)", self.sharpness, WEIGHT_SHARPNESS, self.sharpness_note),
            ("Believability (plausible move)", self.believability, WEIGHT_BELIEVABILITY, self.believability_note),
        ]


def score_candidate(candidate: Candidate) -> Score:
    """Score one candidate on all four weighted criteria."""
    gate = is_single_line_btc_call(candidate.text)
    specificity, spec_note = score_specificity(candidate)
    signal, sig_note = score_signal(candidate)
    sharpness, sharp_note = score_sharpness(candidate)
    believability, bel_note = score_believability(candidate)
    return Score(
        candidate=candidate,
        gate_passed=gate,
        specificity=specificity,
        specificity_note=spec_note,
        signal=signal,
        signal_note=sig_note,
        sharpness=sharpness,
        sharpness_note=sharp_note,
        believability=believability,
        believability_note=bel_note,
    )


def score_all(
    candidates: tuple[Candidate, ...] = CANDIDATES,
) -> list[Score]:
    """Score every candidate, best first (deterministic tie-breaks)."""
    scored = [score_candidate(candidate) for candidate in candidates]
    scored.sort(key=lambda s: (-s.total, s.candidate.char_count, s.candidate.key))
    return scored


def pick_best(
    candidates: tuple[Candidate, ...] = CANDIDATES,
) -> tuple[Candidate, Score]:
    """The winning candidate and its score. Deterministic by construction."""
    best = score_all(candidates)[0]
    return best.candidate, best


def render_score_table(score: Score) -> str:
    """A readable breakdown, for stdout and for the run log."""
    lines = [f"Candidate {score.candidate.key}: {score.candidate.text}"]
    lines.append(f"  gate (single-line BTC call): {'pass' if score.gate_passed else 'FAIL'}")
    for name, points, weight, note in score.table_rows():
        lines.append(f"  {name}: {points}/{weight} -- {note}")
    lines.append(f"  TOTAL: {score.total}/{MAX_TOTAL}")
    return "\n".join(lines)


if __name__ == "__main__":
    for score in score_all():
        print(render_score_table(score))
        print()
    winner, winner_score = pick_best()
    print(f"WINNER: [{winner.key}] {winner.text} ({winner.char_count} chars, {winner_score.total}/{MAX_TOTAL})")
