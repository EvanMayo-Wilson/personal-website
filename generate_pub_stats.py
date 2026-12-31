#!/usr/bin/env python3
"""
Daily (re-runnable) script: for every citable record in content/publications.md,
resolve a real open-access PDF link and a citation count, and bake both into
docs/pub-stats.json.

Two things used to be slow because they ran live in a visitor's browser:

  * The PDF button - resolved via Unpaywall, one fetch per article (plus a
    PMID->DOI translation hop for most records first).
  * "Sort by Citations" - had no numbers to sort by until every Dimensions/
    Altmetric badge on the page had finished loading and rendering, which
    could take several seconds even after force-loading them early.

This script does both lookups once, ahead of time - the same idea as
generate_csl_cache.py for citation-export data - and the page loads the
result as a static file, so both features are instant instead of waiting on
live API calls. Citation counts come from OpenAlex (Dimensions has no free
API), so the sort order may occasionally differ slightly from the number
shown in an individual Dimensions donut - that donut is untouched and still
loads normally; only the *sort* stopped depending on it.

PDF resolution tries, in order:
  1. Unpaywall's url_for_pdf (never url/url_for_landing_page - see the
     client-side fix this replaces for why that used to be wrong). Verified
     like every other candidate below, not trusted just because Unpaywall
     says so - its crawler may have found a real PDF there once, but a
     handful of publishers (JAMA confirmed) sit behind a bot challenge that
     blocks a script even at a URL that looks like, and once genuinely was,
     a direct PDF link. When an article has OA copies at more than one
     location, a publisher-hosted one (Unpaywall's host_type "publisher") is
     always tried before a repository/university one (host_type
     "repository") - see the sort in resolve_pdf(). This applies across
     steps 1-3 below, all of which iterate the same location list.
  2. A same-domain "smart" pattern for platforms Unpaywall's data is often
     incomplete for (medRxiv/bioRxiv's <article>.full.pdf, OSF's
     <guid>/download).
  3. The publisher's own <meta name="citation_pdf_url"> tag on the article's
     landing page - the same convention Google Scholar uses to find PDFs.
     Many publishers embed this even when Unpaywall's record doesn't have a
     url_for_pdf; several others (Elsevier, Wiley, SAGE, JAMA, BMJ, Cochrane,
     and PMC's own website) either don't expose it or sit behind the same
     kind of bot challenge as (1) - those are left without a button rather
     than guessed at or scraped around, and deliberately not worked around
     (see the "Not attempted" note below).
  4. NCBI Bookshelf's own PDF convention (<NBK id>/pdf/Bookshelf_<id>.pdf)
     for PMIDs whose PubMed record is a book (the NICE guideline monographs -
     no DOI, so nothing else here applies). Bookshelf is behind PMC's bot
     challenge, so for those the NICE evidence page's own full-guideline PDF
     link is tried next (nice_full_guideline_pdf()).
  5. The entry's own "[Preprint on X](url)" bracket link, if the published
     version has no free copy anywhere - tried the same way as the title URL
     (steps 2-3 above), PDF preferred. Only if no PDF turns up anywhere -
     for the preprint or the published version - is a genuine Word-doc
     manuscript accepted as "best available" full text instead (see
     smart_fulltext()/verify_fulltext(); many preprint servers host the
     author's manuscript as a .docx rather than a PDF). This is the one
     path that can produce a non-PDF result; docs/pub-stats.json then
     carries a "type": "docx" alongside that entry's "pdf" url so the
     client knows to label and name the download correctly.
Every PDF candidate from (2)-(5) is only used once its first few bytes are
confirmed to start with the "%PDF-" magic number (see verified_pdf()) -
never guessed blindly from headers or a URL's ".pdf" suffix, since several
hosts that genuinely serve a PDF send no distinguishing Content-Type at all,
while a host blocking a paywalled PDF often serves an HTML page with a
plain 200 rather than an error. A resolved PDF identical to the article's
own title-link URL is dropped entirely (a "PDF" button that lands exactly
where the title already does is worse than no button).

Per-record decisions in content/pdf-overrides.json come before everything,
local copies included. Since 2026-12-20 (Evan: publishers should see the
interest in his papers) every paper that is free at the publisher links the
publisher's own PDF through an override there, even where a copy is hosted
in docs/papers/; a hosted copy that turns out to be free at the publisher is
reported as a NOTE line by each run, to be given an override once a person
has checked the publisher's link (most publishers' PDFs are behind bot walls
a script cannot pass, see below).

Locally-hosted papers (docs/papers/): checked next, ahead of every live
lookup above, via local_paper(). Evan supplied these PDFs directly (from his
own EndNote library) for articles he's personally confirmed are free to
redistribute - mostly ones with no scriptable-accessible copy anywhere else
(the same Cloudflare-style bot walls documented below). Keyed by DOI-slug
filename (see doi_slug()); only ever used to fill a genuine gap - an article
that already had a real PDF through the normal chain at the time these were
added keeps linking to that original source instead of a local copy. As a
same-origin file, the suggested download filename is fully honored by every
browser here, unlike the cross-origin publisher links above.

Not attempted: institutional-subscription APIs (Elsevier, Wiley TDM, Scopus,
Springer) some sibling projects on this machine use - those are gated on
Evan's personal/UNC-institutional credentials and IP-based entitlement, which
isn't appropriate to bake into a public site's automated, publicly-run
pipeline. Also not attempted: PMC's official OA Web Service - it only covers
PMC's explicit "OA subset" (a fraction of what's readable on PMC) and returns
a .tar.gz package rather than a PDF URL, which would mean downloading,
extracting, and re-hosting a copy of the paper ourselves rather than linking
to the copy the publisher/repository already hosts - a meaningfully bigger
step this script doesn't take on its own. Also not attempted: defeating the
Cloudflare (or similar) bot challenge that SAGE, JAMA, BMJ, Wiley/Cochrane,
and PMC's own website all present to a plain script (confirmed directly -
"Cf-Mitigated: challenge" header, an interactive "Just a moment..." page) -
building automated tooling to get past that is bot-detection evasion, not
something this script does even though a real browser passes it invisibly.
Articles whose only free copy sits behind one of these are correctly left
without a button. The one legitimate way around it, not yet built: if the
article carries an open license (CC-BY, CC-BY-NC, etc.) permitting
redistribution, Evan could open the link himself (any real browser gets
through) and supply the file for the site to host directly instead of
linking to the publisher at all.

Re-run this daily (see .github/workflows/pub-stats.yml) or the client-side
live-fetch fallback covers anything not yet baked in.

    python3 generate_pub_stats.py
"""

