#!/usr/bin/env python3
"""Pre-render default calculation numbers into static HTML.

The StackFee calculator pages compute their default results in client-side JS
and fill KPI cards, tables and charts after load. This tool runs each page's
own scripts in QuickJS against a lightweight DOM stub, captures what the
scripts write on a fresh default load (no localStorage, defaults as shipped),
and writes those exact values into the static HTML so crawlers, AI search bots
and social previews see real numbers without executing JS.

Usage:
    python3 prerender.py --root <site-dir> [--check] [--match pattern]

Exit codes: 0 ok / in sync, 1 --check found stale or missing pre-rendered values.
"""
from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

import quickjs

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "param", "source", "track", "wbr"}


# --------------------------------------------------------------------------- HTML positions
class DocParser(HTMLParser):
    """Parses HTML and records source offsets for every element and its inner content."""

    def __init__(self, src: str) -> None:
        super().__init__(convert_charrefs=False)
        self.src = src
        self.line_starts = [0]
        for m in re.finditer("\n", src):
            self.line_starts.append(m.end())
        self.elements: list[dict] = []
        self.stack: list[int] = []
        self.by_id: dict[str, dict] = {}
        self.scripts: list[dict] = []
        self._select_stack: list[dict] = []

    def _off(self) -> int:
        line, col = self.getpos()
        return self.line_starts[line - 1] + col

    def _tag_end(self, pos: int) -> int:
        src = self.src
        i = pos + 1
        q = None
        while i < len(src):
            c = src[i]
            if q:
                if c == q:
                    q = None
            elif c in "\"'":
                q = c
            elif c == ">":
                return i + 1
            i += 1
        return len(src)

    def _add(self, tag: str, attrs, start: int, tag_end: int, self_closing: bool) -> dict:
        a = {k: ("" if v is None else v) for k, v in attrs}
        el = {
            "tag": tag, "attrs": a, "id": a.get("id"),
            "start": start, "tag_end": tag_end,
            "content_start": tag_end, "content_end": tag_end if (self_closing or tag in VOID) else None,
            "void": self_closing or tag in VOID,
        }
        self.elements.append(el)
        if el["id"] and el["id"] not in self.by_id:
            self.by_id[el["id"]] = el
        if tag == "script":
            self.scripts.append(el)
        return el

    def handle_starttag(self, tag, attrs):
        pos = self._off()
        end = self._tag_end(pos)
        self_closing = self.src[end - 2:end] == "/>"
        el = self._add(tag, attrs, pos, end, self_closing)
        if tag == "option" and self._select_stack:
            sel = self._select_stack[-1]
            val = el["attrs"].get("value")
            if val is None:
                val = ""
            sel["_options"].append({"value": val, "selected": "selected" in el["attrs"]})
        if not el["void"]:
            self.stack.append(len(self.elements) - 1)
        if tag == "select":
            el["_options"] = []
            self._select_stack.append(el)

    def handle_startendtag(self, tag, attrs):
        pos = self._off()
        end = self._tag_end(pos)
        self._add(tag, attrs, pos, end, True)

    def handle_endtag(self, tag):
        pos = self._off()
        if tag == "select" and self._select_stack:
            self._select_stack.pop()
        if tag in VOID:
            return
        # find matching open element on our stack
        idx = None
        for i in range(len(self.stack) - 1, -1, -1):
            if self.elements[self.stack[i]]["tag"] == tag:
                idx = i
                break
        if idx is None:
            return
        # close any unclosed children at this position
        while len(self.stack) > idx:
            top_i = self.stack.pop()
            if self.elements[top_i]["content_end"] is None:
                self.elements[top_i]["content_end"] = pos


