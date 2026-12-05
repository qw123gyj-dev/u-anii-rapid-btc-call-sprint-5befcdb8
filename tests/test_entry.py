"""Tests for the Rapid BTC Call Sprint entry.

Run with either of:
    python3 -m pytest tests/ -v
    python3 tests/test_entry.py

Every test uses plain asserts; no network, no fixtures on disk beyond a
temporary output directory.  The suite pins down the four things the
competition grades on:

  * the gate -- the written line is 1-160 chars, one line, one sentence;
  * determinism -- two runs write byte-identical files;
  * the choice -- the rubric picks the $40,000 call with a timeframe;
  * the validator -- it refuses >160 chars, empty text, two sentences,
    and a both-way hedge.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from calls import (  # noqa: E402
    CANDIDATES,
    check_candidates,
    extract_price_levels,
    extract_timeframe_hours,
    get_candidate,
)
from main import EntryError, build_entry, validate_entry, write_entry  # noqa: E402
from market import SNAPSHOT, validate_snapshot  # noqa: E402
from score import pick_best, score_all, score_candidate  # noqa: E402


# ---------------------------------------------------------------------------
# The gate: what the grader will check about the file
# ---------------------------------------------------------------------------

def test_snapshot_is_consistent():
    """The frozen facts must hang together (low < open, etc.)."""
    assert validate_snapshot(SNAPSHOT) == []


def test_candidates_are_consistent():
    """Declared targets/timeframes must match the words in each line."""
    assert check_candidates() == []


def test_entry_char_count():
    """The winning line fits the 1-160 character gate, with room."""
    line, _score = build_entry()
    assert 1 <= len(line) <= 160, f"{len(line)} chars: {line!r}"
    assert len(line) < 160, "winner should not sit on the gate's edge"


def test_entry_is_single_line_utf8():
    """One line, valid UTF-8, no leading/trailing whitespace padding."""
    line, _score = build_entry()
    assert "\n" not in line and "\r" not in line
    assert line.encode("utf-8")
    assert line == line.strip()
    assert line.endswith(".")


def test_entry_names_40000_with_timeframe():
    """The rubric's winner names $40,000 and carries a timeframe."""
    line, _score = build_entry()
    assert "$40,000" in line
    assert extract_timeframe_hours(line) is not None
    assert extract_timeframe_hours(line) == 72


def test_entry_is_a_downside_call():
    """The winner commits to one direction: down, toward $40,000."""
    winner, _score = pick_best()
    assert winner.key == "A"
    assert winner.direction == "down"
    assert winner.target_usd == 40_000.0


def test_entry_carries_real_signal():
    """The winning line states at least one grounded snapshot figure."""
    line, _score = build_entry()
    assert "$3.79B" in line or "Fear & Greed" in line
    levels = extract_price_levels(line)
    assert 40_000.0 in levels


# ---------------------------------------------------------------------------
# The rubric: the ranking must be the intended one, and stable
# ---------------------------------------------------------------------------

def test_ranking_order():
    """A wins; the bounce B is second; the hedge and the vague line trail."""
    ranked = score_all()
    keys = [score.candidate.key for score in ranked]
    assert keys[0] == "A", f"expected A first, got {keys}"
    assert keys[1] == "B", f"expected B second, got {keys}"
    assert ranked[0].total > ranked[1].total
    # The fantasy and the hedge both lose to the two real calls.
    assert ranked[0].total == 100
    assert score_candidate(get_candidate("D")).total < score_candidate(get_candidate("B")).total
    assert score_candidate(get_candidate("C")).total < score_candidate(get_candidate("B")).total


def test_scoring_is_deterministic():
    """Scoring the same candidates twice gives the same totals."""
    first = [(s.candidate.key, s.total) for s in score_all()]
    second = [(s.candidate.key, s.total) for s in score_all()]
    assert first == second


def test_fantasy_call_scores_zero_believability():
    """$100,000 by Monday is a fantasy number: 0 on believability."""
    fantasy = score_candidate(get_candidate("D"))
    assert fantasy.believability == 0


def test_hedge_call_loses_sharpness():
    """The both-way hedge gets no points for committing."""
    hedge = score_candidate(get_candidate("C"))
    assert hedge.sharpness == 10  # one sentence, but no commit points
    assert hedge.specificity == 0  # no single level, no counted timeframe


def test_vague_call_fails_the_gate():
    """The vague line names no direction, so it is not a call at all."""
    vague = score_candidate(get_candidate("E"))
    assert vague.gate_passed is False
    assert vague.total == 0


