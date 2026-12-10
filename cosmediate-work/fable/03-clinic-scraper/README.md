# Clinic scraper

Asana: 1205173239196824 "Clinic Scraper" - "Scrape all clinics in The Netherlands - we need to know
which booking platform / system they currently use."

Status: code and tests are complete and pass (49 tests). **No live run has been done**: the build
environment blocks outbound access to clinic sites and to the OpenStreetMap API, so the vendor
signatures are untested against real pages. The first job for the team is the 20-site sample run below.

## What it does

1. **Discover** clinics: OpenStreetMap (Overpass API) query for NL, or a manual seeds CSV.
2. **Crawl** each clinic site politely: home page plus up to 3 internal pages that look like
   "afspraak maken / boek online". Never fetches the booking vendor's site.
3. **Fingerprint** the booking system from embed scripts, iframes, links and HTML markers.
4. **Extract** basic datapoints: name, phone, address, postcode, KvK number, category, hint of multiple locations.
5. Write one CSV row per clinic; `report` prints the market-share table.

## Usage

```bash
pip install -r requirements.txt
python -m pytest -q                                   # 49 tests, all offline

# 1. seed list from OpenStreetMap (one request to overpass-api.de)
python -m cosmediate_scraper discover --out data/seeds_osm.csv

# 1b. optional: seed list from the KVK APIs (needs a key from developers.kvk.nl; untested against the live API)
KVK_API_KEY=... python -m cosmediate_scraper discover-kvk --out data/seeds_kvk.csv --max-profiles 500

# 2. small sample first: max 20 sites, 5 s between requests per host (defaults)
python -m cosmediate_scraper run --seeds data/seeds_sample.csv --out data/clinics_sample.csv --max-sites 20

# 3. market share
python -m cosmediate_scraper report data/clinics_sample.csv

# 4. check the sample against sites whose system you know (truth.csv: website,booking_system)
python -m cosmediate_scraper evaluate data/clinics_sample.csv data/truth.csv

# fingerprint one saved page, offline
python -m cosmediate_scraper detect tests/fixtures/multi_system.html --url https://example.nl/
```

`data/seeds_sample.csv` holds 6 clinic sites found through web search during research. It is a
starter list only; the names and URLs were not opened or verified.

## Layout

| File | Purpose |
|---|---|
| `cosmediate_scraper/fingerprints.py` | 45 vendor signatures, scoring, `detect()`, `merge()`, `summarise()` |
| `cosmediate_scraper/fetcher.py` | `PoliteFetcher` (robots.txt, crawl-delay, per-host rate limit, 2 MB / 15 s caps) |
| `cosmediate_scraper/extract.py` | JSON-LD + text extraction of clinic datapoints, category keywords |
| `cosmediate_scraper/sources.py` | Overpass query, seeds CSV loader, de-duplication by website host |
| `cosmediate_scraper/sources_kvk.py` | KVK Zoeken + Basisprofiel client: name-keyword search, SBI filter, website, staff count, non-mailing flag |
| `cosmediate_scraper/crawl.py` | Per-site crawl producing one output row |
| `cosmediate_scraper/__main__.py` | CLI: `discover`, `discover-kvk`, `run`, `detect`, `report`, `evaluate` |
| `tests/` | Fingerprint tests on HTML fixtures, crawl tests with a fake fetcher, robots and rate-limit tests |

## How detection is scored

| Evidence | Score | Example |
|---|---|---|
| embed | 0.95 | `<script src="https://static-widget.salonized.com/loader.js">`, `<iframe src="https://x.clinicminds.com/...">` |
| link | 0.80 | `<a href="https://www.treatwell.nl/salon/...">Boek nu</a>` |
| marker | 0.60 | `class="salonized-booking"`, `amelia-app-booking` |
| mention | 0.30 | the word "Treatwell" in body text only |

A clinic is attributed to a system only at 0.60 or higher. Below that it is `none_detected`
(category `contact_only` if a phone, e-mail, WhatsApp link or form was found), and weak mentions go
to `booking_other` for manual review. On equal scores the agenda software wins over a marketplace
(Salonized over Treatwell), because a clinic on Salonized often also lists on Treatwell.

Systems covered: Clinicminds, Pabau, Medicore, Skinadmin, Clinic-Pro, The Clinic Organizers, Wio Clinic, Cliniko, Crossuite, Aesthetic Record, Consentz, Jane, Doctolib,
Zenoti, Salonized, Phorest, OnlineAfspraken.nl, Planobook, MijnSalon, SalonNet, Salonhub, Salonkee,
Timely, Mindbody, Vagaro, Square Appointments, Treatwell, Fresha, Booksy, Planity, Calendly,
SimplyBook, Setmore, Acuity, Cal.com, Reservio, Planway, Microsoft Bookings, Google appointment
schedules, HubSpot Meetings, and the WordPress plugins Amelia, Bookly, LatePoint, Simply Schedule
Appointments and WooCommerce Bookings.

## Known limits

- Medicore's patient portal runs under another product name (Wellbee) on a host we do not know; clinics on
  Medicore will show as `none_detected` until a signature is added.

