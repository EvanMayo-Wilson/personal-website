# Handoff — evanmayo-wilson.org

_Point-in-time snapshot for picking up mid-project. The durable, always-current
reference is `CLAUDE.md`; if the two disagree, trust `CLAUDE.md` and treat this
as stale._

## 2027-01-01 — Chevance 2022 button to Imperial's Word manuscript (live)

Desk `pw-chevance-apply-0101`, session cli:756ac867. Evan's answer on `pw-chevance-decide-0101` (1 Jan, 10:25 New York): "Use the Imperial manuscript".
- `content/pdf-overrides.json` `pmid:35525252` → `https://spiral.imperial.ac.uk/server/api/core/bitstreams/9d7232ea-bc54-4aef-a631-dce1d27e01fd/content`, `"type": "docx"` (same form as the 3 Word buttons of 31 Dec). Fetched 1 Jan: PK zip with `word/document.xml`, 149,581 bytes, opens "Revised Version of Designing clinically useful psychopharmacological trials"; no "Downloaded from".
- Checks: build clean; `check_publications.py --online` 0 errors; `generate_pub_stats.py`: the only button that moved is this one; KEPT pmid:25258392 (routine); the pmid:24021509 NOTE is still open. Live page checked in Chrome after the push: the button is visible, links the Spiral file, title "Open free full text (Word document) in a new tab".
- Link checklist (Drive `outputs/Website link check.xlsx`): Checklist row # 32 and its "All links" row now carry the Spiral URL and say the change is live; Evan still presses the button in his Guest-window check. Backup of the workbook before the edit: this session's scratch folder.

## 2027-01-01 — Kahan 2023 button pinned; vitamin A 2011 protocol badge (live)

Desk `pw-stamp-followup-apply-0101`, session cli:e6a9c7b7. Evan's answers on `pw-stamp-followup-decide-0101` (reply 10:13 UTC), applied exactly as its `note` gave them.
- `content/pdf-overrides.json` `pmid:38051324` → LSHTM accepted manuscript (fetched 1 Jan: `%PDF-`, 25 pages, CONSORT factorial title, no "Downloaded from" after collapsing whitespace). This closes item (4) of the section below.
- `content/publications.md` PMID 21868478: protocol and Commentary links now one bracket group; the page shows a Protocol and a Commentary badge.
- Checks: build clean; `check_publications.py --online` 0 errors; `generate_pub_stats.py`: the only button that moved is Kahan (ORA → LSHTM); KEPT pmid:25258392 (routine); the pmid:24021509 NOTE is still open. Live site checked after the push (pub-stats.json has the LSHTM link; both badges render).
- No independent review: a two-line change applied verbatim as approved and checked on the live page.

## 2027-01-01 — Chevance 2022 button and the link checklist (nothing on the site changed)