import datetime
import hashlib
from http.client import HTTPException
import json
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import html as htmllib

import build

try:
    import certifi
    SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    SSL_CONTEXT = None

ROOT = Path(__file__).parent
OUT = ROOT / "docs" / "pub-stats.json"
LOCAL_PAPERS_DIR = ROOT / "docs" / "papers"
# Per-record PDF decisions, ahead of every other step (Evan, 2026-11-29, after the
# link check found wrong copies): {"pmid:N" or "doi:X": {"pdf": url or null, "why": ...}}.
# A url is used as is (checked by cv-and-biosketch link_check.py); null = no button.
PDF_OVERRIDES = ROOT / "content" / "pdf-overrides.json"


def doi_slug(doi):
    """DOI -> the filename (minus .pdf) a locally-hosted copy is keyed by -
    see local_paper()."""
    return re.sub(r"[^a-z0-9]+", "_", doi.lower()).strip("_")


def local_paper(doi):
    """
    (url, ext) for a manually-supplied local copy in docs/papers/ keyed by this
    DOI's slug, or ("", "") if none. ext is "pdf" normally, or "docx" for the
    rare case where the only shareable copy Evan has is a Word-doc manuscript
    (an OSF/preprint that never got a typeset PDF) - same "type": "docx"
    labeling the preprint-link fallback already produces, just supplied
    directly. A .pdf is preferred: if both exist for a DOI, the PDF wins.

    These are articles Evan has personally confirmed are free to redistribute
    (he supplied the files directly) and are hosted directly on this site
    rather than linked out, since no scriptable copy exists anywhere else for
    them (many sit behind the same Cloudflare-style bot walls documented
    above). Only ever used to fill a gap - an article that already resolves a
    real PDF through the normal chain keeps linking to that original source
    instead (see main()).
    """
    if not doi:
        return "", ""
    for ext in ("pdf", "docx"):
        path = LOCAL_PAPERS_DIR / (doi_slug(doi) + "." + ext)
        if path.is_file():
            return f"papers/{path.name}", ext
    return "", ""


EMAIL = build.CONTACT_EMAIL
UA = f"evanmayo-wilson.org pub-stats builder (mailto:{EMAIL})"
GAP = 150  # ms between sequential per-item lookups (Unpaywall / HEAD checks)

MEDRXIV_RE = re.compile(
    r"^(https?://www\.(?:medrxiv|biorxiv)\.org/content/10\.\d{4,9}/[^/?#]+v\d+)/?$"
)
# OSF versioned ids ("5wrsm_v2") have no /download of their own - the bare id's
# /download serves the latest version, so the suffix is matched but dropped.
OSF_RE = re.compile(
    r"^https?://osf\.io/(?:preprints/[a-z0-9]+/)?([a-z0-9]{4,8})(?:_v\d+)?/?$", re.I
)
CITATION_PDF_RE = re.compile(
    r'name=["\']citation_pdf_url["\']\s+content=["\']([^"\']+)["\']', re.I
)