# --------------------------------------------------------------------------- DOM stub JS
STUB_HEAD = r"""
var window = globalThis;
var __WIN_LISTENERS = {};
var __TIMER_SEQ = 0, __TIMERS = [];
var __STORE = {};
var __DOM_READY = [];
function setTimeout(fn, ms) { __TIMER_SEQ += 1; __TIMERS.push({ id: __TIMER_SEQ, fn: fn, dead: false }); return __TIMER_SEQ; }
function clearTimeout(id) { __TIMERS.forEach(function (t) { if (t.id === id) t.dead = true; }); }
function setInterval(fn, ms) { return 0; }
function clearInterval(id) {}
window.location = { search: '', pathname: '/', hash: '', href: 'https://example.test/', origin: 'https://example.test' };
window.history = { replaceState: function () {}, pushState: function () {} };
window.addEventListener = function (t, fn) { (__WIN_LISTENERS[t] = __WIN_LISTENERS[t] || []).push(fn); };
window.removeEventListener = function () {};
var location = window.location;
var history = window.history;
var localStorage = {
  getItem: function (k) { return Object.prototype.hasOwnProperty.call(__STORE, k) ? __STORE[k] : null; },
  setItem: function (k, v) { __STORE[k] = String(v); },
  removeItem: function (k) { delete __STORE[k]; }
};
window.localStorage = localStorage;
window.sessionStorage = localStorage;
var navigator = { clipboard: null, userAgent: 'prerender' };
window.navigator = navigator;
var console = { log: function () {}, warn: function () {}, error: function () {} };
function Blob(parts, opts) { this.parts = parts; this.type = opts && opts.type; }
var URL = { createObjectURL: function () { return 'blob:prerender'; }, revokeObjectURL: function () {} };
window.URL = URL;
window.prompt = function () { return null; };
window.scrollTo = function () {};
window.scrollIntoView = function () {};
if (typeof Intl === 'undefined') {
  var Intl = {};
  Intl.NumberFormat = function (locale, opts) {
    opts = opts || {};
    var minF = opts.minimumFractionDigits != null ? opts.minimumFractionDigits : 0;
    var maxF = opts.maximumFractionDigits != null ? opts.maximumFractionDigits : Math.max(minF, 3);
    return { format: function (v) {
      var neg = v < 0; v = Math.abs(v);
      var s = v.toFixed(maxF);
      var p = s.split('.');
      var ip = p[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
      var fr = p[1] || '';
      while (fr.length > minF && fr.charAt(fr.length - 1) === '0') fr = fr.slice(0, -1);
      var cur = opts.style === 'currency' && opts.currency === 'USD' ? '$' : '';
      return (neg ? '-' : '') + cur + ip + (fr.length ? '.' + fr : '');
    } };
  };
  window.Intl = Intl;
}
function URLSearchParams(init) {
  this._pairs = [];
  if (typeof init === 'string') {
    var s = init.replace(/^\?/, '');
    if (s) s.split('&').forEach(function (kv) {
      if (!kv) return;
      var i = kv.indexOf('=');
      var k = i < 0 ? kv : kv.slice(0, i);
      var v = i < 0 ? '' : kv.slice(i + 1);
      this._pairs.push([decodeURIComponent(k.replace(/\+/g, ' ')), decodeURIComponent(v.replace(/\+/g, ' '))]);
    }, this);
  } else if (init && typeof init === 'object') {
    for (var k in init) if (Object.prototype.hasOwnProperty.call(init, k)) this._pairs.push([String(k), String(init[k])]);
  }
}
URLSearchParams.prototype.has = function (k) { return this._pairs.some(function (p) { return p[0] === k; }); };
URLSearchParams.prototype.get = function (k) { for (var i = 0; i < this._pairs.length; i++) if (this._pairs[i][0] === k) return this._pairs[i][1]; return null; };
URLSearchParams.prototype.set = function (k, v) { this['delete'](k); this._pairs.push([k, String(v)]); };
URLSearchParams.prototype.append = function (k, v) { this._pairs.push([k, String(v)]); };
URLSearchParams.prototype['delete'] = function (k) { this._pairs = this._pairs.filter(function (p) { return p[0] !== k; }); };
URLSearchParams.prototype.toString = function () { return this._pairs.map(function (p) { return encodeURIComponent(p[0]) + '=' + encodeURIComponent(p[1]); }).join('&'); };
window.URLSearchParams = URLSearchParams;

var __ALL_INFO = __ALL_INFO_JSON__;
var __PRICING_JSON = __PRICING_JSON_TEXT__;
if (__PRICING_JSON) {
  window.fetch = function (url) {
    if (String(url).indexOf('pricing.json') >= 0) {
      return Promise.resolve({ ok: true, status: 200, json: function () { return Promise.resolve(JSON.parse(__PRICING_JSON)); } });
    }
    return Promise.reject(new Error('offline prerender'));
  };
}

var ALL_EL = [];
var BY_ID = {};
function __splitClasses(v) { return String(v || '').split(/\s+/).filter(function (x) { return x; }); }
function mkEl(info) {
  var attrs = {};
  for (var k in info.attrs) attrs[k] = info.attrs[k];
  var el = {
    tagName: String(info.tag || '').toUpperCase(),
    _attrs: attrs,
    id: attrs.id || '',
    _text: info.text !== undefined ? info.text : '',
    _html: '',
    _kind: null,
    _changed: false,
    _classChanged: false,
    _value: info.value !== undefined && info.value !== null ? String(info.value) : (attrs.value !== undefined ? attrs.value : ''),
    checked: Object.prototype.hasOwnProperty.call(attrs, 'checked'),
    selected: Object.prototype.hasOwnProperty.call(attrs, 'selected'),
    hidden: Object.prototype.hasOwnProperty.call(attrs, 'hidden'),
    open: Object.prototype.hasOwnProperty.call(attrs, 'open'),
    disabled: Object.prototype.hasOwnProperty.call(attrs, 'disabled'),
    style: { setProperty: function () {}, removeProperty: function () {}, getPropertyValue: function () { return ''; } },
    _listeners: {},
    addEventListener: function (t, fn) { (this._listeners[t] = this._listeners[t] || []).push(fn); },
    removeEventListener: function () {},
    dispatchEvent: function () { return true; },
    getAttribute: function (k) { var v = this._attrs[k]; return v === undefined ? null : String(v); },
    setAttribute: function (k, v) { this._attrs[k] = String(v); if (k === 'id') this.id = String(v); },
    hasAttribute: function (k) { return this._attrs[k] !== undefined; },
    removeAttribute: function (k) { delete this._attrs[k]; },
    appendChild: function (c) { return c; },
    removeChild: function (c) { return c; },
    focus: function () {}, blur: function () {}, select: function () {}, click: function () {},
    scrollIntoView: function () {},
    querySelector: function (sel) { return __qs(sel, true); },
    querySelectorAll: function (sel) { return __qs(sel, false); },
    _options: info.options || []
  };
  Object.defineProperty(el, 'textContent', {
    get: function () {
      if (this._changed && this._kind === 'text') return this._text;
      if (this._changed && this._kind === 'html') return this._html;
      return this._text;
    },
    set: function (v) { this._text = String(v); this._kind = 'text'; this._changed = true; }
  });
  Object.defineProperty(el, 'innerHTML', {
    get: function () { return this._changed && this._kind === 'html' ? this._html : this._html; },
    set: function (v) { this._html = String(v); this._kind = 'html'; this._changed = true; __registerFragment(this._html); }
  });
  Object.defineProperty(el, 'className', {
    get: function () { return this._attrs['class'] || ''; },
    set: function (v) { this._attrs['class'] = String(v); this._classChanged = true; }
  });
  Object.defineProperty(el, 'value', {
    get: function () { return this._value; },
    set: function (v) { this._value = String(v); }
  });
  el.classList = {
    contains: function (c) { return __splitClasses(el._attrs['class']).indexOf(c) >= 0; },
    add: function (c) { var a = __splitClasses(el._attrs['class']); if (a.indexOf(c) < 0) a.push(c); el._attrs['class'] = a.join(' '); el._classChanged = true; },
    remove: function (c) { el._attrs['class'] = __splitClasses(el._attrs['class']).filter(function (x) { return x !== c; }).join(' '); el._classChanged = true; },
    toggle: function (c, force) {
      var has = this.contains(c);
      var on = force === undefined ? !has : !!force;
      if (on && !has) this.add(c); else if (!on && has) this.remove(c);
      return on;
    }
  };
  return el;
}
for (var __i = 0; __i < __ALL_INFO.length; __i++) {
  var __e = mkEl(__ALL_INFO[__i]);
  ALL_EL.push(__e);
  if (__e.id) BY_ID[__e.id] = __e;
}
function __parseAttrs(s) {
  var attrs = {};
  var re = /([\w:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?/g, m;
  while ((m = re.exec(s))) {
    var v = m[2] !== undefined ? m[2] : (m[3] !== undefined ? m[3] : (m[4] !== undefined ? m[4] : ''));
    attrs[m[1]] = v;
  }
  return attrs;
}
function __registerFragment(htmlStr) {
  if (!htmlStr || htmlStr.indexOf('<') < 0) return;
  var re = /<([a-zA-Z][\w:-]*)((?:"[^"]*"|'[^']*'|[^>"'])*)>/g, m;
  var found = [];
  while ((m = re.exec(htmlStr))) {
    var tag = m[1].toLowerCase();
    if (tag === 'script' || tag === 'style') continue;
    var attrs = __parseAttrs(m[2]);
    var hasData = false;
    for (var k in attrs) if (k.indexOf('data-') === 0) hasData = true;
    if (!attrs.id && !attrs['class'] && !hasData) continue;
    var info = { tag: tag, attrs: attrs };
    if (attrs.value !== undefined) info.value = attrs.value;
    var el = mkEl(info);
    found.push(el);
  }
  if (!found.length) return;
  // newest elements first so querySelector picks the fresh nodes
  for (var i = found.length - 1; i >= 0; i--) {
    ALL_EL.unshift(found[i]);
    if (found[i].id) BY_ID[found[i].id] = found[i];
  }
}
function __parseSel(sel) {
  sel = String(sel || '').trim();
  var out = { tag: null, classes: [], attrs: [] };
  var m = sel.match(/^([a-zA-Z][\w-]*)/);
  var rest = sel;
  if (m) { out.tag = m[1].toLowerCase(); rest = sel.slice(m[1].length); }
  var re = /\.([\w-]+)|\[([\w-]+)(?:=(?:"([^"]*)"|'([^']*)'|([^\]]*)))?\]/g, mm;
  while ((mm = re.exec(rest))) {
    if (mm[1]) out.classes.push(mm[1]);
    else {
      var val = mm[3] !== undefined ? mm[3] : (mm[4] !== undefined ? mm[4] : (mm[5] !== undefined ? mm[5].replace(/^"|"$/g, '') : null));
      out.attrs.push({ name: mm[2], val: val });
    }
  }
  return out;
}
function __matches(el, s) {
  if (s.tag && el.tagName.toLowerCase() !== s.tag) return false;
  var cls = __splitClasses(el._attrs['class']);
  for (var i = 0; i < s.classes.length; i++) if (cls.indexOf(s.classes[i]) < 0) return false;
  for (var j = 0; j < s.attrs.length; j++) {
    var a = s.attrs[j];
    var v = el._attrs[a.name];
    if (v === undefined) return false;
    if (a.val !== null && String(v) !== a.val) return false;
  }
  return true;
}
function __qs(sel, first) {
  var s = __parseSel(sel);
  var out = [], seen = {};
  for (var i = 0; i < ALL_EL.length; i++) {
    var el = ALL_EL[i];
    if (el.id) { if (seen[el.id]) continue; seen[el.id] = true; }
    if (__matches(el, s)) { if (first) return el; out.push(el); }
  }
  return first ? null : out;
}
var document = {
  readyState: 'complete',
  documentElement: { lang: 'en', style: {} },
  body: { appendChild: function () {}, removeChild: function () {}, style: {} },
  head: { appendChild: function () {} },
  getElementById: function (id) { return BY_ID[id] || null; },
  querySelectorAll: function (sel) { return __qs(sel, false); },
  querySelector: function (sel) { return __qs(sel, true); },
  createElement: function (tag) { return mkEl({ tag: tag, attrs: {} }); },
  addEventListener: function (t, fn) { if (t === 'DOMContentLoaded' && typeof fn === 'function') __DOM_READY.push(fn); },
  removeEventListener: function () {},
  execCommand: function () { return false; }
};
window.document = document;
"""