# ---------------------------------------------------------------------------
# Determinism: two runs, byte-identical files
# ---------------------------------------------------------------------------

def _run_main(out_dir: Path) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["OUTPUT_DIR"] = str(out_dir)
    return subprocess.run(
        [sys.executable, str(REPO_ROOT / "main.py"), "--quiet"],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(REPO_ROOT),
    )


def test_two_runs_identical():
    """Two separate runs write byte-identical entry files."""
    with tempfile.TemporaryDirectory() as tmp:
        first_dir = Path(tmp) / "run1"
        second_dir = Path(tmp) / "run2"
        proc1 = _run_main(first_dir)
        proc2 = _run_main(second_dir)
        assert proc1.returncode == 0, proc1.stderr
        assert proc2.returncode == 0, proc2.stderr
        first = (first_dir / "entry.txt").read_bytes()
        second = (second_dir / "entry.txt").read_bytes()
        assert first == second, "runs disagree -- entry is not deterministic"
        assert first.decode("utf-8")
        assert 1 <= len(first.decode("utf-8")) <= 160


def test_write_entry_creates_dir_and_matches_line():
    """write_entry creates the directory and writes exactly the line."""
    line, _score = build_entry()
    with tempfile.TemporaryDirectory() as tmp:
        out_dir = Path(tmp) / "nested" / "output"
        path = write_entry(line, out_dir)
        assert path.read_text(encoding="utf-8") == line
        # No trailing newline: the file is exactly the entry.
        assert path.read_bytes() == line.encode("utf-8")


# ---------------------------------------------------------------------------
# The validator: what it must refuse
# ---------------------------------------------------------------------------

def test_validator_rejects_over_160_chars():
    """A 161-character single sentence fails the gate."""
    prefix = "Bitcoin breaks $40,000 within 72 hours: "
    too_long = prefix + "x" * (161 - len(prefix) - 1) + "."
    assert len(too_long) == 161
    try:
        validate_entry(too_long)
    except EntryError as exc:
        assert "161 characters" in str(exc)
    else:
        raise AssertionError("validator accepted a 161-char line")


def test_validator_rejects_empty():
    """Empty and whitespace-only lines fail the gate."""
    for bad in ("", "   ", "\n"):
        try:
            validate_entry(bad)
        except EntryError:
            pass
        else:
            raise AssertionError(f"validator accepted {bad!r}")


def test_validator_rejects_two_sentences():
    """Two sentences in one line fail the one-sentence rule."""
    two = "Bitcoin breaks $40,000 within 72 hours. Fear is extreme."
    try:
        validate_entry(two)
    except EntryError as exc:
        assert "one sentence" in str(exc)
    else:
        raise AssertionError("validator accepted two sentences")


def test_validator_rejects_both_way_hedge():
    """A line pointing up and down at once fails the gate."""
    hedge = "Bitcoin could bounce to $50,000 or fall to $38,000 next week."
    try:
        validate_entry(hedge)
    except EntryError as exc:
        assert "both directions" in str(exc)
    else:
        raise AssertionError("validator accepted a both-way hedge")


def test_validator_rejects_multiline():
    """A newline anywhere fails the single-line rule."""
    multi = "Bitcoin breaks $40,000 within 72 hours.\nFear is extreme."
    try:
        validate_entry(multi)
    except EntryError as exc:
        assert "single line" in str(exc)
    else:
        raise AssertionError("validator accepted a multi-line entry")


def test_validator_accepts_decimals():
    """$3.79B's decimal point is not a sentence end."""
    line, _score = build_entry()
    assert validate_entry(line) == line


def test_all_candidates_fit_the_gate():
    """Every candidate on the list is gate-valid on its own terms."""
    for candidate in CANDIDATES:
        assert 1 <= candidate.char_count <= 160, candidate.key


# ---------------------------------------------------------------------------
# Plain runner: `python3 tests/test_entry.py`
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    tests = [
        value
        for name, value in sorted(globals().items())
        if name.startswith("test_") and callable(value)
    ]
    failures = 0
    for test in tests:
        try:
            test()
        except Exception as exc:  # noqa: BLE001 -- report and continue
            failures += 1
            print(f"FAIL {test.__name__}: {exc}")
        else:
            print(f"PASS {test.__name__}")
    print(f"{len(tests) - failures}/{len(tests)} passed")
    raise SystemExit(1 if failures else 0)
