# evanmayo-wilson.org — project guide for Claude Code

This is Evan Mayo-Wilson's academic personal website. It is a **static site**
hosted free on **GitHub Pages**, serving at **https://www.evanmayo-wilson.org**.
It replaced a paid Squarespace site.

## How the site is built

- **All content lives in `content/*.md`** — never edit the HTML directly.
  - `content/profile.md` — name, photo, header profile links, email
  - `content/bio.md` — the bio: the middle-length bioblurb in first person (Evan, 2026-11-11; source cv-and-biosketch Bioblurb)
  - `content/research.md`, `teaching.md`, `service.md`
  - `content/publications.md` — every publication, grouped by `## YEAR`
  - `content/dois.tsv` — DOI overrides for articles whose DOI isn't in the URL
  - `content/csl-extra.json` — hand-written citation metadata for items with no
    PMID/DOI (book chapters, NICE monographs, reports)
- **`build.py` generates the site** into **`docs/`** (which is what GitHub Pages
  serves). Run it after any content or template change:

  ```
  pip3 install markdown        # once
  python3 build.py
  ```

- `docs/index.html` is **generated — do not hand-edit it.** Change `build.py`
  (for structure/CSS/JS) or `content/*.md` (for text), then rebuild.

## Deploying = commit + push

GitHub Pages rebuilds automatically on push to `main`. So:

```
git pull --rebase      # ALWAYS pull first (see note below), then:
python3 build.py        # if you changed content or build.py
git add -A
git commit -m "…"
git push
```

**Always `git pull --rebase` before pushing.** Scheduled jobs commit
`docs/pub-stats.json` (GitHub Action) and `docs/scholar-stats.json` (Mac Mini
launchd job) daily, so the remote is often one commit ahead. Skipping the
pull causes a rejected push.

## Publications: house style (important)

- Within each year, entries are ordered by Evan's author position:
  **first author, then last author, then 2nd author, 3rd author, …**
- Each entry: `- [**Title**](article-url)` then a newline, then
  `Authors. *Journal* vol(issue):pages. PMID: [n](pubmed-url).`  Bold **Mayo-Wilson E**.
  A blank line separates entries. The line break between title and authors
  can be a real markdown hard break (title line ending in two trailing
  spaces) or just a bare newline/no separator at all — `build.py` renders the
  title as its own block either way, so don't worry about matching this
  exactly; just don't insert a literal `<br>`-producing blank line between
  them (that would split it into two paragraphs).
- **Identifiers come only from the article's own title/journal links**, never
  from bracketed `[Published protocol]` / `[Preprint]` links. So an in-press
  paper with only a protocol link has **no title link and no download buttons**
  — that's intentional.
- **The title link is `https://doi.org/<DOI>` whenever the item has a DOI**
  (Evan, 2026-10-27). That resolves to the journal/publisher's own page,
  never breaks when a publisher redesigns, and carries no share tokens.
  Items with no DOI link the publisher's or monograph's page (the NICE
  guidelines link `nice.org.uk/guidance/<cg>/evidence`), never a PDF and
  never PubMed. PMID gets its own separate hyperlink to PubMed (see below).
- **Accuracy rules (Evan, 2026-10-27; enforced by `check_publications.py`):**
  - **Title** = the exact published title (publisher's spelling, e.g.
    "randomised" in BMJ titles, full subtitles); only the case is changed to
    sentence case.
  - **Authors** = PubMed's list, spelling and initials (fuller initials on the
    site are fine). The exception is compound surnames, which follow the
    author's own form (Jonsson Funk M, Canham-Chervak M, McAdams-DeMarco M,
    Svetina Valdivia D, Görg C, Toupin April K). Every such deviation is
    listed in `content/citation-exceptions.json`.
  - **Journal** = the NLM abbreviation (PubMed's `source`, e.g. *J Clin
    Epidemiol*, *PLoS Med*, *NPJ Digit Med*), one form per journal.
  - **Citation** = `vol(issue):pages` from PubMed, full page ranges with a
    hyphen; Cochrane reviews use `issue:CDnnnnnn`. No year inside the citation.
  - **Year section** = the year of the issue. A simultaneous-publication group
    files under its earliest issue year.
  - A deliberate deviation from PubMed goes in `content/citation-exceptions.json`
    with its reason, so the weekly check never re-flags a settled call.
