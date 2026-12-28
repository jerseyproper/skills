#!/usr/bin/env python3
"""Proper Search SEO / GEO / AEO audit. Standard library only, Python 3.8+.

A free skill from Jersey Proper (https://jerseyproper.com).

Usage:
  python3 audit.py https://example.com
  python3 audit.py example.com --format json
  python3 audit.py https://example.com --format markdown --output report.md
  python3 audit.py https://example.com --format html --out report.html
  python3 audit.py --file saved_page.html --url https://example.com --robots robots.txt

Live mode fetches the page, /robots.txt, sitemaps, /llms.txt and /llms-full.txt,
then scores Technical SEO, AEO (answer engines) and GEO (generative engines).
Exit codes: 0 audit completed, 2 the page could not be fetched or read.
"""
import argparse
import datetime as _dt
import gzip
import html
import json
import os
import re
import socket
import ssl
import sys
import time
import zlib
from html.parser import HTMLParser
from urllib import error as urlerror
from urllib import request as urlrequest
from urllib.parse import urljoin, urlparse, urlunparse

VERSION = "1.0.0"
UA = "Mozilla/5.0 (compatible; ProperSearchAudit/%s; +https://jerseyproper.com)" % VERSION
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
MAX_BYTES = 5_000_000
STUDIO_URL = "https://jerseyproper.com"
REPO_URL = "https://github.com/jerseyproper/skills"

# Crawlers checked in robots.txt. kind: search | ai-search | ai-user | ai-training
BOTS = [
    ("Googlebot", "search", "Google Search and AI Overviews"),
    ("Bingbot", "search", "Bing Search and Copilot answers"),
    ("OAI-SearchBot", "ai-search", "ChatGPT search results and citations"),
    ("ChatGPT-User", "ai-user", "Pages ChatGPT opens for a user's live request"),
    ("Claude-SearchBot", "ai-search", "Claude search results and citations"),
    ("Claude-User", "ai-user", "Pages Claude opens for a user's live request"),
    ("PerplexityBot", "ai-search", "Perplexity answers and citations"),
    ("Perplexity-User", "ai-user", "Pages Perplexity opens for a user's live request"),
    ("Applebot", "search", "Apple search (Siri, Spotlight)"),
    ("GPTBot", "ai-training", "OpenAI model training"),
    ("ClaudeBot", "ai-training", "Anthropic model training"),
    ("Claude-Web", "ai-training", "Older Anthropic crawler token"),
    ("anthropic-ai", "ai-training", "Older Anthropic crawler token"),
    ("Google-Extended", "ai-training", "Gemini training and grounding (not Search indexing)"),
    ("Applebot-Extended", "ai-training", "Apple Intelligence training"),
    ("CCBot", "ai-training", "Common Crawl, used by many model trainers"),
    ("Bytespider", "ai-training", "ByteDance crawler"),
    ("meta-externalagent", "ai-training", "Meta AI training"),
]

ORG_TYPES = {"Organization", "Corporation", "LocalBusiness", "ProfessionalService", "OnlineBusiness",
             "NGO", "GovernmentOrganization", "EducationalOrganization", "NewsMediaOrganization",
             "Store", "Restaurant", "MedicalBusiness", "LegalService", "HomeAndConstructionBusiness",
             "RealEstateAgent", "FinancialService", "Dentist", "Physician", "AutoDealer", "Person"}
CONTENT_TYPES = {"Article", "BlogPosting", "NewsArticle", "TechArticle", "Report", "ScholarlyArticle"}
ANSWER_TYPES = {"FAQPage", "QAPage", "HowTo"}
QUESTION_RE = re.compile(r"^(what|how|why|when|where|who|which|can|could|should|does|do|is|are|will|would)\b|\?\s*$", re.I)
STRONG_DEFINITION_RE = re.compile(
    r"\b(is|are)\s+(a|an|the)\b|\b(means|refers to)\b|"
    r"^(we|our \w+)\s+(help|build|design|make|provide|offer|serve|create)\b|"
    r"\b(provides|offers|speciali[sz]es in)\b", re.I)
NOTICE_RE = re.compile(r"\b(update|notice|cookie|consent|banner|javascript|subscribe|newsletter|donate|donation)", re.I)
NOUN_PHRASE_RE = re.compile(r"^(a|an|the)\s+(?=[^.]*\b(for|that|who|serving|helping)\b)", re.I)
DEFINITION_RE = re.compile(r"\b(is|are|means|refers to|helps|provides|offers|builds|designs|makes|serves|speciali[sz]es in)\b", re.I)
DATE_TEXT_RE = re.compile(
    r"\b(?:(?:updated|published|posted|last modified|reviewed)\s*(?:on|:)?\s*)?"
    r"(?:(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?\s+\d{1,2},?\s+20\d\d"
    r"|\d{1,2}\s+(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?\s+20\d\d"
    r"|20\d\d-\d\d-\d\d)", re.I)
UPDATED_RE = re.compile(r"\b(updated|last modified|last updated|reviewed)\b", re.I)
AUTHOR_RE = re.compile(r"\b(by\s+[A-Z][a-z]+|author|written by|reviewed by|founder)\b")
FACT_RE = re.compile(r"(\$\s?\d[\d,.]*|\b\d+(\.\d+)?\s?%|\b(19|20)\d\d\b|\b\d[\d,]*\+?\s+(years|clients|customers|projects|people|users|days|weeks|hours|locations|countries|cities)\b)", re.I)
CONTACT_RE = re.compile(r"(\(?\b\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}\b|[\w.+-]+@[\w-]+\.[\w.]+)")
AUTHORITY_HOSTS = ("wikipedia.org", "wikidata.org", ".gov", ".edu", "schema.org", "nih.gov", "who.int")
SOCIAL_HOSTS = ("facebook.com", "instagram.com", "linkedin.com", "x.com", "twitter.com", "tiktok.com",
                "youtube.com", "pinterest.com", "github.com", "threads.net", "yelp.com", "google.com")


# --------------------------------------------------------------------------- fetching

