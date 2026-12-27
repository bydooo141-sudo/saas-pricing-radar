#!/usr/bin/env python3
"""Build static /go/<affiliate>/<source> redirect pages and route affiliate links through them.

Every ``<a data-affiliate="..." data-source="...">`` on the site is rewritten to a
static first-party redirect page (``/go/<affiliate-slug>/<source-slug>``, served from
``go/<affiliate-slug>/<source-slug>.html``). Each redirect page:

  * loads Vercel Web Analytics (``/_vercel/insights/script.js``) so the visit is counted
    as a page view in the Vercel Hobby Web Analytics "Pages" report (cookie-free, no
    personal data) and queues an ``affiliate_redirect`` event with the platform and page;
  * forwards to the exact original affiliate URL — query parameters and tracking code
    intact, byte for byte — with ``location.replace`` about 200 ms after the analytics
    script has loaded;
  * falls back to ``<meta http-equiv="refresh" content="1;url=...">`` and a manual
    "Continue" link when JavaScript is unavailable;
  * is marked ``noindex, nofollow`` (plus ``X-Robots-Tag`` in vercel.json), excluded
    in robots.txt (``Disallow: /go/``) and never listed in sitemap.xml.

The script is idempotent: on later runs it reads the existing manifest
(``scripts/affiliate_redirects.json``) to keep the original destination of links that
already point to ``/go/...``.

Usage:
    python3 scripts/build_go_redirects.py          # rewrite links + write go/*.html + manifest
    python3 scripts/build_go_redirects.py --check  # verify everything is in sync (exit 1 if not)
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent

# --------------------------------------------------------------------------- site config
SITE_HOST = "https://saas-pricing-radar.vercel.app"
# data-affiliate value -> (slug used in /go/<slug>/..., display name)
AFFILIATES = {
    "make.com": ("make", "Make"),
}
# ---------------------------------------------------------------------------------------

MANIFEST_PATH = ROOT / "scripts" / "affiliate_redirects.json"
GO_DIR = ROOT / "go"
ROBOTS_PATH = ROOT / "robots.txt"
SITEMAP_PATH = ROOT / "sitemap.xml"
ANCHOR_RE = re.compile(r"<a\b[^>]*>", re.IGNORECASE)
HREF_RE = re.compile(r'(\shref\s*=\s*")([^"]*)(")', re.IGNORECASE)
# <script> blocks can contain anchor HTML as JavaScript strings — only real markup anchors are routed.
SCRIPT_RE = re.compile(r"<script\b[^>]*>.*?</script\s*>", re.IGNORECASE | re.DOTALL)


def get_attr(tag: str, name: str) -> str | None:
    """Return the decoded value of an attribute in an opening tag, or None if absent."""
    m = re.search(
        r"\s" + re.escape(name) + r'(?:\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s"\'=<>`]+)))?',
        tag,
        re.IGNORECASE,
    )
    if not m:
        return None
    if m.group(1) is not None:
        return html.unescape(m.group(1))
    if m.group(2) is not None:
        return html.unescape(m.group(2))
    if m.group(3) is not None:
        return html.unescape(m.group(3))
    return ""


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "x"


def content_pages() -> list[Path]:
    return sorted(p for p in ROOT.glob("*.html") if p.name != "embed.html")


def load_manifest() -> dict:
    if MANIFEST_PATH.exists():
        data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        return data.get("redirects", {})
    return {}


def scan_anchors() -> list[dict]:
    records = []
    for page in content_pages():
        src = page.read_text(encoding="utf-8")
        script_spans = [(sm.start(), sm.end()) for sm in SCRIPT_RE.finditer(src)]
        for m in ANCHOR_RE.finditer(src):
            if any(s <= m.start() < e for s, e in script_spans):
                continue
            tag = m.group(0)
            aff = get_attr(tag, "data-affiliate")
            if aff is None:
                continue
            href = get_attr(tag, "href")
            source = get_attr(tag, "data-source")
            if not href:
                raise SystemExit(f"{page.name}: <a data-affiliate> has no href: {tag[:160]}")
            if not source:
                raise SystemExit(f"{page.name}: <a data-affiliate> has no data-source: {tag[:160]}")
            if aff not in AFFILIATES:
                raise SystemExit(f"{page.name}: unknown data-affiliate {aff!r} (add it to AFFILIATES)")
            records.append({
                "page": page.name,
                "start": m.start(),
                "end": m.end(),
                "tag": tag,
                "aff": aff,
                "source": source,
                "href": href,
            })
    return records


def build_plan(existing: dict, records: list[dict]) -> tuple[dict, dict]:
    """Return (manifest entries by /go path, {anchor key -> go path})."""
    targets: dict[tuple[str, str], set[str]] = {}
    for r in records:
        href = r["href"]
        if href.startswith("/go/"):
            ent = existing.get(href)
            if not ent or not ent.get("target"):
                raise SystemExit(f"{r['page']}: {href} has no manifest entry — restore the external URL or add it")
            target = ent["target"]
        elif href.startswith("https://") or href.startswith("http://"):
            target = href
        else:
            raise SystemExit(f"{r['page']}: affiliate link has unexpected href {href!r}")
        r["target"] = target
        targets.setdefault((r["page"], r["aff"]), set()).add(target)

    pathmap: dict[tuple[str, str, str], str] = {}
    for (page, aff), tset in sorted(targets.items()):
        aff_slug, _label = AFFILIATES[aff]
        page_slug = "home" if page == "index.html" else slugify(Path(page).stem)
        used: set[str] = set()
        # root/landing URL first so it receives the plain page slug
        ordered = sorted(tset, key=lambda u: (urlparse(u).path not in ("", "/"), u))
        multi = len(ordered) > 1
        for target in ordered:
            path = urlparse(target).path or "/"
            if not multi or path in ("", "/"):
                source_slug = page_slug
            else:
                source_slug = f"{page_slug}-{slugify(path.strip('/'))}"
            base = source_slug
            n = 2
            while source_slug in used:
                source_slug = f"{base}-{n}"
                n += 1
            used.add(source_slug)
            pathmap[(page, aff, target)] = f"/go/{aff_slug}/{source_slug}"

    entries: dict[str, dict] = {}
    for (page, aff, target), go_path in sorted(pathmap.items()):
        aff_slug, label = AFFILIATES[aff]
        sources = {r["source"] for r in records
                   if r["page"] == page and r["aff"] == aff and r["target"] == target}
        if len(sources) != 1:
            raise SystemExit(f"{page}: expected one data-source for {aff} {target}, got {sorted(sources)}")
        entries[go_path] = {
            "affiliate": aff,
            "affiliate_slug": aff_slug,
            "label": label,
            "source": sources.pop(),
            "page": page,
            "file": go_path.lstrip("/") + ".html",
            "target": target,
        }
    return entries, pathmap


def render_go_page(entry: dict, go_path: str) -> str:
    target_attr = html.escape(entry["target"], quote=True)
    target_js = json.dumps(entry["target"]).replace("</", "<\\/")
    label_html = html.escape(entry["label"])
    aff_js = json.dumps(entry["affiliate"])
    src_js = json.dumps(entry["source"])
    path_js = json.dumps(go_path)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Redirecting to {label_html}…</title>
<meta http-equiv="refresh" content="1;url={target_attr}">
<script>window.va=window.va||function(){{(window.vaq=window.vaq||[]).push(arguments);}};</script>
<script defer src="/_vercel/insights/script.js"></script>
<style>
  body{{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:#f8fafc;color:#0f172a}}
  main{{max-width:28rem;padding:2rem;text-align:center}}
  a{{color:#2563eb;font-weight:600}}
  @media (prefers-color-scheme:dark){{body{{background:#0b1220;color:#e2e8f0}}a{{color:#93c5fd}}}}
</style>
</head>
<body>
<main id="go-redirect" data-affiliate="{html.escape(entry["affiliate"], quote=True)}" data-source="{html.escape(entry["source"], quote=True)}" data-destination="{target_attr}" data-path="{html.escape(go_path, quote=True)}">
  <p>Redirecting you to <strong>{label_html}</strong>…</p>
  <p><a href="{target_attr}" rel="sponsored noopener noreferrer">Continue to {label_html}</a></p>
</main>
<script>
(function () {{
  'use strict';
  var target = {target_js};
  var redirected = false;
  function go() {{
    if (redirected) return;
    redirected = true;
    window.location.replace(target);
  }}
  // Queued for Vercel Web Analytics together with the page view for this /go/ path.
  try {{
    window.va('event', {{ name: 'affiliate_redirect', data: {{ affiliate: {aff_js}, source: {src_js}, path: {path_js} }} }});
  }} catch (e) {{}}
  var s = document.querySelector('script[src="/_vercel/insights/script.js"]');
  if (!s) {{ setTimeout(go, 200); return; }}
  s.addEventListener('load', function () {{ setTimeout(go, 200); }});
  s.addEventListener('error', function () {{ setTimeout(go, 0); }});
  setTimeout(go, 900); // safety net if the analytics script stalls
}})();
</script>
</body>
</html>
"""


