# StackFee Pricing Radar — AI API & No-Code SaaS Pricing Change Radar

**Site #3 of StackFee** · `https://saas-pricing-radar.vercel.app/`

A single-page, JSON-driven static site that tracks the official list prices of **12 AI API, no-code automation and backend platforms** — and shows what your monthly bill would be.

- **Prices verified:** December 19, 2026 (baseline snapshot)
- **Daily check:** `scripts/update_saas_pricing_radar.py` re-fetches every official pricing page and compares price markers against this snapshot
- **No build step, no external requests:** one HTML file (inline CSS/JS) + `data/pricing.json`
- **Original code only; no third-party logos or trademarks as graphics.** Product names are used for identification only.

## What is on the page

| Section | What it does |
| --- | --- |
| Header summary | Verified date, last daily check (UTC), change-status counts, 4 stat cards (platforms, models & plans, verified date, dated watchlist items) |
| **Cost estimator** — *AI API token bill* | Monthly input tokens (M) + monthly output tokens (M) → instant ranking of all 20 models by monthly cost (bar chart + arithmetic breakdown). Presets: chatbot 50M/10M, RAG agent 300M/30M, support bot 20M/5M |
| **Cost estimator** — *Automation operations bill* | Monthly operations/tasks (log slider + number + 10K/50K/100K/500K/1M chips) → cheapest published plan covering that volume for Make, Zapier and n8n Cloud |
| **Live pricing radar** | Category filter (All · AI APIs · No-Code & Automation · Backend & DB) + search + Monthly/Annual billing switch. One card per platform: status chip (`New` / `Updated` / `Unchanged`), verified date, official source link, model or plan table, credit/task ladder (`<details>`), notes, daily-check result, affiliate status |
| **Watchlist** | 4 dated upcoming changes (Gemini 3.8 Flash promo ends Dec 31 2026; Gemini 4 cache writes Jan 12 2027; Zapier MCP free usage ends Jan 5 2027; OpenAI Ultrafast promo ends Feb 28 2027) |
| **Change log** | Baseline entry; the daily script appends `review` entries when a price marker goes missing |
| **Terms worth knowing** | 13 standing rules from the same official pages (long-context thresholds, tokenizer change, off-peak hours, credit expiry, hard caps, spend caps…) |
| Methodology, FAQ (10 Q&A + `FAQPage` JSON-LD), Sources, StackFee cross-links | Creator Fee Calculator (`creator-fee-calculator.vercel.app`), Agency Stack Calculator (`agency-stack-calculator.vercel.app`), `@stackfee_hq` |
| Share link | Category, search, billing, estimator tab and inputs are written into the URL (`?cat=ai-api&billing=annual&tool=ai&in=50&out=10&ops=10000`); **Copy link** copies the current URL. Inputs are also kept in `localStorage` (`spr_state_v1`) |

## Verified platforms & baseline prices (Dec 19, 2026)

### AI APIs — USD per 1M tokens

