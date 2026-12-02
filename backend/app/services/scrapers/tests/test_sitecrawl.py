"""Tests for dedupe.py and sitecrawl.py. No network: a fake HTTP client stands in for httpx."""

import asyncio
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.services.scrapers import dedupe, sitecrawl
from app.services.scrapers.sitecrawl import canonicalize, parse_robots, parse_sitemap

# robots.txt as published by www.utdallas.edu: two separate '*' groups, the second one holds the delay
UTD_ROBOTS = """User-agent: *
Disallow: /wp-admin/
Allow: /wp-admin/admin-ajax.php

Sitemap: https://utdallas.edu/wp-sitemap.xml

User-agent: *
Allow: /
Disallow: /women_in_stem/
Disallow: /scholarship-listing-test/

Crawl-delay: 30

User-agent: Yandex
Disallow: /
"""


def para(tag: str, n: int = 90) -> str:
    return " ".join(f"{tag}{i}" for i in range(n))


def html_page(title: str, body: str, head_extra: str = "") -> str:
    paras = "".join(f"<p>{body}</p>" for _ in range(2))
    return (f"<html><head><title>{title}</title>{head_extra}</head><body><nav>Home About Apply</nav>"
            f"<main><h1>{title}</h1>{paras}</main><footer>Copyright UTD</footer></body></html>")


class Resp:
    def __init__(self, status, text="", headers=None, url=""):
        self.status_code, self.text, self.headers, self.url = status, text, headers or {}, url
        self.content = text.encode()


class FakeClient:
    def __init__(self, routes):
        self.routes, self.requests = routes, []

    async def get(self, url, headers=None):
        self.requests.append((url, headers or {}))
        status, body, hdr = self.routes.get(url, (404, "", {}))
        if status == 200 and "etag" in hdr and (headers or {}).get("If-None-Match") == hdr["etag"]:
            return Resp(304, "", {}, url)
        return Resp(status, body, {"content-type": "text/html", **hdr}, url)


def sitemap(*urls):
    return "<?xml version='1.0'?><urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>" + "".join(
        f"<url><loc>{u}</loc></url>" for u in urls) + "</urlset>"


def routes_for(host, pages):
    r = {f"https://{host}/robots.txt": (200, "User-agent: *\nCrawl-delay: 0\nSitemap: " + f"https://{host}/wp-sitemap.xml", {}),
         f"https://{host}/wp-sitemap.xml": (200, sitemap(*[f"https://{host}{p}" for p in pages]), {})}
    return r


def crawl_one(tmp_path, host, routes, **kw):
    client = FakeClient(routes)
    manifest = sitecrawl.load_manifest(tmp_path)
    stats = asyncio.run(sitecrawl.crawl_host(client, host, tmp_path, max_pages=kw.pop("max_pages", 50), until=None, manifest=manifest))
    return stats, client


# --- URLs ------------------------------------------------------------------

def test_canonicalize_keeps_one_form_per_page():
    assert canonicalize("https://Housing.UTDallas.edu/resources/move-in") == "https://housing.utdallas.edu/resources/move-in/"
    assert canonicalize("http://housing.utdallas.edu/resources/move-in/index.html#top") == "https://housing.utdallas.edu/resources/move-in/"
    assert canonicalize("https://housing.utdallas.edu/a/?utm_source=x&fbclid=y") == "https://housing.utdallas.edu/a/"


@pytest.mark.parametrize("url", [
    "https://housing.utdallas.edu/search/?q=dorm",       # dynamic
    "https://example.com/page/",                          # other site
    "https://housing.utdallas.edu/forms/application.pdf",  # file
    "https://www.utdallas.edu/news/2026/05/story/",       # news
    "https://www.utdallas.edu/events/",                   # events
    "https://housing.utdallas.edu/people/jane/",          # people
    "ftp://housing.utdallas.edu/",
])
def test_canonicalize_rejects(url):
    assert canonicalize(url) is None