# A browser-style UA for fetching a publisher's human-facing landing page
# (looking for the same <meta citation_pdf_url> tag Google Scholar reads) -
# distinct from UA above, which honestly identifies us to the polite-pool
# APIs (Unpaywall/OpenAlex/NCBI) that expect and want that. This is a single
# plain GET of a public page, not evasion of anything - publishers that block
# it (403) are simply left without a PDF button rather than worked around.
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")


def http(url, method="GET", timeout=20):
    req = urllib.request.Request(
        url, method=method,
        headers={"Accept": "application/json", "User-Agent": UA},
    )
    return urllib.request.urlopen(req, timeout=timeout, context=SSL_CONTEXT)


def http_html(url, timeout=20):
    req = urllib.request.Request(
        url, headers={"Accept": "text/html", "User-Agent": BROWSER_UA},
    )
    with urllib.request.urlopen(req, timeout=timeout, context=SSL_CONTEXT) as r:
        return r.read(300_000).decode("utf-8", errors="ignore")


def http_json(url):
    with http(url) as r:
        return json.loads(r.read().decode("utf-8"))


def http_json_retry(url, attempts=4, base_delay=2.0):
    """
    http_json, but backing off and retrying on a rate-limit / transient
    server error. OpenAlex rate-limits by IP, and a GitHub Actions runner
    shares its IP with everything else on that host, so a 429 mid-run is
    routine rather than exceptional - on 2026-08-11 every PMID batch 429'd
    and the run silently wrote out 126 records with no citation count.
    Anything other than 429/5xx (a real 404, a malformed filter) raises
    immediately - retrying that would just be slow.
    """
    for attempt in range(attempts):
        try:
            return http_json(url)
        except urllib.error.HTTPError as e:
            if e.code != 429 and e.code < 500:
                raise
            if attempt == attempts - 1:
                raise
            delay = base_delay * (2 ** attempt)
            print(f"  HTTP {e.code}, retrying in {delay:.0f}s"
                  f" ({attempt + 1}/{attempts - 1})")
            time.sleep(delay)
        except (urllib.error.URLError, ValueError):
            if attempt == attempts - 1:
                raise
            time.sleep(base_delay * (2 ** attempt))


def chunk(seq, n):
    return [seq[i:i + n] for i in range(0, len(seq), n)]


def verified_pdf(url):
    """
    Ground-truth check that a candidate URL actually serves a PDF: request
    just the first few bytes (Range) and look for the "%PDF-" magic number,
    rather than trusting Content-Type/Content-Disposition - several hosts
    that genuinely serve a PDF (F1000Research, OSF) send generic
    application/octet-stream with no distinguishing header at all, while a
    host blocking access to a paywalled PDF (e.g. non-open-access Springer
    content) often ignores the Range request and serves an HTML page with a
    plain 200, which this catches too (no "%PDF-" at the start either way).
    """
    req = urllib.request.Request(
        url, headers={"User-Agent": UA, "Range": "bytes=0-8"},
    )
    try:
        with urllib.request.urlopen(req, timeout=15, context=SSL_CONTEXT) as r:
            return r.read(8).startswith(b"%PDF-")
    except (urllib.error.URLError, OSError):
        return False


def probe_pdf(url, ext="pdf"):
    """
    Like verified_pdf(), but tells a host that did not answer from a link that
    is really gone: "ok" (still a real PDF, or for ext "docx" a zip), "unreachable"
    (5xx, 429, a timeout, a refused or failed connection: the host is down or
    busy, so the link says nothing about the paper) or "gone" (any other 4xx -
    a bot wall included - or a page that is not the file). Used only to judge
    last run's link before replacing it (see keep_last_good()).
    """
    try:
        req = urllib.request.Request(
            url, headers={"User-Agent": UA, "Range": "bytes=0-8"},
        )
        with urllib.request.urlopen(req, timeout=20, context=SSL_CONTEXT) as r:
            head = r.read(8)
    except urllib.error.HTTPError as e:
        return "unreachable" if e.code >= 500 or e.code == 429 else "gone"
    except (urllib.error.URLError, OSError, HTTPException):
        return "unreachable"
    except ValueError:
        return "gone"   # not a fetchable URL at all
    if head.startswith(b"%PDF-") or (ext == "docx" and head.startswith(b"PK\x03\x04")):
        return "ok"
    return "gone"


# Source tiers for a PDF button, best first. Last run's working link is never
# swapped for a lower tier (see keep_last_good()).
TIER = {"publisher": 0, "repository": 1, "preprint": 2}
KEEP_DAYS = 7   # an unreachable link is kept this long, then let go


