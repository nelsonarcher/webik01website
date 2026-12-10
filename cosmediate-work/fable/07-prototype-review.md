# Cross-review: Opus prototype against the fable specs

Read-only review of `/home/user/webik01website/cosmediate-work/opus/` as it stood on 2026-12-10 at
about 21:12 UTC. The other agent was still changing files, so line numbers and some findings may be
out of date. Nothing in that folder was edited. I read `STATUS.md`, `cosmediate/logic.py`,
`cosmediate/ph2.py`, `cosmediate/payments.py`, `cosmediate/schema.sql`, parts of `cosmediate/app.py`
and grepped the templates. I did not run the app or its tests.

Compared against: `02-pricing-strategy.md`, `02-pricing-model/hoe-wij-rangschikken-draft-nl.md`,
`05-setup-plans/ops-clinic-verification-and-review-policy.md`,
`05-setup-plans/avg-gdpr-register-and-dpia-starter.md`, `06-ph2-specs/compare-clinics-spec.md`,
`01c-own-booking-module-v1-spec.md`.

The prototype is a working, tested Phase 1 and 2 demo, and broader than the specs in several places
(payments, repeat-treatment reminders, team logins). The points below are where it and the specs
disagree, or where a spec requirement has no counterpart yet. They are differences to decide on, not
defects in the prototype's own terms: it was built from the tickets, not from these specs.

## Re-check at about 21:19 UTC: the prototype is moving

The tables below describe the prototype as first read at about 21:12 UTC. The other agent picked up
this review while it was being written and changed the prototype; its own STATUS file has a section
"Fixes from the cross-review" which is the authoritative list. State when I last looked (checked by
grep and by reading that section, not by running the app):

| Row | Topic | State at the re-check |
|---|---|---|
| 1 | Paid placement label | Changed: badge reads "Uitgelicht · gesponsord", links to a new `/hoe-wij-rangschikken` page, and the listing has a disclosure line. Still open: no cap on the number of pinned clinics |
| 2 | Badge inside the comparison | Changed: gone from the header; a line below the table names sponsored clinics and says payment does not affect the comparison |
| 3 | Click term in ranking | Not changed, but now disclosed on the ranking page as "Belangstelling". The size of the term (it can outweigh reviews) is still the issue. Note that the page lists paid placement as factor 1 of the ranking, where the fable draft says the ordinary order is not for sale and sponsored slots sit apart from it; pick one wording |
| 4, 21 | Which reviews count, minimum of 5 | Not changed (left for a team decision) |
| 5, 6 | Prices and billable rule | Not changed (team decision) |
| 7 | "Botox" naming, promotion and reminders | Not changed (legal decision) |
| 8 | Deleting an account | Changed: name, e-mail, phone and message on the person's appointments are blanked |
| 9 | Free-text message | Changed: warning under the field (it was present when I re-read the form) |
| 10 | Privacy texts and consent | Partly: `/privacy` draft page and a data-sharing notice exist; an explicit consent checkbox with stored timestamp and text version, and terms of use, are still to do |
| 11 | Retention | Changed per the prototype STATUS: purge of review IPs (6 months), clicks and page views (13 months), outbox (6 months), e-mail-only leads (12 months). Not verified by me |
| 12 | Tracking default | Changed: consent required by default |
| 14 | Minors | In progress: the configuration has `REQUIRE_AGE_CONFIRMATION` (default on) and `prod.py` lists age-gated endpoints; the prototype STATUS still lists the 18+ check as not done |
| 15 | E-mail verification | In progress or done: `REQUIRE_EMAIL_VERIFICATION` (default on), verification mails, unverified clinics are unlisted; appointment requests remain possible with an unverified e-mail |
| 19 | Tier shown to visitors | Changed: removed from public pages |
| Deployment | Default credentials | Partly: `prod.py` refuses to start with the default secret, the `admin` password, insecure cookies or a non-https base URL, but only when `COSMEDIATE_ENV=production`. The default environment is `development`, so a host where that variable is forgotten still runs with `admin` and the known secret |
| Deployment | Client IP behind a proxy | Not changed: no trusted-proxy handling found |