def test_dedupe_key_folds_www_trailing_slash_and_index():
    k = dedupe.dedupe_key("https://www.utdallas.edu/admissions/")
    assert k == dedupe.dedupe_key("https://utdallas.edu/admissions") == dedupe.dedupe_key("https://utdallas.edu/admissions/index.html")
    assert k != dedupe.dedupe_key("https://utdallas.edu/admissions/apply/")


# --- robots.txt and sitemaps -----------------------------------------------------

def test_parse_robots_merges_both_star_groups():
    rp, delay, maps = parse_robots(UTD_ROBOTS)
    assert delay == 30.0                                   # the stdlib parser alone would return None
    assert maps == ["https://utdallas.edu/wp-sitemap.xml"]
    assert not rp.can_fetch(sitecrawl.USER_AGENT, "https://utdallas.edu/women_in_stem/")
    assert not rp.can_fetch(sitecrawl.USER_AGENT, "https://utdallas.edu/wp-admin/")
    assert rp.can_fetch(sitecrawl.USER_AGENT, "https://utdallas.edu/admissions/")


def test_parse_robots_ignores_other_bots_groups():
    rp, delay, _ = parse_robots("User-agent: Yandex\nDisallow: /\nCrawl-delay: 99\n\nUser-agent: *\nDisallow: /x/\n")
    assert delay is None and rp.can_fetch(sitecrawl.USER_AGENT, "https://h.utdallas.edu/y/")


def test_parse_sitemap_index_and_pages():
    kids, pages = parse_sitemap("<sitemapindex xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>"
                                "<sitemap><loc>https://h/a.xml</loc></sitemap></sitemapindex>")
    assert kids == ["https://h/a.xml"] and pages == []
    kids, pages = parse_sitemap("<urlset xmlns='x'><url><loc>https://h/p/</loc><lastmod>2026-01-02</lastmod></url></urlset>")
    assert pages == [("https://h/p/", "2026-01-02")]


# --- crawl_host: the duplicate and quality checks ------------------------------------

def test_crawl_keeps_good_pages_and_skips_bad_ones_with_reasons(tmp_path):
    host = "housing.utdallas.edu"
    r = routes_for(host, ["/a/", "/b/", "/c/", "/d/", "/e/", "/news/story/", "/a/?utm_source=z"])
    r[f"https://{host}/a/"] = (200, html_page("Move-In", para("alpha"), '<link rel="canonical" href="https://housing.utdallas.edu/a/">'), {})
    r[f"https://{host}/b/"] = (200, html_page("Move-In copy", para("alpha"), '<link rel="canonical" href="https://housing.utdallas.edu/a/">'), {})
    r[f"https://{host}/c/"] = (200, html_page("Hidden", para("hidden"), '<meta name="robots" content="noindex, follow">'), {})
    r[f"https://{host}/d/"] = (200, html_page("Tiny", "just a few words"), {})
    stats, client = crawl_one(tmp_path, host, r)
    manifest = sitecrawl.load_manifest(tmp_path)
    kept = [u for u, rec in manifest.items() if rec.get("file")]
    assert kept == [f"https://{host}/a/"]
    reasons = {u.split(host)[1]: rec.get("skip", "")[:14] for u, rec in manifest.items()}
    assert reasons["/b/"] == "duplicate url" and reasons["/c/"] == "noindex" and reasons["/d/"].startswith("thin")
    assert reasons["/e/"] == "HTTP 404"
    assert not any("/news/" in u for u, _ in client.requests)          # never requested
    assert stats["kept"] == 1


def test_crawl_never_fetches_what_robots_disallows(tmp_path):
    host = "housing.utdallas.edu"
    r = routes_for(host, ["/open/", "/private/"])
    r[f"https://{host}/robots.txt"] = (200, "User-agent: *\nCrawl-delay: 0\nDisallow: /private/\nSitemap: https://housing.utdallas.edu/wp-sitemap.xml", {})
    r[f"https://{host}/open/"] = (200, html_page("Open", para("open")), {})
    r[f"https://{host}/private/"] = (200, html_page("Private", para("secret")), {})
    _stats, client = crawl_one(tmp_path, host, r)
    assert f"https://{host}/private/" not in [u for u, _ in client.requests]


