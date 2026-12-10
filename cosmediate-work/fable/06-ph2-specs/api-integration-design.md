# API integration with booking platforms PH2: technical design

Asana: 1205154323826010 (subtasks 1205154323826016 "Kickback: percentage/cut system",
1205154323826019 "check first whether building our own booking platform is better").
Status: design draft, 2026-12-10. Builds on `01-booking-platforms-research.md` (recommendation) and
`01c-own-booking-module-v1-spec.md` (own request-and-confirm module).

**Read this first.** Neither vendor's API documentation could be opened from the work environment;
section 0 lists the little that search summaries showed.
Everything about endpoint names, fields, authentication details and limits is an assumption and is
tagged **[UNKNOWN]** or **[ASSUMED]**. The design is built so those unknowns sit inside one adapter
per vendor; the rest does not change when they are resolved.

## 0. What two web searches found on 2026-12-10 (search summaries, pages not opened)

- **Pabau.** Documented read endpoints exist: list appointments (future, filterable by date) and get
  appointment by id. The newer reference puts the API key **in the URL path**
  (`https://api.oauth.pabau.com/{api_key}/appointments/{appointment_id}`); a legacy route takes it as
  a query parameter. Webhooks cover appointment, client, activity, lead and invoice, including
  cancellation. **No create-appointment endpoint turned up.** Until Pabau confirms one, assume the
  write path for Pabau is "create a lead" plus webhooks for what happens next, not a direct booking.
  Sources: https://support.pabau.com/en/api/overview ; https://support.pabau.com/en/api/list-appointments ;
  https://support.pabau.com/en/api/get-appointment ; https://support.pabau.com/en/api/webhooks ;
  https://support.pabau.com/en/api/list-of-webhooks
- **Clinicminds.** No public developer documentation for the Bookings API add-on was found. Everything
  about it has to come from Clinicminds directly.

Consequences for this design:
- A key in the URL means the key leaks into any log that records request URLs. The HTTP client for
  the Pabau adapter must redact URLs in logs and error reports, and must not follow redirects to
  other hosts.
- The adapter flag `supports_create_booking` is added. Where it is false, the clinic page shows real
  availability (if readable) and sends a request or lead; the booking is then confirmed by the clinic
  and learned through the webhook. Attribution still works through the lead id.
- Phase B (create booking) is only certain for a vendor that confirms a write endpoint. That makes
  question 3 in section 10 the first one to ask.

## 1. Decision and scope

- Subtask 1205154323826019 is answered in the research: build the own request-and-confirm module
  first, integrate one vendor after that. This document is the design for that one integration.
- **Primary target: Clinicminds.** It is the Dutch product built for injectables clinics, so it is
  the most likely system at type 1 clinics. Its Bookings API is a paid add-on per clinic, with terms
  not yet known.
- **Second adapter: Pabau.** It has documented API keys with per-key permissions and webhooks for
  appointments, clients, leads and invoices (per search summaries of its support site). If Clinicminds'
  terms turn out to be unworkable, Pabau becomes the first adapter; the design is the same.
- Go/no-go rule from the research: start building only when 5 or more live Cosmediate clinics on the
  same system ask for it, and the scraper's fingerprint counts confirm that system's share.

Out of scope: payments at booking time, writing medical data, syncing patient records, Salonized
(read-only endpoints, owned by Treatwell, a competitor).

## 2. Integration levels and what this design delivers

| Level | What the visitor gets | In this design |
|---|---|---|
| 3. Read availability | Real open slots on the Cosmediate clinic page | Yes, phase A |
| 4a. Create booking | Booking made on Cosmediate lands in the clinic's calendar | Yes, phase B |
| 4b. Status sync back | Cosmediate learns about completed, cancelled, no-show | Yes, phase B (webhook or polling) |
| Payments, prepayment | | No |

Phase A alone is useful: it shows real slots and hands over to the own request module with a chosen
time, so attribution is already strong.