def source_of(loc):
    """Tier of an Unpaywall OA location: the publisher's published version,
    a submitted version (a preprint, wherever it sits), or a repository copy."""
    if loc.get("version") == "submittedVersion":
        return "preprint"
    if loc.get("host_type") == "publisher" and loc.get("version") in (None, "publishedVersion"):
        return "publisher"
    return "repository"


def fingerprint(doi, title_url, preprint_url):
    """Short hash of what a record's PDF is resolved from. When it changes (a
    corrected DOI, a removed [Preprint] link, a new title link), last run's
    link is not protected: the change is deliberate."""
    return hashlib.sha1(f"{doi}|{title_url}|{preprint_url}".encode()).hexdigest()[:10]


def keep_last_good(prev_entry, new, fp, today, probe=None):
    """
    Decide between last run's PDF button and this run's (Evan, 2026-12-24,
    after a Springer Nature outage made one run drop 26 publisher PDFs and put
    preprints and Word files in 6 of them).

    prev_entry: last run's record for the id (dict or None).
    new: this run's (url, ext, source) or None; source is a TIER key.
    fp: this run's fingerprint() of the record; today: a datetime.date.
    Returns (entry fields to write: {"pdf", "type", "src", "kept"} as they
    apply, or {} for no button; reason: "" when this run's result stands,
    else why last run's link was kept or let go).

    Last run's link is kept only when the record's inputs are unchanged and
    (a) its host does not answer now (5xx, 429, timeout, failed connection:
    an outage, not a lost paper), for up to KEEP_DAYS days ("kept" records
    since when), or (b) it still works and this run found nothing or a copy
    of a lower tier (a repository copy for a publisher PDF, a preprint for
    either). Otherwise this run's result stands: no previous link, the same
    link, inputs changed, last run's link really gone (any 4xx, not the file),
    or another copy of the same or a better tier.
    """
    probe = probe or probe_pdf

    def fields(url, ext, src, kept=None):
        f = {"pdf": url, "src": src}
        if ext != "pdf":
            f["type"] = ext
        if kept:
            f["kept"] = kept
        return f

    fresh = fields(*new) if new else {}
    prev = prev_entry if isinstance(prev_entry, dict) else {}
    prev_url = prev.get("pdf")
    if not prev_url or (new and new[0] == prev_url):
        return fresh, ""
    if prev_url.startswith("papers/") or prev_url.startswith("/"):
        return fresh, ""   # a hosted copy: local, never down
    if prev.get("in") and prev["in"] != fp:
        return fresh, ""   # the record itself changed
    prev_ext = prev.get("type", "pdf")
    prev_src = prev.get("src", "publisher")
    worse = new is None or TIER.get(new[2], 2) > TIER.get(prev_src, 2)
    if not worse:
        return fresh, ""
    state = probe(prev_url, prev_ext)
    if state == "unreachable":
        since = prev.get("kept") or today.isoformat()
        if (today - datetime.date.fromisoformat(since)).days >= KEEP_DAYS:
            return fresh, f"let go: its host has not answered since {since}"
        return fields(prev_url, prev_ext, prev_src, since), "its host did not answer"
    if state == "ok":
        return fields(prev_url, prev_ext, prev_src), "still works; this run found " + (
            "nothing" if new is None else f"only a {new[2]} copy")
    return fresh, "let go: last run's link is gone"


def smart_pdf(candidate_url):
    """A same-domain PDF URL guess for a location Unpaywall gave no url_for_pdf
    for - only medRxiv/bioRxiv and OSF today. Verified before use, never
    returned blind."""
    m = MEDRXIV_RE.match(candidate_url)
    if m:
        pdf = m.group(1) + ".full.pdf"
        if verified_pdf(pdf):
            return pdf
    m = OSF_RE.match(candidate_url)
    if m:
        pdf = f"https://osf.io/{m.group(1)}/download"
        if verified_pdf(pdf):
            return pdf
    return ""


def verify_fulltext(url):
    """
    Like verified_pdf(), but also recognizes a genuine Word-doc upload: a
    .docx file is a zip archive containing a "word/" folder (which a plain
    .xlsx/.pptx zip wouldn't), distinguishable from the first few KB alone.
    Returns "pdf", "docx", or "" - never guessed, always checked against the
    actual bytes. Only used for the preprint-link fallback (see
    smart_fulltext()); every other resolution path stays PDF-only since a
    genuine PDF-serving convention (medRxiv, Bookshelf, a real
    citation_pdf_url) never legitimately turns out to be a Word doc.
    """
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Range": "bytes=0-4095"})
    try:
        with urllib.request.urlopen(req, timeout=15, context=SSL_CONTEXT) as r:
            data = r.read(4096)
    except (urllib.error.URLError, OSError):
        return ""
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"PK\x03\x04") and b"word/" in data:
        return "docx"
    return ""


