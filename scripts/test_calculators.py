#!/usr/bin/env python3
"""Automated checks for StackFee Pricing Radar: index + 9 calculator pages.

Runs pure calculator logic in quickjs (Python package) against the real
data/pricing.json subset and edge cases, and statically checks the HTML
(tag balance, duplicate ids, JS id references, JSON-LD, internal links, nav).

Usage: python3 scripts/test_calculators.py
Exit 0 when every check passes.
"""
from __future__ import annotations

import email.utils
import json
import math
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

import quickjs

ROOT = Path(__file__).resolve().parent.parent
DATA = json.loads((ROOT / "data" / "pricing.json").read_text(encoding="utf-8"))
CALC_JS = (ROOT / "assets" / "calc.js").read_text(encoding="utf-8")
SITE1 = "https://creator-fee-calculator.vercel.app/"
SITE2 = "https://agency-stack-calculator.vercel.app/"

SLUGS = [
    "make-vs-zapier", "make-vs-n8n", "automation-roi-calculator", "openai-vs-claude-api",
    "deepseek-vs-openai", "gemini-vs-openai-api", "llm-saas-unit-economics",
    "bubble-workload-calculator", "supabase-vs-airtable",
]
PLATFORMS = {
    "make-vs-zapier": ["make", "zapier"],
    "make-vs-n8n": ["make", "n8n"],
    "automation-roi-calculator": ["make"],
    "openai-vs-claude-api": ["openai", "anthropic"],
    "deepseek-vs-openai": ["deepseek", "openai"],
    "gemini-vs-openai-api": ["google-gemini", "openai"],
    "llm-saas-unit-economics": ["openai", "anthropic", "google-gemini", "xai", "deepseek", "mistral"],
    "bubble-workload-calculator": ["bubble"],
    "supabase-vs-airtable": ["supabase", "airtable"],
}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

FAILS: list[str] = []
SCRIPT_BLOCK_RE = re.compile(r"<script\b[^>]*>.*?</script\s*>", re.IGNORECASE | re.DOTALL)


def markup_only(html: str) -> str:
    """HTML with <script> blocks removed — anchors built inside JS strings are not real page links."""
    return SCRIPT_BLOCK_RE.sub("", html)


def fail(msg: str) -> None:
    FAILS.append(msg)
    print("  FAIL:", msg)


def check(cond: bool, msg: str) -> None:
    if not cond:
        fail(msg)


# ---------------------------------------------------------------- HTML checks
class Checker(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, int]] = []
        self.ids: list[str] = []
        self.hrefs: list[str] = []
        self.scripts: list[dict] = []
        self._script: dict | None = None
        self.tags: dict[str, int] = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "a" and "href" in a:
            self.hrefs.append(a["href"])
        self.tags[tag] = self.tags.get(tag, 0) + 1
        if tag == "script":
            self._script = {"attrs": a, "body": ""}
        if tag not in VOID:
            self.stack.append((tag, self.getpos()[0]))

    def handle_startendtag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "a" and "href" in a:
            self.hrefs.append(a["href"])

    def handle_endtag(self, tag):
        if tag == "script" and self._script is not None:
            self.scripts.append(self._script)
            self._script = None
        if tag in VOID:
            return
        if not self.stack:
            fail(f"unexpected closing </{tag}>")

        top, line = self.stack.pop()
        if top != tag:
            fail(f"tag mismatch: <{top}> (line {line}) closed by </{tag}> at line {self.getpos()[0]}")

    def handle_data(self, data):
        if self._script is not None:
            self._script["body"] += data


def html_checks(path: Path, slug: str | None) -> dict:
    html = path.read_text(encoding="utf-8")
    c = Checker()
    c.feed(html)
    c.close()
    name = path.name
    print(f"[html] {name}")
    check(not c.stack, f"{name}: unclosed tags {c.stack[:5]}")
    dupes = sorted({i for i in c.ids if c.ids.count(i) > 1})
    check(not dupes, f"{name}: duplicate ids {dupes}")
    check("/*__FALLBACK__*/" not in html, f"{name}: fallback placeholder was not injected")
    # JSON-LD
    ld_blocks = [s["body"] for s in c.scripts if s["attrs"].get("type") == "application/ld+json"]
    check(len(ld_blocks) >= 1, f"{name}: no JSON-LD block")
    for block in ld_blocks:
        try:
            ld = json.loads(block)
        except Exception as exc:  # noqa: BLE001
            fail(f"{name}: invalid JSON-LD: {exc}")
            continue
        if slug:
            types = [n.get("@type") for n in ld.get("@graph", [])]
            check("FAQPage" in types and "WebApplication" in types and "BreadcrumbList" in types,
                  f"{name}: JSON-LD graph missing WebApplication/FAQPage/BreadcrumbList -> {types}")
    # main inline script + id refs
    main_scripts = [s for s in c.scripts if "src" not in s["attrs"] and s["attrs"].get("type") != "application/json"
                    and s["attrs"].get("type") != "application/ld+json"]
    check(len(main_scripts) == 1, f"{name}: expected 1 inline main script, got {len(main_scripts)}")
    if main_scripts:
        js = main_scripts[0]["body"]
        refs = set(re.findall(r"getElementById\(\s*'([^']+)'\s*\)", js))
        refs |= set(re.findall(r"\$\(\s*'([^']+)'\s*\)", js))
        ids = set(c.ids)
        missing = sorted(r for r in refs if r not in ids)
        check(not missing, f"{name}: JS references ids not in HTML: {missing}")
    # internal links
    file_map = {"": "index.html"}
    for s in SLUGS:
        file_map[s] = f"{s}.html"
    for href in c.hrefs:
        if href.startswith("#") or href.startswith("http") or href.startswith("mailto:"):
            continue
        href_path = href.split("#", 1)[0]
        if href_path == "":
            continue
        if href_path.startswith("/assets/"):
            ok = (ROOT / href_path.lstrip("/")).exists()
        elif href_path == "/":
            ok = (ROOT / "index.html").exists()
        elif href_path.startswith("/") and "." in href_path.rsplit("/", 1)[-1]:
            ok = (ROOT / href_path.lstrip("/")).exists()
        elif href_path.startswith("/"):
            ok = (ROOT / (href_path.lstrip("/") + ".html")).exists()
        else:
            ok = (ROOT / href_path).exists()
        check(ok, f"{name}: broken internal link {href}")
    # required content
    check("Affiliate disclosure" in html, f"{name}: missing affiliate disclosure")
    check("<meta name=\"description\"" in html, f"{name}: missing meta description")
    check('rel="alternate" type="application/rss+xml"' in html, f"{name}: missing RSS alternate link in head")
    # static pre-render: KPI big numbers must not stay as placeholders
    static_html = re.sub(r"<script\b.*?</script>", "", html, flags=re.S)
    for mm in re.finditer(r'id="([A-Za-z][\w-]*Big)"[^>]*>([^<]*)<', static_html):
        val = mm.group(2).strip()
        check(val not in ("", "—", "$0", "$0.00", "0%", "…"),
              f"{name}: KPI #{mm.group(1)} still shows a placeholder ({val!r})")
    if slug:
        check("assets/calc.css" in html, f"{name}: missing calc.css link")
        check("assets/calc.js" in html, f"{name}: missing calc.js script")
        check('id="privacy"' in html, f"{name}: missing #privacy section")
        check("pricingFallback" in html, f"{name}: missing pricingFallback block")
        check(f'rel="canonical" href="https://saas-pricing-radar.vercel.app/{slug}"' in html, f"{name}: canonical mismatch")
        check(f'href="/{slug}" aria-current="page"' in html, f"{name}: nav aria-current missing")
    # nav must link all 10 pages
    nav = re.search(r'<nav class="topnav" aria-label="StackFee Pricing Radar calculators">(.*?)</nav>', html, re.S)
    check(nav is not None, f"{name}: calculator nav not found")
    if nav:
        for target in ["/"] + ["/" + s for s in SLUGS]:
            check(f'href="{target}"' in nav.group(1), f"{name}: nav missing link to {target}")
    # fallback data in sync with pricing.json subset
    if slug:
        m = re.search(r'<script type="application/json" id="pricingFallback">(.*?)</script>', html, re.S)
        check(m is not None, f"{name}: no pricingFallback JSON")
        if m:
            fb = json.loads(m.group(1))
            by_id = {p["id"]: p for p in DATA["platforms"]}
            expected = [by_id[i] for i in PLATFORMS[slug]]
            check(fb["platforms"] == expected, f"{name}: pricingFallback platforms are stale vs pricing.json")
            check(fb["verified_date"] == DATA["verified_date"], f"{name}: fallback verified_date stale")
    return {"html": html, "checker": c}