def test_recent_pages_are_not_fetched_again_and_stale_ones_use_etag(tmp_path):
    host = "housing.utdallas.edu"
    r = routes_for(host, ["/a/"])
    r[f"https://{host}/a/"] = (200, html_page("A", para("alpha")), {"etag": '"v1"'})
    crawl_one(tmp_path, host, r)
    _s, client = crawl_one(tmp_path, host, r)
    assert f"https://{host}/a/" not in [u for u, _ in client.requests]   # fetched moments ago
    # age the record, then the page is requested with its ETag and a 304 keeps the stored copy
    mf = tmp_path / "manifest.jsonl"
    recs = [json.loads(line) for line in mf.read_text().splitlines()]
    old = (datetime.now(timezone.utc) - timedelta(days=9)).isoformat()
    mf.write_text("\n".join(json.dumps({**x, "fetched_at": old}) for x in recs) + "\n")
    _s, client = crawl_one(tmp_path, host, r)
    sent = [h for u, h in client.requests if u == f"https://{host}/a/"]
    assert sent and sent[0].get("If-None-Match") == '"v1"'
    latest = sitecrawl.load_manifest(tmp_path)[f"https://{host}/a/"]
    assert latest.get("file") and latest["fetched_at"] > old


def test_a_host_that_keeps_refusing_is_dropped(tmp_path):
    host = "housing.utdallas.edu"
    pages = [f"/p{i}/" for i in range(12)]
    r = routes_for(host, pages)
    for p in pages:
        r[f"https://{host}{p}"] = (429, "", {"retry-after": "0"})
    stats, client = crawl_one(tmp_path, host, r)
    assert "refusals" in stats["stopped"]
    assert len([u for u, _ in client.requests if "/p" in u]) < 12      # stopped early, did not push on


def test_a_host_whose_robots_txt_is_refused_is_not_crawled(tmp_path):
    host = "housing.utdallas.edu"
    r = {f"https://{host}/robots.txt": (403, "", {})}
    stats, client = crawl_one(tmp_path, host, r)
    assert stats["stopped"].startswith("robots.txt answered HTTP 403") and len(client.requests) == 1


# --- finalize: content-level checks ----------------------------------------------------

def write_site(out: Path, host: str, pages: dict[str, str]) -> None:
    for slug, text in pages.items():
        f = out / "pages" / host / f"{slug}.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
        sitecrawl.append_manifest(out, {
            "url": f"https://{host}/{slug}/", "canonical": f"https://{host}/{slug}/", "status": 200, "host": host,
            "title": slug, "file": f"pages/{host}/{slug}.md", "fetched_at": datetime.now(timezone.utc).isoformat(),
        })


def test_finalize_removes_boilerplate_and_drops_duplicates(tmp_path):
    menu = "\n".join(["Skip to main content", "Apply Now", "Visit Campus", "Give to UT Dallas"])
    pages = {f"topic{i}": f"{menu}\n\n{para(f't{i}x', 100)}" for i in range(14)}
    pages["topic3-copy"] = pages["topic3"]                                    # exact duplicate
    near = para("t5x", 100).split()
    pages["topic5-near"] = f"{menu}\n\n" + " ".join(near[:-3] + ["changed", "last", "words"])  # near duplicate
    pages["thin"] = f"{menu}\n\nonly a few words"
    write_site(tmp_path, "bursar.utdallas.edu", pages)
    kept, dropped = sitecrawl.finalize(tmp_path)
    kept_urls = {p.url.split("/")[-2] for p in kept}
    assert "topic3" in kept_urls and "topic3-copy" not in kept_urls
    assert "topic5" in kept_urls and "topic5-near" not in kept_urls
    assert "thin" not in kept_urls
    reasons = " | ".join(d["reason"] for d in dropped)
    assert "identical content" in reasons and "near-duplicate" in reasons and "thin" in reasons
    assert all("Skip to main content" not in p.text for p in kept)             # menu stripped
    assert len({p.hash for p in kept}) == len(kept)                            # no exact duplicates survive


