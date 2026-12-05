"""Rapid BTC Call Sprint -- entry program.

Wires the three modules together:

    market.py  -- the frozen 5 Dec 2026 snapshot (the only facts allowed)
    calls.py   -- five candidate one-line calls, with parsed features
    score.py   -- the judge's five criteria as a deterministic rubric

main.py validates the snapshot, scores every candidate, takes the winner,
validates the winning line against the competition's gate (UTF-8, 1-160
characters, one line, one sentence, no both-way hedge), and writes it to
``/output/entry.txt`` -- the one file the grader reads.

Output path: the harness mounts ``/output``.  For local testing, set
``OUTPUT_DIR`` to a scratch directory; the program creates it when it
does not exist.  The file is written with no trailing newline, so its
byte count is exactly the entry's character count -- the gate measures
the file, and a stray newline would be a character the judge reads.

Determinism: same snapshot in, same line out.  No clock reads, no
randomness, no network, no files outside this repository.  Run it twice
and the two files are byte-identical (the test suite checks this).

Usage:
    python3 main.py                 # writes /output/entry.txt
    OUTPUT_DIR=/tmp/out python3 main.py
    python3 main.py --quiet         # write the file, print only the line
    python3 main.py --dry-run       # score and validate, write nothing
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# The modules live beside this file; make the import work no matter which
# directory the harness invokes us from.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from calls import (  # noqa: E402
    check_candidates,
    extract_timeframe_hours,
    hedges_both_directions,
    sentence_count,
)
from market import SNAPSHOT, validate_snapshot  # noqa: E402
from score import MAX_TOTAL, pick_best, render_score_table, score_all  # noqa: E402


# ---------------------------------------------------------------------------
# The gate, as the competition states it
# ---------------------------------------------------------------------------

MIN_CHARS = 1
MAX_CHARS = 160
DEFAULT_OUTPUT_DIR = "/output"
OUTPUT_FILENAME = "entry.txt"


class EntryError(ValueError):
    """A line that fails the competition's gate, with the reason attached."""


def validate_entry(text: str) -> str:
    """Check a line against the gate; return it unchanged or raise.

    The checks, in the order the gate applies them:
      * a real string, not empty or whitespace-only
      * 1-160 characters (the gate counts the file's characters)
      * a single line (no newline or carriage return anywhere)
      * UTF-8 encodable (the gate reads the file as UTF-8 text)
      * exactly one sentence (decimals like $3.79 do not count as ends)
      * no hedging in both directions at once (the judge's criterion 4)
    """
    if not isinstance(text, str):
        raise EntryError(f"entry must be text, got {type(text).__name__}")
    if not text.strip():
        raise EntryError("entry is empty or whitespace-only")
    if not MIN_CHARS <= len(text) <= MAX_CHARS:
        raise EntryError(
            f"entry is {len(text)} characters, gate allows {MIN_CHARS}-{MAX_CHARS}"
        )
    if "\n" in text or "\r" in text:
        raise EntryError("entry must be a single line")
    try:
        text.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise EntryError(f"entry is not UTF-8 text: {exc}") from exc
    if sentence_count(text) != 1:
        raise EntryError(
            f"entry must be one sentence, found {sentence_count(text)}"
        )
    if hedges_both_directions(text):
        raise EntryError("entry hedges in both directions at once")
    if extract_timeframe_hours(text) is None and "$" not in text:
        raise EntryError("entry names neither a price level nor a timeframe")
    return text


# ---------------------------------------------------------------------------
# Build pipeline
# ---------------------------------------------------------------------------

def build_entry() -> tuple[str, object]:
    """Validate the data, score the candidates, return (line, score).

    Raises EntryError when the snapshot, the candidates, or the winning
    line fails a check -- main() turns that into a non-zero exit, and
    nothing is written.
    """
    snapshot_problems = validate_snapshot(SNAPSHOT)
    if snapshot_problems:
        raise EntryError(
            "market snapshot failed validation: " + "; ".join(snapshot_problems)
        )
    candidate_problems = check_candidates()
    if candidate_problems:
        raise EntryError(
            "candidate list failed validation: " + "; ".join(candidate_problems)
        )
    winner, winner_score = pick_best()
    line = validate_entry(winner.text)
    return line, winner_score


def write_entry(line: str, output_dir: str | os.PathLike[str]) -> Path:
    """Write the line to <output_dir>/entry.txt, no trailing newline."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / OUTPUT_FILENAME
    # newline="" keeps the write byte-exact; encoding="utf-8" is the gate.
    with open(out_path, "w", encoding="utf-8", newline="") as handle:
        handle.write(line)
    return out_path


def output_dir_from_env() -> str:
    """Where to write: OUTPUT_DIR when set, else the harness /output."""
    return os.environ.get("OUTPUT_DIR") or DEFAULT_OUTPUT_DIR


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    """Run the pipeline; 0 on success, 1 when the gate refuses the line."""
    parser = argparse.ArgumentParser(
        description="Write the Rapid BTC Call Sprint entry to /output/entry.txt."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="score and validate, but write no file",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="print only the winning line",
    )
    parser.add_argument(
        "--out-dir",
        default=None,
        help="output directory (overrides OUTPUT_DIR and /output)",
    )
    args = parser.parse_args(argv)

    try:
        line, winner_score = build_entry()
    except EntryError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if not args.quiet:
        print("Market snapshot (5 Dec 2026, frozen):")
        for summary_line in SNAPSHOT.summary_lines():
            print(f"  {summary_line}")
        print()
        for score in score_all():
            print(render_score_table(score))
            print()
        print(
            f"WINNER: [{winner_score.candidate.key}] "
            f"{winner_score.total}/{MAX_TOTAL} -- {len(line)} chars"
        )

    if args.dry_run:
        if not args.quiet:
            print("(dry run -- nothing written)")
        else:
            print(line)
        return 0

    out_dir = args.out_dir or output_dir_from_env()
    out_path = write_entry(line, out_dir)
    if args.quiet:
        print(line)
    else:
        print(f"Wrote {out_path} ({len(line)} chars, {len(line.encode('utf-8'))} bytes)")
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