# ---------------------------------------------------------------- quickjs math
class Ctx:
    def __init__(self, slug: str) -> None:
        html = (ROOT / f"{slug}.html").read_text(encoding="utf-8")
        m = re.search(r'<script type="application/json" id="pricingFallback">(.*?)</script>', html, re.S)
        self.fallback = json.loads(m.group(1))
        scripts = re.findall(r'<script(?![^>]*\bsrc=)(?![^>]*type="application/json")[^>]*>(.*?)</script>', html, re.S)
        # script blocks with type ld+json were excluded above; keep inline main script only
        main = [s for s in scripts if "window.SF_" in s]
        assert len(main) == 1, f"{slug}: inline script not found"
        self.ctx = quickjs.Context()
        self.ctx.eval("var window = globalThis;")
        self.ctx.eval(CALC_JS)
        self.ctx.eval(main[0])
        self.ctx.eval("var DATA = " + json.dumps(self.fallback, ensure_ascii=False) + ";")
        self.ctx.eval("var EX = window.SR.extract(DATA, DATA.platforms.map(function(p){return p.id;}));")
        self.ns = re.search(r"window\.(SF_\w+)\s*=", main[0]).group(1)

    def calc(self, inp: dict):
        js = f"JSON.stringify(window.{self.ns}.calc(EX, {json.dumps(inp)}))"
        out = self.ctx.eval(js)
        return json.loads(out)


