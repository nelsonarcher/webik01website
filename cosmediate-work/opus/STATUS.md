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
./test.sh           # runs the pytest suite (78 tests, ~11 s)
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

## Layout

- `cosmediate/app.py` - Flask app factory and all routes (public, clinic, doctor, admin).
- `cosmediate/logic.py` - domain logic: tiers/billing, ranking, abuse heuristics, moderation,
  job queue + review invites, click tracking/report, booking.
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

## Known limitations
- Flask dev server only; there is no production WSGI/deploy config.
- Single SQLite file; migrations are a minimal add-column helper (`db.MIGRATIONS`).
- Login throttling counts failures per IP in SQLite. There is no rate limiting on other forms (reviews are covered
  by the ip_burst heuristic).
- Anonymous clicks from visitors who declined cookies all share an empty cookie id, so for ranking they count as
  one click per day per clinic.
- Email addresses are never verified (accounts, reviews without invite).
- When you demo locally, every review comes from 127.0.0.1, so the 4th review within 24 h is auto-rejected (`ip_burst`).
