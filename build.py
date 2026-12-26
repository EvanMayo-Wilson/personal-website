#!/usr/bin/env python3
"""
Build evanmayo-wilson.org from the markdown files in content/.

    pip3 install markdown
    python3 build.py

Output: docs/index.html  (+ CNAME, .nojekyll, images/)

To update the site, edit the files in content/ and re-run this script.
"""

import datetime
import json
import html
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
from pathlib import Path

try:
    import markdown
except ImportError:
    raise SystemExit("Missing dependency. Run:  pip3 install markdown")

ROOT = Path(__file__).parent
CONTENT = ROOT / "content"
OUT = ROOT / "docs"   # GitHub Pages branch-deploys only allow / or /docs

DOMAIN = "www.evanmayo-wilson.org"
CONTACT_EMAIL = "evan.mayo-wilson@unc.edu"   # sent to OpenAlex "polite pool"
SCHOLAR_PROFILE = "https://scholar.google.com/citations?user=gwrtLekAAAAJ&hl=en"
ORCID = "0000-0001-6126-2459"
OPENALEX_AUTHOR = "orcid:" + ORCID          # OpenAlex resolves ORCIDs directly
OPENALEX_WORKS = "https://openalex.org/works?filter=authorships.author.orcid:" + ORCID
MOBILE_PHOTO = "images/Square_Headshot_Mobile.png"  # pre-cropped-to-face; see .hero-photo-mobile

# Set to your Cloudflare Web Analytics token to enable analytics; "" disables it.
CLOUDFLARE_ANALYTICS_TOKEN = "bbbbe37fa9a84afa972a08c98b1d942c"

MD = markdown.Markdown(extensions=["extra", "sane_lists"])


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def render(name: str) -> str:
    MD.reset()
    return MD.convert((CONTENT / f"{name}.md").read_text(encoding="utf-8"))


def updated_label() -> str:
    """Footer date, optionally fixed for reproducible validation builds."""
    raw = os.environ.get("SITE_UPDATED_DATE", "").strip()
    if raw:
        try:
            day = datetime.date.fromisoformat(raw)
        except ValueError as exc:
            raise SystemExit("SITE_UPDATED_DATE must use ISO YYYY-MM-DD") from exc
    else:
        day = datetime.date.today()
    return f"{day.day} {day.strftime('%B %Y')}"


def demote(html_str: str, by: int = 1) -> str:
    """h2 -> h3 etc, so section <h2> stays the top of each section's outline."""
    def sub(m):
        lvl = min(6, int(m.group(2)) + by)
        return f"<{m.group(1)}h{lvl}>"
    return re.sub(r"<(/?)h([1-6])>", sub, html_str)


def strip_h1(html_str: str) -> str:
    return re.sub(r"^\s*<h1>.*?</h1>", "", html_str, count=1, flags=re.S).strip()


def section(name: str) -> str:
    return demote(strip_h1(render(name)))


def parse_profile():
    raw = (CONTENT / "profile.md").read_text(encoding="utf-8")
    name = re.search(r"^#\s+(.*)", raw, re.M).group(1).strip()

    photo_m = re.search(r"!\[([^\]]*)\]\(([^)]+)\)", raw)
    photo, photo_alt = (photo_m.group(2), photo_m.group(1)) if photo_m else ("", "")

    # remove image syntax before harvesting links, or the alt text becomes a link
    body = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", raw)

    email_m = re.search(r"\(mailto:([^)?]+)", body)
    email = email_m.group(1) if email_m else CONTACT_EMAIL

    links = [
        (t, html.escape(u, quote=True))          # escape & in query strings
        for t, u in re.findall(r"\[([^\]]+)\]\((https?://[^)]+)\)", body)
    ]
    return {
        "name": name,
        "photo": photo,
        "photo_alt": photo_alt or name,
        "email": email,
        "links": links,
    }


def parse_publications():
    """-> [(year, [entry_html, ...]), ...], newest first."""
    raw = (CONTENT / "publications.md").read_text(encoding="utf-8")
    body = re.sub(r"^#\s+Publications\s*$", "", raw, count=1, flags=re.M)
    chunks = re.split(r"^##\s+(\d{4})\s*$", body, flags=re.M)[1:]

    years = []
    for year, block in zip(chunks[0::2], chunks[1::2]):
        entries = []
        for item in re.split(r"^-\s+", block.strip(), flags=re.M):
            item = item.strip()
            if not item:
                continue
            MD.reset()
            # Keep the markdown output intact (some entries carry a nested
            # "also published in:" list). Unwrapping the <p> broke those, so we
            # leave the block structure alone and handle spacing in CSS.
            entries.append(MD.convert(item).strip())
        years.append((year, entries))
    return years


PMID_RE = re.compile(r"pubmed\.ncbi\.nlm\.nih\.gov/(\d+)")
TITLE_RE = re.compile(r"<strong>(.*?)</strong>", re.S)
HREF_RE = re.compile(r'href="([^"]+)"')
# A "citation" link: an <a> whose immediate child is the bold title (<strong>)
# or, in a sub-entry, the italic journal name (<em>). Bracket links to protocols
# and preprints are plain <a> tags and are intentionally not matched.
CITE_LINK_RE = re.compile(r'<a\b[^>]*href="([^"]+)"[^>]*>\s*<(?:strong|em)\b', re.I)
# A DOI sitting inside an article URL, e.g. .../doi/10.1177/1049731513512374
DOI_IN_URL_RE = re.compile(r"(10\.\d{4,9}/[^\s\"'<>)&#]+)")


def load_doi_overrides():
    """content/dois.tsv: URL <TAB> DOI, for articles whose URL hides the DOI."""
    path = CONTENT / "dois.tsv"
    out = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "\t" not in line:
            continue
        url, doi = line.split("\t", 1)
        out[html.unescape(url.strip())] = doi.strip()
    return out


DOI_OVERRIDES = load_doi_overrides()

# A DOI written out in the prose, e.g. "DOI: 10.1093/bjsw/bct129"
DOI_IN_TEXT_RE = re.compile(r"\b(?:doi:?\s*)(10\.\d{4,9}/[^\s<,;)\"']+)", re.I)


def load_csl_extra():
    """
    content/csl-extra.json - hand-written CSL for items with no PMID and no DOI
    (NICE monographs, book chapters, the PCORI report). Without these there is
    nothing for PubMed or Crossref to look up, so no download button.
    """
    path = CONTENT / "csl-extra.json"
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


CSL_EXTRA = load_csl_extra()


def load_pdf_extra():
    """
    content/csl-extra.json "_pdf": {record key: direct full-text URL} for
    hand-written records (no PMID/DOI), which generate_pub_stats.py cannot
    resolve. Each URL must return a real PDF (`check_publications.py --online`
    checks the %PDF- magic number). Kept out of the CSL records so citation exports are
    unchanged.
    """
    path = CONTENT / "csl-extra.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8")).get("_pdf", {})


PDF_EXTRA = load_pdf_extra()


def entry_meta(entry_html: str):
    """
    Return (pmid, doi, extra_key, title).

    Identifier precedence:
      1. PMID          - PubMed-indexed articles (badges + NCBI citation export)
      2. DOI           - from content/dois.tsv, from the article URL, or written
                         out in the prose ("DOI: 10.1093/...")
      3. extra_key     - a hand-written CSL record in content/csl-extra.json,
                         keyed by URL or by exact title. No badges (there is
                         nothing to look up), but citation download still works.
    """
    pmid_m = PMID_RE.search(entry_html)
    pmid = pmid_m.group(1) if pmid_m else ""

    # Only the article's own links count as identifiers - the title link (which
    # wraps <strong>) and, for sub-entries, the journal link (which wraps <em>).
    # Supplementary bracket links like "[Published protocol]" or "[Preprint]"
    # are plain <a> tags and are deliberately excluded, so a citation download
    # never points at a protocol instead of the paper. A title with no link
    # (e.g. an in-press paper) yields no citation link, hence no download.
    cite_urls = [html.unescape(u) for u in CITE_LINK_RE.findall(entry_html)]
    text = html.unescape(re.sub(r"<[^>]+>", " ", entry_html))

    doi = ""
    if not pmid:
        for u in cite_urls:
            if u in DOI_OVERRIDES:
                doi = DOI_OVERRIDES[u]
                break
        if not doi:
            for u in cite_urls:
                m = DOI_IN_URL_RE.search(u)
                if m:
                    doi = m.group(1).rstrip(".,;/")
                    break
        if not doi:
            m = DOI_IN_TEXT_RE.search(text)
            if m:
                doi = m.group(1).rstrip(".,;/")

    title_m = TITLE_RE.search(entry_html)
    title = re.sub(r"<[^>]+>", "", title_m.group(1)).strip() if title_m else ""

    extra = ""
    if not pmid and not doi:
        for u in cite_urls:
            if u in CSL_EXTRA:
                extra = u
                break
        if not extra and title in CSL_EXTRA:
            extra = title

    return pmid, doi, extra, title


ICON_DOWNLOAD = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
    '<path d="M12 3v11"/><path d="m7.5 10 4.5 4.5 4.5-4.5"/><path d="M4.5 20h15"/>'
    "</svg>"
)


CITE_FORMATS = [
    ("ris", "RIS"),          # Zotero, Mendeley, EndNote, Papers - the safe default
    ("bib", "BibTeX"),       # LaTeX, Zotero, JabRef
    ("enw", "EndNote"),      # EndNote's own tagged format
    ("csl", "CSL-JSON"),     # Zotero's native format; also pandoc
    ("txt", "Plain text (AMA)"),  # formatted references to paste, not to import
]


def cite_menu(bulk: bool = False) -> str:
    label = "Download selected citations" if bulk else "Download citation"
    visible = "Download" if bulk else "Cite"
    return (
        '<summary title="{0}" aria-label="{0}">{1}'
        '<span class="btn-label">{3}</span></summary>'
        '<div class="cite-menu" role="group" aria-label="Citation format">'
        "{2}</div>"
    ).format(
        label,
        ICON_DOWNLOAD,
        "".join(
            f'<button type="button" data-fmt="{f}">{t}</button>'
            for f, t in CITE_FORMATS
        ),
        visible,
    )


def ident_attr(pmid: str, doi: str, extra: str = "") -> str:
    """The data-* attribute the front-end uses to identify a record."""
    if pmid:
        return f'data-pmid="{pmid}"'
    if doi:
        return f'data-doi="{html.escape(doi, quote=True)}"'
    if extra:
        return f'data-csl="{html.escape(extra, quote=True)}"'
    return ""


def select_checkbox(key: str) -> str:
    """
    Selects this citation for the "Download selected citations" button in the
    Publications toolbar (desktop only - see .pub-select in the CSS and the
    selection/download JS). Carries the same identifier the old per-article
    Cite button did. An article with no identifier at all still gets an empty
    cell, to keep the column aligned.
    """
    if not key:
        return '<span class="cite-dl-empty"></span>'
    return f'<input type="checkbox" class="pub-select" {key} aria-label="Select this citation">'


ICON_PDF = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
    '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/>'
    '<path d="M14 3v5h5"/><path d="M9 13h6"/><path d="M9 17h4"/>'
    "</svg>"
)


TITLE_WORDS_IN_FILENAME = 6


def pdf_filename(year: str, entry_html: str, title: str) -> str:
    """
    A consistent suggested download filename, minus its extension: first
    author (or "First-author_et_al" when there's more than one), year, first
    few words of the title. E.g. "Mayo-Wilson_2023_Harms_were_detected_but_not"
    - the client script appends ".pdf" or ".docx" once it knows which one was
    actually resolved (see oa_button()).

    Browsers only honor an <a download="..."> filename for same-origin/blob
    resources - for the cross-origin publisher PDFs this site links to, most
    browsers ignore it and just use whatever name the server sends. This is
    set anyway (harmless where ignored, useful on any host that does respect
    it) rather than reintroducing a fetch-as-blob step, which behaved
    inconsistently depending on each host's CORS policy.
    """
    # Usually the author list sits between the title and the italicised
    # journal name. A few entries (institutional-author reports with no
    # journal, e.g. a National Academies report) have no <em> at all, so
    # fall back to everything after the title.
    author_segment_m = (re.search(r"</a>(.*?)<em>", entry_html, re.S)
                         or re.search(r"</strong>(.*?)<em>", entry_html, re.S)
                         or re.search(r"</a>(.*)", entry_html, re.S)
                         or re.search(r"</strong>(.*)", entry_html, re.S))
    authors_text = author_segment_m.group(1) if author_segment_m else ""
    authors_text = re.sub(r"<[^>]+>", "", authors_text)
    authors_text = re.sub(r"\([^)]*\)", "", authors_text)
    authors_text = html.unescape(authors_text).strip(" .,")
    # An institutional author ("National Academies of Sciences, Engineering,
    # and Medicine. 2024. Washington, DC: ...") reads as several comma-split
    # "authors" once the sentence continues past the org name - cut it off
    # at the first standalone year or "Washington"-style place name instead.
    authors_text = re.split(r"\b(?:19|20)\d{2}\b|\bWashington\b", authors_text)[0].strip(" .,")

    author_tokens = [a.strip() for a in re.split(r",| and ", authors_text) if a.strip()]
    first_author = author_tokens[0] if author_tokens else ""
    name_parts = first_author.split()
    surname = " ".join(name_parts[:-1]) if len(name_parts) > 1 else first_author
    surname = re.sub(r"[^A-Za-z\-]", "", surname) or "article"
    suffix = "_et_al" if len(author_tokens) > 1 else ""

    title_words = re.findall(r"[A-Za-z0-9]+", title)[:TITLE_WORDS_IN_FILENAME]
    title_part = "_".join(title_words) if title_words else "untitled"

    return f"{surname}{suffix}_{year}_{title_part}"


def oa_button(key: str, filename_base: str = "") -> str:
    """
    Open-access full text. Resolved on demand from docs/pub-stats.json (or a
    live per-article fallback for anything added since the last daily run) -
    which indexes only legally free copies. Starts hidden and stays hidden if
    no free copy exists - so the icon appearing is itself the signal that
    there is something to read.

    The suggested download filename is computed here at build time (author,
    year, title words - see pdf_filename()) but its *extension* isn't known
    until resolution happens, since the best available copy is occasionally a
    Word-doc preprint rather than a PDF (see generate_pub_stats.py). So this
    only carries the extension-less base via data-name; the client script
    appends ".pdf" or ".docx" and sets the real download attribute once it
    knows which one it resolved to.

    target="_blank" so the click behavior is always the same regardless of
    whether the host's CORS policy would allow fetching it as a blob - it
    always opens in a new tab, rather than downloading on some hosts and
    merely opening on others.
    """
    if key and "data-csl" in key:
        m = re.search(r'data-csl="([^"]*)"', key)
        pdf = PDF_EXTRA.get(html.unescape(m.group(1))) if m else None
        if pdf:
            return (
                f'<a class="oa-pdf oa-static" href="{html.escape(pdf, quote=True)}" target="_blank" '
                f'rel="noopener noreferrer" title="Open free full text in a new tab" '
                f'aria-label="Open free full text in a new tab">{ICON_PDF}</a>'
            )
    if not key or "data-csl" in key:
        return '<span class="oa-empty"></span>'
    name_attr = f' data-name="{html.escape(filename_base, quote=True)}"' if filename_base else ""
    return (
        f'<a class="oa-pdf" {key} href="#" target="_blank" rel="noopener noreferrer"{name_attr} '
        f'title="Open free full text in a new tab" aria-label="Open free full text in a new tab" '
        f'hidden>{ICON_PDF}</a>'
    )