| Platform | Model | Input | Output | Cached in | Notes |
| --- | --- | ---: | ---: | ---: | --- |
| OpenAI API | GPT-6.3 Astra | $8.00 | $40.00 | $0.40 | short context (≤272K); Long $16 / $60 |
| | GPT-6.2 Sol | $2.00 | $10.00 | $0.10 | Long $4 / $15 |
| | GPT-6.1 Terra | $1.00 | $5.00 | $0.05 | Long $2 / $7.50 |
| | GPT-6 Luna | $0.10 | $0.50 | $0.01 | Long $0.20 / $0.75 |
| Anthropic Claude API | Claude Fable 5.2 | $8.00 | $40.00 | $0.20 | 5m cache write $10 |
| | Claude Opus 5.5 | $4.00 | $20.00 | $0.20 | 5m write $5 |
| | Claude Sonnet 5.5 | $2.00 | $10.00 | $0.10 | 5m write $2.50 |
| | Claude Haiku 5.5 | $0.10 | $0.50 | $0.01 | ≤100K prompt; >100K $0.50 / $2.50 |
| Google Gemini API | Gemini Carbon (`gemini-4-carbon`) | $4.00 | $20.00 | $0.20 | no free tier |
| | Gemini Neon (`gemini-4-neon`) | $3.00 | $15.00 | $0.15 | no free tier |
| | Gemini Helium (`gemini-helium`) | $1.50 | $7.50 | $0.075 | free tier |
| | Gemini Hydrogen (`gemini-4-hydrogen`) | $1.50 | $7.50 | $0.075 | free tier |
| | Gemini 3.8 Flash (`gemini-3.8-flash`) | $0.75 | $3.75 | $0.075 | promo through Dec 31 2026 → $1.50 / $7.50 on Jan 1 2027 |
| | Gemini 3.5 Flash-Lite | $0.30 | $2.50 | $0.03 | free tier |
| xAI Grok API | Grok 4.7 | $2.00 | $6.00 | $0.50 | 500K context; ≥200K $4 / $12 |
| | Grok 4.3 | $1.25 | $2.50 | $0.20 | 1M context; ≥200K $2.50 / $5 |
| DeepSeek API | DeepSeek V4.1 Flash | $0.30 | $1.20 | $0.006 | PEAK rates; off-peak $0.15 / $0.60 (50% off) |
| | DeepSeek V4 Pro | $1.32 | $3.96 | $0.044 | PEAK rates; off-peak $0.66 / $1.98 |
| Mistral AI API | Mistral Large 4 | $0.70 | $2.10 | $0.07 | 1M context |
| | Mistral Small 4 | $0.15 | $0.60 | — | 256K context |

### No-Code & Automation and Backend & DB — per month

| Platform | Plans (monthly / annual per month) |
| --- | --- |
| **Make** | Free $0 (1,000 credits) · Core $16 / $12 · Pro $28 / $21 · Teams $51 / $38 — at 10,000 credits/month; Enterprise custom. Full 43-row credit ladder (1K → 8M credits) in `ladder` |
| **Zapier** | Free $0 (100 tasks) · Professional from $29.99 / $19.99 (750 tasks) · Team from $103.50 / $69 (2,000 tasks) · Enterprise custom. Task ladder 100 → 2M tasks (21 rows) |
| **n8n Cloud** (EUR) | Starter €24 / €20 (2.5K executions) · Pro €60 / €50 (10K; 50K tier €144 / €120) · Business €800 / €667 (40K, **self-hosted only**) · Enterprise custom · Community Edition €0 self-hosted |
| **Bubble** | Free $0 (50K WU) · Starter $39 / $32 (175K WU) · Growth $134 / $119 (250K WU) · Team $399 / $349 (500K WU) · Enterprise custom |
| **Airtable** | Free $0 · Team $24 / $20 per seat · Business $54 / $45 per seat · Enterprise Scale custom |
| **Supabase** | Free $0 · Pro $25 · Team $599 · Enterprise custom (no annual price published; Pro includes $10/mo compute credit) |

### Caveats recorded in the data