def smart_fulltext(candidate_url):
    """
    Same idea as smart_pdf(), but for the preprint-link fallback specifically:
    a preprint is "best available" full text even when it's a Word-doc
    manuscript rather than a PDF, since the published version has no free
    copy anywhere in that case. Returns (url, ext) or (None, None).
    """
    m = MEDRXIV_RE.match(candidate_url)
    if m:
        pdf = m.group(1) + ".full.pdf"
        if verified_pdf(pdf):
            return pdf, "pdf"
    m = OSF_RE.match(candidate_url)
    if m:
        cand = f"https://osf.io/{m.group(1)}/download"
        ext = verify_fulltext(cand)
        if ext:
            return cand, ext
    return None, None


def citation_pdf_url(landing_url):
    """
    The publisher's own <meta name="citation_pdf_url"> tag, if the landing
    page has one and actually serves a PDF there. Many publishers (Springer/
    Nature's article pages, among others) embed a plausible-looking tag whose
    URL then serves an HTML bot-check page instead of the PDF when fetched
    without a browser session - which is exactly why this is verified via
    verified_pdf() like every other candidate, not trusted on sight.
    """
    if not landing_url:
        return ""
    try:
        html_text = http_html(landing_url)
    except (urllib.error.URLError, OSError):
        return ""
    m = CITATION_PDF_RE.search(html_text)
    if not m:
        return ""
    pdf = htmllib.unescape(m.group(1))
    return pdf if verified_pdf(pdf) else ""


def bookshelf_pdf(nbk_id):
    """NCBI Bookshelf's own PDF, for book-type PubMed records (no DOI) - e.g.
    the NICE guideline monographs. Predictable and consistently present for
    every Bookshelf id, but still verified rather than assumed."""
    pdf = f"https://www.ncbi.nlm.nih.gov/books/{nbk_id}/pdf/Bookshelf_{nbk_id}.pdf"
    return pdf if verified_pdf(pdf) else ""


NICE_FULL_GUIDELINE_RE = re.compile(
    r'href="(/guidance/cg\d+/evidence/full-guideline-pdf-\d+)"', re.I
)


def nice_full_guideline_pdf(title_url):
    """NICE's own full-guideline PDF, linked from the guideline's evidence page
    (the title link of each NICE monograph entry). Used when NCBI Bookshelf's
    copy is unreachable - Bookshelf sits behind PMC's bot challenge (checked
    2026-11-18), while nice.org.uk serves the PDF to a plain request. Verified
    like every other candidate."""
    if "nice.org.uk/guidance/" not in (title_url or ""):
        return ""
    try:
        m = NICE_FULL_GUIDELINE_RE.search(http_html(title_url))
    except (urllib.error.URLError, OSError):
        return ""
    if not m:
        return ""
    pdf = "https://www.nice.org.uk" + m.group(1)
    return pdf if verified_pdf(pdf) else ""


PREPRINT_LINK_RE = re.compile(
    r'<a\b[^>]*href="([^"]+)"[^>]*>[^<]*preprint[^<]*</a>', re.I
)


def collect_items():
    """
    Every citable record (top-level + sub-entries) with a real PMID or DOI,
    as {id: {pmid, doi, title_url, preprint_url}}. Records with only a
    hand-written csl-extra entry are skipped - there's no PMID/DOI to look
    anything up by. preprint_url is the entry's own "[Preprint on X](url)"
    bracket link, if it has one - a fallback PDF source for articles whose
    published version has no OA copy (see resolve_pdf()).
    """
    items = {}

    def title_url_of(entry_html):
        urls = build.CITE_LINK_RE.findall(entry_html)
        return htmllib.unescape(urls[0]) if urls else ""

    def preprint_url_of(entry_html):
        m = PREPRINT_LINK_RE.search(entry_html)
        return htmllib.unescape(m.group(1)) if m else ""

    def add(pmid, doi, title_url, preprint_url):
        if not (pmid or doi):
            return
        id_ = "pmid:" + pmid if pmid else "doi:" + doi.lower()
        items[id_] = {"pmid": pmid, "doi": doi, "title_url": title_url,
                      "preprint_url": preprint_url}

    years = build.parse_publications()
    for _year, entries in years:
        for e in entries:
            primary = re.sub(r"<ul>.*?</ul>", "", e, flags=re.S)
            pmid, doi, _extra, _title = build.entry_meta(primary)
            add(pmid, doi, title_url_of(primary), preprint_url_of(primary))

            m = re.search(r"<ul>(.*?)</ul>", e, flags=re.S)
            if not m:
                continue
            for li in build.NESTED_LI_RE.finditer(m.group(1)):
                inner = build.title_on_own_line(li.group(2).lstrip())
                pmid, doi, _extra, _title = build.entry_meta(inner)
                add(pmid, doi, title_url_of(inner), preprint_url_of(inner))

    return items