## 3. Architecture

```
visitor -> Cosmediate web app
              |  read slots (cache)             create booking (sync call, 8 s timeout)
              v                                  v
        integration service  ---------------------------------------------+
          - connection store (per clinic: vendor, credentials, mapping)   |
          - adapter interface  <- ClinicmindsAdapter, PabauAdapter        |
          - availability cache (Postgres table or Redis, TTL 5 min)       |
          - outbox + retry worker                                         |
          - webhook receiver / poller                                     |
          - reconciliation job (nightly)                                  |
              |                                                           |
              v                                                           v
        vendor API (per-clinic key)  <------ webhooks (if offered) -------+
```

The integration service is a module in the same codebase and database as the booking module, not a
separate deployment. One team, one deploy.

### Adapter interface

```python
class BookingAdapter(Protocol):
    vendor: str
    def check_connection(self, conn) -> ConnectionStatus: ...
    def list_services(self, conn) -> list[VendorService]: ...
    def list_practitioners(self, conn) -> list[VendorPractitioner]: ...
    def list_slots(self, conn, service_id, date_from, date_to, practitioner_id=None) -> list[Slot]: ...
    def create_booking(self, conn, req: BookingRequest, idempotency_key: str) -> VendorBooking: ...
    def cancel_booking(self, conn, vendor_booking_id, reason) -> None: ...
    def get_booking(self, conn, vendor_booking_id) -> VendorBooking: ...
    def list_changed_bookings(self, conn, since) -> list[VendorBooking]: ...   # polling fallback
    def parse_webhook(self, headers, body) -> list[VendorEvent]: ...          # verifies signature
```

Capabilities differ per vendor, so each adapter also declares flags: `supports_webhooks`,
`supports_idempotency`, `supports_source_field`, `supports_cancel`, `supports_create_booking`
(see section 0). The service chooses polling,
its own duplicate check, and so on from those flags.

## 4. Connecting a clinic

1. The clinic enables the API in its vendor account (Clinicminds: buys the Bookings API add-on
   **[UNKNOWN: price, who pays]**; Pabau: creates an API key with limited permissions).
2. In the Cosmediate dashboard the clinic pastes the key, or completes an OAuth flow if the vendor
   offers one **[UNKNOWN]**.
3. `check_connection` runs; then the clinic maps vendor services to Cosmediate treatment
   categories and vendor practitioners to Cosmediate doctor profiles. Unmapped services are not shown.
4. A test booking with a marked test client is created and cancelled.
5. The clinic signs the data processing terms for the integration (section 9).

Credentials: encrypted at rest with a key outside the database (libsodium sealed box or the cloud
KMS), never logged, never sent to the browser after entry. Minimum permissions: read services,
read availability, create and read appointments, create client. No access to medical records,
photos or prescriptions; refuse keys that have more if the vendor lets us see scopes **[UNKNOWN]**.

## 5. Data flow

### 5.1 Availability (read)

- On a clinic page view, read the availability cache for the next 14 days per mapped service.
- Cache miss or older than 5 minutes: fetch from the vendor in the background, serve stale data up to
  30 minutes with the label "beschikbaarheid kan afwijken".
- Before the visitor confirms, re-fetch the single chosen slot live.
- Rate limits **[UNKNOWN]**: assume 60 requests a minute per key. The cache plus one background
  refresh per clinic per 5 minutes stays far below that. Back off on HTTP 429 using the
  `Retry-After` header when present.

### 5.2 Create booking (write)

```
1. visitor picks slot, enters name, e-mail, phone, consent     -> booking row, state `pending_vendor`
2. generate idempotency key (uuid stored on the booking row)
3. adapter.create_booking(...) with: service, practitioner, start, client contact details,
   source marker "Cosmediate", external reference = our booking id
4a. success        -> store vendor_booking_id, state `confirmed`, e-mail the visitor
4b. slot taken     -> state `failed_slot_taken`, show 3 nearest slots
4c. timeout/5xx    -> state `unknown`; the retry worker resolves it (section 7)
```