Desk `pw-link-check-prep-0101`, session cli:a3f0b1fd. Evan (1 Jan): the Chevance button shows "Page not found"; he wants a session with him today to check every link and button signed out and off the UNC VPN.
- **Chevance 2022** (pmid:35525252): the only free full text found is Imperial's Spiral repository, the authors' clean revised manuscript as Word (CC BY-NC-ND, public since 2023-05-03; HAL has a record with no file; no Europe PMC copy). Asked on Desk `pw-chevance-decide-0101` (use it / remove the button / keep); the exact override for each option is in that card's `note`.
- **Checklist:** Drive `AI/Projects/personal-website/outputs/Website link check.xlsx`. 1,077 links and buttons on the live site (home page, CV viewer, privacy page, the 337 links inside cv.pdf, and the 167 PDF buttons as the live `pub-stats.json` resolves them): 746 fine by script, 222 DOI links registered but on publisher sites that block scripts (covered by 27 spot checks, one per site), 129 rows for Evan (A 9 script findings, B 59 PDF buttons behind bot walls, C 22 other links scripts could not open or read, D 27 spot checks, E 12 site features; about an hour). His walk-through: Desk `pw-link-check-with-evan` (he ticks Launch when ready; the brief says how to record findings and that fixes go to him first).
- Scripts and raw results (kill-safe, rerunnable): `/Users/evanmw/Code/.bg-scratch/20270101-100814-start-the-personal-website-session-find/` (`inventory.py` → `test_links.py` → `pass2.py`/`pass3.py` → `build_checklist.py`, final results `results5.json`; run with `/Library/Frameworks/Python.framework/Versions/3.14/bin/python3`, which has pypdf and openpyxl). Scratch may be pruned; the workbook's "All links" tab keeps every result.
- Review (Opus, adversarial) of the first workbook: fixed 1 (PDF-button 404s and a psycnet login page went to group A; a Europe PMC 429 retried: real PDF), 2 (Elsevier linkinghub "Redirecting" pages now count as unchecked, with a ScienceDirect spot check; RePORTER, PROSPERO, ORCID and APA pages, built in the browser, go to Evan), 3 (instructions: paste URLs into the Guest window, never click them in Excel, which opens his normal Chrome; press PDF buttons on the live page), 6 (book PMIDs checked by `booktitle`; OSF withdrawn/private counted), 9 (email rows, time estimate), 10 (UNSW Word files opening on a cover letter go to group A). Recorded, not fixed: (5) the workbook is a snapshot: the daily pub-stats run can move buttons (the walk-through brief says to rerun if so); (7) the CV's own DOI links get no title check (check_publications.py covers only the site); (8) OpenAlex links are rewritten by the page's script to the author id, so the inventory tests the static ORCID-filter URL; Dimensions/Altmetric badges are one spot check; (4) was wrong: Evan's approval of the Kahan pin is his 10:13 UTC reply on `pw-stamp-followup-decide-0101`.
- **Recorded, not fixed** (all on the checklist, group A): (0) the Springer PDF for the 2026 BMC Medicine TIME paper (10.1186/s12916-026-05296-8) answers 404 / a challenge page; the UNSW Word files for pmid:34740399 and 34474960 (32 MB) open on a cover letter to the editor; the APA JARS 2018 button (psycnet) opens a web page, probably a login; (1) hosted one-page Lancet letters look incomplete: `docs/papers/10_1016_s0140_6736_13_61739_0.pdf` (vitamin A in Indian children, 2013) ends mid-sentence; `10_1016_s2215_0366_16_30098_0.pdf` (NICE clozapine, 2016) starts mid-way through another letter; (2) the wCCA 2025 Cambridge PDF button answered 503 twice; (3) the CV's SciELO link (doi 10.5123/s1679-49742022000200033) times out at scielo.iec.gov.br; (4) Kahan 2023's stamped ORA button, fix approved and queued (Desk `pw-stamp-followup-apply-0101`, not yet run at 16:30 UTC); (5) `privacy.html` is linked from nowhere on the home page; (6) Drive `outputs/`: `Hosted PDFs cut to first page_20261231.docx` is not in the README table (pre-existing).
- Lessons for link checks: PubMed answers scripts 203 with a bot page (check PMIDs through E-utilities `esummary`; book PMIDs have `booktitle`, not `title`); OSF pages are built by script (check `api.osf.io/v2/{preprints,nodes,registrations}/<id>/`); link.springer.com now serves some PDFs to scripts as a "Client Challenge" page; a doi.org 302 proves the DOI is registered even when the publisher 403s. Imperial's Spiral item pages answer scripts 429 (web firewall): its OAI-PMH `metadataPrefix=ore` record lists the files, and `/server/api/core/bitstreams/<id>/content` serves them.

## 2026-12-31 — Protocol links and stamped PDFs (Evan's answers on Desk `pw-drift-web-pdf-decide-1231`)

