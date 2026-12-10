# STATUS: Cosmediate research, strategy and ops tickets

Written 2026-12-10 (UTC). All work is in `/home/user/webik01website/cosmediate-work/fable/`.
I did not commit, push, send or publish anything, and wrote nothing to Asana. No external accounts were
created. The commit "Add Cosmediate work-in-progress" in the repository history is the coordinator's checkpoint;
files changed or added after it are uncommitted.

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

## Decisions at a glance

| # | Decision | Recommendation | Ticket |
|---|---|---|---|
| 1 | Own booking module vs. vendor API integrations | Deep links now, own request-and-confirm module next, one vendor integration later when the data supports it | 1205154323826004 / 1205154323826010 / 1205154515286766 |
| 2 | Differentiator against Injectablesbooking.nl | "Trusted, independent guide": verified practitioners and reviews, ranking not for sale; flat clinic fee | 1205154323826004 |
| 3 | Price points | EUR 25 / 35 per confirmed new client, EUR 99 / 199 subscriptions, EUR 149 featured slot, EUR 49 analytics; validate with 5 clinics | 1205173279346186 |
| 4 | Use of "botox" and other prescription-product names on the site and in paid placements | Use treatment terms; get a lawyer's view before launch | 1205173279346186 |
| 5 | KVK API key and one month of an SEO tool for the clinic list | Yes to KVK (low cost); SEO tool only for the top 200 | 1205173239196824 |
| 6 | Password on the live domain or only on the on-prem copy | Only on the on-prem copy (staging host); keep the old landing page public until launch | 1205154509100572 |
| 7 | Zendesk now or shared inbox first | Zendesk Suite Team with 2 agents, as the ticket asks; a shared inbox is the cheaper fallback until there are about 20 tickets a week | 1207352608228796 |
| 8 | Slack Free or Pro | Free until external guests are needed | 1205154513158853 |
| 9 | Flarum version, and launch with or without SSO | Latest stable that all extensions support; wait for SSO | 1205154325535061 |
| 10 | Chatbot: Zendesk AI agent or own bot | Zendesk AI agent restricted to the help center first; own bot when clinic search is needed | 1207338327435201 |
| 11 | Medical reviewer | Contract one BIG-registered doctor for chatbot safety texts, help articles, forum escalations and the concern explorer | several |
| 12 | Symptom checker as written vs. concern explorer | Concern explorer; get written legal confirmation on medical-device status | 1205154512632992 |
| 13 | Unverified reviews | Only reviews tied to a confirmed appointment count towards the score | cross-cutting |
| 14 | Loyalty: may medical cosmetic appointments earn points, and who funds repeat-booking points | Ask the lawyer first; if yes, include loyalty in subscriptions with a cap of 4 earning appointments a year; do not build before the booking module has volume | 1205162330668014 |
| 15 | Vendor integration: flat fee or percentage cut, and which vendor first | Flat fee per new client; Clinicminds first if it confirms a write API and workable terms, otherwise Pabau | 1205154323826010 |
| 16 | Prototype: label of paid placement, click term in ranking, which reviews count | "Gesponsord" with a cap of 3; drop or cap the click term; only appointment-verified reviews count | prototype review |

## Ticket by ticket

### 1. 1205154323826004 Research current booking platforms PH1
- **Files:** `01-booking-platforms-research.md`, `01b-vendor-api-inquiry-drafts.md`,
  `01c-own-booking-module-v1-spec.md`, `01d-positioning-vs-direct-competitors.md`
- **Done:** Comparison of 20+ platforms with features, indicative price, API status and integration
  feasibility, focused on what NL clinics use (Clinicminds, Pabau, Salonized, Treatwell, Fresha, Booksy,
  OnlineAfspraken.nl, Dutch EPD systems) and why the US list in the ticket is not relevant. Integration
  levels 0-4 with effort. Recommendation for 1205154323826010 vs 1205154515286766. Competitive advantages
  for subtasks 1205154509100536 / 1205154509100537. Draft e-mails to four vendors (not sent). A short v1 spec
  for the recommended own request-and-confirm module (flow, states, data model, billing rule); that
  ticket (1205154515286766) was not in the assigned list, so treat the spec as a starting point. A
  positioning memo with four options and a competitor teardown checklist (recommended: lead with
  "trusted, independent guide", price with the flat fee).