def finite_walk(obj, path="") -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            finite_walk(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            finite_walk(v, f"{path}[{i}]")
    elif isinstance(obj, float):
        if not math.isfinite(obj):
            fail(f"non-finite number at {path}: {obj}")
    elif isinstance(obj, int) and not isinstance(obj, bool):
        pass


def run_case(ctx: Ctx, label: str, inp: dict) -> dict:
    try:
        r = ctx.calc(inp)
    except Exception as exc:  # noqa: BLE001
        fail(f"{ctx.ns}.calc({label}) raised: {exc}")
        return {}
    finite_walk(r, label)
    return r


def close(a, b, tol=0.02) -> bool:
    return a is not None and b is not None and abs(a - b) <= tol


def test_make_vs_zapier() -> None:
    print("[math] make-vs-zapier")
    c = Ctx("make-vs-zapier")
    r = run_case(c, "defaults", {"workflows": 5, "runsPerDay": 30, "steps": 5, "billing": "monthly"})
    check(r["runs"] == 4500, f"runs {r['runs']}")
    check(r["makeCredits"] == 22500, f"makeCredits {r['makeCredits']}")
    check(r["zapTasks"] == 18000, f"zapTasks {r['zapTasks']}")
    check(r["make"]["plan"] == "Core" and r["make"]["ops"] == 40000 and close(r["make"]["price"], 51), f"make pick {r['make']}")
    check(r["zapier"]["plan"] == "Professional" and r["zapier"]["ops"] == 50000 and close(r["zapier"]["price"], 433.5), f"zap pick {r['zapier']}")
    check(r["cheaper"] == "make" and close(r["savingsMo"], 382.5) and close(r["savingsYr"], 4590), f"cheaper/savings {r['cheaper']} {r['savingsMo']}")

    r = run_case(c, "annual", {"workflows": 5, "runsPerDay": 30, "steps": 5, "billing": "annual"})
    check(close(r["make"]["price"], 38) and r["make"]["usedMonthlyFallback"] is False, f"make annual {r['make']}")
    check(close(r["zapier"]["price"], 433.5) and r["zapier"]["usedMonthlyFallback"] is True, f"zap annual fallback {r['zapier']}")
    check(close(r["makeAnnualSave"], (51 - 38) * 12), f"makeAnnualSave {r['makeAnnualSave']}")

    r = run_case(c, "zapier-annual-entry", {"workflows": 1, "runsPerDay": 30, "steps": 4, "billing": "annual"})
    # 900 runs -> Make 3600 credits -> Core 10,000 $12 annual; Zapier 2700 tasks -> Professional 5000 monthly 133.5 (annual null)
    check(r["zapier"]["usedMonthlyFallback"] is True and close(r["zapier"]["price"], 133.5), f"zap 5000 annual {r['zapier']}")

    r = run_case(c, "one-step", {"workflows": 5, "runsPerDay": 30, "steps": 1, "billing": "monthly"})
    check(r["zapTasks"] == 0 and r["zapier"]["plan"] == "Free" and r["zapier"]["price"] == 0, f"1-step zap {r['zapier']}")
    check(r["cheaper"] == "zapier" and close(r["savingsMo"], 16), f"1-step cheaper {r['cheaper']} {r['savingsMo']}")

    r = run_case(c, "zeros", {"workflows": 0, "runsPerDay": 0, "steps": 0, "billing": "monthly"})
    check(r["runs"] == 0 and r["make"]["price"] == 0 and r["zapier"]["price"] == 0 and r["cheaper"] == "make", f"zeros {r}")
    check(r["makePer1kRuns"] is None and r["makePer1kUnits"] is None, "zeros per-1k should be null")

    r = run_case(c, "max", {"workflows": 200, "runsPerDay": 5000, "steps": 20, "billing": "monthly"})
    check(r["make"]["found"] is False and r["zapier"]["found"] is False and r["cheaper"] is None, "max should be custom")
    for wf, rpd, st in [(1, 1, 1), (500, 5000, 20), (0, 5000, 5), (200, 0, 20)]:
        run_case(c, f"grid-{wf}-{rpd}-{st}", {"workflows": wf, "runsPerDay": rpd, "steps": st, "billing": "annual"})


def test_make_vs_n8n() -> None:
    print("[math] make-vs-n8n")
    c = Ctx("make-vs-n8n")
    r = run_case(c, "defaults", {"executions": 20000, "steps": 6, "billing": "monthly"})
    check(r["makeCredits"] == 120000, f"credits {r['makeCredits']}")
    check(r["make"]["plan"] == "Core" and r["make"]["ops"] == 150000 and close(r["make"]["price"], 175), f"make {r['make']}")
    check(r["n8n"]["plan"] == "Pro" and r["n8n"]["ops"] == 50000 and close(r["n8n"]["price"], 144), f"n8n {r['n8n']}")
    check(close(r["n8nUsd"], 144 * 1.0667, 0.01), f"n8n usd {r['n8nUsd']}")
    check(r["cheaper"] == "n8n" and close(r["savingsMo"], abs(144 * 1.0667 - 175), 0.02), f"cheaper {r['cheaper']} {r['savingsMo']}")
    check(r["crossover"] == 5, f"crossover {r['crossover']}")

    r = run_case(c, "annual", {"executions": 20000, "steps": 6, "billing": "annual"})
    check(close(r["make"]["price"], 129) and close(r["n8n"]["price"], 120), f"annual {r['make']} {r['n8n']}")
    check(r["cheaper"] == "n8n", f"annual cheaper {r['cheaper']}")

    r = run_case(c, "zeros", {"executions": 0, "steps": 0, "billing": "monthly"})
    check(r["make"]["price"] == 0 and r["n8n"]["price"] == 24 and r["cheaper"] == "make", f"zeros {r['make']} {r['n8n']}")

    r = run_case(c, "above-50k", {"executions": 60000, "steps": 6, "billing": "monthly"})
    check(r["n8n"]["found"] is False and r["cheaper"] == "make", f"60k {r['n8n']} {r['cheaper']}")
    check(r["make"]["plan"] == "Pro" and r["make"]["ops"] == 500000 and close(r["make"]["price"], 724), f"60k make {r['make']}")

    r = run_case(c, "huge", {"executions": 5000000, "steps": 60, "billing": "monthly"})
    check(r["make"]["found"] is False and r["n8n"]["found"] is False and r["cheaper"] is None, "huge should be custom")
    for ex, st in [(100, 1), (2500, 10), (10000, 30), (50000, 20), (250000, 5), (300000, 5)]:
        run_case(c, f"grid-{ex}-{st}", {"executions": ex, "steps": st, "billing": "annual"})


def test_automation_roi() -> None:
    print("[math] automation-roi-calculator")
    c = Ctx("automation-roi-calculator")
    r = run_case(c, "defaults", {"hoursPerWeek": 12, "hourlyRate": 45, "maintenanceHours": 2, "setupCost": 200, "plan": "core", "billing": "monthly", "customCost": 100})
    check(close(r["netHours"], 50), f"netHours {r['netHours']}")
    check(close(r["monthlyValue"], 2250), f"monthlyValue {r['monthlyValue']}")
    check(close(r["planPrice"], 16) and close(r["monthlyNet"], 2234), f"net {r['monthlyNet']}")
    check(r["paybackDays"] == 3, f"paybackDays {r['paybackDays']}")
    check(close(r["annualNet"], 2234 * 12 - 200), f"annualNet {r['annualNet']}")
    check(close(r["totalCost12"], 200 + 192), f"totalCost12 {r['totalCost12']}")
    check(close(r["roi12"], (2234 * 12 - 200) / 392, 0.001), f"roi12 {r['roi12']}")

    r = run_case(c, "annual", {"hoursPerWeek": 12, "hourlyRate": 45, "maintenanceHours": 2, "setupCost": 200, "plan": "core", "billing": "annual", "customCost": 100})
    check(close(r["planPrice"], 12) and close(r["monthlyNet"], 2238), f"annual {r['planPrice']} {r['monthlyNet']}")

    r = run_case(c, "negative", {"hoursPerWeek": 0, "hourlyRate": 0, "maintenanceHours": 0, "setupCost": 0, "plan": "core", "billing": "monthly", "customCost": 0})
    check(close(r["monthlyNet"], -16) and r["paybackDays"] is None and r["roi12"] < 0, f"negative {r['monthlyNet']} {r['paybackDays']} {r['roi12']}")

    r = run_case(c, "free-zero", {"hoursPerWeek": 0, "hourlyRate": 0, "maintenanceHours": 0, "setupCost": 0, "plan": "free", "billing": "monthly", "customCost": 0})
    check(r["monthlyNet"] == 0 and r["paybackDays"] == 0 and r["roi12"] is None, f"free-zero {r['monthlyNet']} {r['paybackDays']} {r['roi12']}")

    r = run_case(c, "custom", {"hoursPerWeek": 5, "hourlyRate": 50, "maintenanceHours": 1, "setupCost": 0, "plan": "custom", "billing": "monthly", "customCost": 500})
    check(close(r["planPrice"], 500) and r["paybackDays"] == 0, f"custom {r['planPrice']} {r['paybackDays']}")

    r = run_case(c, "max", {"hoursPerWeek": 500, "hourlyRate": 1000, "maintenanceHours": 0, "setupCost": 1000000, "plan": "teams", "billing": "annual", "customCost": 0})
    check(close(r["monthlyNet"], 500 * 52 / 12 * 1000 - 38), f"max net {r['monthlyNet']}")
    for plan in ["free", "core", "pro", "teams", "custom", "enterprise"]:
        run_case(c, f"plan-{plan}", {"hoursPerWeek": 10, "hourlyRate": 40, "maintenanceHours": 0, "setupCost": 100, "plan": plan, "billing": "monthly", "customCost": 50})


def test_openai_vs_claude() -> None:
    print("[math] openai-vs-claude-api")
    c = Ctx("openai-vs-claude-api")
    r = run_case(c, "defaults", {"inM": 100, "outM": 20, "cacheHit": 60, "caching": True, "batch": False})
    check(r["overall"]["name"] == "GPT-6 Luna" and close(r["overall"]["total"], 14.6), f"overall {r['overall']}")
    check(r["cheapestOpenAI"]["name"] == "GPT-6 Luna" and close(r["cheapestOpenAI"]["total"], 14.6), f"oa {r['cheapestOpenAI']}")
    check(r["cheapestClaude"]["name"] == "Claude Haiku 5.5" and close(r["cheapestClaude"]["total"], 15.6), f"an {r['cheapestClaude']}")
    check(len(r["models"]) == 8 and len(r["pairs"]) == 4, "model pairs count")
    check(r["pairs"][0]["openai"]["name"] == "GPT-6.3 Astra" and r["pairs"][0]["claude"]["name"] == "Claude Fable 5.2", "pair 1")
    # Astra vs Fable costs: in 100 * (0.6*0.4+0.4*8)=324.4 + out 20*40=800 -> 1124.4 ; Fable in 100*(0.6*0.2+0.4*8*1.25=12+4.0?) compute: 0.6*0.2=0.12; 0.4*8*1.25=4 -> 4.12*100=412 + 800 = 1212
    check(close(r["pairs"][0]["openai"]["total"], 1144, 0.01) and close(r["pairs"][0]["claude"]["total"], 1212, 0.01), f"pair1 totals {r['pairs'][0]}")

    r = run_case(c, "no-cache", {"inM": 100, "outM": 20, "cacheHit": 60, "caching": False, "batch": False})
    check(close(r["cheapestOpenAI"]["total"], 20) and close(r["cheapestClaude"]["total"], 20), f"no-cache {r['cheapestOpenAI']['total']} {r['cheapestClaude']['total']}")
    check(r["cheapestClaude"]["cacheSavings"] == 0, "no-cache savings should be 0")

    r = run_case(c, "batch", {"inM": 100, "outM": 20, "cacheHit": 60, "caching": True, "batch": True})
    check(close(r["cheapestOpenAI"]["total"], 7.3) and close(r["cheapestClaude"]["total"], 7.8), f"batch {r['cheapestOpenAI']['total']} {r['cheapestClaude']['total']}")

    r = run_case(c, "hit-zero-caching-on", {"inM": 100, "outM": 0, "cacheHit": 0, "caching": True, "batch": False})
    fable = [m for m in r["models"] if m["name"] == "Claude Fable 5.2"][0]
    check(close(fable["inCost"], 100 * 8 * 1.25), f"write-only claude {fable['inCost']}")
    check(fable["cacheSavings"] < 0, f"write-only savings {fable['cacheSavings']}")

    r = run_case(c, "zeros", {"inM": 0, "outM": 0, "cacheHit": 0, "caching": True, "batch": False})
    check(all(close(m["total"], 0) for m in r["models"]) and r["overall"]["total"] == 0, "zeros totals")
    r = run_case(c, "max", {"inM": 5000, "outM": 1000, "cacheHit": 95, "caching": True, "batch": True})
    check(all(math.isfinite(m["total"]) for m in r["models"]), "max totals finite")
    r = run_case(c, "cache-100", {"inM": 100, "outM": 10, "cacheHit": 100, "caching": True, "batch": False})
    haiku = [m for m in r["models"] if m["name"] == "Claude Haiku 5.5"][0]
    check(close(haiku["inCost"], 100 * 0.01), f"100% cache haiku {haiku['inCost']}")


def test_deepseek_vs_openai() -> None:
    print("[math] deepseek-vs-openai")
    c = Ctx("deepseek-vs-openai")
    inp = {"users": 1000, "reqPerUserDay": 8, "inTokens": 1500, "outTokens": 400, "cacheHit": 40, "offPeak": 30, "price": 9, "dsModel": "deepseek-flash", "oaModel": "gpt-6-luna"}
    r = run_case(c, "defaults", inp)
    check(close(r["reqs"], 1000 * 8 * 30.4), f"reqs {r['reqs']}")
    check(close(r["inM"], 243200 * 1500 / 1e6), f"inM {r['inM']}")
    check(close(r["offMult"], 0.85), f"offMult {r['offMult']}")
    ds = r["deepseek"]; oa = r["openai"]
    exp_ds = (364.8 * (0.6 * 0.3 + 0.4 * 0.006) + 97.28 * 1.2) * 0.85
    exp_oa = 364.8 * (0.6 * 0.1 + 0.4 * 0.01) + 97.28 * 0.5
    check(close(ds["total"], exp_ds, 0.05), f"ds total {ds['total']} vs {exp_ds}")
    check(close(oa["total"], exp_oa, 0.05), f"oa total {oa['total']} vs {exp_oa}")
    check(r["cheaper"] == "openai", f"cheaper {r['cheaper']}")
    check(close(oa["per1k"], oa["total"] / 1000 * 1000, 0.01), "per1k")
    check(close(oa["margin"], (9 - oa["perUser"]) / 9, 0.0001), f"margin {oa['margin']}")
    check(len(r["all"]) == 6, f"all models {len(r['all'])}")
    check(len(r["sensitivity"]) >= 5, f"sensitivity {len(r['sensitivity'])}")

    # off-peak 0 vs 100
    r0 = run_case(c, "off0", dict(inp, offPeak=0))
    r100 = run_case(c, "off100", dict(inp, offPeak=100))
    check(close(r0["offMult"], 1) and close(r100["offMult"], 0.5), "off multipliers")
    check(close(r100["deepseek"]["total"], r0["deepseek"]["total"] * 0.5, 0.01), "off-peak halves ds bill")

    # different models
    r = run_case(c, "pro-sol", dict(inp, dsModel="deepseek-v4-pro", oaModel="gpt-6.2-sol"))
    check(r["deepseek"]["name"] == "DeepSeek V4 Pro" and r["openai"]["name"] == "GPT-6.2 Sol", "model switch")

    # zeros and price 0
    r = run_case(c, "zeros", {"users": 0, "reqPerUserDay": 0, "inTokens": 0, "outTokens": 0, "cacheHit": 0, "offPeak": 0, "price": 0, "dsModel": "deepseek-flash", "oaModel": "gpt-6-luna"})
    check(r["cheaper"] is None and r["deepseek"]["total"] == 0 and r["deepseek"]["margin"] is None and r["openai"]["margin"] is None, "zeros")
    r = run_case(c, "zero-price", dict(inp, price=0))
    check(r["deepseek"]["margin"] is None and r["openai"]["margin"] is None, "price 0 margin null")
    r = run_case(c, "max", {"users": 1000000, "reqPerUserDay": 1000, "inTokens": 1000000, "outTokens": 1000000, "cacheHit": 100, "offPeak": 50, "price": 10000, "dsModel": "deepseek-v4-pro", "oaModel": "gpt-6.3-astra"})
    check(math.isfinite(r["openai"]["total"]), "max finite")


def test_gemini_vs_openai() -> None:
    print("[math] gemini-vs-openai-api")
    c = Ctx("gemini-vs-openai-api")
    inp = {"promptK": 128, "requests": 10000, "outTokens": 1000, "batch": False, "gem38": "promo"}
    r = run_case(c, "defaults", inp)
    check(r["overall"]["name"] == "GPT-6 Luna" and close(r["overall"]["monthly"], 133, 0.01), f"overall {r['overall']}")
    check(r["cheapestGemini"]["name"] == "Gemini 3.5 Flash-Lite" and close(r["cheapestGemini"]["monthly"], 409, 0.01), f"gem {r['cheapestGemini']}")
    check(r["cheapestOpenAI"]["name"] == "GPT-6 Luna" and close(r["cheapestOpenAI"]["monthly"], 133, 0.01), f"oa {r['cheapestOpenAI']}")
    check(len(r["models"]) == 10, f"models {len(r['models'])}")
    g38 = [m for m in r["models"] if m["id"] == "gemini-3.8-flash"][0]
    check(close(g38["inputRate"], 0.75) and close(g38["monthly"], (128000 * 0.75 + 1000 * 3.75) / 1e6 * 10000, 0.01), f"flash promo {g38}")

    r = run_case(c, "post-promo", dict(inp, gem38="post"))
    g38 = [m for m in r["models"] if m["id"] == "gemini-3.8-flash"][0]
    check(close(g38["inputRate"], 1.5) and close(g38["outputRate"], 7.5), f"flash post {g38['inputRate']} {g38['outputRate']}")
    check(close(g38["monthly"], (128000 * 1.5 + 1000 * 7.5) / 1e6 * 10000, 0.01), "flash post monthly")

    r272 = run_case(c, "272k", dict(inp, promptK=272))
    r273 = run_case(c, "273k", dict(inp, promptK=273))
    luna272 = [m for m in r272["models"] if m["id"] == "gpt-6-luna"][0]
    luna273 = [m for m in r273["models"] if m["id"] == "gpt-6-luna"][0]
    check(luna272["longApplied"] is False and luna272["inputRate"] == 0.1, f"272 short {luna272['inputRate']}")
    check(luna273["longApplied"] is True and luna273["inputRate"] == 0.2 and luna273["outputRate"] == 0.75, f"273 long {luna273['inputRate']} {luna273['outputRate']}")
    check(close(luna273["monthly"], (273000 * 0.2 + 1000 * 0.75) / 1e6 * 10000, 0.01), f"273 luna monthly {luna273['monthly']}")

    r = run_case(c, "batch", dict(inp, batch=True))
    check(close(r["overall"]["monthly"], 66.5, 0.01), f"batch overall {r['overall']['monthly']}")

    r = run_case(c, "zeros", {"promptK": 0, "requests": 0, "outTokens": 0, "batch": False, "gem38": "promo"})
    check(all(close(m["monthly"], 0) for m in r["models"]) and r["overall"]["monthly"] == 0, "zeros")
    r = run_case(c, "max", {"promptK": 1000, "requests": 10000000, "outTokens": 100000, "batch": True, "gem38": "post"})
    check(math.isfinite(r["overall"]["monthly"]), "max finite")
    for k in [32, 64, 256, 272, 276, 500, 1000]:
        run_case(c, f"grid-{k}", dict(inp, promptK=k, requests=1000, outTokens=500))


def test_llm_saas() -> None:
    print("[math] llm-saas-unit-economics")
    c = Ctx("llm-saas-unit-economics")
    inp = {"pricePerSeat": 29, "seats": 100, "turnsPerDay": 15, "baseInputTokens": 1500, "ragTokens": 2000, "outputTokens": 500, "cacheHit": 50, "frontierPct": 20, "midPct": 50, "budgetPct": 30, "frontierModel": "gpt-6.3-astra", "midModel": "gpt-6.2-sol", "budgetModel": "gpt-6-luna", "infraPerSeat": 1.5, "feePct": 2.9, "feeFixed": 0.30}
    r = run_case(c, "defaults", inp)
    check(close(r["turnsMonth"], 456), f"turns {r['turnsMonth']}")
    check(close(r["inPerTurn"], 3500) and close(r["inM"], 1.596) and close(r["outM"], 0.228), f"tokens {r['inM']} {r['outM']}")
    check(close(r["weights"]["frontier"], 0.2) and close(r["weights"]["mid"], 0.5) and close(r["weights"]["budget"], 0.3), "weights")
    check(close(r["modelCost"], 5.203074, 0.001), f"modelCost {r['modelCost']}")
    check(close(r["stripeFee"], 29 * 0.029 + 0.30, 0.001), f"stripe {r['stripeFee']}")
    check(close(r["totalCost"], 5.203074 + 1.141 + 1.5, 0.002), f"totalCost {r['totalCost']}")
    check(close(r["marginSeat"], 29 - (5.203074 + 1.141 + 1.5), 0.002), f"marginSeat {r['marginSeat']}")
    check(close(r["marginPct"], r["marginSeat"] / 29, 0.0001), f"marginPct {r['marginPct']}")
    check(close(r["monthlyProfit"], r["marginSeat"] * 100, 0.01), f"monthlyProfit {r['monthlyProfit']}")
    check(len(r["routeScenarios"]) == 4 and len(r["priceRows"]) >= 5, "sensitivity tables")

    # shares not summing to 100 are normalised
    r = run_case(c, "unnormalised", dict(inp, frontierPct=1, midPct=2, budgetPct=2))
    check(close(r["weights"]["frontier"], 0.2) and close(r["weights"]["mid"], 0.4) and close(r["weights"]["budget"], 0.4), f"normalised weights {r['weights']}")

    # all zero -> mid 100%
    r = run_case(c, "zero-shares", dict(inp, frontierPct=0, midPct=0, budgetPct=0))
    check(r["weights"]["mid"] == 1 and r["weights"]["frontier"] == 0, f"zero shares {r['weights']}")

    # price 0 -> margin null
    r = run_case(c, "price0", dict(inp, pricePerSeat=0))
    check(r["marginPct"] is None and r["marginSeat"] < 0, f"price0 {r['marginPct']} {r['marginSeat']}")

    # all zeros
    z = {k: 0 for k in inp}
    z.update({"frontierModel": "gpt-6.3-astra", "midModel": "gpt-6.2-sol", "budgetModel": "gpt-6-luna"})
    r = run_case(c, "zeros", z)
    check(r["modelCost"] == 0 and r["totalCost"] == 0 and r["marginSeat"] == 0, f"zeros {r['modelCost']} {r['totalCost']}")

    # cache hit 0 vs 100
    r0 = run_case(c, "hit0", dict(inp, cacheHit=0))
    r100 = run_case(c, "hit100", dict(inp, cacheHit=100))
    check(r100["modelCost"] < r0["modelCost"], "cache should reduce model cost")

    # max
    r = run_case(c, "max", dict(inp, pricePerSeat=10000, seats=1000000, turnsPerDay=1000, baseInputTokens=500000, ragTokens=500000, outputTokens=200000, cacheHit=100, frontierPct=100, midPct=100, budgetPct=100, infraPerSeat=10000, feePct=20, feeFixed=50))
    check(math.isfinite(r["modelCost"]) and math.isfinite(r["monthlyProfit"]), "max finite")


def test_bubble_wu() -> None:
    print("[math] bubble-workload-calculator")
    c = Ctx("bubble-workload-calculator")
    inp = {"pageLoads": 50000, "searches": 100000, "recordsPerSearch": 10, "dbWrites": 30000, "workflowActions": 80000, "apiCalls": 20000, "scheduledJobs": 5000, "billing": "monthly",
           "wPage": 0.15, "wSearchBase": 0.3, "wSearchRecord": 0.015, "wWrite": 0.5, "wWorkflow": 0.6, "wApi": 0.1, "wScheduled": 0.6}
    r = run_case(c, "defaults", inp)
    check(close(r["totalWU"], 120500), f"totalWU {r['totalWU']}")
    check(r["singleJob"]["starter"]["includedWU"] == 175000 and close(r["singleJob"]["starter"]["total"], 39), f"starter {r['singleJob']['starter']}")
    check(r["cheapest"]["name"] == "Starter" and close(r["cheapest"]["overCost"], 0), f"cheapest {r['cheapest']}")
    check(r["topAct"]["key"] == "workflow", f"topAct {r['topAct']['key']}")

    r = run_case(c, "agency", dict(inp, pageLoads=100000, searches=400000, recordsPerSearch=10, dbWrites=80000, workflowActions=300000, apiCalls=50000, scheduledJobs=10000))
    check(close(r["totalWU"], 426000), f"agency WU {r['totalWU']}")
    st = r["singleJob"]["starter"]; gr = r["singleJob"]["growth"]; tm = r["singleJob"]["team"]
    check(close(st["overCost"], 251 * 0.30, 0.001) and close(st["total"], 39 + 75.3, 0.001), f"agency starter {st['overCost']} {st['total']}")
    check(close(gr["total"], 134 + 176 * 0.30, 0.001), f"agency growth {gr['total']}")
    check(close(tm["total"], 399), f"agency team {tm['total']}")
    check(r["cheapest"]["name"] == "Starter", f"agency cheapest {r['cheapest']['name']}")

    r = run_case(c, "annual", dict(inp, pageLoads=100000, searches=400000, dbWrites=80000, workflowActions=300000, apiCalls=50000, scheduledJobs=10000, billing="annual"))
    check(close(r["singleJob"]["starter"]["price"], 32) and close(r["singleJob"]["starter"]["total"], 32 + 75.3, 0.001), f"annual starter {r['singleJob']['starter']}")

    r = run_case(c, "zeros", dict(inp, pageLoads=0, searches=0, recordsPerSearch=0, dbWrites=0, workflowActions=0, apiCalls=0, scheduledJobs=0))
    check(r["totalWU"] == 0 and close(r["cheapest"]["total"], 39) and r["cheapest"]["overCost"] == 0, f"zeros {r['totalWU']} {r['cheapest']}")
    check(r["topAct"] is None, "zeros topAct should be null")

    r = run_case(c, "saas", dict(inp, pageLoads=1000000, searches=3000000, recordsPerSearch=15, dbWrites=600000, workflowActions=2000000, apiCalls=500000, scheduledJobs=100000))
    check(close(r["totalWU"], 3335000), f"saas WU {r['totalWU']}")
    check(r["cheapest"]["name"] == "Starter", f"saas cheapest {r['cheapest']['name']}")

    r = run_case(c, "max", dict(inp, pageLoads=50000000, searches=50000000, recordsPerSearch=1000, dbWrites=50000000, workflowActions=50000000, apiCalls=50000000, scheduledJobs=10000000, wPage=100, wSearchBase=100, wSearchRecord=100, wWrite=100, wWorkflow=100, wApi=100, wScheduled=100))
    check(math.isfinite(r["totalWU"]) and math.isfinite(r["cheapest"]["total"]), "max finite")
    # weights omitted -> defaults from pricing.json
    wkeys = {"wPage", "wSearchBase", "wSearchRecord", "wWrite", "wWorkflow", "wApi", "wScheduled"}
    r = run_case(c, "no-weights", {k: v for k, v in inp.items() if k not in wkeys})
    check(close(r["totalWU"], 120500), f"default weights fallback {r['totalWU']}")


def test_supabase_vs_airtable() -> None:
    print("[math] supabase-vs-airtable")
    c = Ctx("supabase-vs-airtable")
    inp = {"seats": 10, "records": 40000, "mau": 20000, "dbGb": 5, "egressGb": 100, "billing": "monthly"}
    r = run_case(c, "defaults", inp)
    check(r["atPick"]["name"] == "Team" and close(r["atMonthly"], 240), f"airtable {r['atPick']['name']} {r['atMonthly']}")
    check(close(r["sbPro"], 25), f"supabase {r['sbPro']}")
    check(close(r["at12"], 2880) and close(r["sb12"], 300), f"12mo {r['at12']} {r['sb12']}")
    check(r["cheaper"] == "supabase" and close(r["savings12"], 2580), f"cheaper {r['cheaper']} {r['savings12']}")
    check(r["sbFreeFits"] is False, "sbFreeFits should be false")

    r = run_case(c, "annual", dict(inp, billing="annual"))
    check(close(r["atPick"]["perSeat"], 20) and close(r["atMonthly"], 200) and close(r["at12"], 2400), f"annual airtable {r['atMonthly']}")

    r = run_case(c, "saas", {"seats": 30, "records": 120000, "mau": 250000, "dbGb": 30, "egressGb": 600, "billing": "monthly"})
    check(r["atPick"]["name"] == "Business" and close(r["atMonthly"], 54 * 30), f"saas airtable {r['atPick']['name']} {r['atMonthly']}")
    check(close(r["sbMauCost"], 150000 * 0.00325, 0.01), f"sb mau cost {r['sbMauCost']}")
    check(close(r["sbDiskCost"], 22 * 0.125, 0.001), f"sb disk {r['sbDiskCost']}")
    check(close(r["sbEgCost"], 350 * 0.09, 0.001), f"sb egress {r['sbEgCost']}")
    check(close(r["sbPro"], 25 + 487.5 + 2.75 + 31.5, 0.01), f"sb pro {r['sbPro']}")
    check(close(r["savings12"], (54 * 30 - r["sbPro"]) * 12, 0.1), f"saas savings {r['savings12']}")

    r = run_case(c, "solo", {"seats": 1, "records": 800, "mau": 1000, "dbGb": 0.4, "egressGb": 4, "billing": "monthly"})
    check(r["atPick"]["name"] == "Free" and r["atMonthly"] == 0 and r["sbFreeFits"] is True, f"solo {r['atPick']['name']} {r['atMonthly']} {r['sbFreeFits']}")
    check(r["cheaper"] == "airtable" and close(r["savings12"], 300), f"solo cheaper {r['cheaper']} {r['savings12']}")

    r = run_case(c, "free-edge-5", {"seats": 5, "records": 1000, "mau": 0, "dbGb": 0, "egressGb": 0, "billing": "monthly"})
    check(r["atPick"]["name"] == "Free", f"free edge 5 {r['atPick']['name']}")
    r = run_case(c, "free-edge-6", {"seats": 6, "records": 1000, "mau": 0, "dbGb": 0, "egressGb": 0, "billing": "monthly"})
    check(r["atPick"]["name"] == "Team" and close(r["atMonthly"], 144), f"free edge 6 {r['atPick']['name']} {r['atMonthly']}")

    r = run_case(c, "over-500k-records", {"seats": 10, "records": 600000, "mau": 0, "dbGb": 0, "egressGb": 0, "billing": "monthly"})
    check(r["atCustom"] is True and r["atMonthly"] is None and r["at12"] is None and r["cheaper"] is None, f"over 500k {r['atCustom']} {r['at12']} {r['cheaper']}")
    # 500k records -> Enterprise Scale custom only (Business caps at 125k)
    r = run_case(c, "500k-records", {"seats": 10, "records": 500000, "mau": 0, "dbGb": 0, "egressGb": 0, "billing": "monthly"})
    check(r["atCustom"] is True, "500k should be custom")

    r = run_case(c, "zeros", {"seats": 0, "records": 0, "mau": 0, "dbGb": 0, "egressGb": 0, "billing": "monthly"})
    check(r["atMonthly"] == 0 and close(r["sbPro"], 25) and r["cheaper"] == "airtable", f"zeros {r['atMonthly']} {r['sbPro']}")
    r = run_case(c, "max", {"seats": 5000, "records": 999999, "mau": 50000000, "dbGb": 100000, "egressGb": 1000000, "billing": "annual"})
    check(r["atCustom"] is True and math.isfinite(r["sbPro"]), "max finite")

    for billing in ["monthly", "annual"]:
        for seats, rec in [(1, 0), (5, 1000), (6, 1001), (50, 50000), (50, 50001), (100, 125000), (100, 125001)]:
            run_case(c, f"grid-{seats}-{rec}-{billing}", {"seats": seats, "records": rec, "mau": 50000, "dbGb": 8, "egressGb": 250, "billing": billing})


def _collect_elements(html: str) -> list[dict]:
    out: list[dict] = []

    class P(HTMLParser):
        def handle_starttag(self, tag, attrs):
            a = {k: ("" if v is None else v) for k, v in attrs}
            if "id" in a or any(k.startswith("data-") for k in a) or tag in ("input", "select", "button", "textarea"):
                out.append({"tag": tag, "attrs": a})
        def handle_startendtag(self, tag, attrs):
            self.handle_starttag(tag, attrs)

    p = P()
    p.feed(html)
    p.close()
    return out

DOM_STUB_JS = r"""
function mkEl(info) {
  var attrs = info.attrs || {};
  var el = {
    tag: info.tag, _attrs: attrs, id: attrs.id || '',
    value: attrs.value !== undefined ? attrs.value : '',
    min: attrs.min !== undefined ? attrs.min : '0',
    max: attrs.max !== undefined ? attrs.max : '100',
    checked: Object.prototype.hasOwnProperty.call(attrs, 'checked'),
    hidden: Object.prototype.hasOwnProperty.call(attrs, 'hidden'),
    textContent: '', _html: '',
    style: { setProperty: function () {} },
    listeners: {},
    classList: { toggle: function () {}, add: function () {}, remove: function () {}, contains: function () { return false; } },
    addEventListener: function (t, fn) { (this.listeners[t] = this.listeners[t] || []).push(fn); },
    getAttribute: function (k) { var v = this._attrs[k]; return v === undefined ? null : String(v); },
    setAttribute: function (k, v) { this._attrs[k] = v; },
    querySelectorAll: function () { return []; }
  };
  Object.defineProperty(el, 'innerHTML', { get: function () { return this._html; }, set: function (v) { this._html = String(v); } });
  return el;
}
var ALL_EL = ALL_INFO.map(mkEl);
var BY_ID = {};
ALL_EL.forEach(function (el) { if (el.id) BY_ID[el.id] = el; });
var document = {
  getElementById: function (id) { return BY_ID[id] || null; },
  querySelectorAll: function (sel) {
    var m = sel.match(/^\[data-([\w-]+)(?:="([^"]*)")?\]$/);
    if (!m) return [];
    var attr = m[1], val = m[2];
    return ALL_EL.filter(function (el) {
      var v = el._attrs['data-' + attr];
      if (v === undefined) return false;
      return val === undefined || String(v) === val;
    });
  }
};
var localStorage = { _s: {}, getItem: function (k) { return this._s[k] || null; }, setItem: function (k, v) { this._s[k] = String(v); }, removeItem: function (k) { delete this._s[k]; } };
"""

DOM_MAIN_IDS = {
    "make-vs-zapier": "mainBig", "make-vs-n8n": "mainBig", "automation-roi-calculator": "netBig",
    "openai-vs-claude-api": "mainBig", "deepseek-vs-openai": "mainBig", "gemini-vs-openai-api": "mainBig",
    "llm-saas-unit-economics": "marginBig", "bubble-workload-calculator": "wuBig", "supabase-vs-airtable": "mainBig",
}


def dom_smoke_tests() -> None:
    for slug in SLUGS:
        html = (ROOT / f"{slug}.html").read_text(encoding="utf-8")
        m = re.search(r'<script type="application/json" id="pricingFallback">(.*?)</script>', html, re.S)
        scripts = re.findall(r'<script(?![^>]*\bsrc=)(?![^>]*type="application/json")[^>]*>(.*?)</script>', html, re.S)
        main = [s for s in scripts if "window.SF_" in s][0]
        els = _collect_elements(html)
        ctx = quickjs.Context()
        ctx.eval("var window = globalThis;")
        ctx.eval("var ALL_INFO = " + json.dumps(els, ensure_ascii=False) + ";")
        ctx.eval(DOM_STUB_JS)
        ctx.eval("document.getElementById('pricingFallback').textContent = " + json.dumps(m.group(1), ensure_ascii=False) + ";")
        ctx.eval(CALC_JS)
        errors: list[str] = []
        try:
            ctx.eval(main)
            for _ in range(80):
                if not ctx.execute_pending_job():
                    break
        except Exception as exc:  # noqa: BLE001
            errors.append(f"boot: {exc}")
        main_id = DOM_MAIN_IDS[slug]
        try:
            txt = ctx.eval(f"document.getElementById('{main_id}').textContent")
            if not txt or txt == "—":
                errors.append(f"main output '{main_id}' stayed empty ({txt!r})")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"read main: {exc}")
        # fire every preset chip and every range/num input change
        try:
            ctx.eval("""
            (function () {
              ALL_EL.forEach(function (el) {
                if (el._attrs['data-preset'] !== undefined && el.listeners.click) el.listeners.click.forEach(function (f) { f(); });
              });
            })();
            """)
            for _ in range(20):
                if not ctx.execute_pending_job():
                    break
        except Exception as exc:  # noqa: BLE001
            errors.append(f"preset click: {exc}")
        try:
            ctx.eval("""
            (function () {
              ALL_EL.forEach(function (el) {
                if (el._attrs.type === 'range' && el.listeners.input) {
                  var lo = Number(el.min), hi = Number(el.max);
                  el.value = String(lo + (hi - lo) * 0.7);
                  el.listeners.input.forEach(function (f) { f(); });
                  el.value = String(lo);
                  el.listeners.input.forEach(function (f) { f(); });
                }
              });
              ALL_EL.forEach(function (el) {
                if (el._attrs.type === 'checkbox' && el.listeners.change) {
                  el.checked = !el.checked; el.listeners.change.forEach(function (f) { f(); });
                }
              });
            })();
            """)
            for _ in range(20):
                if not ctx.execute_pending_job():
                    break
        except Exception as exc:  # noqa: BLE001
            errors.append(f"input events: {exc}")
        try:
            txt = ctx.eval(f"document.getElementById('{main_id}').textContent")
            if not txt:
                errors.append(f"main output empty after interactions ({txt!r})")
            bad = ctx.eval("JSON.stringify([document.getElementById('chart') ? document.getElementById('chart').innerHTML : '', document.getElementById('rows') ? document.getElementById('rows').innerHTML : '']).indexOf('NaN') >= 0")
            if bad:
                errors.append("rendered HTML contains NaN")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"post-interaction check: {exc}")
        if errors:
            fail(f"{slug}: DOM smoke errors: {errors}")
        else:
            print(f"[dom] {slug} ok")


