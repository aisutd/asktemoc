"""
Duplicate detection shared by the site crawler and the corpus audit.

Four levels, from cheapest to loosest:
  1. URL: canonical form, www/apex folded together (dedupe_key)
  2. exact content: sha256 over normalized text (content.text_hash)
  3. near-duplicate: simhash over word 3-grams to find candidates, exact Jaccard to confirm
  4. repeated boilerplate: lines that appear on many pages of one site are removed before hashing
"""

import hashlib
import re
from collections import Counter, defaultdict
from typing import Iterable, Optional
from urllib.parse import urlsplit

SHINGLE = 3
NEAR_MAX_HAMMING = 6        # candidate filter (of 64 bits)
NEAR_MIN_JACCARD = 0.85     # confirmation on the actual shingle sets
NEAR_MIN_WORDS = 80         # shorter pages are too noisy to compare


def dedupe_key(url: str) -> str:
    """Identity of a page for duplicate-URL checks: host without 'www.', path without a trailing slash, no query."""
    p = urlsplit(url)
    host = (p.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    path = re.sub(r"/{2,}", "/", p.path or "/").rstrip("/") or "/"
    path = re.sub(r"/index\.(html?|php)$", "", path) or "/"
    return f"{host}{path}"


def words(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def shingles(text: str, n: int = SHINGLE) -> set[str]:
    w = words(text)
    if len(w) < n:
        return {" ".join(w)} if w else set()
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def simhash(text: str) -> int:
    v = [0] * 64
    for s in shingles(text):
        h = int.from_bytes(hashlib.blake2b(s.encode(), digest_size=8).digest(), "big")
        for i in range(64):
            v[i] += 1 if (h >> i) & 1 else -1
    return sum(1 << i for i in range(64) if v[i] > 0)


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def find_near_duplicates(docs: list[tuple[str, str]]) -> list[tuple[str, str, float]]:
    """docs = [(id, text)]. Returns (id_a, id_b, jaccard) for every near-duplicate pair, a before b in input order.
    Exact duplicates are the caller's job; pairs with identical shingle sets are still reported."""
    sets: dict[str, set] = {}
    sims: list[tuple[str, int]] = []
    for did, text in docs:
        if len(words(text)) < NEAR_MIN_WORDS:
            continue
        sets[did] = shingles(text)
        sims.append((did, simhash(text)))
    out = []
    for i in range(len(sims)):
        ai, ah = sims[i]
        for j in range(i + 1, len(sims)):
            bi, bh = sims[j]
            if hamming(ah, bh) > NEAR_MAX_HAMMING:
                continue
            sa, sb = sets[ai], sets[bi]
            if min(len(sa), len(sb)) / max(len(sa), len(sb)) < 0.6:
                continue
            jac = jaccard(sa, sb)
            if jac >= NEAR_MIN_JACCARD:
                out.append((ai, bi, round(jac, 3)))
    return out


# --- repeated boilerplate -------------------------------------------------

def _norm_line(line: str) -> str:
    return re.sub(r"\s+", " ", line).strip().lower()


def boilerplate_lines(page_texts: Iterable[str], *, min_pages: int = 12, share: float = 0.25, floor: int = 4) -> set[str]:
    """Lines that appear on at least `share` of a site's pages (and at least `floor` pages): menus, footers,
    cookie notices. Returns nothing for small sites, where repetition is not meaningful."""
    pages = list(page_texts)
    if len(pages) < min_pages:
        return set()
    df: Counter = Counter()
    for t in pages:
        df.update({_norm_line(ln) for ln in t.splitlines() if _norm_line(ln)})
    threshold = max(floor, int(share * len(pages)))
    return {ln for ln, n in df.items() if n >= threshold}


def strip_lines(text: str, boiler: set[str]) -> str:
    if not boiler:
        return text
    kept = [ln for ln in text.splitlines() if _norm_line(ln) not in boiler]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()


# --- grouping ---------------------------------------------------------------

def exact_groups(items: Iterable[tuple[str, str]]) -> list[list[str]]:
    """items = [(id, hash)] -> groups of ids sharing a hash (size > 1)."""
    by: dict[str, list[str]] = defaultdict(list)
    for did, h in items:
        by[h].append(did)
    return [ids for ids in by.values() if len(ids) > 1]


def pick_keeper(urls: dict[str, str]) -> str:
    """Among duplicate ids (id -> url) keep the one with the shortest path, then the alphabetically first URL."""
    return min(urls, key=lambda i: (len(urlsplit(urls[i]).path.strip("/")), urls[i]))
