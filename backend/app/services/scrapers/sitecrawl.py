"""
Polite crawler for UTD's student-facing sites (admissions, bursar, housing, registrar, ...).

    python -m app.services.scrapers.sitecrawl crawl --out DIR [--hosts a,b] [--max-pages 350] [--until ISO]
    python -m app.services.scrapers.sitecrawl report --out DIR

How it behaves:
  - identifies itself (AskTemocBot) and never tries to look like a browser or get around a block
  - obeys each host's robots.txt: Disallow rules and Crawl-delay (UTD asks for 30 seconds)
  - hosts are crawled in parallel, so the delay is per host, one request at a time per host
  - pages come from each host's sitemap; one canonical URL per page; query-string URLs, news, events,
    people and file downloads are skipped
  - a host is dropped after repeated 403/429/5xx answers instead of being pushed harder
  - every fetch is appended to DIR/manifest.jsonl, so a stopped crawl resumes where it was

Duplicate checks, in order: canonical URL and redirect target, <link rel=canonical>, noindex pages,
repeated site boilerplate removed, thin pages dropped, exact content hash, near-duplicate (simhash + Jaccard).
`finalize()` applies the content-level checks and says why each page was dropped.
"""

import argparse
import asyncio
import gzip
import json
import logging
import os
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import parse_qsl, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

from . import dedupe
from .content import text_hash, word_count

logger = logging.getLogger("sitecrawl")

USER_AGENT = "AskTemocBot/1.0 (+https://github.com/aisutd/asktemoc; UT Dallas student AI assistant)"
DEFAULT_DELAY = 10.0        # seconds, for hosts whose robots.txt names no Crawl-delay
MAX_BYTES = 3_000_000
MIN_WORDS = 60
MIN_WORDS_CONTACT = 15      # a short page is still kept when it carries contact details (hours, phone, email)
CIRCUIT_LIMIT = 5           # consecutive 403/429/5xx/timeouts before a host is dropped
REFETCH_AFTER_DAYS = 7

HOSTS = [
    "utdallas.edu", "admissions.utdallas.edu", "enroll.utdallas.edu", "bursar.utdallas.edu", "finaid.utdallas.edu",
    "registrar.utdallas.edu", "housing.utdallas.edu", "academics.utdallas.edu", "graduate.utdallas.edu",
    "honors.utdallas.edu", "isso.utdallas.edu", "career.utdallas.edu", "studentaffairs.utdallas.edu",
    "counseling.utdallas.edu", "police.utdallas.edu", "oit.utdallas.edu", "library.utdallas.edu",
    "conduct.utdallas.edu", "urec.utdallas.edu", "uteach.utdallas.edu", "teach.utdallas.edu",
    "engineering.utdallas.edu", "nsm.utdallas.edu", "bbs.utdallas.edu", "epps.utdallas.edu",
    "jsom.utdallas.edu", "ah.utdallas.edu", "catalog.utdallas.edu",
    # student services found by following links from the sites above (they publish no WordPress sitemap)
    "services.utdallas.edu", "studenthealthcenter.utdallas.edu", "studentwellness.utdallas.edu", "insurance.utdallas.edu",
    "cometcard.utdallas.edu", "transferservices.utdallas.edu", "icp.utdallas.edu", "transition.utdallas.edu",
]
# Hosts without a sitemap: pages are the links on an index page whose path matches the pattern.
INDEX_SEEDS = {
    "catalog.utdallas.edu": [("https://catalog.utdallas.edu/2025/graduate/programs", r"^/2025/graduate/programs/[^#?]+$")],
    # the campus services site is large; only its transit and parking section is wanted
    "services.utdallas.edu": [("https://services.utdallas.edu/transit/", r"^/transit(?:/[^#?]*)?$")],
}
APEX_CAP_FACTOR = 2        # the main site is far larger than the department sites

SKIP_EXT = {
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".zip", ".jpg", ".jpeg", ".png", ".gif", ".svg",
    ".webp", ".mp3", ".mp4", ".mov", ".avi", ".ics", ".xml", ".json", ".css", ".js", ".txt", ".csv",
}
TRACKING_PARAM = re.compile(r"^(utm_|fbclid$|gclid$|mc_|_ga$|ref$)", re.I)
EXCLUDE_PATH = re.compile(
    r"/(news|newsroom|events?|calendar|tag|category|author|feed|wp-json|wp-content|wp-admin|login|logout|search|"
    r"people|staff-directory|directory|profile|profiles|faculty-profile|print|amp|attachment)(/|$)|/20\d\d/\d\d(/|$)",
    re.I,
)
EXCLUDE_SITEMAP_TYPE = re.compile(
    r"posts-(post|statistics|promo|deans-list|alphabet|emails|attachment|news|event|events|staff|people|faculty|"
    r"profile|slide|testimonial|alert)\b|taxonomies|coblocks|users",
    re.I,
)
PRIORITY = re.compile(
    r"admission|apply|tuition|cost|fee|aid|scholar|housing|dining|meal|parking|transport|shuttle|registrar|calendar|"
    r"deadline|advis|career|intern|international|visa|health|insurance|counsel|wellness|disab|access|safety|police|"
    r"library|hours|orient|clubs|organization|student-life|transfer|graduate|degree|honors|requirement|faq|policy|"
    r"handbook|contact|location|move-in|resident",
    re.I,
)