def feed_and_hub_checks() -> None:
    print("[feed] feed.xml, Price Change Archive, hub cross-links, prerender sync")
    feed = ROOT / "feed.xml"
    check(feed.exists(), "feed.xml missing")
    if feed.exists():
        text = feed.read_text(encoding="utf-8")
        try:
            root = ET.fromstring(text)
        except Exception as exc:  # noqa: BLE001
            fail(f"feed.xml is not valid XML: {exc}")
            root = None
        if root is not None:
            check(root.tag == "rss" and root.attrib.get("version") == "2.0", "feed.xml root must be RSS 2.0")
            ch = root.find("channel")
            check(ch is not None, "feed.xml channel missing")
            if ch is not None:
                for tag in ("title", "link", "description", "lastBuildDate"):
                    el = ch.find(tag)
                    check(el is not None and (el.text or "").strip(), f"feed.xml channel missing {tag}")
                items = ch.findall("item")
                log = DATA.get("change_log", [])
                check(len(items) == len(log) and len(items) >= 1,
                      f"feed.xml has {len(items)} items but change_log has {len(log)}")
                titles = [it.findtext("title") or "" for it in items]
                for e in log:
                    check(e.get("title", "") in titles, f"feed.xml missing change_log title: {e.get('title')!r}")
                for it in items:
                    for tag in ("title", "link", "guid", "pubDate", "description"):
                        el = it.find(tag)
                        check(el is not None, f"feed.xml item missing {tag}")
                    try:
                        email.utils.parsedate_to_datetime(it.findtext("pubDate") or "")
                    except Exception as exc:  # noqa: BLE001
                        fail(f"feed.xml item pubDate not RFC 822: {it.findtext('pubDate')!r} ({exc})")
    idx = (ROOT / "index.html").read_text(encoding="utf-8")
    check('id="changelog"' in idx and "Price Change Archive" in idx,
          "index.html missing #changelog Price Change Archive section")
    check('href="/feed.xml"' in idx, "index.html missing feed.xml link")
    for url in (SITE1, SITE2):
        check(url in idx, f"index.html missing hub cross-link to {url}")
    for slug in SLUGS:
        h = (ROOT / f"{slug}.html").read_text(encoding="utf-8")
        for url in (SITE1, SITE2):
            check(url in h, f"{slug}.html missing cross-link to {url}")
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "prerender.py"), "--check"],
                          capture_output=True, text=True)
    check(proc.returncode == 0, "prerender.py --check failed: " + ((proc.stdout or proc.stderr).strip()[-400:]))