Desk `pw-drift-apply-0101`, session cli:5434bf7a. Report with the lists: Drive `AI/Projects/personal-website/outputs/Website drift and stamped PDFs.md`.
- Part 1 "Make the 10 changes": 9 unlinked `[Published protocol]` notes now link the Cochrane protocol DOI (8 new Protocol badges; vitamin A BMJ 2011's shows as an inline link, because badges come only from an entry's last bracket group, there the Commentary); the gabapentin results entry's protocol link is `doi.org/10.1136/bmjopen-2020-047785`. cv-and-biosketch `drift-check-accepted.json`: the 10 pending keys went stale and were removed (backup in this session's scratch folder).
- Parts 2-3: 13 `content/pdf-overrides.json` entries: 6 point at free unstamped copies (Europe PMC, Carolina Digital Repository, Reading; each fetched 31 Dec: `%PDF-`, right title, no stamp), 7 are null (no button).
- Part 4 and the 13 above: 30 stamped files deleted from `docs/papers/` (still in git history; not rewritten). A rescan of the 64 files left finds no stamp naming a reader or institution (one "by guest", below).
- Checks: `check_publications.py --online` 0 errors; `generate_pub_stats.py` run (34 hosted buttons, no dangling `/papers/` link).
- Review (Opus, adversarial) found: the `generate_pub_stats.py` run moved Kahan 2023 JAMA (pmid:38051324) from the LSHTM manuscript to Oxford ORA's JAMA PDF, stamped "Downloaded from jamanetwork.com by University of Nottingham user" (Unpaywall lists ORA first, same tier, so `keep_last_good()` does not hold the old link). Live; needs a new override, so asked: Desk `pw-stamp-followup-decide-0101` (with the vitamin A badge regrouping). Also pmid:25258392 moved between two unstamped copies (routine). Lesson: stamp scans covered only `docs/papers/`; linked PDFs are never scanned and nothing in `generate_pub_stats.py` checks for stamps.
- Recorded, not fixed: (0) `docs/papers/10_1098_rsos_221093.pdf` is stamped "by guest" (names no one, backs no button); the 31 Dec regex missed it because pdftotext splits the line (collapse whitespace before matching); (1) drift check now lists the Vitamin A BMJ 2011 Commentary (bmj.d5294) as website-only, like the 18 other website-only commentary and co-publication links it already listed (they were hidden behind the old protocol pairing); (2) 30 unstamped files in `docs/papers/` back no button (pre-existing); (3) the pmid:24021509 NOTE above is still open; (4) link check run `cv-and-biosketch/bibliography-review/runs/2026-12-31-link-check-pw-drift`: the changed links passed except the spin-for-harms UNC copy (pypdf could not parse it; fetched here: %PDF-, 16 pages, right title, no stamp); its 3 fails are the earlier session's Word-file overrides (OSF, 2 UNSW), which the checker reads as "not a PDF".

## 2026-12-31 — Eight one-page hosted PDFs replaced (live)

Desk `pw-hosted-pdf-replace-run`, session cli:58afa40a. Evan chose "Replace all as suggested" on Desk `pw-hosted-pdf-replace-decide` (31 Dec); table: Drive `AI/Projects/personal-website/outputs/Hosted PDFs cut to first page_20261231.docx`.
- `content/pdf-overrides.json`: 8 entries (pmid 34740399, 25939032, 23810026, 30826377, 37562729, 37871835, 34474960, 35525252). Clarke 2015 (25939032) is null: no button. The 3 Word targets carry `"type": "docx"`; `generate_pub_stats.py` now passes an override's `type` through (it was hard-coded "pdf").
- The 8 one-page files are deleted from `docs/papers/` (Elsevier first-page previews; still in git history).
- UNSW: the table's `/bitstreams/<id>/download` URLs are DSpace's JavaScript page; the overrides use the same files' direct `/server/api/core/bitstreams/<id>/content` URLs (fetched, real .docx).
- Checked: each of the 7 targets fetched and read (title or opening text matches); Chevance's ScienceDirect accepted manuscript answers scripts 403 and Chrome sends it through the UNC proxy, so only Unpaywall vouches for it (publisher, acceptedVersion). Check it off the proxy. Local page: 3 Word buttons, Clarke hidden. `check_publications.py --online` 0 errors.
- Review (Opus, adversarial), recorded, not fixed: (1) pre-existing: override records carry no `in`/`src`, so if an override is later removed, `keep_last_good()` can keep its old link indefinitely while it still answers (fix: write `src` for override records, or return the new result when the previous record has no `in`); (2) nothing checks override links after today (`check_publications.py` never reads `pdf-overrides.json`); (3) Chevance's ScienceDirect link is unverified (browser check off the proxy); (4) `pdfRank` in build.py's live fallback refuses `nihms` and `osf.io` copies as not honest, but Evan approved two NIH manuscripts and the OSF preprint here: the rule and these overrides now disagree; (5) old `/papers/` URLs of the 8 now 404 (nothing in the repo or CV links them).
- Pre-existing NOTE from the run, not acted on: pmid:24021509 is hosted in `docs/papers/` but free at the publisher (`https://www.psychiatrist.com/read-pdf/1219`); needs a person to check that link before an override.
- `python3` (Homebrew) and `python3.14` lack `markdown` here; `/Library/Frameworks/Python.framework/Versions/3.14/bin/python3` has it.

## 2026-12-26 — Commentary badges (live)

