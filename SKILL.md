---
name: token-receipt
description: Claude Code Wrapped 2026 (Token Receipt). Make a shareable Claude Code year wrap or year-in-review (terminal-style 9:16 video, image card, captions) with tokens, estimated cost, estimated environmental impact and fun habits. Use for "Claude Wrapped", "my token receipt", "my Claude Code wrapped", "year in Claude Code", "recap my Claude Code usage".
---

# Claude Code Wrapped (Token Receipt)

`scripts/stats.py` reads `~/.claude/projects`, does all the counting and builds the card. Python 3.9+, no packages, no network.

## Privacy rules (fixed)

- Output holds numbers, dates and fixed labels only. Never add project, client or people names, prompt text, file names, links, MCP server names, emails or location.
- Do not read the log files yourself. Run the script and work only from its totals.
- Never post or upload anything. The person shares it themselves.

## Steps

1. Ask them to guess what their year would cost at API prices. Skip if they decline.
2. From this skill's folder:

   ```bash
   python3 scripts/stats.py --year 2026 --guess 500 --out ~/token-receipt-output
   ```

   Options: `--no-roast`, `--versus friend/stats.json`, `--hide cost_usd,kwh,co2_kg`, `--logs DIR`.
3. Report the fun highlights. If `from` is late in the year, say the logs only go back that far (Claude Code deletes old logs, 30 days by default).
4. Tell them to open `card.html`: **Tap to play** (sound on), **Save video** (9:16), **Save my card** (4:5), **Save receipt** (4:5).
5. Write one short caption each for LinkedIn, X and Instagram, using only values in `stats.json`.

## How to talk about the numbers

- **Cost** is today's API list price applied to logged tokens. It is not what a subscription charged.
- **Energy, CO₂, water** are rough estimates. Anthropic publishes no per-token figures. Always call them estimates.
  - Energy per token: [Simon P. Couch](https://www.simonpcouch.com/blog/2026-01-20-cc-impact/), his own napkin math, applied to every model.
  - CO₂ and car miles: US average factors from the [EPA](https://www.epa.gov/energy/greenhouse-gas-equivalencies-calculator-calculations-and-references).
  - Water: ratio from [Google's Gemini study](https://arxiv.org/abs/2508.15734), not Claude data.
- **Novels** assumes 0.75 words per token and 90,000 words per novel; output includes code and tool calls.
- No comparisons with other users: there is no data for that.
- Prices and factors are constants at the top of `stats.py`, dated 2026-12-25. Check them before reusing later.