Rows not listed were not re-checked. Treat every row below as "true at 21:12, verify before acting".

## Priority 1: decide before anything is shown to clinics or the public

| # | Topic | Prototype | Spec | What to do |
|---|---|---|---|---|
| 1 | Paid placement label | Featured clinics are pinned on top with the badge "Uitgelicht" (`logic.ranked_clinics`, `templates/index.html`, `clinic.html`, `compare.html`) | Paid positions must be recognisable as paid: label "Gesponsord", max 3 per result page, and an explanation page of the ranking factors (Omnibus / P2B disclosure, flagged for a lawyer) | Rename the badge, cap the number of pinned clinics per listing, link to a "hoe wij rangschikken" page. "Uitgelicht" alone does not tell a consumer that it was paid for |
| 2 | Featured badge inside the comparison | Compare table shows "Uitgelicht" in the header | Compare spec: paid status has no effect on the comparison and is not shown as a quality signal; column order is the user's choice | Remove the badge from the comparison, or label it "Gesponsord" below the table |
| 3 | Ranking rewards clicks | Score = Bayesian rating + 0.5 x ln(1 + CTA clicks in 30 days) | Ranking draft: relevance, verified reviews, profile completeness and verification, response time; no popularity term that paid traffic or bots can inflate | A clinic with 100 counted clicks gains about 2.3 points on a 0 to 5 rating scale, more than any difference in reviews. Either drop the click term, or cap it at a small tiebreak (for example max 0.2), and describe the factors publicly. `06-ph2-specs/ranking-rules/ranking.py` is a tested sketch of the ranking in the public draft (verified reviews only, no clicks, sponsored slots separate from the organic order) |
| 4 | Which reviews count | Average and ranking use every approved review; reviews can be left with only an e-mail address that is never verified; invite reviews are marked "Geverifieerd" | Review policy: only reviews tied to a confirmed appointment count towards the score; others are shown separately or not at all; minimum of 5 before a score is shown; score over a recent window | Count only `verified=1` reviews in `clinic_stats`, show unverified ones in a separate list, hide the average below 5 reviews. Easy change, large trust effect |
| 5 | Prices | Subscription EUR 49 a month, featured EUR 99 per 30 days, analytics EUR 19 (one-off as far as I can see), commission EUR 15 per slot booking (`payments.PRODUCTS`, `COMMISSION_CENTS`) | Groei EUR 99, Pro EUR 199, featured EUR 149 (EUR 249 in the four big cities), Analytics Pro EUR 49 a month, EUR 25 or 35 per confirmed new client with a EUR 250 monthly cap for type 1 | Team decision on the price list (STATUS decision 3). Then put the amounts in configuration, not constants, and make analytics recurring |
| 6 | What is billable | Commission on every slot booking; pay-per-customer counts every non-cancelled appointment including unanswered requests (`logic.billable_customers`) | Billable only for a confirmed appointment with a new client, not cancelled before the appointment; repeat clients free; clinic can dispute within 14 days | Add a new-client check (earlier appointment by the same e-mail or phone at that clinic), bill on `confirmed`/`completed` only, add the cap and a dispute state. As it stands a clinic pays for requests it never answered. `06-ph2-specs/billing-rules/billable.py` has the rule as tested pure functions that can be ported |
| 7 | Prescription-medicine names and promotion | Seed data and a schema comment use "Botox" as a service and treatment name; featured placement and repeat-treatment reminders apply to those treatments | Pricing strategy and loyalty spec: no public promotion of prescription medicines (Geneesmiddelenwet art. 85, lawyer to confirm); use treatment terms such as "rimpelbehandeling met injectables" in paid placements and marketing e-mail | Rename the category in seed data; exclude flagged categories from featured promotion and from reminder e-mails until the legal view is in. The "Herhaalbehandeling" reminder for a botulinum toxin treatment is the riskiest of these: it is a platform e-mail prompting the next dose. The advertising code for medical cosmetic treatments (see `06-ph2-specs/loyalty-program-spec.md` section 7) also restricts discount actions and time pressure, which matters for the planned prepaid plans and discounts on repeat treatments |

