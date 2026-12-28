#!/usr/bin/env python3
"""Proper Search page signal extractor. Standard library only.

Usage:
  python3 page_signals.py https://example.com/page
  python3 page_signals.py --file saved_page.html [--url https://example.com/page]

Prints JSON with the on-page signals the audit uses.
"""
import argparse
import json
import re
import sys
import urllib.error
import urllib.request
import gzip
import zlib
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

UA = "Mozilla/5.0 (compatible; ProperSearchAudit/1.0; +https://jerseyproper.com)"


class Signals(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.meta = {}
        self.links_rel = {}
        self.headings = []
        self.jsonld_raw = []
        self.anchors = []
        self.images = []
        self.lang = None
        self.text_parts = []
        self._stack = []
        self._cur_heading = None
        self._in_title = False
        self._in_jsonld = False
        self._jsonld_buf = []
        self._cur_anchor = None
        self._skip = 0
        self._svg_depth = 0
        self.title_count = 0

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "svg":
            self._svg_depth += 1
        if tag == "html":
            self.lang = a.get("lang") or None
        elif tag == "title":
            if self._svg_depth:
                return  # <title> inside inline SVG is an icon label, not the page title
            self._in_title = True
            self.title_count += 1
        elif tag == "meta":
            key = (a.get("name") or a.get("property") or a.get("http-equiv") or "").lower()
            if key:
                self.meta[key] = a.get("content", "")
            if a.get("charset"):
                self.meta["charset"] = a["charset"]
        elif tag == "link":
            for rel in a.get("rel", "").lower().split():
                self.links_rel.setdefault(rel, []).append(
                    {"href": a.get("href", ""), "hreflang": a.get("hreflang")}
                )
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._cur_heading = [tag, []]
        elif tag == "script":
            if "ld+json" in a.get("type", "").lower():
                self._in_jsonld = True
                self._jsonld_buf = []
            else:
                self._skip += 1
        elif tag in ("style", "noscript", "svg"):
            self._skip += 1
        elif tag == "a":
            self._cur_anchor = {"href": a.get("href", ""), "rel": a.get("rel", ""), "text": []}
        elif tag == "img":
            self.images.append({"src": a.get("src", ""), "alt": a.get("alt"), "loading": a.get("loading")})

    def handle_endtag(self, tag):
        if tag == "svg" and self._svg_depth:
            self._svg_depth -= 1
        if tag == "title":
            self._in_title = False
        elif self._cur_heading and tag == self._cur_heading[0]:
            text = " ".join("".join(self._cur_heading[1]).split())
            self.headings.append({"level": tag, "text": text})
            self._cur_heading = None
        elif tag == "script":
            if self._in_jsonld:
                self.jsonld_raw.append("".join(self._jsonld_buf))
                self._in_jsonld = False
            elif self._skip:
                self._skip -= 1
        elif tag in ("style", "noscript", "svg") and self._skip:
            self._skip -= 1
        elif tag == "a" and self._cur_anchor is not None:
            self._cur_anchor["text"] = " ".join("".join(self._cur_anchor["text"]).split())
            self.anchors.append(self._cur_anchor)
            self._cur_anchor = None

    def handle_data(self, data):
        if self._in_jsonld:
            self._jsonld_buf.append(data)
            return
        if self._in_title:
            self.title += data
        if self._skip:
            return
        if self._cur_heading is not None:
            self._cur_heading[1].append(data)
        if self._cur_anchor is not None:
            self._cur_anchor["text"].append(data)
        self.text_parts.append(data)


def schema_types(blocks):
    types, errors = [], []

    def walk(node):
        if isinstance(node, dict):
            t = node.get("@type")
            if isinstance(t, list):
                types.extend(str(x) for x in t)
            elif t:
                types.append(str(t))
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    for i, raw in enumerate(blocks):
        try:
            walk(json.loads(raw))
        except json.JSONDecodeError as e:
            errors.append(f"block {i + 1}: {e.msg} at line {e.lineno}")
    return sorted(set(types)), errors


class _Redirects(urllib.request.HTTPRedirectHandler):
    """Record each redirect hop so the audit can see chains."""
    chain = []

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _Redirects.chain.append({"url": req.full_url, "status": code, "location": newurl})
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _decode(raw, encoding):
    enc = (encoding or "").lower()
    try:
        if enc == "gzip" or raw[:2] == b"\x1f\x8b":
            return gzip.decompress(raw)
        if enc == "deflate":
            try:
                return zlib.decompress(raw)
            except zlib.error:
                return zlib.decompress(raw, -zlib.MAX_WBITS)
    except Exception:
        pass
    return raw


def fetch(url):
    """Return (html, status, final_url, headers, redirect_chain, error).

    HTTP error responses (404, 500, ...) still return their body so the page can be
    analyzed and the status reported, instead of aborting.
    """
    if not url.lower().startswith(("http://", "https://")):
        url = "https://" + url
    _Redirects.chain = []
    opener = urllib.request.build_opener(_Redirects)
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
        "Accept-Encoding": "gzip, deflate",
    })
    error = None
    try:
        r = opener.open(req, timeout=20)
        raw, status, final, headers = r.read(), r.status, r.geturl(), dict(r.headers)
        r.close()
    except urllib.error.HTTPError as e:
        raw, status, final, headers = e.read(), e.code, e.geturl(), dict(e.headers or {})
        error = "HTTP %s" % e.code
    ctype = headers.get("Content-Type", "") if headers else ""
    m = None
    import re as _re
    m = _re.search(r"charset=([\w-]+)", ctype, _re.I)
    body = _decode(raw, headers.get("Content-Encoding") if headers else None).decode(m.group(1) if m else "utf-8", "replace")
    return body, status, final, headers, list(_Redirects.chain), error