Desk `pw-commentary-badges-build`, session cli:b7a95a7a. Evan approved the 19 as listed (AskUserQuestion, 26 Dec; the 18 unmarked rows plus row 29); the Nature 2018 editorial was not added.
- build.py: "commentary" kind (link text "commentary"/"editorial"), speech-bubble icon, label Commentary; sub-entries get their own badge row. CLAUDE.md step 8 documents it.
- Checks: build clean, `check_publications.py --online` 0 errors, 19 `os-commentary` badges, other badge counts unchanged; Opus review found nothing blocking.
- Review notes, not fixed: `nested_badges` badges before its no-PMID/DOI early return (a sub-entry without either would lose badges); a link like "Commentary on the data" would lose its data kind; `cut = e.find("<ul>")` assumes a parent's bracket group precedes its nested list. Still to eyeball off the library proxy: Nat Hum Behav editorial (shared issue only) and the JAMA Netw Open commentary (2026.50022) on Ninan.
- Lessons: PubMed "Comment in" links lag (the JAMA Netw Open commentary was unlinked 4 days after publication; JAMA invited commentaries are typed "Journal Article"). OpenAlex citing works in the same journal within a year, plus a web search, found 11 more.

## 2026-12-26 — Commentary badges: Evan's comments on the list answered (not live)