CAPTURE_JS = r"""
JSON.stringify(ALL_EL.filter(function (e) { return e.id && (e._changed || e._classChanged); }).map(function (e) {
  return { id: e.id, kind: e._kind, text: e._text, html: e._html, cls: e._attrs['class'] || '' };
}))
"""


# --------------------------------------------------------------------------- helpers
RELEVANT_TAGS = {"input", "select", "button", "textarea", "label", "details", "summary", "form", "option", "iframe"}


def is_relevant(el: dict) -> bool:
    if el["id"]:
        return True
    if el["tag"] in RELEVANT_TAGS:
        return True
    for k in el["attrs"]:
        if k == "class" or k.startswith("data-"):
            return True
    return False


def find_scripts(doc: DocParser, src: str) -> tuple[list[str], list[str]]:
    """Return (inline_scripts, external_srcs) in document order."""
    inline, external = [], []
    for el in doc.scripts:
        attrs = el["attrs"]
        typ = (attrs.get("type") or "").strip().lower()
        if attrs.get("src"):
            if not typ or typ in ("text/javascript", "application/javascript", "module"):
                external.append(attrs["src"])
            continue
        if typ in ("application/json", "application/ld+json"):
            continue
        body = src[el["content_start"]:el["content_end"] or el["content_start"]]
        if body.strip():
            inline.append(body)
    return inline, external


