# Cosmediate Phase 1 MVP - status

Working prototype of the Cosmediate marketplace (cosmetic clinics <-> customers),
built in Python + Flask + SQLite. All demo data is fictional (example.com emails,
"Demo/Voorbeeld/Test" clinics and doctors). No payments, no real email: outgoing
mail is written to an `outbox` table that you can view in the admin.

## How to run

```bash
cd cosmediate-work/opus
./run.sh            # creates .venv + installs Flask on first run, creates/seeds cosmediate.db,
                    # serves http://127.0.0.1:5000  (PORT=5077 ./run.sh for another port)
docker compose up --build   # production-style: gunicorn + jobs worker, data in a volume (needs .env, see .env.example)
./test.sh           # runs the pytest suite (129 tests, ~20 s)
.venv/bin/flask --app cosmediate run-jobs   # process due jobs (cron entry point for review invites)
```

Demo logins (seeded):

| Role | Where | Credentials |
|---|---|---|
| Site admin | /admin/login | password `admin` (env `COSMEDIATE_ADMIN_PASSWORD`) |
| Clinic | /clinic-login | `kliniek1@example.com` .. `kliniek3@example.com` / `demo-password` |
| Doctor | /doctor-register | create one (seeded doctors have no login) |
| Customer | /register | create one, or just leave an email on a clinic page |

Env vars: `COSMEDIATE_DB` (db path), `COSMEDIATE_SECRET` (session key), `COSMEDIATE_BASE_URL`
(used in mailed links), `COSMEDIATE_GATE_PRICES=1` (hide prices until email capture),
`COSMEDIATE_REQUIRE_CONSENT=1` (tracking cookies only after opt-in on the cookie banner).
To reset the demo data, delete `cosmediate.db` and start again.
Defaults are now production-leaning: email verification is on, so customers must click the link from the outbox
(`/admin/jobs`) before reviewing or booking, and tracking is opt-in. For a quick click-through demo, run
`COSMEDIATE_REQUIRE_VERIFICATION=0 COSMEDIATE_REQUIRE_CONSENT=0 ./run.sh`.

## Layout

- `cosmediate/app.py` - Flask app factory and all routes (public, clinic, doctor, admin).
- `cosmediate/logic.py` - domain logic: tiers/billing, ranking, abuse heuristics, moderation,
  job queue + review invites, click tracking/report, booking.
- `cosmediate/ph2.py` - Phase 2 routes: compare, clinic analytics, payment flows, repeat-treatment subscriptions.
- `cosmediate/payments.py` - payment provider abstraction (FakeProvider, MollieProvider skeleton), fulfilment,
  commissions, subscription renewals.
- `cosmediate/prod.py` - email verification, uploads, health check, production config check, retention purge.
- `cosmediate/i18n.py` - NL/EN string table (Dutch default).
- `wsgi.py`, `gunicorn.conf.py`, `Dockerfile`, `docker-compose.yml`, `.env.example`, `.dockerignore` - deployment.
- `cosmediate/schema.sql` - SQLite schema; `cosmediate/db.py` - connection helpers + small column migrations.
- `cosmediate/seed.py` - fictional demo data.
- `cosmediate/templates/*.html` - minimal Jinja UI (Dutch copy).
- `tests/` - pytest suite, one file per ticket plus `test_e2e.py` (full journey with CSRF on)
  and `test_security.py`.
- `run.sh`, `test.sh`, `run.py`, `requirements.txt`.

Cross-cutting: CSRF tokens on every POST form (tested), password hashing (werkzeug), login
throttling (5 failed attempts per IP per 15 min -> HTTP 429), open-redirect protection on `/go/`,
http(s)-only image/website URLs, Jinja autoescaping. Customer accounts only list appointments made
while logged in, because emails are not verified. Password reset for customers, clinics and doctors
(`/forgot/<user|clinic|doctor>` -> single-use link valid for 1 hour, sent to the outbox; same response whether or
not the account exists).

## Tickets

### 1. 1205154513158859 - Supply and demand platform (DONE)
- Clinics list treatments (supply); customers browse/search (`/`, filter by service category or
  sub-service, city, free text) and request appointments (`POST /clinic/<slug>/request`), which
  notifies the clinic (outbox) and shows up in the clinic dashboard.
