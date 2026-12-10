# Cosmediate Jira fixes: Opus report

Scope: CTF-125, CTF-126, CTF-127, CTF-128, CTF-106 (retest), CTF-77 (retest).
Jira was only read. Nothing was pushed, deployed or migrated, and no AWS calls or DB writes were made.
All branches are local and start from `origin/dev`: backend `c7716b3`, frontend `8baf0ed`.

Backend test environment, same as CI: `npm ci`, then `bash infra/ci/prepare-test-env.sh` (installs the layer packages into `lambda-service-provider/nodejs/node_modules`, which git ignores), then `npx prisma generate`, then `bash infra/ci/run-tests.sh`. That last script runs every `test:*` suite except `test:booking:db`, which needs Postgres.
Backend lint: `npx eslint .` reports 45 problems (10 errors, 35 warnings) on `dev` and exactly the same 45 on each branch. None are new. The changed files lint clean when checked on their own.

---

## 1. CTF-125: Shadow mode: schedule and dashboard data refused (fixed)

- **Repo / branch:** cosmediate-backend, `claude/ctf-125-shadow-read-posts`
- **Commit:** `f89500b`
- **Root cause:** `assertShadowReadOnly` in `lambda-service-provider/nodejs/lib/routing/router.mjs` lets a shadowed request through only for GET or a path ending in `/list`. Two read routes the clinic dashboard needs are POSTs that carry their filters in the body: `POST /management/availability/calendar` (Schedule) and `POST /platform/analytics/entity` (Dashboard numbers). Both got 403 `shadow_read_only`. The authorizer already gives these routes the grants they need in shadow mode (`schedule:read` and `appointment:read`; I checked the shadow perms for MANAGER). The services already limit results to the shadow clinic. So the router was the only thing blocking them.
- **Fix:** route defs can now set `shadowRead: true`. `buildShadowReadAllowlist` collects those into `SHADOW_READ_ROUTE_KEYS`, and the router lets those keys through. Only the two routes above are marked. This is an explicit allowlist rather than a rule based on the HTTP method, so any new POST write is still refused in shadow by default.
- **Files:** `config/routes/_builders.mjs`, `config/routes/index.mjs`, `config/routes/booking.routes.mjs`, `config/routes/platform.routes.mjs`, `lib/routing/router.mjs` (all under `lambda-service-provider/nodejs/`), and `tests/booking/shadow-scope.test.mjs`.
- **Tests:** `npm run test:shadow` passes 11/11. The new CTF-125 test fails when the router change is reverted. Full `run-tests.sh` passes 70/70 suites.
- **Unverified:**
  - `POST /conversations/list` ends in `/list`, so the current router already lets it through. The new test pins that. If dev still returns 403 there, the cause is in the service, not the router. My best guess, not checked: clinic shadow uses the clinic's first linked manager as `entityId`, and for a clinic with no manager that id is empty. `sideOf` and `staffClinicScope` then return 403 "Missing profile scope". This could be what happens on "Test Clinic". I could not check that without dev data, and I did not change it.
  - The fix is in the shared layer, so it only takes effect after a layer deploy plus deploys of the bookings and platform functions.

## 2. CTF-126: Specialist Patients page empty (needs a product decision and a dev data fix; no code change)

- **Repo / branch:** none.
- **Root cause, from reading the code:**
  - A specialist's Patients list (`POST /patients/list`) reads OpenSearch `patients-<env>` filtered on `patientSpecialistIds`. Those ids come from `PatientSpecialist` rows.
  - The booking API creates those rows on create and reschedule (`linkPatient` in `modules/cosmediate-bookings/services/appointment.service.mjs`) and reindexes the patient. That path is correct.
  - The Eemhuis demo bookings of the specialist login (Sanne: `upcoming-2` and `done-2` in `scripts/lib/dev-demo/activity-plan.mjs`) are written straight to `Appointment` with SQL. The script writes no `PatientClinic` or `PatientSpecialist` rows and sends no patient reindex. So Sanne has bookings but no linked patients.
  - The Bookings scope and the Patients scope also differ by design. A specialist's Bookings list includes clinic-as-whole bookings (`specialistAppointmentWhere`: own bookings OR `specialistId` null). Patients only lists patients linked to the specialist. So counts like "Afgerond (2)" can include bookings that would never link a patient to her.
- **Why I stopped:** the ticket says itself that whether specialists should see patients at all, and which ones (only their own bookings, or also clinic-as-whole bookings), is a privacy decision. The other options are hiding the Patients menu and the "Patiënt toevoegen" button for specialists, or changing the empty-state wording at 390px. All of these need the product owner to decide. Fixing the demo data is a dev DB change, which I may not make.
- **Possible follow-ups once decided:** have `dev-demo-activity` write the `PatientClinic`/`PatientSpecialist` links for its bookings and reindex those patients (a one-off data repair on dev); and/or line up the specialist patient scope with the bookings scope; and/or hide Patients for specialists.

## 3. CTF-127: Staff demo accounts listed as UNCONFIRMED self-signup patients (fixed in the tooling; a dev data step is still needed)