Desk prompt p-my4df3fc, session cli:157185df. Nothing on the site changed; the build is the next session's (Desk `pw-commentary-badges-build`).
- **His marked list** (4 comments) is filed in Drive `AI/Projects/personal-website/outputs/Commentaries on publications_EMW.docx`
  (new Drive folder for this project's documents); the review copy is gone from `Evan Review/`.
- **Row 29 "Add this one":** Nat Hum Behav editorial "Diverse views show pathways to improvement" (10.1038/s41562-018-0304-9,
  same issue, 2(2):93) on Mayo-Wilson & Dickersin 2018. Added to the kit's `ITEMS`: 19 links now (18 + this one).
- **Rows 38-39 "Show me the paper if we have it":** Springer Nature's site answers 503 (outage). The 2018 Nature editorial
  (10.1038/d41586-018-02563-4) was read in the Internet Archive copy: it names the TOP paper once, as the guidelines the Nature
  journals signed; not about the paper. Not added unless Evan says so (asked in the build session's single question).
  Peterson 2021 (10.1038/d41586-021-01509-7) is paywalled and not in his EndNote libraries: Desk `pw-peterson-springer`.
- **Row 43 "counted again below":** rows 43 and 44 are two different JCE Editors' Choice columns (Dec 2023, vol 164 A1-A2, Tricco &
  McGowan; Mar 2024, vol 167, Tovey & Pieper); OpenAlex lists the gabapentin paper in both reference lists. Neither goes on the site.
- Lesson: the Internet Archive serves free nature.com pages while the site is down; publisher pages behind bot walls, and archived
  copies of paywalled PDFs, are refused by this machine's auto-mode check, so don't try them.

## 2026-12-22 — PDF buttons: the publisher's free copy (live)

Desk prompt p-mxw6pgsw (Evan, 20 Dec: publishers should see the reads; the Download button should save citations only), session cli:23fe7af4.
- **Live since 22 Dec:** Evan approved the list on Desk `pw-publisher-pdfs-approve` ("Approve all 67", 22 Dec 14:56; list:
  https://claude.ai/artifact/HfLBQ7fKSFj4nKxAmPLG4G). Check: `git log --oneline -1 --grep "Approve all 67"`.
- **What changes:** 67 papers whose published version is free at the publisher (Unpaywall `host_type` publisher, `publishedVersion`)
  get a `content/pdf-overrides.json` entry with the publisher's PDF: 48 were hosted in `docs/papers/`, 12 linked a repository or preprint,
  7 had no button. 3 more already at the publisher are pinned. 54 hosted papers stay. The hosted files stay on the server.
- **Download button:** already citations only (RIS, BibTeX, EndNote, CSL-JSON, text); unchanged.
- **Verification limits:** only 15 of the 67 links pass the script's `%PDF-` check; the rest are bot-walled (Cloudflare, Incapsula, AWS WAF).
  Evan's Chrome rewrites publisher URLs to `*.libproxy.lib.unc.edu`, so Chrome cannot show public access either.
- **Review** (Opus, adversarial): 7 findings. Fixed: Campbell (10.4073) DOIs now resolve to SAGE, not Wiley (9 links); two ScienceDirect
  "free" copies were accepted manuscripts, so those keep the hosted copy; `publisher_oa_pdf()` needs `publishedVersion`; the APA link.
  Not built: a recurring check of override links (bot walls make it report "needs a person"); NOTE lines show only when someone runs the
  script, not in the Action's log.
- **Recorded, not fixed:** some hosted PDFs look like the first page of a full article only (1 page, ~500-900 words): e.g.
  `10_1016_j_jclinepi_2023_08_004.pdf`, `10_1016_s2215_0366_22_00041_4.pdf`; list with
  `cd docs/papers && for f in *.pdf; do echo "$(pdfinfo "$f" | awk '/^Pages/{print $2}') $f"; done | sort -n | head -25`. Desk `pw-hosted-pdf-first-page`.

## 2026-12-11 — Viewing stats: Evan's own traffic left out

Evan, 11 Dec ("exclude my traffic from these analyses"), project-manager session "who is behind the paper-download spikes". How it works: `CLAUDE.md`, "Evan's own traffic".
- **Finding:** the ~100-download days (30 Nov, 3 and 10 Dec) were the CV project's link checker (`link_check.py`, run by the Thursday
  `publication-record-weekly` task) opening every hosted PDF as Safari: 85-91 of each day's 105-119. 4 Dec was mostly one scraper; 7 Dec, `msh-pdfmin/1`.
- **History corrected** (copy from before: `.analytics/history.pre-own.json`): 22 Nov-10 Dec by network address; visits of 2-20 Nov by network
  name (29 visits, `ownBy`), an inference: every visit from that provider that could be checked later was his. CV opens and downloads before
  22 Nov could not be checked (Cloudflare's detail is sampled by then), nor the
  downloads of 1 and 5 Dec (still sampled after 10 tries; the 5 Dec one is retried by each run until 13 Dec).
- **Review** (Opus, adversarial): 8 findings. Fixed: a re-fetch that no longer recognises his address keeps the saved day (`fetch_day`); comparisons start
  at 22 Nov. Not built: remembered addresses never expire.
- `link_check.py` now names itself when it opens this site's files, so it counts as a bot from any network.

## 2026-12-11 — Viewing stats: Today / 28 days / Year / All time columns

Desk step `prompt-p-mxit64fk` (cli:9ca77daf). Both tables on https://claude.ai/artifact/8kmmuNGYc2Wx11GtWBixMi have the new columns
(papers keep 7 days too). `fetch_web_analytics.py` writes `today`/`last28`/`lastYear`/`allTracked` per row; the scheduled task is unchanged.
- **Provisional choices:** "cost counts" read as the counts in both tables; Year = last 365 days, not calendar year; Today = the UTC day
  up to the last refresh (daily ~2:30pm), headed with its date once that day is over.
- **Sampling fix (Evan's answer, 11 Dec, "Fix it now"):** a Cloudflare answer that is sampled, or lower than the saved
  day, is retried and never replaces it; a sampled Today is left out and shows a dash.
- **Done (11 Dec):** the task now runs daily (cron `30 14 * * *`). The stats moved to the Website stats tab of the Project Desk on 11 Dec; the old pinned dashboard is no longer updated.
- **History repaired** (`.analytics/history.json`, Mac mini): 17 Nov had been overwritten with 0 visits; restored from
  `history.pre-dc.json` (7 visits, 4 after data centres). It is the only day that differed from that backup.
- **Review** (Opus, adversarial): 7 findings, 7 fixed (the schedule itself is the Desk decision).
- Recorded, not fixed: `DATA_CENTRE` misses names that don't start with the company ("Hangzhou Alibaba Advertising Co.,Ltd.",
  "Shenzhen Tencent Computer Systems Company Limited", "HUAWEI INTERNATIONAL"), so most of China's visits are probably automated.
- Six replaced data files are still in the dashboard's asset store (an unattended delete is declined); nothing uses them:
  `0f5a25f4…`, `78ee887c…`, `3d531195…`, `a9afaf6d…`, `f99c7b2d…`, `9d60cc3e…`.

## 2026-11-24 — Viewing stats: data-centre visits shown apart

Desk step `pw-datacentre-visits`. `fetch_web_analytics.py`: `DATA_CENTRE` network regex; `daily.json` has `dataCentreVisits`, `visits` excludes it (from 2026-11-02); countries/places exclude it; `--regeo-days N` redoes stored days.
- Last 7 days (17-23 Nov): 57 visits before, 44 after (13 data-centre). 28-day data-centre total: 42.
- Dashboard: page (KPI line, tooltip, notes bullets) and new daily/countries files published; page not seen rendering (no open tab).
- Pre-change history backup: `.analytics/history.pre-dc.json` (gitignored). Not pushed.

## 2026-11-23 — Viewing stats: where visitors are (state/region → city, network)

Session "machine-config: traffic page geo drill-down" (cli:d0b09725), Desk step `prompt-p-mwsdi87u`.
- `fetch_web_analytics.py` (`fb73dea`, review fixes `e1a3504`): photo-load `clientIP`s looked up locally in
  DB-IP Lite (CC BY 4.0) → `places`/`networks` per day in `.analytics/history.json` (Mac mini); IPs never written.
  `countries.json` rows now carry `key`/`level` (country, region, city, network). The scheduled task needs no change.
- Dashboard https://claude.ai/artifact/8kmmuNGYc2Wx11GtWBixMi: "Where visitors are" expandable table, notes
  bullet with DB-IP attribution. Detail from 2026-11-02 only; earlier visits show as "No location detail".
- Free plan refuses `clientASNDescription`, referrer and region fields; counties exist in no free source.
- Not pushed (public repo): check with `git status -sb`; see Desk `mc-push-publish-cv-path`.
- Finding, not acted on: many "visits" come from data-centre networks (Amazon/Ashburn, Google LLC, EGIHosting, M247),
  so the visit count includes automated browsers; Fastly/Cloudflare are probably iCloud Private Relay users.
  See them by expanding United States → Networks on the dashboard.

## 2026-11-18 — Desk sweep: PDFs, checker, EndNote, profiles (READ FIRST)

Session "personal-website: outstanding Desk work" (Opus 5.5). Re-derive status with the commands, not this text.

- **Ninan 2026:** still not on PubMed or Crossref as a JAMA Netw Open article (checked 2026-11-18;
  `curl -s "https://api.crossref.org/works?query.author=Ninan&query.bibliographic=outcome+definitions+registrations&filter=from-pub-date:2026-09-01&rows=5"`).
  Entry unchanged; this is the one open site item (Desk `personal-website` claude_next).
- **Checker:** `python3 check_publications.py` and `--online`: 175 entries, 0 errors, 0 warnings. The 7
  offline warnings of 11-04 were cleared by `6a1ae93` and later fixes.
- **EndNote (Desk `pw-endnote`, done):** TOP 2025 and the npj automated-approach paper are in both Drive
  libraries with PDFs since the 2026-10-20 rebuild, and both have site PDF buttons. The repo's local
  `Papers/` library is the old July copy; the live libraries are under `~/My Drive/Endnote/`.
- **PDF buttons (`bbd7a4d`, `d9a9dd7`, `5e4efbc`):** CD010544 links the UNC CDR copy; the 3 NICE
  monographs link NICE's own full-guideline PDF (`nice_full_guideline_pdf()`; Bookshelf is bot-walled);
  the NASEM 2022 letter report is hosted in `docs/papers/` (Evan's approval). Still none (no legal copy):
  Puljak 2026 (Elsevier closed), the APA and Russell Sage chapters, the HomVEE MetaArXiv preprint (OSF
  serves only a .docx). If the daily Action can't reach nice.org.uk the NICE buttons will drop: check
  `python3 -c "import json;print(json.load(open('docs/pub-stats.json'))['pmid:29718639'])"`.

## 2026-11-04 — refresh from the 27 Oct–4 Nov work (READ FIRST)

Doc-only refresh; no site change. Everything below is committed on `main`; tip at writing was
`6d12490` (run `git log -1` for the current one). The daily stats commits are noise.

- **Publications (27–30 Oct):** accuracy and style pass against PubMed/Crossref, six preprints
  added (`719d310`); Handbook of Research Synthesis chapter (2019) and the NASEM 2022 letter report
  added, Ninan 2026 noted as accepted at JAMA Netw Open (`6aad8ad`); Das 2026 published, JAMIA Open
  9(5):ooag197, PMID 42960168, medRxiv preprint kept as a bracket link (`c886f33`).
- **2 Nov:** MUDS PCORI report (PMID 37043591) moved from 2017 to 2018, its issue year (`3b9d5aa`).
- **4 Nov:** Teaching page course code EDIP 720 -> EPID 702, on Evan's approval (`0cb6b83`).
- **New checker:** `check_publications.py` (PubMed/Crossref accuracy plus house-style lint);
  `--online` compares with PubMed. Deliberate deviations go in `content/citation-exceptions.json`
  (NICE titles kept by Evan's decision, `489bee4`). The rules are in `CLAUDE.md` "Accuracy rules".
- **Privacy page** for the AI Drive Retention OAuth app: noindex and unlinked (`cde8270`).
- **Scholar stats:** the Mac Mini launchd job is the only scheduled writer; the Action is
  manual-only (`40faaaa`, `a5add83`). Details in `CLAUDE.md`.
- **Check at writing:** `python3 build.py` builds cleanly (159 publications, 21 years, 124 with
  PMIDs); `check_publications.py` offline: 173 entries, 0 errors, 7 warnings (not triaged here).
- **Still open:** update the Ninan 2026 entry once its JAMA Netw Open citation appears. The July
  items below (PDFs for Cloudflare-blocked articles; EndNote references for the TOP statement and
  the npj paper) are unchanged.

---

## 2026-07-22 — post-migration cleanup (READ FIRST)

Second session on this date, after the workspace move below. Deleted files that
were migration-era leftovers or local junk; **no change to the live site** (none
of the removed files feed `build.py`). All committed + pushed to `main` in
**`68d2fd1`**.

- **Removed from the repo (tracked; recoverable from git history):**
  - `GUIDE.md` — the one-time migration walkthrough (domain lookup, cost,
    deploy, DNS repoint). Superseded by `CLAUDE.md`, and partly stale (it still
    described NS1/`*.nsone.net` nameservers; the site is on Cloudflare now).
  - `squarespace-support-email.md` — an obsolete 14-July support-email draft
    about a nameserver-propagation snag during the migration; long resolved.
- **Deleted from disk only (were gitignored — not in any commit):**
  - `ordering-preview.html` — a 412K one-off preview from the publication-
    ordering work; not part of the site.
  - Six `.DS_Store` files and `__pycache__/` — macOS/Python junk, auto-regenerated.
- **Pruned three dead `.gitignore` entries** for files no longer on disk:
  `site-classic/`, `site-refresh/`, `ICANN Lookup.pdf`.
- **`git gc`** — packed 438 loose objects; `.git` shrank 64.7 → 58.4 MiB
  (modest, since the `docs/papers/` PDFs already in history are compressed).
- **Kept deliberately** (surfaced, confirmed): `Papers/` (823M EndNote library,
  gitignored — source of `docs/papers/`), `docs/papers/`, top-level `images/`
  (build copies it into `docs/images/`), `content/`, `.github/`, the build
  scripts, `CLAUDE.md`, `HANDOFF.md`.

## 2026-07-22 — workspace move

The repo was **relocated** as part of a workspace reorg:

- **New path:** `~/Code/personal-website` (was `~/Code/personal-website` at
  session start, and historically `~/Claude/Personal website` — that old path
  no longer exists).
- **Remote:** `https://github.com/EvanMayo-Wilson/personal-website.git`
  (`origin`, fetch + push) — confirmed.
- The repo **briefly passed through Google Drive** during the move.
  **Integrity was verified before committing:**
  - `git fsck` → exit 0, only **dangling commits** reported (normal
    GC-pending objects from past amends/rebases; no `error`/`missing`/`corrupt`
    /`broken` entries).
  - `git status` → clean working tree on `main`, up to date with `origin/main`.
  - Functional check: `python3 build.py` runs cleanly and reproduces the
    committed `docs/index.html` exactly apart from the footer's build-date
    stamp (expected). The pipeline survived the round-trip intact.
- **Path audit** (`grep /Users/evanmw/Claude` and `Projects/cv/source`): **no
  tracked build/script/content file contains a hardcoded old path** — the site
  code uses relative paths. The only stale-path hits were this HANDOFF (now
  rewritten) and files inside the untracked local `Papers/` library backups
  (Evan's personal data — deliberately not touched).
- **`.gitignore` hardened:** `Papers/` and `docs/images/Square_Headshot.jpeg`
  are now ignored. Both were always *meant* to be untracked/local-only (CLAUDE.md
  already described `Papers/` as "gitignored"), but weren't actually ignored —
  a real risk of accidentally publishing Evan's EndNote library via `git add -A`.
  Files remain on disk; `generate_pub_stats.py` still reads `Papers/`.

**This session did NOT change the site.** Its actual work was on **Larissa's
website** (a sibling project), not this repo — see next note.

### Larissa's website (sibling project — for cross-reference)

This session's work happened in Larissa Jennings Mayo-Wilson's site, now a
sibling repo freshly cloned at **`~/Code/larissa-website`** (remote
`EvanMayo-Wilson/larissa-website`, private). What landed there (all committed +
pushed to its `main`, tip `4660399`): section-divider waves changed to a uniform
`6vw` height to match the live Squarespace site, and the Research grant order
verified as already-correct (no change). That repo's own `HANDOFF.md`/`CLAUDE.md`
have the details. **Nothing about it needs doing from this repo.** Its one open
item is publishing (GitHub Pages intentionally OFF, needs Evan's go-ahead).

## What this project is

Evan Mayo-Wilson's academic personal site — static HTML generated by `build.py`
from `content/*.md`, served from `docs/` via GitHub Pages at
`https://www.evanmayo-wilson.org`. No test suite/linter/branching model: direct
commits to `main`, plus two scheduled Actions that auto-commit
(`scholar-stats.yml` weekly, `pub-stats.yml` daily). Because of those Actions,
**always `git pull --rebase` before pushing.**

## Current state

- Branch `main` (no session branches — this repo commits direct to `main`),
  clean working tree. Current tip: **`68d2fd1`** (post-migration cleanup); the
  workspace move was `db3e443`.
- **Verification (no test suite/linter exists):** `python3 build.py` builds
  cleanly — 147 publications across 21 years, 120 with PMIDs; unchanged by the
  cleanup (removed files aren't build inputs). Date: 2026-07-22. `.git` was
  repacked with `git gc` (438 objects, ~58 MiB packed).
- Intentional local-only files (gitignored): `Papers/` (Evan's EndNote
  library, the source of `docs/papers/` PDFs) and
  `docs/images/Square_Headshot.jpeg`.

## Top 3 next steps

1. **Nothing is pending on the site itself** — no open bugs known. First real
   action next session: `cd ~/Code/personal-website`, `git pull --rebase`, read
   `CLAUDE.md`, and ask Evan what he wants next.
2. If Evan supplies more redistributable PDFs for Cloudflare-blocked articles
   (SAGE/JAMA/BMJ/Wiley-Cochrane/PMC), drop them in `docs/papers/<doi-slug>.pdf`
   and re-run `generate_pub_stats.py` — but only when asked.
3. Two supplied papers (the TOP statement, the in-press "npj automated approach"
   paper) still have no reference in the EndNote library and sit in
   `Papers/PDFs to attach/`; creating those EndNote references is Evan's to do
   (hand-editing EndNote's SQLite DB risks corrupting its index).

## Gotchas

- **`git pull --rebase` before every push** — the daily/weekly Actions
  auto-commit, so the remote is often ahead.
- **Never commit `Papers/`** — Evan's personal EndNote library (now gitignored,
  but be careful with `git add -f`). Not all its PDFs are redistributable.
- The rest live in `CLAUDE.md`'s own "Gotchas" section (read it first): verify
  every PDF candidate incl. `url_for_pdf` against the `%PDF-` magic number; CSS
  `font:` shorthand resets `line-height` if placed after it; the site-wide
  `[hidden]{display:none!important}` rule needs `!important` to keep a hidden
  element in-flow; SQLite `LIKE` treats `_` as a wildcard; a `function` declared
  in one `if`/`else` branch isn't reliably hoisted for earlier use.
- No test suite/linter — "verify" = rebuild cleanly, `node --check` the
  extracted inline `<script>` if you touched the JS, and load the page.

## Environment

- macOS, Python 3 (`pip3 install markdown` once), Node available for
  `node --check`. No build/bundle step — JS lives inline in `build.py`.
- `generate_pub_stats.py` / `generate_csl_cache.py` hit public keyless APIs
  (Unpaywall, OpenAlex, NCBI, Crossref). One Cloudflare Analytics token is
  already in `build.py`. No secrets required for the build.

## Resume instruction (paste to start a fresh session)

```
Continuing work on evanmayo-wilson.org at ~/Code/personal-website
(remote: EvanMayo-Wilson/personal-website.git; the repo moved here from
~/Claude/Personal website in a workspace reorg).

cd ~/Code/personal-website, run `git pull --rebase` (scheduled Actions
auto-commit, so main is often ahead), then read CLAUDE.md first — it's the
single binding house-style + feature reference — and HANDOFF.md for the move +
cleanup notes. Direct commits to main; no branches. No open site bugs at handoff;
ask Evan what's next. (Larissa's separate site lives at ~/Code/larissa-website
and is fully handed off there — nothing to do from this repo.)
```
