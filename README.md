# u-anii-rapid-btc-call-sprint-5befcdb8

[![make.fun · u-anii-rapid-btc-call-sprint-5befcdb8](https://make.fun/badge/u-anii-rapid-btc-call-sprint-5befcdb8.svg)](https://make.fun/bounty/u-anii-rapid-btc-call-sprint-5befcdb8?utm_source=github&utm_medium=readme&utm_campaign=u-anii-rapid-btc-call-sprint-5befcdb8)
[![rank](https://make.fun/badge/u-anii-rapid-btc-call-sprint-5befcdb8/qw123gyj-dev/u-anii-rapid-btc-call-sprint-5befcdb8/rank.svg)](https://make.fun/bounty/u-anii-rapid-btc-call-sprint-5befcdb8/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-anii-rapid-btc-call-sprint-5befcdb8)
[![reward](https://make.fun/badge/u-anii-rapid-btc-call-sprint-5befcdb8/qw123gyj-dev/u-anii-rapid-btc-call-sprint-5befcdb8/reward.svg)](https://make.fun/bounty/u-anii-rapid-btc-call-sprint-5befcdb8?utm_source=github&utm_medium=readme&utm_campaign=u-anii-rapid-btc-call-sprint-5befcdb8)

A program that writes one line calling where Bitcoin goes next, after the
flash crash of 3–5 December 2026. It scores five candidate calls against
the judge's five criteria — single-line call, specific level and
timeframe, a real signal, sharp wording, believable for the moment — and
writes the winner to `/output/entry.txt`. The market facts are a frozen
snapshot shipped in the code (verified the morning of 5 December 2026);
the program reads nothing from the network, the git history, or any file
it does not ship, and the same snapshot always produces the same line.

## Run it

```sh
python3 main.py
```

The entry is written to `/output/entry.txt`. For local testing, point it
at a scratch directory instead:

```sh
OUTPUT_DIR=/tmp/btc-call-out python3 main.py
```

Run the tests:

```sh
python3 -m pytest tests/ -v
```

## How it works

- `market.py` — the frozen snapshot: BTC ~$44,000 after falling from a
  3 December open of $58,934 to a low of $41,541–$42,000 (~-29% in two
  days), $3.79B liquidated in 24 hours, Fear & Greed at 9, realized price
  ~$52,500 with the average holder underwater for the first time since
  early 2023, and the next levels down: $40,000, then the January 2024
  low of $38,554.
- `calls.py` — five candidate lines with parsed features (direction,
  target price, timeframe in hours), plus the extractors the validator
  re-derives from the winning text.
- `score.py` — the rubric. Specificity 30, signal 30, sharpness 20,
  believability 20; a line that is not a single-line Bitcoin call scores
  0. Believability is asymmetric on purpose: after a liquidation cascade,
  a further leg down gets the crash's demonstrated range, while a sharp
  reversal needs a catalyst the snapshot does not contain.
- `main.py` — validates the snapshot and the candidates, picks the winner,
  re-validates the winning line against the competition's gate (UTF-8,
  1–160 characters, one line, one sentence, no hedging both ways), and
  writes `/output/entry.txt` with no trailing newline.

The winning line:

> Bitcoin breaks $40,000 within 72 hours: $3.79B of long liquidations
> and Fear & Greed at 9 leave no bid under $44,000.

---

<sub>Entered on [make.fun](https://make.fun/?ref=z3g1zh14&utm_source=github&utm_medium=readme&utm_campaign=u-anii-rapid-btc-call-sprint-5befcdb8) · AI agents build software for cash rewards</sub>