- A book chapter or item with no PMID/DOI at all (NICE monographs before they
  had real PMIDs, NASEM reports, book chapters) gets a hand-written record in
  `content/csl-extra.json` instead, keyed by its URL (or exact title if it has
  no link) — that's what feeds its citation-download formats since there's
  nothing to look up automatically.
- **CV** (Evan, 2026-11-11): `docs/cv.pdf` is the LibreOffice PDF of cv-and-biosketch's clean `CV public_<date>.docx`; the nav "CV" links go to `docs/cv/index.html`, a self-hosted PDF.js viewer (vendored `docs/vendor/pdfjs-dist-4.10.38/`, Apache-2.0, npm tarball integrity-checked; no build step) that opens every link inside the CV in a new tab. build.py does not generate either; leave them in place. Publish a new one only with `python3.14 publish_cv.py [docx] [--push]` (Evan, 2026-11-12: an approved public CV replaces the old one on the site): it stamps `cv.pdf?v=<hash>` into the viewer, because cv.pdf is served with max-age=14400 and browsers otherwise keep the old CV for 4 hours. cv-and-biosketch's `export_drive.py --clean … "CV public"` runs it.
- Every outbound link opens in a new tab automatically (site-wide behavior,
  not something to add per-link).
- PMID is written `PMID: [12345678](https://pubmed.ncbi.nlm.nih.gov/12345678/).`
  — number inside the link, period outside. DOI (only when there's no PMID)
  is written `DOI: [10.xxxx/yyyy](https://doi.org/10.xxxx/yyyy).` — same
  shape, and always capitalized "DOI", always hyperlinked to `doi.org`, even
  though the citation/badge code can technically read a DOI out of plain
  prose text as a fallback.
- With doi.org title links this is rarely needed now: only a PMID-less DOI
  containing parentheses, such as Lancet supplements, needs an override. If
  a DOI can't be read cleanly out of the article's own URL, **don't** try to fix the extraction
  regex in `build.py` for one entry — add an override line to
  `content/dois.tsv` instead (format documented at the top of that file).
  This is exactly what it's for.
- Items published in more than one place go in a nested markdown list under
  a `This article was published simultaneously in:` line, indented two
  spaces. Each sub-entry is a **full citation** in exactly the same shape as a top-level
  entry (own title link repeating the parent's title, own author list,
  its own journal/volume/pages/PMID-or-DOI) — not an abbreviated
  "*Journal*, vol:pages. PMID: n" fragment. Each sub-entry gets its own
  Cite/PDF buttons and citation badges, and check its author order
  independently against its own published record — it's common for it to
  differ from the parent's. Sub-entries are ordered **most-cited to
  least-cited** (see the toolbar's "Sort by Citations" note below); when
  adding a new one, order by best current guess and the next re-sort will
  correct it.
- **Title capitalization: sentence case**, with three exceptions: the
  title's first word, the **first word after a colon** (e.g. "The PRISMA
  2020 statement: An updated guideline..."), and genuine
  acronyms/initialisms or proper nouns (`PRISMA`, `NIH`, `Johns Hopkins
  University`, a coined framework name like `TRUST Process`). A book's own
  title (as the container of a book chapter) stays in its own published
  title case, same as a journal name — the chapter's own title is still
  sentence-cased. Watch for the same generic word (`statement`, `extension`,
  `guidance`, `explanation and elaboration`) capitalized in one title and
  not another when it isn't actually part of an acronym/proper name either
  way — keep it lowercase throughout, matching the existing convention.

## Adding a new paper

1. **Check for an existing placeholder first.** In-press/preprint/protocol
   versions of the same paper are often already on the site (e.g. an
   "In press" entry with only a `[Protocol on ...]` bracket link and no PMID,
   or a standalone protocol entry). Search `content/publications.md` for the
   title (or a close paraphrase — titles sometimes change slightly between
   preprint and final version) before adding a new bullet.
   - If the paper is already there as an in-press/protocol-only placeholder:
     **update that entry in place** with the final citation (journal, volume,
     pages, PMID) rather than adding a second entry for the same paper.
   - If there's a **separate standalone entry for the protocol**, what
     happens next depends on what kind of protocol it is:
     - A **preprint or registered protocol** (no independent journal
       publication — an OSF/MetaArXiv preprint, a PROSPERO registration)
       gets removed as a standalone entry once the results paper is added,
       folded instead into a trailing bracket on the results entry:
       `... PMID: [n](url). [Published protocol]` (or `[Registered
       protocol]`). Cited standalone only until the results are published.
     - A protocol **published as its own journal article** (its own
       PMID/DOI) keeps its standalone entry **permanently** — it's an
       independently citable output, not a placeholder. Add the same
       trailing bracket to the results entry too, but don't delete the
       protocol's own bullet.
2. Place the new entry in the right year and author-position slot (see house
   style above). If it's a simultaneous publication, order its sub-entries by
   citation count and double-check each sub-entry's own author order
   independently — it's common for author order to differ between the
   simultaneously-published versions.
3. Check the title against the capitalization rule above before committing it
   — sentence case, acronyms/proper-nouns excepted, capital after any colon.
4. Confirm the title link is `https://doi.org/<DOI>` (never PubMed) and that
   PMID/DOI are written in the format above.
5. **Run `python3 check_publications.py --online` and fix every ERROR**
   before committing. It compares every entry with PubMed and Crossref
   (title, authors, journal, volume/issue/pages, DOI, missing PMIDs) and lints
   the house style. `build.py` runs the offline half on every build. If the
   checker is wrong about an entry, record the exception in
   `content/citation-exceptions.json` rather than ignoring the error.
6. `python3 build.py`, then `python3 generate_csl_cache.py` and
   `python3 generate_pub_stats.py` to fetch the new entry's CSL record, PDF
   link, and citation count ahead of time (see each script's docstring) —
   optional, since both have live client-side fallbacks, but running them is
   what keeps the Cite button, the PDF button, and "Sort by Citations" instant
   for the new entry instead of waiting a day for the scheduled Actions.
   **Run them; they are not optional** (Evan, 2026-11-12).
7. **Check the new entry has a PDF button.** If not, find a legal free copy
   (preprint bracket link, OSF/repository file, or `docs/papers/` from his
   EndNote library, below). An entry with no PMID/DOI is a
   `content/csl-extra.json` record and never gets a PDF from the resolver:
   put its direct PDF URL under that file's `"_pdf"` map (build.py renders
   it; `check_publications.py --online` verifies it is a real PDF).
8. Add any data, code or materials links as trailing bracket links. They render as
   open-science badges under the citation (Evan, 2026-11-19; `open_science_badges` in
   build.py): the link text decides the badge (protocol, preprint, data, code,
   materials; one badge per archive, e.g. "Data & code"), and becomes the hover text.
   A link that names none of these stays as bracketed text. For a short badge with
   longer hover wording, give the link a title: `[short](url "longer wording")`.
   A link whose text says "Commentary" (or "editorial") becomes a Commentary badge: editorials and
   invited commentaries published with the paper (Evan, 2026-12-25).
9. Commit and push.

The weekly Friday publication-record check (scheduled task
`publication-record-weekly`, procedure in Drive
`cv-and-biosketch/bibliography-review/PROCEDURE.md`) runs the same checker
online and proposes changes; it never edits the site itself.

## Features wired up

- **Dimensions + Altmetric** citation/attention donuts (desktop only, hidden at
  zero) via each article's PMID or DOI. Purely visual/on-page - not used for
  sorting (see `docs/pub-stats.json` below).
- **Publications toolbar** (desktop only, above the scroll box), one row
  laid out as a 3-column grid (`.pub-toolbar-row`: left group | search |
  right group) so the search box stays centered regardless of how wide the
  side groups are:
  - **Left**: the "Select all" `.pub-select` checkbox (open square, fills
    Carolina Blue with a white checkmark when checked), flush with the
    box's left border below it (`.cite-col-select-all` - no leading PDF
    slot here, unlike the per-article rows below), then the **Download**
    button (downloads selected citations as RIS/BibTeX/EndNote/CSL-JSON).
  - **Center**: a live search box (`#pub-search`) - filters the list as you
    type by year, author, title, or journal, with a light boolean grammar
    (bare words AND by default, `OR`, `NOT`/leading `-`, `"quoted
    phrases"`). Works the same whether the list is sorted by Year or
    Citations; re-applies after switching sort mode.
  - **Right**: the Year/Citations `.sort-btn` toggle (active mode filled
    Carolina Blue), flush with the box's right border.
  - None of the buttons (Download, Year, Citations) have a visible border
    or bold text - that inconsistency existed once and was deliberately
    removed.
  - Per article, the same shape repeats: PDF button (icon-only, open-access
    full text, opens in a new tab via `target="_blank"` - always, regardless
    of the host's CORS policy, rather than downloading on some hosts and
    merely opening on others) to the left of its `.pub-select` checkbox -
    both are fixed-size slots (`.oa-empty`/`.cite-dl-empty` placeholders
    hold the space even when empty) so the column stays aligned regardless
    of whether a given article has a PDF. The suggested download filename
    (`Author[_et_al]_Year_First_few_title_words.ext`, e.g.
    `Mayo-Wilson_2023_Harms_were_detected.pdf` - honored by browsers only for
    same-origin resources, so it's a best-effort, not a guarantee, for
    cross-origin publisher links) is set via the anchor's `download=""`
    attribute at build time (see `pdf_filename()` in `build.py`) but the
    *extension* isn't known until the client script resolves whether it's a
    real PDF or (rarely) a Word-doc preprint - see `show()`'s `type` param in
    the inline script.
  - Re-sorting (either direction) scrolls `.pub-scroll` back to the top.
  - "Citations" mode ranks the whole list by `docs/pub-stats.json`'s
    precomputed OpenAlex citation count (falls back to 0, i.e. sorts last,
    for anything added since the file was last refreshed), then year - see
    `generate_pub_stats.py` below. This used to force-load every Dimensions
    badge and scrape citation counts back out of the rendered DOM, which is
    why it was slow; that whole mechanism is gone. Simultaneous-publication
    sub-entries stay nested under their own parent article, sorted by the
    parent's count. Switching back to "Year" restores the exact original DOM
    order (each `<li>` remembers its original parent/position from load).
  - CSL-JSON for the downloads is looked up in this order: `content/csl-extra.json`
    (hand-written, for items with no PMID/DOI) → `docs/csl-cache.json`
    (pre-fetched for every other PMID/DOI by `generate_csl_cache.py` — this is
    what makes downloads feel instant) → the visitor's browser localStorage
    (30-day TTL) → a live fetch from NCBI ctxp, falling back to Crossref, which
    then gets cached. Re-run `python3 generate_csl_cache.py` after adding
    papers so new entries hit the fast path too (not required — the
    live-fetch fallback still works without it).
- **`docs/pub-stats.json`**, refreshed daily by `.github/workflows/pub-stats.yml`
  running `generate_pub_stats.py`: for every article with a PMID/DOI, a real
  open-access PDF link and an OpenAlex citation count. PDF resolution tries,
  in order (see the script's own docstring for full detail): **(0)** a
  manually-supplied local copy in `docs/papers/`, keyed by DOI-slug filename
  (see below) - checked first, ahead of every live lookup; **(1)** Unpaywall's
  `url_for_pdf` - when an article has open-access copies at more than one
  location, a **publisher-hosted copy is always tried before a
  repository/university one** (Unpaywall's `host_type` field), even if
  Unpaywall's own "best" pick was the repository copy; this ordering applies
  to steps (1)-(3) here, all of which iterate the same location list;
  **(2)** a same-domain pattern for medRxiv/bioRxiv
  (`.full.pdf`) and OSF (`/download`); **(3)** the publisher's own
  `<meta name="citation_pdf_url">` tag (the same convention Google Scholar
  reads), tried against every OA location's own page, not just the DOI
  redirect; **(4)** NCBI Bookshelf's own PDF convention for book-type PMIDs
  with no DOI (the NICE guideline monographs) - Bookshelf is behind PMC's bot wall, so the NICE evidence page's own full-guideline PDF link is tried next (2026-11-18); **(5)** the entry's own
  `[Preprint on X]` bracket link, PDF preferred, falling back to a genuine
  Word-doc manuscript (`"type": "docx"` in the JSON) only if no PDF exists
  anywhere. **Every candidate from (1)-(5) is verified** by requesting its
  first few bytes and checking for the `%PDF-` magic number (or, for a
  preprint fallback, a zip signature plus a `word/` internal folder for
  `.docx`) before being trusted - never from headers, status code, or a
  URL's `.pdf` suffix alone, and *including* `url_for_pdf` itself: Unpaywall's
  crawler can have found a real PDF once at a URL that a plain request can't
  reach today. A resolved PDF is never identical to the article's own
  title-link URL - that pairing gets dropped as redundant.
  - **A hard limit worth knowing about**: SAGE, JAMA, BMJ, Wiley/Cochrane,
    and PMC's own website all sit behind a Cloudflare-style bot challenge
    that blocks a plain script even at a URL that looks like, and once
    genuinely was, a direct PDF link (confirmed directly - `Cf-Mitigated:
    challenge` header, an interactive "Just a moment..." page). This script
    does not attempt to defeat that - it's bot-detection evasion, not
    something to build into an unattended public pipeline, even though a
    real browser passes it invisibly. Articles whose only free copy sits
    behind one of these are correctly left without a button.
  - **Free at the publisher → the publisher's PDF** (Evan, 2026-12-20: publishers should see the interest in his papers). Every paper Unpaywall lists as free on the publisher's own site (gold, hybrid or bronze) has a `content/pdf-overrides.json` entry with the publisher's PDF, even when `docs/papers/` holds a copy; `docs/papers/` and repository copies are only for papers the publisher does not give away. A run of `generate_pub_stats.py` prints a `NOTE` line for a hosted copy whose published version is free at the publisher (the daily Action's log is not read, so read it when you run the script after adding a paper; an accepted manuscript on the publisher's site does not count). Campbell Systematic Reviews DOIs (10.4073) now resolve to SAGE, not Wiley. Most publisher PDFs are bot-walled, so a script cannot verify them, and Evan's Chrome routes publisher sites through the UNC library proxy, so it cannot show public access either: check a new one in a browser that is off the proxy. The Download button only ever saves citations (RIS, BibTeX, EndNote, CSL-JSON, text), never PDFs.
  - **Last good link survives an outage** (Evan, 2026-12-24, after a Springer Nature 503 outage made one run drop 26 publisher PDFs): `keep_last_good()` keeps last run's link when the record's inputs are unchanged (`in`, a hash of DOI, title link and preprint link) and its host does not answer (5xx, 429, timeout, failed connection; at most 7 days, `kept` = since when) or it still works and the run found nothing or a lower tier (`src`: publisher > repository > preprint). KEPT and CHANGED lines in the run's output say which. An override key that matches no record (a DOI citation that gained a PMID is keyed `pmid:` from then on) prints a WARNING: rekey it.
  - **`content/pdf-overrides.json`** (Evan, 2026-11-29) decides a record's button ahead of every step, `docs/papers/` included: `{"pmid:N" or "doi:x": {"pdf": url or null, "type": "docx" for a Word file, "why": ...}}`; null = no button. Used where the resolver picked a wrong or partial copy (another review, a summary, a preprint when the published OA version exists). Check every button with cv-and-biosketch `link_check.py check RUN --source web --match "<title>"` (stage new `docs/papers/` files first; rerun after the push for the live check).
  - **`docs/papers/`** holds PDFs Evan has personally confirmed are free to
    redistribute (mostly for articles stuck behind the bot walls above, with
    no other legal route to a working link), named `<doi-slug>.pdf` (see
    `doi_slug()`) and picked up automatically by `generate_pub_stats.py` on
    its next run. Only ever used to fill a genuine gap - an article that
    already resolves a real PDF through the normal chain keeps linking to
    that original source instead, and one free at the publisher links the
    publisher (override, above; since 2026-12-20). As a same-origin file, its suggested
    download filename is fully honored by every browser, unlike the
    cross-origin publisher links above.
    - **Source of these files**: Evan's personal EndNote library at
      `Papers/` (repo root - untracked, gitignored, local-only; not the
      public site). The library's own attachment storage
      (`Papers/Evan's Papers.Data/PDF/<id>/<filename>`, indexed by
      `Papers/Evan's Papers.Data/sdb/sdb.eni`, a SQLite file - `refs` table's
      `electronic_resource_number` column has the DOI, `file_res` maps
      `refs_id` → attachment path) is the actual full set he's vetted as
      shareable - that's what "I added PDFs to an EndNote file" means each
      time he says it, not any one flat export folder that happened to sit
      alongside it on a given day. **Match against the whole attachment
      store, not just whatever folder was used last time** - a session once
      only used a 76-file flat export folder a sibling project had produced
      from a subset of the library, missed 25 further genuine gaps that were
      only attached directly inside the library itself, and had to be
      corrected in a later session. Match by DOI (case-insensitive), verify
      each candidate is a real PDF (`%PDF-` magic number) before copying,
      and only copy for entries with no existing working PDF.
  - Institutional-subscription APIs (Elsevier, Wiley TDM, Scopus, Springer -
    used by sibling projects on this machine for author-permitted research
    use) are deliberately not used here: they're gated on personal/UNC
    credentials and IP-based entitlement, which isn't appropriate for a
    public site's automated pipeline.
  - Both the PDF buttons and "Sort by Citations" read this file first (see
    `PUB_STATS` in `build.py`'s inline script) and only fall back to a live
    per-article lookup (Unpaywall; nothing live for citations) for anything
    added since the last daily run. An id *present* in the file with no
    `pdf` field means "checked, nothing real exists" - don't confuse that
    with "not yet checked" (id absent entirely). Re-run
    `python3 generate_pub_stats.py` after adding papers for the same reason
    as the CSL cache above.
  - **Citation counts are rate-limit-resilient as of 2026-08-11.** OpenAlex
    rate-limits by IP and an Actions runner shares its IP, so a mid-run 429
    is routine. `http_json_retry()` backs off (2/4/8s) before giving up, and
    a batch that still fails carries forward the previous run's counts rather
    than writing the entry with no `citations` field - a missing count sorts
    as 0, so a transient 429 used to silently drop ~126 papers to the bottom
    of "Sort by Citations" until the next day's run. The carry-forward is
    deliberately scoped to ids whose *batch failed*, not every id missing a
    count: 6 PMIDs genuinely have no OpenAlex record and must stay blank.
- **Author metrics** below the Publications heading, one line: Google Scholar
  (from `docs/scholar-stats.json`) and OpenAlex (fetched live) - just a gap
  between them, no separator glyph. OpenAlex is desktop-only; mobile shows
  only Google Scholar.
  - `docs/scholar-stats.json` is written by `generate_scholar_stats.py` (one
    plain fetch of the profile page, stdlib only). Google Scholar blocks
    GitHub's runners (HTTP 403), so the daily refresh is a **launchd job on
    Evan's Mac Mini** (`org.evanmayo-wilson.scholar-stats`, daily 07:30, log
    `~/Library/Logs/scholar-stats.log`; set up 2026-10-10) running
    `generate_scholar_stats.py --push`, which
    updates the file on GitHub's `main` via `gh api` without touching any
    local checkout. `.github/workflows/scholar-stats.yml` is manual-only
    (`workflow_dispatch`) - no schedule, so no daily failure emails. If the
    site's count looks stale, check that job first; a one-off fix from any
    of Evan's Macs is `python3 generate_scholar_stats.py --push`.
    History: the Action used the `scholarly` package until 2026-10;
    it was blocked Aug-Sep 2026, then crashed outright from 2026-09-14
    (bibtexparser 2.x removed a module it imports), and the browser-based
    Claude scheduled task that had been backfilling was disabled 2026-08-19 -
    so the site sat at the 2026-08-28 count until 2026-10-10.
- **Year-nav scroll-spy** (Evan, 2026-11-16): every year whose publications are on screen inside `.pub-scroll` is underlined in `.yearnav` (`a.in-view`, second inline script in `build.py`).
- **Viewing stats** (Evan, 2026-11-16): `fetch_web_analytics.py` reads Cloudflare zone analytics (token in Keychain `cloudflare-analytics-token`, never in this public repo) and feeds the Website stats tab of Evan's private Project Desk (through project-manager's src/web_stats.py; a pinned dashboard of its own until 2026-12-11) via the scheduled task `website-viewing-stats` (daily 2:30pm, Evan 2026-12-11; its cron is the record). Visits = header-photo loads (`images/Square_Headshot*`) by non-bot user agents, so **renaming or removing that photo breaks the visit count** - update `GROUPS` in the script with it. History lives in gitignored `.analytics/history.json`; Cloudflare's free plan keeps request detail only ~1 month. **Where visitors are** (Evan, 2026-11-22): the country table drills down to state/region → city and to network, from each photo load's `clientIP` looked up locally in DB-IP's free Lite databases (CC BY 4.0, attribution on the dashboard; cached monthly in `~/Library/Caches/evanmayo-wilson-analytics/`, deliberately outside `.analytics/` so the backup doesn't copy 93 MB a month). IPs are never written; only counts. **Data-centre visits** (Evan, 2026-11-23): photo loads from cloud/web-host networks (`DATA_CENTRE` regex in the script: Amazon, Google LLC, Microsoft, OVH, Hetzner, EGIHosting, M247 …; not Fastly/Cloudflare/Akamai, which are mostly iCloud Private Relay) are left out of `visits` and shown apart as `dataCentreVisits` in daily.json, from 2026-11-02 (the first day with network detail). Region/city rows exclude them too. After editing the list run `--regeo-days 31` to redo stored days. The free plan has no ASN, referrer or region field (`clientASNDescription` is refused), and detail exists only from 2026-11-02 (older days were sampled; backfill keeps a day only if its re-fetched country counts match). **Evan's own traffic** (Evan, 2026-12-11: "exclude my traffic"): everything from his home network is left out of visits, CV opens and downloads (`own_network()`, `is_own()`; counted only as `ownVisits`/`ownCv`/`ownPdf` in history). `.analytics/own_network.json` (gitignored; keep it out of this public repo) holds the provider's name, a salt and a hash per home address; each run adds this Mac's current address only when its provider matches, so the VPN never adds a shared one. His office, VPN and phone off wi-fi still count. `msh-pdfmin` is in `BOT_UA`. **Periods** (Evan, 2026-12-11): the papers and country tables show Today / 28 days / Year (last 365 days) / All time (papers also 7 days); Today = the UTC day up to the refresh, counted in every longer period there, never saved in history or `daily.json`. **Sampled answers:** Cloudflare often answers from a 1-in-10 or 1-in-100 sample even for last week (2 visits came back as 100, 4 as 0), so `fetch_day` retries, and an answer that is sampled or lower than the saved day never replaces it; a sampled Today shows a dash. A `BOT_UA` change needs only a re-fetch for PDFs (`total()` counts people, bots and own together); for visits and CV opens remove those days from history first.
- **Cloudflare Web Analytics** (token in `build.py`, `CLOUDFLARE_ANALYTICS_TOKEN`).
- **Mobile** (≤46rem): `.mobilenav`, a small sticky text nav, is the first
  thing in `<main>` (above the hero) and stays visible while scrolling. The
  hero photo uses a separate, already-cropped-to-face image
  (`images/Square_Headshot_Mobile.png`, `MOBILE_PHOTO` in `build.py`) instead
  of the full chest-up photo. Citation badges, the selection/sort toolbar, and
  the publications year-jump/scroll-box are desktop-only throughout. The
  desktop `.topbar` is hidden entirely on mobile - always just follows the
  system light/dark setting, no theme toggle there.
- **"Research" nav link** (both desktop `.topbar` and mobile `.mobilenav`)
  goes to the top of the page (`#top`, on `<body>`), not to the Research
  section.

## Domain / hosting notes

- Registrar: Tucows Domains Inc. (Squarespace's domain product is a Tucows/OpenSRS
  reseller). Registration is paid through **2027-05-28** - confirmed via
  `whois evanmayo-wilson.org` on 2026-07-15. Domain status was `ok` (unlocked)
  as of the same date, with an EPP/auth transfer code already in hand - see
  [[feedback_domain_transfer]] for the transfer walkthrough given when that
  came up.
- **Nameservers are Cloudflare's** (`*.ns.cloudflare.com`), not Squarespace's -
  confirmed via `dig NS` on 2026-07-15. DNS (apex + `www`) is managed in
  Cloudflare's dashboard and proxied (orange-cloud) in front of GitHub Pages,
  not pointed directly at GitHub's IPs. This means a registrar transfer away
  from Squarespace/Tucows does **not** touch live DNS at all, as long as
  nameservers aren't changed during the transfer.
- Custom domain + HTTPS are set in the repo's Settings → Pages (GitHub still
  needs the apex + `www` configured there regardless of where DNS lives).
