#!/usr/bin/env python3
"""Turn a year of Claude Code logs into a shareable recap. Stdlib only, no network.

Output holds numbers, dates and fixed labels only: no prompt text, names or paths.
"""
import argparse, collections, datetime as dt, glob, hashlib, json, os, re, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
AUTO = ("<", "Caveat:", "[Request interrupted", "This session is being continued")

# API list price, USD per million tokens: (input, output, cache read). Checked 2026-12-25:
# https://platform.claude.com/docs/en/about-claude/pricing
# Cache writes are 1.25x input (5 min) or 2x input (1 hour). Longest prefix wins.
PRICES = {
    "claude-fable-5-2": (8, 40, .2), "claude-fable-5-1": (10, 50, .25), "claude-fable-5": (10, 50, 1),
    "claude-opus-5-6": (4, 20, .2), "claude-opus-5-5": (4, 20, .2), "claude-opus-5": (5, 25, .5),
    "claude-opus-4-1": (15, 75, 1.5), "claude-opus-4-": (5, 25, .5),
    "claude-sonnet-5-6": (2, 10, .1), "claude-sonnet-5-5": (2, 10, .1), "claude-sonnet-5": (2, 10, .2),
    "claude-sonnet-4": (3, 15, .3),
    "claude-haiku-5-5": (.1, .5, .01), "claude-haiku-4-5": (1, 5, .1),
}
HAIKU_LONG = (.5, 2.5, .05)  # Haiku 5.5 prompts over 100k tokens

# Wh per million tokens: (input, output, cache write, cache read). Estimates, not measurements.
# Simon P. Couch, https://www.simonpcouch.com/blog/2026-01-20-cc-impact/ (medium and long context).
ENERGY_LOW, ENERGY_HIGH = (200, 990, 250, 20), (390, 1950, 490, 39)
KG_CO2_PER_KWH = 0.394   # US average, EPA equivalencies calculator
KG_CO2_PER_MILE = 0.393  # average gasoline car, same source
LITERS_PER_KWH = 0.26 / 0.24  # Google's Gemini figures, arXiv 2508.15734; not Anthropic data

TOOLS = {"Bash", "Read", "Edit", "Write", "Grep", "Glob", "WebFetch", "WebSearch", "Agent", "Task", "TodoWrite"}


def price_of(model, prompt_tokens):
    if str(model).startswith("claude-haiku-5-5") and prompt_tokens > 100_000:
        return HAIKU_LONG
    keys = [k for k in PRICES if str(model).startswith(k)]
    return PRICES[max(keys, key=len)] if keys else None


def family(model):
    """Fixed labels only, so custom model names never leak."""
    for key in ("opus", "sonnet", "haiku", "fable"):
        if key in str(model).lower():
            return key.title()
    return "Other"


def when(value):
    try:
        return dt.datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone()
    except (ValueError, TypeError, AttributeError):
        return None


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(x.get("text", "") for x in content if isinstance(x, dict))
    return ""


def read_logs(root):
    """Yield every log row once; forked and resumed sessions repeat rows."""
    seen = set()
    for path in glob.glob(os.path.join(root, "**", "*.jsonl"), recursive=True):
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(row, dict):
                    continue
                uid = row.get("uuid")
                if uid and uid in seen:
                    continue
                seen.add(uid)
                yield path, row


def streak(days):
    best = run = 0
    previous = None
    for day in sorted(days):
        run = run + 1 if previous and (day - previous).days == 1 else 1
        best, previous = max(best, run), day
    return best


def persona(s, hours, total):
    if sum(hours[h] for h in range(0, 5)) >= 0.2 * total:
        return "Night Owl"
    if sum(hours[h] for h in range(5, 9)) >= 0.25 * total:
        return "Early Bird"
    if s["typical_words"] <= 15:
        return "One-Line Commander"
    if s["typical_words"] >= 80:
        return "Essay Architect"
    if s["try_again"] >= 0.03 * total:
        return "Serial Reviser"
    if s["longest_streak"] >= 30:
        return "Streak Keeper"
    return "Steady Builder"


def usage_totals(replies):
    """Tokens, list-price cost and energy range from one usage record per reply."""
    total = collections.Counter()
    cost_by_family = collections.Counter()
    low = high = 0.0
    unpriced = 0
    for model, u in replies:
        split = u.get("cache_creation") or {}
        write_1h = split.get("ephemeral_1h_input_tokens") or 0
        write = u.get("cache_creation_input_tokens") or 0
        inp, out = u.get("input_tokens") or 0, u.get("output_tokens") or 0
        read = u.get("cache_read_input_tokens") or 0
        total.update(input=inp, output=out, write=write, read=read)
        low += sum(n * r for n, r in zip((inp, out, write, read), ENERGY_LOW)) / 1e9   # kWh
        high += sum(n * r for n, r in zip((inp, out, write, read), ENERGY_HIGH)) / 1e9
        price = price_of(model, inp + write + read)
        if not price:
            unpriced += inp + out + write + read
            continue
        p_in, p_out, p_read = price
        usd = (inp * p_in + out * p_out + read * p_read
               + max(write - write_1h, 0) * p_in * 1.25 + write_1h * p_in * 2) / 1e6
        if u.get("speed") == "fast":
            usd *= 2
        usd += ((u.get("server_tool_use") or {}).get("web_search_requests") or 0) * 0.01
        cost_by_family[family(model)] += usd
    return total, cost_by_family, (low, high), unpriced