- **Most signatures are unverified.** Confirmed from vendor documentation: Salonized's
  `static-widget.salonized.com/loader.js` and `#sz-booking-toggle` anchor. Treatwell documents an iframe
  widget on a treatwell.co.uk address (the exact host was not seen; any `treatwell.*` host matches). Not confirmed: `connect.pabau.com`, `*.clinicminds.com` and the
  `salonized-booking` class, which come from memory of vendor embeds. Check a handful of known customers per vendor
  and correct the patterns. The domains for Planobook, SalonNet, Salonhub, MijnSalon, Medicore, Skinadmin, Clinic-Pro, The Clinic Organizers and Wio Clinic are guesses.
- **The fixtures are synthetic**, written to mirror documented embed patterns. Replace or extend with
  saved real pages after the first live run (see `tests/fixtures/README.md`).
- **No JavaScript rendering.** Widgets injected by a tag manager or after a click are missed. Expect a
  share of false "none_detected". Option: second pass with Playwright only for `none_detected` rows.
- **Phone-only clinics** look the same as clinics whose booking widget we failed to see. Hand-check a
  random 30 `none_detected` rows to estimate the miss rate before quoting market shares.
- OSM coverage of cosmetic clinics is partial. It is a free first source, not the full list.

## Politeness and legal rules built in

- Identifies itself: `CosmediateResearchBot/0.1 (+https://cosmediate.nl/bot)`. **Publish that page with
  a contact address and an opt-out before a real run.**
- Obeys robots.txt (Disallow and Crawl-delay), also for the target host of a redirect. robots.txt returning 401/403/5xx or a network error
  means the host is skipped.
- Minimum 5 s between requests to one host, max 4 pages per site, 2 MB per page, GET only, no forms,
  no logins, no cookies carried between sites.
- `--max-sites` defaults to 20. Hard ceiling 2000.
- Stores business contact data only. Do not add scraping of staff names or personal e-mail addresses.
  Sole proprietors are natural persons under the AVG, so record a legitimate-interest note before
  storing owner names, and honour removal requests.
- Do not scrape Treatwell, Fresha, Kliniekervaringen, ZorgkaartNederland or Google Maps listings:
  their terms forbid it and their listings are protected databases. Use them for manual spot checks.

## Datapoints from the ticket: where each one comes from

| Datapoint (Lizza's list) | Source | Automated here? |
|---|---|---|
| Clinic name | OSM / JSON-LD / page title | Yes |
| Address, phone | OSM / JSON-LD / tel: link / postcode regex | Yes, best effort |
| Category (plastic / cosmetic / dermatology / dentistry) | Keyword count on the home page | Yes, rough |
| Clinic size (multiple clinics?) | Count of distinct postcodes on the home page (`location_count_hint`) | Hint only |
| Booking system | Fingerprinting | Yes |
| KvK number | Regex on the site footer | Yes, when published |
| Clinic owner | Not in the KVK Basisprofiel as a person for most legal forms; "over ons" page or a paid KVK extract | No. Personal data, do manually for target clinics |
| Certificates | ZKN keurmerk member list, NVCG / NVPC / NVDV member registers, BIG register lookup per practitioner | No. Manual or a separate, permission-based import |
| Employee size | KVK Basisprofiel `totaalWerkzamePersonen` (about EUR 0.02 per request) | Yes, in `discover-kvk` output (untested live) |
| Organic / paid traffic | Similarweb, Semrush or Ahrefs API (paid) | No. Buy one month of a tool and export for the top 200 |
| Revenue (KvK) | Most clinics are small companies that file a balance sheet only, no revenue. Not available for the majority | No. Drop this datapoint or estimate from staff count |

## Better clinic lists than OSM (next step)

1. **KVK** (implemented in `sources_kvk.py`, untested live): the Zoeken API is free per request but
   cannot filter on SBI code, so we search on name keywords and then fetch the Basisprofiel (about
   EUR 0.02 per request plus about EUR 6 per month per API key) for SBI codes, staff count, website and
   the non-mailing indicator. Clinics whose name has no cosmetic keyword are missed. Respect
   `non_mailing = True`: no unsolicited post or visits to those companies. Read the KVK API
   agreement on permitted use before using the data for sales outreach.
2. **Professional registers**: NVCG (cosmetic doctors), NVPC (plastic surgeons), NVDV (dermatologists),
   ZKN (independent clinics with keurmerk). Ask each for permission or a member export. That also
   opens a partnership conversation.
3. **Google Places API** text search per city ("cosmetische kliniek", "botox", "fillers"). Paid, and
   the terms limit what may be stored; keep place IDs and the website URL.
4. Manual additions from the sales team in the seeds CSV.
5. Technology-lookup services such as BuiltWith track which sites embed the Treatwell widget and similar
   scripts. A paid export could cross-check our own detection, or replace the crawl for the big vendors.

Merge all sources through `sources.dedupe()` (one row per website host).

## How many clinics to expect

About 285 private clinic organisations provided cosmetic care in 2024 (IGJ figure quoted by RSM) and
injectables are offered at roughly 1,179 locations, many of them chain branches. Expect 250-400 distinct websites after de-duplication. A list much smaller than that means a
source is missing; chains share one website, so count locations separately from websites.
Source: https://www.rsm.global/netherlands/nl/injectable-klinieken-fusie-overname-investering

## Sample-run checklist (do this first)

1. Publish `/bot` page; set a real contact in `USER_AGENT`.
2. `run` on 20 sites whose booking system you already know.
3. Compare against the truth with the `evaluate` command; fix signatures; save 3-5 real pages per vendor as fixtures.
4. Hand-check all `none_detected` rows.
5. Only then run the full list (about 200-400 clinic sites takes under 2 hours at default settings).