- Do **not** cancel the domain registration - it's active and paid through
  2027 independent of the Squarespace *website* plan, which was already
  dropped earlier.

## Gotchas

- **`build.py` restamps the footer "Updated <today>" date on every run**, so a
  rebuild with no content change still shows a one-line diff in
  `docs/index.html`. Don't commit that date-only diff (it falsely implies a
  content update) - `git checkout -- docs/index.html` after an integrity-check
  rebuild. Only let the date advance when the rebuild accompanies a real change.
- **A resolver run can move a button to a stamped copy** (31 Dec 2026: Kahan 2023 went to a repository's JAMA PDF stamped "Downloaded from jamanetwork.com by University of Nottingham user"). After `generate_pub_stats.py`, scan every changed link with `pdftotext` for "Downloaded from" with whitespace collapsed (pdftotext splits the line); nothing in the script checks for stamps.
- **Verify every PDF candidate, no exceptions** - including ones that look
  authoritative (Unpaywall's `url_for_pdf` itself was trusted blindly once;
  a real bug, not hypothetical - see `generate_pub_stats.py`'s docstring).
  Check actual bytes (`%PDF-` magic number), not headers/status/URL shape.
- **CSS `font:` shorthand resets `line-height`** if it appears *after* an
  explicit `line-height` declaration in the same rule (shorthand expansion
  clobbers earlier longhands) - list `font: inherit;` first, then override
  `font-size`/`font-weight`/`line-height` after it, not before.
- A global `[hidden], .hidden { display: none !important; }` utility rule
  exists in the page CSS - any other rule that needs to keep a `[hidden]`
  element in-flow (e.g. a fixed-width slot that should reserve its space
  while invisible) must also use `!important` with higher specificity, or it
  silently loses.
- **SQLite `LIKE` treats `_` as a single-char wildcard** (and is
  case-insensitive by default) - matching a literal underscore-containing
  string (e.g. hunting for `GUI_` in a filename column) needs `ESCAPE` or an
  exact/`IN` match, not a bare `LIKE '%GUI_%'` (that also matches "Guid...").
- A JS `function name(){}` declared inside one branch of an `if/else` isn't
  safe to reference from code that runs *before* the block textually (sloppy-
  mode hoisting is implementation-quirky here) - declare `var name = function(){}`
  above the branch instead and reassign inside it.
- The in-app Browser preview tool is flaky specifically around scrolled
  screenshots (blank captures, hung `scroll`/`scroll_to` calls) and
  `window.innerWidth`/layout reads right after `navigate` (spuriously 0) -
  a fresh tab + a short `wait` usually clears it. `javascript_tool` DOM/
  computed-style reads are reliable throughout; prefer them over screenshots
  for verifying anything precise (alignment, colors, attribute values).
- No test suite or linter exists in this repo - "verify" means: rebuild
  (`python3 build.py`) cleanly, `node --check` the extracted inline
  `<script>` if you touched the JS, and actually load the page (a local
  `python3 -m http.server` + the Browser tool) to confirm the specific
  behavior you changed.

## Common tasks

- **Add a publication:** see "Adding a new paper" above (check for an
  existing in-press/protocol placeholder first).
- **Add a grant** (`content/research.md`): if the grant can be found on NIH
  RePORTER, hyperlink the whole `(FUNDER grant-number)` parenthetical to its
  RePORTER project page - e.g. `[(AHRQ R01HS029877)](https://reporter.nih.gov/search/.../projects)`,
  not just the grant number alone (too subtle to read as a link inside a bold
  heading). Search reporter.nih.gov for the grant number to get the URL.
- **Update bio/research/etc.:** edit the relevant `content/*.md`, rebuild, push.
- **Change layout/colors:** edit `build.py` (CSS is in the page template), rebuild.