Client matching **[UNKNOWN]**: whether the vendor de-duplicates clients by e-mail or creates a new
client record each time. If the API offers "find client by e-mail", do not use it to show anything
to the visitor (it would reveal whether someone is a patient there). Send the details and let the
vendor match.

Data minimisation: send only name, e-mail, phone, chosen service and time. No free-text medical
question goes through Cosmediate; the clinic's own intake form handles that.

### 5.3 Status sync back

Needed for commission (section 6), review invitations and no-show statistics.

- Webhooks if the vendor has them (Pabau: yes per its documentation summary; Clinicminds
  **[UNKNOWN]**, a Zapier trigger for new bookings exists, which suggests events are available).
  Receiver: verify signature **[UNKNOWN scheme]**, store the raw event, answer 200 within 2 seconds,
  process asynchronously, de-duplicate on event id.
- Polling fallback: `list_changed_bookings(since)` every 15 minutes per connection, or
  `get_booking` for each open booking once a day if no change feed exists.
- Events mapped to our states: rescheduled, cancelled by client, cancelled by clinic, completed
  (or arrived / checked out, whatever the vendor has **[UNKNOWN]**), no-show.

### 5.4 Sync model summary

| Data | Source of truth | Direction | Timing |
|---|---|---|---|
| Services, prices, durations | Vendor | Vendor to Cosmediate | Daily, plus a manual refresh button |
| Practitioners | Vendor for the calendar, Cosmediate for the public profile | Vendor to Cosmediate (ids only) | Daily |
| Availability | Vendor | Vendor to Cosmediate | Cache 5 min, live check at confirm |
| Booking creation | Cosmediate creates, vendor owns after that | Cosmediate to vendor | Synchronous |
| Booking status | Vendor | Vendor to Cosmediate | Webhook or 15-min poll |
| Client record | Vendor | Cosmediate sends contact details once | At booking |
| Reviews, ranking, clicks | Cosmediate | None | |

Cosmediate never edits or deletes anything in the vendor system except cancelling a booking it
created itself, at the visitor's request.

## 6. Commission attribution (kickback, subtask 1205154323826016)

The ticket describes a percentage of each booking. The pricing work recommends a **flat fee per
confirmed new client** (EUR 25 or 35) instead, because Cosmediate cannot see the final treatment
price and a percentage needs revenue data from the clinic. The attribution logic below supports both;
the fee rule is a configuration value.

Attribution rule:

1. A booking is **attributed** when it was created through the Cosmediate API call (we hold the
   vendor booking id and our external reference is on it). No cookie or click evidence needed.
2. It is **billable** when the vendor reports it completed, or 3 days after the appointment time if
   no cancel or no-show event arrived (same rule as the own module), and the client is new.
3. **New client** test, in order of preference: (a) vendor field "new client" or the client's
   created date equals the booking date **[UNKNOWN whether exposed]**; (b) no earlier booking by the
   same hashed e-mail or phone at this clinic in Cosmediate's own records; (c) the clinic may mark
   "existing client" within 14 days, with a reason, and Cosmediate samples these.