class _NoRedirect(urlrequest.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urlrequest.build_opener(_NoRedirect)
_OPENER_INSECURE = urlrequest.build_opener(_NoRedirect, urlrequest.HTTPSHandler(context=ssl._create_unverified_context()))


def _open(req, timeout, insecure):
    return (_OPENER_INSECURE if insecure else _OPENER).open(req, timeout=timeout)


def _decode_body(raw, encoding):
    enc = (encoding or "").lower().strip()
    try:
        if enc == "gzip" or raw[:2] == b"\x1f\x8b":
            return gzip.decompress(raw)
        if enc == "deflate":
            try:
                return zlib.decompress(raw)
            except zlib.error:
                return zlib.decompress(raw, -zlib.MAX_WBITS)
        if enc == "br":
            try:
                import brotli  # optional, not required
                return brotli.decompress(raw)
            except Exception:
                return raw
    except Exception:
        return raw
    return raw


def _charset(headers, body):
    ctype = headers.get("Content-Type", "") if headers else ""
    m = re.search(r"charset=([\w-]+)", ctype, re.I)
    if not m:
        m = re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", body[:4096], re.I)
        if m:
            return m.group(1).decode("ascii", "ignore")
        return "utf-8"
    return m.group(1)


def fetch(url, timeout=15.0, max_redirects=10, ua=UA):
    """Fetch a URL, following redirects manually so the chain is recorded.

    Returns a dict. Never raises for network problems; errors land in ['error'].
    """
    result = {"requested_url": url, "final_url": url, "status": None, "redirects": [],
              "headers": {}, "text": "", "bytes": 0, "elapsed_ms": None, "error": None,
              "tls_warning": None, "user_agent": ua}
    start = time.perf_counter()
    current = url
    insecure = False
    for _ in range(max_redirects + 1):
        req = urlrequest.Request(current, headers={
            "User-Agent": ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,text/plain;q=0.8,*/*;q=0.7",
            "Accept-Encoding": "gzip, deflate",
            "Accept-Language": "en-US,en;q=0.9",
        })
        try:
            resp = _open(req, timeout, insecure)
            status = resp.getcode()
            headers = resp.headers
            raw = resp.read(MAX_BYTES + 1)
            resp.close()
        except urlerror.HTTPError as e:
            status = e.code
            headers = e.headers
            if status in (301, 302, 303, 307, 308) and headers and headers.get("Location"):
                nxt = urljoin(current, headers.get("Location"))
                result["redirects"].append({"url": current, "status": status, "location": nxt})
                current = nxt
                continue
            try:
                raw = e.read(MAX_BYTES + 1)
            except Exception:
                raw = b""
        except ssl.SSLCertVerificationError as e:
            if not insecure:
                insecure = True
                result["tls_warning"] = "TLS certificate did not verify: %s" % (getattr(e, "verify_message", None) or e)
                continue
            result["error"] = "TLS error: %s" % e
            break
        except ssl.SSLError as e:
            if "CERTIFICATE_VERIFY_FAILED" in str(e) and not insecure:
                insecure = True
                result["tls_warning"] = "TLS certificate did not verify: %s" % e
                continue
            result["error"] = "TLS error: %s" % e
            break
        except urlerror.URLError as e:
            reason = getattr(e, "reason", e)
            if isinstance(reason, ssl.SSLCertVerificationError) or "CERTIFICATE_VERIFY_FAILED" in str(reason):
                if not insecure:
                    insecure = True
                    result["tls_warning"] = "TLS certificate did not verify: %s" % reason
                    continue
            if isinstance(reason, socket.timeout):
                result["error"] = "Timed out after %ss" % timeout
            elif isinstance(reason, socket.gaierror):
                result["error"] = "Could not resolve host: %s" % urlparse(current).hostname
            else:
                result["error"] = "Connection failed: %s" % reason
            break
        except socket.timeout:
            result["error"] = "Timed out after %ss" % timeout
            break
        except (ConnectionError, OSError) as e:
            result["error"] = "Connection failed: %s" % e
            break
        except ValueError as e:
            result["error"] = "Invalid URL: %s" % e
            break

        # Some firewalls reject unknown agents. Retry once with a browser agent.
        if status in (403, 406, 429, 503) and ua != BROWSER_UA and not result.get("_retried"):
            result["_retried"] = True
            retry = fetch(current, timeout=timeout, max_redirects=max_redirects, ua=BROWSER_UA)
            if retry["status"] and retry["status"] < 400:
                retry["redirects"] = result["redirects"] + retry["redirects"]
                retry["requested_url"] = url
                retry["note"] = "Server refused the audit user agent (HTTP %s); retried with a browser user agent." % status
                return retry

        result["status"] = status
        result["final_url"] = current
        result["headers"] = {k: v for k, v in (headers.items() if headers else [])}
        truncated = len(raw) > MAX_BYTES
        raw = raw[:MAX_BYTES]
        body = _decode_body(raw, headers.get("Content-Encoding") if headers else None)
        result["bytes"] = len(body)
        result["truncated"] = truncated
        result["text"] = body.decode(_charset(headers, body), errors="replace")
        break
    else:
        result["error"] = "Too many redirects (more than %d)" % max_redirects
    result["elapsed_ms"] = int((time.perf_counter() - start) * 1000)
    result.pop("_retried", None)
    return result


def normalize_url(url):
    url = url.strip()
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    return url


# --------------------------------------------------------------------------- HTML parsing

BLOCK_TAGS = {"p", "div", "section", "article", "li", "br", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "blockquote", "dd", "dt"}
SKIP_TEXT = {"script", "style", "noscript", "template", "svg", "iframe", "canvas"}


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.titles = []
        self.meta = []            # list of (key, content)
        self.links = []           # link rel entries
        self.headings = []        # (level, text)
        self.jsonld_raw = []
        self.microdata_types = []
        self.anchors = []         # dict(href, text, rel)
        self.images = []          # dict(src, alt or None)
        self.counts = {"ul": 0, "ol": 0, "table": 0, "dl": 0, "details": 0, "time": 0, "article": 0, "blockquote": 0}
        self.time_values = []
        self.text_parts = []
        self.paragraphs = []
        self.has_main = False
        self._in_title = False
        self._title_buf = []
        self._heading = None
        self._in_jsonld = False
        self._jsonld_buf = []
        self._anchor = None
        self._skip = 0
        self._p_buf = None

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v if v is not None else "") for k, v in attrs}
        if tag == "html":
            self.lang = a.get("lang") or a.get("xml:lang") or None
        if "itemtype" in a:
            self.microdata_types.append(a["itemtype"].rstrip("/").rsplit("/", 1)[-1])
        if tag == "svg":
            self._svg_depth = getattr(self, "_svg_depth", 0) + 1
        if tag in SKIP_TEXT:
            self._skip += 1
        if tag == "title" and not getattr(self, "_svg_depth", 0):
            self._in_title = True
            self._title_buf = []
        elif tag == "script":
            if "ld+json" in a.get("type", "").lower():
                self._in_jsonld = True
                self._jsonld_buf = []
        elif tag == "meta":
            key = (a.get("name") or a.get("property") or a.get("itemprop") or "").lower()
            if key:
                self.meta.append((key, a.get("content", "").strip()))
        elif tag == "link":
            self.links.append({"rel": a.get("rel", "").lower().split(), "href": a.get("href", ""),
                               "hreflang": a.get("hreflang"), "type": a.get("type", "")})
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._heading = [int(tag[1]), []]
        elif tag == "a":
            if self._anchor is not None:
                self._close_anchor()
            self._anchor = {"href": a.get("href", ""), "rel": a.get("rel", "").lower(), "text": []}
        elif tag == "img":
            self.images.append({"src": a.get("src") or a.get("data-src") or "", "alt": a.get("alt") if "alt" in a else None,
                                "role": a.get("role", ""), "aria_hidden": a.get("aria-hidden", "")})
        elif tag in self.counts:
            self.counts[tag] += 1
            if tag == "time":
                self.time_values.append(a.get("datetime", ""))
        if tag == "main" or a.get("role") == "main":
            self.has_main = True
        if tag == "p":
            self._p_buf = []
        if tag in BLOCK_TAGS:
            self.text_parts.append("\n")

    def _in_svg_title(self):
        return False

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag in SKIP_TEXT:
            self._skip -= 1

    def handle_endtag(self, tag):
        if tag == "svg" and getattr(self, "_svg_depth", 0):
            self._svg_depth -= 1
        if tag in SKIP_TEXT and self._skip:
            self._skip -= 1
        if tag == "title" and self._in_title:
            self._in_title = False
            self.titles.append(re.sub(r"\s+", " ", "".join(self._title_buf)).strip())
        elif tag == "script" and self._in_jsonld:
            self._in_jsonld = False
            self.jsonld_raw.append("".join(self._jsonld_buf))
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self._heading:
            text = re.sub(r"\s+", " ", "".join(self._heading[1])).strip()
            self.headings.append((self._heading[0], text))
            self._heading = None
        elif tag == "a" and self._anchor is not None:
            self._close_anchor()
        elif tag == "p" and self._p_buf is not None:
            p = re.sub(r"\s+", " ", "".join(self._p_buf)).strip()
            if p:
                self.paragraphs.append(p)
            self._p_buf = None
        if tag in BLOCK_TAGS:
            self.text_parts.append("\n")

    def _close_anchor(self):
        self._anchor["text"] = re.sub(r"\s+", " ", "".join(self._anchor["text"])).strip()
        self.anchors.append(self._anchor)
        self._anchor = None

    def handle_data(self, data):
        if self._in_title:
            self._title_buf.append(data)
        if self._in_jsonld:
            self._jsonld_buf.append(data)
            return
        if self._skip:
            return
        self.text_parts.append(data)
        if self._heading:
            self._heading[1].append(data)
        if self._anchor is not None:
            self._anchor["text"].append(data)
        if self._p_buf is not None:
            self._p_buf.append(data)

    def meta_first(self, key):
        for k, v in self.meta:
            if k == key:
                return v
        return None

    def meta_all(self, prefix):
        return {k: v for k, v in self.meta if k.startswith(prefix)}

    def visible_text(self):
        text = "".join(self.text_parts)
        lines = [re.sub(r"[ \t\r\f\v\u00a0]+", " ", ln).strip() for ln in text.split("\n")]
        return "\n".join(ln for ln in lines if ln)


# --------------------------------------------------------------------------- JSON-LD

def _walk_types(node, types, objs):
    if isinstance(node, list):
        for n in node:
            _walk_types(n, types, objs)
    elif isinstance(node, dict):
        t = node.get("@type")
        if t:
            for tt in (t if isinstance(t, list) else [t]):
                if isinstance(tt, str):
                    types.append(tt.rstrip("/").rsplit("/", 1)[-1].rsplit(":", 1)[-1])
            objs.append(node)
        for k, v in node.items():
            if k != "@type" and isinstance(v, (dict, list)):
                _walk_types(v, types, objs)


def parse_jsonld(blocks):
    types, objs, errors = [], [], []
    for i, raw in enumerate(blocks, 1):
        txt = raw.strip()
        txt = re.sub(r"^\s*(<!--|//\s*<!\[CDATA\[)", "", txt)
        txt = re.sub(r"(-->|//\s*\]\]>)\s*$", "", txt).strip()
        if not txt:
            errors.append({"block": i, "error": "empty JSON-LD block"})
            continue
        try:
            data = json.loads(txt)
        except ValueError as e:
            errors.append({"block": i, "error": str(e)})
            continue
        _walk_types(data, types, objs)
    return types, objs, errors


# --------------------------------------------------------------------------- robots.txt

def parse_robots(text):
    groups, sitemaps = [], []
    current, last_was_agent = None, False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        field, value = [p.strip() for p in line.split(":", 1)]
        f = field.lower()
        if f == "user-agent":
            if current is None or not last_was_agent:
                current = {"agents": [], "rules": []}
                groups.append(current)
            current["agents"].append(value.lower())
            last_was_agent = True
            continue
        last_was_agent = False
        if f == "sitemap":
            sitemaps.append(value)
        elif f in ("allow", "disallow") and current is not None:
            current["rules"].append((f, value))
    return groups, sitemaps


def _rule_regex(pattern):
    anchored = pattern.endswith("$")
    if anchored:
        pattern = pattern[:-1]
    rx = "".join(".*" if ch == "*" else re.escape(ch) for ch in pattern)
    return re.compile("^" + rx + ("$" if anchored else ""))


def robots_decision(groups, bot, path="/"):
    """Return (decision, matched_group, rule) for bot on path. Longest match wins, Allow wins ties."""
    bot_l = bot.lower()
    chosen, matched = None, None
    specific = [g for g in groups if any(a != "*" and (a == bot_l or (len(a) > 2 and a in bot_l)) for a in g["agents"])]
    if specific:
        # Prefer exact token match over substring match.
        exact = [g for g in specific if bot_l in g["agents"]]
        chosen = (exact or specific)
        matched = ", ".join(sorted({a for g in chosen for a in g["agents"] if a != "*"}))
    else:
        chosen = [g for g in groups if "*" in g["agents"]]
        matched = "*" if chosen else None
    if not chosen:
        return "allowed", None, "no matching group (allowed by default)"
    best = None
    for g in chosen:
        for kind, pattern in g["rules"]:
            if pattern == "":
                continue  # empty Disallow means allow all
            if _rule_regex(pattern).match(path):
                key = (len(pattern.replace("*", "").rstrip("$")), 1 if kind == "allow" else 0)
                if best is None or key > best[0]:
                    best = (key, kind, pattern)
    if best is None:
        return "allowed", matched, "no rule matches /"
    _, kind, pattern = best
    return ("allowed" if kind == "allow" else "blocked"), matched, "%s: %s" % (kind.capitalize(), pattern)


# --------------------------------------------------------------------------- helpers

def _host(url):
    h = (urlparse(url).hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


def _same_site(a, b):
    ha, hb = _host(a), _host(b)
    return bool(ha and hb) and (ha == hb or ha.endswith("." + hb) or hb.endswith("." + ha))


def _norm_for_compare(url):
    p = urlparse(url)
    path = p.path or "/"
    if path != "/" and path.endswith("/"):
        path = path[:-1]
    return (_host(url), path, p.query)


def _looks_like_html(text, content_type=""):
    head = text[:600].lower()
    return "<html" in head or "<!doctype html" in head or "text/html" in (content_type or "").lower()


def _sentences(text):
    parts = re.split(r"(?<=[.!?])\s+", text)
    return [p for p in parts if len(p.split()) >= 3]


def _status_points(status, weight):
    return {"pass": weight, "partial": weight / 2.0, "fail": 0.0, "info": 0.0, "skipped": 0.0}[status]


# --------------------------------------------------------------------------- audit

class Audit:
    def __init__(self):
        self.checks = []
        self.notes = []
        self.unverified = []

    def add(self, cid, category, title, status, weight, evidence, fix="", priority="P2", why=""):
        self.checks.append({
            "id": cid, "category": category, "title": title, "status": status,
            "weight": weight, "points": round(_status_points(status, weight), 2) if status != "skipped" else None,
            "evidence": evidence, "fix": fix, "priority": priority, "why": why,
        })


def analyze_page(html, page_url, headers=None):
    p = PageParser()
    try:
        p.feed(html)
        p.close()
    except Exception:
        pass
    return p


def run_audit(url=None, file=None, robots_file=None, timeout=15.0, offline_origin=None):
    audit = Audit()
    started = _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    live = file is None

    # ---- page
    if live:
        url = normalize_url(url)
        page = fetch(url, timeout=timeout)
        if page["error"] and url.startswith("https://"):
            alt = "http://" + url[len("https://"):]
            alt_page = fetch(alt, timeout=timeout)
            if not alt_page["error"] and alt_page["status"]:
                alt_page["note"] = "The HTTPS request failed (%s); audited the HTTP URL instead." % page["error"]
                page = alt_page
        if page["error"] or page["status"] is None:
            return {"error": page["error"] or "No response", "url": url, "audited_at": started}
        if page.get("note"):
            audit.notes.append(page["note"])
        html = page["text"]
        final_url = page["final_url"]
        headers = page["headers"]
    else:
        with open(file, "rb") as f:
            html = f.read().decode("utf-8", errors="replace")
        final_url = normalize_url(url or offline_origin or "https://example.invalid/")
        url = final_url
        headers = {}
        page = {"requested_url": url, "final_url": final_url, "status": None, "redirects": [], "headers": {},
                "bytes": len(html.encode("utf-8")), "elapsed_ms": None, "tls_warning": None}
        audit.notes.append("Offline mode: analyzed saved HTML. HTTP status, redirects, timing and server files were not checked live.")

    ctype = headers.get("Content-Type", "")
    if live and ctype and "html" not in ctype.lower() and "xml" not in ctype.lower():
        audit.notes.append("The response Content-Type is %s, not HTML. Results may be incomplete." % ctype)

    p = analyze_page(html, final_url)
    text = p.visible_text()
    words = re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-]*", text)
    word_count = len(words)
    origin = "%s://%s" % (urlparse(final_url).scheme or "https", urlparse(final_url).netloc)

    # ---- site files
    site = {}
    if live:
        robots = fetch(origin + "/robots.txt", timeout=timeout)
        llms = fetch(origin + "/llms.txt", timeout=timeout)
        llms_full = fetch(origin + "/llms-full.txt", timeout=timeout)
    else:
        robots = {"status": None, "text": "", "headers": {}, "error": None}
        if robots_file:
            with open(robots_file, encoding="utf-8", errors="replace") as f:
                robots = {"status": 200, "text": f.read(), "headers": {"Content-Type": "text/plain"}, "error": None}
        llms = llms_full = {"status": None, "text": "", "headers": {}, "error": "offline"}

    robots_found = bool(robots.get("status") == 200 and robots.get("text", "").strip()
                        and not _looks_like_html(robots.get("text", ""), robots.get("headers", {}).get("Content-Type", "")))
    groups, robots_sitemaps = parse_robots(robots["text"]) if robots_found else ([], [])
    page_path = urlparse(final_url).path or "/"

    bots = []
    for bot, kind, purpose in BOTS:
        if not live and not robots_file:
            decision, grp, rule = "unknown", None, "robots.txt not provided"
        elif robots.get("error"):
            decision, grp, rule = "unknown", None, "robots.txt could not be fetched"
        elif robots.get("status") and robots["status"] >= 500:
            decision, grp, rule = "unknown", None, "robots.txt returned HTTP %s" % robots["status"]
        elif not robots_found:
            decision, grp, rule = "allowed", None, "no robots.txt (everything allowed by default)"
        else:
            decision, grp, rule = robots_decision(groups, bot, "/")
            if decision == "allowed" and page_path != "/":
                d2, _, r2 = robots_decision(groups, bot, page_path)
                if d2 == "blocked":
                    decision, rule = "blocked", r2 + " (blocks this page's path)"
        bots.append({"bot": bot, "kind": kind, "purpose": purpose, "access": decision,
                     "matched_group": grp, "rule": rule})

    # sitemaps
    sitemap_results = []
    sitemap_ok = False
    sitemap_urls = 0
    if live:
        candidates = list(dict.fromkeys(robots_sitemaps + [origin + "/sitemap.xml", origin + "/sitemap_index.xml"]))
        for sm in candidates[:4]:
            r = fetch(urljoin(origin + "/", sm), timeout=timeout)
            body = r.get("text", "")
            is_xml = r.get("status") == 200 and ("<urlset" in body or "<sitemapindex" in body)
            locs = len(re.findall(r"<loc>", body, re.I)) if is_xml else 0
            sitemap_results.append({"url": sm, "status": r.get("status"), "valid_xml_sitemap": is_xml,
                                    "loc_count": locs, "is_index": "<sitemapindex" in body if is_xml else False,
                                    "declared_in_robots": sm in robots_sitemaps, "error": r.get("error")})
            if is_xml:
                sitemap_ok = True
                sitemap_urls = max(sitemap_urls, locs)
                if sm in robots_sitemaps or not robots_sitemaps:
                    pass

    def _txt_status(r):
        if not live:
            return "skipped"
        if r.get("error"):
            return "error"
        if r.get("status") == 200 and r.get("text", "").strip() and not _looks_like_html(r.get("text", ""), r.get("headers", {}).get("Content-Type", "")):
            return "present"
        return "missing"

    llms_state, llms_full_state = _txt_status(llms), _txt_status(llms_full)

    # ---- structured data
    ld_types, ld_objs, ld_errors = parse_jsonld(p.jsonld_raw)
    all_types = sorted(set(ld_types) | set(t for t in p.microdata_types if t))
    type_set = set(all_types)

    # =====================================================================
    # TECHNICAL SEO
    # =====================================================================
    T = "technical"
    status = page["status"]
    if not live:
        audit.add("http_status", T, "HTTP status", "skipped", 8, "Offline mode")
    elif status == 200:
        audit.add("http_status", T, "HTTP status", "pass", 8, "Final response is HTTP 200.")
    elif status and 200 < status < 300:
        audit.add("http_status", T, "HTTP status", "partial", 8, "Final response is HTTP %s." % status)
    else:
        audit.add("http_status", T, "HTTP status", "fail", 8, "Final response is HTTP %s." % status,
                  "Make the page return HTTP 200. Fix server errors or point the URL at the live page.", "P0",
                  "Pages that do not return 200 are not indexed or cited.")

    final_https = urlparse(final_url).scheme == "https"
    if page.get("tls_warning"):
        audit.add("https", T, "HTTPS", "fail", 6, page["tls_warning"],
                  "Install a valid, unexpired certificate that covers this hostname (most hosts do this automatically).", "P0",
                  "Browsers warn visitors and some crawlers refuse pages with invalid certificates.")
    elif final_https:
        req_http = urlparse(page["requested_url"]).scheme == "http"
        audit.add("https", T, "HTTPS", "pass", 6, "Served over HTTPS." + (" HTTP request redirected to HTTPS." if req_http else ""))
    else:
        audit.add("https", T, "HTTPS", "fail", 6, "Final URL is HTTP: %s" % final_url,
                  "Serve the site over HTTPS and 301-redirect all HTTP URLs to HTTPS.", "P0",
                  "HTTPS is a trust signal and a baseline expectation for search and AI crawlers.")

    redirs = page["redirects"]
    hops = len(redirs)
    chain_txt = " -> ".join(["%s (%s)" % (h["url"], h["status"]) for h in redirs] + [final_url]) if redirs else "No redirects."
    if not live:
        audit.add("redirects", T, "Redirect chain", "skipped", 4, "Offline mode")
    elif hops == 0:
        audit.add("redirects", T, "Redirect chain", "pass", 4, chain_txt)
    elif hops <= 2 and all(h["status"] in (301, 308) for h in redirs):
        audit.add("redirects", T, "Redirect chain", "pass" if hops == 1 else "partial", 4, "%d hop(s): %s" % (hops, chain_txt),
                  "Link directly to the final URL to avoid chains." if hops > 1 else "", "P2")
    elif hops <= 2:
        audit.add("redirects", T, "Redirect chain", "partial", 4, "%d hop(s): %s" % (hops, chain_txt),
                  "Use permanent 301/308 redirects for moved pages, and link directly to the final URL.", "P1")
    else:
        audit.add("redirects", T, "Redirect chain", "fail", 4, "%d hops: %s" % (hops, chain_txt),
                  "Collapse the redirect chain so the requested URL reaches the final page in one hop.", "P1")

    canon_links = [l["href"] for l in p.links if "canonical" in l["rel"]]
    canonical = urljoin(final_url, canon_links[0]) if canon_links else None
    if not canonical:
        audit.add("canonical", T, "Canonical URL", "fail", 7, "No <link rel=\"canonical\"> found.",
                  "Add a self-referencing canonical: <link rel=\"canonical\" href=\"%s\">" % final_url, "P1",
                  "Canonicals tell engines which URL is the authoritative version and consolidate duplicates.")
    elif len(canon_links) > 1:
        audit.add("canonical", T, "Canonical URL", "partial", 7, "Multiple canonical tags: %s" % ", ".join(canon_links),
                  "Keep exactly one canonical tag per page.", "P1")
    elif _norm_for_compare(canonical) == _norm_for_compare(final_url):
        audit.add("canonical", T, "Canonical URL", "pass", 7, "Self-referencing canonical: %s" % canonical)
    elif _host(canonical) != _host(final_url):
        audit.add("canonical", T, "Canonical URL", "fail", 7, "Canonical points to another domain: %s" % canonical,
                  "Confirm this is intended (syndicated content). Otherwise point the canonical at this page's own URL.", "P1")
    else:
        audit.add("canonical", T, "Canonical URL", "partial", 7,
                  "Canonical (%s) differs from the final URL (%s)." % (canonical, final_url),
                  "Check whether this page should canonicalize to %s. If this is the main version, make the canonical self-referencing." % canonical, "P2")

    title = p.titles[0] if p.titles else ""
    tlen = len(title)
    if not title:
        audit.add("title", T, "Title tag", "fail", 10, "No <title> found.",
                  "Add a unique <title> of 30 to 60 characters that leads with the page topic and ends with the brand.", "P0",
                  "The title is the strongest on-page relevance signal and the headline in search results.")
    elif 30 <= tlen <= 60:
        st = "partial" if len(p.titles) > 1 else "pass"
        audit.add("title", T, "Title tag", st, 10, "\"%s\" (%d characters)%s" % (title, tlen, "; %d title tags found" % len(p.titles) if len(p.titles) > 1 else ""),
                  "Keep exactly one <title> tag." if st == "partial" else "", "P2")
    elif 15 <= tlen <= 70:
        audit.add("title", T, "Title tag", "partial", 10, "\"%s\" (%d characters; aim for 30 to 60)." % (title, tlen),
                  "Adjust the title to 30 to 60 characters, leading with the page topic.", "P2")
    else:
        audit.add("title", T, "Title tag", "partial" if tlen > 70 else "fail", 10,
                  "\"%s\" (%d characters; aim for 30 to 60)." % (title, tlen),
                  "Rewrite the title to 30 to 60 characters that describe the page topic.", "P1" if tlen < 15 else "P2")

    desc = p.meta_first("description")
    dlen = len(desc or "")
    if desc is None or not desc:
        audit.add("meta_description", T, "Meta description", "fail", 8, "No meta description found.",
                  "Add a meta description of 120 to 160 characters: what the page offers, who it is for, one concrete detail.", "P1",
                  "Search engines often use it as the result snippet, and AI tools read it as a page summary.")
    elif 120 <= dlen <= 160:
        audit.add("meta_description", T, "Meta description", "pass", 8, "%d characters: \"%s\"" % (dlen, desc))
    elif 70 <= dlen <= 200:
        audit.add("meta_description", T, "Meta description", "partial", 8, "%d characters (aim for 120 to 160): \"%s\"" % (dlen, desc),
                  "Adjust the meta description to 120 to 160 characters.", "P2")
    else:
        audit.add("meta_description", T, "Meta description", "partial", 8, "%d characters (aim for 120 to 160): \"%s\"" % (dlen, desc),
                  "Rewrite the meta description to 120 to 160 specific characters.", "P2")

    robots_meta = p.meta_first("robots") or ""
    googlebot_meta = p.meta_first("googlebot") or ""
    x_robots = headers.get("X-Robots-Tag", "")
    robots_all = " ".join([robots_meta, googlebot_meta, x_robots]).lower()
    if "noindex" in robots_all or re.search(r"\bnone\b", re.sub(r"max-image-preview\s*:\s*none", "", robots_all)):
        audit.add("meta_robots", T, "Indexability (meta robots / X-Robots-Tag)", "fail", 8,
                  "noindex found: meta robots=\"%s\"%s" % (robots_meta, ", X-Robots-Tag: %s" % x_robots if x_robots else ""),
                  "Remove the noindex directive if this page should appear in search and AI answers.", "P0",
                  "noindex keeps the page out of search results and out of most AI answer sources.")
    else:
        extra = []
        if "nosnippet" in robots_all or re.search(r"max-snippet:\s*0", robots_all):
            extra.append("nosnippet/max-snippet:0 limits what engines can quote")
        if "noarchive" in robots_all:
            extra.append("noarchive")
        ev = "robots: \"%s\"" % robots_meta if robots_meta else "No robots meta tag (indexable by default)."
        if x_robots:
            ev += " X-Robots-Tag: %s" % x_robots
        if extra:
            audit.add("meta_robots", T, "Indexability (meta robots / X-Robots-Tag)", "partial", 8, ev + "; " + "; ".join(extra),
                      "Remove nosnippet or max-snippet:0 if you want this page quoted in search snippets and AI answers.", "P1")
        else:
            audit.add("meta_robots", T, "Indexability (meta robots / X-Robots-Tag)", "pass", 8, ev)

    viewport = p.meta_first("viewport")
    audit.add("viewport", T, "Mobile viewport", "pass" if viewport else "fail", 4,
              "viewport: \"%s\"" % viewport if viewport else "No viewport meta tag.",
              "" if viewport else "Add <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">.", "P1")

    audit.add("lang", T, "HTML lang attribute", "pass" if p.lang else "fail", 3,
              "lang=\"%s\"" % p.lang if p.lang else "<html> has no lang attribute.",
              "" if p.lang else "Add lang to the <html> element, for example <html lang=\"en\">.", "P2")

    og = p.meta_all("og:")
    og_missing = [k for k in ("og:title", "og:description", "og:image") if not og.get(k)]
    if not og_missing:
        audit.add("open_graph", T, "Open Graph tags", "pass", 5, "og:title, og:description and og:image present.")
    elif len(og_missing) < 3:
        audit.add("open_graph", T, "Open Graph tags", "partial", 5, "Missing: %s" % ", ".join(og_missing),
                  "Add the missing Open Graph tags (%s)." % ", ".join(og_missing), "P2")
    else:
        audit.add("open_graph", T, "Open Graph tags", "fail", 5, "No Open Graph tags found.",
                  "Add og:title, og:description, og:image (1200x630), og:url and og:type.", "P2",
                  "Controls link previews when the page is shared in chat, social and messaging apps.")

    tw = p.meta_all("twitter:")
    if tw.get("twitter:card"):
        audit.add("twitter_card", T, "Twitter/X Card tags", "pass", 3, "twitter:card = %s" % tw["twitter:card"])
    elif og.get("og:title") and og.get("og:image"):
        audit.add("twitter_card", T, "Twitter/X Card tags", "partial", 3, "No twitter:card; X falls back to Open Graph tags.",
                  "Add <meta name=\"twitter:card\" content=\"summary_large_image\">.", "P2")
    else:
        audit.add("twitter_card", T, "Twitter/X Card tags", "fail", 3, "No Twitter Card or Open Graph fallback.",
                  "Add twitter:card, twitter:title, twitter:description and twitter:image.", "P2")

    h1s = [t for lvl, t in p.headings if lvl == 1]
    if len(h1s) == 1:
        audit.add("h1", T, "Single H1", "pass" if h1s[0] else "partial", 6,
                  "One H1: \"%s\"" % h1s[0] if h1s[0] else "One H1, but it is empty.",
                  "" if h1s[0] else "Give the H1 descriptive text.", "P2")
    elif len(h1s) == 0:
        audit.add("h1", T, "Single H1", "fail", 6, "No H1 found.",
                  "Add one H1 that names the page topic in plain words.", "P1",
                  "The H1 tells readers and machines what the page is about.")
    else:
        audit.add("h1", T, "Single H1", "partial", 6, "%d H1s: %s" % (len(h1s), "; ".join("\"%s\"" % h[:60] for h in h1s[:4])),
                  "Keep one H1 and turn the others into H2s.", "P2")

    skips = []
    prev = None
    for lvl, t in p.headings:
        if prev is not None and lvl > prev + 1:
            skips.append("H%d -> H%d at \"%s\"" % (prev, lvl, t[:50]))
        prev = lvl
    if not p.headings:
        audit.add("heading_order", T, "Heading hierarchy", "fail", 4, "No headings found.", "Add a clear H1 and H2 outline.", "P1")
    elif not skips:
        audit.add("heading_order", T, "Heading hierarchy", "pass", 4, "%d headings, no skipped levels." % len(p.headings))
    else:
        audit.add("heading_order", T, "Heading hierarchy", "partial" if len(skips) <= 2 else "fail", 4,
                  "%d skipped level(s): %s" % (len(skips), "; ".join(skips[:3])),
                  "Do not skip heading levels (for example H2 straight to H4).", "P2")

    imgs = [i for i in p.images if i["role"] != "presentation"]
    missing_alt = [i["src"] for i in imgs if i["alt"] is None]
    empty_alt = [i["src"] for i in imgs if i["alt"] is not None and not i["alt"].strip()]
    if not imgs:
        audit.add("image_alt", T, "Image alt text", "pass", 4, "No <img> elements found.")
    else:
        covered = 1 - len(missing_alt) / float(len(imgs))
        ev = "%d images; %d missing alt attribute; %d with empty alt (decorative or unlabelled)." % (len(imgs), len(missing_alt), len(empty_alt))
        if not missing_alt:
            audit.add("image_alt", T, "Image alt text", "pass", 4, ev)
        elif covered >= 0.8:
            audit.add("image_alt", T, "Image alt text", "partial", 4, ev + " Examples: " + ", ".join(missing_alt[:3]),
                      "Add alt text that describes each meaningful image; use alt=\"\" for decorative images.", "P2")
        else:
            audit.add("image_alt", T, "Image alt text", "fail", 4, ev + " Examples: " + ", ".join(missing_alt[:3]),
                      "Add alt attributes to images.", "P2")

    internal, external, nofollow = [], [], 0
    for a in p.anchors:
        href = a["href"].strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        absolute = urljoin(final_url, href)
        if not absolute.startswith(("http://", "https://")):
            continue
        if "nofollow" in a["rel"]:
            nofollow += 1
        (internal if _same_site(absolute, final_url) else external).append(absolute)
    internal_u, external_u = sorted(set(internal)), sorted(set(external))
    if len(internal_u) >= 5:
        audit.add("internal_links", T, "Internal links", "pass", 4, "%d internal links (%d unique)." % (len(internal), len(internal_u)))
    elif internal_u:
        audit.add("internal_links", T, "Internal links", "partial", 4, "%d unique internal links." % len(internal_u),
                  "Link to key service, about and FAQ pages from this page with descriptive anchor text.", "P2")
    else:
        audit.add("internal_links", T, "Internal links", "fail", 4, "No internal links found.",
                  "Add navigation and contextual links to other pages on the site.", "P1")

    if not live:
        audit.add("robots_txt", T, "robots.txt reachable", "skipped", 4, "Offline mode" if not robots_file else "robots.txt read from file")
        if robots_file:
            audit.checks.pop()
            audit.add("robots_txt", T, "robots.txt reachable", "pass", 4, "robots.txt read from file.")
    elif robots.get("error"):
        audit.add("robots_txt", T, "robots.txt reachable", "partial", 4, "robots.txt fetch error: %s" % robots["error"], "", "P2")
    elif robots_found:
        audit.add("robots_txt", T, "robots.txt reachable", "pass", 4, "robots.txt found (HTTP 200).")
    elif robots.get("status") and robots["status"] >= 500:
        audit.add("robots_txt", T, "robots.txt reachable", "fail", 4, "robots.txt returned HTTP %s." % robots["status"],
                  "Make /robots.txt return 200 or 404. Search engines pause crawling when robots.txt returns 5xx.", "P1")
    else:
        audit.add("robots_txt", T, "robots.txt reachable", "partial", 4,
                  "No robots.txt (HTTP %s). Crawling is allowed by default, but there is nowhere to declare a sitemap." % robots.get("status"),
                  "Add a /robots.txt that allows search crawlers and declares the sitemap.", "P2")

    if not live:
        audit.add("sitemap", T, "XML sitemap", "skipped", 5, "Offline mode")
    elif sitemap_ok:
        declared = any(s["declared_in_robots"] and s["valid_xml_sitemap"] for s in sitemap_results)
        found = next(s for s in sitemap_results if s["valid_xml_sitemap"])
        ev = "%s is a valid %s with %d <loc> entries." % (found["url"], "sitemap index" if found["is_index"] else "sitemap", found["loc_count"])
        if declared:
            audit.add("sitemap", T, "XML sitemap", "pass", 5, ev + " Declared in robots.txt.")
        else:
            audit.add("sitemap", T, "XML sitemap", "partial", 5, ev + " Not declared in robots.txt.",
                      "Add \"Sitemap: %s\" to robots.txt." % found["url"], "P2")
    elif any(s["declared_in_robots"] for s in sitemap_results):
        tried = ", ".join("%s (HTTP %s%s)" % (s["url"], s["status"], ", " + s["error"] if s["error"] else "") for s in sitemap_results)
        audit.add("sitemap", T, "XML sitemap", "partial", 5, "robots.txt declares a sitemap, but no valid XML sitemap could be read from this machine. Tried: %s" % tried,
                  "Open the declared sitemap in a browser to confirm it returns valid XML. It may block automated requests.", "P2")
    else:
        tried = ", ".join("%s (HTTP %s)" % (s["url"], s["status"]) for s in sitemap_results)
        audit.add("sitemap", T, "XML sitemap", "fail", 5, "No valid XML sitemap found. Tried: %s" % tried,
                  "Publish /sitemap.xml listing canonical URLs and reference it from robots.txt.", "P1",
                  "Sitemaps help engines discover every page, especially on newer or larger sites.")

    if not live or page["elapsed_ms"] is None:
        audit.add("response_time", T, "Server response time", "skipped", 3, "Offline mode")
    else:
        ms = page["elapsed_ms"]
        if ms <= 1500:
            audit.add("response_time", T, "Server response time", "pass", 3, "Full page fetched in %d ms (single request, includes download)." % ms)
        elif ms <= 3500:
            audit.add("response_time", T, "Server response time", "partial", 3, "Full page fetched in %d ms." % ms,
                      "Check server caching and Core Web Vitals in PageSpeed Insights.", "P2")
        else:
            audit.add("response_time", T, "Server response time", "fail", 3, "Full page fetched in %d ms." % ms,
                      "Investigate slow server responses; check Core Web Vitals in PageSpeed Insights.", "P1")

    kb = page["bytes"] / 1024.0
    if kb <= 500:
        audit.add("page_size", T, "HTML size", "pass", 2, "%.0f KB of HTML." % kb)
    elif kb <= 1500:
        audit.add("page_size", T, "HTML size", "partial", 2, "%.0f KB of HTML." % kb, "Trim inline scripts, styles or data embedded in the HTML.", "P2")
    else:
        audit.add("page_size", T, "HTML size", "fail", 2, "%.0f KB of HTML." % kb, "Reduce HTML payload.", "P2")

    # =====================================================================
    # AEO
    # =====================================================================
    A = "aeo"
    top_text = " ".join(text.split()[:500])
    first_paragraphs = p.paragraphs[:3]
    definition = None
    early_chunks = first_paragraphs + _sentences(" ".join(text.split()[:150]))
    for s in early_chunks:
        n = len(s.split())
        if not 5 <= n <= 45:
            continue
        # "X is a ..." style, or a noun-phrase opener like "A New Jersey studio for ..."
        if title and (s.strip() == title.strip() or s.strip().startswith(title.strip() + " ")):
            continue
        if NOTICE_RE.search(s):
            continue  # banners, cookie notices and fallback messages are not the page's answer
        if STRONG_DEFINITION_RE.search(s) or NOUN_PHRASE_RE.search(s):
            definition = s
            break
    if definition:
        audit.add("direct_answer", A, "Direct answer or definition near the top", "pass", 14,
                  "Found early statement: \"%s\"" % definition[:180], why="Answer engines pull from clear statements near the top of a page.")
    else:
        audit.add("direct_answer", A, "Direct answer or definition near the top", "fail", 14,
                  "No short definitional sentence found in the opening paragraphs.",
                  "Open with one or two plain sentences that say what the business or page is, who it is for and where, for example \"[Brand] is a [category] in [place] that [does what] for [audience].\"", "P1",
                  "Answer engines pull from clear statements near the top of a page.")

    q_headings = [t for lvl, t in p.headings if lvl in (2, 3, 4) and QUESTION_RE.search(t.strip())]
    faq_schema = bool(type_set & ANSWER_TYPES)
    if len(q_headings) >= 3:
        audit.add("question_headings", A, "Question-style headings", "pass", 12,
                  "%d question headings, e.g. %s" % (len(q_headings), "; ".join("\"%s\"" % q[:60] for q in q_headings[:3])))
    elif q_headings or faq_schema:
        audit.add("question_headings", A, "Question-style headings", "partial", 12,
                  "%d question headings%s." % (len(q_headings), "; FAQPage/QAPage/HowTo schema present" if faq_schema else ""),
                  "Phrase more H2/H3 headings as the questions customers ask (What, How, How much, Why).", "P2")
    else:
        audit.add("question_headings", A, "Question-style headings", "fail", 12, "No question-style headings found.",
                  "Add sections headed by real customer questions, each followed by a direct 40 to 60 word answer.", "P1",
                  "Question headings map directly to the queries answer engines receive.")

    lists = p.counts["ul"] + p.counts["ol"] + p.counts["dl"]
    tables = p.counts["table"]
    if lists and tables:
        audit.add("lists_tables", A, "Lists and tables", "pass", 10, "%d lists and %d tables." % (lists, tables))
    elif lists or tables:
        audit.add("lists_tables", A, "Lists and tables", "pass" if lists >= 2 else "partial", 10, "%d lists and %d tables." % (lists, tables),
                  "" if lists >= 2 else "Use lists for steps and options, and tables for pricing or comparisons.", "P2")
    else:
        audit.add("lists_tables", A, "Lists and tables", "fail", 10, "No lists or tables found.",
                  "Add bullet lists, numbered steps or a comparison table so key facts can be extracted cleanly.", "P2")

    faq_visible = any(re.search(r"\b(faq|frequently asked|common questions|questions)\b", t, re.I) for _, t in p.headings) or p.counts["details"] > 0
    if faq_schema and (faq_visible or q_headings):
        audit.add("faq", A, "FAQ content and markup", "pass", 10, "FAQ/Q&A schema present and question content visible.")
    elif faq_visible or len(q_headings) >= 2:
        audit.add("faq", A, "FAQ content and markup", "partial", 10, "FAQ-style content visible but no FAQPage/QAPage schema.",
                  "Mark up the visible questions and answers with FAQPage JSON-LD (useful for machine understanding; Google stopped showing FAQ rich results on May 7, 2026).", "P2")
    elif faq_schema:
        audit.add("faq", A, "FAQ content and markup", "partial", 10, "FAQ schema present but no visible FAQ section detected.",
                  "Make sure schema answers match visible text on the page.", "P2")
    else:
        audit.add("faq", A, "FAQ content and markup", "fail", 10, "No FAQ section or FAQ schema detected.",
                  "Add a short FAQ answering the 4 to 8 questions customers ask before buying.", "P2")

    if p.jsonld_raw and not ld_errors:
        audit.add("jsonld_valid", A, "Structured data present and valid", "pass", 10,
                  "%d JSON-LD block(s); types: %s" % (len(p.jsonld_raw), ", ".join(all_types) or "none detected"))
    elif p.jsonld_raw and ld_errors:
        audit.add("jsonld_valid", A, "Structured data present and valid", "partial", 10,
                  "%d JSON-LD block(s), %d with parse errors: %s" % (len(p.jsonld_raw), len(ld_errors), "; ".join("block %d: %s" % (e["block"], e["error"]) for e in ld_errors)),
                  "Fix the JSON syntax errors so engines can read the structured data.", "P1")
    elif p.microdata_types:
        audit.add("jsonld_valid", A, "Structured data present and valid", "partial", 10, "Only microdata found: %s" % ", ".join(sorted(set(p.microdata_types))),
                  "Add JSON-LD, the structured data format Google recommends.", "P2")
    else:
        audit.add("jsonld_valid", A, "Structured data present and valid", "fail", 10, "No JSON-LD structured data found.",
                  "Add JSON-LD for Organization (or LocalBusiness) and WebSite on the homepage, plus page-type schema elsewhere.", "P1",
                  "Structured data states explicitly what the page and business are.")

    useful = type_set & (ANSWER_TYPES | CONTENT_TYPES | {"Service", "Product", "BreadcrumbList", "WebPage", "CollectionPage", "SoftwareApplication", "Event", "Recipe", "Review"})
    if useful:
        audit.add("schema_page_type", A, "Page-type schema", "pass", 8, "Page or answer schema present: %s" % ", ".join(sorted(useful)))
    elif type_set:
        audit.add("schema_page_type", A, "Page-type schema", "partial", 8, "Schema present (%s) but no page-type such as WebPage, Service, Article, Product or FAQPage." % ", ".join(all_types),
                  "Add schema that describes this page's content (WebPage, Service, Product, Article, FAQPage) and BreadcrumbList below the homepage.", "P2")
    else:
        audit.add("schema_page_type", A, "Page-type schema", "fail", 8, "No schema types detected.",
                  "Add page-type JSON-LD appropriate to this page.", "P2")

    ld_dates = []
    for o in ld_objs:
        for k in ("dateModified", "datePublished"):
            if isinstance(o.get(k), str):
                ld_dates.append("%s=%s" % (k, o[k]))
    visible_dates = DATE_TEXT_RE.findall(text)
    time_vals = [t for t in p.time_values if t]
    if ld_dates or time_vals:
        audit.add("freshness", A, "Freshness signals", "pass", 8, "Dates in markup: %s" % ", ".join((ld_dates + ["<time datetime=%s>" % t for t in time_vals])[:4]))
    elif visible_dates:
        audit.add("freshness", A, "Freshness signals", "partial", 8, "Visible date text found, but no datePublished/dateModified in schema or <time> elements.",
                  "Add datePublished and dateModified to Article/WebPage schema and a visible updated date on content that changes.", "P2")
    else:
        is_article = bool(type_set & CONTENT_TYPES) or p.counts["article"] > 0 and "/blog" in final_url
        audit.add("freshness", A, "Freshness signals", "fail" if is_article else "partial", 8, "No published or updated dates detected.",
                  "Show an updated date on content that changes, and include dateModified in schema.", "P2",
                  "Engines weigh recency for answers that change over time.")

    sents = _sentences(text)
    avg_len = (sum(len(s.split()) for s in sents) / float(len(sents))) if sents else 0
    link_words = sum(len(a["text"].split()) for a in p.anchors)
    density = link_words / float(word_count) if word_count else 0
    if word_count < 50:
        audit.add("readability", A, "Snippet-friendly writing", "skipped", 6, "Too little text to assess.")
    elif avg_len < 25 and density < 0.35:
        audit.add("readability", A, "Snippet-friendly writing", "pass", 6, "Average sentence %.1f words; %.0f%% of words are link text." % (avg_len, density * 100))
    elif avg_len < 30:
        audit.add("readability", A, "Snippet-friendly writing", "partial", 6, "Average sentence %.1f words; %.0f%% of words are link text." % (avg_len, density * 100),
                  "Shorten long sentences and reduce inline links in body copy.", "P2")
    else:
        audit.add("readability", A, "Snippet-friendly writing", "fail", 6, "Average sentence %.1f words; %.0f%% of words are link text." % (avg_len, density * 100),
                  "Break long sentences into shorter ones that can stand alone as answers.", "P2")

    h2s = [t for lvl, t in p.headings if lvl == 2]
    if word_count >= 600:
        audit.add("content_depth", A, "Content depth", "pass", 10, "%d visible words." % word_count)
    elif word_count >= 300:
        audit.add("content_depth", A, "Content depth", "partial", 10, "%d visible words." % word_count,
                  "Expand with specifics: what is offered, who it is for, pricing or process, and common questions.", "P2")
    else:
        csr_hint = word_count < 80 and (page["bytes"] > 20000 or bool(re.search(r"<script\b(?![^>]*ld\+json)", html, re.I)))
        audit.add("content_depth", A, "Content depth", "fail", 10,
                  "%d visible words.%s" % (word_count, " The raw HTML has little text, so content may be rendered by JavaScript." if csr_hint else ""),
                  "Make sure core content is in the server-rendered HTML and add enough detail to answer the page's main question." if csr_hint else "Add substantive content that answers the page's main question.", "P1",
                  "Thin pages give answer engines little to quote. Many AI crawlers do not execute JavaScript.")

    if len(h2s) >= 2:
        audit.add("sections", A, "Section structure", "pass", 6, "%d H2 sections." % len(h2s))
    elif h2s:
        audit.add("sections", A, "Section structure", "partial", 6, "1 H2 section.", "Break content into clearly labelled sections.", "P2")
    else:
        audit.add("sections", A, "Section structure", "fail", 6, "No H2 headings.", "Break content into H2 sections.", "P2")

    # =====================================================================
    # GEO
    # =====================================================================
    G = "geo"
    bot_by = {b["bot"]: b for b in bots}
    unknown_bots = any(b["access"] == "unknown" for b in bots)

    def blocked(names):
        return [n for n in names if bot_by[n]["access"] == "blocked"]

    if unknown_bots:
        for cid, title_, w in (("search_bot_access", "Search engine crawler access", 10), ("ai_search_bot_access", "AI search crawler access", 20), ("ai_training_policy", "AI training crawler policy", 5)):
            audit.add(cid, G, title_, "skipped", w, "robots.txt not checked.")
        audit.unverified.append("robots.txt and AI crawler access were not checked (offline mode without --robots).")
    else:
        sb = blocked(["Googlebot", "Bingbot"])
        if not sb:
            audit.add("search_bot_access", G, "Search engine crawler access", "pass", 10, "Googlebot and Bingbot can fetch this page.")
        elif len(sb) == 1:
            audit.add("search_bot_access", G, "Search engine crawler access", "fail", 10, "%s is blocked by robots.txt (%s)." % (sb[0], bot_by[sb[0]]["rule"]),
                      "Allow %s in robots.txt." % sb[0], "P0", "Blocking Google or Bing removes the page from their results and AI answers.")
        else:
            audit.add("search_bot_access", G, "Search engine crawler access", "fail", 10, "Googlebot and Bingbot are blocked by robots.txt.",
                      "Remove the robots.txt rules that block Googlebot and Bingbot.", "P0")

        ai_names = ["OAI-SearchBot", "Claude-SearchBot", "PerplexityBot"]
        aib = blocked(ai_names)
        user_fetchers = blocked(["ChatGPT-User", "Claude-User", "Perplexity-User"])
        if not aib:
            ev = "OAI-SearchBot, Claude-SearchBot and PerplexityBot can fetch this page."
            if user_fetchers:
                ev += " User-triggered fetchers blocked: %s (these may ignore robots.txt, but the rule signals intent)." % ", ".join(user_fetchers)
            audit.add("ai_search_bot_access", G, "AI search crawler access", "partial" if user_fetchers else "pass", 20, ev,
                      "Allow user-triggered AI fetchers if you want assistants to open this page on request." if user_fetchers else "", "P2")
        else:
            audit.add("ai_search_bot_access", G, "AI search crawler access", "fail" if len(aib) >= 2 else "partial", 20,
                      "Blocked by robots.txt: %s." % ", ".join("%s (%s)" % (n, bot_by[n]["rule"]) for n in aib),
                      "If you want to be cited in AI answers, allow AI search crawlers (OAI-SearchBot, Claude-SearchBot, PerplexityBot) in robots.txt.", "P1",
                      "AI search crawlers fetch pages to cite in answers. Blocking them reduces the chance of being cited.")

        tb = blocked(["GPTBot", "ClaudeBot", "Google-Extended", "Applebot-Extended", "CCBot"])
        if not tb:
            audit.add("ai_training_policy", G, "AI training crawler policy", "pass", 5, "Training crawlers (GPTBot, ClaudeBot, Google-Extended, Applebot-Extended, CCBot) are allowed. This is the owner's choice.")
        else:
            audit.add("ai_training_policy", G, "AI training crawler policy", "info", 5,
                      "Training crawlers blocked: %s. This is a business decision, not an SEO error, and is not scored." % ", ".join(tb))

    def _types_of(o):
        t = o.get("@type")
        return [x for x in (t if isinstance(t, list) else [t]) if isinstance(x, str)]
    org_objs = [o for o in ld_objs if any(tt in ORG_TYPES and tt != "Person" for tt in _types_of(o))]
    if not org_objs:
        org_objs = [o for o in ld_objs if "Person" in _types_of(o)]
    org_types_found = sorted(type_set & ORG_TYPES)
    if org_objs:
        audit.add("org_schema", G, "Organization or entity schema", "pass", 12, "Entity schema present: %s" % ", ".join(org_types_found))
    else:
        audit.add("org_schema", G, "Organization or entity schema", "fail", 12, "No Organization, LocalBusiness or Person schema found.",
                  "Add Organization (or the most specific LocalBusiness subtype) JSON-LD with name, url, logo, description and sameAs. Use a stable @id such as %s/#organization." % origin, "P1",
                  "Entity schema helps engines connect the site to one recognizable business.")

    same_as = []
    for o in org_objs:
        sa = o.get("sameAs")
        if isinstance(sa, str):
            same_as.append(sa)
        elif isinstance(sa, list):
            same_as.extend(x for x in sa if isinstance(x, str))
    social_links = sorted({u for u in external_u if any(h in (urlparse(u).hostname or "") for h in SOCIAL_HOSTS)})
    if len(same_as) >= 2:
        audit.add("same_as", G, "sameAs profile links", "pass", 8, "%d sameAs links: %s" % (len(same_as), ", ".join(same_as[:5])))
    elif same_as or len(social_links) >= 2:
        audit.add("same_as", G, "sameAs profile links", "partial", 8,
                  "%d sameAs links in schema; %d social profile links on the page." % (len(same_as), len(social_links)),
                  "List all official profiles (LinkedIn, Instagram, Google Business Profile, YouTube, etc.) in Organization sameAs.", "P2")
    else:
        audit.add("same_as", G, "sameAs profile links", "fail", 8, "No sameAs links and fewer than two social profile links found.",
                  "Add sameAs links to official profiles in Organization schema and link them in the footer.", "P2",
                  "sameAs links help engines confirm which profiles belong to the same entity.")

    org_desc = next((o.get("description") for o in org_objs if isinstance(o.get("description"), str) and o.get("description").strip()), None)
    site_name = og.get("og:site_name")
    if org_desc:
        audit.add("entity_description", G, "Entity description", "pass", 8, "Schema description: \"%s\"" % org_desc[:180])
    elif desc:
        audit.add("entity_description", G, "Entity description", "partial", 8, "No schema description; meta description present%s." % (", og:site_name: %s" % site_name if site_name else ""),
                  "Add a one-sentence description to Organization schema saying what the business is, for whom and where.", "P2")
    else:
        audit.add("entity_description", G, "Entity description", "fail", 8, "No schema description or meta description.",
                  "State plainly what the business is, for whom and where, in the opening copy, meta description and Organization schema.", "P1")

    author_schema = any(o.get("author") for o in ld_objs) or "Person" in type_set
    person_schema = "Person" in type_set
    rel_author = any("author" in l["rel"] for l in p.links)
    byline = bool(AUTHOR_RE.search(text))
    about_link = any(re.search(r"/(about|studio|team|company|our-story)", u) for u in internal_u)
    signals = []
    if author_schema:
        signals.append("author/Person in schema")
    if rel_author:
        signals.append("rel=author link")
    if byline:
        signals.append("byline or founder mention in text")
    if about_link:
        signals.append("link to an about/studio/team page")
    if len(signals) >= 2:
        audit.add("authorship", G, "Authorship and E-E-A-T signals", "pass", 10, "Found: %s." % ", ".join(signals))
    elif signals:
        audit.add("authorship", G, "Authorship and E-E-A-T signals", "partial", 10, "Found: %s." % ", ".join(signals),
                  "Name the people behind the business, link an About page, and add Person schema with credentials and sameAs.", "P2")
    else:
        audit.add("authorship", G, "Authorship and E-E-A-T signals", "fail", 10, "No author, founder, Person schema or about-page link detected.",
                  "Add an About page with the founders and their experience, and reference it from the site.", "P2",
                  "Named, credible people support trust in both search rankings and AI answers.")

    facts = FACT_RE.findall(text)
    fact_examples = sorted({" ".join(text[max(0, m.start() - 30):m.end() + 20].split()) for m in FACT_RE.finditer(text)})[:3]
    if len(facts) >= 4:
        audit.add("citable_facts", G, "Citable facts", "pass", 10, "%d specific facts (numbers, prices, years, counts). Examples: %s" % (len(facts), " | ".join(fact_examples)))
    elif facts:
        audit.add("citable_facts", G, "Citable facts", "partial", 10, "%d specific facts found. Examples: %s" % (len(facts), " | ".join(fact_examples)),
                  "State more specifics in plain sentences: prices or ranges, timelines, years in business, service areas, results.", "P2")
    else:
        audit.add("citable_facts", G, "Citable facts", "fail", 10, "No specific numbers, prices, years or counts found.",
                  "Add concrete facts an AI assistant could quote, such as pricing ranges, timelines, locations served and years in business.", "P1",
                  "Generative engines favor sources with specific, verifiable statements.")

    authority = sorted({u for u in external_u if any(h in (urlparse(u).hostname or "") or (urlparse(u).hostname or "").endswith(h) for h in AUTHORITY_HOSTS)})
    editorial_external = [u for u in external_u if u not in social_links]
    if authority:
        audit.add("citations", G, "Outbound citations", "pass", 6, "%d external links, including authoritative sources: %s" % (len(external_u), ", ".join(authority[:3])))
    elif editorial_external:
        audit.add("citations", G, "Outbound citations", "partial", 6, "%d external links (%d non-social)." % (len(external_u), len(editorial_external)),
                  "Where you make factual claims, cite primary sources.", "P2")
    else:
        audit.add("citations", G, "Outbound citations", "partial", 6, "No outbound citations found (%d external links, all social or none)." % len(external_u),
                  "Cite sources for factual claims where relevant. Not required for every page.", "P2")

    contact = bool(CONTACT_RE.search(text)) or any(a["href"].startswith(("mailto:", "tel:")) for a in p.anchors)
    contact_link = any(re.search(r"/(contact)", u) for u in internal_u) or any(a["href"].startswith("#contact") for a in p.anchors)
    policy_link = any(re.search(r"/(privacy|terms)", u) for u in internal_u)
    trust = [n for n, ok in (("contact details", contact), ("contact link", contact_link), ("privacy/terms link", policy_link)) if ok]
    if len(trust) >= 2:
        audit.add("trust", G, "Trust signals (contact, policies)", "pass", 6, "Found: %s." % ", ".join(trust))
    elif trust:
        audit.add("trust", G, "Trust signals (contact, policies)", "partial", 6, "Found: %s." % ", ".join(trust),
                  "Make contact details and privacy/terms pages easy to find.", "P2")
    else:
        audit.add("trust", G, "Trust signals (contact, policies)", "fail", 6, "No contact details, contact link or policy links found.",
                  "Show contact details and link privacy and terms pages.", "P2")

    org_names = [o["name"].strip() for o in org_objs if isinstance(o.get("name"), str) and o["name"].strip()]
    primary = (site_name or (org_names[0] if org_names else "")).strip()
    name_candidates = set(org_names) | ({site_name.strip()} if site_name else set())
    others = sorted(n for n in name_candidates if primary and n.lower() != primary.lower()
                    and primary.lower() not in n.lower() and n.lower() not in primary.lower())
    in_text = bool(primary and primary.lower() in text.lower())
    in_title = bool(primary and primary.lower() in (title or "").lower())
    if primary and not others and (in_text or in_title):
        audit.add("name_consistency", G, "Consistent brand name", "pass", 5, "Brand name \"%s\" is consistent across schema/meta%s%s." % (primary, " and the title" if in_title else "", " and visible text" if in_text else ""))
    elif primary and others:
        audit.add("name_consistency", G, "Consistent brand name", "partial", 5, "Different organization names in schema/meta: \"%s\" vs %s" % (primary, ", ".join("\"%s\"" % n for n in others)),
                  "Use one consistent business name across title, schema, og:site_name and visible copy.", "P2")
    elif primary:
        audit.add("name_consistency", G, "Consistent brand name", "partial", 5, "Brand name \"%s\" is in metadata but not found in the title or visible text." % primary,
                  "Mention the business name in visible copy, ideally in the opening sentences.", "P2")
    else:
        audit.add("name_consistency", G, "Consistent brand name", "fail", 5, "Could not identify a brand name from schema or og:site_name.",
                  "Set og:site_name and Organization name, and include the brand in the title.", "P2")

    if llms_state == "skipped":
        audit.add("llms_txt", G, "llms.txt", "skipped", 3, "Not checked (offline mode).")
    elif llms_state == "present":
        audit.add("llms_txt", G, "llms.txt", "pass", 3, "/llms.txt found%s." % ("; /llms-full.txt also found" if llms_full_state == "present" else ""))
    else:
        audit.add("llms_txt", G, "llms.txt", "fail", 3, "/llms.txt %s; /llms-full.txt %s." % (llms_state, llms_full_state),
                  "Optional: publish /llms.txt, a Markdown summary of the business linking key pages. It is a proposed convention with no confirmed adoption by major engines, so treat it as a low-cost extra.", "P2")

    # =====================================================================
    # Scores
    # =====================================================================
    weights = {"technical": 0.40, "aeo": 0.30, "geo": 0.30}
    labels = {"technical": "Technical SEO", "aeo": "AEO (Answer Engine Optimization)", "geo": "GEO (Generative Engine Optimization)"}
    categories = {}
    for cat in ("technical", "aeo", "geo"):
        cs = [c for c in audit.checks if c["category"] == cat and c["status"] not in ("skipped", "info")]
        possible = sum(c["weight"] for c in cs)
        earned = sum(c["points"] for c in cs)
        score = int(round(100.0 * earned / possible)) if possible else None
        categories[cat] = {"label": labels[cat], "score": score, "weight": weights[cat],
                           "earned_points": round(earned, 2), "possible_points": possible,
                           "checks_scored": len(cs), "checks_skipped": len([c for c in audit.checks if c["category"] == cat and c["status"] == "skipped"])}
    avail = [c for c in categories.values() if c["score"] is not None]
    wsum = sum(c["weight"] for c in avail)
    overall = int(round(sum(c["score"] * c["weight"] for c in avail) / wsum)) if wsum else None

    def grade(s):
        if s is None:
            return "Unscored"
        return "Proper" if s >= 85 else "Solid" if s >= 70 else "Patchy" if s >= 50 else "Invisible"

    prio_order = {"P0": 0, "P1": 1, "P2": 2}
    findings = []
    for c in audit.checks:
        if c["status"] in ("fail", "partial"):
            lost = round(c["weight"] - c["points"], 2)
            findings.append({"priority": c["priority"], "check": c["id"], "category": labels[c["category"]],
                             "status": c["status"], "issue": c["title"], "evidence": c["evidence"],
                             "fix": c["fix"], "points_lost": lost})
    cat_weight = {labels[k]: v for k, v in weights.items()}
    findings.sort(key=lambda f: (prio_order[f["priority"]], -f["points_lost"]))

    unverified = list(audit.unverified)
    unverified.append("Off-site signals (Google Business Profile, reviews, directories, press, third-party mentions) and live AI answer spot checks are not measured by the script. Review them manually.")
    unverified.append("Core Web Vitals are not measured; response time is a single request from this machine.")
    if word_count < 80 and (page["bytes"] > 20000 or re.search(r"<script\b(?![^>]*ld\+json)", html, re.I)):
        unverified.append("Little visible text in the raw HTML: the page may render content with JavaScript, which this script does not execute.")

    return {
        "tool": {"name": "propersearch audit", "version": VERSION, "by": "Jersey Proper", "url": STUDIO_URL, "repo": REPO_URL},
        "audited_at": started,
        "url": page["requested_url"],
        "final_url": final_url,
        "scores": {"overall": overall, "grade": grade(overall),
                   "formula": "overall = Technical SEO x 0.40 + AEO x 0.30 + GEO x 0.30 (skipped checks are removed and the category rescaled)",
                   "categories": categories},
        "page": {
            "status": status, "redirect_chain": redirs, "https": final_https, "tls_warning": page.get("tls_warning"),
            "response_time_ms": page["elapsed_ms"], "html_bytes": page["bytes"], "content_type": ctype or None,
            "lang": p.lang, "title": title or None, "title_length": tlen,
            "meta_description": desc, "meta_description_length": dlen if desc else 0,
            "meta_robots": robots_meta or None, "x_robots_tag": x_robots or None,
            "canonical": canonical, "viewport": viewport,
            "open_graph": og, "twitter": tw,
            "h1": h1s, "headings": [{"level": l, "text": t} for l, t in p.headings[:100]],
            "images": len(p.images), "images_missing_alt": len(missing_alt),
            "internal_links": len(internal_u), "external_links": len(external_u), "nofollow_links": nofollow,
            "word_count": word_count, "lists": lists, "tables": tables,
            "question_headings": q_headings, "avg_sentence_words": round(avg_len, 1),
        },
        "site_files": {
            "robots_txt": {"status": robots.get("status"), "found": robots_found, "sitemaps_declared": robots_sitemaps,
                           "groups": len(groups), "error": robots.get("error")},
            "ai_crawler_access": bots,
            "sitemaps": sitemap_results,
            "llms_txt": llms_state, "llms_full_txt": llms_full_state,
        },
        "structured_data": {"jsonld_blocks": len(p.jsonld_raw), "types": all_types,
                            "microdata_types": sorted(set(p.microdata_types)), "errors": ld_errors,
                            "same_as": same_as},
        "checks": audit.checks,
        "findings": findings,
        "notes": audit.notes,
        "unverified": unverified,
    }


# --------------------------------------------------------------------------- output

ICONS = {"pass": "PASS", "partial": "PARTIAL", "fail": "FAIL", "info": "INFO", "skipped": "SKIPPED"}


def _bar(score, width=20):
    if score is None:
        return ""
    filled = int(round(width * score / 100.0))
    return "█" * filled + "░" * (width - filled)


def render_markdown(r):
    if "error" in r:
        return "# SEO / GEO / AEO Audit\n\nCould not audit %s: %s\n" % (r.get("url"), r["error"])
    s = r["scores"]
    pg = r["page"]
    out = []
    out.append("# SEO / GEO / AEO Audit: %s" % _host(r["final_url"]))
    out.append("")
    out.append("Audited URL: %s  " % r["url"])
    if r["final_url"] != r["url"]:
        out.append("Final URL: %s  " % r["final_url"])
    out.append("Date: %s  " % r["audited_at"])
    out.append("")
    out.append("## Scorecard")
    out.append("")
    out.append("| Area | Score | Weight | |")
    out.append("|---|---|---|---|")
    out.append("| **Overall** | **%s / 100** (%s) | | %s |" % (s["overall"], s["grade"], _bar(s["overall"])))
    for k in ("technical", "aeo", "geo"):
        c = s["categories"][k]
        out.append("| %s | %s | %d%% | %s |" % (c["label"], "n/a" if c["score"] is None else "%d / 100" % c["score"], int(c["weight"] * 100), _bar(c["score"])))
    out.append("")
    out.append("Grades: 85+ Proper, 70 to 84 Solid, 50 to 69 Patchy, under 50 Invisible.")
    out.append("")
    if r["notes"]:
        out.append("Notes: " + " ".join(r["notes"]))
        out.append("")

    out.append("## Priority findings")
    out.append("")
    if not r["findings"]:
        out.append("No failing or partial checks.")
    else:
        out.append("| Priority | Area | Issue | Evidence | Fix |")
        out.append("|---|---|---|---|---|")
        for f in r["findings"]:
            cells = [f["priority"], f["category"].split(" (")[0], f["issue"] + (" (partial)" if f["status"] == "partial" else ""), f["evidence"], f["fix"]]
            out.append("| " + " | ".join(str(c).replace("|", "\\|").replace("\n", " ") for c in cells) + " |")
    out.append("")

    out.append("## Page snapshot")
    out.append("")
    chain = " -> ".join(["%s (%s)" % (h["url"], h["status"]) for h in pg["redirect_chain"]] + [r["final_url"]]) if pg["redirect_chain"] else "none"
    rows = [
        ("HTTP status", pg["status"]), ("Redirects", chain), ("HTTPS", "yes" if pg["https"] else "no"),
        ("Response time", "%s ms" % pg["response_time_ms"] if pg["response_time_ms"] is not None else "n/a"),
        ("HTML size", "%.0f KB" % (pg["html_bytes"] / 1024.0)),
        ("Title", "%s (%d chars)" % (pg["title"], pg["title_length"]) if pg["title"] else "missing"),
        ("Meta description", "%d chars" % pg["meta_description_length"] if pg["meta_description"] else "missing"),
        ("Canonical", pg["canonical"] or "missing"), ("Lang", pg["lang"] or "missing"),
        ("H1 count", len(pg["h1"])), ("Headings", len(pg["headings"])),
        ("Images / missing alt", "%d / %d" % (pg["images"], pg["images_missing_alt"])),
        ("Internal / external links", "%d / %d" % (pg["internal_links"], pg["external_links"])),
        ("Visible words", pg["word_count"]),
    ]
    out.append("| Item | Value |")
    out.append("|---|---|")
    for k, v in rows:
        out.append("| %s | %s |" % (k, str(v).replace("|", "\\|")))
    out.append("")

    labels = {"technical": "Technical SEO", "aeo": "AEO: answer readiness", "geo": "GEO: generative engine readiness"}
    for cat in ("technical", "aeo", "geo"):
        out.append("## %s" % labels[cat])
        out.append("")
        out.append("| Check | Result | Evidence |")
        out.append("|---|---|---|")
        for c in r["checks"]:
            if c["category"] == cat:
                out.append("| %s | %s | %s |" % (c["title"], ICONS[c["status"]], c["evidence"].replace("|", "\\|")))
        out.append("")
        if cat == "geo":
            sf = r["site_files"]
            out.append("### AI crawler access (robots.txt)")
            out.append("")
            out.append("| Crawler | Type | Access | Matched group | Rule |")
            out.append("|---|---|---|---|---|")
            for b in sf["ai_crawler_access"]:
                out.append("| %s | %s | %s | %s | %s |" % (b["bot"], b["kind"], b["access"], b["matched_group"] or "-", b["rule"].replace("|", "\\|")))
            out.append("")
            if sf["sitemaps"]:
                out.append("Sitemaps checked: " + "; ".join("%s (HTTP %s%s)" % (x["url"], x["status"], ", %d URLs" % x["loc_count"] if x["valid_xml_sitemap"] else "") for x in sf["sitemaps"]))
                out.append("")
            out.append("llms.txt: %s. llms-full.txt: %s." % (sf["llms_txt"], sf["llms_full_txt"]))
            out.append("")

    sd = r["structured_data"]
    out.append("## Structured data")
    out.append("")
    out.append("- JSON-LD blocks: %d" % sd["jsonld_blocks"])
    out.append("- Types detected: %s" % (", ".join(sd["types"]) or "none"))
    if sd["microdata_types"]:
        out.append("- Microdata types: %s" % ", ".join(sd["microdata_types"]))
    out.append("- Parse errors: %s" % ("; ".join("block %d: %s" % (e["block"], e["error"]) for e in sd["errors"]) or "none"))
    out.append("")

    out.append("## Not verified by this script")
    out.append("")
    for u in r["unverified"]:
        out.append("- %s" % u)
    out.append("")
    out.append("---")
    out.append("")
    out.append("Generated with Proper Search, a free skill by [Jersey Proper](%s). Source: %s" % (STUDIO_URL, REPO_URL))
    out.append("")
    return "\n".join(out)


# --------------------------------------------------------------------------- HTML report

PRIORITY_WORDS = {"P0": "Critical", "P1": "Important", "P2": "Polish"}
PRIORITY_INFO = {
    "P0": ("p0", "P0 Critical"),
    "P1": ("p1", "P1 Important"),
    "P2": ("p2", "P2 Polish"),
}
PILLAR_SHORT = {"technical": "Technical SEO", "aeo": "AEO", "geo": "GEO"}
CATEGORY_TO_PILLAR = {"Technical SEO": "technical", "AEO (Answer Engine Optimization)": "aeo",
                      "GEO (Generative Engine Optimization)": "geo"}
GRADE_CLASS = {"Proper": "proper", "Solid": "solid", "Patchy": "patchy", "Invisible": "invisible", "Unscored": "unscored"}
BOT_GROUPS = [
    ("search", "Search engines", "Classic search results and AI Overviews"),
    ("ai-search", "AI search crawlers", "Fetch pages so assistants can cite them"),
    ("ai-user", "AI user fetchers", "Open a page when a person asks an assistant"),
    ("ai-training", "AI training crawlers", "Collect data for model training (owner's choice)"),
]
BACKTICK = chr(96)

FALLBACK_TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>{{PAGE_TITLE}}</title>
<style>body{font-family:Georgia,serif;background:#F5F2E8;color:#0A100D;max-width:900px;margin:40px auto;padding:0 20px}</style>
</head><body><h1>{{DOMAIN}}</h1><p>Proper Score {{SCORE}} / 100 ({{GRADE}})</p>{{PILLAR_ROWS}}{{FINDINGS}}
<p>Generated with Proper Search by <a href="https://jerseyproper.com">Jersey Proper</a>.</p>
<script type="application/json" id="audit-data">{{AUDIT_JSON}}</script></body></html>
"""


def _load_report_template():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "report-template.html")
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except (IOError, OSError):
        return FALLBACK_TEMPLATE


def _e(value):
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def _inline(value):
    """Escape text and turn backtick spans into <code>."""
    text = _e(value)
    pattern = BACKTICK + "([^" + BACKTICK + "]+)" + BACKTICK
    return re.sub(pattern, r"<code>\1</code>", text)


def _report_date(iso):
    try:
        dt = _dt.datetime.strptime(iso.replace("Z", ""), "%Y-%m-%dT%H:%M:%S")
        return dt.strftime("%B ") + str(dt.day) + dt.strftime(", %Y"), dt.strftime("%H:%M UTC")
    except (ValueError, AttributeError):
        return _e(iso), ""


def _report_date_short(iso):
    try:
        dt = _dt.datetime.strptime(iso.replace("Z", ""), "%Y-%m-%dT%H:%M:%S")
        return (dt.strftime("%b ") + str(dt.day) + dt.strftime(", %Y")).upper()
    except (ValueError, AttributeError):
        return _e(iso)


def _check_map(r):
    return dict((c["id"], c) for c in r.get("checks", []))


def _pillar_rows(r):
    cats = r["scores"]["categories"]
    names = {"technical": "Technical SEO", "aeo": "Answer Engine", "geo": "Generative Engine"}
    rows = []
    for key in ("technical", "aeo", "geo"):
        c = cats[key]
        score = c["score"]
        width = 0 if score is None else max(0, min(100, score))
        rows.append(
            '<div class="pillar"><div class="pillar-name">%s <small>&middot; %d%%</small></div>'
            '<div class="num">%s</div><div class="bar %s"><i style="width:%d%%"></i></div></div>'
            % (_e(names[key]), int(round(c["weight"] * 100)), "n/a" if score is None else score, key, width))
    return "\n      ".join(rows)


def _priority_counts(r):
    counts = {"P0": 0, "P1": 0, "P2": 0}
    for f in r["findings"]:
        counts[f["priority"]] = counts.get(f["priority"], 0) + 1
    return counts


def _kpi_items(r):
    checks = r.get("checks", [])
    scored = [c for c in checks if c["status"] != "skipped"]
    passed = len([c for c in scored if c["status"] == "pass"])
    skipped = len(checks) - len(scored)
    counts = _priority_counts(r)
    bots = r["site_files"]["ai_crawler_access"]
    allowed = len([b for b in bots if b["access"] == "allowed"])
    unknown = bool(bots) and all(b["access"] == "unknown" for b in bots)
    sd = r["structured_data"]
    types = sd["types"]
    llms = r["site_files"]["llms_txt"]
    llms_label = {"present": "Present", "missing": "Missing", "skipped": "Not checked"}.get(llms, str(llms).capitalize())

    def item(k, v, s=""):
        return '<div class="m"><div class="k">%s</div><div class="v">%s</div>%s</div>' % (k, v, '<div class="s">%s</div>' % s if s else "")

    findings_v = '<span class="c0">%d</span><span class="sl">/</span><span class="c1">%d</span><span class="sl">/</span><span class="c2">%d</span>' % (counts["P0"], counts["P1"], counts["P2"])
    items = [
        item("Checks passed", '%d<small> / %d</small>' % (passed, len(checks)), "%d skipped" % skipped if skipped else ""),
        item("Findings", findings_v, '<small>P0 / P1 / P2</small>'),
        item("Crawlers allowed", 'n/a' if unknown else '%d<small> / %d</small>' % (allowed, len(bots)), "robots.txt not checked" if unknown else ""),
        item("Schema", '%d<small> type%s</small>' % (len(types), "" if len(types) == 1 else "s")),
        item("llms.txt", '<span style="font-size:20px">%s</span>' % _e(llms_label)),
        item("Words", "{:,}".format(r["page"]["word_count"])),
    ]
    return "\n    ".join(items)


def _plural(n, one, many=None):
    return "%d %s" % (n, one if n == 1 else (many or one + "s"))


def _summary(r):
    s = r["scores"]
    host = _host(r["final_url"])
    cats = s["categories"]
    findings = r["findings"]
    counts = _priority_counts(r)
    checks = r.get("checks", [])
    skipped = len([c for c in checks if c["status"] == "skipped"])
    score = s["overall"]
    if score is None:
        return _e("%s could not be scored." % host)

    pillars = [(k, cats[k]["score"]) for k in ("technical", "aeo", "geo") if cats[k]["score"] is not None]
    names = {"technical": "Technical SEO", "aeo": "Answer Engine", "geo": "Generative Engine"}
    urgent = counts["P0"] + counts["P1"]
    polish = len(findings) - urgent
    n_checks = len(checks)

    def urgent_phrase():
        bits = []
        if counts["P0"]:
            bits.append(_plural(counts["P0"], "critical issue"))
        if counts["P1"]:
            bits.append(_plural(counts["P1"], "important issue"))
        return " and ".join(bits)

    first = "%s scores %d/100 across %s." % (host, score, _plural(n_checks, "check"))
    sentences = [first]

    if not findings:
        if skipped:
            sentences.append("%s passed; %s could not be checked." % (_plural(n_checks - skipped, "check"), _plural(skipped, "check")), )
        else:
            sentences.append("All %d checks passed." % n_checks)
        return _e(" ".join(sentences))

    lowest = min(v for _, v in pillars) if pillars else None
    highest = max(v for _, v in pillars) if pillars else None

    if score >= 90 and lowest is not None and lowest >= 90:
        if lowest >= 95:
            sentences.append("All three pillars are %d or higher." % 95 if lowest > 95 else "All three pillars are at 95 or higher.")
        else:
            sentences.append("All three pillars are %d or higher." % (int(lowest // 5) * 5))
        if urgent:
            sentences.append("Start with the %s." % urgent_phrase())
        elif polish:
            sentences.append("Only %s remain%s." % (_plural(polish, "minor polish item"), "s" if polish == 1 else ""))
        return _e(" ".join(sentences))

    lagging = []
    if pillars:
        weak = [(k, v) for k, v in pillars if v < 85 or highest - v >= 10]
        if len(weak) == len(pillars) and len(pillars) > 1:
            by_score = sorted(weak, key=lambda kv: kv[1])
            # Every pillar is soft: only single out one if it trails the others clearly.
            weak = [by_score[0]] if by_score[1][1] - by_score[0][1] >= 10 else []
            if not weak and lowest < 85:
                sentences.append("All three pillars need work.")
        lagging = [names[k] for k, v in sorted(weak, key=lambda kv: kv[1])]
    if lagging:
        if len(lagging) == 1:
            sentences.append("%s is where it loses the most ground." % lagging[0])
        else:
            sentences.append("%s and %s are where it loses the most ground." % (", ".join(lagging[:-1]), lagging[-1]))
    if urgent:
        sentences.append("Fix the %s first%s." % (urgent_phrase(), "; the other %s can follow" % _plural(polish, "item") if polish else ""))
    elif polish:
        sentences.append("Nothing urgent: %s to tidy up." % _plural(polish, "smaller item"))
    return _e(" ".join(sentences))


def _why_lookup(r):
    out = {}
    for c in r.get("checks", []):
        if c.get("why"):
            out[c["id"]] = c["why"]
    return out


def _findings_html(r):
    findings = r["findings"]
    if not findings:
        return '<div class="empty">No failing or partial checks on this page.</div>'
    why = _why_lookup(r)
    rows = []
    for i, f in enumerate(findings, 1):
        pkey = PRIORITY_INFO.get(f["priority"], ("p2", ""))[0]
        pillar = CATEGORY_TO_PILLAR.get(f["category"], "technical")
        status = "Partial" if f["status"] == "partial" else "Fail"
        body = ['<p class="ev"><span class="k">Evidence</span>%s</p>' % _inline(f["evidence"])]
        if why.get(f["check"]):
            body.append('<p class="why"><span class="k">Why it matters</span>%s</p>' % _inline(why[f["check"]]))
        if f.get("fix"):
            body.append('<p class="fix"><span class="k">Fix</span>%s</p>' % _inline(f["fix"]))
        rows.append(
            '<article class="finding" data-priority="%s" data-pillar="%s">'
            '<div class="f-side"><span class="idx">%02d</span><span class="prio %s">%s &middot; %s</span>'
            '<span class="pil">%s</span><span class="st">%s</span></div>'
            '<div class="f-main"><h3>%s</h3>%s</div></article>'
            % (pkey, pillar, i, pkey, _e(f["priority"]), _e(PRIORITY_WORDS.get(f["priority"], "")),
               _e(PILLAR_SHORT[pillar]), status, _e(f["issue"]), "".join(body)))
    return "\n      ".join(rows)


def _filter_buttons(r):
    counts = _priority_counts(r)
    prios = ['<button class="tab" type="button" data-value="all" aria-pressed="true">All <span class="n">(%d)</span></button>' % len(r["findings"])]
    for p in ("P0", "P1", "P2"):
        key, label = PRIORITY_INFO[p]
        prios.append('<button class="tab" type="button" data-value="%s" aria-pressed="false">%s <span class="n">(%d)</span></button>'
                     % (key, label, counts[p]))
    pillars = ['<button class="tab" type="button" data-value="all" aria-pressed="true">All pillars</button>']
    for key in ("technical", "aeo", "geo"):
        n = len([f for f in r["findings"] if CATEGORY_TO_PILLAR.get(f["category"]) == key])
        pillars.append('<button class="tab" type="button" data-value="%s" aria-pressed="false">%s <span class="n">(%d)</span></button>'
                       % (key, PILLAR_SHORT[key], n))
    return "\n        ".join(prios), "\n        ".join(pillars)


def _crawler_groups(r):
    bots = r["site_files"]["ai_crawler_access"]
    groups = []
    for kind, title, desc in BOT_GROUPS:
        members = [b for b in bots if b["kind"] == kind]
        if not members:
            continue
        allowed = len([b for b in members if b["access"] == "allowed"])
        rows = []
        for b in members:
            access = b["access"] if b["access"] in ("allowed", "blocked", "partial") else "unknown"
            label = {"allowed": "Allowed", "blocked": "Blocked", "partial": "Partial", "unknown": "Not checked"}[access]
            rule = b.get("rule") or ""
            rows.append('<div class="crow"><div class="bot">%s<small>%s</small></div><span class="st-txt %s" title="%s">%s</span></div>'
                        % (_e(b["bot"]), _e(b.get("purpose") or ""), access, _e(rule), label))
        count = "not checked" if all(b["access"] == "unknown" for b in members) else "%d / %d allowed" % (allowed, len(members))
        groups.append('<div class="cgroup%s"><h3>%s <span>%s</span></h3><p class="desc">%s</p><div class="crows">%s</div></div>'
                      % (" training" if kind == "ai-training" else "", _e(title), count, _e(desc), "".join(rows)))
    return "\n      ".join(groups)


def _signal_rows(r):
    pg = r["page"]
    sf = r["site_files"]
    sd = r["structured_data"]
    cm = _check_map(r)

    def st(cid):
        c = cm.get(cid)
        return c["status"] if c else "skipped"

    def ev(cid, limit=150):
        if cid not in cm:
            return "Not checked"
        raw = " ".join(str(cm[cid]["evidence"]).split())
        if cid == "freshness" and "<time" in raw:
            dates = []
            for d in re.findall(r"datetime=([^>,\s]+)", raw) + re.findall(r"<time>([^<]*)</time>", raw):
                d = d[:10]
                if d not in dates:
                    dates.append(d)
            prefix = raw.split("<time", 1)[0].strip()
            if prefix.startswith("Dates in markup:"):
                prefix = "Dates in markup:"
            if dates:
                raw = (prefix + " " if prefix else "") + ", ".join(dates)
            # otherwise keep the original wording, with <time> shown as text
        text = raw
        if len(text) > limit:
            text = text[:limit].rsplit(" ", 1)[0].rstrip(",;:") + " ..."
        return _inline(text)

    def row(label, value, status):
        names = {"pass": "Pass", "partial": "Partial", "fail": "Fail", "info": "Info", "skipped": "Skipped"}
        return ('<div class="sig"><dt>%s</dt><dd>%s</dd><span class="st-txt %s">%s</span></div>'
                % (_e(label), value, status, names.get(status, _e(status))))

    chain = pg["redirect_chain"]
    rows = []
    rows.append(row("HTTPS", "Served over HTTPS" if pg["https"] else "Not served over HTTPS", st("https")))
    rows.append(row("HTTP status", "HTTP %s%s" % (_e(pg["status"]), "" if not chain else ", after %d redirect%s" % (len(chain), "" if len(chain) == 1 else "s")), st("http_status")))
    rows.append(row("Indexability", ev("meta_robots"), st("meta_robots")))
    rows.append(row("Canonical", "<code>%s</code>" % _e(pg["canonical"]) if pg["canonical"] else "No canonical tag found", st("canonical")))
    if pg["title"]:
        rows.append(row("Title tag", "&ldquo;%s&rdquo; (%d characters)" % (_e(pg["title"]), pg["title_length"]), st("title")))
    else:
        rows.append(row("Title tag", "Missing", st("title")))
    rows.append(row("Meta description", "%d characters" % pg["meta_description_length"] if pg["meta_description"] else "Missing", st("meta_description")))
    h1n = len(pg["h1"])
    rows.append(row("H1 headings", "%d H1%s%s" % (h1n, "" if h1n == 1 else "s", ": &ldquo;%s&rdquo;" % _e(pg["h1"][0]) if h1n == 1 else ""), st("h1")))
    rows.append(row("Heading hierarchy", "%d headings, %d question-style" % (len(pg["headings"]), len(pg["question_headings"])), st("heading_order")))
    rb = sf["robots_txt"]
    rows.append(row("robots.txt", "Found (HTTP %s)" % _e(rb["status"]) if rb["found"] else ("Not checked" if rb["status"] is None else "Not found (HTTP %s)" % _e(rb["status"])), st("robots_txt")))
    valid = [x for x in sf["sitemaps"] if x["valid_xml_sitemap"]]
    if valid:
        sm = "<code>%s</code>, %d URLs" % (_e(valid[0]["url"]), valid[0]["loc_count"])
    elif sf["sitemaps"]:
        sm = "No valid XML sitemap found"
    else:
        sm = "Not checked"
    rows.append(row("XML sitemap", sm, st("sitemap")))
    llms = sf["llms_txt"]
    rows.append(row("llms.txt", {"present": "Present", "missing": "Not found", "skipped": "Not checked"}.get(llms, _e(llms)), st("llms_txt")))
    types = sd["types"]
    if types:
        shown = ", ".join(_e(t) for t in types[:8]) + (" +%d more" % (len(types) - 8) if len(types) > 8 else "")
        ld = "%d type%s: %s" % (len(types), "" if len(types) == 1 else "s", shown)
    else:
        ld = "No JSON-LD found"
    if sd["errors"]:
        ld += " (%d parse error%s)" % (len(sd["errors"]), "" if len(sd["errors"]) == 1 else "s")
    rows.append(row("Structured data", ld, st("jsonld_valid")))
    rows.append(row("Mobile viewport", "Present" if pg["viewport"] else "Missing", st("viewport")))
    rows.append(row("Image alt text", "%d image%s, %d missing alt" % (pg["images"], "" if pg["images"] == 1 else "s", pg["images_missing_alt"]), st("image_alt")))
    rows.append(row("Visible words", "{:,}".format(pg["word_count"]), st("content_depth")))
    rows.append(row("Lists and tables", "%d lists, %d tables" % (pg["lists"], pg["tables"]), st("lists_tables")))
    rows.append(row("FAQ content", ev("faq"), st("faq")))
    rows.append(row("Direct answer up top", ev("direct_answer"), st("direct_answer")))
    rows.append(row("Freshness signals", ev("freshness"), st("freshness")))
    rows.append(row("Authorship signals", ev("authorship"), st("authorship")))
    rows.append(row("Outbound citations", ev("citations"), st("citations")))
    if len(rows) % 2 == 1:
        rows.append('<div class="sig" aria-hidden="true"></div>')
    return "\n      ".join(rows)


def _check_groups(r):
    cols = []
    for key in ("technical", "aeo", "geo"):
        rows = []
        for c in r["checks"]:
            if c["category"] == key:
                rows.append('<div class="check-row"><span>%s</span><span class="st-txt %s">%s</span></div>'
                            % (_e(c["title"]), c["status"], _e(c["status"].capitalize())))
        cols.append('<div class="check-col"><h3>%s</h3>%s</div>' % (_e(PILLAR_SHORT[key]), "".join(rows)))
    return "\n        ".join(cols)


def _report_template_body(tpl):
    """Drop the source note at the top of the template.

    That comment documents token names for hand edits, including a generic
    {{TOKEN}} example that is not a real placeholder. It is not part of the
    report, and filling the real tokens inside it would duplicate the body.
    """
    return re.sub(r"\s*<!--.*?-->", "", tpl, count=1, flags=re.DOTALL)


def render_html(r):
    tpl = _report_template_body(_load_report_template())
    if "error" in r:
        msg = "Could not audit %s: %s" % (r.get("url") or "", r["error"])
        return ("<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>Proper Search audit failed</title></head>"
                "<body style=\"font-family:Georgia,serif;background:#F5F2E8;color:#0A100D;padding:40px\"><h1>Audit failed</h1><p>%s</p></body></html>\n"
                % _e(msg))
    s = r["scores"]
    score = s["overall"]
    date, tm = _report_date(r["audited_at"])
    host = _host(r["final_url"])
    url_line = _e(r["final_url"])
    if r["url"] and r["url"] != r["final_url"]:
        url_line = "%s &nbsp;&larr;&nbsp; redirected from %s" % (_e(r["final_url"]), _e(r["url"]))
    notes = list(r.get("notes") or [])
    notes_block = ""
    if notes:
        notes_block = '<div class="notes"><strong>Notes</strong><ul>%s</ul></div>' % "".join("<li>%s</li>" % _inline(n) for n in notes)
    bots = r["site_files"]["ai_crawler_access"]
    allowed = len([b for b in bots if b["access"] == "allowed"])
    prio_filters, pillar_filters = _filter_buttons(r)
    n = len(r["findings"])
    values = {
        "PAGE_TITLE": _e("%s Proper Search Audit | Jersey Proper" % host),
        "DOMAIN": _e(host),
        "URL_LINE": url_line,
        "DATE": date,
        "DATE_SHORT": _report_date_short(r["audited_at"]),
        "TIME": tm,
        "SCORE": "n/a" if score is None else str(score),
        "GRADE": _e(s["grade"]),
        "GRADE_CLASS": GRADE_CLASS.get(s["grade"], "unscored"),
        "SUMMARY": _summary(r),
        "PILLAR_ROWS": _pillar_rows(r),
        "KPI_ITEMS": _kpi_items(r),
        "NOTES_BLOCK": notes_block,
        "FINDINGS": _findings_html(r),
        "FINDING_COUNT_LABEL": "%d finding%s" % (n, "" if n == 1 else "s"),
        "PRIORITY_FILTERS": prio_filters,
        "PILLAR_FILTERS": pillar_filters,
        "CRAWLER_GROUPS": _crawler_groups(r),
        "CRAWLER_COUNT_LABEL": "%d of %d allowed" % (allowed, len(bots)),
        "SIGNAL_ROWS": _signal_rows(r),
        "SIGNAL_COUNT_LABEL": "measured on this page",
        "CHECK_GROUPS": _check_groups(r),
        "CHECK_TOTAL": str(len(r["checks"])),
        "UNVERIFIED_ITEMS": "\n      ".join("<li>%s</li>" % _inline(u) for u in r.get("unverified") or []),
        "AUDIT_JSON": json.dumps(r, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"),
    }
    return re.sub(r"\{\{([A-Z_]+)\}\}", lambda m: values.get(m.group(1), m.group(0)), tpl)


def main(argv=None):
    ap = argparse.ArgumentParser(description="SEO / GEO / AEO audit of a web page (free skill by Jersey Proper, https://jerseyproper.com).",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("url", nargs="?", help="page URL to audit")
    ap.add_argument("--format", choices=["markdown", "json", "html"], default="markdown", help="output format (default: markdown)")
    ap.add_argument("--output", "--out", "-o", dest="output", help="write output to this file instead of stdout")
    ap.add_argument("--timeout", type=float, default=15.0, help="per-request timeout in seconds (default 15)")
    ap.add_argument("--file", help="audit saved HTML instead of fetching (offline mode)")
    ap.add_argument("--url", dest="url_opt", help="page URL for resolving links when using --file")
    ap.add_argument("--robots", help="robots.txt file to use with --file")
    ap.add_argument("--version", action="version", version="propersearch audit " + VERSION)
    a = ap.parse_args(argv)
    url = a.url or a.url_opt
    if not url and not a.file:
        ap.error("give a URL, for example: python3 audit.py https://example.com --format markdown")
    try:
        result = run_audit(url=url, file=a.file, robots_file=a.robots, timeout=a.timeout)
    except OSError as e:
        result = {"error": str(e), "url": url or a.file}
    if "error" in result:
        if a.format == "json":
            text = json.dumps(result, indent=2)
        elif a.format == "html":
            text = render_html(result)
        else:
            text = render_markdown(result)
        sys.stderr.write("Audit failed: %s\n" % result["error"])
        print(text)
        return 2
    if a.format == "json":
        text = json.dumps(result, indent=2, ensure_ascii=False)
    elif a.format == "html":
        text = render_html(result)
    else:
        text = render_markdown(result)
    if a.output:
        with open(a.output, "w", encoding="utf-8") as f:
            f.write(text + ("" if text.endswith("\n") else "\n"))
        sys.stderr.write("Wrote %s\n" % a.output)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