def analyze(html, url=None, status=None, final_url=None, headers=None):
    p = Signals()
    p.feed(html)
    base = final_url or url or ""
    def _site(h):
        h = (h or "").lower().split(":")[0]
        return h[4:] if h.startswith("www.") else h

    host = _site(urlparse(base).netloc)

    def _internal(h):
        h = _site(h)
        # same host, or a subdomain / parent domain of the audited host (www, language subdomains)
        return h == "" or (bool(host) and (h == host or h.endswith("." + host) or host.endswith("." + h)))
    internal, external, nofollow = set(), set(), 0
    for a in p.anchors:
        href = a["href"].strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        absu = urljoin(base, href) if base else href
        if "nofollow" in a["rel"].lower():
            nofollow += 1
        (internal if _internal(urlparse(absu).netloc) else external).add(absu.split("#")[0])
    types, schema_errors = schema_types(p.jsonld_raw)
    text = " ".join(" ".join(p.text_parts).split())
    words = len(re.findall(r"\b\w+\b", text))
    h1s = [h["text"] for h in p.headings if h["level"] == "h1"]
    title = " ".join(p.title.split())
    desc = p.meta.get("description", "")
    robots_meta = p.meta.get("robots", "")
    x_robots = (headers or {}).get("X-Robots-Tag") or (headers or {}).get("x-robots-tag")
    canon = [l["href"] for l in p.links_rel.get("canonical", [])]
    missing_alt = [i["src"] for i in p.images if i["alt"] is None]

    flags = []
    if not title:
        flags.append("missing title")
    elif not 30 <= len(title) <= 60:
        flags.append(f"title length {len(title)} (aim 30 to 60)")
    if not desc:
        flags.append("missing meta description")
    elif not 120 <= len(desc) <= 160:
        flags.append(f"meta description length {len(desc)} (aim 120 to 160)")
    if len(h1s) != 1:
        flags.append(f"{len(h1s)} H1 tags (aim 1)")
    robots_all = re.sub(r"max-image-preview\s*:\s*none", "", (robots_meta + " " + (x_robots or "")).lower())
    if re.search(r"\b(noindex|none)\b", robots_all):  # "none" means noindex, nofollow
        flags.append("noindex present")
    if not canon:
        flags.append("no canonical")
    elif len(canon) > 1:
        flags.append("multiple canonicals")
    if not p.jsonld_raw:
        flags.append("no JSON-LD")
    if schema_errors:
        flags.append("invalid JSON-LD")
    if "viewport" not in p.meta:
        flags.append("no viewport meta")
    if missing_alt:
        flags.append(f"{len(missing_alt)} images missing alt")
    if words < 300:
        flags.append(f"thin content ({words} words)")
    if words < 100 and re.search(r"<script\b(?![^>]*ld\+json)", html, re.I):
        flags.append("little text in raw HTML; page may be rendered by JavaScript, so confirm content, headings and links in a browser")

    return {
        "url": url,
        "final_url": final_url,
        "status": status,
        "lang": p.lang,
        "title": title,
        "title_length": len(title),
        "meta_description": desc,
        "meta_description_length": len(desc),
        "meta_robots": robots_meta or None,
        "x_robots_tag": x_robots,
        "canonical": canon,
        "hreflang": [l for l in p.links_rel.get("alternate", []) if l.get("hreflang")],
        "open_graph": {k: v for k, v in p.meta.items() if k.startswith("og:")},
        "twitter": {k: v for k, v in p.meta.items() if k.startswith("twitter:")},
        "h1": h1s,
        "headings": p.headings[:80],
        "schema_types": types,
        "schema_blocks": len(p.jsonld_raw),
        "schema_errors": schema_errors,
        "word_count": words,
        "internal_links": len(internal),
        "external_links": len(external),
        "nofollow_links": nofollow,
        "images": len(p.images),
        "images_missing_alt": missing_alt[:25],
        "has_viewport": "viewport" in p.meta,
        "flags": flags,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", nargs="?")
    ap.add_argument("--file", help="read saved HTML instead of fetching")
    ap.add_argument("--url", dest="url_opt", help="page URL to resolve links against when using --file")
    a = ap.parse_args()
    a.url = a.url or a.url_opt
    if a.file:
        with open(a.file, encoding="utf-8", errors="replace") as f:
            result = analyze(f.read(), url=a.url, final_url=a.url)
    elif a.url:
        try:
            html, status, final, headers, chain, error = fetch(a.url)
        except Exception as e:
            print(json.dumps({"url": a.url, "error": str(e)}, indent=2))
            sys.exit(1)
        result = analyze(html, a.url, status, final, headers)
        result["redirect_chain"] = chain
        if error:
            result["error"] = error
    else:
        ap.error("give a URL or --file")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