def test_finalize_collapses_the_same_page_reached_two_ways(tmp_path):
    host = "bursar.utdallas.edu"
    body = para("same", 120)
    write_site(tmp_path, host, {"fees": body})
    f = tmp_path / "pages" / host / "fees-www.md"
    f.write_text(body + " extra", encoding="utf-8")
    sitecrawl.append_manifest(tmp_path, {"url": f"https://www.{host}/fees", "canonical": f"https://www.{host}/fees/", "status": 200,
                                         "host": host, "title": "fees", "file": f"pages/{host}/fees-www.md",
                                         "fetched_at": datetime.now(timezone.utc).isoformat()})
    kept, dropped = sitecrawl.finalize(tmp_path)
    assert len(kept) == 1 and any("same page" in d["reason"] for d in dropped)


# --- dedupe helpers ---------------------------------------------------------------------

def test_near_duplicates_need_both_simhash_and_jaccard_agreement():
    a = para("alpha", 200)
    b = a + " plus one new sentence here"
    c = para("gamma", 200)
    hits = dedupe.find_near_duplicates([("a", a), ("b", b), ("c", c)])
    assert [(x, y) for x, y, _ in hits] == [("a", "b")]


def test_boilerplate_needs_enough_pages_to_mean_anything():
    pages = [f"Menu line\n{para(f'p{i}', 50)}" for i in range(5)]
    assert dedupe.boilerplate_lines(pages) == set()                  # 5 pages is too few
    pages = [f"Menu line\n{para(f'p{i}', 50)}" for i in range(20)]
    assert dedupe.boilerplate_lines(pages) == {"menu line"}


def test_hosts_without_a_sitemap_are_discovered_from_their_index_page(tmp_path, monkeypatch):
    host = "catalog.utdallas.edu"
    monkeypatch.setitem(sitecrawl.INDEX_SEEDS, host, [(f"https://{host}/2025/graduate/programs", r"^/2025/graduate/programs/[^#?]+$")])
    index = ('<a href="/2025/graduate/programs/ecs/cs">CS</a><a href="/2025/graduate/programs/ecs/cs#top">again</a>'
             '<a href="/2025/graduate/courses/cs">course</a><a href="/2025/graduate/programs/nsm/bio">Bio</a>')
    r = {f"https://{host}/robots.txt": (404, "", {}),
         f"https://{host}/2025/graduate/programs": (200, index, {}),
         f"https://{host}/2025/graduate/programs/ecs/cs/": (200, html_page("CS MS", para("cs")), {}),
         f"https://{host}/2025/graduate/programs/nsm/bio/": (200, html_page("Bio MS", para("bio")), {})}
    stats, client = crawl_one(tmp_path, host, r)
    assert stats["discovered"] == 2 and stats["kept"] == 2
    assert not any("/courses/" in u for u, _ in client.requests)


BURSAR_FOOTER = """<html><body><main><h1>Bursar</h1><p>x</p></main><footer>
<p>The Bursar Office is not open for in person transactions.</p>
<p>Email:</p><p>bursar@utdallas.edu</p><p>Phone:</p><p>972-883-2612</p>
<p>Mailing Address:</p><p>800 W. Campbell Rd., SP2 20</p><p>Richardson, TX 75080</p>
<p>Hours:</p><p>9 a.m. - 5 p.m.</p><p>Monday - Friday</p>
<a href="/privacy">Privacy Policy</a><span>\u00a9</span><span>The University of Texas at Dallas</span></footer></body></html>"""


def test_footer_contact_block_is_extracted_and_labels_are_joined_to_values():
    text = sitecrawl.extract_footer(BURSAR_FOOTER)
    assert "Email: bursar@utdallas.edu" in text and "Phone: 972-883-2612" in text and "Hours: 9 a.m." in text
    assert "Privacy Policy" not in text and "The University of Texas at Dallas" not in text


def test_a_footer_without_contact_details_gives_nothing():
    assert sitecrawl.extract_footer("<html><body><footer><a>Home</a><a>About</a><a>Apply</a></footer></body></html>") == ""