## Priority 2: AVG / GDPR gaps

| # | Topic | Prototype | Spec | What to do |
|---|---|---|---|---|
| 8 | Deleting an account | `account_delete` removes the user and anonymises review e-mail and IP, but appointment rows keep name, e-mail, phone and free-text message (only `user_id` is nulled) | DPIA starter: appointment data is health-related; erase or anonymise on request unless a retention duty applies | Blank name, e-mail, phone and message on the person's appointments, keep only what invoicing needs |
| 9 | Free-text message on requests | `appointments.message` is free text sent to the clinic and stored; the form does warn "Deel hier geen medische gegevens" | Booking spec: no medical free text through Cosmediate, or an explicit warning and consent; data minimisation | The warning is there. Still missing: a retention period for the message, and blanking it on account deletion (row 8) |
| 10 | Explicit consent and privacy texts | I found no privacy statement, terms or consent checkbox on the request, booking or review forms (grep on templates) | Explicit consent for passing health-related booking data to the clinic; privacy statement; processing register | Add the checkbox with stored consent timestamp and text version; add the pages |
| 11 | Retention | No purge of e-mail-only leads, clicks, page views, outbox mail or review IP addresses (STATUS lists purging leads as remaining) | Register proposes periods per data type (for example leads without account 12 months, raw clicks 13 months, IP on reviews 6 months) | A scheduled purge job; the `jobs` table is already there |
| 12 | Tracking without consent | Default: tracking cookies set unless the visitor declines; strict opt-in only with `COSMEDIATE_REQUIRE_CONSENT=1` | Opt-in before any non-essential cookie (Telecommunicatiewet) | Make the strict mode the default |
| 13 | E-mail capture and price gate | E-mail capture box on clinic pages; optional gate that hides prices until an e-mail is given | Compare spec and positioning: prices visible without registration; consent must be freely given | Leave the gate off; if kept, it needs legal review. Marketing opt-in needs double opt-in (STATUS lists it as remaining) |
| 14 | Minors | No age check anywhere | 18+ for booking requests, reviews, chatbot and loyalty | Age confirmation on request and booking forms |
| 15 | Unverified e-mail on reviews and accounts | Stated as a known limitation; an `email_verifications` table and `email_verified_at` columns exist in the schema, so this looks in progress | Review policy needs verification | Covered by row 4 once e-mail verification is finished |

## Priority 3: compare clinics (1205154509100538)

| # | Topic | Prototype | Spec | What to do |
|---|---|---|---|---|
| 16 | Number of clinics | Exactly 2 | 2 to 4 on desktop, 2 on mobile | Extend when the layout allows; not urgent |
| 17 | Rows | Services, sub-services, treatment count, price range over all treatments, rating, review count, doctors, certificates, featured, tier, book CTA | 23 rows in 6 groups; trust rows first (BIG check with date, who injects, verified memberships, complaints scheme), price for the chosen treatment with unit, consult price, aftercare, response time | The prototype compares what the database has. The trust and aftercare rows need new clinic fields and the verification process; add those fields first |
| 18 | Price comparison | Min and max price over all of a clinic's treatments | Price only for the same treatment and the same unit, with the date; otherwise both shown with a note | A range across different treatments is not comparable and can mislead. Compare per chosen treatment (STATUS already lists this as remaining) |
| 19 | Tier row | Shows "Type 1/2/3" to visitors | Tier is a billing concept, not a consumer one | Remove from public pages (also on the clinic profile header) |
| 20 | Certificates | Self-entered by clinics and doctors, shown as is | Show only memberships checked against the register, with the check date | Add `verified_at` and `verified_by` to certificates and BIG numbers; show unverified ones as "opgegeven door kliniek" or not at all |
| 21 | Rating with few reviews | Shown from the first review | Hidden below 5 reviews | Same fix as row 4 |