# --- URLs -------------------------------------------------------------------

def in_scope_host(host: str) -> bool:
    return host == "utdallas.edu" or host.endswith(".utdallas.edu")


def canonicalize(url: str) -> Optional[str]:
    """One form per page, or None when the URL should not be crawled."""
    p = urlsplit(url.strip())
    host = (p.hostname or "").lower()
    if p.scheme not in ("http", "https") or not in_scope_host(host):
        return None
    path = re.sub(r"/{2,}", "/", p.path or "/")
    path = re.sub(r"/index\.(html?|php)$", "/", path)
    ext = os.path.splitext(path)[1].lower()
    if ext in SKIP_EXT:
        return None
    if not ext and not path.endswith("/"):
        path += "/"
    if [k for k, _ in parse_qsl(p.query, keep_blank_values=True) if not TRACKING_PARAM.match(k)]:
        return None  # dynamic pages: search, pagination, calendars
    if EXCLUDE_PATH.search(path):
        return None
    return f"https://{host}{path}"


def priority_of(url: str) -> tuple[int, int, str]:
    path = urlsplit(url).path
    return (0 if PRIORITY.search(path) else 1, path.strip("/").count("/"), url)


def slug_of(url: str) -> str:
    p = urlsplit(url)
    s = re.sub(r"[^a-z0-9]+", "-", p.path.lower()).strip("-") or "index"
    if len(s) > 100:
        s = s[:100] + "-" + text_hash(url)[:8]
    return s


# --- per-host politeness ----------------------------------------------------

@dataclass
class Host:
    name: str
    rp: Optional[RobotFileParser] = None
    delay: float = DEFAULT_DELAY
    ok: bool = False                     # robots.txt read and the host may be crawled
    sitemaps: list[str] = field(default_factory=list)
    failures: int = 0                    # consecutive
    stopped: str = ""
    _last: float = 0.0
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    def allowed(self, url: str) -> bool:
        return self.rp is None or self.rp.can_fetch(USER_AGENT, url)

    async def wait(self) -> None:
        async with self._lock:
            gap = self.delay - (time.monotonic() - self._last)
            if gap > 0:
                await asyncio.sleep(gap)
            self._last = time.monotonic()

    def note(self, status: Optional[int]) -> None:
        """Count consecutive refusals so a host that pushes back is left alone."""
        if status is None or status in (403, 429) or status >= 500:
            self.failures += 1
            if self.failures >= CIRCUIT_LIMIT and not self.stopped:
                self.stopped = f"dropped after {self.failures} consecutive refusals (last: {status})"
        else:
            self.failures = 0


def parse_robots(text: str) -> tuple[RobotFileParser, Optional[float], list[str]]:
    """Merge every group that applies to us ('*' or AskTemocBot) into one, because several UTD sites
    publish more than one '*' group and the stdlib parser only reads the first. Returns
    (parser over the merged rules, the longest Crawl-delay among those groups, sitemap URLs)."""
    mine = {"*", "asktemocbot"}
    rules, delay, sitemaps = [], None, []
    agents: list[str] = []
    in_rules = False
    applies = False
    for raw in text.splitlines():
        line = raw.split("#")[0].strip()
        if not line or ":" not in line:
            continue
        key, _, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "sitemap":
            sitemaps.append(value)
        elif key == "user-agent":
            if in_rules:
                agents, in_rules = [], False
            agents.append(value.lower())
            applies = any(a in mine for a in agents)
        elif applies and key in ("disallow", "allow"):
            in_rules = True
            rules.append(f"{key.capitalize()}: {value}")
        elif applies and key == "crawl-delay":
            in_rules = True
            try:
                delay = max(delay or 0.0, float(value))
            except ValueError:
                pass
        else:
            in_rules = True
    # The stdlib parser takes the first matching rule, but the standard (and Google) takes the most specific:
    # without this, 'Allow: /' ahead of 'Disallow: /private/' would let the private path through.
    def specificity(rule: str) -> tuple[int, int]:
        kind, _, path = rule.partition(": ")
        return (-len(path), 0 if kind == "Allow" else 1)

    rules.sort(key=specificity)
    rp = RobotFileParser()
    rp.parse(["User-agent: *"] + rules)
    return rp, delay, sitemaps