def test_footer_blocks_join_the_home_page_or_stand_alone(tmp_path):
    write_site(tmp_path, "bursar.utdallas.edu", {"": para("home", 100)})   # home page: https://bursar.utdallas.edu//
    (tmp_path / "footers.json").write_text(json.dumps({
        "bursar.utdallas.edu": {"url": "https://bursar.utdallas.edu/", "text": "Email: bursar@utdallas.edu\nPhone: 972-883-2612", "fetched_at": "x"},
        "police.utdallas.edu": {"url": "https://police.utdallas.edu/", "text": "Emergency: 972-883-2222\nPhone: 972-883-2893\nAddress: 800 W. Campbell Rd. Richardson TX 75080\nOpen 24 hours", "fetched_at": "x"},
    }))
    kept, _dropped = sitecrawl.finalize(tmp_path)
    by_host = {p.host: p for p in kept}
    assert "Contact information" in by_host["bursar.utdallas.edu"].text and "bursar@utdallas.edu" in by_host["bursar.utdallas.edu"].text
    assert by_host["police.utdallas.edu"].text.startswith("Contact information for police.utdallas.edu")


def test_a_short_page_with_contact_details_is_kept_but_a_short_page_without_them_is_not(tmp_path):
    host = "oit.utdallas.edu"
    r = routes_for(host, ["/hours/", "/stub/"])
    r[f"https://{host}/hours/"] = (200, html_page("Service Desk Hours", "The Service Desk is open Monday through Friday from 8 a.m. to 6 p.m. Call 972-883-2911."), {})
    r[f"https://{host}/stub/"] = (200, html_page("Stub", "Welcome to our little page about nothing in particular at all today."), {})
    stats, _client = crawl_one(tmp_path, host, r)
    manifest = sitecrawl.load_manifest(tmp_path)
    assert manifest[f"https://{host}/hours/"].get("file")
    assert manifest[f"https://{host}/stub/"].get("skip", "").startswith("thin")


def test_retry_thin_fetches_pages_an_earlier_run_skipped(tmp_path):
    host = "oit.utdallas.edu"
    r = routes_for(host, ["/a/"])
    r[f"https://{host}/a/"] = (200, html_page("A", "tiny"), {})
    crawl_one(tmp_path, host, r)
    assert sitecrawl.load_manifest(tmp_path)[f"https://{host}/a/"].get("skip", "").startswith("thin")
    r[f"https://{host}/a/"] = (200, html_page("A", para("now", 90)), {})
    _s, client = crawl_one(tmp_path, host, r)
    assert f"https://{host}/a/" not in [u for u, _ in client.requests]          # recent, so left alone
    manifest = sitecrawl.load_manifest(tmp_path)
    client = FakeClient(r)
    asyncio.run(sitecrawl.crawl_host(client, host, tmp_path, max_pages=10, until=None, manifest=manifest, retry_thin=True))
    assert sitecrawl.load_manifest(tmp_path)[f"https://{host}/a/"].get("file")


def test_pages_from_an_older_extractor_are_fetched_again_and_raw_html_is_kept(tmp_path):
    import gzip as _gz

    host = "bursar.utdallas.edu"
    r = routes_for(host, ["/contact/"])
    page = html_page("Contact", para("x", 90)) + ""
    r[f"https://{host}/contact/"] = (200, page, {})
    crawl_one(tmp_path, host, r)
    rec = sitecrawl.load_manifest(tmp_path)[f"https://{host}/contact/"]
    assert rec["extractor"] == sitecrawl.EXTRACTOR_VERSION and rec.get("raw")
    assert "<main>" in _gz.open(tmp_path / rec["raw"], "rt", encoding="utf-8").read()
    mf = tmp_path / "manifest.jsonl"
    mf.write_text("\n".join(json.dumps({**json.loads(x), "extractor": "old"}) for x in mf.read_text().splitlines()) + "\n")
    _s, client = crawl_one(tmp_path, host, r)
    assert f"https://{host}/contact/" in [u for u, _ in client.requests]          # recent, but the extractor is out of date


