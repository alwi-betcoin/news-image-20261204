# The Friday Meridian

[![make.fun · news-image-20261204](https://make.fun/badge/news-image-20261204.svg)](https://make.fun/bounty/news-image-20261204?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261204)
[![rank](https://make.fun/badge/news-image-20261204/alwi-betcoin/news-image-20261204/rank.svg)](https://make.fun/bounty/news-image-20261204/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261204)
[![reward](https://make.fun/badge/news-image-20261204/alwi-betcoin/news-image-20261204/reward.svg)](https://make.fun/bounty/news-image-20261204?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261204)

A one-page newspaper front page summing up the world's news of
**Friday 4 December 2026** — 43 stories across 6 continents, drawn and
typeset entirely in code.

## The day's three big stories

- **Washington** — The US Senate grills Nvidia chief Jensen Huang in his
  first public hearing, over chips smuggled to China; Senator Warren calls
  Trump's Nvidia stock holdings a "huge corruption scandal".
- **Beijing** — Kim Jong Un concludes his first state visit to China after
  meeting Xi Jinping; the two pledged closer ties.
- **Kyiv** — Russian strikes kill 25 across Ukraine, hitting a shopping
  centre and the opera house area; the German embassy in Kyiv is damaged.

Below them: twelve more illustrated stories, the day in ten numbers, a
world map of where it happened, the day rolling westward across five
zones, and 34 more stories in "Also on Friday". Every story happened, or
was first reported, on Friday 4 December 2026.

## How it is built

- `gen.js` — Node standard library only. Draws the whole 1024x1024 front
  page with a hand-designed 5x7 bitmap font, table-driven scene painters
  and a hand-built PNG encoder (deterministic DEFLATE included), and writes
  `entry.png`.
- `main.py` — Python standard library only. Re-implements the same drawing
  independently, validates the PNG chunk by chunk (signature, IHDR,
  per-chunk CRCs, full IDAT decompression, IEND, no trailing data, under
  1 MiB), then writes the bytes directly to `entry.png` inside
  `MAKEFUN_OUTPUT_DIR`. Both programs produce byte-identical output.

## Run

```sh
node gen.js
mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
```

## Sources

Reuters, AP, AFP, BBC, Al Jazeera, Bloomberg, Straits Times, PINA.

## Bounty

https://make.fun/bounty/news-image-20261204