def pmid_to_doi(pmids):
    """PMID -> (doi, bookaccession NBK id) - the latter is only ever set for
    PubMed records with no DOI at all (the NICE guideline monographs, catalogued
    as books), so it's the fallback identifier for bookshelf_pdf()."""
    out = {}
    for group in chunk(pmids, 100):
        url = ("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
               "?db=pubmed&retmode=json&id=" + ",".join(group))
        try:
            data = http_json(url)
        except (urllib.error.URLError, ValueError) as e:
            print(f"  esummary batch failed ({e})")
            continue
        result = (data or {}).get("result", {})
        for p in group:
            ids = (result.get(p) or {}).get("articleids", [])
            doi = next((e["value"] for e in ids if e.get("idtype") == "doi" and e.get("value")), "")
            nbk = next((e["value"] for e in ids if e.get("idtype") == "bookaccession" and e.get("value")), "")
            if doi or nbk:
                out[p] = (doi, nbk)
    return out


def publisher_oa_pdf(doi):
    """The publisher's own free copy of the published version of this DOI per
    Unpaywall (host_type "publisher", version "publishedVersion": gold, hybrid
    or bronze; an accepted manuscript on the publisher's site does not count,
    since the hosted copy is the version of record), as its PDF URL or else its page
    URL; "" if the publisher has no free copy or Unpaywall can't be reached.
    Not verified: used only to flag a hosted copy for a person to look at."""
    url = "https://api.unpaywall.org/v2/" + urllib.parse.quote(doi, safe="") + \
          "?email=" + urllib.parse.quote(EMAIL)
    try:
        data = http_json(url)
    except (urllib.error.URLError, ValueError):
        return ""
    for loc in (data or {}).get("oa_locations") or []:
        if loc and loc.get("host_type") == "publisher" and loc.get("version") == "publishedVersion":
            return loc.get("url_for_pdf") or loc.get("url") or ""
    return ""


def resolve_pdf(doi, title_url, preprint_url=""):
    """
    Best real full text for this DOI: (url, ext, source) with ext "pdf" or
    "docx" and source a TIER key ("publisher", "repository" or "preprint":
    from the Unpaywall location, see source_of(); the entry's own [Preprint]
    link is "preprint"), or (None, None, None) if nothing exists / everything found is the same page the
    title already links to. docx only ever comes from the preprint-link
    fallback, tried last and only once every PDF-only avenue has failed.
    """
    url = "https://api.unpaywall.org/v2/" + urllib.parse.quote(doi, safe="") + \
          "?email=" + urllib.parse.quote(EMAIL)
    try:
        data = http_json(url)
    except (urllib.error.URLError, ValueError):
        data = None

    pdf, source = "", "publisher"
    if data:
        locs = [data.get("best_oa_location")] + (data.get("oa_locations") or [])
        locs = [loc for loc in locs if loc]
        # Prefer a publisher-hosted copy over a repository/university one when
        # both exist for the same DOI - Unpaywall's own "best" pick sometimes
        # is a repository copy even when the publisher page is itself open
        # access, and a green-OA university repository deposit can lag the
        # publisher's version (embargo-outdated, missing a later correction).
        # sort() is stable, so within each tier the original (best-first)
        # order is preserved.
        locs.sort(key=lambda loc: 0 if loc.get("host_type") == "publisher" else 1)
        for loc in locs:
            # Unpaywall's own crawler may have found a real PDF here once,
            # but that doesn't mean a plain request can still reach it today
            # - some publishers (JAMA among them) sit behind a bot challenge
            # that blocks a script even at a URL that looks like a direct
            # PDF link and once genuinely was one. Verified like every other
            # candidate, never trusted just because Unpaywall says so.
            if loc.get("url_for_pdf") and verified_pdf(loc["url_for_pdf"]):
                pdf, source = loc["url_for_pdf"], source_of(loc)
                break
        if not pdf:
            for loc in locs:
                candidate = smart_pdf(loc.get("url") or "")
                if candidate:
                    pdf, source = candidate, source_of(loc)
                    break
        if not pdf:
            # A repository copy (institutional repository, a green-OA
            # deposit) often has its own citation_pdf_url even when the
            # publisher's page has none and Unpaywall has no url_for_pdf -
            # try every location's own page, not just the DOI redirect.
            for loc in locs:
                candidate = citation_pdf_url(loc.get("url") or "")
                if candidate:
                    pdf, source = candidate, source_of(loc)
                    break

    if not pdf:
        # Even with no OA record at all, the title link itself might be a
        # medRxiv/bioRxiv/OSF page with a guessable PDF.
        pdf = smart_pdf(title_url)

    if not pdf:
        # Last resort: the publisher's own landing page (via Unpaywall's DOI
        # redirect, since that's the canonical landing page) might advertise
        # a citation_pdf_url even though Unpaywall's own record has nothing.
        pdf = citation_pdf_url("https://doi.org/" + urllib.parse.quote(doi, safe="/"))

    ext = "pdf"
    if not pdf and preprint_url:
        # The published version has no free copy anywhere, but the entry's
        # own "[Preprint on X]" link might - PDF preferred, a Word-doc
        # manuscript accepted only if no PDF is available anywhere, there
        # either (see smart_fulltext()).
        source = "preprint"
        pdf = smart_pdf(preprint_url) or citation_pdf_url(preprint_url)
        if not pdf:
            cand, cand_ext = smart_fulltext(preprint_url)
            if cand_ext == "docx":
                pdf, ext = cand, cand_ext

    if pdf and title_url and pdf.rstrip("/") == title_url.rstrip("/"):
        return None, None, None  # identical to the title link - not worth a button
    return (pdf, ext, source) if pdf else (None, None, None)