- Tier model: `clinics.tier` (1/2/3) + `billing_model` (`free` | `subscription` | `pay_per_customer`)
  + `uses_booking`. Validation: tier 1 must be `free`, tier 2/3 must be paid (`logic.validate_tier`).
  `logic.billing_status` gives "free" / "billable: booking" (tier 1 that uses booking) /
  "billable: <model>". `logic.billable_customers` counts billable customers per month (pay-per-customer:
  all appointments; tier 1 + booking: slot bookings only). Shown on `/admin`, where admins can change tier/model.
- Tests: `tests/test_platform.py`.
- Remaining: no real invoicing/payments (out of scope by design).

### 2. 1205154513158865 - Register Clinic Account (DONE)
- `/clinic-register` (name, email, password, city, website, tier, billing model) and `/clinic-login`.
- Public profile `/clinic/<slug>` groups treatments by service category -> sub-service, with
  description, image URL, price, linked doctors, free slots, approved reviews.
- Clinic dashboard `/manage/<id>`: edit profile; add/edit/delete/deactivate treatments
  (description, image URL, price, service); manage doctors; slots; appointments; stats card.
  Site admin can manage any clinic's treatments (link from `/admin`); clinics can only manage their own (403 otherwise).
  Team: the clinic owner (or a team `admin`) can add extra logins with role `admin` (can also manage the team) or
  `staff` (treatments, doctors, slots, appointments). Removing a member revokes their access immediately.
  Admin can add service categories / sub-services on `/admin`.
- "Contact support" button on the dashboard -> `/support` form -> `support_requests` table + outbox
  mail to support; visible to admins at `/admin/jobs`.
- Tests: `tests/test_clinic_account.py`.
- Remaining: image upload (only URLs now), email invitations for team members.

### 3. 1205173239196828 - Register doctor account (DONE)
- Doctors can self-register (`/doctor-register`, `/doctor-login`, `/doctor-dashboard`): edit
  expertise/bio/BIG number, add/remove certificates (NVCG etc. with year), request a link to one
  or more clinics; the clinic accepts/rejects on its dashboard. Clinics can also add doctors directly
  (with comma-separated certificates) or link an existing doctor by slug.
- Public `/doctor/<slug>` shows expertise, certificates, all clinics, reviews, and a "Boek een
  afspraak" CTA per clinic that goes through `/go/book?...` and is tracked in `clicks`
  (count shown on the profile and doctor dashboard). `/doctors` lists doctors by ranking.
- Tests: `tests/test_doctor.py`.
- Remaining: verifying certificates/BIG numbers against registries.

### 4. 1205154325034102 - Register user account (DONE)
- Opening a clinic page shows an email capture box (optional marketing opt-in) with a link to full
  registration; stored in `users` with `source='clinic_capture'` and the clinic id. The box is hidden once
  captured or logged in, and the email is prefilled in the request form.
- `/register` (upgrades an earlier email capture to a full account), `/login`, `/account` (appointments
  made while logged in, with a manage/cancel link for bookings).
- Optional price gate (`COSMEDIATE_GATE_PRICES=1`): prices only after email capture.
- Admin list at `/admin/users` (source, clinic, email-only vs account, opt-in).
- Tests: `tests/test_user_account.py`.
- GDPR: "Verwijder mijn account" on `/account` deletes the user and anonymises their reviews' email/IP.
- Remaining: email verification / double opt-in, data export, purging email-only leads.

### 5. 1205154515257705 - Basic Feedback system (DONE)
- Reviews need an email only (`/clinic/<slug>/review`): score 1-5, text, optional doctor. They go to moderation.
- When an appointment gets a date (clinic confirms/completes it, or a slot is booked), a
  `review_invite` job is put in the `jobs` table with `run_at = appointment_at + 14 days` (idempotent:
  rescheduling moves the job; cancelling cancels it). `run_due_jobs` (button on `/admin/jobs` or
  `flask --app cosmediate run-jobs` from cron) creates a one-time token and writes the invite mail to the
  outbox. `/review/invite/<token>` gives a pre-verified review (no email typing, marked "Geverifieerd").
- Tests: `tests/test_feedback.py`.
- Remaining: real email transport (swap `logic.send_mail`), a second reminder when an invite is not used.

### 6. 1205154515257699 - Ranking system (DONE)
- `logic.rank_score`: Bayesian average rating (prior 3.5 with weight 3, approved reviews only) +
  `0.5 * ln(1 + CTA clicks in the last 30 days)`. Paid `featured` clinics are pinned on top with an
  "Uitgelicht" badge (admin toggles it on `/admin`), then sorted by score. Same formula for doctors (book clicks).