def manifest_document(entries: dict) -> dict:
    return {
        "site": SITE_HOST,
        "generator": "scripts/build_go_redirects.py",
        "note": "Generated file. Do not edit by hand; run scripts/build_go_redirects.py.",
        "redirects": {k: entries[k] for k in sorted(entries)},
    }


def expected_robots(text: str) -> bool:
    return bool(re.search(r"^Disallow:\s*/go/\s*$", text, re.MULTILINE))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="verify links, redirect pages, manifest, robots.txt and sitemap.xml are in sync")
    args = ap.parse_args(argv)

    existing = load_manifest()
    records = scan_anchors()
    entries, pathmap = build_plan(existing, records)

    problems: list[str] = []

    # 1) every affiliate anchor must point to its /go/ path
    rewrites: dict[str, list[tuple[int, int, str]]] = {}
    for r in records:
        want = pathmap[(r["page"], r["aff"], r["target"])]
        new_tag, n = HREF_RE.subn(lambda m: m.group(1) + html.escape(want, quote=True) + m.group(3), r["tag"], count=1)
        if n != 1:
            problems.append(f"{r['page']}: cannot rewrite href in {r['tag'][:120]}")
            continue
        if new_tag != r["tag"]:
            rewrites.setdefault(r["page"], []).append((r["start"], r["end"], new_tag))
        if args.check and r["href"] != want:
            problems.append(f"{r['page']}: affiliate href {r['href']!r} should be {want!r}")

    # 2) generated redirect pages + manifest
    rendered = {e["file"]: render_go_page(e, p) for p, e in entries.items()}
    manifest_text = json.dumps(manifest_document(entries), ensure_ascii=False, indent=2) + "\n"

    if args.check:
        if not MANIFEST_PATH.exists():
            problems.append("scripts/affiliate_redirects.json missing")
        elif MANIFEST_PATH.read_text(encoding="utf-8") != manifest_text:
            problems.append("scripts/affiliate_redirects.json is stale")
        for rel, text in rendered.items():
            f = ROOT / rel
            if not f.exists():
                problems.append(f"missing redirect page {rel}")
            elif f.read_text(encoding="utf-8") != text:
                problems.append(f"stale redirect page {rel}")
        if GO_DIR.exists():
            known = set(rendered)
            for f in sorted(GO_DIR.rglob("*")):
                if f.is_file() and str(f.relative_to(ROOT)) not in known:
                    problems.append(f"unexpected file in go/: {f.relative_to(ROOT)}")
        robots = ROBOTS_PATH.read_text(encoding="utf-8") if ROBOTS_PATH.exists() else ""
        if not expected_robots(robots):
            problems.append("robots.txt is missing 'Disallow: /go/'")
        sitemap = SITEMAP_PATH.read_text(encoding="utf-8") if SITEMAP_PATH.exists() else ""
        if "/go/" in sitemap:
            problems.append("sitemap.xml contains a /go/ URL")
        for rel, text in rendered.items():
            for needle in (entries["/" + rel[:-5]]["target"], 'name="robots" content="noindex, nofollow"',
                           "/_vercel/insights/script.js", 'http-equiv="refresh"', "location.replace(target)"):
                if needle not in text:
                    problems.append(f"{rel}: missing {needle!r}")
        if problems:
            print("go redirect check FAILED:")
            for p in problems:
                print("  -", p)
            return 1
        print(f"go redirect check OK: {len(entries)} redirect page(s), {len(records)} affiliate link(s) routed, "
              f"robots.txt Disallow: /go/, sitemap clean")
        return 0

    # write mode
    for page_name, edits in rewrites.items():
        page = ROOT / page_name
        src = page.read_text(encoding="utf-8")
        for start, end, new_tag in sorted(edits, key=lambda x: x[0], reverse=True):
            src = src[:start] + new_tag + src[end:]
        page.write_text(src, encoding="utf-8")

    if GO_DIR.exists():
        shutil.rmtree(GO_DIR)
    for rel, text in rendered.items():
        f = ROOT / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    MANIFEST_PATH.write_text(manifest_text, encoding="utf-8")

    robots = ROBOTS_PATH.read_text(encoding="utf-8")
    if not expected_robots(robots):
        sep = "" if robots.endswith("\n") else "\n"
        robots = robots.replace("Allow: /\n", "Allow: /\nDisallow: /go/\n", 1) if "Allow: /\n" in robots else robots + sep + "Disallow: /go/\n"
        ROBOTS_PATH.write_text(robots, encoding="utf-8")

    print(f"wrote {len(entries)} redirect page(s) under go/, routed {len(records)} affiliate link(s) "
          f"across {len(rewrites)} page(s)")
    for go_path, e in sorted(entries.items()):
        print(f"  {go_path} -> {e['target']}  [{e['source']}]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