NESTED_LI_RE = re.compile(r"(<li>)(.*?)(</li>)", re.S)


def nested_badges(frag: str, year: str) -> str:
    """
    Some entries carry a sub-list: "This article was published simultaneously
    in: <journal A>, <journal B>". Each of those is a separate indexed article
    with its own PMID/DOI, so each gets its own pair of badges - rendered as
    compact rectangles rather than donuts so they sit inline in a list item.
    """
    if "<ul>" not in frag:
        return frag

    def one(m):
        open_tag, inner, close_tag = m.groups()
        # Sub-entries are full citations too, in the same "title, hard break,
        # authors" markdown as a parent article; strip that break the same way.
        # A loose list wraps each <li>'s content in its own <p> preceded by a
        # newline, so the leading whitespace has to go before the ^<p> anchor
        # in title_on_own_line can match.
        inner = title_on_own_line(inner.lstrip())
        pmid, doi, extra, _t = entry_meta(inner)
        inner = open_science_badges(inner)
        if not (pmid or doi or extra):
            return m.group(0)

        key = ident_attr(pmid, doi, extra)
        badge_key = ident_attr(pmid, doi, "")   # badges need a real identifier
        filename = pdf_filename(year, inner, _t)

        badges = ['<span class="metrics">']
        for kind in ("dim", "alt"):
            badges.append('<span class="slot">')
            if badge_key and kind == "dim":
                badges.append(
                    f'<span class="__dimensions_badge_embed__ dim-lazy" {badge_key} '
                    'data-style="small_circle" data-legend="hover" '
                    'data-hide-zero-citations="true"></span>'
                )
            elif badge_key:
                badges.append(
                    f'<span class="altmetric-lazy" data-badge-type="donut" '
                    'data-badge-popover="right" data-hide-no-mentions="true" '
                    f'data-link-target="_blank" {badge_key}></span>'
                )
            badges.append("</span>")
        badges.append("</span>")

        return (
            '<li class="subpub">'
            + '<span class="cite-col">' + oa_button(key, filename) + select_checkbox(key) + "</span>"
            + '<div class="pub-text">' + inner.rstrip() + "</div>"
            + "".join(badges)
            + close_tag
        )

    return NESTED_LI_RE.sub(one, frag)


def title_on_own_line(frag: str) -> str:
    """
    The scraped markdown put a hard line break after the title inconsistently.
    Drop any <br> that immediately follows the title link; CSS then renders the
    title as a block, so the author list always starts on the next line.
    """
    return re.sub(
        r"(^<p>\s*(?:<a\b[^>]*>.*?</a>|<strong>.*?</strong>)[^<]*?)\s*<br\s*/?>\s*",
        r"\1",
        frag,
        count=1,
        flags=re.S,
    )


# --- Open-science badges (Evan, 2026-11-19: icon set A, labelled badges under
# the citation, one badge per archive) --------------------------------------
# The trailing bracket group after a citation - "[Published protocol; Preprint
# on MetaArXiv; OSF archive includes data and code]" - becomes a row of
# labelled badges under the citation. Links that are not a protocol, preprint,
# data, code or materials (e.g. "Updates previous version") stay as text.
# A link whose text says "commentary" or "editorial" becomes a Commentary badge
# (Evan, 2026-12-25: editorials and invited commentaries published with a
# paper; speech-bubble icon, label "Commentary", the editorial's authors and
# title as hover text).
# Symbols for protocol, data and materials are Academicons 1.9.5
# (preregistered, open-data, open-materials; SIL Open Font Licence 1.1), which
# follow the Center for Open Science badges. Preprint and code are drawn here to
# match the site's other line icons.
OS_SYMBOLS = {
    "protocol": ("0 0 512 512", 'fill="currentColor"', 'm 255.96701,7.9999992 c -14.42056,0 -28.9134,3.1667198 -39.84197,9.5105508 L 69.402174,102.20596 c -21.954611,12.67476 -39.899208,43.75438 -39.899208,69.08441 v 169.41924 c 0,25.33653 17.944597,56.42568 39.899208,69.0939 L 216.12504,494.51788 C 227.05361,500.84232 241.54645,504 255.96701,504 c 14.48556,0 28.97013,-3.15768 39.89917,-9.48212 l 146.7224,-84.71437 c 21.92213,-12.66822 39.90845,-43.75737 39.90845,-69.0939 V 171.29037 c 0,-25.33003 -17.98632,-56.40965 -39.90845,-69.08441 L 295.86618,17.51055 C 284.93714,11.166719 270.45257,7.9999992 255.96701,7.9999992 Z M 355.1558,152.37339 c 4.22726,0 8.45019,1.60138 11.65118,4.81215 l 17.84669,17.82761 c 6.402,6.42793 6.402,16.93826 0,23.3597 L 228.22149,354.82393 c -6.46654,6.41499 -16.93871,6.41499 -23.34074,0 l -68.94211,-68.91386 c -6.40202,-6.41497 -5.044,-18.2773 0,-23.34073 l 17.85586,-17.82761 c 6.40202,-6.42793 16.9387,-6.42793 23.34073,0 l 27.74552,27.72655 c 6.40203,6.415 16.8742,6.415 23.34074,0 L 343.45702,157.18554 c 3.23307,-3.21072 7.47102,-4.81215 11.69878,-4.81215 z'),
    "data": ("0 0 512 512", 'fill="currentColor"', 'M 255.99349,8.0446377 C 223.80996,6.8710755 198.88846,29.106812 171.90108,43.078975 135.19601,64.83668 97.398702,84.909644 61.424592,107.79531 c -23.529448,19.12486 -34.340913,49.89944 -31.869027,79.61823 0.136467,52.69231 -0.273926,105.39637 0.206898,158.08127 3.046554,31.90013 25.166618,58.97257 53.630746,72.31691 45.693451,26.22554 91.119371,52.93874 136.981251,78.85735 29.15402,13.29373 63.66608,7.7032 89.45702,-10.28262 45.55933,-26.46403 91.40188,-52.46098 136.78286,-79.21917 26.10444,-18.58601 38.49713,-51.27731 35.81722,-82.60095 -0.13644,-52.69193 0.27402,-105.39561 -0.20674,-158.08014 C 479.17554,134.58854 457.05921,107.51038 428.59249,94.170602 382.89744,67.950466 337.46312,41.255709 291.60404,15.334368 280.50454,10.177688 268.1747,8.0789301 255.99349,8.0446377 Z M 227.29819,140.73479 c 19.13338,0 38.26677,0 57.40015,0 0,76.83994 0,153.67988 0,230.51981 -19.13338,0 -38.26677,0 -57.40015,0 0,-76.83993 0,-153.67987 0,-230.51981 z m 72.23096,50.17436 c 19.12396,0 38.2479,0 57.37188,0 0,60.11515 0,120.2303 0,180.34545 -19.12398,0 -38.24792,0 -57.37188,0 0,-60.11515 0,-120.2303 0,-180.34545 z m -144.45251,94.07924 c 19.13025,0 38.26049,0 57.39074,0 0,28.7554 0,57.51081 0,86.26621 -19.13025,0 -38.26049,0 -57.39074,0 0,-28.7554 0,-57.51081 0,-86.26621 z'),
    "materials": ("0 0 512 512", 'fill="currentColor"', 'm 255.99051,7.9999992 c -14.45957,0 -28.91558,3.1667158 -39.88958,9.5105468 L 69.397238,102.20596 C 47.455739,114.88072 29.50769,145.96034 29.50769,171.29036 v 169.41925 c 0,25.33653 17.948049,56.42568 39.889548,69.0939 l 146.703692,84.71437 c 10.974,6.32444 25.4365,9.48212 39.88958,9.48212 14.46596,0 28.92849,-3.15768 39.88953,-9.48212 l 146.72261,-84.71437 c 21.9352,-12.66822 39.88966,-43.75737 39.88966,-69.0939 V 171.29036 c 0,-25.33002 -17.95446,-56.40964 -39.88966,-69.0844 L 295.88952,17.510546 c -10.974,-6.343831 -25.43305,-9.5105468 -39.89901,-9.5105468 z m -58.05822,145.7374608 58.06766,22.86711 58.09612,-22.86711 100.07901,40.79892 -58.06755,22.85762 V 317.49208 L 255.99995,358.27204 155.90196,317.49208 V 217.394 L 97.815363,194.53638 Z M 155.90196,217.394 255.99995,258.16451 356.10753,217.394 255.99995,176.60457 Z'),
    "preprint": ("0 0 24 24", 'fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"',
                 '<path d="M12 21H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h7l5 5v3"/><path d="M14 3v5h5"/>'
                 '<circle cx="17" cy="17" r="4"/><path d="M17 15.2V17l1.2 1"/>'),
    "commentary": ("0 0 24 24", 'fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"',
                  '<path d="M20.5 11.5a8 8 0 0 1-11.7 7.1L3.5 20l1.4-4.9A8 8 0 1 1 20.5 11.5z"/>'
                  '<path d="M8.5 10h7"/><path d="M8.5 13.5h4.5"/>'),
    "code": ("0 0 24 24", 'fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"',
             '<path d="m8 7-5 5 5 5"/><path d="m16 7 5 5-5 5"/><path d="m13.5 4.5-3 15"/>'),
}


def os_sprite() -> str:
    syms = "".join(
        f'<symbol id="os-{k}" viewBox="{vb}" {attrs}>'
        + (body if body.startswith("<") else f'<path d="{body}"/>')
        + "</symbol>"
        for k, (vb, attrs, body) in OS_SYMBOLS.items()
    )
    return f'<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false">{syms}</svg>'


OS_GROUP_RE = re.compile(r"\s*\[([^\[\]]*<a\b[^\[\]]*)\](?=\s*</p>)")
OS_A_RE = re.compile(r"<a\b[^>]*>(.*?)</a>", re.S)
OS_ORDER = ["protocol", "preprint", "data", "code", "materials", "commentary"]


def _os_kinds(text: str):
    t = html.unescape(re.sub(r"<[^>]+>", "", text)).lower()
    found = set()
    if "protocol" in t:
        found.add("protocol")
    if "preprint" in t:
        found.add("preprint")
    if re.search(r"\bdata\b", t):
        found.add("data")
    if re.search(r"\bcode\b", t):
        found.add("code")
    if "material" in t:
        found.add("materials")
    if "editorial" in t or "commentary" in t:
        found.add("commentary")
    return found