def test_reextract_rebuilds_text_from_saved_html_without_requests(tmp_path):
    host = "bursar.utdallas.edu"
    r = routes_for(host, ["/contact/"])
    r[f"https://{host}/contact/"] = (200, html_page("Contact", para("x", 90)), {})
    crawl_one(tmp_path, host, r)
    mf = tmp_path / "manifest.jsonl"
    mf.write_text("\n".join(json.dumps({**json.loads(x), "extractor": "old"}) for x in mf.read_text().splitlines()) + "\n")
    (tmp_path / "pages" / host / "contact.md").write_text("stale text", encoding="utf-8")
    assert sitecrawl.reextract(tmp_path)["updated"] == 1
    assert "x0 x1" in (tmp_path / "pages" / host / "contact.md").read_text(encoding="utf-8")
    assert sitecrawl.load_manifest(tmp_path)[f"https://{host}/contact/"]["extractor"] == sitecrawl.EXTRACTOR_VERSION


def test_extract_main_keeps_contact_cards_and_link_targets():
    html = ("<html><body><nav>Menu Home</nav><main><h1>Contact Us</h1><div class='card'><h3>Jane Doe</h3>"
            "<p>Director</p><a href='mailto:jane.doe@utdallas.edu'>Email Jane</a> <a href='tel:9728835555'>Call</a></div>"
            "<table><tr><th>Office</th><th>Hours</th></tr><tr><td>Bursar</td><td>9-5</td></tr></table>"
            "<ul><li>Item one</li><li>Item two</li></ul></main><footer>Footer text</footer></body></html>")
    text = sitecrawl.extract_main(html)
    assert "# Contact Us" in text and "### Jane Doe" in text
    assert "jane.doe@utdallas.edu" in text and "9728835555" in text          # present only in link targets
    assert "Office | Hours" in text and "Bursar | 9-5" in text and "- Item one" in text
    assert "Menu Home" not in text and "Footer text" not in text


def test_clean_text_removes_template_junk_and_personal_contacts_but_keeps_utd_ones():
    raw = ("Program\n\n### On This Page\n### Related Pages\nbugz\nFACG> ah-visual-and-performing-arts-phd\nUpdated: 2025-08-04 08:26:12 v12.c30585\n"
           "Library (text with tooltip) hours\nEmail jane.doe@utdallas.edu or the club at club2026@gmail.com\n"
           "Sample row | xyz@gmail.com 555-555-5555 | Call 972-883-2612")
    out = sitecrawl.clean_text(raw)
    assert "bugz" not in out and "FACG>" not in out and "Updated:" not in out and "tooltip" not in out
    assert "On This Page" not in out and "Related Pages" not in out
    assert "club2026@gmail.com" not in out and "[personal email omitted]" in out and "555-555-5555" not in out
    assert "jane.doe@utdallas.edu" in out and "972-883-2612" in out


def test_finalize_cleans_pages_and_drops_draft_pages(tmp_path):
    host = "finaid.utdallas.edu"
    write_site(tmp_path, host, {"deadlines": para("dead", 100) + "\nbugz\nWrite jo@gmail.com", "deadlines-draft": para("draft", 100)})
    kept, dropped = sitecrawl.finalize(tmp_path)
    assert [p.url.split("/")[-2] for p in kept] == ["deadlines"]
    assert "bugz" not in kept[0].text and "jo@gmail.com" not in kept[0].text
    assert any(d["reason"] == "draft page" for d in dropped)


def test_a_host_without_a_sitemap_is_discovered_from_its_home_page_links(tmp_path):
    host = "cometcard.utdallas.edu"
    home = html_page("Comet Card", para("home", 90)).replace("</main>", '<a href="/getcard">Get a card</a><a href="https://other.utdallas.edu/x/">elsewhere</a></main>')
    r = {f"https://{host}/robots.txt": (200, "User-agent: *\nCrawl-delay: 0", {}),
         f"https://{host}/wp-sitemap.xml": (404, "", {}),
         f"https://{host}/": (200, home, {}),
         f"https://{host}/getcard/": (200, html_page("Get a card", para("card", 90)), {})}
    stats, client = crawl_one(tmp_path, host, r)
    assert stats["discovered"] == 2 and stats["kept"] == 2
    assert not any("other.utdallas.edu" in u for u, _ in client.requests)