async def load_host(client, name: str) -> Host:
    host = Host(name)
    url = f"https://{name}/robots.txt"
    r = None
    for attempt in range(3):
        await host.wait()
        try:
            r = await client.get(url)
        except Exception as e:
            host.stopped = f"robots.txt unreachable ({type(e).__name__})"
            return host
        if r.status_code in (429, 503) and attempt < 2:
            try:
                wait = min(float(r.headers.get("retry-after", "60")), 300.0)
            except ValueError:
                wait = 60.0
            await asyncio.sleep(wait)
            continue
        break
    if r.status_code in (401, 403, 429) or r.status_code >= 500:
        host.stopped = f"robots.txt answered HTTP {r.status_code}"
        return host
    if r.status_code == 200:
        rp, delay, sitemaps = parse_robots(r.text)
        host.rp, host.sitemaps = rp, sitemaps
        host.delay = delay if delay is not None else DEFAULT_DELAY
    host.ok = True
    return host


# --- discovery ----------------------------------------------------------------

def parse_sitemap(xml_text: str) -> tuple[list[str], list[tuple[str, Optional[str]]]]:
    """-> (child sitemap urls, [(page url, lastmod)])"""
    xml_text = re.sub(r"""\sxmlns(:\w+)?=(?:"[^"]*"|'[^']*')""", "", xml_text, count=5)
    root = ET.fromstring(xml_text)
    kids, pages = [], []
    for sm in root.iter("sitemap"):
        loc = sm.findtext("loc")
        if loc:
            kids.append(loc.strip())
    for u in root.iter("url"):
        loc = u.findtext("loc")
        if loc:
            pages.append((loc.strip(), (u.findtext("lastmod") or "").strip() or None))
    return kids, pages


async def discover_from_index(client, host: Host, seeds: Optional[list] = None) -> list[tuple[str, Optional[str]]]:
    found: dict[str, tuple[str, Optional[str]]] = {}
    for index_url, pattern in (seeds if seeds is not None else INDEX_SEEDS[host.name]):
        if host.stopped or not host.allowed(index_url):
            continue
        await host.wait()
        try:
            r = await client.get(index_url)
        except Exception:
            host.note(None)
            continue
        host.note(r.status_code)
        if r.status_code != 200:
            continue
        same_host = lambda h: (h or "").lower().removeprefix("www.") == host.name.lower().removeprefix("www.")  # noqa: E731
        for href in re.findall(r"""href=["']([^"']+)["']""", r.text):
            absolute = urljoin(index_url, href)
            # only this host: its delay and robots.txt are the ones being honoured
            if same_host(urlsplit(absolute).hostname) and re.match(pattern, urlsplit(absolute).path):
                c = canonicalize(absolute)
                if c:
                    found.setdefault(dedupe.dedupe_key(c), (c, None))
    return sorted(found.values(), key=lambda t: priority_of(t[0]))


async def discover(client, host: Host) -> list[tuple[str, Optional[str]]]:
    """Page URLs for a host from its sitemap(s) or index page, deduplicated by canonical URL."""
    if host.name in INDEX_SEEDS:
        return await discover_from_index(client, host)
    pages = await _discover_sitemaps(client, host)
    if pages or host.stopped:
        return pages
    # no usable sitemap: the home page and the pages it links to on the same host
    home = f"https://{host.name}/"
    linked = await discover_from_index(client, host, [(home, r"^/[^#?]*$")])
    seen = {dedupe.dedupe_key(u) for u, _ in linked}
    return linked if dedupe.dedupe_key(home) in seen else [(home, None)] + linked


async def _discover_sitemaps(client, host: Host) -> list[tuple[str, Optional[str]]]:
    queue = list(host.sitemaps) or [f"https://{host.name}/wp-sitemap.xml"]
    seen_maps, found = set(), {}
    while queue and not host.stopped:
        sm = queue.pop(0)
        if sm in seen_maps or EXCLUDE_SITEMAP_TYPE.search(sm):
            continue
        seen_maps.add(sm)
        if not host.allowed(sm):
            continue
        await host.wait()
        try:
            r = await client.get(sm)
        except Exception:
            host.note(None)
            continue
        host.note(r.status_code)
        if r.status_code != 200:
            continue
        try:
            kids, pages = parse_sitemap(r.text)
        except ET.ParseError:
            continue
        queue.extend(kids)
        for loc, lastmod in pages:
            c = canonicalize(loc)
            if c:
                found.setdefault(dedupe.dedupe_key(c), (c, lastmod))
    return sorted(found.values(), key=lambda t: priority_of(t[0]))


# --- fetching and extraction ---------------------------------------------------