- **Make**: prices are the official **US list price** (embedded `variant: "us"` data used by the pricing page's credit slider). Make shows localized prices in some regions (e.g. a Korean browser session showed lower monthly prices); the US list price is used as the baseline.
- **Zapier**: annual prices are only published by tier and were verified for the two entry tiers (Professional 750 tasks $19.99; Team 2,000 tasks $69). Other ladder entries carry `annual: null` (yearly billing is advertised as "Save 33%").
- **n8n**: all prices in EUR (n8n bills in EUR). The automation estimator converts at the xe.com mid-market rate of **1 EUR = 1.0667 USD** (Dec 19, 2026) for ranking only.
- **Bubble**: pricing page is client-side rendered — the daily script can only confirm the page is reachable (HTTP 200); the prices are checked by hand.
- **DeepSeek**: peak / off-peak pricing (peak 01:00–04:00 & 06:00–10:00 UTC Mon–Fri; off-peak 50% off). Table and estimator use **peak** rates.
- **Estimates** are arithmetic on list prices: no prompt caching, batch discounts, off-peak rates, overages, taxes or negotiated pricing.

## Files

| File | Purpose |
| --- | --- |
| `index.html` | The whole site — inline CSS + JS; loads `data/pricing.json` at runtime (`cache: no-store`) |
| `data/pricing.json` | Single source of truth: 12 platforms, 20 models, 27 plans, 68 ladder rows, 4 watchlist items, 13 standing terms, change log, watch markers, FX |
| `scripts/update_saas_pricing_radar.py` | Daily checker (stdlib only). `--dry-run`, `--only id1,id2`, `--json`, `--report-dir reports`, `--timeout` |
| `reports/` | Latest check output (`latest.md` / `latest.json`, dated copies). Not deployed |
| `vercel.json` | Clean URLs, security headers, `no-cache` for `/` and `/data/pricing.json` |
| `robots.txt` · `sitemap.xml` | Allow all + sitemap for `https://saas-pricing-radar.vercel.app/` |
| `.vercelignore` | Keeps `scripts/` and `reports/` out of the deployed site |
| `README.md` | This file |

## data/pricing.json schema (summary)

```
site { id, name, brand, url, tagline }
verified_date, last_updated_utc, last_checked_utc, currency
fx { eur_usd, as_of, source, note }
categories [{ id, label }]
change_status_legend { new, updated, unchanged }
platforms [{
  id, name, category ("ai-api" | "automation" | "backend"), kind ("tokens" | "plans"),
  pricing_unit, verified_date, source_url, source_label,
  change_status ("new" | "updated" | "unchanged"), last_change_note, notes,
  models [{ id, name, role, input, output, cached_input, context, notes }],
  plans  [{ name, monthly, annual, price_unit, included, notes }],
  ladder [{ ops, plan, monthly, annual, self_hosted_only? }],
  ladder_note, ladder_unit, currency ("EUR" for n8n),
  watch { url, render ("server" | "client"), markers [{ label, pattern }], note, last_fingerprint, last_checked_utc },
  last_check { at, status, http, error? },
  affiliate { has_program, connected, program?, url?, code?, commission?, joined_date?, payout?, terms_url?, note }
}]
watchlist [{ date, platform, platform_name, title, detail, source_url }]
standing_terms [{ platform, platform_name, title, detail }]
change_log [{ date, type, platform, platform_name, title, detail }]
affiliates { active, status_note, programs_available }
estimator_defaults { ai_in_m, ai_out_m, ops }
```

## Daily auto-update script

```bash
cd projects/saas-pricing-radar
python3 scripts/update_saas_pricing_radar.py --dry-run          # report only, never writes
python3 scripts/update_saas_pricing_radar.py --report-dir reports   # checks + updates pricing.json
python3 scripts/update_saas_pricing_radar.py --json             # machine-readable report
python3 scripts/update_saas_pricing_radar.py --only make,zapier
```

What it does for each platform: fetch → normalize visible text → look for every regex marker in `platforms[].watch.markers` → compare the page text fingerprint.

| Result | Meaning | What the script writes |
| --- | --- | --- |
| `verified` | all markers found | `last_check`, `watch.last_fingerprint`, `last_checked_utc`; `change_status` → `unchanged` (a platform added today keeps `new`) |
| `review` | at least one expected price marker is missing | `change_status` → `updated`, `last_change_note` names the missing markers, appends a `review` entry to `change_log` |
| `manual` | page reachable but client-rendered (Bubble) | `last_check` + fingerprint only |
| `fetch_failed` | HTTP error / timeout | `last_check` only — `change_status` is **not** changed |

Exit codes: `0` all fine · `1` at least one platform needs review · `2` only fetch failures · `64` data file unreadable.

### Baseline check (2026-12-19)

`python3 scripts/update_saas_pricing_radar.py --report-dir reports` → **12 platforms · verified 11 · manual check 1 (Bubble) · needs review 0 · fetch failed 0** (exit 0). See `reports/latest.md`.

Note: `www.make.com/pricing` returns HTTP 403 to plain `curl` with the `/en/` path; the script uses `https://www.make.com/pricing`, which returns 200 and the US list prices.

## Verification log (quickjs, 2026-12-19)

- `PR.computeTokenCosts(data, 50, 10)` → 20 rows, cheapest: Claude Haiku 5.5 $10.00 (tie with GPT-6 Luna $10.00, ordered by name), then Mistral Small 4 $13.50, DeepSeek V4.1 Flash $27.00, Gemini 3.5 Flash-Lite $40.00 … GPT-6.3 Astra $800.00 (most expensive).
- `PR.computeAutomationCosts(data, ops, "monthly")`:
  - 100 → Make Free $0, Zapier Free $0, n8n Starter €24 ≈ $25.60
  - 1,000 → Make Free $0, n8n Starter €24, Zapier Professional $58.50
  - 2,500 → Make Core $16, n8n Starter €24, Zapier Professional $133.50
  - 10,000 → Make Core $16, n8n Pro €60 ≈ $64.00, Zapier Professional $193.50
  - 50,000 → Make Core $97, n8n Pro €144 ≈ $153.60, Zapier Professional $433.50
  - 100,000 → Make Core $175, Zapier Professional $733.50, n8n custom
  - 500,000 → Make Pro $724, Zapier Professional $2,999, n8n custom
  - 1,000,000 → Make Pro $1,321, Zapier Professional $5,099, n8n custom
  - 8,000,000 → Make Pro $8,491, Zapier custom, n8n custom
  - 9,000,000 → no published plan covers it (all custom)
  - 0 → empty
- Formatting: `fmtUSD(0.0123)` → `$0.0123`, `fmtUSD(0.6)` → `$0.60`, `fmtUSD(1234.567)` → `$1,234.57`; `fmtEUR(60)` → `€60.00`; `fmtCompact(2500)` → `2.5K`, `750000` → `750K`, `1000000` → `1M`.
- The full script was also run against a DOM stub in quickjs (fetch → render): stats 12 / 47 / 4, radar cards for all 12 platforms, 20-row AI chart, 3-vendor ops chart, watchlist, change log and terms all rendered without errors.
- HTML check: all 34 IDs referenced in JS exist; tag parser reports no unclosed or mismatched tags.

## Deploy on Vercel

1. Create the (empty, public) repository `bydooo141-sudo/saas-pricing-radar` on GitHub, then from this folder: `git push -u origin main` (remote is already set to `https://github.com/bydooo141-sudo/saas-pricing-radar.git`).
2. Import the repository at https://vercel.com/new (Framework preset: **Other**, no build command, output directory: root) — or drag-and-drop `downloads/saas-pricing-radar-vercel.zip`.
3. If the Vercel URL is not `https://saas-pricing-radar.vercel.app/`, update the `<link rel="canonical">`, `og:url`, JSON-LD `url`, the `Sitemap:` line in `robots.txt` and the `<loc>` in `sitemap.xml`.
4. Register the site in Google Search Console and submit `/sitemap.xml`.

## Affiliate status

**Make — active (joined Dec 19, 2026).** Affiliate code `stackfee`; link `https://www.make.com/en/register?pc=stackfee`. Terms: 35% of eligible subscription payments for 12 months (first 12 subscription payments made within 12 months of sign-up), up to $10,000 per referral; payout is Wise-only and can be requested at $100+ with 3 unique paying users. In `data/pricing.json` the `make` platform has `affiliate.connected: true` and `affiliate.url`; the page renders that link with `rel="sponsored noopener"`, an "(affiliate)" label and a per-card disclosure, alongside the header/FAQ/footer affiliate disclosures and the `#privacy` Privacy policy section (Make's affiliate terms require a privacy policy that discloses cookies / third-party tracking and how to opt out, and forbid bidding on the "Make" trademark in ads).

**Not connected (plain official links):** Zapier (PartnerStack — application requires PartnerStack Network membership, which requires a LinkedIn profile URL), n8n (PartnerStack — application submitted Dec 19, 2026, declined the same day), Bubble (Impact.com — needs a phone/SMS-verified publisher account).

Never invent affiliate IDs. When another partner link is connected, set `affiliate.connected: true` + `affiliate.url` and add it to `data/pricing.json → affiliates.active`; the page reads those fields.