- **Repo / branch:** cosmediate-backend, `claude/ctf-127-reindex-retired-demo-patients`
- **Commit:** `a17dd16`
- **Root cause:** the `lizza.schrader+demo-*` and `nelsonarcher82+demo-*` logins were created through the public sign-up flow. That creates a PATIENT identity and a `Patient` profile (Self Signup, UNCONFIRMED until the code is confirmed). `scripts/dev-demo-accounts.mjs` then gives each login its staff role and retires that profile with SQL (`deleted = true`). SQL sends no index events, and `scripts/dev-demo-reindex.mjs` never sent patient events. So `patients-dev` kept the sign-up documents, and the admin Patients list (which reads OpenSearch) still shows them.
- **Fix:** `dev-demo-reindex.mjs` now also sends `ENTITY_TYPE#PATIENT` `UPDATE` events for every Patient profile of a `DEMO_ACCOUNTS` e-mail. The patient indexer rebuilds each document from Postgres, so retired profiles get `deleted: true`, and `createActiveDocsQuery` already filters deleted documents out. The README is updated to match.
- **Files:** `scripts/dev-demo-reindex.mjs`, `scripts/dev-demo-README.md`
- **Tests:** `node --check` OK, eslint on the script is clean, `npm run test:dev-demo` passes 44/44, full `run-tests.sh` passes 70/70. The script itself needs the dev DB and AWS, so it was not run, not even as a dry run.
- **Needs doing by someone with dev credentials:**
  - Run `node scripts/dev-demo-reindex.mjs` as a dry run, then with `--apply`. Until then the stale rows stay visible on dev.
  - I assumed `dev-demo-accounts` has already retired those Patient rows on dev, as its code does. If they are still `deleted = false` on dev, run `dev-demo-accounts --apply` first.
  - Optional product question: should the admin Patients list also hide patients whose identity role is no longer PATIENT, as a guard against other accounts converted the same way? Not done.

## 4. CTF-128: City shown twice in booking emails (fixed)

- **Repo / branch:** cosmediate-backend, `claude/ctf-128-email-city-twice`
- **Commit:** `554937a`
- **Root cause:** `clinicLocation()` in `lambda-service-provider/nodejs/lib/mailer/templates/booking/_booking-utils.mjs` always joined `completeAddress` and `city`. Stored addresses are already complete ("Utrechtseweg 40, 3818 EM Amersfoort, Netherlands"), so the city appeared twice. This affects every booking email (booked, cancelled, rescheduled, reminder) and the .ics location.
- **Fix:** the city is left out when the address already contains it as a whole word (case-insensitive, Unicode-aware). A street-only address still gets ", city". A street named after the city ("Amsterdamseweg 5") is not mistaken for the city.
- **Files:** `_booking-utils.mjs` and `tests/booking/emails.test.mjs` (new CTF-128 test: unit cases, plus the rendered cancelled and booked emails and their attachments).
- **Tests:** `npm run test:booking-emails` passes 24/24; the new test fails without the fix. `npm run test:i18n` passes 86/86. Full `run-tests.sh` passes 70/70. eslint is clean.
- **Unverified:** no real email was sent. This is a shared layer change, so it needs a layer deploy plus redeploys of the functions that send booking emails.

## 5. CTF-106 (Retest): Admin bookings "All (13)" vs tabs adding up to 11 (already fixed; no change)

- **Check:** frontend `apps/app/src/tenants/Clinic/sections/Bookings/lib/tabs.ts` on `dev`. "All" filters on `LISTED_STATUSES`, the same five statuses the tabs cover, so RESCHEDULED rows are excluded. Admins open on "All" (`defaultTab`). The "All" count in `Bookings/index.tsx` uses `withTabFilters(base, "all")`. Upcoming and To close split CONFIRMED by time, so the tab counts add up to All.
- **Tests:** `pnpm install --frozen-lockfile`, then `npx vitest run src/tenants/Clinic/sections/Bookings` in `apps/app`: 4/4 pass. The 3 Dec retest comment in Jira also confirms it on dev (All 25 = 0+5+3+16+1).
- **Branch:** none.

## 6. CTF-77 (Retest): Reschedule emits rescheduled and new-booking events (already fixed; no change)

- **Check:**
  - `rescheduleAppointment` still publishes `appointment.rescheduled` (old row) and `appointment.created` (new row). The created event carries `rescheduledFromId`, which is option (b) in the ticket.
  - `appointmentEmailFor` in `lambda-service-provider/nodejs/lib/mailer/booking-emails.mjs` returns null for a CREATED event that has `rescheduledFromId`. So each party gets exactly one "rescheduled" email.
  - Bell notifications (`lib/notifications/event-notifications.mjs`) follow the same email plan, so there is no extra "Nieuwe boeking". The realtime push sends `booking.created` with `rescheduledFromId` set, so clients can tell it apart.
  - The reason is stored in its own `rescheduleReason` column, not in `cancellationReason`.
- **Tests:** the existing `CTF-77: a reschedule ... sends exactly one 'rescheduled' email per party` in `tests/booking/emails.test.mjs` passes (part of 24/24). The Jira retest on 3 Dec also confirms it on dev.
- **Branch:** none.
- **Note:** other EventBridge consumers still receive both events. If any future consumer counts `appointment.created`, it must ignore events that have `rescheduledFromId`.

---

## Summary table

| Ticket | Result | Repo | Branch | Commit |
|---|---|---|---|---|
| CTF-125 | Fixed (router shadow allowlist) | backend | `claude/ctf-125-shadow-read-posts` | `f89500b` |
| CTF-126 | Stopped: needs a product/privacy decision and a dev data repair | – | – | – |
| CTF-127 | Tooling fixed; the dev reindex run is still needed | backend | `claude/ctf-127-reindex-retired-demo-patients` | `a17dd16` |
| CTF-128 | Fixed (email address line) | backend | `claude/ctf-128-email-city-twice` | `554937a` |
| CTF-106 | Already fixed on dev; nothing to change | frontend | – | – |
| CTF-77 | Already fixed on dev; nothing to change | backend | – | – |