def run_page(root: Path, src: str, doc: DocParser, pricing_text: str | None) -> tuple[list[dict], str | None]:
    """Execute page scripts in QuickJS; return (captured element changes, error)."""
    info = []
    for el in doc.elements:
        if not is_relevant(el):
            continue
        d = {"tag": el["tag"], "attrs": el["attrs"]}
        if el["tag"] == "select":
            opts = el.get("_options") or []
            sel = [o["value"] for o in opts if o["selected"]]
            d["value"] = sel[0] if sel else (opts[0]["value"] if opts else "")
            d["options"] = opts
        if el["tag"] in ("script", "textarea") and el["content_end"] is not None:
            d["text"] = src[el["content_start"]:el["content_end"]]
        info.append(d)

    stub = (STUB_HEAD
            .replace("__ALL_INFO_JSON__", json.dumps(info, ensure_ascii=False).replace("</", "<\\/"))
            .replace("__PRICING_JSON_TEXT__", json.dumps(pricing_text) if pricing_text else "null"))

    ctx = quickjs.Context()
    try:
        ctx.eval(stub)
        inline, external = find_scripts(doc, src)
        for ext in external:
            p = (root / ext.lstrip("/")).resolve()
            if not p.exists():
                return [], f"missing external script {ext}"
            ctx.eval(p.read_text(encoding="utf-8"))
        for code in inline:
            ctx.eval(code)
        for _ in range(500):
            if not ctx.execute_pending_job():
                break
        # fire DOMContentLoaded listeners that were queued while readyState was loading (none here)
        if ctx.eval("__DOM_READY.length") > 0:
            ctx.eval("__DOM_READY.slice().forEach(function (fn) { fn(); })")
            for _ in range(500):
                if not ctx.execute_pending_job():
                    break
        out = ctx.eval(CAPTURE_JS)
        return json.loads(out), None
    except Exception as exc:  # noqa: BLE001
        return [], f"{type(exc).__name__}: {exc}"