def tracking_and_checklist_checks() -> None:
    """Affiliate link attribution (data-affiliate/data-source), cookie-free click tracking and the
    2027 Q1 Price-Change Checklist page (linked from index #alerts, in sitemap, complete)."""
    print("[track] affiliate link attributes, track.js and checklist-2027-q1")
    track = ROOT / "assets" / "track.js"
    check(track.exists(), "assets/track.js missing")
    if track.exists():
        tj = track.read_text(encoding="utf-8")
        check("affiliate_click" in tj, "assets/track.js missing affiliate_click event")
        check("/_vercel/insights/script.js" in tj, "assets/track.js missing Vercel Web Analytics script")
        check("data-affiliate" in tj, "assets/track.js missing data-affiliate selector")

    expected_aff = {
        "make-vs-zapier.html": 1, "make-vs-n8n.html": 1, "automation-roi-calculator.html": 1, "index.html": 2,
    }
    go_by_page = {
        "index.html": "/go/make/home",
        "make-vs-zapier.html": "/go/make/make-vs-zapier",
        "make-vs-n8n.html": "/go/make/make-vs-n8n",
        "automation-roi-calculator.html": "/go/make/automation-roi-calculator",
    }
    pages = ["index.html"] + [f"{slug}.html" for slug in SLUGS] + ["checklist-2027-q1.html"]
    for name in pages:
        path = ROOT / name
        check(path.exists(), f"{name}: missing")
        if not path.exists():
            continue
        html = path.read_text(encoding="utf-8")
        slug = name[:-5]
        # every content page loads the shared tracking script once (defer) and has the updated privacy wording
        check(html.count('src="assets/track.js"') == 1, f"{name}: expected one assets/track.js include")
        check("Cookieless, privacy-friendly analytics." in html, f"{name}: missing Vercel Web Analytics privacy wording")
        check("No analytics or advertising cookies." not in html, f"{name}: stale 'No analytics' privacy wording")
        # affiliate anchors: routed through the first-party /go/ redirect page + data-affiliate + data-source
        aff_count = 0
        for tag in re.findall(r"<a\b[^>]*>", markup_only(html)):
            hm = re.search(r'href="([^"]*)"', tag)
            if not hm:
                continue
            href = hm.group(1)
            is_aff = "data-affiliate=\"make.com\"" in tag
            if not is_aff:
                continue
            aff_count += 1
            check(href == go_by_page.get(name, f"/go/make/{slug}"),
                  f"{name}: Make affiliate href should be the /go/ redirect path: {href!r}")
            check("www.make.com/en/register" not in href and "pc=stackfee" not in href,
                  f"{name}: Make affiliate link must not bypass /go/: {href!r}")
            check('data-affiliate="make.com"' in tag, f"{name}: affiliate link missing data-affiliate (href={href!r})")
            check(f'data-source="saas-pricing-radar-{slug}"' in tag,
                  f"{name}: affiliate link missing data-source=\"saas-pricing-radar-{slug}\"")
            check('rel="sponsored noopener"' in tag, f"{name}: affiliate link lost rel=sponsored noopener")
        check(aff_count == expected_aff.get(name, 0),
              f"{name}: expected {expected_aff.get(name, 0)} tracked Make affiliate link(s), found {aff_count}")

    # checklist page
    cpath = ROOT / "checklist-2027-q1.html"
    check(cpath.exists(), "checklist-2027-q1.html missing")
    if cpath.exists():
        ch = cpath.read_text(encoding="utf-8")
        c = Checker()
        c.feed(ch)
        c.close()
        check(not c.stack, f"checklist-2027-q1.html: unclosed tags {c.stack[:5]}")
        dupes = sorted({i for i in c.ids if c.ids.count(i) > 1})
        check(not dupes, f"checklist-2027-q1.html: duplicate ids {dupes}")
        check("<h1>2027 Q1 AI &amp; Automation Price-Change Checklist</h1>" in ch, "checklist: missing h1 title")
        check('rel="canonical" href="https://saas-pricing-radar.vercel.app/checklist-2027-q1"' in ch, "checklist: canonical mismatch")
        check('rel="alternate" type="application/rss+xml"' in ch, "checklist: missing RSS alternate link")
        check("<meta name=\"description\"" in ch, "checklist: missing meta description")
        check('id="privacy"' in ch, "checklist: missing #privacy section")
        ld_blocks = [s["body"] for s in c.scripts if s["attrs"].get("type") == "application/ld+json"]
        check(len(ld_blocks) == 1, "checklist: expected 1 JSON-LD block")
        for block in ld_blocks:
            try:
                ld = json.loads(block)
                types = [n.get("@type") for n in ld.get("@graph", [])]
                for t in ("WebPage", "BreadcrumbList", "ItemList"):
                    check(t in types, f"checklist: JSON-LD graph missing {t}")
            except Exception as exc:  # noqa: BLE001
                fail(f"checklist: invalid JSON-LD: {exc}")
        for rid in ("thinkific-free", "gemini-flash", "zapier-mcp", "gemini-4-cache", "openai-ultrafast", "lemon-squeezy"):
            check(f'id="{rid}"' in ch, f"checklist: missing row #{rid}")
        for link in ("https://creator-fee-calculator.vercel.app/course-calculator",
                     "https://creator-fee-calculator.vercel.app/",
                     "/gemini-vs-openai-api", "/make-vs-zapier", "/llm-saas-unit-economics", "/openai-vs-claude-api"):
            check(f'href="{link}"' in ch, f"checklist: missing calculator link {link}")
        check(ch.count('action="https://buttondown.com/api/emails/embed-subscribe/stackfee"') >= 1,
              "checklist: missing Buttondown subscribe form")
        check('name="email"' in ch and 'name="embed"' in ch, "checklist: Buttondown form missing email/embed field")
        nav = re.search(r'<nav class="topnav" aria-label="StackFee Pricing Radar calculators">(.*?)</nav>', ch, re.S)
        check(nav is not None, "checklist: topnav not found")
        if nav:
            for target in ["/"] + ["/" + sl for sl in SLUGS]:
                check(f'href="{target}"' in nav.group(1), f"checklist: nav missing link to {target}")
        for href in c.hrefs:
            if href.startswith("#") or href.startswith("http") or href.startswith("mailto:") or href.startswith("/#"):
                continue
            if href.startswith("/"):
                tail = href.split("#")[0].split("?")[0]
                if tail == "/":
                    ok = (ROOT / "index.html").exists()
                elif "." in tail.rsplit("/", 1)[-1]:
                    ok = (ROOT / tail.lstrip("/")).exists()
                else:
                    ok = (ROOT / (tail.lstrip("/") + ".html")).exists()
            else:
                ok = (ROOT / href.split("#")[0]).exists()
            check(ok, f"checklist: broken internal link {href}")
        # index #alerts must offer the checklist + new form copy
        idx = (ROOT / "index.html").read_text(encoding="utf-8")
        a = idx.index('id="alerts"')
        b = idx.index("</section>", a)
        alerts = idx[a:b]
        check("Get the free 2027 Q1 AI &amp; Automation Price-Change Checklist + weekly alerts" in alerts,
              "index #alerts missing checklist form copy")
        check('href="/checklist-2027-q1"' in alerts, "index #alerts missing checklist link")
        check('href="/checklist-2027-q1"' in idx.split("<footer>")[-1], "index footer missing checklist link")
        sm = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
        check("<loc>https://saas-pricing-radar.vercel.app/checklist-2027-q1</loc>" in sm, "sitemap missing checklist-2027-q1")
        # deadline CTAs on the two calculator pages
        g = (ROOT / "gemini-vs-openai-api.html").read_text(encoding="utf-8")
        check("The Gemini 3.8 Flash promo ends Dec 31 — switch the toggle to 'from Jan 1, 2027' to see your bill after the price doubles." in g,
              "gemini-vs-openai-api.html missing deadline CTA copy")
        mz = (ROOT / "make-vs-zapier.html").read_text(encoding="utf-8")
        check("Free Zapier MCP calls end Jan 5, 2027 — from then on every MCP tool call uses 1 task." in mz,
              "make-vs-zapier.html missing deadline CTA copy")
        check("Estimate your tasks →" in mz, "make-vs-zapier.html missing 'Estimate your tasks' CTA")