def citation_counts(items):
    """
    id -> OpenAlex cited_by_count, batched by DOI/PMID OR-filters.

    Returns (counts, unresolved) where `unresolved` is the set of ids whose
    batch outright failed. That's deliberately narrower than "every id
    missing from counts": an id in a batch that succeeded but came back with
    no matching work genuinely has no OpenAlex record (6 of the PMIDs here
    are like that), whereas an id in a failed batch is simply unknown this
    run. Only the latter should fall back to the previous run's value.
    """
    counts = {}
    unresolved = set()

    dois = [(id_, v["doi"]) for id_, v in items.items() if v["doi"]]
    pmids = [(id_, v["pmid"]) for id_, v in items.items() if v["pmid"] and not v["doi"]]

    def run(pairs, field):
        for group in chunk(pairs, 40):
            values = "|".join(urllib.parse.quote(v, safe="") for _id, v in group)
            url = f"https://api.openalex.org/works?filter={field}:{values}&per-page=50&mailto={urllib.parse.quote(EMAIL)}"
            try:
                data = http_json_retry(url)
            except (urllib.error.URLError, ValueError) as e:
                print(f"  OpenAlex {field} batch failed ({e})")
                unresolved.update(id_ for id_, _v in group)
                time.sleep(GAP / 1000)
                continue
            by_value = {}
            for r in data.get("results", []):
                if field == "doi" and r.get("doi"):
                    by_value[r["doi"].lower().replace("https://doi.org/", "")] = r["cited_by_count"]
                elif field == "pmid":
                    pmid_url = (r.get("ids") or {}).get("pmid") or ""
                    m = re.search(r"(\d+)$", pmid_url)
                    if m:
                        by_value[m.group(1)] = r["cited_by_count"]
            for id_, v in group:
                key = v.lower() if field == "doi" else v
                if key in by_value:
                    counts[id_] = by_value[key]
            time.sleep(GAP / 1000)

    run(dois, "doi")
    run(pmids, "pmid")
    return counts, unresolved


