#!/usr/bin/env python3
"""Inject the inline offline-fallback pricing JSON into each calculator page.

Each calculator page loads /data/pricing.json live and keeps a small inline copy
of the platforms it needs (in <script type="application/json" id="pricingFallback">)
so it still works if the JSON request fails. Run this after editing pricing.json:

    python3 scripts/inject_fallbacks.py [--check]

--check only reports whether every page's fallback is in sync (exit 1 if not).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "pricing.json"

PAGE_PLATFORMS = {
    "make-vs-zapier.html": ["make", "zapier"],
    "make-vs-n8n.html": ["make", "n8n"],
    "automation-roi-calculator.html": ["make"],
    "openai-vs-claude-api.html": ["openai", "anthropic"],
    "deepseek-vs-openai.html": ["deepseek", "openai"],
    "gemini-vs-openai-api.html": ["google-gemini", "openai"],
    "llm-saas-unit-economics.html": ["openai", "anthropic", "google-gemini", "xai", "deepseek", "mistral"],
    "bubble-workload-calculator.html": ["bubble"],
    "supabase-vs-airtable.html": ["supabase", "airtable"],
}

PATTERN = re.compile(
    r'(<script type="application/json" id="pricingFallback">)(.*?)(</script>)',
    re.S,
)


def build_fallback(data: dict, ids: list[str]) -> str:
    by_id = {p["id"]: p for p in data["platforms"]}
    missing = [i for i in ids if i not in by_id]
    if missing:
        raise SystemExit(f"pricing.json is missing platform(s): {missing}")
    subset = {
        "verified_date": data.get("verified_date"),
        "last_checked_utc": data.get("last_checked_utc"),
        "fx": data.get("fx", {"eur_usd": 1}),
        "platforms": [by_id[i] for i in ids],
    }
    out = json.dumps(subset, ensure_ascii=False, separators=(",", ":"))
    return out.replace("<", "\\u003c").replace(">", "\\u003e")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="report only; exit 1 when out of sync")
    args = ap.parse_args()
    data = json.loads(DATA.read_text(encoding="utf-8"))
    stale = []
    for name, ids in PAGE_PLATFORMS.items():
        path = ROOT / name
        if not path.exists():
            print(f"missing page: {name}")
            stale.append(name)
            continue
        html = path.read_text(encoding="utf-8")
        m = PATTERN.search(html)
        if not m:
            print(f"no pricingFallback block in {name}")
            stale.append(name)
            continue
        payload = build_fallback(data, ids)
        if m.group(2) != payload:
            stale.append(name)
            if not args.check:
                html = html[:m.start(2)] + payload + html[m.end(2):]
                path.write_text(html, encoding="utf-8")
                print(f"updated {name} ({len(payload):,} bytes)")
        else:
            print(f"in sync {name}")
    if args.check and stale:
        print("out of sync: " + ", ".join(stale))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