- Tests: `tests/test_ranking.py`.
- Click-fraud damping: only one click per visitor (cookie) per day counts towards ranking.
- The listing also shows the treatment count, lowest price, and a "Direct online boeken" badge when free slots exist.
- Featured can have an end date (`featured_until`, set on `/admin`); after it the badge and pinning stop.
- Remaining: tune weights with real data; bot filtering.

### 7. 1205154323826022 - Moderation System (DONE)
- `/admin/reviews`: pending/approved/rejected queues, flagged reviews listed first with flag badges,
  approve / reject with reason.
- Heuristics (`logic.abuse_flags`): links, banned words, shouting (caps), too short, repeated chars,
  disposable email domains, duplicate email per clinic, IP burst (>=3 reviews in 24 h), extreme rating with
  low effort. `banned_word` and `ip_burst` auto-reject (unless invite-verified); others only flag.
- Visitors can "Meld misbruik" (report) an approved review; after 3 reports from different visitors it goes back to pending.
- Clinics have a public right of reply to approved reviews (dashboard -> Reviews).
- Tests: `tests/test_moderation.py`.
- Remaining: admin audit log, ML/spam service, notifying the reviewer of the outcome.

### 8. 1205154325535067 - Conversion Detection (DONE)
- Every visitor gets a `cm_cid` cookie id. Source attribution is stored in a `cm_src` cookie (30 days):
  the latest utm_source/medium/campaign wins; without utm, the first external referrer is kept. All CTAs (request, book, website) go through
  `/go/<cta>?clinic=&doctor=` which records the click with cookie id, utm, referrer, and page, then redirects.
- Appointment requests and bookings store the cookie id, so a visitor counts as converted when they
  submit one. `/admin/report`: clicks per CTA, per source (with conversions and conversion rate), per
  clinic (clicks vs appointments), and book clicks per doctor; 7/30/90-day/all filter; CSV export of raw clicks.
- Tests: `tests/test_conversion.py`.
- Cookie banner: "Weigeren" removes the tracking cookies, and clicks are then still counted anonymously (no cookie id,
  current-request utm only). With `COSMEDIATE_REQUIRE_CONSENT=1`, tracking is strictly opt-in.
- Remaining: legal review of the consent texts, bot filtering, server-side dedupe of anonymous clicks.

### 9. 1205154515286766 - Booking Platform (DONE, basic)
- Clinics add slots on the dashboard (start, count, duration, optional doctor, repeat weekly for up to 12
  weeks); overlapping slots for the same doctor are skipped. Free future slots are shown on the clinic profile; `/slots/<id>/book` books
  atomically (no double booking, no past slots), confirms the appointment, schedules the review invite, marks a tier-1 clinic
  as `uses_booking` (billable), and mails a confirmation with a cancel link. The customer can cancel via
  `/appointment/<token>` up to 24 h before; the clinic can cancel any time. Cancelling frees the slot and
  cancels pending jobs. A reminder job is queued for 24 h before the appointment (outbox mail).
- Tests: `tests/test_booking.py`, `tests/test_e2e.py`.
- Remaining: richer availability rules (opening hours, exceptions), calendar sync, treatment-specific durations, SMS reminders.

## Phase 2 tickets (added after Phase 1, same session)

