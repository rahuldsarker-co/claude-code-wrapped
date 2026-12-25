# Claude Code Wrapped 2026: your year in review (Token Receipt)

An unofficial Claude Wrapped for Claude Code. See your 2026 year wrap: tokens used, what it would cost at list price, a rough carbon footprint and your coding habits, as a terminal-style video, a share card and a receipt.

## Install

```bash
git clone https://github.com/rahuldsarker-co/claude-code-wrapped ~/.claude/skills/token-receipt
```

Then in Claude Code, ask: `make my Claude Code Wrapped`.

Or run it without Claude, and open `token-receipt-output/card.html`:

```bash
python3 ~/.claude/skills/token-receipt/scripts/stats.py
```

Needs Python 3.9 or newer. No packages. Tested on macOS only.

## Run it soon

Claude Code deletes local logs after 30 days by default, so you may see only recent activity. The card shows the dates it covers. Raise `cleanupPeriodDays` in your Claude Code settings to keep more.

## Privacy

Everything is counted on your computer. The script makes no network calls. The output holds numbers, dates and fixed labels: no prompts, file names or project names. If you ask Claude to run the skill, Claude sees the totals. Nothing is posted for you.

## What the numbers mean

- **Cost** is the API list price (checked 2026-12-25) applied to your logged tokens. It is not what a subscription charged.
- **Energy, CO2 and water are rough estimates.** Anthropic publishes no per-token figures. Sources: [energy per token](https://www.simonpcouch.com/blog/2026-01-20-cc-impact/) (one developer's napkin math), [CO2 factors](https://www.epa.gov/energy/greenhouse-gas-equivalencies-calculator-calculations-and-references) (US average), [water ratio](https://arxiv.org/abs/2508.15734) (Google's Gemini, not Claude).

## Options

`--year 2026`, `--guess 500`, `--no-roast`, `--hide cost_usd,co2_kg`, `--versus friend-stats.json`, `--logs DIR`, `--out DIR`

## Test

```bash
cd ~/.claude/skills/token-receipt && python3 -m unittest discover -s scripts
```

Unofficial. Not affiliated with or endorsed by Anthropic. MIT license.
