# StackFee Pricing Radar — AI API & No-Code SaaS Pricing Change Radar

**Site #3 of StackFee** · `https://saas-pricing-radar.vercel.app/`

A static, JSON-driven site that tracks the official list prices of **12 AI API, no-code automation and backend platforms** — with the main Pricing Radar plus **9 dedicated comparison & cost calculators (10 pages total)**, all reading live rates from `data/pricing.json`.

- **Prices verified:** December 19, 2026 (baseline snapshot)
- **Daily check:** `scripts/update_saas_pricing_radar.py` re-fetches every official pricing page and compares price markers against this snapshot
- **No build step, no external requests:** inline CSS/JS on `/` + shared `assets/calc.css` / `assets/calc.js` for the calculators + `data/pricing.json` (each calculator also embeds an inline offline fallback)
- **Original code only; no third-party logos or trademarks as graphics.** Product names are used for identification only.

## The 10 pages

| URL | Page | What it does |
| --- | --- | --- |
| `/` | **Pricing Radar** | 12 platforms' verified prices, AI token + automation operations estimator, category search, watchlist, change log, terms |
| `/make-vs-zapier` | Make vs Zapier Cost Calculator | Multi-step workflows → Make credits vs Zapier tasks (triggers free), cheapest plan, annual billing, 12-month cost curve, **Make affiliate CTA** |
| `/make-vs-n8n` | Make vs n8n Cost Calculator | n8n bills per execution regardless of steps vs Make per operation: steps slider, crossover step count, 12-month curve, **Make affiliate CTA** |
| `/automation-roi-calculator` | Automation ROI & Break-Even | Hours saved/week × hourly rate − maintenance − Make plan − setup → monthly net, payback days, 12-month cumulative net, ROI %, **Make affiliate CTA** |
| `/openai-vs-claude-api` | OpenAI vs Claude API Calculator | Input/output tokens, cache hit rate, Claude 1.25× cache-write premium, 50% batch toggle, all 8 models + tier-rank head-to-head |
| `/deepseek-vs-openai` | DeepSeek vs OpenAI Unit Cost & Margin | Active users, requests/day, tokens, cache hits, DeepSeek off-peak share → spend per 1,000 users, cache savings, gross margin at target price |
| `/gemini-vs-openai-api` | Gemini vs OpenAI Long-Context Calculator | Prompt length 32K–1M: OpenAI 272K Long-rate cliff (all tokens) vs Gemini flat 1M pricing, batch 50%, Gemini 3.8 Flash price-date toggle (post-promo default since Jan 1 2027) |
| `/llm-saas-unit-economics` | AI SaaS Per-Seat Margin Calculator | Blended routing of 3 models (frontier/mid/budget %), turns/day, base + RAG tokens, cache hit, Stripe 2.9% + $0.30, infra → gross margin per seat, routing & price sensitivity |
| `/bubble-workload-calculator` | Bubble Workload Units Calculator | Page loads, searches × records returned, writes, workflow actions, API calls, scheduled jobs vs Starter/Growth/Team WU + $0.30/1,000 WU overage; **editable estimated WU weights** |
| `/supabase-vs-airtable` | Supabase vs Airtable TCO Calculator | Airtable per-editor seat plan fit (row caps) vs Supabase Pro $25 + MAU/disk/egress overages → monthly cost, 12-month TCO, cumulative curve |

Every calculator has: all-10-page navigation, scenario presets (Solo Indie Hacker · 10-Person Agency · High-Volume AI SaaS), instant breakdown table, methodology/assumptions box, official source links, FAQ + `FAQPage` JSON-LD, FTC affiliate disclosure, and a `#privacy` section. Inputs are saved in the browser's localStorage per page (`sf_<slug>_v1`); nothing is sent anywhere.

## What is on the main page (`index.html`)