def escape_text(s: str) -> str:
    return html_lib.escape(s, quote=False)


def expected_inner(change: dict) -> str:
    if change.get("kind") == "html":
        return change.get("html") or ""
    return escape_text(change.get("text") or "")


def class_attr_of(start_tag: str) -> str | None:
    m = re.search(r'\sclass\s*=\s*"([^"]*)"', start_tag)
    if m:
        return m.group(1)
    m = re.search(r"\sclass\s*=\s*'([^']*)'", start_tag)
    if m:
        return m.group(1)
    return None


def replace_class(start_tag: str, new_cls: str) -> str:
    esc = new_cls.replace("&", "&amp;").replace('"', "&quot;")
    if re.search(r'\sclass\s*=\s*"[^"]*"', start_tag):
        return re.sub(r'(\sclass\s*=\s*)"[^"]*"', lambda m: m.group(1) + '"' + esc + '"', start_tag, count=1)
    if re.search(r"\sclass\s*=\s*'[^']*'", start_tag):
        return re.sub(r"(\sclass\s*=\s*)'[^']*'", lambda m: m.group(1) + '"' + esc + '"', start_tag, count=1)
    # insert before the closing '>' (or '/>')
    if start_tag.endswith("/>"):
        return start_tag[:-2].rstrip() + ' class="' + esc + '"/>'
    return start_tag[:-1].rstrip() + ' class="' + esc + '">'


