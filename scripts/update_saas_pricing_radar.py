#!/usr/bin/env python3
"""StackFee Pricing Radar — daily price-change checker.

Fetches every official pricing page listed in data/pricing.json, checks that the
price markers recorded for each platform still appear on the page, and reports
what is unchanged, what needs a human look, and what failed to load.

Usage:
    python3 scripts/update_saas_pricing_radar.py              # check + update data/pricing.json
    python3 scripts/update_saas_pricing_radar.py --dry-run    # check only, never write pricing.json
    python3 scripts/update_saas_pricing_radar.py --json       # machine-readable report on stdout
    python3 scripts/update_saas_pricing_radar.py --only make,zapier
    python3 scripts/update_saas_pricing_radar.py --report-dir reports

Exit codes:
    0  every platform verified, manual-check only, or no problems found
    1  at least one platform needs review (an expected price marker is missing)
    2  only fetch failures (network / HTTP errors), nothing to review

Standard library only — no third-party packages.
"""
from __future__ import annotations

import argparse
import datetime as dt
import email.utils
import hashlib
import html as html_lib
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
DEFAULT_DATA = Path(__file__).resolve().parent.parent / "data" / "pricing.json"
SITE_URL = "https://saas-pricing-radar.vercel.app/"


def _rfc822(date_str: str | None) -> str:
    """RFC 822 / RFC 1123 date for RSS. Bare dates (YYYY-MM-DD) are midnight UTC."""
    s = (date_str or "").strip()
    if len(s) == 10:
        s += "T00:00:00Z"
    try:
        d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=dt.timezone.utc)
        return email.utils.format_datetime(d.astimezone(dt.timezone.utc), usegmt=True)
    except Exception:  # noqa: BLE001
        return email.utils.format_datetime(dt.datetime.now(dt.timezone.utc), usegmt=True)


def build_feed(data: dict) -> str:
    """Build a valid RSS 2.0 feed from the pricing.json change_log (newest first)."""
    title = "StackFee Pricing Radar — AI API & SaaS Price Changes"
    desc = (
        "Official list-price changes, baseline snapshots and daily check results for 12 AI API, "
        "no-code automation and backend platforms (OpenAI, Anthropic, Google Gemini, xAI, DeepSeek, "
        "Mistral, Make, Zapier, n8n, Bubble, Airtable, Supabase)."
    )
    last_build = data.get("last_updated_utc") or data.get("last_checked_utc") or data.get("verified_date")
    log = list(data.get("change_log") or [])
    items = sorted(enumerate(log), key=lambda t: ((t[1].get("date") or ""), t[0]), reverse=True)

    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
        "  <channel>",
        "    <title>%s</title>" % xml_escape(title),
        "    <link>%s</link>" % SITE_URL,
        "    <description>%s</description>" % xml_escape(desc),
        "    <language>en-us</language>",
        "    <lastBuildDate>%s</lastBuildDate>" % _rfc822(last_build),
        '    <atom:link href="%s" rel="self" type="application/rss+xml" />' % xml_escape(SITE_URL + "feed.xml"),
    ]
    for idx, e in items:
        date_s = e.get("date") or ""
        etype = e.get("type") or "note"
        platform = e.get("platform_name") or (e.get("platform") or "")
        item_title = e.get("title") or ("Pricing %s" % etype)
        detail = e.get("detail") or ""
        descr = detail
        if platform and platform.lower() not in str(item_title).lower():
            descr = (platform + ": " + detail).strip(": ") if detail else platform
        slug = re.sub(r"[^0-9a-zA-Z]+", "-", date_s or "undated").strip("-")
        guid = "%sfeed.xml#%s-%d" % (SITE_URL, slug, idx)
        out.append("    <item>")
        out.append("      <title>%s</title>" % xml_escape(str(item_title)))
        link = e.get("url") or (SITE_URL + "#changelog")
        out.append("      <link>%s</link>" % xml_escape(str(link)))
        out.append('      <guid isPermaLink="false">%s</guid>' % xml_escape(guid))
        out.append("      <pubDate>%s</pubDate>" % _rfc822(date_s))
        out.append("      <category>%s</category>" % xml_escape(str(etype)))
        if platform:
            out.append("      <category>%s</category>" % xml_escape(str(platform)))
        out.append("      <description>%s</description>" % xml_escape(descr))
        out.append("    </item>")
    out += ["  </channel>", "</rss>"]
    return "\n".join(out) + "\n"


def write_feed(data: dict, path: Path) -> Path:
    tmp = path.with_suffix(".xml.tmp")
    tmp.write_text(build_feed(data), encoding="utf-8")
    tmp.replace(path)
    return path


def normalize(html: str) -> str:
    """HTML -> visible text: drop scripts/styles and tags, unescape twice, collapse whitespace."""
    text = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html_lib.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)  # escaped tags (e.g. markdown tables) become visible text
    return re.sub(r"\s+", " ", text).strip()