def _os_plain(s: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", s)).split())


def open_science_badges(frag: str) -> str:
    """Turn the citation's trailing bracket group into a badge row (see above)."""
    m = OS_GROUP_RE.search(frag)
    if not m:
        return frag
    badges, leftover = [], []
    for seg in re.split(r";\s*(?![^<]*</a>)", m.group(1)):
        links = list(OS_A_RE.finditer(seg))
        if not links:
            continue
        prefix = seg[: links[0].start()]
        for a in links:
            kinds = _os_kinds(a.group(1)) or _os_kinds(prefix)
            if not kinds:
                leftover.append(a.group(0))
                continue
            data_kinds = [k for k in ("data", "code", "materials") if k in kinds]
            kind = ("commentary" if "commentary" in kinds else "protocol" if "protocol" in kinds
                    else "preprint" if "preprint" in kinds else data_kinds[0])
            label = " & ".join(k.capitalize() if i == 0 else k for i, k in enumerate(data_kinds)) \
                if kind not in ("protocol", "preprint", "commentary") else kind.capitalize()
            # A link title in the markdown, [short](url "longer wording"), is
            # the hover text's wording; otherwise the link text is.
            t_m = re.search(r'title="([^"]*)"', a.group(0))
            words = t_m.group(1) if t_m else a.group(1)
            tip = _os_plain(prefix + words) if prefix.strip() else _os_plain(words)
            badges.append({"kind": kind, "label": label, "tip": tip,
                           "a": a.group(0), "text": _os_plain(a.group(1))})
    if not badges:
        return frag
    labels = [b["label"] for b in badges]
    for b in badges:  # two badges with the same label: add each one's own link text
        if labels.count(b["label"]) > 1:
            if _os_kinds(b["text"]):
                b["label"] = b["text"][:1].upper() + b["text"][1:]
            else:
                b["label"] = f'{b["label"]} ({b["text"]})'
    badges.sort(key=lambda b: OS_ORDER.index(b["kind"]))
    row = []
    for b in badges:
        href = re.search(r'href="([^"]+)"', b["a"]).group(1)
        tip = html.escape(html.unescape(b["tip"]), quote=True)
        row.append(
            f'<a class="os-badge os-{b["kind"]}" href="{href}" title="{tip}">'
            f'<svg aria-hidden="true" focusable="false"><use href="#os-{b["kind"]}"/></svg>'
            f'<span>{html.escape(b["label"])}</span></a>'
        )
    keep = f' [{"; ".join(leftover)}]' if leftover else ""
    frag = frag[: m.start()] + keep + frag[m.end():]
    end = frag.index("</p>", m.start() + len(keep)) + len("</p>")
    return frag[:end] + '<div class="os-badges">' + "".join(row) + "</div>" + frag[end:]



def publications_html(years):
    out = [os_sprite()]
    for year, entries in years:
        out.append(f'<section class="year-block" data-year="{year}" '
                   f'aria-labelledby="y{year}">')
        out.append(f'<h3 class="year" id="y{year}">{year}</h3>')
        out.append('<ul class="pubs">')
        for e in entries:
            # Identify the parent article from its own paragraph only - the
            # "also published in" sub-list has its own PMIDs and must not be
            # mistaken for the parent's.
            primary = re.sub(r"<ul>.*?</ul>", "", e, flags=re.S)
            pmid, doi, extra, _title = entry_meta(primary)

            e = title_on_own_line(e)
            # The parent's own badges come from its own paragraph only; each
            # simultaneous-publication sub-entry gets its own (nested_badges).
            cut = e.find("<ul>")
            e = open_science_badges(e) if cut < 0 else open_science_badges(e[:cut]) + e[cut:]
            e = nested_badges(e, year)

            # Two fixed slots, so the donuts line up down the page whether or
            # not either badge has anything to show.
            key = ident_attr(pmid, doi, extra)
            badge_key = ident_attr(pmid, doi, "")
            filename = pdf_filename(year, primary, _title)

            metrics = ['<div class="metrics">']

            # Slot 1 - Dimensions citation donut. Hides itself at zero.
            metrics.append('<span class="slot">')
            if badge_key:
                metrics.append(
                    f'<span class="__dimensions_badge_embed__ dim-lazy" {badge_key} '
                    f'data-style="small_circle" data-legend="hover" '
                    f'data-hide-zero-citations="true"></span>'
                )
            metrics.append("</span>")

            # Slot 2 - Altmetric attention donut. Hides itself at zero.
            metrics.append('<span class="slot">')
            if badge_key:
                metrics.append(
                    f'<span class="altmetric-lazy" data-badge-type="donut" '
                    f'data-badge-popover="right" data-hide-no-mentions="true" '
                    f'data-link-target="_blank" {badge_key}></span>'
                )
            metrics.append("</span>")
            metrics.append("</div>")

            out.append(
                '<li class="pub">'
                + '<span class="cite-col">' + oa_button(key, filename) + select_checkbox(key) + "</span>"
                + f'<div class="pub-text">{e}</div>'
                + "".join(metrics)
                + "</li>"
            )
        out.append("</ul></section>")
    return "\n".join(out)


EXT_LINK_RE = re.compile(r'<a\s+(?![^>]*\btarget=)([^>]*href="https?://[^"]*"[^>]*)>')


def open_links_in_new_tab(page: str) -> str:
    """Every outbound link opens in a new tab; in-page anchors and mailto don't."""
    return EXT_LINK_RE.sub(
        lambda m: f'<a target="_blank" rel="noopener noreferrer" {m.group(1)}>',
        page,
    )


def profile_links_html(p):
    """UNC on its own line; PubMed | ORCID | Scholar on the next; email last."""
    if not p["links"]:
        return ""
    first = p["links"][0]
    rest = p["links"][1:]
    lines = [f'<a href="{first[1]}">{first[0]}</a>']
    if rest:
        def anchor(t, u):
            # Tag the OpenAlex link so its href upgrades to the canonical author
            # page once the API responds (falls back to the works search).
            extra = ' id="oa-profile"' if "openalex.org" in u else ""
            return f'<a{extra} href="{u}">{t}</a>'
        lines.append(
            '<span class="sep-list">'
            + '<span class="sep" aria-hidden="true">|</span>'.join(
                anchor(t, u) for t, u in rest
            )
            + "</span>"
        )
    lines.append(f'<a href="mailto:{p["email"]}">{p["email"]}</a>')
    return "".join(f'<p class="plink">{l}</p>' for l in lines)


# --------------------------------------------------------------------------
# template
# --------------------------------------------------------------------------

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{name}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="https://{domain}/">
<meta name="theme-color" content="#ffffff" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0d1521" media="(prefers-color-scheme: dark)">
<meta property="og:title" content="{name}">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="profile">
<meta property="og:url" content="https://{domain}/">
<meta property="og:image" content="https://{domain}/{photo}">
<meta name="twitter:card" content="summary">

<script type="application/ld+json">
{{
  "@context": "https://schema.org",
  "@type": "Person",
  "name": "Evan Mayo-Wilson",
  "url": "https://{domain}/",
  "email": "mailto:{email}",
  "jobTitle": "Associate Professor of Epidemiology",
  "affiliation": {{
    "@type": "Organization",
    "name": "UNC Gillings School of Global Public Health"
  }},
  "sameAs": [
    "https://orcid.org/0000-0001-6126-2459",
    "{scholar}"
  ]
}}
</script>

<!-- Set the theme before first paint so there is no flash of the wrong colours. -->
<script>
  (function () {{
    try {{
      var t = localStorage.getItem("theme");
      if (t === "light" || t === "dark") {{
        document.documentElement.setAttribute("data-theme", t);
      }}
    }} catch (e) {{}}
  }})();
</script>

<style>
  /* ---- UNC palette -------------------------------------------------------
     Carolina Blue  #4B9CD3   Navy  #13294B   Basin Slate  #4F758B
     Carolina Blue on white is only ~2.4:1, so it is never used for body text
     or links - it is an accent (rules, focus rings, hover). All text/link
     colours below meet WCAG 2.2 AA (>=4.5:1) in both themes.
  --------------------------------------------------------------------------- */
  :root {{
    --carolina:  #4b9cd3;
    --navy:      #13294b;

    --bg:        #ffffff;
    --surface:   #f4f6f9;
    --text:      #23282f;   /* 13.5:1 on white */
    --muted:     #5b6570;   /*  5.4:1 on white */
    --faint:     #737d88;   /*  4.6:1 on white */
    --heading:   #13294b;   /* UNC Navy */
    --link:      #14568c;   /*  6.0:1 on white */
    --link-hover:#0e3f68;
    --rule:      #e2e6eb;
    --rule-2:    #cfd6de;
    --accent:    #4b9cd3;
    --focus:     #14568c;
    /* Altmetric serves its donut as an image with the score painted in near-
       black. It can't be restyled, so in dark mode we put a light disc behind
       it instead. In light mode there is nothing to fix. */
    --badge-backdrop: transparent;

    --serif: "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, "Times New Roman", serif;
    --sans:  -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;

    /* Width grows with the window: 1180px (the old fixed width) up to 1640px on
       large monitors (Evan, 2026-11-19; 1480px looked a little narrow). */
    --maxw: clamp(1180px, 86vw, 1640px);
    --gutter: clamp(1.125rem, 4vw, 3rem);
  }}

  @media (prefers-color-scheme: dark) {{
    :root:not([data-theme="light"]) {{
      --bg:        #0d1521;
      --surface:   #17223200;
      --surface:   #172232;
      --text:      #e7ecf2;   /* 14.6:1 on --bg */
      --muted:     #a7b2c0;   /*  7.6:1 */
      --faint:     #8b97a6;   /*  5.5:1 */
      --heading:   #ffffff;
      --link:      #7cbdea;   /*  8.3:1 */
      --link-hover:#a8d5f5;
      --rule:      #26334a;
      --rule-2:    #35455f;
      --accent:    #4b9cd3;
      --focus:     #7cbdea;
      --badge-backdrop: #eaeef4;
    }}
  }}
  :root[data-theme="dark"] {{
    --bg:        #0d1521;
    --surface:   #172232;
    --text:      #e7ecf2;
    --muted:     #a7b2c0;
    --faint:     #8b97a6;
    --heading:   #ffffff;
    --link:      #7cbdea;
    --link-hover:#a8d5f5;
    --rule:      #26334a;
    --rule-2:    #35455f;
    --accent:    #4b9cd3;
    --focus:     #7cbdea;
    --badge-backdrop: #eaeef4;
  }}

  @media (prefers-contrast: more) {{
    :root {{ --muted: var(--text); --faint: var(--text); --rule: var(--rule-2); }}
  }}

  *, *::before, *::after {{ box-sizing: border-box; }}

  html {{ scroll-behavior: smooth; -webkit-text-size-adjust: 100%;
    /* Type grows a little above 1440px wide (16px -> 18px by ~2350px), so lines
       stay a readable length as the column widens. Media queries are unaffected. */
    font-size: clamp(100%, calc(100% + (100vw - 1440px) * 0.0022), 112.5%); }}
  @media (prefers-reduced-motion: reduce) {{
    html {{ scroll-behavior: auto; }}
    *, *::before, *::after {{
      animation-duration: .001ms !important; animation-iteration-count: 1 !important;
      transition-duration: .001ms !important;
    }}
  }}

  body {{
    margin: 0;
    font-family: var(--sans);
    font-size: 1.0625rem;          /* 17px base for prose (bio, research, etc.) */
    line-height: 1.6;
    color: var(--text);
    background: var(--bg);
    -webkit-font-smoothing: antialiased;
  }}

  a {{ color: var(--link); text-decoration: none; }}
  a:hover {{ color: var(--link-hover); text-decoration: underline; }}
  /* Visible, high-contrast focus ring - keyboard users must be able to see it. */
  a:focus-visible, button:focus-visible, input:focus-visible,
  select:focus-visible, [tabindex]:focus-visible {{
    outline: 3px solid var(--focus);
    outline-offset: 2px;
    border-radius: 4px;
  }}

  img {{ max-width: 100%; height: auto; }}

  .sr-only {{
    position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px;
    overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap;
  }}
  .skip {{
    position: absolute; left: 50%; transform: translate(-50%, -140%);
    z-index: 100; background: var(--bg); color: var(--link);
    border: 2px solid var(--focus); border-radius: 0 0 6px 6px;
    padding: .65rem 1.25rem; font-weight: 600;
  }}
  .skip:focus {{ transform: translate(-50%, 0); }}

  .shell {{ max-width: var(--maxw); margin: 0 auto; padding-inline: var(--gutter); }}

  /* ---- nav --------------------------------------------------------------- */
  .topbar {{
    position: sticky; top: 0; z-index: 30;
    background: color-mix(in srgb, var(--bg) 90%, transparent);
    -webkit-backdrop-filter: saturate(180%) blur(10px);
    backdrop-filter: saturate(180%) blur(10px);
    border-bottom: 1px solid var(--rule);
  }}
  @supports not (background: color-mix(in srgb, red 50%, blue)) {{
    .topbar {{ background: var(--bg); }}
  }}
  .topbar .shell {{
    display: flex; align-items: center; gap: .35rem;
    min-height: 3.25rem;
  }}
  .navlink {{
    color: var(--muted); font-size: .9375rem;
    padding: .6rem .7rem; border-radius: 6px; line-height: 1;
  }}
  .navlink:hover {{ color: var(--text); background: var(--surface); text-decoration: none; }}
  .navlink:first-of-type {{ margin-left: calc(-1 * .7rem); }}
  .spacer {{ margin-left: auto; }}
  /* Mobile-only lightweight section nav (see the media query below); the
     topbar handles this on desktop instead. */
  .mobilenav {{ display: none; }}
  #theme {{
    display: inline-flex; align-items: center; justify-content: center;
    width: 2.75rem; height: 2.75rem;           /* 44px touch target */
    background: none; border: 1px solid var(--rule); border-radius: 8px;
    color: var(--muted); cursor: pointer;
  }}
  #theme:hover {{ color: var(--text); border-color: var(--rule-2); background: var(--surface); }}
  #theme svg {{ width: 1.15rem; height: 1.15rem; }}
  :root[data-theme="dark"] #theme .i-sun,  .i-sun  {{ display: none; }}
  :root[data-theme="dark"] #theme .i-moon {{ display: block; }}
  .i-moon {{ display: block; }}
  @media (prefers-color-scheme: dark) {{
    :root:not([data-theme="light"]) .i-moon {{ display: none; }}
    :root:not([data-theme="light"]) .i-sun  {{ display: block; }}
  }}
  :root[data-theme="dark"] .i-moon {{ display: none; }}
  :root[data-theme="dark"] .i-sun  {{ display: block; }}
  :root[data-theme="light"] .i-moon {{ display: block; }}
  :root[data-theme="light"] .i-sun  {{ display: none; }}

  /* ---- hero -------------------------------------------------------------- */
  /* Grid with named areas, so the photo can span the name+body rows on
     desktop but sit only beside the name on mobile (see the media query
     below) without touching the markup. */
  .hero {{
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    grid-template-areas: "side name" "side body";
    align-items: start;
    column-gap: clamp(1.5rem, 4vw, 2.75rem);
    padding: clamp(2.5rem, 6vw, 4.5rem) 0 clamp(1rem, 2vw, 1.5rem);
  }}
  /* Left column: square photo with the profile links under it (Evan,
     2026-11-11), so the photo keeps its shape however long the bio is. */
  .hero-side {{ grid-area: side; width: clamp(190px, 20vw, 290px); }}
  .hero-photo img {{
    width: 100%; aspect-ratio: 1 / 1; object-fit: cover; object-position: center top;
    border-radius: 10px; display: block;
    background: var(--surface);
  }}
  /* Mobile-only tight face crop (see the media query below for sizing).
     Hidden on desktop, which uses the full chest-up .hero-photo instead. */
  .hero-photo-mobile {{ display: none; }}
  h1 {{
    grid-area: name;
    font-family: var(--serif); font-weight: 600;
    font-size: clamp(1.9rem, 4.2vw, 2.6rem); line-height: 1.12;
    letter-spacing: -.01em; color: var(--heading);
    margin: 0 0 .85rem;
  }}
  .hero-body {{ grid-area: body; min-width: 0; }}
  .bio {{ font-size: 1.0625rem; color: var(--text); }}
  .bio p {{ margin: 0 0 .7rem; }}
  .plinks {{ padding-top: 1rem; }}
  /* Under the photo: one link per line, no separators. */
  .plinks a {{ white-space: nowrap; }}
  .plinks .plink {{ font-size: .875rem; line-height: 1.45; margin: 0 0 .3rem; }}
  .plinks .sep-list {{ display: flex; flex-direction: column; align-items: flex-start; gap: .3rem; }}
  .plinks a {{ display: block; width: fit-content; }}
  .plinks .sep-list .sep {{ display: none; }}

  /* ---- author-level metrics (Google Scholar + OpenAlex) ------------------ */
  /* One line - "Google Scholar: ...   OpenAlex: ..." - gap but no divider
     glyph. #metrics-sep is empty and just carries the gap; it stays hidden
     until OpenAlex has actually loaded (see the OpenAlex fetch script), so
     there's no dangling double-space before then. */
  .author-metrics {{
    margin: 0 0 .9rem; line-height: 1.6;
    font-size: 1.0625rem;   /* ~17px floor for this UI text, see CLAUDE.md */
  }}
  .author-metrics .sep {{ margin: 0 .6rem; color: var(--rule-2); }}
  /* Source name is a hotlink, styled like an article title (bold + blue,
     see .pub-text a) rather than the plain heading-colored label it used
     to be. */
  .metric-src {{
    font-weight: 650; white-space: nowrap;
    color: var(--link); text-decoration: none;
  }}
  .metric-src:hover {{ color: var(--link-hover); text-decoration: underline; }}
  .metric-nums {{ color: var(--muted); font-variant-numeric: tabular-nums; }}
  .metric-nums:not(:empty)::before {{ content: ": "; }}
  .plink {{ margin: 0 0 .2rem; font-size: .9375rem; line-height: 1.55; }}
  .plink a {{ text-decoration: underline; text-underline-offset: 2px;
              text-decoration-color: var(--rule-2); }}
  .plink a:hover {{ text-decoration-color: currentColor; }}
  .sep {{ margin: 0 .5rem; color: var(--faint); }}

  /* ---- sections ---------------------------------------------------------- */
  /* Direct children only (Research / Teaching / Service / Publications). The
     per-year <section class="year-block"> elements are grandchildren and must
     NOT inherit this large top padding - that was the real reason the space
     before each year heading stayed big despite the h3.year margin. */
  main > section {{ padding-top: clamp(2.5rem, 5vw, 3.75rem); scroll-margin-top: 4.5rem; }}
  h2 {{
    font-family: var(--serif); font-weight: 600; color: var(--heading);
    font-size: clamp(1.45rem, 2.6vw, 1.75rem); letter-spacing: -.01em;
    margin: 0 0 1.25rem; padding-bottom: .5rem;
    border-bottom: 2px solid var(--accent);
  }}
  /* Section sub-headings ("Current grants", "Previous support", year headings)
     are navy, like every other heading - light blue is reserved for hyperlinks. */
  h3 {{
    font-size: .8125rem; font-weight: 700; letter-spacing: .1em;
    text-transform: uppercase; color: var(--heading);
    margin: 1.75rem 0 .75rem;
  }}
  h4 {{ font-size: 1rem; font-weight: 650; color: var(--heading); margin: 1.1rem 0 .25rem; }}
  main p {{ margin: 0 0 .6rem; }}
  main ul {{ margin: .5rem 0 0; padding-left: 1.25rem; }}
  main li {{ margin-bottom: .45rem; }}
  main li ul {{ margin-top: .45rem; }}
  #research h4 {{ margin-top: 1.35rem; }}
  #research h4 + p {{ color: var(--muted); }}
  /* Every section runs the full content width, same as the publication list. */

  /* ---- publications ------------------------------------------------------ */
  /* The whole list lives in its own bounded, internally-scrolling box, so
     browsing decades of publications doesn't mean endlessly scrolling the
     whole page. The year-jump nav is pinned (sticky) to the top of that box,
     so it stays visible no matter how far down the list you've scrolled. */
  .pub-scroll {{
    max-height: 70vh;
    overflow-y: auto;
    overflow-x: hidden;      /* only .yearnav itself scrolls sideways */
    overscroll-behavior: contain;
    border: 1px solid var(--rule-2);
    border-radius: 10px;
    padding: 0 1.1rem 1rem;
  }}

  /* Plain text links, not buttons. Wraps onto as many rows as it needs. */
  .yearnav {{
    position: sticky; top: 0; z-index: 5;
    font-size: .875rem; font-variant-numeric: tabular-nums;
    color: var(--faint); line-height: 1.9;
    margin: 0 -1.1rem; padding: .85rem 1.1rem .5rem;
    background: var(--bg);
    border-bottom: 1px solid var(--rule);
  }}
  .yearnav a {{ color: var(--link); }}
  .yearnav a:hover {{ color: var(--link-hover); text-decoration: underline; }}
  .yearnav .sep {{ margin: 0 .3rem; color: var(--rule-2); }}
  /* Scroll-spy: the years whose publications are on screen in the box are
     underlined (set by the script after the main one). */
  .yearnav a.in-view {{ text-decoration: underline; text-underline-offset: .2em;
    text-decoration-thickness: 2px; }}

  h3.year {{
    font-size: .8125rem; margin: .45rem 0 .35rem;
    padding-bottom: .35rem; border-bottom: 1px solid var(--rule);
    /* Clears the sticky year-jump bar at the top of .pub-scroll, so jumping
       to a year lands ON the heading rather than scrolling it up under it. */
    scroll-margin-top: 3.2rem;
  }}
  /* A little breathing room between the sticky year-jump nav and the first
     heading. */
  .year-block:first-child h3.year {{ margin-top: .9rem; }}
  ul.pubs {{ list-style: none; margin: 0; padding: 0; }}

  /* Mobile: one long flowing list instead of a bounded scroll box. There's
     no room for a year-jump strip at this width, and a nested scroller on
     top of the page's own scroll is an awkward combination on a touch
     screen, so both are switched off here. */
  @media (max-width: 47.99rem) {{
    .pub-scroll {{
      max-height: none; overflow: visible;
      border: 0; border-radius: 0; padding: 0;
    }}
    .yearnav {{ display: none; }}
    h3.year {{ scroll-margin-top: 4.5rem; }}  /* clears the page's own sticky topbar */
  }}

  /* Grid, not flex: the metrics column is a fixed track, so every citation
     block is exactly the same width and the icons line up down the page. */
  /* Cite/PDF buttons | citation | badges */
  li.pub {{
    display: grid;
    grid-template-columns: 3.4rem minmax(0, 1fr) 8rem;
    align-items: start; column-gap: 0;
    margin: 0; padding: .6rem 0; border-radius: 8px;
    font-size: 1rem; line-height: 1.35;   /* publications stay at 16px */
    color: var(--text);           /* authors + journal read as body text */
  }}

  .pub-text {{
    min-width: 0;
    padding-left: .9rem;
    padding-right: 2.25rem;       /* breathing room after the citation */
  }}
  .pub-text p {{ margin: 0; }}
  .pub-text ul {{ margin-top: .4rem; }}
  /* "This article was published simultaneously in:" gets the same air as the
     gap between articles, and is indented to line up with the sub-citations
     below it (the sub-entry text sits 1.5rem further in than the parent text). */
  li.pub > .pub-text > p + p {{ margin-top: 1.2rem; margin-left: 1.5rem; }}
  .pub-text ul {{ padding-left: 1.1rem; }}
  .pub-text ul li {{ margin-bottom: .2rem; }}
  .pub-text strong {{ font-weight: 650; }}
  /* Open-science links (protocol, preprint, data, code, materials): one extra
     row of text under the citation, icon + label, no pill, 90% size (Evan, 2026-11-29). */
  .os-badges {{ display: flex; flex-wrap: wrap; gap: .1rem 1.1rem; margin-top: .25rem; }}
  .os-badge {{ display: inline-flex; align-items: center; gap: .3rem; font-size: .9em; color: var(--link); text-decoration: none; }}
  .os-badge:hover span, .os-badge:focus-visible span {{ text-decoration: underline; }}
  .os-badge svg {{ width: 1em; height: 1em; flex: none; }}
  .pub-text em {{ color: inherit; }}
  /* Every hyperlink in a citation - title, PMID, protocol - is blue. */
  .pub-text a {{ color: var(--link); text-decoration: none; }}
  .pub-text a:hover {{ color: var(--link-hover); text-decoration: underline; }}
  /* Article title is a block, so the authors always begin on the next line -
     whether the title is a link or (for a few book chapters) plain bold. This
     applies to parent articles and to the full sub-entry citations inside a
     "published simultaneously in" list, which are formatted the same way.
     A sub-entry list with only one item renders "tight" (no wrapping <p>),
     so both the p:first-child and the bare > a:first-child shapes are
     covered here. */
  li.pub > .pub-text > p:first-child > a:first-child,
  li.pub > .pub-text > p:first-child > strong:first-child,
  li.subpub > .pub-text > p:first-child > a:first-child,
  li.subpub > .pub-text > p:first-child > strong:first-child,
  li.subpub > .pub-text > a:first-child,
  li.subpub > .pub-text > strong:first-child {{
    display: block; margin-bottom: .1rem;
  }}

  /* Two fixed-width slots. A badge that hides itself (zero citations, zero
     Altmetric mentions) leaves its slot standing, so the donuts on every other
     row stay in the same two columns. */
  .metrics {{
    display: grid; grid-template-columns: 3.25rem 3.25rem;
    align-items: center; column-gap: 1rem; min-height: 2.4rem;
  }}
  .slot {{
    display: flex; align-items: center; justify-content: center;
    min-width: 3.25rem; min-height: 2.4rem; line-height: 0;
  }}
  /* Both vendors inject their own markup; keep it inside its slot. */
  .slot > * {{ margin: 0 !important; }}

  /* Dark mode: the Altmetric donut's score is painted into the image in near-
     black, which vanishes on a dark background. Give the image a light disc to
     sit on. The donut's coloured ring is unaffected. */
  .altmetric-embed img,
  .altmetric-embed a img {{
    background: var(--badge-backdrop);
    border-radius: 50%;
  }}

  /* "Also published in" sub-entries get their own donuts, aligned to the same
     two columns as the parent article. The sub-list is pulled out to the right
     edge of the row (negative margin = metrics track + gap) so its metrics
     column lands exactly under the parent's. */
  /* The sub-list is pulled back out to the full row width - left edge and right
     edge both - so a sub-entry's buttons and donuts land in exactly the same
     columns as a parent article's. Only the citation TEXT is indented, which is
     what actually signals "this is a sub-entry". */
  .pub-text ul {{
    list-style: none;
    padding-left: 0;
    margin-left: -4.3rem;                             /* 3.4rem col + .9rem pad */
    margin-right: calc(-1 * (8rem + 2.25rem));        /* metrics col + gap */
  }}
  li.subpub {{
    display: grid;
    grid-template-columns: 3.4rem minmax(0, 1fr) 8rem;
    align-items: start; column-gap: 0;
    padding: .6rem 0;           /* same rhythm as the gap between articles */
  }}
  li.subpub:last-child {{ padding-bottom: 0; }}
  li.subpub > .metrics {{ min-height: 2rem; }}
  li.subpub > .pub-text {{
    padding-left: 2.4rem;       /* .9rem base + 1.5rem indent */
    padding-right: 2.25rem;
  }}
  /* Sub-entries are full citations: the title (a:first-child, handled above)
     is a block, and every other link - authors' none, journal none, the PMID -
     stays inline on the citation line that follows. */
  li.subpub > .pub-text p {{ margin: 0; display: block; }}
  li.subpub > .pub-text a {{ display: inline; }}

  @media (max-width: 47.99rem) {{
    /* No bullets - indent matches the "published simultaneously in" intro
       line just above the list (li.pub > .pub-text > p + p, margin-left
       1.5rem), so sub-entries line up with it rather than the article text. */
    .pub-text ul {{
      list-style: none; padding-left: 0;
      margin-left: 1.5rem; margin-right: 0;
    }}
    li.subpub {{ display: block; }}
    li.subpub > .pub-text {{ padding: 0; }}
  }}

  /* ---- citation / PDF buttons -------------------------------------------- */
  /* Left column: PDF (open-access full text, icon-only) then the selection
     checkbox, same square footprint, so both stay in perfect alignment down
     the page. Every row reserves both slots - .oa-empty (no OA copy is even
     possible, e.g. a hand-written csl-extra record) and .oa-pdf[hidden]
     (Unpaywall hasn't resolved yet, or found nothing) both keep their slot's
     width rather than collapsing, so a checkbox is never pulled out of column
     just because the article next to it has no PDF button. */
  .cite-col {{
    display: flex; flex-direction: row; align-items: center; justify-content: center;
    width: 3.4rem; flex: none; gap: .2rem;
  }}
  /* The toolbar's "Select all" is the one exception: no PDF slot beside it,
     so it isn't centered in a fixed-width column like the per-article rows -
     it just sits flush with the box border below, full stop. */
  .cite-col-select-all {{
    width: auto; justify-content: flex-start;
  }}
  .oa-pdf, .oa-empty {{
    display: inline-flex; align-items: center; justify-content: center;
    width: 1.5rem; height: 1.5rem; flex: none;
  }}
  .oa-pdf {{
    border: 1px solid var(--rule-2); border-radius: 6px;
    background: var(--bg); color: var(--muted);
    cursor: pointer;
  }}
  .oa-pdf svg {{ width: .95rem; height: .95rem; flex: none; }}
  .btn-label {{ letter-spacing: .01em; }}

  /* Light Carolina Blue fill with a white page icon on hover, matching the
     checked-checkbox fill just to its right. */
  .oa-pdf:hover {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
  /* Still hidden visually until Unpaywall resolves (or forever, if it finds
     nothing) - but keeps its box in the layout instead of collapsing it, per
     .oa-pdf's own width/height above. Needs !important to beat the global
     "[hidden], .hidden" display:none utility rule below. */
  .oa-pdf[hidden] {{ display: inline-flex !important; visibility: hidden; pointer-events: none; }}

  .cite-dl {{ position: relative; }}
  .cite-dl summary {{
    display: inline-flex; align-items: center; justify-content: center;
    gap: .35rem; padding: .4rem .7rem; min-height: 1.9rem;
    border-radius: 6px;
    background: var(--bg); color: var(--muted);
    font-size: 1.0625rem; font-weight: 400; line-height: 1;
    cursor: pointer; white-space: nowrap; list-style: none;
  }}
  .cite-dl summary svg {{ width: .95rem; height: .95rem; flex: none; }}
  .cite-dl summary::-webkit-details-marker {{ display: none; }}
  .cite-dl summary::marker {{ content: ""; }}
  .cite-dl summary:hover {{ color: var(--link); }}
  .cite-dl[open] summary {{ color: var(--link); }}

  .cite-menu {{
    position: absolute; top: 2rem; left: 0; z-index: 15;
    display: flex; flex-direction: column; min-width: 7rem;
    background: var(--bg); border: 1px solid var(--rule-2);
    border-radius: 8px; padding: .25rem;
    box-shadow: 0 6px 20px rgba(0, 0, 0, .12);
  }}
  /* Flipped up by JS when the list lives inside .pub-scroll and opening
     downward would run the menu past the bottom of that bounded box. */
  .cite-dl.open-up .cite-menu {{ top: auto; bottom: 100%; margin-bottom: .35rem; }}
  .cite-menu button {{
    font: inherit; font-size: .8125rem; text-align: left;
    background: none; border: 0; border-radius: 5px; cursor: pointer;
    color: var(--text); padding: .45rem .55rem; min-height: 2rem;
  }}
  .cite-menu button:hover {{ background: var(--surface); color: var(--link); }}
  .cite-menu button[disabled] {{ opacity: .55; cursor: default; }}

  /* "Download selected citations" bulk button, immediately right of the
     "Select all" label - see .pub-toolbar-row. */
  .cite-all .cite-menu {{ top: 2.4rem; left: auto; right: 0; }}  /* open leftwards */
  .cite-all .cite-menu button {{ min-width: 8.5rem; }}
  .cite-all.open-up .cite-menu {{ top: auto; bottom: 100%; margin-bottom: .35rem; }}

  /* Toolbar above the scrollable box, all on one row: select-all + "Download
     selected citations" on the left, Year/Citations sort pushed to the right
     (aligned with the box border below it). Desktop only, like the
     checkboxes it controls - see the media query below. */
  .pub-toolbar {{
    /* Flush with the box border on both sides - "Select all" on the left,
       the sort toggle's "Citations" button on the right - full stop, no
       inset to match anything below. */
    padding: 0 0 .6rem;
    border-bottom: 1px solid var(--rule);
    margin-bottom: .5rem;
    font-size: 1.0625rem;   /* ~17px floor for this UI text, see CLAUDE.md */
    color: var(--muted);
  }}
  /* Three columns - left group, search, right group - so the search box is
     centered on the row's true midpoint regardless of how wide the left and
     right groups are, rather than merely sitting in whatever gap is left
     over between two flex-packed ends. */
  .pub-toolbar-row {{ display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: .6rem; }}
  .toolbar-left {{ display: flex; align-items: center; gap: .6rem; }}
  .toolbar-right {{ display: flex; justify-content: flex-end; }}
  .pub-toolbar-label {{ cursor: pointer; }}
  .pub-search {{
    font: inherit; font-size: 1.0625rem; min-height: 1.9rem;
    width: 26rem; max-width: 100%; min-width: 0;
    justify-self: center;
    padding: .3rem .8rem;
    border: 1px solid var(--rule-2); border-radius: 6px;
    background: var(--bg); color: var(--text);
  }}
  .pub-search::placeholder {{ color: var(--faint); }}
  .pub-search:hover {{ border-color: var(--accent); }}
  /* No native "clear" X in Firefox/older WebKit; harmless where unsupported. */
  .pub-search::-webkit-search-cancel-button {{ cursor: pointer; }}
  .sort-toggle {{ display: flex; align-items: center; gap: .5rem; }}
  .sort-toggle-label {{ color: var(--faint); }}
  .sort-btn {{
    display: inline-flex; align-items: center; justify-content: center;
    min-height: 1.9rem;
    font: inherit; font-size: 1.0625rem; font-weight: 400; line-height: 1;
    background: var(--bg); border: none; border-radius: 6px;
    color: var(--muted); padding: .4rem .75rem; cursor: pointer;
  }}
  .sort-btn:hover {{ color: var(--text); background: var(--surface); }}
  /* Active sort mode - light UNC Carolina Blue fill, matching the checked
     checkbox below. */
  .sort-btn[aria-pressed="true"] {{
    background: var(--accent); color: #fff;
  }}

  /* Open square when unchecked (not a solid block); UNC Carolina Blue fill
     with a white checkmark when checked. Same size as the PDF button next to
     it (see .oa-pdf), so the two stay aligned down the column. An article
     with no identifier at all (rare - .cite-dl-empty) gets a same-size blank
     slot instead of a checkbox, so its neighbors don't shift out of column. */
  .pub-select, .cite-dl-empty {{
    width: 1.5rem; height: 1.5rem; flex: none;
    display: inline-grid; place-content: center;
  }}
  .pub-select {{
    appearance: none; -webkit-appearance: none;
    margin: 0; cursor: pointer;
    border: 1.5px solid var(--rule-2); border-radius: 4px;
    background: var(--bg);
  }}
  .pub-select:hover {{ border-color: var(--accent); }}
  .pub-select:checked {{ background: var(--accent); border-color: var(--accent); }}
  .pub-select:checked::before {{
    content: "";
    width: .3rem; height: .6rem;
    border: solid #fff; border-width: 0 .17rem .17rem 0;
    transform: rotate(40deg) translate(-1px, -1px);
  }}

  /* Desktop only, like the badges. Hide the whole left column (checkbox AND PDF). */
  @media (max-width: 47.99rem) {{
    .cite-col, .cite-dl, .cite-dl-empty, .pub-toolbar {{ display: none; }}
  }}

  /* Badges are desktop-only - see the loader script. Reclaim the column so a
     phone gets the full width for the citation itself. */
  @media (max-width: 47.99rem) {{
    .metrics {{ display: none; }}
  }}
  .altmetric-lazy {{ line-height: 0; }}
  .altmetric-embed {{ line-height: 0; }}

  [hidden], .hidden {{ display: none !important; }}

  /* ---- footer ------------------------------------------------------------ */
  footer {{
    margin-top: clamp(3rem, 7vw, 5rem);
    border-top: 1px solid var(--rule);
    padding: 1.25rem 0 3rem;
    font-size: .875rem; color: var(--faint);
  }}

  /* ---- responsive --------------------------------------------------------- */
  @media (max-width: 46rem) {{
    /* The topbar's nav links are hidden and the theme toggle is gone (mobile
       always just follows the system's light/dark setting), leaving nothing
       in the bar - so the bar itself goes too. .mobilenav below replaces it
       with something lighter-weight. */
    .topbar {{ display: none; }}
    .mobilenav {{
      display: block;
      position: sticky; top: 0; z-index: 20;
      font-size: .875rem; color: var(--faint);
      padding: .85rem var(--gutter);
      margin: 0 calc(-1 * var(--gutter));
      background: color-mix(in srgb, var(--bg) 90%, transparent);
      -webkit-backdrop-filter: saturate(180%) blur(10px);
      backdrop-filter: saturate(180%) blur(10px);
      border-bottom: 1px solid var(--rule);
    }}
    @supports not (background: color-mix(in srgb, red 50%, blue)) {{
      .mobilenav {{ background: var(--bg); }}
    }}
    .mobilenav a {{ color: var(--link); }}
    .mobilenav a:hover {{ color: var(--link-hover); text-decoration: underline; }}
    .mobilenav .sep {{ margin: 0 .35rem; color: var(--rule-2); }}
    /* Full chest-up photo is desktop-only; mobile gets a separate,
       already-cropped-to-face image instead (images/Square_Headshot_Mobile.png). */
    .hero-photo {{ display: none; }}
    .hero-side {{ display: contents; }}
    .plinks {{ grid-area: links; padding-top: 0; }}
    /* Full width on phones: back to one "A | B | C | D" line. */
    .plinks .sep-list {{ display: inline; }}
    .plinks a {{ display: inline; }}
    .plinks .sep-list .sep {{ display: inline; }}
    .hero-photo-mobile {{
      display: block; grid-area: photo;
      width: 60px; height: 60px;         /* no taller than the 2-line name */
      border-radius: 8px; overflow: hidden;
      background: var(--surface);
    }}
    .hero-photo-mobile img {{
      width: 100%; height: 100%; object-fit: cover; object-position: center top;
    }}
    .hero {{
      grid-template-columns: auto 1fr;
      grid-template-areas: "photo name" "links links" "body body";
      align-items: center;
      row-gap: 1rem; column-gap: .85rem;
    }}
    h1 {{ margin: 0; }}
    li.pub {{ grid-template-columns: minmax(0, 1fr); row-gap: .5rem; }}
    .pub-text {{ padding-left: 0; padding-right: 0; }}
    /* Only Google Scholar under "Publications" on mobile - OpenAlex is
       desktop-only extra detail. */
    #oa-row, #metrics-sep {{ display: none; }}
  }}

  /* ---- print --------------------------------------------------------------- */
  @media print {{
    .topbar, .metrics, .skip {{ display: none !important; }}
    li.pub {{ grid-template-columns: minmax(0, 1fr); }}
    body {{ color: #000; background: #fff; font-size: 10.5pt; }}
    a {{ color: #000; text-decoration: underline; }}
    li.pub {{ page-break-inside: avoid; }}
  }}
</style>
</head>
<body id="top">

<a class="skip" href="#main">Skip to content</a>

<header class="topbar">
  <nav class="shell" aria-label="Sections">
    <a class="navlink" href="#top">Research</a>
    <a class="navlink" href="#teaching">Teaching</a>
    <a class="navlink" href="#service">Service</a>
    <a class="navlink" href="#publications">Publications</a>
    <a class="navlink" href="cv/" target="_blank" rel="noopener">CV</a>
    <span class="spacer"></span>
    <button id="theme" type="button" aria-pressed="false"
            aria-label="Switch to dark theme" title="Switch theme">
      <svg class="i-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor"
           stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"
           aria-hidden="true" focusable="false">
        <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>
      </svg>
      <svg class="i-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor"
           stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"
           aria-hidden="true" focusable="false">
        <circle cx="12" cy="12" r="4.2"/>
        <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>
      </svg>
    </button>
  </nav>
</header>

<main id="main" class="shell">

  <nav class="mobilenav" aria-label="Sections">
    <a href="#top">Research</a><span class="sep" aria-hidden="true">·</span><a href="#teaching">Teaching</a><span class="sep" aria-hidden="true">·</span><a href="#service">Service</a><span class="sep" aria-hidden="true">·</span><a href="#publications">Publications</a><span class="sep" aria-hidden="true">·</span><a href="cv/" target="_blank" rel="noopener">CV</a>
  </nav>

  <div class="hero">
    <div class="hero-side">
      <div class="hero-photo">
        <img src="{photo}" alt="{photo_alt}" width="600" height="600" fetchpriority="high">
      </div>
      <div class="plinks">{links}</div>
    </div>
    <div class="hero-photo-mobile">
      <img src="{mobile_photo}" alt="{photo_alt}" width="1724" height="1724">
    </div>
    <h1>{name}</h1>
    <div class="hero-body">
      <div class="bio">{bio}</div>
    </div>
  </div>

  <section id="research" aria-labelledby="h-research">
    <h2 id="h-research">Research</h2>
    {research}
  </section>

  <section id="teaching" aria-labelledby="h-teaching">
    <h2 id="h-teaching">Teaching</h2>
    {teaching}
  </section>

  <section id="service" aria-labelledby="h-service">
    <h2 id="h-service">Service</h2>
    {service}
  </section>

  <script type="application/json" id="csl-extra">{cslextra}</script>

  <section id="publications" aria-labelledby="h-publications">
    <h2 id="h-publications">Publications</h2>

    <!-- Citation summaries. Google Scholar comes from the committed
         scholar-stats.json (refreshed by the scheduled GitHub Action);
         OpenAlex is fetched live. Each hides until its data is available.
         The source name is a hotlink to the profile, styled like an article
         title (see .metric-src). -->
    <p class="author-metrics">
      <span class="metric-row" id="gs-row">
        <a class="metric-src" href="{scholar}">Google Scholar</a><span class="metric-nums" id="gs-line"></span>
      </span><span class="sep" id="metrics-sep" aria-hidden="true" hidden></span><span class="metric-row" id="oa-row" hidden>
        <a class="metric-src" id="oa-profile-pub" href="{openalex_works}">OpenAlex</a><span class="metric-nums" id="stat-line"></span>
      </span>
    </p>

    <div class="pub-toolbar">
      <div class="pub-toolbar-row">
        <div class="toolbar-left">
          <span class="cite-col cite-col-select-all"><input type="checkbox" class="pub-select" id="pub-select-all" aria-label="Select all citations"></span>
          <label class="pub-toolbar-label" for="pub-select-all">Select all</label>
          <details class="cite-dl cite-all">{citemenu_all}</details>
        </div>
        <input type="search" class="pub-search" id="pub-search"
               placeholder="Search year, author, title, journal…"
               aria-label="Search publications (supports AND, OR, NOT, and &quot;quoted phrases&quot;)"
               autocomplete="off">
        <div class="toolbar-right">
          <span class="sort-toggle" role="group" aria-label="Sort publications by">
            <span class="sort-toggle-label">Sort:</span>
            <button type="button" class="sort-btn" data-sort="year" aria-pressed="true">Year</button>
            <button type="button" class="sort-btn" data-sort="citations" aria-pressed="false">Citations</button>
          </span>
        </div>
      </div>
    </div>

    <div class="pub-scroll">
      <nav class="yearnav" aria-label="Jump to a publication year">
        {yearnav}
      </nav>
      <div id="publist">{publications}</div>
    </div>
  </section>

</main>

<footer class="shell">
  <span>Updated {updated}</span>
</footer>

<script>
/* ------------------------------------------------------------------ theme */
(function () {{
  var btn  = document.getElementById("theme"),
      root = document.documentElement;

  function current() {{
    var set = root.getAttribute("data-theme");
    if (set) return set;
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }}
  function sync() {{
    var dark = current() === "dark";
    btn.setAttribute("aria-pressed", String(dark));
    btn.setAttribute("aria-label", dark ? "Switch to light theme" : "Switch to dark theme");
  }}
  btn.addEventListener("click", function () {{
    var next = current() === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
    try {{ localStorage.setItem("theme", next); }} catch (e) {{}}
    sync();
  }});
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", sync);
  sync();
}})();

/* -------------------------------------------- author-level metrics (OpenAlex)
   Exactly ONE request, and at most one per 24 hours per visitor.

   The whole result is written to localStorage with a timestamp. On any reload
   inside that window we render straight from the cache and make no network
   call at all - which is what stops OpenAlex from throttling a page that gets
   refreshed repeatedly. A *failed* attempt is also stamped (with a shorter
   backoff), so a rejected request is not retried on the very next reload.
---------------------------------------------------------------------------- */
(function () {{
  var KEY      = "oa-author-v5",
      TTL      = 24 * 60 * 60 * 1000,   // success: refresh at most once a day
      BACKOFF  = 6 * 60 * 60 * 1000,    // failure: don't try again for 6 hours
      ORCID    = "{orcid}",
      box      = document.getElementById("oa-row"),
      lineEl   = document.getElementById("stat-line");

  if (!box || !window.fetch) return;

  // A result is only worth showing - or caching - if it actually has numbers in
  // it. OpenAlex can answer 200 OK with an empty author record, and the old code
  // happily rendered and cached that, which is why the line read all zeros and
  // then stayed that way: the zeros were sitting in localStorage.
  function valid(s) {{
    return !!s && s.cites > 0 && s.h > 0;
  }}

  function render(s) {{
    if (!valid(s)) return;
    lineEl.textContent =
      s.cites.toLocaleString() + " citations \\u00b7 h-index " + s.h +
      " \\u00b7 i10-index " + s.i10;
    // Upgrade the OpenAlex profile link(s) to the canonical author page
    // (e.g. https://openalex.org/A5012345678) once we know the id; the
    // static fallback is a works search by ORCID.
    if (s.id) {{
      ["oa-profile", "oa-profile-pub"].forEach(function (id) {{
        var link = document.getElementById(id);
        if (link) link.href = s.id;
      }});
    }}
    box.hidden = false;
    var sep = document.getElementById("metrics-sep");
    if (sep) sep.hidden = false;
  }}

  var store;
  try {{ store = JSON.parse(localStorage.getItem(KEY) || "null"); }} catch (e) {{}}

  if (store && store.ts) {{
    var age = Date.now() - store.ts;
    if (valid(store.s) && age < TTL) {{ render(store.s); return; }}  // fresh: no call
    if (!valid(store.s) && age < BACKOFF) return;                    // recently failed
    if (valid(store.s)) render(store.s);   // stale but usable - show, then refresh
  }}

  function remember(s) {{
    // Never cache an empty result as if it were a real one.
    var payload = valid(s) ? s : null;
    try {{
      localStorage.setItem(KEY, JSON.stringify({{ ts: Date.now(), s: payload }}));
    }} catch (e) {{}}
  }}

  function stats(a) {{
    var st = (a && a.summary_stats) || {{}};
    return {{
      id:    a && a.id,
      cites: a && a.cited_by_count,
      h:     st.h_index,
      i10:   st.i10_index
    }};
  }}

  function get(url) {{
    return fetch(url + "&mailto=" + encodeURIComponent("{email}"))
      .then(function (r) {{ if (!r.ok) throw 0; return r.json(); }});
  }}

  var BASE = "https://api.openalex.org/authors";

  // 1. Direct ORCID lookup. Usually enough.
  get(BASE + "/orcid:" + ORCID + "?")
    .then(function (a) {{
      var s = stats(a);
      if (valid(s)) return s;

      // 2. That record was empty. An ORCID can map to more than one OpenAlex
      //    author entity (a merged or stub duplicate). Search instead and take
      //    the entity with the most citations.
      return get(BASE + "?filter=orcid:" + ORCID + "&per-page=25")
        .then(function (d) {{
          var best = (d.results || []).reduce(function (acc, cur) {{
            return (!acc || (cur.cited_by_count || 0) > (acc.cited_by_count || 0))
              ? cur : acc;
          }}, null);
          return stats(best || {{}});
        }});
    }})
    .then(function (s) {{
      render(s);
      remember(s);   // a still-empty result is stored as a failure, not as zeros
    }})
    .catch(function () {{ remember(null); }});   // stamp the failure, back off
}})();

/* ------------------------------------------------ Google Scholar citations
   Google Scholar has no API, so - exactly as the al-folio Jekyll theme does -
   the number is produced out of band by a scheduled GitHub Action that scrapes
   the profile and commits scholar-stats.json. This page just reads that file
   (same-origin, no rate limit) and drops the count into the button. If the file
   is missing or the count is zero, the button still links to the profile.
---------------------------------------------------------------------------- */
(function () {{
  var row = document.getElementById("gs-row"),
      el  = document.getElementById("gs-line");
  if (!row || !el || !window.fetch) return;
  fetch("scholar-stats.json", {{ cache: "no-cache" }})
    .then(function (r) {{ if (!r.ok) throw 0; return r.json(); }})
    .then(function (d) {{
      if (!d || !(d.citations > 0)) return;
      var parts = [d.citations.toLocaleString() + " citations"];
      if (d.hindex)   parts.push("h-index " + d.hindex);
      if (d.i10index) parts.push("i10-index " + d.i10index);
      el.textContent = parts.join(" \\u00b7 ");
      row.hidden = false;
    }})
    .catch(function () {{}});
}})();

/* ------------------------------------------------------- download citation
   Formats are generated in the browser from CSL-JSON, so one fetch per article
   serves every format, and everything is cached for 30 days.

   Getting the CSL is the fiddly part, because the two obvious sources behave
   differently in a browser:

     * Crossref  - keyed on DOI. Sends CORS headers. Reliable.
     * NCBI ctxp - keyed on PMID. Does NOT reliably send CORS headers, which is
                   why the first version of this failed for every PubMed-indexed
                   article (i.e. most of them).

   So the chain is: try ctxp, and if the browser blocks it, fall back to NCBI
   E-utilities (which does send CORS) purely to translate PMID -> DOI, then go
   to Crossref. Every path ends in CSL-JSON.
---------------------------------------------------------------------------- */
(function () {{
  var CACHE = "csl-v2",
      TTL   = 30 * 24 * 60 * 60 * 1000,
      GAP   = 250;      // ms between sequential Crossref calls

  /* --- cache ------------------------------------------------------------- */

  function readCache() {{
    try {{ return JSON.parse(localStorage.getItem(CACHE) || "{{}}"); }}
    catch (e) {{ return {{}}; }}
  }}
  function writeCache(all) {{
    try {{ localStorage.setItem(CACHE, JSON.stringify(all)); }} catch (e) {{}}
  }}
  function cacheGet(id) {{
    var hit = readCache()[id];
    return (hit && (Date.now() - hit.ts) < TTL) ? hit.d : null;
  }}
  function cacheSet(map) {{
    var all = readCache();
    Object.keys(map).forEach(function (k) {{ all[k] = {{ ts: Date.now(), d: map[k] }}; }});
    writeCache(all);
  }}

  // Hand-written records for items with no PMID and no DOI (NICE monographs,
  // book chapters, the PCORI report). Baked into the page, so no fetch at all.
  var EXTRA = {{}};
  try {{
    EXTRA = JSON.parse(document.getElementById("csl-extra").textContent) || {{}};
  }} catch (e) {{}}

  // Pre-fetched CSL for every PMID/DOI in the publications list (see
  // generate_csl_cache.py). A hit here means zero network round-trips -
  // this is what makes "Cite" and "Download citations" feel instant instead
  // of waiting on NCBI/Crossref. Only genuinely new papers (added since the
  // cache was last generated) fall through to the live fetch below.
  var PRECACHE = null, precachePromise = null;
  function loadPrecache() {{
    if (precachePromise) return precachePromise;
    precachePromise = (window.fetch
      ? fetch("csl-cache.json", {{ cache: "force-cache" }})
          .then(function (r) {{ return r.ok ? r.json() : {{}}; }})
          .catch(function () {{ return {{}}; }})
      : Promise.resolve({{}})
    ).then(function (d) {{ return (PRECACHE = d || {{}}); }});
    return precachePromise;
  }}

  function idOf(it) {{
    if (it.pmid) return "pmid:" + it.pmid;
    if (it.doi)  return "doi:" + String(it.doi).toLowerCase();
    return "csl:" + it.csl;
  }}

  /* --- sources ----------------------------------------------------------- */

  function json(url) {{
    return fetch(url, {{ headers: {{ "Accept": "application/json" }} }})
      .then(function (r) {{ if (!r.ok) throw new Error(r.status); return r.json(); }});
  }}

  function ctxp(pmids) {{
    return json("https://api.ncbi.nlm.nih.gov/lit/ctxp/v1/pubmed/?format=csl&id=" +
                pmids.join(","))
      .then(function (d) {{ return [].concat(d).filter(Boolean); }});
  }}

  function pmidToDoi(pmids) {{
    return json("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi" +
                "?db=pubmed&retmode=json&id=" + pmids.join(","))
      .then(function (d) {{
        var res = (d && d.result) || {{}}, map = {{}};
        pmids.forEach(function (p) {{
          var ids = (res[p] && res[p].articleids) || [];
          for (var i = 0; i < ids.length; i++) {{
            if (ids[i].idtype === "doi" && ids[i].value) {{ map[p] = ids[i].value; break; }}
          }}
        }});
        return map;
      }});
  }}

  function crossref(doi) {{
    return json("https://api.crossref.org/works/" + encodeURIComponent(doi) +
                "/transform/application/vnd.citationstyles.csl+json");
  }}

  function chunk(a, n) {{
    var out = [];
    for (var i = 0; i < a.length; i += n) out.push(a.slice(i, i + n));
    return out;
  }}

  function sleep(ms) {{
    return new Promise(function (r) {{ setTimeout(r, ms); }});
  }}

  /*  items: [{{pmid, doi}}]  ->  Promise<{{id: cslObject}}>  */
  function getCSL(items, onProgress) {{
    return loadPrecache().then(function () {{ return getCSLAfterPrecache(items, onProgress); }});
  }}

  function getCSLAfterPrecache(items, onProgress) {{
    var found = {{}}, need = [];

    items.forEach(function (it) {{
      var id = idOf(it);
      if (it.csl && EXTRA[it.csl]) {{ found[id] = EXTRA[it.csl]; return; }}
      if (PRECACHE[id]) {{ found[id] = PRECACHE[id]; return; }}
      var hit = cacheGet(id);
      if (hit) found[id] = hit; else need.push(it);
    }});

    var done = items.length - need.length;
    function tick() {{ if (onProgress) onProgress(++done, items.length); }}

    if (!need.length) return Promise.resolve(found);

    var pmids = need.filter(function (i) {{ return i.pmid; }})
                    .map(function (i) {{ return i.pmid; }}),
        dois  = need.filter(function (i) {{ return !i.pmid && i.doi; }})
                    .map(function (i) {{ return i.doi; }});

    // Step 1: try NCBI's citation exporter in batches of 50.
    var step1 = pmids.length
      ? Promise.all(chunk(pmids, 50).map(ctxp))
          .then(function (groups) {{
            var got = {{}};
            groups.forEach(function (g) {{
              g.forEach(function (d) {{
                var pm = d && (d.PMID || d.pmid);
                if (pm && d.title) {{ got["pmid:" + pm] = d; }}
              }});
            }});
            // Anything ctxp didn't answer for still needs handling.
            var missing = pmids.filter(function (p) {{ return !got["pmid:" + p]; }});
            Object.keys(got).forEach(function (k) {{ found[k] = got[k]; tick(); }});
            return missing;
          }})
          .catch(function () {{ return pmids; }})   // CORS-blocked: all of them
      : Promise.resolve([]);

    // Step 2: whatever PubMed couldn't serve, translate PMID -> DOI and use
    //         Crossref instead.
    return step1
      .then(function (missing) {{
        if (!missing.length) return [];
        return Promise.all(chunk(missing, 100).map(pmidToDoi))
          .then(function (maps) {{
            var pairs = [];
            maps.forEach(function (m) {{
              Object.keys(m).forEach(function (p) {{
                pairs.push({{ id: "pmid:" + p, doi: m[p] }});
              }});
            }});
            return pairs;
          }})
          .catch(function () {{ return []; }});
      }})
      .then(function (pairs) {{
        dois.forEach(function (d) {{
          pairs.push({{ id: "doi:" + String(d).toLowerCase(), doi: d }});
        }});

        // Step 3: Crossref, sequentially and politely.
        return pairs.reduce(function (chain, p) {{
          return chain.then(function () {{
            return crossref(p.doi)
              .then(function (d) {{ if (d && d.title) found[p.id] = d; }})
              .catch(function () {{}})
              .then(function () {{ tick(); return sleep(GAP); }});
          }});
        }}, Promise.resolve());
      }})
      .then(function () {{
        cacheSet(found);
        return found;
      }});
  }}

  /* --- CSL-JSON -> output formats ---------------------------------------- */

  function first(v) {{ return Array.isArray(v) ? v[0] : v; }}

  function authors(d) {{
    return (d.author || []).map(function (a) {{
      if (a.literal) return a.literal;
      var fam = a.family || "", giv = a.given || "";
      return fam + (giv ? ", " + giv : "");
    }});
  }}
  function year(d) {{
    var p = d.issued && d.issued["date-parts"] && d.issued["date-parts"][0];
    return p && p[0] ? String(p[0]) : "";
  }}
  function journal(d) {{ return first(d["container-title"]) || ""; }}
  function titleOf(d) {{ return first(d.title) || ""; }}

  function toRIS(d) {{
    var L = ["TY  - JOUR"];
    authors(d).forEach(function (a) {{ L.push("AU  - " + a); }});
    if (titleOf(d)) L.push("TI  - " + titleOf(d));
    if (journal(d)) {{ L.push("JO  - " + journal(d)); L.push("T2  - " + journal(d)); }}
    if (year(d))    L.push("PY  - " + year(d));
    if (year(d))    L.push("DA  - " + year(d) + "///");
    if (d.volume)   L.push("VL  - " + d.volume);
    if (d.issue)    L.push("IS  - " + d.issue);
    if (d.page)     L.push("SP  - " + d.page);
    if (d.DOI)      L.push("DO  - " + d.DOI);
    if (d.PMID)     L.push("AN  - " + d.PMID);
    if (d.URL)      L.push("UR  - " + d.URL);
    L.push("ER  - ");
    L.push("");
    return L.join("\\r\\n");
  }}

  function toENW(d) {{
    var L = ["%0 Journal Article"];
    authors(d).forEach(function (a) {{ L.push("%A " + a); }});
    if (titleOf(d)) L.push("%T " + titleOf(d));
    if (journal(d)) L.push("%J " + journal(d));
    if (year(d))    L.push("%D " + year(d));
    if (d.volume)   L.push("%V " + d.volume);
    if (d.issue)    L.push("%N " + d.issue);
    if (d.page)     L.push("%P " + d.page);
    if (d.DOI)      L.push("%R " + d.DOI);
    if (d.PMID)     L.push("%M " + d.PMID);
    if (d.URL)      L.push("%U " + d.URL);
    L.push("");
    return L.join("\\r\\n");
  }}

  function bibKey(d) {{
    var a = (d.author && d.author[0] && (d.author[0].family || d.author[0].literal)) || "ref";
    return String(a).replace(/[^A-Za-z]/g, "") + (year(d) || "");
  }}
  function bibClean(s) {{ return String(s).replace(/[{{}}]/g, ""); }}

  function toBIB(d) {{
    var f = [];
    if (d.author && d.author.length)
      f.push("  author = {{" + bibClean(authors(d).join(" and ")) + "}}");
    if (titleOf(d)) f.push("  title = {{" + bibClean(titleOf(d)) + "}}");
    if (journal(d)) f.push("  journal = {{" + bibClean(journal(d)) + "}}");
    if (year(d))    f.push("  year = {{" + year(d) + "}}");
    if (d.volume)   f.push("  volume = {{" + d.volume + "}}");
    if (d.issue)    f.push("  number = {{" + d.issue + "}}");
    if (d.page)     f.push("  pages = {{" + bibClean(d.page) + "}}");
    if (d.DOI)      f.push("  doi = {{" + d.DOI + "}}");
    if (d.URL)      f.push("  url = {{" + d.URL + "}}");
    return "@article{{" + bibKey(d) + ",\\n" + f.join(",\\n") + "\\n}}\\n";
  }}

  function toCSL(d) {{ return JSON.stringify(d, null, 2) + "\\n"; }}

  /* AMA 11th edition, as a formatted reference rather than an importable record.
     Deliberately UNNUMBERED: a numbered list only makes sense in the order a
     manuscript cites them, and these are exported in the order they were selected. */
  function amaAuthors(d) {{
    var list = (d.author || []).map(function (a) {{
      if (a.literal) return a.literal;                       // corporate author, as given
      var fam = a.family || "";
      // AMA gives initials with no periods and no space: "Mayo-Wilson E", "Smith JA".
      var ini = (a.given || "").split(/[\\s.-]+/).filter(Boolean)
                  .map(function (t) {{ return t.charAt(0).toUpperCase(); }}).join("");
      return (fam + (ini ? " " + ini : "")).trim();
    }}).filter(Boolean);
    if (!list.length) return "";
    // AMA 11th: list the first three and then "et al" once there are more than six.
    if (list.length > 6) return list.slice(0, 3).join(", ") + ", et al";
    return list.join(", ");
  }}

  function toAMA(d) {{
    var out = "", au = amaAuthors(d), t = titleOf(d), j = journal(d), y = year(d);
    if (au) out += au + ". ";
    if (t)  out += t.replace(/\\.\\s*$/, "") + ". ";
    if (j)  out += j + ". ";
    if (y) {{
      out += y;
      if (d.volume) out += ";" + d.volume;
      if (d.issue)  out += "(" + d.issue + ")";
      if (d.page)   out += ":" + d.page;
      out += ".";
    }}
    if (d.DOI) out += " doi:" + d.DOI;
    return out.replace(/\\s+/g, " ").trim() + "\\n";
  }}

  var FORMATS = {{
    ris: {{ ext: "ris",  join: "",   make: toRIS,
           wrap: null,  label: "RIS" }},
    bib: {{ ext: "bib",  join: "\\n", make: toBIB,  wrap: null,  label: "BibTeX" }},
    enw: {{ ext: "enw",  join: "\\r\\n", make: toENW, wrap: null, label: "EndNote" }},
    csl: {{ ext: "json", join: null, make: toCSL,  wrap: "json", label: "CSL-JSON" }},
    txt: {{ ext: "txt",  join: "\\n", make: toAMA,  wrap: null,  label: "Plain text (AMA)" }}
  }};

  /* --- download ----------------------------------------------------------- */

  function save(text, name) {{
    // text/plain is what every browser handles predictably; the extension is
    // what Zotero / EndNote / Mendeley actually key off.
    var blob = new Blob([text], {{ type: "text/plain;charset=utf-8" }}),
        url  = URL.createObjectURL(blob),
        a    = document.createElement("a");
    a.href = url;
    a.download = name;
    a.style.display = "none";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () {{ URL.revokeObjectURL(url); }}, 2000);
  }}

  function serialise(fmt, records) {{
    var spec = FORMATS[fmt];
    if (spec.wrap === "json") {{
      return JSON.stringify(records, null, 2) + "\\n";
    }}
    return records.map(spec.make).join(spec.join || "");
  }}

  function selectedItems() {{
    return [].map.call(document.querySelectorAll(".pub-select:checked"), function (n) {{
      return {{
        pmid: n.dataset.pmid || "",
        doi:  n.dataset.doi  || "",
        csl:  n.dataset.csl  || ""
      }};
    }});
  }}

  /* --- "Download selected citations" -------------------------------------- */

  document.addEventListener("click", function (ev) {{
    var inMenu = ev.target.closest && ev.target.closest(".cite-dl");
    [].forEach.call(document.querySelectorAll(".cite-dl[open]"), function (d) {{
      if (d !== inMenu) d.open = false;
    }});

    var btn = ev.target.closest && ev.target.closest(".cite-menu button");
    if (!btn || btn.disabled) return;

    var box  = btn.closest(".cite-dl"),
        fmt  = btn.dataset.fmt,
        spec = FORMATS[fmt];
    if (!box || !spec) return;

    var label = btn.textContent;
    var items = selectedItems();

    // De-duplicate (an article can appear as both parent and sub-entry key).
    var seen = {{}};
    items = items.filter(function (it) {{
      if (!it.pmid && !it.doi && !it.csl) return false;
      var k = idOf(it);
      if (seen[k]) return false;
      seen[k] = 1;
      return true;
    }});
    if (!items.length) {{
      btn.textContent = "Nothing selected";
      setTimeout(function () {{ btn.textContent = label; }}, 2000);
      return;
    }}

    btn.disabled = true;
    btn.textContent = "0%";

    getCSL(items, function (done, total) {{
      btn.textContent = Math.round((done / total) * 100) + "%";
    }})
      .then(function (map) {{
        var records = items
          .map(function (it) {{ return map[idOf(it)]; }})
          .filter(Boolean);

        if (!records.length) throw new Error("none");

        save(serialise(fmt, records), "mayo-wilson-publications." + spec.ext);

        btn.textContent = label;
        btn.disabled = false;
        box.open = false;
      }})
      .catch(function () {{
        btn.textContent = "Failed";
        setTimeout(function () {{
          btn.textContent = label;
          btn.disabled = false;
        }}, 2000);
      }});
  }});

  document.addEventListener("keydown", function (ev) {{
    if (ev.key !== "Escape") return;
    [].forEach.call(document.querySelectorAll(".cite-dl[open]"), function (d) {{
      d.open = false;
    }});
  }});

  // Publications live inside a bounded, internally-scrolling box
  // (.pub-scroll). A menu opened near its bottom edge would otherwise get
  // clipped by that box's own overflow, so flip it to open upward instead.
  // Capture phase: the "toggle" event on <details> does not bubble.
  document.addEventListener("toggle", function (ev) {{
    var box = ev.target;
    if (!box.classList || !box.classList.contains("cite-dl")) return;
    box.classList.remove("open-up");
    if (!box.open) return;
    var menu = box.querySelector(".cite-menu");
    if (!menu) return;
    var scroller = box.closest(".pub-scroll");
    var limitBottom = scroller
      ? scroller.getBoundingClientRect().bottom
      : window.innerHeight;
    if (menu.getBoundingClientRect().bottom > limitBottom) {{
      box.classList.add("open-up");
    }}
  }}, true);
}})();

/* ------------------------------------------------------ daily-precomputed
   publication stats (see generate_pub_stats.py) - a real open-access PDF
   link and an OpenAlex citation count for every article, refreshed once a
   day by a scheduled GitHub Action. One shared fetch: both the PDF-button
   script below and the citation-sort script further down read from this
   same promise instead of each doing their own slow live lookups (Unpaywall
   per article; force-loading and scraping every Dimensions badge).
---------------------------------------------------------------------------- */
var PUB_STATS = window.fetch
  ? fetch("pub-stats.json", {{ cache: "no-cache" }})
      .then(function (r) {{ return r.ok ? r.json() : {{}}; }})
      .catch(function () {{ return {{}}; }})
  : Promise.resolve({{}});

/* --------------------------------------------------- open-access full text
   Unpaywall indexes only LEGALLY free copies: publisher open access, PubMed
   Central, and author manuscripts in institutional repositories. It is not a
   paywall bypass, and nothing is re-hosted here - the button is a link to the
   copy the publisher or repository already makes free.

   Every article is checked daily and baked into PUB_STATS (see above) - that
   answer always wins when present, since it's more current than anything a
   visitor's browser cached on a previous visit. Only an article PUB_STATS
   doesn't know about yet (added since the last daily run) falls back to a
   live, per-visitor Unpaywall lookup, cached in localStorage for 30 days
   until the next run picks it up.
---------------------------------------------------------------------------- */
(function () {{
  var KEY   = "oa-links-v3",   // v3 (2026-08-25): rank locations so a preprint can never win.
                             // Bumped so v2 entries, cached for up to TTL with the old
                             // version-blind rule, cannot keep serving a preprint.
      TTL   = 30 * 24 * 60 * 60 * 1000,
      GAP   = 200,
      EMAIL = "{email}";

  var nodes = [].slice.call(document.querySelectorAll(".oa-pdf:not(.oa-static)"));
  if (!nodes.length || !window.fetch) return;

  var store = {{}};
  try {{ store = JSON.parse(localStorage.getItem(KEY) || "{{}}"); }} catch (e) {{}}

  function fresh(rec) {{ return rec && (Date.now() - rec.ts) < TTL; }}

  function show(el, url, type) {{
    if (!url) return;
    el.href = url;
    el.dataset.pdf = url;
    // The build-time filename (author/year/title, no extension - see
    // pdf_filename() in build.py) gets the right extension appended once we
    // know whether this resolved to a real PDF or a Word-doc preprint (the
    // only source of a non-PDF "best available" link - see
    // generate_pub_stats.py). type defaults to "pdf": every live (non-
    // precomputed) resolution path here only ever finds PDFs.
    var ext = type || "pdf";
    if (el.dataset.name) el.setAttribute("download", el.dataset.name + "." + ext);
    var isWord = ext === "docx";
    el.title = isWord ? "Open free full text (Word document) in a new tab" : "Open free full text in a new tab";
    el.setAttribute("aria-label", el.title);
    el.hidden = false;
  }}

  function keyFor(el) {{
    return el.dataset.doi
      ? "doi:" + el.dataset.doi.toLowerCase()
      : "pmid:" + el.dataset.pmid;
  }}

  // No click handler needed - the anchor's own target="_blank" (set server-
  // side in oa_button()) always opens the PDF in a new tab once show() below
  // sets its href, consistently regardless of the host's CORS policy. This
  // used to try to fetch-and-save as a blob, falling back to window.open only
  // when CORS blocked the fetch - which is exactly why some hosts downloaded
  // and others merely opened: the CORS behavior differs per host, not the
  // code. A plain new-tab open is what's consistent everywhere.

  function save() {{
    try {{ localStorage.setItem(KEY, JSON.stringify(store)); }} catch (e) {{}}
  }}

  // PUB_STATS (daily-precomputed - see above) is authoritative when present,
  // even overriding a still-"fresh" but now-stale localStorage entry from an
  // earlier visit. Only an id genuinely absent from it (an article added
  // since the last daily run) falls back to the per-visitor live-fetch path.
  PUB_STATS.then(function (precomputed) {{
    var pending = [];
    nodes.forEach(function (el) {{
      var k = keyFor(el), pre = precomputed[k];
      if (pre) {{ if (pre.pdf) show(el, pre.pdf, pre.type); return; }}
      var rec = store[k];
      if (fresh(rec)) {{ show(el, rec.url, rec.type); return; }}
      pending.push(el);
    }});
    if (pending.length) run(pending); else if (Object.keys(store).length) save();
  }});

  // Unpaywall is keyed on DOI only. For PMID-only records we would need an
  // extra hop, so we let the citation-download path warm the cache instead and
  // only resolve the ones we can resolve directly.
  //
  // Only url_for_pdf is a direct link to an actual PDF. Falling back to a
  // location's bare "url" used to send this button to whatever landing page
  // Unpaywall had on file - for some repositories (e.g. an institutional Pure
  // profile) that's an HTML page about the article with no PDF on it at all,
  // which is not what a button labelled "PDF" should do. So: scan every
  // location (best first, matching Unpaywall's own ranking) and only use one
  // that actually resolves to a PDF; if none do, the button stays hidden.
  // 2026-08-25: rank by WHERE the PDF lives, NOT by Unpaywall's `version`.
  //
  // The old loop took the first location with a url_for_pdf and ignored version
  // entirely, so when the publisher offered no direct PDF the button could serve
  // a preprint as though it were the paper.
  //
  // But `version` is not trustworthy enough to filter on either: Unpaywall labels
  // the PMC deposit of a gold-OA BMC article "submittedVersion" when it is in fact
  // the published article (e.g. 10.1186/s13063-024-08239-x -> PMC11191320,
  // filename 13063_2024_Article_8239.pdf). Filtering on the field would have
  // dropped two correct links. So rank by host and URL shape, which are reliable:
  //
  //   3  publisher            the typeset version of record
  //   2  PMC                  for a gold-OA journal this IS the published article
  //   1  other repository     only when it self-reports publishedVersion
  //  -1  never                preprint servers, and NIH author manuscripts
  //
  // Anything scoring -1 can never be chosen, even if it is the only PDF on offer;
  // the button then stays hidden, which is correct. A hidden button is honest, a
  // button labelled PDF that yields a preprint is not.
  function pdfRank(l) {{
    var u = (l.url_for_pdf || "").toLowerCase();
    if (!u) return -1;
    if (/arxiv\\.org|biorxiv|medrxiv|osf\\.io|preprints\\.org|ssrn\\.|researchsquare|research-square/.test(u)) return -1;
    if (/nihms/.test(u)) return -1;
    if (l.host_type === "publisher") return 3;
    if (/pmc\\.ncbi\\.nlm\\.nih\\.gov/.test(u)) return 2;
    if (l.version === "publishedVersion") return 1;
    return -1;
  }}

  function unpaywall(doi) {{
    return fetch("https://api.unpaywall.org/v2/" + encodeURIComponent(doi) +
                 "?email=" + encodeURIComponent(EMAIL))
      .then(function (r) {{ if (!r.ok) throw 0; return r.json(); }})
      .then(function (d) {{
        if (!d) return "";
        var locs = [d.best_oa_location].concat(d.oa_locations || []).filter(Boolean);
        var best = "", bestRank = 0;
        for (var i = 0; i < locs.length; i++) {{
          var r = pdfRank(locs[i]);
          if (r > bestRank) {{ bestRank = r; best = locs[i].url_for_pdf; }}
        }}
        return best;
      }});
  }}

  function pmidToDoi(pmids) {{
    return fetch("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi" +
                 "?db=pubmed&retmode=json&id=" + pmids.join(","))
      .then(function (r) {{ if (!r.ok) throw 0; return r.json(); }})
      .then(function (d) {{
        var res = (d && d.result) || {{}}, map = {{}};
        pmids.forEach(function (p) {{
          var ids = (res[p] && res[p].articleids) || [];
          for (var i = 0; i < ids.length; i++) {{
            if (ids[i].idtype === "doi" && ids[i].value) {{ map[p] = ids[i].value; break; }}
          }}
        }});
        return map;
      }})
      .catch(function () {{ return {{}}; }});
  }}

  function run(pending) {{
    var pmids = pending.filter(function (e) {{ return !e.dataset.doi; }})
                       .map(function (e) {{ return e.dataset.pmid; }});

    var step = pmids.length
      ? (function () {{
          var chunks = [];
          for (var i = 0; i < pmids.length; i += 100) chunks.push(pmids.slice(i, i + 100));
          return Promise.all(chunks.map(pmidToDoi)).then(function (maps) {{
            var all = {{}};
            maps.forEach(function (m) {{
              Object.keys(m).forEach(function (k) {{ all[k] = m[k]; }});
            }});
            return all;
          }});
        }})()
      : Promise.resolve({{}});

    step.then(function (pmid2doi) {{
      pending.reduce(function (chain, el) {{
        var doi = el.dataset.doi || pmid2doi[el.dataset.pmid];
        if (!doi) {{
          store[keyFor(el)] = {{ ts: Date.now(), url: "" }};
          return chain;
        }}
        return chain.then(function () {{
          return unpaywall(doi)
            .then(function (url) {{
              store[keyFor(el)] = {{ ts: Date.now(), url: url }};
              show(el, url);
            }})
            .catch(function () {{}})
            .then(function () {{
              return new Promise(function (r) {{ setTimeout(r, GAP); }});
            }});
        }});
      }}, Promise.resolve()).then(save);
    }});
  }}
}})();

/* --------------------------------------------- article badges (lazy-loaded)
   Two third-party badges per article, both from Digital Science:

     * Dimensions  - citation count. data-hide-zero-citations means an uncited
                     paper renders nothing, and its fixed-width slot holds the
                     column open so every other donut stays aligned.
     * Altmetric   - attention score. data-hide-no-mentions does the same.

   Neither script is fetched until the publication list is close to the
   viewport, and each is fetched only once. If either script fails to load the
   page is unaffected - the badges simply never appear. No API calls of our own
   are made here, so there is nothing to rate-limit and nothing to cache.
---------------------------------------------------------------------------- */
(function () {{
  var list = document.getElementById("publist");
  if (!list) return;

  // Desktop only. On a phone the badges are hidden by CSS anyway, so loading
  // two third-party scripts there would cost bandwidth for nothing. Matches
  // the 47.99rem CSS breakpoint. Checked once, on load - rotating a phone to
  // landscape does not pull them in.
  if (window.matchMedia && !window.matchMedia("(min-width: 48rem)").matches) return;

  var started = false;

  function load(src, onload) {{
    var s = document.createElement("script");
    s.src = src;
    s.async = true;
    s.charset = "utf-8";
    if (onload) s.onload = onload;
    s.onerror = function () {{}};
    document.head.appendChild(s);
  }}

  function start() {{
    if (started) return;
    started = true;

    // Dimensions: badge.js scans for .__dimensions_badge_embed__ on load.
    load("https://badge.dimensions.ai/badge.js");

    // Altmetric: promote the placeholders, then let embed.js scan for them.
    [].forEach.call(document.querySelectorAll(".altmetric-lazy"), function (el) {{
      el.classList.remove("altmetric-lazy");
      el.classList.add("altmetric-embed");
    }});
    load("https://d1bxh8uas1mnw7.cloudfront.net/assets/embed.js", function () {{
      if (window._altmetric && typeof window._altmetric.embed_init === "function") {{
        window._altmetric.embed_init();
      }}
    }});
  }}

  if (!("IntersectionObserver" in window)) {{ start(); return; }}

  var io = new IntersectionObserver(function (entries) {{
    if (entries.some(function (e) {{ return e.isIntersecting; }})) {{
      io.disconnect();
      start();
    }}
  }}, {{ rootMargin: "400px 0px" }});

  io.observe(list);
}})();

/* ------------------------------------------------- select-all + sort toolbar
   Desktop only (see .pub-toolbar's CSS) - the checkboxes it controls replace
   the old per-article Cite button, and "Download selected citations" reads
   from whichever are checked.

   Sorting by citations reads counts straight out of PUB_STATS (see above) -
   daily-precomputed from OpenAlex, so this is instant rather than needing to
   force-load every Dimensions badge on the page and scrape its rendered DOM
   for a number, the way this used to work. An article added since the last
   daily run (missing from PUB_STATS) just sorts as zero citations until the
   next run picks it up.

   There's no finer-grained publication date available client-side than the
   year each article's .year-block already carries, so "then by date" sorts
   by year, and ties within a year keep the original author-position order
   (Array.prototype.sort is stable) as the finest tie-break.
---------------------------------------------------------------------------- */
(function () {{
  var publist = document.getElementById("publist");
  var selectAll = document.getElementById("pub-select-all");
  var sortBtns = [].slice.call(document.querySelectorAll(".sort-btn"));
  if (!publist || !sortBtns.length) return;

  /* --- select all ---------------------------------------------------------- */

  function boxes() {{ return [].slice.call(publist.querySelectorAll(".pub-select")); }}

  if (selectAll) {{
    selectAll.addEventListener("change", function () {{
      boxes().forEach(function (b) {{ b.checked = selectAll.checked; }});
    }});
    publist.addEventListener("change", function (ev) {{
      if (!ev.target.classList.contains("pub-select")) return;
      var all = boxes();
      selectAll.checked = all.length > 0 && all.every(function (b) {{ return b.checked; }});
    }});
  }}

  /* --- sort ------------------------------------------------------------- */

  var pubs = [].slice.call(publist.querySelectorAll("li.pub"));
  pubs.forEach(function (li) {{
    var block = li.closest(".year-block");
    li.__year = block ? (parseInt(block.dataset.year, 10) || 0) : 0;
    li.__parent = li.parentNode;
    li.__next = li.nextElementSibling;
  }});

  var applySearch = function () {{}};   // replaced below once the search box is set up
  var flatList = null;   // built lazily, the first time "Citations" is used

  function restoreYearOrder() {{
    // Reverse order matters: a li's recorded __next is only guaranteed to
    // still be a child of __parent (a requirement of insertBefore) if that
    // sibling has already been moved back itself - which reverse iteration
    // guarantees (last item in each parent restores first, so by the time
    // an earlier item's __next is referenced, it's already back in place).
    pubs.slice().reverse().forEach(function (li) {{
      li.__parent.insertBefore(li, li.__next);
    }});
    [].forEach.call(publist.querySelectorAll(".year-block"), function (s) {{
      s.hidden = false;
    }});
    var nav = document.querySelector(".yearnav");
    if (nav) nav.hidden = false;
    if (flatList) flatList.hidden = true;
  }}

  // Same identifier the checkbox/PDF button in this row already carry
  // (server-rendered via data-pmid/data-doi) - so this keys into PUB_STATS
  // exactly the same way the PDF-button script does.
  function statsKeyFor(li) {{
    var idEl = li.querySelector(":scope > .cite-col [data-pmid], :scope > .cite-col [data-doi]");
    if (!idEl) return "";
    return idEl.dataset.pmid ? "pmid:" + idEl.dataset.pmid : "doi:" + idEl.dataset.doi.toLowerCase();
  }}

  // "Published simultaneously in" sub-entries sort by their OWN citation
  // count too (most to fewest), not just wherever they happened to be
  // written in - same statsKeyFor() lookup, since each carries its own
  // data-pmid/data-doi exactly like a top-level article does.
  function sortSubEntries(li, precomputed) {{
    var list = li.querySelector(":scope > .pub-text > ul");
    if (!list) return;
    var subs = [].slice.call(list.querySelectorAll(":scope > li.subpub"));
    subs.sort(function (a, b) {{
      var ac = (precomputed[statsKeyFor(a)] || {{}}).citations || 0;
      var bc = (precomputed[statsKeyFor(b)] || {{}}).citations || 0;
      return bc - ac;
    }}).forEach(function (sub) {{ list.appendChild(sub); }});
  }}

  // Kicked off once, immediately - PUB_STATS is usually already in flight
  // (or resolved) by the time anyone clicks "Citations", so this is instant
  // rather than waiting on Dimensions badges to load and render.
  var citationsOrderPromise = PUB_STATS.then(function (precomputed) {{
    pubs.forEach(function (li) {{ sortSubEntries(li, precomputed); }});
    return pubs.slice().sort(function (a, b) {{
      var ac = (precomputed[statsKeyFor(a)] || {{}}).citations || 0;
      var bc = (precomputed[statsKeyFor(b)] || {{}}).citations || 0;
      if (ac !== bc) return bc - ac;
      return b.__year - a.__year;
    }});
  }});
  function getCitationsOrder() {{ return citationsOrderPromise; }}

  function applyCitationsOrder(ranked) {{
    if (!flatList) {{
      flatList = document.createElement("ul");
      flatList.className = "pubs";
      flatList.id = "pubs-flat";
      publist.insertBefore(flatList, publist.firstChild);
    }}
    ranked.forEach(function (li) {{ flatList.appendChild(li); }});

    [].forEach.call(publist.querySelectorAll(".year-block"), function (s) {{
      s.hidden = true;
    }});
    var nav = document.querySelector(".yearnav");
    if (nav) nav.hidden = true;
    flatList.hidden = false;
  }}

  // Re-sorting jumps back to the top of the list - otherwise whatever
  // scroll position you were at in the old order points at an unrelated
  // article in the new one.
  function scrollListToTop() {{
    var scroller = publist.closest(".pub-scroll");
    if (scroller) scroller.scrollTop = 0;
  }}

  sortBtns.forEach(function (btn) {{
    btn.addEventListener("click", function () {{
      if (btn.getAttribute("aria-pressed") === "true") return;
      sortBtns.forEach(function (b) {{ b.setAttribute("aria-pressed", String(b === btn)); }});

      if (btn.dataset.sort === "year") {{
        restoreYearOrder();
        scrollListToTop();
        applySearch();
        return;
      }}

      var label = btn.textContent;
      btn.disabled = true;
      btn.textContent = "Sorting…";
      getCitationsOrder().then(function (ranked) {{
        applyCitationsOrder(ranked);
        scrollListToTop();
        applySearch();
        btn.textContent = label;
        btn.disabled = false;
      }});
    }});
  }});

  /* --- search ------------------------------------------------------------
     Live-filters by year, author, title, or journal - whatever text is
     already on the page, plus each article's year (shown only on the
     section heading, not per-article, but still searchable via the __year
     already recorded above). A lightweight boolean grammar: bare words are
     ANDed together, "quoted phrases" match as a unit, NOT (or a leading -)
     excludes a term, and OR splits into alternative groups - any group
     fully satisfied is a match. No parentheses/nesting; this is meant to be
     typed quickly, not a full query language. */
  var searchInput = document.getElementById("pub-search");
  if (searchInput) {{
    function tokenize(str) {{
      var tokens = [], m, negateNext = false;
      var re = /"([^"]*)"|(-)?(\\S+)/g;
      while ((m = re.exec(str))) {{
        var text = m[1] !== undefined ? m[1] : m[3];
        if (!text) continue;
        if (/^AND$/i.test(text)) continue;
        if (/^NOT$/i.test(text)) {{ negateNext = true; continue; }}
        tokens.push({{ text: text.toLowerCase(), negate: !!m[2] || negateNext }});
        negateNext = false;
      }}
      return tokens;
    }}

    function parseQuery(q) {{
      return q.split(/\\s+OR\\s+/i).map(function (part) {{
        var must = [], mustNot = [];
        tokenize(part).forEach(function (t) {{
          (t.negate ? mustNot : must).push(t.text);
        }});
        return {{ must: must, mustNot: mustNot }};
      }}).filter(function (g) {{ return g.must.length || g.mustNot.length; }});
    }}

    function searchTextOf(li) {{
      if (li.__searchText === undefined) {{
        li.__searchText = (li.textContent + " " + li.__year).toLowerCase();
      }}
      return li.__searchText;
    }}

    applySearch = function () {{
      var q = searchInput.value.trim();
      var groups = q ? parseQuery(q) : null;

      pubs.forEach(function (li) {{
        if (!groups || !groups.length) {{ li.hidden = false; return; }}
        var text = searchTextOf(li);
        li.hidden = !groups.some(function (g) {{
          return g.must.every(function (t) {{ return text.indexOf(t) !== -1; }}) &&
                 !g.mustNot.some(function (t) {{ return text.indexOf(t) !== -1; }});
        }});
      }});

      // Flat (Citations) list stays entirely hidden regardless of search -
      // only touch year-block visibility while actually showing year-blocks.
      var yearMode = document.querySelector('.sort-btn[data-sort="year"]')
        .getAttribute("aria-pressed") === "true";
      if (yearMode) {{
        [].forEach.call(publist.querySelectorAll(".year-block"), function (block) {{
          var anyVisible = [].some.call(block.querySelectorAll("li.pub"), function (li) {{
            return !li.hidden;
          }});
          block.hidden = !anyVisible;
        }});
      }}
    }};

    searchInput.addEventListener("input", applySearch);
  }}
}})();
</script>
<script>
// Scroll-spy for the year-jump nav: underline every year whose publications
// are currently visible inside .pub-scroll. Desktop only (the nav is hidden
// on mobile, so the work is skipped there).
(function () {{
  var scroller = document.querySelector(".pub-scroll");
  var nav = document.querySelector(".yearnav");
  if (!scroller || !nav) return;
  var links = {{}};
  [].forEach.call(nav.querySelectorAll("a[href^='#y']"), function (a) {{
    links[a.getAttribute("href").slice(2)] = a;
  }});
  var blocks = [].slice.call(scroller.querySelectorAll(".year-block"));
  var pending = false;
  function update() {{
    pending = false;
    if (nav.hidden || nav.offsetParent === null) return;
    var box = scroller.getBoundingClientRect();
    var top = Math.max(box.top, nav.getBoundingClientRect().bottom);
    var bottom = Math.min(box.bottom, window.innerHeight);
    blocks.forEach(function (b) {{
      var a = links[b.dataset.year];
      if (!a) return;
      var r = b.getBoundingClientRect();
      var on = !b.hidden && r.bottom > top + 1 && r.top < bottom - 1;
      a.classList.toggle("in-view", on);
      if (on) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current");
    }});
  }}
  function schedule() {{
    if (!pending) {{ pending = true; requestAnimationFrame(update); }}
  }}
  scroller.addEventListener("scroll", schedule, {{ passive: true }});
  window.addEventListener("scroll", schedule, {{ passive: true }});
  window.addEventListener("resize", schedule);
  // Search filtering and Year/Citations re-sorting hide or show blocks.
  new MutationObserver(schedule).observe(scroller, {{
    subtree: true, attributes: true, attributeFilter: ["hidden"]
  }});
  update();
}})();
</script>
{analytics}
</body>
</html>
"""

ANALYTICS = (
    '<!-- Cloudflare Web Analytics: cookie-free, no consent banner needed. -->\n'
    '<script defer src="https://static.cloudflareinsights.com/beacon.min.js" '
    "data-cf-beacon='{{\"token\": \"{token}\"}}'></script>\n"
)


def main():
    p = parse_profile()
    years = parse_publications()

    OUT.mkdir(exist_ok=True)

    page = PAGE.format(
        name=p["name"],
        photo=p["photo"],
        mobile_photo=MOBILE_PHOTO,
        photo_alt=p["photo_alt"],
        email=p["email"],
        domain=DOMAIN,
        scholar=html.escape(SCHOLAR_PROFILE, quote=True),
        orcid=ORCID,
        openalex_author=OPENALEX_AUTHOR,
        openalex_works=html.escape(OPENALEX_WORKS, quote=True),
        desc=("Evan Mayo-Wilson, Associate Professor of Epidemiology at the UNC "
              "Gillings School of Global Public Health. Research on the benefits "
              "and harms of health interventions, clinical trial and systematic "
              "review methods, and research transparency."),
        bio=render("bio"),
        research=section("research"),
        teaching=section("teaching"),
        service=section("service"),
        links=profile_links_html(p),
        publications=publications_html(years),
        pubcount=sum(len(e) for _, e in years),
        citemenu_all=cite_menu(bulk=True),
        cslextra=json.dumps(CSL_EXTRA, ensure_ascii=False).replace("</", "<\\/"),
        yearnav='<span class="sep" aria-hidden="true">·</span>'.join(
            f'<a href="#y{y}">{y}</a>' for y, _ in years
        ),
        updated=updated_label(),
        analytics=(ANALYTICS.format(token=CLOUDFLARE_ANALYTICS_TOKEN)
                   if CLOUDFLARE_ANALYTICS_TOKEN else ""),
    )

    page = open_links_in_new_tab(page)
    (OUT / "index.html").write_text(page, encoding="utf-8")
    (OUT / "CNAME").write_text(DOMAIN + "\n", encoding="utf-8")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    (OUT / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: https://{DOMAIN}/sitemap.xml\n",
        encoding="utf-8",
    )
    (OUT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"  <url><loc>https://{DOMAIN}/</loc></url>\n"
        "</urlset>\n",
        encoding="utf-8",
    )

    src_img = ROOT / "images"
    if src_img.exists():
        shutil.copytree(src_img, OUT / "images", dirs_exist_ok=True)

    # Google Scholar stats: seed the file once, but never overwrite it on a
    # rebuild - the GitHub Action keeps it current, and clobbering it here would
    # wipe the latest count on every build.
    stats = OUT / "scholar-stats.json"
    if not stats.exists():
        stats.write_text(
            '{"citations": 0, "hindex": 0, "i10index": 0, "updated": ""}\n',
            encoding="utf-8",
        )

    # CSL citation cache: same idea - seed an empty file once, but never
    # overwrite it here. It's refreshed by running generate_csl_cache.py
    # (see that file's docstring), not by an ordinary build.
    csl_cache = OUT / "csl-cache.json"
    if not csl_cache.exists():
        csl_cache.write_text("{}\n", encoding="utf-8")

    # Publication stats (PDF links + citation counts): same idea again -
    # seed empty once, refreshed by generate_pub_stats.py / the daily Action,
    # never touched by an ordinary build.
    pub_stats = OUT / "pub-stats.json"
    if not pub_stats.exists():
        pub_stats.write_text("{}\n", encoding="utf-8")

    n = sum(len(e) for _, e in years)
    with_pmid = sum(
        1 for _, es in years for e in es if PMID_RE.search(e)
    )
    print(f"Built {n} publications across {len(years)} years "
          f"({with_pmid} with PMIDs -> badges).")
    print(f"  {OUT / 'index.html'}")

    # House-style lint on every build (offline, about a second). It warns
    # rather than failing the build; before committing a publication change,
    # run `python3 check_publications.py --online` and fix every ERROR.
    subprocess.run([sys.executable, str(ROOT / "check_publications.py"), "--quiet"])


if __name__ == "__main__":
    main()