4. Rescheduled bookings keep their attribution. A cancelled booking that is rebooked directly at the
   clinic within 30 days by the same contact details stays attributed (written in the terms; it can
   only be detected if the vendor exposes the new booking **[UNKNOWN]**, otherwise it relies on the
   clinic's honesty and the sample check).
5. Percentage variant, if the team wants it: needs the invoice or price field of the completed
   appointment (Pabau has an invoice webhook per the documentation summary; Clinicminds
   **[UNKNOWN]**). Fall back to the listed price of the booked service times the percentage, capped.

Ledger: one row per attributed booking with state `pending`, `billable`, `void`, `invoiced`,
`disputed`, the rule that fired and the evidence (event ids). Monthly invoice per clinic from this
ledger; the clinic sees the same rows in its dashboard and can dispute a row for 14 days.

Leakage that the integration cannot stop: the visitor sees the slot on Cosmediate and then books on
the clinic's own widget. Mitigations: the "via Cosmediate" source option, flat monthly subscription
tiers (no per-booking incentive to bypass), and comparing click-outs with attributed bookings per
clinic to spot outliers.

## 7. Failure handling

| Failure | Detection | Handling |
|---|---|---|
| Vendor timeout or 5xx on create | No response within 8 s, or 5xx | State `unknown`. Worker checks after 30 s, 2 min, 10 min: look up by external reference or by client and time; if found, confirm; if not found after the last check, retry once with the same idempotency key; if still failing, tell the visitor by e-mail and offer the request-and-confirm flow. Never show "confirmed" before the vendor confirms |
| Duplicate booking after retry | Two vendor bookings with the same external reference | Cancel the newer one, alert staff. Prevented by the idempotency key if supported **[UNKNOWN]**, otherwise by the lookup before retry |
| Slot taken between display and confirm | Vendor conflict error | Offer the nearest 3 slots; no automatic rebooking |
| Invalid or revoked API key | 401 or 403 | Mark the connection `broken`, e-mail the clinic, fall back to the request-and-confirm module on the clinic page within one request |
| Rate limit | 429 | Exponential backoff with jitter; serve cached availability with the stale label; circuit breaker opens after 5 consecutive failures for 5 minutes |
| Vendor outage | Circuit breaker open on many connections | Banner in the admin dashboard; clinic pages switch to request-and-confirm |
| Webhook missed or out of order | Gap found by the nightly reconciliation | Reconciliation compares all open bookings with `get_booking` and repairs state; events carry a vendor timestamp, older events never overwrite newer state |
| Forged webhook | Signature check fails | Reject with 401, count, alert above a threshold |
| Service mapping deleted at the vendor | 404 on the service, or missing from the daily sync | Hide the service on Cosmediate, notify the clinic |
| Time zone or daylight-saving mismatch | Tests | Store UTC, convert with Europe/Amsterdam, test the two change-over dates |
| Vendor changes or ends the API | Contract tests fail in the daily run | Adapter version pinned; the request-and-confirm fallback keeps the clinic bookable |
| Cosmediate outage during a vendor webhook | Vendor retries **[UNKNOWN policy]** | Reconciliation covers what retries miss |

Operational basics: structured log per vendor call (no personal data in logs), metrics for error
rate and latency per vendor, a daily contract test against a vendor sandbox or a test clinic account
**[UNKNOWN whether a sandbox exists]**, and an admin page listing connections with their state.

## 8. Data model additions

```sql
CREATE TABLE integration_connections (
  id            BIGSERIAL PRIMARY KEY,
  clinic_id     BIGINT NOT NULL REFERENCES clinics(id),
  vendor        TEXT NOT NULL,                -- clinicminds, pabau
  credentials   BYTEA NOT NULL,               -- encrypted
  status        TEXT NOT NULL,                -- active, broken, paused
  capabilities  JSONB NOT NULL DEFAULT '{}',
  last_ok_at    TIMESTAMPTZ,
  last_error    TEXT,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (clinic_id, vendor)
);

CREATE TABLE integration_mappings (
  connection_id BIGINT NOT NULL REFERENCES integration_connections(id) ON DELETE CASCADE,
  kind          TEXT NOT NULL,                -- service, practitioner, location
  vendor_id     TEXT NOT NULL,
  local_id      BIGINT NOT NULL,
  PRIMARY KEY (connection_id, kind, vendor_id)
);

ALTER TABLE bookings ADD COLUMN connection_id BIGINT REFERENCES integration_connections(id);
ALTER TABLE bookings ADD COLUMN vendor_booking_id TEXT;
ALTER TABLE bookings ADD COLUMN idempotency_key UUID;
ALTER TABLE bookings ADD COLUMN vendor_state TEXT;
ALTER TABLE bookings ADD COLUMN vendor_synced_at TIMESTAMPTZ;

CREATE TABLE integration_events (
  id            BIGSERIAL PRIMARY KEY,
  connection_id BIGINT NOT NULL,
  vendor_event_id TEXT,
  kind          TEXT NOT NULL,
  payload       JSONB NOT NULL,               -- purge after 30 days
  received_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  processed_at  TIMESTAMPTZ,
  UNIQUE (connection_id, vendor_event_id)
);
```

## 9. Security, privacy, contracts

- Roles under the AVG: the clinic is controller for its patient records. For the booking data
  Cosmediate passes on, Cosmediate is controller for its own platform account data and passes
  contact details to the clinic at the visitor's request. Whether the integration makes Cosmediate a
  processor for the clinic on any part is a question for the lawyer; either way a written agreement
  per clinic is needed, and the integration goes into the DPIA
  (`05-setup-plans/avg-gdpr-register-and-dpia-starter.md`).
- A booking for a cosmetic treatment at a named clinic is health-related data. Explicit consent text
  at booking, minimal fields, raw webhook payloads purged after 30 days, no payloads in logs.
- Vendor contract points to settle: API terms and price, whether a marketplace may resell or
  display availability, rate limits, sandbox, notice period for breaking changes, liability, and
  whether the vendor will add a "Cosmediate" booking source. Pabau publishes developer terms
  (https://www.pabau.com/partners/developer-terms); read them before building.

## 10. Unknowns to resolve before estimating (send with the drafts in `01b-vendor-api-inquiry-drafts.md`)

| # | Question | Blocks |
|---|---|---|
| 1 | Clinicminds Bookings API: price per clinic, and can a partner cover or waive it | Go/no-go |
| 2 | Authentication: static key or OAuth; scopes available | Connection flow |
| 3 | Endpoints for services, practitioners, availability, create, cancel, get, change feed | Adapter |
| 4 | Webhooks: events, signature, retry policy | Status sync |
| 5 | Idempotency support and an external reference field | Duplicate handling |
| 6 | Booking source or tag field | Attribution |
| 7 | Completed, no-show and new-client indicators; invoice amount | Commission |
| 8 | Rate limits | Cache design |
| 9 | Sandbox or test account | Testing |
| 10 | Terms for marketplaces showing availability | Legal |

## 11. Phasing and effort (rough, assumes the answers are favourable)

| Phase | Content | Effort |
|---|---|---|
| 0 | Vendor answers, contract, test account | 2 to 6 weeks elapsed, little work |
| A | Connection store, adapter interface, service mapping, availability cache, slots on clinic page | 2 to 3 weeks |
| B | Create and cancel booking, unknown-state worker, webhook receiver or poller, reconciliation | 3 to 4 weeks |
| C | Commission ledger rules for integrated bookings, clinic dispute screen, admin connection page | 1 to 2 weeks |
| D | Second adapter (Pabau or Clinicminds, whichever was not first) | 2 to 3 weeks |

Ongoing: assume half a day a month per adapter for maintenance, more when the vendor changes its API.

## 12. Acceptance criteria

- [ ] A clinic can connect, map services and pass the test booking without staff help.
- [ ] Slots shown are never older than 30 minutes, and the chosen slot is checked live before confirm.
- [ ] A vendor timeout never produces a "confirmed" message, and never two bookings.
- [ ] A revoked key switches the clinic page to request-and-confirm within one request.
- [ ] Every attributed booking has a ledger row with the evidence that made it billable or void.
- [ ] Nightly reconciliation repairs a deliberately dropped webhook in the test suite.
- [ ] No personal data appears in application logs (checked by a test that scans the log output).