@dataclass
class Fetched:
    status: Optional[int]
    final_url: str
    html: Optional[str] = None
    etag: Optional[str] = None
    last_modified: Optional[str] = None
    reason: str = ""


async def fetch(client, host: Host, url: str, prev: Optional[dict] = None) -> Fetched:
    headers = {}
    if prev and prev.get("etag"):
        headers["If-None-Match"] = prev["etag"]
    if prev and prev.get("last_modified"):
        headers["If-Modified-Since"] = prev["last_modified"]
    for attempt in range(3):
        await host.wait()
        try:
            r = await client.get(url, headers=headers)
        except Exception as e:
            host.note(None)
            return Fetched(None, url, reason=f"{type(e).__name__}")
        host.note(r.status_code)
        if r.status_code in (429, 503) and attempt < 2 and not host.stopped:
            try:
                wait = min(float(r.headers.get("retry-after", "60")), 300.0)
            except ValueError:
                wait = 60.0
            await asyncio.sleep(wait)
            continue
        final = str(r.url)
        ctype = r.headers.get("content-type", "")
        if r.status_code != 200:
            return Fetched(r.status_code, final, reason=f"HTTP {r.status_code}")
        if "html" not in ctype.lower():
            return Fetched(200, final, reason=f"not html ({ctype.split(';')[0]})")
        if len(r.content) > MAX_BYTES:
            return Fetched(200, final, reason="too large")
        return Fetched(200, final, r.text, r.headers.get("etag"), r.headers.get("last-modified"))
    return Fetched(None, url, reason="rate limited")


EXTRACTOR_VERSION = "main-v2"
_DROP_TAGS = ["script", "style", "noscript", "nav", "header", "footer", "aside", "form", "iframe", "svg", "button", "select"]