def go_redirect_checks() -> None:
    """First-party /go/<affiliate>/<source> redirect pages: exact destination intact, analytics added,
    noindex + robots/sitemap exclusion, and every affiliate anchor routed through /go/."""
    print("[go] /go/ redirect pages, affiliate links, robots.txt, sitemap")
    TARGET = "https://www.make.com/en/register?pc=stackfee"
    expected = {
        "/go/make/home": ("saas-pricing-radar-index", "index.html"),
        "/go/make/make-vs-zapier": ("saas-pricing-radar-make-vs-zapier", "make-vs-zapier.html"),
        "/go/make/make-vs-n8n": ("saas-pricing-radar-make-vs-n8n", "make-vs-n8n.html"),
        "/go/make/automation-roi-calculator": ("saas-pricing-radar-automation-roi-calculator", "automation-roi-calculator.html"),
    }
    manifest_path = ROOT / "scripts" / "affiliate_redirects.json"
    check(manifest_path.exists(), "scripts/affiliate_redirects.json missing")
    manifest = {}
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")).get("redirects", {})
    check(set(manifest) == set(expected), f"affiliate_redirects.json paths mismatch: {sorted(manifest)}")
    for go_path, (source, _page) in expected.items():
        ent = manifest.get(go_path, {})
        check(ent.get("target") == TARGET, f"{go_path}: manifest target changed -> {ent.get('target')!r}")
        check(ent.get("source") == source, f"{go_path}: manifest source mismatch -> {ent.get('source')!r}")
        check(ent.get("affiliate") == "make.com", f"{go_path}: manifest affiliate mismatch")
        f = ROOT / (go_path.lstrip("/") + ".html")
        check(f.exists(), f"{go_path}: redirect page file missing ({f.relative_to(ROOT)})")
        if not f.exists():
            continue
        g = f.read_text(encoding="utf-8")
        c = Checker()
        c.feed(g)
        c.close()
        check(not c.stack, f"{go_path}: unclosed tags {c.stack[:5]}")
        dupes = sorted({i for i in c.ids if c.ids.count(i) > 1})
        check(not dupes, f"{go_path}: duplicate ids {dupes}")
        check('<meta name="robots" content="noindex, nofollow">' in g, f"{go_path}: missing noindex, nofollow meta")
        check('/_vercel/insights/script.js' in g, f"{go_path}: missing Vercel Web Analytics script")
        check(f'<meta http-equiv="refresh" content="1;url={TARGET}">' in g, f"{go_path}: meta refresh target missing/changed")
        check(f'href="{TARGET}"' in g, f"{go_path}: manual continue link target missing/changed")
        check(f'data-destination="{TARGET}"' in g, f"{go_path}: data-destination target missing/changed")
        check(f'var target = "{TARGET}";' in g, f"{go_path}: JS redirect target missing/changed")
        check("window.location.replace(target)" in g, f"{go_path}: missing location.replace redirect")
        check("window.va('event'" in g and "'affiliate_redirect'" in g, f"{go_path}: missing affiliate_redirect event")
        check('data-affiliate="make.com"' in g and f'data-source="{source}"' in g, f"{go_path}: missing attribution data")
        check('rel="sponsored noopener noreferrer"' in g, f"{go_path}: manual link missing rel=sponsored noopener noreferrer")
    # no direct affiliate destination left in an anchor; every affiliate anchor points to a known /go/ path
    for name in ["index.html"] + [f"{s}.html" for s in SLUGS] + ["checklist-2027-q1.html"]:
        html = (ROOT / name).read_text(encoding="utf-8")
        for tag in re.findall(r"<a\b[^>]*>", markup_only(html)):
            hm = re.search(r'href="([^"]*)"', tag)
            if not hm:
                continue
            href = hm.group(1)
            check("make.com/en/register" not in href and "pc=stackfee" not in href,
                  f"{name}: direct affiliate URL still used in an anchor: {href!r}")
            if 'data-affiliate="make.com"' in tag:
                check(href in expected, f"{name}: affiliate anchor href {href!r} is not a known /go/ path")
    robots = (ROOT / "robots.txt").read_text(encoding="utf-8")
    check(re.search(r"^Disallow:\s*/go/\s*$", robots, re.MULTILINE) is not None, "robots.txt missing 'Disallow: /go/'")
    sm = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    check("/go/" not in sm, "sitemap.xml must not contain /go/ URLs")
    # index.html JS must build the dynamic Make links through /go/ too
    idx = (ROOT / "index.html").read_text(encoding="utf-8")
    check("var MAKE_AFFILIATE_GO = '/go/make/home';" in idx, "index.html JS missing MAKE_AFFILIATE_GO constant")
    check("var srcHref = affOn ? MAKE_AFFILIATE_GO : p.source_url;" in idx, "index.html JS still links the radar card to p.affiliate.url")
    check("escapeHtml(p.affiliate.url)" not in idx, "index.html JS still renders p.affiliate.url as an href")
    # the /go/ generator itself must report everything in sync
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_go_redirects.py"), "--check"],
                          capture_output=True, text=True)
    check(proc.returncode == 0, "build_go_redirects.py --check failed: " + ((proc.stdout or proc.stderr).strip()[-400:]))
    # privacy wording must describe the /go/ redirect page view
    for name in ["index.html"] + [f"{s}.html" for s in SLUGS]:
        html = (ROOT / name).read_text(encoding="utf-8")
        check("a short redirect page on this site under <code>/go/</code>" in html,
              f"{name}: privacy policy missing /go/ redirect page wording")