def main():
    items = collect_items()
    print(f"{len(items)} citable records with a PMID/DOI")

    pmids_needing_doi = [v["pmid"] for v in items.values() if v["pmid"] and not v["doi"]]
    p2d = pmid_to_doi(pmids_needing_doi) if pmids_needing_doi else {}

    previous = {}
    if OUT.exists():
        try:
            previous = json.loads(OUT.read_text(encoding="utf-8"))
        except ValueError:
            pass

    print("Fetching citation counts from OpenAlex...")
    counts, unresolved = citation_counts(items)
    print(f"  got {len(counts)}/{len(items)} counts")

    # A batch that failed outright must not silently blank out a count the
    # last run already established - that turns a transient 429 into a
    # visible regression on the site, where a missing count sorts as 0.
    carried = 0
    for id_ in unresolved:
        prev = previous.get(id_)
        if isinstance(prev, dict) and "citations" in prev:
            counts[id_] = prev["citations"]
            carried += 1
    if carried:
        print(f"  carried forward {carried} counts from the previous run")

    print("Resolving PDF links...")
    pdfs = {}   # id -> (url, ext) - ext "docx" from a preprint fallback or an override's "type"
    live = {}   # id -> (url, ext, source) or None: resolved live this run (see keep_last_good())
    local_count = 0
    free_at_publisher = []  # (id, publisher url): hosted here, but free at the publisher
    overrides = {k: v for k, v in json.loads(PDF_OVERRIDES.read_text(encoding="utf-8")).items()
                 if not k.startswith("_")} if PDF_OVERRIDES.exists() else {}
    for key in sorted(set(overrides) - set(items)):
        # An override whose record id changed (a DOI citation that gained a
        # PMID is keyed pmid: from then on) is silently ignored: say so.
        print(f"  WARNING override {key} in {PDF_OVERRIDES.name} matches no record; rekey it")
    fps = {}
    for i, (id_, v) in enumerate(items.items(), 1):
        if id_ in overrides:
            if overrides[id_].get("pdf"):
                # "type": "docx" marks a Word file (the button says Word).
                pdfs[id_] = (overrides[id_]["pdf"], overrides[id_].get("type", "pdf"))
            continue
        doi_nbk = p2d.get(v["pmid"], ("", ""))
        doi = v["doi"] or doi_nbk[0]
        fps[id_] = fingerprint(doi, v["title_url"], v["preprint_url"])

        local, local_ext = local_paper(doi)
        if local:
            pdfs[id_] = (local, local_ext)
            local_count += 1
            free_at = publisher_oa_pdf(doi)
            if free_at:
                free_at_publisher.append((id_, free_at))
            time.sleep(GAP / 1000)
            continue

        if not doi:
            candidate, ext, source = smart_pdf(v["title_url"]), "pdf", "publisher"
            if not candidate and doi_nbk[1]:
                candidate = bookshelf_pdf(doi_nbk[1])
            if not candidate:
                candidate = nice_full_guideline_pdf(v["title_url"])
            if not candidate and v["preprint_url"]:
                source = "preprint"
                candidate = smart_pdf(v["preprint_url"]) or citation_pdf_url(v["preprint_url"])
                if not candidate:
                    candidate, ext = smart_fulltext(v["preprint_url"])
            ok = candidate and candidate.rstrip("/") != v["title_url"].rstrip("/")
            live[id_] = (candidate, ext, source) if ok else None
            continue
        pdf, ext, source = resolve_pdf(doi, v["title_url"], v["preprint_url"])
        live[id_] = (pdf, ext, source) if pdf else None
        if i % 25 == 0:
            print(f"  {i}/{len(items)}...")
        time.sleep(GAP / 1000)
    kept = 0
    extra = {}   # id -> {"src", "kept"} written beside pdf/type
    today = datetime.date.today()
    for id_, new in live.items():
        chosen, reason = keep_last_good(previous.get(id_), new, fps[id_], today)
        if reason:
            was = (previous.get(id_) or {}).get("pdf")
            if reason.startswith("let go"):
                print(f"  CHANGED {id_}: {reason} ({was}); now " + (chosen.get("pdf") or "no button"))
            else:
                kept += 1
                print(f"  KEPT {id_}: last run's {was} ({reason}); this run found "
                      + (new[0] if new else "nothing"))
        if chosen:
            pdfs[id_] = (chosen["pdf"], chosen.get("type", "pdf"))
            extra[id_] = {k: chosen[k] for k in ("src", "kept") if k in chosen}
    if kept:
        print(f"  kept {kept} PDF links from the previous run")
    docx_count = sum(1 for _u, e in pdfs.values() if e == "docx")
    extras = []
    if docx_count:
        extras.append(f"{docx_count} Word files")
    if local_count:
        extras.append(f"{local_count} locally-hosted (see docs/papers/)")
    print(f"  found {len(pdfs)}/{len(items)} real full-text links"
          + (f" ({', '.join(extras)})" if extras else ""))
    for id_, url in free_at_publisher:
        # Evan, 2026-12-20: a paper free at the publisher links the publisher's
        # PDF, so publishers see the reads. Not switched automatically: most
        # publisher PDFs sit behind a bot wall a script cannot verify, so the
        # switch is a content/pdf-overrides.json entry a person has checked.
        print(f"  NOTE {id_}: hosted in docs/papers/ but free at the publisher ({url});"
              " add a content/pdf-overrides.json entry for the publisher's PDF")

    # Every item gets a record, even an empty one - the client relies on
    # "this id is present at all" to mean "already checked, don't bother
    # re-resolving live," distinct from an id that's simply missing because
    # it was added since the last run.
    out = {}
    for id_ in items:
        entry = {}
        if id_ in counts:
            entry["citations"] = counts[id_]
        if id_ in pdfs:
            url, ext = pdfs[id_]
            entry["pdf"] = url
            if ext != "pdf":
                entry["type"] = ext
            entry.update(extra.get(id_, {}))
        if id_ in fps:
            entry["in"] = fps[id_]
        out[id_] = entry

    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=0, sort_keys=True) + "\n",
                   encoding="utf-8")
    print(f"Wrote {len(out)} records to {OUT}")


if __name__ == "__main__":
    sys.exit(main())