### 10. 1205154509100538 - Compare Clinics PH2 (DONE)
- `/compare?c=<id>&c=<id>`: side-by-side table with services, sub-services/treatment count, price range,
  rating, review count, doctors, certificates, featured badge, tier, and a "Boek bij ..." CTA per clinic that goes
  through `/go/book` (tracked, redirects to the clinic's request form). There are "vergelijk" checkboxes on the listing
  and a "Vergelijken" nav item with two dropdowns. Validation: exactly 2 different clinics, otherwise 404 for unknown ids.
- Tests: `tests/test_ph2_compare.py`.
- Remaining: comparing more than 2 clinics, comparing per treatment.

### 11. 1205154256420907 - Upsell: Analytics PH2 (DONE)
- Clinic profile views are logged in `page_views` (cookie id, utm source, referrer; the clinic's own views are excluded).
- `/manage/<id>/analytics` (7/30/90 days): views, unique visitors, CTA clicks per type, conversions (requests +
  bookings) and conversion rate, online bookings, popular treatments, sources, views per day, ranking position, CSV export.
- Gate: tier 2/3 or `clinics.analytics_addon` (site admin always allowed). Tier 1 without the add-on gets an
  upsell page (HTTP 402) with a "Activeer analytics" purchase button (ties into the payments ticket).
- Tests: `tests/test_ph2_analytics.py`.
- Remaining: charts, benchmarks against similar clinics, bot filtering of views.

### 12. 1205154325034096 - Payment Integration Mollie PH2 (DONE as prototype; no real money)
- `payments.PaymentProvider` interface (`create_payment`, `get_status`). `FakeProvider` (default,
  `PAYMENT_PROVIDER=fake`) has a local checkout page `/payments/fake-checkout/<ref>` with Pay / Fail / Cancel.
  `MollieProvider` builds Mollie v2 requests (amount/description/redirectUrl/webhookUrl/metadata, Bearer key) and maps
  Mollie statuses, but makes no network calls: an HTTP `transport` must be injected (tests use a stub). No keys in the repo.
- Webhook `POST /payments/webhook` with `id=<ref>` (Mollie style, CSRF-exempt): it fetches the status from the provider,
  is idempotent, never downgrades a paid payment, and gives 404 for unknown and 400 for malformed ids.
- Products (clinic dashboard -> "Upgrades & analytics"): subscription EUR 49/month (activates `clinic_subscriptions`,
  sets billing to subscription, tier 1 -> 2), featured placement EUR 99 for 30 days (sets/extends `featured_until`),
  analytics add-on EUR 19.
- Subscriptions: when a period ends, the periodic run opens one renewal payment and mails the link; unpaid for 14 days
  -> canceled. Clinics can cancel.
- Booking commission: EUR 15 `commissions` record per slot booking (voided if the booking is canceled). `/admin/payments`
  bundles pending commissions per clinic into one payment ("Factureer"); paid -> commissions paid, failed/expired ->
  back to pending. The page also lists all payments and subscriptions.
- Tests: `tests/test_ph2_payments.py` (fake flow, webhook incl. CSRF on, idempotency, failures, access control,
  commissions, renewals, Mollie payload and status mapping, Mollie end-to-end with a stub transport).
- Remaining: a real HTTP transport + Mollie API key via env, Mollie customers/mandates for automatic recurring charges,
  refunds, invoices/VAT, verifying webhook source.

### 13. 1205162330668016 - User subscription for repeat treatments (DONE, basic)
- `user_subscriptions` table (user, clinic, treatment, interval in weeks, status active/paused/canceled, next_due_at).
- Logged-in customers start one from the clinic page ("Herhaalbehandeling"; validated: the treatment belongs to that
  clinic, interval 1-104 weeks). `/account/repeat` lets them pause, resume, or stop. The periodic run (`run-jobs` /
  admin button) mails a reminder when a treatment is due, with a link to the clinic's free slots, and rolls `next_due_at`
  forward by the interval.
- Tests: `tests/test_ph2_repeat.py`.
- Remaining: prepaid plans/discounts (schema already allows payment kind `user_subscription`), auto-booking a slot,
  a clinic-side list of individual subscribers (the analytics dashboard shows counts per treatment).

## Production-readiness pass (after Phase 2, same session)

### Email verification (DONE)
- Customer, clinic and doctor registration sends a verification link to the outbox (`/verify/<token>`, single use,
  valid 3 days; "opnieuw sturen" via `POST /verify/resend` on the account and clinic dashboard).
- With `REQUIRE_EMAIL_VERIFICATION` (env `COSMEDIATE_REQUIRE_VERIFICATION`, default on), posting a review, booking
  a slot or starting a repeat subscription requires a logged-in customer with a verified email. Review invites (the
  token proves the email) and non-binding appointment requests still work without an account. Unverified clinics are
  not listed in search, and their dashboard shows a banner. Seeded and pre-existing clinics count as verified (migration).
- The test suite runs with verification off (`tests/conftest.py`). `tests/test_prod.py` covers it switched on.

### Image upload (DONE)
- Treatments (`image_file`) and clinic logos (`/manage/<id>/logo`, shown on the profile) accept uploads to a local
  store (`COSMEDIATE_UPLOADS`, default `uploads/`), served at `/uploads/<name>` with `nosniff`. Validation:
  extension png/jpg/jpeg/gif/webp + magic bytes (SVG/HTML rejected), max 2 MB (`COSMEDIATE_MAX_UPLOAD_KB`), random file
  names, path-traversal safe. URL support is kept (http(s) only).
- Remaining: image resizing/thumbnails, object storage (S3) for multi-host deploys, deleting old files.

### Deploy setup (DONE; Docker build not run here: no Docker daemon in this sandbox, `docker compose config` validates)
- `gunicorn -c gunicorn.conf.py wsgi:app` (preload, 2 workers, logs to stdout). I booted it locally in production
  mode: `/healthz` returned `{"status":"ok","db":"ok"}`, and cookies came back with `Secure; HttpOnly; SameSite=Lax`.
- `Dockerfile` (python:3.12-slim, non-root user, `/data` volume, HEALTHCHECK on `/healthz`) and `docker-compose.yml`
  (web + a jobs worker running `flask --app cosmediate run-jobs` every 10 min, shared volume). Config comes only from
  env (`.env.example`): `COSMEDIATE_SECRET`, `COSMEDIATE_DB`, `COSMEDIATE_UPLOADS`, `COSMEDIATE_ADMIN_PASSWORD`,
  `COSMEDIATE_BASE_URL`, `COSMEDIATE_SECURE_COOKIES`, `COSMEDIATE_PAYMENT_PROVIDER`, `COSMEDIATE_MOLLIE_KEY`,
  `COSMEDIATE_REQUIRE_VERIFICATION`, `COSMEDIATE_REQUIRE_CONSENT`, `COSMEDIATE_SEED_DEMO`.
- With `COSMEDIATE_ENV=production` the app refuses to start if any of these holds: the secret is the default or
  shorter than 32 chars; the admin password is `admin` or shorter than 12 chars; secure cookies are off; CSRF is off;
  the provider is Mollie without a key; the base URL is not https.
- Remaining: HTTPS termination/reverse proxy config, backups of the SQLite volume (or move to Postgres), real SMTP.

### Dutch default + NL/EN strings (DONE, basic)
- `cosmediate/i18n.py`: Dutch default, `?lang=en` switches and is remembered in a `lang` cookie; NL/EN toggle in the
  header. Translated: navigation, search page, and the main clinic-profile headings/buttons. Other pages stay Dutch.
- Remaining: the full UI, flash messages and emails; a proper gettext catalogue.

### Fixes from the cross-review (`cosmediate-work/fable/07-prototype-review.md`)
Done, because they were quick and high priority:
- Row 1: the paid badge now reads "Uitgelicht · gesponsord" and links to a new `/hoe-wij-rangschikken` page explaining
  the ranking factors; the listing has a disclosure line.
- Row 2: the comparison no longer shows the badge in the header; a note below the table says which clinic is sponsored
  and that this does not affect the comparison.
- Row 19: tier ("Type 1/2/3") removed from the public profile and the comparison.
- Row 8: account deletion now also blanks name/email/phone/message on that person's appointments.
- Row 9: "Deel hier geen medische gegevens" note under the free-text field of the request form.
- Row 11: a retention purge runs with the periodic jobs: review IPs after 6 months, clicks/page views after 13 months,
  outbox after 6 months, email-only leads without appointments after 12 months.
- Row 12: tracking is now opt-in by default (`COSMEDIATE_REQUIRE_CONSENT` defaults to 1; tests run with it off).
Not done; these need team or legal decisions, or would change behaviour the existing tests pin down:
- Row 3: drop or cap the click term in ranking.
- Rows 4/21: count only verified reviews; minimum of 5 reviews before showing a score.
- Rows 5/6: price list in config; bill only confirmed new clients, with a cap and a dispute state.
- Row 7: rename "Botox" and exclude prescription-medicine treatments from promotion and reminders.
- Row 10: a draft privacy page (`/privacy`, footer link) and a data-sharing notice on the request form were
  added; still to do: an explicit consent checkbox with a stored timestamp/version, and terms of use. Row 14: 18+ check. Rows 16-18/20: richer comparison and certificate
  verification fields. Also keep clinic type and plan as separate fields (today a subscription moves tier 1 to tier 2).

## Known limitations
- Flask dev server only; there is no production WSGI/deploy config.
- Single SQLite file; migrations are a minimal add-column helper (`db.MIGRATIONS`).
- Login throttling counts failures per IP in SQLite. There is no rate limiting on other forms (reviews are covered
  by the ip_burst heuristic).
- Anonymous clicks from visitors who declined cookies all share an empty cookie id, so for ranking they count as
  one click per day per clinic.
- Email verification exists for accounts, but appointment requests stay possible with an unverified email.
- When you demo locally, every review comes from 127.0.0.1, so the 4th review within 24 h is auto-rejected (`ip_burst`).