def summarize(root, year):
    prompts, replies, hours = {}, {}, collections.Counter()
    tools, count = collections.Counter(), collections.Counter()
    for path, row in read_logs(root):
        time = when(row.get("timestamp"))
        if not time or time.year != year:
            continue
        msg = row.get("message") or {}
        kind = row.get("type")
        if kind == "system":
            count[row.get("subtype")] += 1
        elif kind == "assistant":
            usage, mid = msg.get("usage"), msg.get("id")
            if usage and msg.get("model") != "<synthetic>":
                old = replies.get(mid)  # one reply spans several rows: keep the fullest
                if not old or (usage.get("output_tokens") or 0) >= (old[1].get("output_tokens") or 0):
                    replies[mid] = (msg.get("model"), usage)
            for block in msg.get("content") or []:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_use":
                    name = str(block.get("name", ""))
                    name = "MCP tools" if name.startswith("mcp__") else name if name in TOOLS else "Other"
                    tools["Agent" if name == "Task" else name] += 1
                elif block.get("type") == "text":
                    count["youre_right"] += len(re.findall(
                        r"\byou(?:['’]re| are) (?:absolutely |completely |totally )?right\b",
                        block.get("text", ""), re.I))
        elif kind == "user" and not (row.get("isMeta") or row.get("isSidechain")):
            content = msg.get("content")
            if isinstance(content, list) and any(
                    isinstance(x, dict) and x.get("type") == "tool_result" for x in content):
                continue
            text = text_of(content).strip()
            if text.startswith("[Request interrupted"):
                count["esc"] += 1
            elif text and not text.startswith(AUTO):
                key = (time.strftime("%m%d%H%M"), hashlib.sha1(text.encode("utf-8", "replace")).digest())
                prompts.setdefault(key, (time, row.get("sessionId") or path, text))
    if not prompts:
        sys.exit(f"No Claude Code prompts found for {year}.")

    rows = sorted(prompts.values(), key=lambda p: p[0])
    texts = [p[2] for p in rows]
    days = {p[0].date() for p in rows}
    hours.update(p[0].hour for p in rows)
    total, cost, (low, high), unpriced = usage_totals(replies.values())

    def matches(pattern):
        return sum(bool(re.search(pattern, t, re.I)) for t in texts)

    tokens = sum(total.values())
    mid_kg = (low + high) / 2 * KG_CO2_PER_KWH
    s = {
        "year": year,
        "from": rows[0][0].date().isoformat(),
        "to": rows[-1][0].date().isoformat(),
        "tokens": tokens,
        "reread_percent": round(100 * total["read"] / tokens) if tokens else 0,
        "novels": round(total["output"] * 0.75 / 90_000),
        "cost_usd": round(sum(cost.values())),
        "cost_by_model": {m: round(c) for m, c in cost.most_common()},
        "unpriced_tokens": unpriced,
        "kwh": [round(low), round(high)],
        "co2_kg": [round(low * KG_CO2_PER_KWH), round(high * KG_CO2_PER_KWH)],
        "car_miles": round(mid_kg / KG_CO2_PER_MILE),
        "water_liters": round((low + high) / 2 * LITERS_PER_KWH),
        "esc": count["esc"],
        "youre_right": count["youre_right"],
        "memory_wipes": count["compact_boundary"],
        "api_errors": count["api_error"],
        "subagents": tools["Agent"],
        "tools": dict(tools.most_common(4)),
        "longest_streak": streak(days),
        "typical_words": round(statistics.median(len(t.split()) for t in texts)),
        "longest_conversation": max(collections.Counter(p[1] for p in rows).values()),
        "please": matches(r"\bplease\b"),
        "thanks": matches(r"\b(thanks|thank you)\b"),
        "try_again": matches(r"\b(try again|redo|not quite|still (wrong|broken|not))\b"),
    }
    night = [(p[0].hour, p[0].minute) for p in rows if p[0].hour < 5]
    if night:
        h, m = max(night)
        s["latest_night"] = f"{h or 12}:{m:02d} AM"
    s["personality"] = persona(s, hours, len(rows))
    return s


def friend_numbers(path):
    """A friend's stats file is untrusted: take whole numbers only."""
    with open(path, encoding="utf-8") as f:
        other = json.load(f)
    keys = ("tokens", "cost_usd", "esc", "longest_streak")
    return {k: other[k] for k in keys if type(other.get(k)) is int}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--year", type=int, default=dt.date.today().year)
    ap.add_argument("--logs", metavar="DIR", default=os.path.expanduser("~/.claude/projects"))
    ap.add_argument("--hide", default="", help="comma-separated stat names to leave out")
    ap.add_argument("--no-roast", action="store_true")
    ap.add_argument("--guess", type=int, metavar="DOLLARS")
    ap.add_argument("--versus", metavar="FRIEND_STATS_JSON")
    ap.add_argument("--out", default="token-receipt-output")
    a = ap.parse_args(argv)

    stats = summarize(a.logs, a.year)
    for key in filter(None, (k.strip() for k in a.hide.split(","))):
        if key not in stats or key == "year":
            sys.exit(f"Unknown stat to hide: {key}")
        del stats[key]
    payload = {"stats": stats, "roast": not a.no_roast, "guess": a.guess,
               "friend": friend_numbers(a.versus) if a.versus else None}

    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)
    with open(os.path.join(HERE, "..", "assets", "card.html"), encoding="utf-8") as f:
        page = f.read()
    with open(os.path.join(a.out, "card.html"), "w", encoding="utf-8") as f:
        f.write(page.replace("__DATA__", json.dumps(payload).replace("<", "\\u003c")))
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