| Section | What it does |
| --- | --- |
| Header summary | Verified date, last daily check (UTC), change-status counts, 4 stat cards (platforms, models & plans, verified date, dated watchlist items) |
| **Cost estimator** — *AI API token bill* | Monthly input tokens (M) + monthly output tokens (M) → instant ranking of all 20 models by monthly cost (bar chart + arithmetic breakdown). Presets: chatbot 50M/10M, RAG agent 300M/30M, support bot 20M/5M |
| **Cost estimator** — *Automation operations bill* | Monthly operations/tasks (log slider + number + 10K/50K/100K/500K/1M chips) → cheapest published plan covering that volume for Make, Zapier and n8n Cloud |
| **Live pricing radar** | Category filter (All · AI APIs · No-Code & Automation · Backend & DB) + search + Monthly/Annual billing switch. One card per platform: status chip (`New` / `Updated` / `Unchanged`), verified date, official source link, model or plan table, credit/task ladder (`<details>`), notes, daily-check result, affiliate status |
| **Watchlist** | 3 dated upcoming changes (Gemini 4 cache writes Jan 12 2027; Zapier MCP free usage ends Jan 5 2027; OpenAI Ultrafast promo ends Feb 28 2027). Gemini 3.8 Flash promo ended Dec 31 2026 and is recorded in the change log |
| **Price Change Archive (`#changelog`)** | Every baseline snapshot, verified price change and daily check result from `data/pricing.json` `change_log`, newest first — the same entries are published as an RSS 2.0 feed at `/feed.xml` (subscribe link + head autodiscovery on all 10 pages) |
| **Email alerts (`#alerts`)** | Free Buttondown newsletter — **Get Weekly & Breaking Pricing Alerts**: accessible email form (`#bd-email`, labelled, required, `autocomplete=email`) posting to `https://buttondown.com/api/emails/embed-subscribe/stackfee` (double opt-in), sitting right above `#changelog`; `#privacy` discloses Buttondown as the email processor with its privacy-policy link |
| **StackFee hub cross-links (`#stackfee-tools`)** | Contextual cards pointing to Site #1 Creator Fee Calculator (`creator-fee-calculator.vercel.app`) and Site #2 Agency Stack Calculator (`agency-stack-calculator.vercel.app`); the 9 calculator pages carry the same two cross-link cards in their related section |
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
| | Gemini 3.8 Flash (`gemini-3.8-flash`) | $1.50 | $7.50 | $0.15 | standard rate from Jan 1 2027 (promo $0.75 / $3.75 ended Dec 31 2026) |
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
| `index.html` | Main Pricing Radar — inline CSS + JS; loads `data/pricing.json` at runtime (`cache: no-store`) |
| `make-vs-zapier.html` · `make-vs-n8n.html` · `automation-roi-calculator.html` · `openai-vs-claude-api.html` · `deepseek-vs-openai.html` · `gemini-vs-openai-api.html` · `llm-saas-unit-economics.html` · `bubble-workload-calculator.html` · `supabase-vs-airtable.html` | The 9 calculator pages (clean URLs without `.html`). Each loads `data/pricing.json` live and carries an inline `#pricingFallback` copy of the platforms it needs (generated by `scripts/inject_fallbacks.py`) |
| `assets/calc.css` | Shared stylesheet for the 9 calculators (same design tokens as `index.html`) |
| `assets/calc.js` | Shared helpers: formatting, `SR.extract`, `SR.pickPlan` (cheapest ladder row), SVG line chart, input wiring, live-with-fallback `SR.loadPricing`, localStorage |
| `data/pricing.json` | Single source of truth: 12 platforms, 20 models, 27 plans, 68 ladder rows, 3 watchlist items, 14 standing terms, change log, watch markers, FX, plus structured `calc` metadata used by the calculators |
| `scripts/update_saas_pricing_radar.py` | Daily checker (stdlib only). `--dry-run`, `--only id1,id2`, `--json`, `--report-dir reports`, `--timeout`, `--feed`, `--feed-only` (rebuild `feed.xml` without fetching). Every non-dry-run check also rewrites `feed.xml` |
| `feed.xml` | RSS 2.0 feed of `change_log` entries (generated by the daily script; served at `/feed.xml` with `application/rss+xml`) |
| `scripts/inject_fallbacks.py` | Re-injects each page's inline `#pricingFallback` from `data/pricing.json` (`--check` verifies sync) |
| `scripts/prerender.py` | Pre-renders the default calculation results into the static HTML of all 10 pages (runs each page's own JS in QuickJS and writes the default KPI/table/chart values into the HTML; `--check` verifies they are in sync). Run after `inject_fallbacks.py` |
| `scripts/build_go_redirects.py` · `scripts/affiliate_redirects.json` | Routes every `a[data-affiliate]` link (static and the JS-rendered Make links on `/`) through a static first-party `/go/make/<page>` redirect page; `--check` verifies affiliate hrefs, redirect pages, manifest, robots.txt and sitemap are in sync |
| `go/make/*.html` | Generated redirect pages (`noindex, nofollow`, 4 pages: `/go/make/home`, `/go/make/make-vs-zapier`, `/go/make/make-vs-n8n`, `/go/make/automation-roi-calculator`): load `/_vercel/insights/script.js` so the visit is counted as a page view in Vercel Web Analytics, queue an `affiliate_redirect` event, then `location.replace()` to the exact original `https://www.make.com/en/register?pc=stackfee` after ~200 ms; `<meta http-equiv="refresh" content="1;url=…">` and a manual Continue link are the no-JS fallbacks |
| `scripts/test_calculators.py` | Automated test suite: HTML structure/links/JSON-LD checks, feed.xml + #changelog + cross-link checks, prerender sync check, `/go/` redirect page checks (exact Make URL, noindex, analytics script, robots/sitemap exclusion, no direct affiliate anchors), quickjs math tests for every calculator (defaults, zero, max, grid), and a quickjs DOM-stub smoke test with preset + input events |
| `reports/` | Latest check output (`latest.md` / `latest.json`, dated copies). Not deployed |
| `vercel.json` | Clean URLs, security headers, `no-cache` for `/`, calculator pages and `/data/pricing.json`, short cache for `/assets/` |
| `robots.txt` · `sitemap.xml` | Allow all (with `Disallow: /go/`) + sitemap with all 10 URLs for `https://saas-pricing-radar.vercel.app/` (no `/go/` URLs) |
| `.vercelignore` | Keeps `scripts/` and `reports/` out of the deployed site (assets are deployed) |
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

### Calculator metadata added inside `platforms[]` (read by the 9 pages)

- `openai.calc`: `batch_discount_pct: 50`, `long_context_threshold_tokens: 272000`; each model has `long_input`, `long_output` (Long rate applied to all tokens above 272K).
- `anthropic.calc`: `batch_discount_pct: 50`, `cache_write_5m_multiplier: 1.25`, `cache_write_1h_multiplier: 2.0`; Claude Haiku 5.5 has `long_threshold_tokens: 100000`, `long_input/long_output/long_cached_input`.
- `google-gemini.calc`: `batch_discount_pct: 50`; Gemini 3.8 Flash has `promo_input/promo_output`, `promo_until`, `post_promo_input/post_promo_output`, `post_promo_from`.
- `deepseek.calc`: `off_peak_multiplier: 0.5`, peak-hours text.
- `bubble.calc`: `wu_overage_per_1000: 0.30`, `wu_weights` (published per-activity WU entry costs used as editable defaults), source URL; plans carry `wu_included`.
- `airtable.plans[].caps`: `max_editors`, `records_per_base`, `storage_gb`, `automation_runs_month` (hard caps).
- `supabase.calc`: `pro` (base, MAU/disk/egress included amounts and overage rates, file storage, compute credit), `free` limits, `team_base: 599`.

The daily script loads the JSON, changes only its own keys and writes it back, so these extra fields are preserved. After any manual price edit run `python3 scripts/inject_fallbacks.py` and `python3 scripts/test_calculators.py`.

## Verification log — 9 calculators (2026-12-20)

`python3 scripts/test_calculators.py` → **ALL CHECKS PASSED**:

- **HTML checks** on `index.html` + 9 pages: tag balance, duplicate ids, every `getElementById`/`$('id')` reference exists, JSON-LD parses (WebApplication + BreadcrumbList + FAQPage), internal links resolve, all-10-page nav on every page, `#privacy`, affiliate disclosure, meta description/canonical, fallback JSON equals the `pricing.json` subset.
- **Math (quickjs, real `pricing.json` subset)** — default + zero + max + grid cases per calculator, all numeric outputs finite (no NaN/Infinity):
  - Make vs Zapier: 5 workflows × 30 runs × 5 steps → 22,500 credits → Core 40K $51; 18,000 tasks → Professional 50K $433.50; Make cheaper by $382.50/mo. Annual billing makes $51→$38 and Zapier tiers without published annual price fall back to monthly.
  - Make vs n8n: 20,000 executions × 6 steps → 120,000 credits → Core 150K $175 vs n8n Pro 50K €144 ≈ $153.60; crossover at **5 steps**. At 60,000 executions n8n has no published cloud tier → Make Pro 500K $724.
  - Automation ROI: 12 h/wk × $45, 2 h maintenance → 50 net h → $2,250 − Core $16 = $2,234/mo net, 3-day payback on $200 setup, 12-mo ROI 6,788%.
  - OpenAI vs Claude: 100M in / 20M out, 60% cache → GPT-6 Luna $14.60 vs Claude Haiku 5.5 $15.60 (Claude 1.25× write premium); batch halves to $7.30 / $7.80; 100% cache hit → Haiku $1.00 input.
  - DeepSeek vs OpenAI: 1,000 users × 8 req/day × (1,500 in / 400 out) → 243,200 req, 364.8M in / 97.28M out; DeepSeek Flash $155.78 (30% off-peak ×0.85) vs OpenAI Luna $71.99; per-1,000-users and margins verified.
  - Gemini vs OpenAI: 128K prompt × 10,000 req → Gemini 3.5 Flash-Lite $409 vs GPT-6 Luna $133; at 273K GPT-6 Luna switches to Long $0.20/$0.75 → $553.50; Gemini 3.8 Flash at the standard $1.50/$7.50 from Jan 1 2027 (toggle shows the old promo $0.75/$3.75).
  - LLM SaaS unit economics: $29/seat, 100 seats, 15 turns/day, 3,500 in (1,500 + 2,000 RAG) / 500 out, 50% cache, 20/50/30 routing → model cost $5.203/seat, Stripe $1.141, infra $1.50, margin 72.95%, $2,115.59/mo gross profit.
  - Bubble WU: default 120,500 WU → Starter $39; 10-Person Agency 426,000 WU → Starter $114.30, Growth $186.80, Team $399 → Starter cheapest; weights editable and default back to `pricing.json`.
  - Supabase vs Airtable: 10 editors / 40,000 rows → Airtable Team $240 vs Supabase Pro $25 → 12-mo $2,880 vs $300; 30 seats / 120K rows / 250K MAU / 30 GB / 600 GB egress → Airtable Business $1,620 vs Supabase $546.75; 600K rows → Airtable custom.
- **DOM smoke test (quickjs stub)**: every page boots through `SR.loadPricing` fallback, renders a non-empty primary result, survives every preset chip click and every range/checkbox change event, and renders no `NaN`.
- `python3 scripts/update_saas_pricing_radar.py --dry-run --only make,bubble` → Make verified 3/3, Bubble manual (client-rendered) — daily checker still works with the extended `pricing.json`.
- `python3 scripts/inject_fallbacks.py --check` → all 9 pages in sync.

### Structural addendum (2026-12-20): RSS feed, Price Change Archive, hub cross-links, pre-rendered defaults

- `feed.xml` — RSS 2.0 feed generated from `data/pricing.json` `change_log` by `scripts/update_saas_pricing_radar.py` (rewritten on every non-dry-run check; `--feed-only` regenerates it without fetching). Live at `https://saas-pricing-radar.vercel.app/feed.xml` (HTTP 200, `application/rss+xml; charset=utf-8`, valid XML, 1 item for the baseline snapshot). Every page head carries `<link rel="alternate" type="application/rss+xml">`.
- `#changelog` on `/` — **Price Change Archive** section (same `change_log` entries, newest first, prerendered into the static HTML + RSS subscribe link).
- Hub cross-links — `#stackfee-tools` section on `/` and two contextual cards in the related section of all 9 calculators pointing to Site #1 (`creator-fee-calculator.vercel.app`) and Site #2 (`agency-stack-calculator.vercel.app`).
- `scripts/prerender.py` — runs each page's own JS in QuickJS and writes the default KPI values, tables and charts into the static HTML of all 10 pages (`--check` verifies sync). `scripts/test_calculators.py` now checks feed.xml, the `#changelog` section, the cross-links, KPI placeholders and prerender sync; all checks pass.
- After any pricing edit run: `inject_fallbacks.py` → `prerender.py` → `test_calculators.py` (the daily action notes were updated to match).

### Email alert subscription (2026-12-20): Buttondown

- Buttondown account signed up with Google OAuth (`bydooo141@gmail.com`), newsletter username **`stackfee`**, display name **StackFee Pricing Radar**, free plan (0 billable subscribers). Public page: `https://buttondown.com/stackfee`; embed endpoint: `https://buttondown.com/api/emails/embed-subscribe/stackfee`.
- `#alerts` section on `/` (right above `#changelog`): heading **Get Weekly & Breaking Pricing Alerts**, `<form method="post" action="https://buttondown.com/api/emails/embed-subscribe/stackfee">` with a visible `<label for="bd-email">`, `type="email"`, `required`, `autocomplete="email"`, `aria-describedby="alertNote"`, and a `btn btn-key` submit button. Double opt-in is enabled on the Buttondown side (public subscriptions on, welcome email on); subscribers confirm via the Buttondown confirmation email.
- `#privacy` updated (December 20, 2026): new **Email alerts (Buttondown)** subsection naming Buttondown (Buttondown, Inc.) as the processor with a link to `https://buttondown.com/legal/privacy`, describing double opt-in, unsubscribe and deletion; intro and "Your choices and contact" paragraphs amended so the "no personal information" claim stays accurate.
- Buttondown dashboard reminder: the account email address still shows "Confirm your email address — You'd need to verify your email address to fully activate your newsletter" (the confirmation email goes to `bydooo141@gmail.com`).

### Live browser verification (2026-12-20)

- All 10 URLs return HTTP 200 on `https://saas-pricing-radar.vercel.app/` (plus `/assets/calc.css`, `/assets/calc.js`, `/data/pricing.json`, `/sitemap.xml`); every calculator shows the “Live rates from data/pricing.json · verified Dec 19, 2026” badge and its default result.
- Opened every URL in Chrome: 0 broken layouts; each page carries the 10-link calculator nav; default results match the quickjs test numbers (e.g. Make vs Zapier: Make $51.00 vs Zapier $433.50; Make vs n8n: n8n $153.60 vs Make $175, crossover at 5 steps; OpenAI vs Claude: GPT-6 Luna $14.60 vs Claude Haiku 5.5 $15.60; DeepSeek vs OpenAI: $71.99 per 1,000 users; Gemini vs OpenAI: GPT-6 Luna $133.00/mo vs Gemini 3.5 Flash-Lite $409.00; AI SaaS margin 73.0%; Bubble 120,500 WU → Starter $39; Supabase $300/yr vs Airtable $2,880/yr).
- Responsive check via iframes at 390 px and 1100 px: no horizontal overflow on any page after the mobile fixes (index category tabs wrap; segmented-control labels wrap inside narrow input panels; calc assets served with `must-revalidate`). Screenshots: `browser/make-vs-zapier-desktop-*.png`, `browser/openai-vs-claude-desktop-*.png`, `browser/bubble-workload-desktop-*.png`, `browser/make-vs-zapier-mobile-*.png`, `browser/make-vs-zapier-mobile-results-*.png`, `browser/make-vs-zapier-mobile-table-*.png`, `browser/gemini-vs-openai-mobile-*.png`.
- Commit history: `11f911f` (9 calculators), `1b04c69` (mobile wrap fix), `31b3075` (asset cache header), `f089971` (seg label wrap).

### Feed enrichment + weekly supplement check (2026-12-21 KST)

- `change_log` gained 10 dated `2026-12-20` entries: one per new calculator page (Make vs Zapier, Make vs n8n, Automation ROI, OpenAI vs Claude, DeepSeek vs OpenAI, Gemini vs OpenAI, LLM SaaS Unit Economics, Bubble WU, Supabase vs Airtable) plus the Korea-eligible merchant-of-record comparison on StackFee #1 (Paddle, Polar, Dodo Payments, Creem, Gumroad, Payhip; checked Dec 20, 2026). The baseline snapshot entry is kept.
- `build_feed()` now honours an optional `url` field on a `change_log` entry for the item `<link>` (falls back to `/#changelog`), so calculator items link straight to their page. `feed.xml` was rebuilt with `--feed-only` and `#changelog` in `index.html` was re-rendered to match. `last_updated_utc` = `2026-12-20T21:35:56Z` → RSS `lastBuildDate` Sun, 20 Dec 2026 21:35:56 GMT.
- Weekly price supplement check (2026-12-21 06:35 KST): `--dry-run` → 12 platforms verified 11 · manual 1 (Bubble) · review 0 · fetch failed 0 (no changes). See `scheduled-actions/🔎-웹툴-요금제-변동-주간-점검/notes.md`.

## Daily auto-update script

```bash
cd projects/saas-pricing-radar
python3 scripts/update_saas_pricing_radar.py --dry-run          # report only, never writes
python3 scripts/update_saas_pricing_radar.py --report-dir reports   # checks + updates pricing.json + feed.xml
python3 scripts/update_saas_pricing_radar.py --json             # machine-readable report
python3 scripts/update_saas_pricing_radar.py --only make,zapier
python3 scripts/update_saas_pricing_radar.py --feed-only        # rebuild feed.xml from pricing.json (no fetch)
```

After manual price edits: `python3 scripts/inject_fallbacks.py` → `python3 scripts/prerender.py` → `python3 scripts/test_calculators.py`.

What it does for each platform: fetch → normalize visible text → look for every regex marker in `platforms[].watch.markers` → compare the page text fingerprint.

| Result | Meaning | What the script writes |
| --- | --- | --- |
| `verified` | all markers found | `last_check`, `watch.last_fingerprint`, `last_checked_utc`; `change_status` → `unchanged` (a platform added today keeps `new`) |
| `review` | at least one expected price marker is missing | `change_status` → `updated`, `last_change_note` names the missing markers, appends a `review` entry to `change_log` (and the RSS `feed.xml`) |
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