def fetch(url: str, timeout: int):
    """Return (status, body_text, final_url, error). error is None on success."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            charset = resp.headers.get_content_charset() or "utf-8"
            return resp.status, raw.decode(charset, "ignore"), resp.geturl(), None
    except urllib.error.HTTPError as exc:
        return exc.code, "", url, f"HTTP {exc.code} {exc.reason}"
    except urllib.error.URLError as exc:
        return None, "", url, f"URL error: {exc.reason}"
    except Exception as exc:  # timeout, connection reset, ...
        return None, "", url, f"{type(exc).__name__}: {exc}"


def check_platform(platform: dict, timeout: int) -> dict:
    watch = platform.get("watch") or {}
    url = watch.get("url")
    result = {
        "id": platform["id"],
        "name": platform["name"],
        "url": url,
        "status": "no_watch",
        "http": None,
        "bytes": 0,
        "markers_ok": 0,
        "markers_total": 0,
        "missing": [],
        "page_changed": False,
        "fingerprint": None,
        "error": None,
        "checked_utc": None,
    }
    if not url:
        return result

    status, body, final_url, error = fetch(url, timeout)
    result["http"] = status
    if error is not None:
        result["status"] = "fetch_failed"
        result["error"] = error
        return result
    result["bytes"] = len(body)
    result["url"] = final_url or url

    text = normalize(body)
    fp = hashlib.sha256(text.encode("utf-8", "ignore")).hexdigest()
    result["fingerprint"] = fp
    prev_fp = watch.get("last_fingerprint")
    if prev_fp and prev_fp != fp:
        result["page_changed"] = True

    markers = watch.get("markers") or []
    result["markers_total"] = len(markers)
    if watch.get("render") == "client" or not markers:
        # Page is rendered client-side (no server HTML to check) -> reachable, manual check only.
        result["status"] = "manual"
        return result

    for marker in markers:
        label = marker.get("label", marker.get("pattern", "?"))
        pattern = marker.get("pattern", "")
        try:
            found = re.search(pattern, text) is not None
        except re.error as exc:  # a broken pattern is a problem in the data file
            result["missing"].append(f"{label} (invalid regex: {exc})")
            continue
        if found:
            result["markers_ok"] += 1
        else:
            result["missing"].append(label)

    result["status"] = "verified" if not result["missing"] else "review"
    return result


def build_report(data: dict, results: list[dict], dry_run: bool, now: dt.datetime) -> dict:
    counts = {"verified": 0, "manual": 0, "review": 0, "fetch_failed": 0, "no_watch": 0}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    return {
        "generated_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dry_run": dry_run,
        "verified_date_baseline": data.get("verified_date"),
        "platforms_total": len(results),
        "counts": counts,
        "needs_review": [r["id"] for r in results if r["status"] == "review"],
        "fetch_failures": [r["id"] for r in results if r["status"] == "fetch_failed"],
        "manual_check": [r["id"] for r in results if r["status"] == "manual"],
        "results": results,
    }


def report_markdown(report: dict) -> str:
    c = report["counts"]
    lines = []
    lines.append(f"# Pricing Radar check — {report['generated_utc']}")
    lines.append("")
    lines.append(
        f"**{report['platforms_total']} platforms** · verified {c.get('verified', 0)} · "
        f"manual check {c.get('manual', 0)} · needs review {c.get('review', 0)} · "
        f"fetch failed {c.get('fetch_failed', 0)}" + (" · (dry run — pricing.json not written)" if report["dry_run"] else "")
    )
    lines.append("")
    if report["needs_review"]:
        lines.append("## Needs review (expected price marker missing)")
        for r in report["results"]:
            if r["status"] == "review":
                lines.append(f"- **{r['name']}** (`{r['id']}`) — {r['markers_ok']}/{r['markers_total']} markers OK · {r['url']}")
                for m in r["missing"]:
                    lines.append(f"  - missing: {m}")
        lines.append("")
    if report["fetch_failures"]:
        lines.append("## Fetch failed")
        for r in report["results"]:
            if r["status"] == "fetch_failed":
                lines.append(f"- **{r['name']}** (`{r['id']}`) — {r['error']} · {r['url']}")
        lines.append("")
    if report["manual_check"]:
        lines.append("## Manual / browser check only")
        for r in report["results"]:
            if r["status"] == "manual":
                lines.append(f"- **{r['name']}** (`{r['id']}`) — page is client-rendered (HTTP {r['http']}) · {r['url']}")
        lines.append("")
    lines.append("## All platforms")
    lines.append("")
    lines.append("| Platform | Status | Markers | HTTP | Page changed | URL |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for r in report["results"]:
        markers = f"{r['markers_ok']}/{r['markers_total']}" if r["markers_total"] else "—"
        changed = "yes" if r["page_changed"] else "no"
        lines.append(f"| {r['name']} | {r['status']} | {markers} | {r['http']} | {changed} | {r['url']} |")
    lines.append("")
    return "\n".join(lines)


def apply_report(data: dict, results: list[dict], now: dt.datetime) -> None:
    """Update last_checked_utc / change_status / change_log in the loaded data dict."""
    today = now.strftime("%Y-%m-%d")
    stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    by_id = {p["id"]: p for p in data.get("platforms", [])}
    data["last_checked_utc"] = stamp
    content_changed = False

    for r in results:
        p = by_id.get(r["id"])
        if p is None:
            continue
        watch = p.setdefault("watch", {})
        if r["status"] in ("verified", "manual"):
            watch["last_fingerprint"] = r["fingerprint"]
            watch["last_checked_utc"] = stamp
            p["last_check"] = {"at": stamp, "status": r["status"], "http": r["http"]}
            if r["status"] == "verified":
                # A platform first added today keeps its "new" badge until the next check.
                if not (p.get("change_status") == "new" and p.get("verified_date") == today):
                    if p.get("change_status") != "unchanged":
                        p["change_status"] = "unchanged"
                        p["last_change_note"] = f"Automated check verified the listing unchanged on {today}."
                        content_changed = True
        elif r["status"] == "review":
            p["last_check"] = {"at": stamp, "status": "review", "http": r["http"]}
            missing = "; ".join(r["missing"])
            note = (
                f"Automated check on {today} could not find the expected price on the official page: "
                f"{missing}. Review the page before trusting this listing."
            )
            if p.get("change_status") != "updated" or p.get("last_change_note") != note:
                content_changed = True
            p["change_status"] = "updated"
            p["last_change_note"] = note
            entry = {
                "date": today,
                "type": "review",
                "platform": p["id"],
                "platform_name": p["name"],
                "title": f"Price marker missing on {p['name']} — check the official page",
                "detail": missing,
            }
            log = data.setdefault("change_log", [])
            if not any(e.get("date") == today and e.get("platform") == p["id"] and e.get("type") == "review" for e in log):
                log.append(entry)
                content_changed = True
        elif r["status"] == "fetch_failed":
            p["last_check"] = {"at": stamp, "status": "fetch_failed", "http": r["http"], "error": r["error"]}
            # Do not change change_status: a failed fetch says nothing about the price.

    if content_changed:
        data["last_updated_utc"] = stamp


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="StackFee Pricing Radar daily price checker")
    ap.add_argument("--data", default=str(DEFAULT_DATA), help="path to data/pricing.json")
    ap.add_argument("--dry-run", action="store_true", help="do not write pricing.json")
    ap.add_argument("--json", action="store_true", help="print the JSON report on stdout")
    ap.add_argument("--only", default="", help="comma-separated platform ids to check")
    ap.add_argument("--timeout", type=int, default=25, help="per-request timeout in seconds (default 25)")
    ap.add_argument("--report-dir", default="", help="write radar-report-<date>.md and .json here")
    ap.add_argument("--feed", default="", help="path to feed.xml (default: repo root feed.xml next to data/)")
    ap.add_argument("--feed-only", action="store_true", help="rebuild feed.xml from data/pricing.json and exit (no fetching)")
    args = ap.parse_args(argv)

    data_path = Path(args.data)
    try:
        data = json.loads(data_path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"error: cannot read {data_path}: {exc}", file=sys.stderr)
        return 64

    feed_path = Path(args.feed) if args.feed else (data_path.resolve().parent.parent / "feed.xml")
    if args.feed_only:
        write_feed(data, feed_path)
        print(f"wrote {feed_path}")
        return 0

    only = {x.strip() for x in args.only.split(",") if x.strip()}
    now = dt.datetime.now(dt.timezone.utc)
    results = []
    for platform in data.get("platforms", []):
        if only and platform["id"] not in only:
            continue
        r = check_platform(platform, args.timeout)
        r["checked_utc"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        results.append(r)

    report = build_report(data, results, args.dry_run, now)

    if not args.dry_run:
        apply_report(data, results, now)
        tmp = data_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(data_path)
        write_feed(data, feed_path)
        print(f"feed updated: {feed_path}", file=sys.stderr)

    md = report_markdown(report)

    if args.report_dir:
        outdir = Path(args.report_dir)
        outdir.mkdir(parents=True, exist_ok=True)
        stamp = now.strftime("%Y-%m-%d")
        (outdir / f"radar-report-{stamp}.md").write_text(md + "\n", encoding="utf-8")
        (outdir / f"radar-report-{stamp}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (outdir / "latest.md").write_text(md + "\n", encoding="utf-8")
        (outdir / "latest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(md)

    if report["needs_review"]:
        return 1
    if report["fetch_failures"]:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
