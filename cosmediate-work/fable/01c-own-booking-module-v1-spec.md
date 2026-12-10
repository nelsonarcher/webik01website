# Own booking module v1: appointment request spec

Follows from the recommendation in `01-booking-platforms-research.md` for 1205154515286766 (build our
own) vs 1205154323826010 (API integration PH2). This ticket was not in the assigned list; the spec is
a short starting point so the recommendation can be acted on. Not built.

## 1. Scope

Request-and-confirm, not a calendar. A visitor asks a clinic for an appointment; the clinic accepts,
proposes another time or declines. This is also the billing event for the pricing model
("confirmed new-client appointment").

Out of v1: live availability, payments/deposits, rescheduling by the visitor, SMS, calendar sync
(ICS file only), vendor API integrations.

## 2. Flow

1. Visitor on a clinic profile clicks "Afspraak aanvragen". Clinics with their own online agenda and no
   module show "Boek bij kliniek" (tracked deep link) instead.
2. Form: treatment category (from the clinic's list), 2-3 preferred time windows (day + morning /
   afternoon / evening), name, e-mail, phone, optional note (with the hint "deel geen medische
   gegevens"), "Ik ben 18 jaar of ouder", consent to share the request with this clinic.
3. E-mail verification link (stops spam and wrong addresses). Request becomes `submitted` on click.
4. Clinic gets an e-mail (no treatment details in the subject) and a dashboard item. Actions:
   **Accept** one of the windows with an exact time; **Propose** another time; **Decline** with a reason.
   On accept the clinic ticks "nieuwe klant" or "bestaande klant".
5. Visitor gets confirmation with an ICS attachment and the clinic's contact details, or the proposal
   with accept/decline buttons.
6. Reminders to the clinic after 24h; after 72h without answer the request expires and the visitor is told and shown other clinics.
7. 24h after the appointment time the visitor gets a review invitation (verified review).
8. Clinic can flag no-show or "existing client" within 14 days (see pricing rules).

## 3. States

```
draft -> submitted -> accepted -> completed
                  \-> proposed -> accepted | declined_by_visitor | expired
                  \-> declined_by_clinic
                  \-> expired            (72h without clinic action)
accepted -> cancelled_by_visitor | cancelled_by_clinic | no_show (flag within 14 days)
```

Billable when: state reached `accepted`, `is_new_client = true`, not cancelled before the appointment
time, and not flagged no-show within 14 days. Billing reads this once per month.

## 4. Data model

```sql
CREATE TABLE appointment_request (
  id                UUID PRIMARY KEY,
  clinic_id         INT NOT NULL REFERENCES clinic(id),
  location_id       INT REFERENCES clinic_location(id),
  treatment_category_id INT NOT NULL REFERENCES treatment_category(id),
  status            TEXT NOT NULL,                 -- see states
  visitor_name      TEXT NOT NULL,
  visitor_email     TEXT NOT NULL,
  visitor_phone     TEXT,
  note              TEXT,                           -- max 500 chars
  preferred_windows JSONB NOT NULL,                 -- [{date, part_of_day}]
  confirmed_start   TIMESTAMPTZ,
  is_new_client     BOOLEAN,                        -- set by clinic on accept
  decline_reason    TEXT,
  consent_text_version TEXT NOT NULL,               -- which consent wording was shown
  consent_at        TIMESTAMPTZ NOT NULL,
  email_verified_at TIMESTAMPTZ,
  source            TEXT,                           -- profile, compare, search, concern-explorer
  billable          BOOLEAN NOT NULL DEFAULT false,
  billed_invoice_id INT,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  purge_after       DATE NOT NULL                   -- created_at + 12 months; nightly job deletes personal fields
);

CREATE TABLE appointment_request_event (            -- audit trail, also drives response-time analytics
  id BIGSERIAL PRIMARY KEY, request_id UUID NOT NULL REFERENCES appointment_request(id),
  actor TEXT NOT NULL CHECK (actor IN ('visitor','clinic','system')),
  from_status TEXT, to_status TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

## 5. Rules

- Rate limits: 3 requests per e-mail address per day; captcha after the first; one open request per visitor per clinic.
- E-mails: neutral sender ("Cosmediate"), no treatment name in the subject, treatment category only in the body.
- Clinic dashboard shows contact details only for requests to that clinic; access logged.
- Roles: Cosmediate and the clinic are each controller for their own use of the request; this goes in
  the clinic terms. The clinic may use the data only to handle the request.
- Retention: personal fields purged 12 months after creation; aggregated counts kept.
- Under-18 box not ticked: no submission.
- No medical triage: the note field is passed on unread by Cosmediate; the form says so.

## 6. Metrics (feed Analytics Pro)

Requests per clinic and treatment category; acceptance rate; median response time; expiry rate;
new-client share; no-show flags; review conversion. Show per clinic only with 10+ requests.

## 7. Acceptance criteria

- [ ] A request cannot reach a clinic before e-mail verification.
- [ ] Clinic can accept, propose or decline from the e-mail link (after login) and from the dashboard.
- [ ] Expiry after 72h notifies the visitor.
- [ ] Billable flag follows the rule in section 3 exactly (unit tests on the state machine).
- [ ] Purge job removes personal fields after 12 months (test with a back-dated record).
- [ ] No treatment detail appears in any e-mail subject line.

## 8. Effort

Backend + state machine 5-6 days; visitor form 3 days; clinic dashboard actions 4-5 days; e-mails and
ICS 2 days; billing export 2 days; QA 3 days. About 4 weeks for one developer.