## Priority 4: smaller mismatches and things the prototype has that the specs lack

- **Booking states.** Prototype: requested, confirmed, completed, cancelled. Booking spec adds
  proposed-alternative, declined, expired (no clinic answer within the response window) and no-show.
  Expiry and no-show matter for billing and for the response-time statistic.
- **Review invitation timing.** Prototype sends the invite 14 days after the appointment; the review
  policy says about the same (results of injectables settle in two weeks). Consistent.
- **Moderation.** The prototype's heuristics, report button and clinic right of reply match the
  policy. Missing from the policy side: notifying the reviewer of a rejection with the reason, and an
  audit log (both listed as remaining in the prototype STATUS). Under the DSA a statement of reasons
  for removed content is expected; check with the lawyer.
- **Analytics gate.** Prototype: tier 2/3 or add-on. Pricing: basic statistics free for everyone,
  Analytics Pro as the paid layer (benchmarks, sources, export). Align once prices are decided.
- **Tier 1 to tier 2 on subscription purchase.** The prototype moves a tier 1 clinic to tier 2 when it
  buys a subscription. In the pricing proposal the clinic type (established or not) and the plan are
  separate things. Keep them as two fields.
- **Things in the prototype that the specs do not cover** and that are worth keeping: Mollie provider
  abstraction with idempotent webhook, repeat-treatment reminders (subject to row 7), clinic team
  roles, conversion report by source, login throttling and CSRF tests.
- **Not in the prototype, specified here:** vendor integration (`06-ph2-specs/api-integration-design.md`),
  loyalty (`06-ph2-specs/loyalty-program-spec.md`), concern explorer, chatbot guardrails, the scraper
  as a source for pre-filled clinic profiles.

## Before any deployment (not a spec mismatch, but it blocks going live)

The prototype's STATUS says it is a dev-server demo, so these are expected; they are listed so nobody
puts it on a public host as is (the migration runbook `04-wp-migration-runbook.md` assumes a
password-protected staging host for exactly this reason).

- **Default credentials as fallbacks** (see the re-check table: now refused when
  `COSMEDIATE_ENV=production`, still the default otherwise). `app.py` falls back to admin password `admin` and session
  secret `dev-secret-change-me` when the environment variables are missing. With a known secret,
  anyone can forge an admin session cookie. Make the app refuse to start outside debug mode when
  either is unset.
- **One shared admin password, no admin identity.** Moderation decisions, tier changes and manual
  billing actions cannot be traced to a person. The review policy and the AVG register both assume
  named staff accounts and an audit log.
- **Client IP behind a proxy.** Review `ip_burst` auto-rejection and login throttling use
  `request.remote_addr`. Behind nginx every visitor has the proxy's address, so the fourth review
  site-wide in 24 hours would be auto-rejected and five failed logins would lock out everyone.
  Configure the trusted-proxy handling (werkzeug `ProxyFix`) for exactly one hop.
- **Secure cookies are off unless `COSMEDIATE_SECURE_COOKIES=1`.** Turn on for any HTTPS host.
- **No robots or noindex handling** found; the staging copy must not be indexed (runbook section on
  password protection covers it at the web-server level).

## Suggested order for the other agent or the team

0. The deployment points above, before the prototype is reachable from the internet.

1. Rows 1, 2, 4 and 19: small template and query changes that remove the main trust and disclosure
   problems.
2. Row 6 and row 5: billing rule and configurable prices, after the team decides the price list.
3. Rows 8 to 12: deletion, consent, retention, cookie default.
4. Row 3: ranking formula, together with a public explanation page.
5. Row 7: after the lawyer's view.
6. Rows 16 to 21: comparison rows, after verification fields exist.

## Limits of this review

- Based on reading code and the prototype's own STATUS file, not on running it. Where I say something
  is absent, I mean I did not find it by grep in the files named above.
- `app.py` (about 1,100 lines) was only partly read; the checks were targeted greps (consent, cookies,
  deletion, admin login, commission trigger).
- The legal points repeat the flags in the fable documents and are for a lawyer to confirm.