- **Recommendation:** Deep-link to each clinic's existing booking page first; build our own small
  request-and-confirm module for clinics without a system; start one vendor integration (Clinicminds
  Bookings API add-on or Pabau's documented API) only when the scraper shows 20%+ share and 5+ clinics ask.
- **Remaining:** Send the vendor e-mails; confirm prices on vendor sites; manual teardown of
  Injectablesbooking.nl and Kliniekervaringen.nl (direct competitors, clinic pricing not public); list
  the booking systems of the 10 largest chains; add the market-share table once the scraper has run.
- **Finding to discuss:** Injectablesbooking.nl already offers BIG verification, listed prices, reviews,
  sponsored placement and booking for injectables clinics. The market is also consolidating into chains
  (about 285 clinic organisations, about 1,179 injectables locations). Positioning needs a sharper
  differentiator than "focused on cosmetic clinics".
- **Decisions:** Accept "own module first, integrations later"? Who contacts the vendors? What is our
  differentiator against Injectablesbooking.nl?

### 2. 1205173279346186 Research pricing strategy
- **Files:** `02-pricing-strategy.md`, `02-pricing-model/revenue_model.py` (+ `test_revenue_model.py`, 3 tests pass),
  `02-pricing-model/price-page-copy-nl.md`, `02-pricing-model/hoe-wij-rangschikken-draft-nl.md`,
  `02-pricing-model/analytics-pro-spec.md` (metric definitions for the analytics upsell 1205154256420907),
  `02-pricing-model/founding-clinic-outreach-nl.md` (draft, not sent)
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
  phone, address, KvK number, category and a multi-location hint; CSV output, market-share report and an
  `evaluate` command that scores detections against a hand-made truth file.
  **49 tests pass** (fingerprints on fixtures, crawl with a fake fetcher, robots and rate-limit behaviour,
  parsers). End-to-end run verified against a local test server only.
- **Not done:** **No live sample run** (clinic sites, Overpass and KVK are unreachable from this
  environment). Fixtures are synthetic, not saved real pages. The KVK client is written from the API
  documentation as remembered and is untested live. No JavaScript rendering.
- **Remaining:** Publish the /bot page and set a contact address; run 20 sites with known systems; correct
  signatures (only the Salonized loader script was confirmed from vendor documentation; the other host names are from memory or guesses, listed in the README); save real pages as fixtures;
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
- **Files:** `05-setup-plans/zendesk-support.md`, `05-setup-plans/help-center-articles-draft-nl.md`
- **Done:** Plan recommendation (Suite Team, 2 agents), architecture, 15-step setup incl. host mapping
  for support.cosmediate.nl (CNAME, certificate, SPF/DKIM), forms, fields, SLA table, triggers for medical
  keywords, macros, help-center structure, AVG measures. Seven consumer articles drafted in Dutch
  (article 4 on complaints and article 5 on safety need legal and medical review).
- **Remaining:** Create the account, finish and review the articles (clinic articles are outline only), confirm EUR price, plan gating of host mapping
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

### 5e. Cross-cutting: AVG/GDPR, verification and reviews (no ticket of their own)
- **Files:** `05-setup-plans/avg-gdpr-register-and-dpia-starter.md`, `05-setup-plans/ops-clinic-verification-and-review-policy.md`
- **Done:** Processing-register rows for all systems above, DPIA trigger assessment, risk and measure
  table, to-do list. Clinic and practitioner verification checklist (KVK, BIG register, re-check every
  6 months) and a Dutch review policy draft; the pricing, Compare and support deliverables rely on both.
- **Remaining:** A DPIA workshop with a privacy adviser; privacy statement and clinic terms; legal review of the review policy.
- **Decisions:** Show unverified reviews with a label, or only reviews tied to a confirmed appointment?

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

### 7. 1205162330668014 Loyalty program (user side) PH3

- **Done:** spec with mechanics (flat 500 points per completed appointment, 200 per verified review,
  1 point = EUR 0.01, 24-month expiry), economics (about EUR 4.48 expected cost per appointment, three
  funding options for repeat bookings), clinic cost share, fraud table, Dutch legal constraints, data
  model, acceptance criteria.
- **Files:** `06-ph2-specs/loyalty-program-spec.md`, `06-ph2-specs/loyalty-rules/` (reference
  implementation of the earning, expiry, cap and redemption rules, 12 passing tests, no database)
- **Remaining:** legal points need a lawyer (one was checked by web search: the advertising code for
  medical cosmetic treatments reportedly rules out discount actions on botox and fillers, which may
  also catch earning points on such treatments); breakage and repeat-booking rates are assumptions.
- **Decisions:** funding of repeat-booking points (recommended: included in subscriptions, capped);
  whether appointments for medical cosmetic treatments may earn points at all (ask the lawyer before
  building, it can remove the core of the program); whether a webshop
  is planned; whether to launch before the booking module has volume (recommended: no).

### 8. 1205154323826010 API integration with booking platforms PH2

- **Done:** technical design with Clinicminds as primary target and Pabau as second adapter: adapter
  interface, connection flow, availability cache, booking creation, status sync (webhook or polling),
  commission attribution rules and ledger, failure table, data model, phasing (about 6 to 9 weeks for
  phases A to C), acceptance criteria.
- **Files:** `06-ph2-specs/api-integration-design.md`, `06-ph2-specs/billing-rules/` (reference
  implementation of the billable-booking rule: new client, confirmed or completed, caps, dispute
  window; 10 passing tests, no database)
- **Remaining:** vendor API documentation could not be opened, so endpoints, authentication, webhooks,
  idempotency and rate limits are marked [UNKNOWN] or [ASSUMED]; section 10 lists the 10 questions to
  send to the vendors. No adapter code. Two searches found documented Pabau read endpoints and webhooks but
  no create-appointment endpoint, and no public Clinicminds API documentation, so direct booking
  creation is unconfirmed for both vendors.
- **Decisions:** flat fee per new client versus the percentage cut named in the ticket (recommended:
  flat); go/no-go only after 5 or more live clinics on one system ask for it.

### 9. Cross-review of the Opus prototype (read-only)

- **Done:** compared `cosmediate-work/opus/` with the fable specs; 21 numbered mismatches in four
  priority groups, five deployment blockers and a suggested fix order. Nothing in that folder was edited; the app was not run.
- **Files:** `07-prototype-review.md`, `06-ph2-specs/ranking-rules/` (tested sketch of the ranking in the
  public "hoe wij rangschikken" draft: verified reviews only, no click term, at most 3 sponsored slots
  kept apart from the organic order; 7 passing tests; weights are a starting proposal)
- **Main findings:** paid placement is labelled "Uitgelicht" and also shown in the comparison; ranking
  adds a click-popularity term that can outweigh reviews; unverified reviews count towards the score;
  prices and the billable rule differ from the pricing proposal (unanswered requests and repeat clients
  count as billable); account deletion leaves name, e-mail, phone and message on
  appointments; no consent checkbox, privacy texts, retention purge or age check; tracking is opt-out
  by default; "Botox" naming and repeat-treatment reminder e-mails need the legal view.
  Before any public deployment: the app falls back to admin password `admin` and a known session
  secret when environment variables are missing, and its IP-based review and login limits misfire
  behind a reverse proxy.
- **Remaining:** `app.py` was read for setup, public pages, request and review handling and account
  deletion; the clinic dashboard and admin routes were only grepped. The other agent picked up the
  review while it was being written and fixed rows 1, 2, 8, 9, 11, 12 and 19 (its STATUS has a
  "Fixes from the cross-review" section); the review has a re-check table with that state. Still open
  at the re-check: which reviews count and the minimum of 5, the click term, prices and the billable
  rule, "Botox" naming and reminders, the consent checkbox, a cap on sponsored slots, proxy handling,
  and default credentials when `COSMEDIATE_ENV` is not set to production.

### 10. Legal question list (no ticket of its own)

- **Done:** the 19 questions for a lawyer that are scattered over the documents, in one table per
  theme, each with the working assumption, what it blocks and where the background is.
- **File:** `08-legal-questions-for-lawyer.md`
- **Remaining:** none of the working assumptions is confirmed. Questions 1, 4, 8, 10 and 12 block the
  most work.

## Suggested order for the team

1. Take the decisions in tickets 4 and 1/2 (they block engineering and sales).
2. Scraper sample run on 20 known sites, then the full list; it feeds tickets 1 and 2.
3. Vendor e-mails and five clinic pricing interviews.
4. Slack (an hour), then Zendesk, then the WP migration window.
5. Legal review session covering pricing page, ranking page, forum rules, chatbot texts, the concern
   explorer and the loyalty question (may medical cosmetic appointments earn points).
6. Prototype: fix the deployment blockers and priority 1 rows in `07-prototype-review.md` before any demo
   to clinics.
