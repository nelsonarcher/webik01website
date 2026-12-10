# STATUS: Cosmediate research, strategy and ops tickets

Written 2026-12-10 (UTC). All work is in `/home/user/webik01website/cosmediate-work/fable/`.
Nothing was committed, pushed, sent, published or written to Asana. No external accounts were created.

## What limits these results

- The work environment could run web searches but could **not open vendor or clinic websites directly**
  (network allowlist). Prices and API facts come from search-result summaries, many of them written by
  competitors (Pabau's comparison blog) or software directories. They are marked as indicative in the
  documents. Confirm on vendor sites before quoting them.
- For the same reason the **scraper has had no live run**. It passes its tests on synthetic HTML and a
  local test server; the vendor signatures are unverified against real clinic pages.
- The Figma file linked in the two PH2 tickets was not opened.
- Legal points (advertising of prescription medicines, medical-device status, AVG, paid-ranking
  disclosure) are flagged for a lawyer. None of it is legal advice.

## Ticket by ticket

### 1. 1205154323826004 Research current booking platforms PH1
- **Files:** `01-booking-platforms-research.md`, `01b-vendor-api-inquiry-drafts.md`
- **Done:** Comparison of 20+ platforms with features, indicative price, API status and integration
  feasibility, focused on what NL clinics use (Clinicminds, Pabau, Salonized, Treatwell, Fresha, Booksy,
  OnlineAfspraken.nl, Dutch EPD systems) and why the US list in the ticket is not relevant. Integration
  levels 0-4 with effort. Recommendation for 1205154323826010 vs 1205154515286766. Competitive advantages
  for subtasks 1205154509100536 / 1205154509100537. Draft e-mails to four vendors (not sent).
- **Recommendation:** Deep-link to each clinic's existing booking page first; build our own small
  request-and-confirm module for clinics without a system; start one vendor integration (Clinicminds
  Bookings API add-on or Pabau's documented API) only when the scraper shows 20%+ share and 5+ clinics ask.
- **Remaining:** Send the vendor e-mails; confirm prices on vendor sites; manual teardown of
  Injectablesbooking.nl and Kliniekervaringen.nl (direct competitors, clinic pricing not public); add
  the market-share table once the scraper has run.
- **Decisions:** Accept "own module first, integrations later"? Who contacts the vendors?

### 2. 1205173279346186 Research pricing strategy
- **Files:** `02-pricing-strategy.md`, `02-pricing-model/revenue_model.py` (+ `test_revenue_model.py`, 3 tests pass),
  `02-pricing-model/price-page-copy-nl.md`, `02-pricing-model/hoe-wij-rangschikken-draft-nl.md`
- **Done:** Benchmarks (Treatwell 35% of first booking, Fresha about 20%, WhatClinic from EUR 10 per lead,
  Jameda/Doctoralia/Doctolib subscriptions, Google Ads cost per lead, NL treatment prices). Proposed
  price points: Basis EUR 0; type 1 booking module EUR 25 per confirmed new client (cap EUR 250/month);
  Per klant EUR 35; Groei EUR 99/month; Pro EUR 199/month; featured slot EUR 149/month (EUR 249 in the four
  big cities); Analytics Pro EUR 49/month. Revenue scenarios: about EUR 2,300 / 6,200 / 14,000 MRR
  (low / month-12 base / high). Rollout plan, legal constraints, Dutch price-page copy and a ranking-explanation page.
- **Remaining:** Validate with 5 clinic interviews (questions in `01b-vendor-api-inquiry-drafts.md`
  section 5); replace the volume assumptions with funnel data; legal review.
- **Decisions:** Definition and owner of clinic types 1/2/3; EUR 25/35 split or a single fee; may clinics
  without reviews buy featured slots; Mollie or Stripe; whether "botox" may be used as a category label
  given the ban on public advertising of prescription medicines.

### 3. 1205173239196824 Clinic Scraper
- **Files:** `03-clinic-scraper/` - package `cosmediate_scraper/` (`fingerprints.py`, `fetcher.py`,
  `extract.py`, `sources.py`, `sources_kvk.py`, `crawl.py`, `__main__.py`), `tests/` with HTML fixtures,
  `README.md`, `requirements.txt`, `data/seeds_sample.csv`, `bot-page-draft.md`
- **Done:** Working Python scraper: discovery from OpenStreetMap, the KVK APIs or a seeds CSV; polite
  crawl (robots.txt incl. crawl-delay and redirect targets, 5 s per host, max 4 pages per site, default 20
  sites); booking-system fingerprinting with 45 signatures and evidence scoring; extraction of name,
  phone, address, KvK number, category and a multi-location hint; CSV output and market-share report.
  **46 tests pass** (fingerprints on fixtures, crawl with a fake fetcher, robots and rate-limit behaviour,
  parsers). End-to-end run verified against a local test server only.
- **Not done:** **No live sample run** (clinic sites, Overpass and KVK are unreachable from this
  environment). Fixtures are synthetic, not saved real pages. The KVK client is written from the API
  documentation as remembered and is untested live. No JavaScript rendering.
- **Remaining:** Publish the /bot page and set a contact address; run 20 sites with known systems; correct
  signatures (several vendor host names are guesses, listed in the README); save real pages as fixtures;
  hand-check `none_detected` rows; then run the full list.
- **Datapoints from Lizza's comment that cannot be scraped:** revenue (most clinics file no revenue with
  KvK), organic/paid traffic (needs Similarweb/Semrush/Ahrefs), owner and certificates (manual or
  register partnerships). Details in the README.
- **Decisions:** Buy a KVK API key (about EUR 6/month + EUR 0.02 per profile)? Buy one month of an SEO
  tool for traffic data? Drop the revenue datapoint?

### 4. 1205154509100572 EX: Secure work from old platform PH1 (WP migration)
- **Files:** `04-wp-migration-runbook.md`, `04-wp-migration-scripts/wp-backup.sh`, `04-wp-migration-scripts/smoke-test.sh`
- **Done:** Step-by-step runbook covering every subtask: inventory and plugin audit, server
  provisioning, backup with checksums and encryption, migration with WP-CLI, user 1:1 check, nginx + TLS
  + basic-auth + noindex configuration, hardening table, test checklist, DNS cutover, rollback table,
  hour-by-hour timeline for the Saturday 03:00 window, final checklist. Backup script and a 13-check smoke test.
- **Not done:** Nothing was executed on any server. `wp-backup.sh` is syntax-checked only;
  `smoke-test.sh` was tried against a local fake server, not a real WordPress.
- **Remaining:** Fill in host names, PHP version and paths; run the inventory; schedule the window.
- **Decisions:** Keep the old landing page public until launch and put only the on-prem copy behind a
  password (recommended), or put cosmediate.nl itself behind a password and accept losing search
  visibility? Who executes and who approves a rollback? Does the old host also handle e-mail (MX)?

### 5a. 1207352608228796 Zendesk - Customer Support PH1
- **File:** `05-setup-plans/zendesk-support.md`
- **Done:** Plan recommendation (Suite Team, 2 agents), architecture, 15-step setup incl. host mapping
  for support.cosmediate.nl (CNAME, certificate, SPF/DKIM), forms, fields, SLA table, triggers for medical
  keywords, macros, help-center structure, AVG measures.
- **Remaining:** Create the account, write 10-15 articles, confirm EUR price, plan gating of host mapping
  and SLAs, and EU data location with Zendesk.
- **Decisions:** Zendesk now or a shared inbox until volume justifies it; who the agents are; support
  hours; whether to publish a phone number.

### 5b. 1205154513158853 Create Slack Account for Cosmediate PH1
- **File:** `05-setup-plans/slack-workspace.md`
- **Done:** Step list for the three subtasks (workspace on the cosmediate.nl domain, invitations, RBAC),
  channel list, role table, settings to change, integrations, AVG and offboarding rules.
- **Remaining:** Create the workspace and invite people. Correct the ticket text, which calls Cosmediate
  "a cosmetic products company".
- **Decisions:** Free or Pro; primary owner and second admin; Google Workspace sign-in available or not.

### 5c. 1205154325535061 Flarum integration: Community PH1
- **Files:** `05-setup-plans/flarum-community.md`, `05-setup-plans/flarum-community-rules-nl.md`
- **Done:** Architecture for community.cosmediate.nl on-prem, extension list, 16-step install and
  configuration list, SSO approach, moderation rules for cosmetic-medical content, AVG and DSA points,
  Dutch community rules draft.
- **Remaining:** Install; check whether Flarum 2.x is stable and supported by the extensions (sources
  disagreed); pick the current GDPR extension; build SSO once the platform has OAuth2/OIDC.
- **Decisions:** Flarum 1.8 or 2.x; wait for SSO or launch with separate accounts; who moderates daily
  and who is the medical escalation contact; may clinics post at launch.

### 5d. 1207338327435201 TrainedChat GPT bot for Customer Service Chat PH1
- **Files:** `05-setup-plans/gpt-chatbot.md`, `05-setup-plans/chatbot-guardrails/prefilter.py`,
  `test_prefilter.py` (32 tests pass), `eval_cases.csv` (65 cases)
- **Done:** Recommendation (retrieval over approved content, no fine-tuning; Zendesk's built-in AI agent
  first, own bot when clinic search is needed), architecture, knowledge sources, allowed/not-allowed
  table, fixed routes for emergencies, medical questions, minors, self-harm and prompt injection, Dutch
  system prompt draft, output checks, test plan, AVG and AI Act points, 9-step build list. Working
  rule-based pre-filter with fixed Dutch replies and PII masking.
- **Not done:** No model was connected and nothing was deployed. Keyword lists and safety texts were
  written by a non-clinician and need review by a BIG-registered doctor before use.
- **Decisions:** Option A (Zendesk AI agent) or B (own bot); named medical reviewer; may the bot show
  clinic search results in phase 1; transcript retention (30 days proposed).

### 5e. Cross-cutting AVG/GDPR
- **File:** `05-setup-plans/avg-gdpr-register-and-dpia-starter.md`
- **Done:** Processing-register rows for all systems above, DPIA trigger assessment, risk and measure table, to-do list.
- **Remaining:** A DPIA workshop with a privacy adviser; privacy statement and clinic terms.

### 6a. 1205154512632992 Symptoms checker PH2
- **File:** `06-ph2-specs/symptoms-checker-spec.md`
- **Done:** Spec with user flow, SQL data model, API, starter content table (15 concerns), content
  workflow with medical review, acceptance criteria, effort estimate.
- **Key point for the team:** As described in the ticket (symptoms, possible conditions, remedies), the
  feature would likely count as medical device software under the EU MDR. The spec proposes a "concern
  explorer" instead: body area, cosmetic wish, treatment categories, clinics; no diagnosis, no personal assessment.
- **Remaining:** Reconcile with Figma; written legal confirmation on medical-device status; contract a medical reviewer; write 30-40 concerns.
- **Decisions:** Accept the reframing from symptom checker to concern explorer?

### 6b. 1205154509100538 Compare Clinics PH2
- **File:** `06-ph2-specs/compare-clinics-spec.md`
- **Done:** Spec with principles (facts only, payment never changes a comparison), 23 comparison rows with
  sources, data model, API and URL design, fairness and privacy rules, edge cases, acceptance criteria, effort estimate.
- **Remaining:** Reconcile with Figma; depends on structured clinic profiles, verification and verified reviews.
- **Decisions:** 2 or 3 clinics side by side; which rows are in the first release.

## Suggested order for the team

1. Take the decisions in tickets 4 and 1/2 (they block engineering and sales).
2. Scraper sample run on 20 known sites, then the full list; it feeds tickets 1 and 2.
3. Vendor e-mails and five clinic pricing interviews.
4. Slack (an hour), then Zendesk, then the WP migration window.
5. Legal review session covering pricing page, ranking page, forum rules, chatbot texts and the concern explorer.