def main() -> int:
    print("=== HTML checks ===")
    html_checks(ROOT / "index.html", None)
    for slug in SLUGS:
        html_checks(ROOT / f"{slug}.html", slug)
    feed_and_hub_checks()
    tracking_and_checklist_checks()
    go_redirect_checks()

    # sanity: index lists all 9 calculators + structured data parses
    idx = (ROOT / "index.html").read_text(encoding="utf-8")
    for slug in SLUGS:
        check(f'href="/{slug}"' in idx, f"index.html missing link to /{slug}")
    check((ROOT / "sitemap.xml").exists(), "sitemap.xml missing")
    sm = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    for slug in SLUGS:
        check(f"<loc>https://saas-pricing-radar.vercel.app/{slug}</loc>" in sm, f"sitemap missing {slug}")
    check("<loc>https://saas-pricing-radar.vercel.app/</loc>" in sm, "sitemap missing root")
    vj = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))
    check(vj.get("cleanUrls") is True, "vercel.json cleanUrls must be true")

    print("\n=== Calculator logic (quickjs) ===")
    test_make_vs_zapier()
    test_make_vs_n8n()
    test_automation_roi()
    test_openai_vs_claude()
    test_deepseek_vs_openai()
    test_gemini_vs_openai()
    test_llm_saas()
    test_bubble_wu()
    test_supabase_vs_airtable()

    print("\n=== DOM smoke test (quickjs stub) ===")
    dom_smoke_tests()

    print("\n=== Summary ===")
    if FAILS:
        print(f"{len(FAILS)} check(s) FAILED:")
        for f in FAILS:
            print(" -", f)
        return 1
    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