def extract_main(html: str) -> str:
    """Everything inside the page's main region, kept structured: headings as '#', list items as '-', table rows
    joined with ' | ', and the target of mailto:/tel: links written out when it is not already the link text.
    More inclusive than trafilatura, which drops contact grids and cards; repeated menu lines are removed later."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    for t in soup(_DROP_TAGS):
        t.decompose()
    root = (soup.find("main") or soup.find(attrs={"role": "main"}) or soup.find("article")
            or soup.find(id=re.compile(r"^(main|content|primary|page)", re.I)) or soup.body or soup)
    for a in root.find_all("a", href=True):
        href = a["href"].strip()
        target = ""
        if href.lower().startswith("mailto:"):
            target = href[7:].split("?")[0]
        elif href.lower().startswith("tel:"):
            target = href[4:]
        if target and target.lower() not in a.get_text(" ").lower().replace(" ", ""):
            a.append(f" ({target})")
    for level in range(1, 7):
        for h in root.find_all(f"h{level}"):
            h.insert_before("\n" + "#" * level + " ")
            h.append("\n")
    for li in root.find_all("li"):
        li.insert_before("\n- ")
    for tr in root.find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
        tr.replace_with("\n" + " | ".join(c for c in cells if c) + "\n")
    for blk in root.find_all(["p", "div", "section", "br", "dt", "dd", "address", "blockquote"]):
        blk.insert_after("\n")
    text = root.get_text(" ")
    lines = [re.sub(r"[ \t\u00a0]+", " ", ln).strip() for ln in text.splitlines()]
    out, blank = [], 0
    for ln in lines:
        if ln:
            out.append(ln)
            blank = 0
        elif blank == 0 and out:
            out.append("")
            blank = 1
    return "\n".join(out).strip()


def extract(html: str, url: str) -> tuple[str, str, Optional[str], bool]:
    """-> (title, body markdown, canonical link or None, noindex)"""
    import trafilatura

    meta = trafilatura.extract_metadata(html)
    title = (meta.title if meta and meta.title else "") or ""
    body = extract_main(html)
    if word_count(body) < 40:   # no usable main region: fall back to the general extractor
        body = trafilatura.extract(
            html, url=url, output_format="markdown", include_tables=True, include_links=False,
            include_images=False, include_comments=False, favor_recall=True,
        ) or body
    m = re.search(r"""<link[^>]+rel=["']canonical["'][^>]*href=["']([^"']+)["']""", html, re.I) or re.search(
        r"""<link[^>]+href=["']([^"']+)["'][^>]*rel=["']canonical["']""", html, re.I)
    canonical = urljoin(url, m.group(1)) if m else None
    noindex = bool(re.search(r"""<meta[^>]+name=["']robots["'][^>]*content=["'][^"']*noindex""", html, re.I))
    return title.strip(), body.strip(), canonical, noindex


CONTACT_SIGNAL = re.compile(r"@|\d{3}[-.\s)]+\d{3,4}[-.\s]\d{4}|\ba\.m\.|\bp\.m\.|\bMonday|Richardson|\bRoom\b|\bSuite\b", re.I)
LEGAL_LINE = re.compile(
    r"(?i)privacy policy|©|copyright.*|the university of texas at dallas|terms of use|accessibility|site policies|"
    r".*all rights reserved.*|facebook|instagram|twitter|x|threads|linkedin|youtube|tiktok|events|news|home|menu|contact us"
)


def extract_footer(html: str) -> str:
    """The contact block in a page footer (email, phone, address, hours). The body extractor treats the footer as
    boilerplate, but it is the answer to 'what is the Bursar's email / office hours'."""
    from bs4 import BeautifulSoup

    best = ""
    for f in BeautifulSoup(html, "html.parser").find_all("footer"):
        lines = [re.sub(r"\s+", " ", ln).strip() for ln in f.get_text("\n").splitlines()]
        merged: list[str] = []
        for ln in (x for x in lines if x):
            if merged and merged[-1].endswith(":"):
                merged[-1] = f"{merged[-1]} {ln}"          # "Email:" + "bursar@utdallas.edu"
            else:
                merged.append(ln)
        keep = [ln for ln in merged if not LEGAL_LINE.fullmatch(ln)]
        if sum(len(x.split()) for x in keep) > 120:           # a footer full of links: keep only the contact lines
            keep = [ln for ln in keep if CONTACT_SIGNAL.search(ln)]
        text = "\n".join(keep)
        if CONTACT_SIGNAL.search(text) and len(text.split()) > len(best.split()):
            best = text
    return best


async def harvest_footers(client, out: Path, hosts: list[str]) -> dict:
    """One request per host for its home page, read for the footer contact block. Run after the main crawl."""
    footers_file = out / "footers.json"
    found: dict[str, dict] = json.loads(footers_file.read_text(encoding="utf-8")) if footers_file.exists() else {}

    async def one(name: str) -> None:
        host = await load_host(client, name)
        url = f"https://{name}/"
        if not host.ok or not host.allowed(url):
            return
        res = await fetch(client, host, url)
        if res.html:
            text = extract_footer(res.html)
            if text:
                found[name] = {"url": res.final_url, "text": text, "fetched_at": datetime.now(timezone.utc).isoformat()}
        logger.info("%s: footer %s", name, f"{len(found[name]['text'].split())} words" if name in found else "none")

    await asyncio.gather(*[one(n) for n in hosts])   # each host has its own delay, so hosts can run side by side
    out.mkdir(parents=True, exist_ok=True)
    footers_file.write_text(json.dumps(found, indent=2, ensure_ascii=False), encoding="utf-8")
    return found


# --- manifest and pages ----------------------------------------------------------

def load_manifest(out: Path) -> dict[str, dict]:
    """Latest record per page, keyed by the URL that was requested."""
    path = out / "manifest.jsonl"
    latest: dict[str, dict] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                latest[rec["url"]] = rec
    return latest


def append_manifest(out: Path, rec: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "manifest.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


_PERSONAL_EMAIL = re.compile(r"[\w.+-]+@(?:gmail|yahoo|hotmail|outlook|icloud|aol|live|msn|proton(?:mail)?)\.[a-z.]+", re.I)
_PLACEHOLDER_PHONE = re.compile(r"\b555[-. ]555[-. ]5555\b")
_TEMPLATE_LINES = re.compile(r"^(?:bugz|FACG>.*|Updated:\s*\d{4}-\d{2}-\d{2}.*|#{1,6}\s*(?:On This Page|Related Pages))[ \t]*$", re.M)


def clean_text(text: str) -> str:
    """Remove template junk and personal contact details from crawled text: the catalog's stray 'bugz' / 'FACG>' lines
    and Updated stamps, tooltip placeholders, personal (non-UTD) email addresses of individuals, and the fake
    555-555-5555 phone in a sample table. UTD addresses and office phones are kept."""
    text = text.replace("(text with tooltip)", "")
    text = _TEMPLATE_LINES.sub("", text)
    text = _PERSONAL_EMAIL.sub("[personal email omitted]", text)
    text = _PLACEHOLDER_PHONE.sub("", text)
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+\n", "\n", text)).strip()


def too_thin(text: str) -> bool:
    n = word_count(text)
    return n < MIN_WORDS and not (n >= MIN_WORDS_CONTACT and CONTACT_SIGNAL.search(text))


def fresh(rec: Optional[dict], lastmod: Optional[str], retry_thin: bool = False) -> bool:
    """True when a page fetched recently does not need fetching again."""
    if not rec or not rec.get("fetched_at"):
        return False
    if retry_thin and (rec.get("skip") or "").startswith("thin"):
        return False
    fetched = datetime.fromisoformat(rec["fetched_at"])
    if datetime.now(timezone.utc) - fetched > timedelta(days=REFETCH_AFTER_DAYS):
        return False
    if lastmod:
        try:
            changed = datetime.fromisoformat(lastmod.replace("Z", "+00:00"))
            if changed.tzinfo is None:
                changed = changed.replace(tzinfo=timezone.utc)
            if changed > fetched:
                return False
        except ValueError:
            pass
    return True


async def crawl_host(client, name: str, out: Path, *, max_pages: int, until: Optional[datetime], manifest: dict, retry_thin: bool = False) -> dict:
    stats = {"host": name, "fetched": 0, "kept": 0, "skipped": {}, "stopped": "", "discovered": 0}

    def skip(reason: str) -> None:
        stats["skipped"][reason] = stats["skipped"].get(reason, 0) + 1

    host = await load_host(client, name)
    if not host.ok:
        stats["stopped"] = host.stopped
        logger.warning("%s: not crawled: %s", name, host.stopped)
        return stats
    pages = await discover(client, host)
    stats["discovered"] = len(pages)
    logger.info("%s: delay %.0fs, %d pages in sitemap, cap %d", name, host.delay, len(pages), max_pages)
    owner = {dedupe.dedupe_key(r["canonical"]): r["url"] for r in manifest.values() if r.get("file") and r.get("canonical")}

    async def handle(url: str, lastmod: Optional[str]) -> None:
        prev = manifest.get(url)
        if fresh(prev, lastmod, retry_thin) and prev.get("extractor") == EXTRACTOR_VERSION:
            return
        if not host.allowed(url):
            skip("robots.txt")
            return
        res = await fetch(client, host, url, prev)
        stats["fetched"] += 1
        if res.status == 304 and prev:
            kept = {**prev, "fetched_at": datetime.now(timezone.utc).isoformat()}
            manifest[url] = kept
            append_manifest(out, kept)
            return
        rec = {"url": url, "final_url": res.final_url, "status": res.status, "fetched_at": datetime.now(timezone.utc).isoformat(),
               "etag": res.etag, "last_modified": res.last_modified, "lastmod": lastmod, "host": name, "extractor": EXTRACTOR_VERSION}
        if res.html is None:
            rec["skip"] = res.reason
            skip(res.reason.split(" (")[0])
            append_manifest(out, rec)
            return
        final_c = canonicalize(res.final_url)
        if not final_c or not host.allowed(res.final_url):
            rec["skip"] = "redirected out of scope"
            skip("redirected out of scope")
            append_manifest(out, rec)
            return
        title, body, canon_link, noindex = extract(res.html, res.final_url)
        canonical = canonicalize(canon_link) if canon_link else None
        canonical = canonical or final_c
        rec["canonical"] = canonical
        raw_path = out / "raw" / name / f"{slug_of(final_c)}.html.gz"   # kept so the extractor can change without new requests
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(raw_path, "wt", encoding="utf-8") as fh:
            fh.write(res.html)
        rec["raw"] = str(raw_path.relative_to(out))
        if noindex:
            rec["skip"] = "noindex"
        elif owner.get(dedupe.dedupe_key(canonical), url) != url:
            rec["skip"] = "duplicate url"
        elif too_thin(body):
            rec["skip"] = f"thin ({word_count(body)} words)"
        if rec.get("skip"):
            skip(rec["skip"].split(" (")[0])
            append_manifest(out, rec)
            return
        owner[dedupe.dedupe_key(canonical)] = url
        text = f"{title}\n\n{body}" if title else body
        fname = f"{slug_of(canonical)}.md"
        d = out / "pages" / name
        d.mkdir(parents=True, exist_ok=True)
        (d / fname).write_text(text, encoding="utf-8")
        rec.update({"title": title, "words": word_count(text), "file": f"pages/{name}/{fname}"})
        manifest[url] = rec
        append_manifest(out, rec)
        stats["kept"] += 1
        if stats["fetched"] % 25 == 0:
            logger.info("%s: %d fetched, %d kept", name, stats["fetched"], stats["kept"])

    for url, lastmod in pages:
        if host.stopped:
            break
        if stats["fetched"] >= max_pages or (until and datetime.now(timezone.utc) >= until):
            break
        try:
            await handle(url, lastmod)
        except Exception as e:  # one bad page must not stop the host, let alone the other hosts
            logger.warning("%s: error on %s: %s: %s", name, url, type(e).__name__, e)
            skip("error")
    stats["stopped"] = host.stopped
    logger.info("%s: done: %d fetched, %d kept, skipped %s %s", name, stats["fetched"], stats["kept"], stats["skipped"], host.stopped)
    return stats


async def crawl(out: Path, hosts: list[str], *, max_pages: int, until: Optional[datetime], retry_thin: bool = False) -> list[dict]:
    import httpx

    manifest = load_manifest(out)
    limits = httpx.Limits(max_connections=40, max_keepalive_connections=20)
    async with httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=30, limits=limits) as client:
        results = await asyncio.gather(*[
            crawl_host(client, h, out, max_pages=max_pages * (APEX_CAP_FACTOR if h == "utdallas.edu" else 1), until=until, manifest=manifest, retry_thin=retry_thin) for h in hosts
        ], return_exceptions=True)
        results = [r if isinstance(r, dict) else {"host": h, "stopped": f"crashed: {type(r).__name__}: {r}"} for h, r in zip(hosts, results)]
    (out / "crawl_summary.json").write_text(json.dumps(results, indent=2))
    return results


# --- finalize: content-level duplicate checks -----------------------------------------

@dataclass
class Page:
    url: str
    canonical: str
    host: str
    title: str
    text: str
    hash: str
    words: int
    lastmod: Optional[str] = None
    fetched_at: str = ""
    file: str = ""


def finalize(out: Path) -> tuple[list[Page], list[dict]]:
    """Read what was crawled, remove site boilerplate, and drop thin, duplicate and near-duplicate pages.
    Returns (pages to ingest, [{url, reason}] for every page dropped here)."""
    manifest = load_manifest(out)
    recs = [r for r in manifest.values() if r.get("file") and (out / r["file"]).exists()]
    by_host: dict[str, list[dict]] = {}
    for r in recs:
        by_host.setdefault(r["host"], []).append(r)

    dropped: list[dict] = []
    pages: list[Page] = []
    for host, rs in by_host.items():
        texts = {}
        for r in rs:
            if re.search(r"(?i)draft", urlsplit(r["canonical"]).path):
                dropped.append({"url": r["url"], "reason": "draft page"})
                continue
            texts[r["url"]] = clean_text((out / r["file"]).read_text(encoding="utf-8"))
        boiler = dedupe.boilerplate_lines(texts.values())
        for r in (x for x in rs if x["url"] in texts):
            text = dedupe.strip_lines(texts[r["url"]], boiler)
            if too_thin(text):
                dropped.append({"url": r["url"], "reason": f"thin after removing site boilerplate ({word_count(text)} words)"})
                continue
            pages.append(Page(r["url"], r["canonical"], host, r.get("title", ""), text, text_hash(text), word_count(text),
                              r.get("lastmod"), r.get("fetched_at", ""), r["file"]))

    # contact blocks from site footers: onto the home page, or a small page of their own
    footers_file = out / "footers.json"
    if footers_file.exists():
        by_key = {dedupe.dedupe_key(p.canonical): p for p in pages}
        for host, f in json.loads(footers_file.read_text(encoding="utf-8")).items():
            text = (f.get("text") or "").strip()
            if not text:
                continue
            root = f"https://{host}/"
            block = f"## Contact information\n{text}"
            home = by_key.get(dedupe.dedupe_key(root))
            if home:
                home.text = f"{home.text}\n\n{block}"
                home.hash, home.words = text_hash(home.text), word_count(home.text)
            elif word_count(text) >= 8:
                body = f"Contact information for {host}\n\n{block}"
                pages.append(Page(root, root, host, f"Contact information for {host}", body, text_hash(body), word_count(body),
                                  None, f.get("fetched_at", ""), "footers.json"))

    # same canonical page reached from two requested URLs
    keep: dict[str, Page] = {}
    for pg in sorted(pages, key=lambda p: (len(urlsplit(p.canonical).path), p.canonical)):
        k = dedupe.dedupe_key(pg.canonical)
        if k in keep:
            dropped.append({"url": pg.url, "reason": f"same page as {keep[k].canonical}"})
        else:
            keep[k] = pg
    pages = list(keep.values())

    # exact content
    by_hash: dict[str, list[Page]] = {}
    for pg in pages:
        by_hash.setdefault(pg.hash, []).append(pg)
    survivors: list[Page] = []
    for group in by_hash.values():
        group.sort(key=lambda p: (len(urlsplit(p.canonical).path.strip("/")), p.canonical))
        survivors.append(group[0])
        for extra in group[1:]:
            dropped.append({"url": extra.url, "reason": f"identical content to {group[0].canonical}"})

    # near duplicates
    survivors.sort(key=lambda p: (len(urlsplit(p.canonical).path.strip("/")), p.canonical))
    by_url = {p.canonical: p for p in survivors}
    gone: set[str] = set()
    for a, b, jac in dedupe.find_near_duplicates([(p.canonical, p.text) for p in survivors]):
        if a in gone or b in gone:
            continue
        gone.add(b)
        dropped.append({"url": by_url[b].url, "reason": f"near-duplicate of {a} (Jaccard {jac})"})
    final = [p for p in survivors if p.canonical not in gone]
    return final, dropped


def reextract(out: Path) -> dict:
    """Rebuild page text from the saved raw HTML with the current extractor. No network."""
    manifest = load_manifest(out)
    done = {"updated": 0, "skipped": 0, "no_raw": 0}
    for url, rec in list(manifest.items()):
        if rec.get("extractor") == EXTRACTOR_VERSION or not rec.get("canonical"):
            continue
        if not rec.get("raw") or not (out / rec["raw"]).exists():
            done["no_raw"] += 1
            continue
        with gzip.open(out / rec["raw"], "rt", encoding="utf-8") as fh:
            html = fh.read()
        title, body, _canon, noindex = extract(html, rec["final_url"])
        new = {k: v for k, v in rec.items() if k not in ("skip", "file", "title", "words")}
        new.update({"extractor": EXTRACTOR_VERSION, "fetched_at": rec["fetched_at"]})
        if noindex:
            new["skip"] = "noindex"
        elif too_thin(body):
            new["skip"] = f"thin ({word_count(body)} words)"
        if new.get("skip"):
            done["skipped"] += 1
        else:
            text = f"{title}\n\n{body}" if title else body
            fname = f"{slug_of(rec['canonical'])}.md"
            (out / "pages" / rec["host"]).mkdir(parents=True, exist_ok=True)
            (out / "pages" / rec["host"] / fname).write_text(text, encoding="utf-8")
            new.update({"title": title, "words": word_count(text), "file": f"pages/{rec['host']}/{fname}"})
            done["updated"] += 1
        append_manifest(out, new)
    return done


def report(out: Path) -> str:
    pages, dropped = finalize(out)
    manifest = load_manifest(out)
    counts = {}
    for r in manifest.values():
        key = r.get("skip", "kept" if r.get("file") else f"status {r.get('status')}").split(" (")[0]
        counts[key] = counts.get(key, 0) + 1
    hosts: dict[str, int] = {}
    for p in pages:
        hosts[p.host] = hosts.get(p.host, 0) + 1
    lines = [f"{len(manifest)} URLs fetched; {len(pages)} pages survive the content checks; {len(dropped)} dropped in finalize"]
    lines.append("fetch outcomes: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items(), key=lambda kv: -kv[1])))
    reasons: dict[str, int] = {}
    for d in dropped:
        k = re.sub(r"\s*\(.*$|\s+(of|to|as) https?://\S+.*$", "", d["reason"])
        reasons[k] = reasons.get(k, 0) + 1
    lines.append("finalize drops: " + (", ".join(f"{k} {v}" for k, v in sorted(reasons.items(), key=lambda kv: -kv[1])) or "none"))
    lines.append("pages per host: " + ", ".join(f"{h} {n}" for h, n in sorted(hosts.items(), key=lambda kv: -kv[1])))
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("crawl")
    c.add_argument("--out", required=True)
    c.add_argument("--hosts", help="comma-separated hosts (default: the built-in list)")
    c.add_argument("--max-pages", type=int, default=350, help="fetches per host in this run")
    c.add_argument("--until", help="stop fetching at this time (ISO 8601 with offset)")
    c.add_argument("--retry-thin", action="store_true", help="fetch again the pages an earlier run skipped as too short")
    f = sub.add_parser("footers", help="read each site's footer contact block (one request per host); run after the crawl")
    f.add_argument("--out", required=True)
    f.add_argument("--hosts", help="comma-separated hosts (default: the hosts in the manifest)")
    x = sub.add_parser("reextract", help="rebuild page text from the saved raw HTML (no requests)")
    x.add_argument("--out", required=True)
    r = sub.add_parser("report")
    r.add_argument("--out", required=True)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    out = Path(args.out)
    if args.cmd == "crawl":
        hosts = args.hosts.split(",") if args.hosts else HOSTS
        until = datetime.fromisoformat(args.until) if args.until else None
        if until and until.tzinfo is None:
            until = until.astimezone()
        asyncio.run(crawl(out, hosts, max_pages=args.max_pages, until=until, retry_thin=args.retry_thin))
        print(report(out))
    elif args.cmd == "reextract":
        print(reextract(out))
    elif args.cmd == "footers":
        import httpx

        hosts = args.hosts.split(",") if args.hosts else sorted({r["host"] for r in load_manifest(out).values()})

        async def run_footers():
            async with httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=30) as client:
                return await harvest_footers(client, out, hosts)

        found = asyncio.run(run_footers())
        print(f"footer contact blocks found for {len(found)} of {len(hosts)} hosts")
    else:
        print(report(out))


if __name__ == "__main__":
    main()