def process_file(root: Path, path: Path, pricing_text: str | None, check: bool) -> tuple[bool, list[str]]:
    src = path.read_text(encoding="utf-8")
    doc = DocParser(src)
    doc.feed(src)
    doc.close()
    changes, err = run_page(root, src, doc, pricing_text)
    if err:
        return False, [f"JS error: {err}"]

    # dedupe by id: last one wins
    by_id: dict[str, dict] = {}
    for c in changes:
        if c["id"] in doc.by_id:
            by_id[c["id"]] = c

    patches = []  # (start, end, replacement, id)
    class_patches = []  # (start, end, replacement, id)
    notes = []

    for eid, c in by_id.items():
        el = doc.by_id[eid]
        if el["void"] or el["content_end"] is None:
            continue
        if c.get("_changed") or c.get("kind") is not None:
            new_inner = expected_inner(c)
            old_inner = src[el["content_start"]:el["content_end"]]
            if new_inner != old_inner:
                notes.append(f"#{eid}: {'html' if c.get('kind') == 'html' else 'text'} inner changed ({len(old_inner)} -> {len(new_inner)} chars)")
                patches.append((el["content_start"], el["content_end"], new_inner, eid))

    for c in changes:
        eid = c["id"]
        if eid not in doc.by_id:
            continue
        el = doc.by_id[eid]
        start_tag = src[el["start"]:el["tag_end"]]
        old_cls = class_attr_of(start_tag)
        if (c.get("cls") or "") != (old_cls or "") and (c.get("cls") or "") != "":
            # only when the script actually changed the class (classList/className)
            # We cannot tell from capture alone if unchanged; compare.
            new_tag = replace_class(start_tag, c["cls"])
            if new_tag != start_tag:
                notes.append(f"#{eid}: class {old_cls!r} -> {c['cls']!r}")
                class_patches.append((el["start"], el["tag_end"], new_tag, eid))

    # drop nested patches (covered by an outer patch)
    def prune(items):
        items = sorted(items, key=lambda x: (x[0], -x[1]))
        kept = []
        last_end = -1
        for it in items:
            if it[0] < last_end:
                continue
            kept.append(it)
            last_end = it[1]
        return kept

    patches = prune(patches)
    class_patches = prune(class_patches)

    if check:
        return (len(patches) == 0 and len(class_patches) == 0), notes

    if not patches and not class_patches:
        return True, notes

    new_src = src
    for start, end, rep, _ in sorted(patches + class_patches, key=lambda x: x[0], reverse=True):
        new_src = new_src[:start] + rep + new_src[end:]
    path.write_text(new_src, encoding="utf-8")
    return True, notes


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent), help="site directory (default: repo root)")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--match", default="*.html")
    ap.add_argument("--exclude", default="embed.html")
    ap.add_argument("--pricing", default="", help="path to pricing.json for Site 3 pages (auto-detected at data/pricing.json)")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    pricing_path = Path(args.pricing) if args.pricing else (root / "data" / "pricing.json")
    pricing_text = pricing_path.read_text(encoding="utf-8") if pricing_path.exists() else None

    files = sorted(p for p in root.glob(args.match) if p.name != args.exclude)
    stale = []
    failed = False
    for path in files:
        ok, notes = process_file(root, path, pricing_text, args.check)
        if args.check:
            if not ok:
                stale.append(path.name)
                print(f"[stale] {path.name}")
                for n in notes:
                    print("   ", n)
            else:
                print(f"[ok] {path.name} ({len(notes)} pre-rendered elements in sync)")
        else:
            print(f"[write] {path.name}: {len(notes)} values")
            for n in notes[:8]:
                print("   ", n)
            if len(notes) > 8:
                print(f"    ... and {len(notes) - 8} more")
    if args.check and stale:
        print("out of sync: " + ", ".join(stale))
        return 1
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
