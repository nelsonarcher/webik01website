# Loyalty program (user side) PH3: spec

Asana: 1205162330668014 (subtasks 1205173239196822 "points when booking through Cosmediate",
1205173239196823 "points usable for discounts on new bookings or in the webshop").
Status: draft for team decision. Written 2026-12-10. One web search was done on the advertising code (section 7, point 3);
every other legal point is from memory and marked "verify". Nothing here is legal advice.

## 1. Recommendation in short

- Run a simple points program: **flat points per completed, verified appointment**, not a percentage
  of what the customer spends.
- Points are **redeemable only outside medical treatments**: webshop products (skincare) and
  non-medical treatments. No points discount on botulinum toxin, fillers or other medical cosmetic
  treatments until a lawyer has confirmed it is allowed.
- The advertising code for medical cosmetic treatments (section 7, point 3) reportedly rules out
  discount actions on botox and fillers, not only on prescription medicines. So the safe reading is
  wider than "no prescription products": **no redemption on any medical cosmetic treatment by a
  doctor** (injectables, fillers, surgery), only on the webshop and on non-medical treatments such as
  facials. Whether earning on medical treatments is allowed is the open legal question that decides
  if this program is worth building.
- Cosmediate funds the base points out of its per-client fee. Clinics may add an optional bonus that
  they fund themselves.
- Do not build this before the booking module has at least a few hundred completed appointments per
  month. Until then a loyalty program costs more in build and legal review than it returns.

## 2. Why a loyalty program, and what it must do

The platform's main leak is that after the first visit the customer books directly with the clinic.
Repeat treatments (every 3 to 6 months for injectables) are where clinics earn, and the pricing model
only bills the clinic for *new* clients. A loyalty program has two jobs:

1. Give the customer a reason to keep booking through Cosmediate, so reviews, data and the
   relationship stay on the platform.
2. Give Cosmediate a reason to be present at the repeat visit, without charging the clinic the
   new-client fee again.

It should not push people towards more or earlier medical treatments. That is both the legal risk
(section 7) and the reputational one for a platform positioned as the trusted, independent guide.

## 3. Mechanics

### Earning

| Event | Points | Condition |
|---|---|---|
| Completed appointment booked through Cosmediate | 500 | Clinic marked it completed, or 3 days passed after the appointment without a no-show mark |
| Verified review after that appointment | 200 | Published after moderation; same points for any score (never reward only positive reviews) |
| Profile completed, e-mail verified | 100 | Once |
| Referral: a friend completes a first appointment | 500 for each | Max 5 per year; different payment or contact details required |
| Clinic bonus (optional, clinic-funded) | 0 to 1,000 | Set per clinic, only on non-medical treatments (section 7) |

1 point = EUR 0.01 of redemption value. So a completed appointment earns EUR 5.

Rules:
- Points are flat per appointment, the same for a EUR 150 and a EUR 900 treatment. This keeps the
  program from rewarding higher spend on medical treatments.
- Points become available 14 days after the appointment (covers cancellations and disputes).
- Points expire 24 months after they were earned. Expiry is shown in the account, with an e-mail
  60 days before.
- No cash-out, no transfer between accounts, no purchase of points.
- Minimum age 18 for the whole program.

### Tiers (optional, later)

Skip tiers in the first version. If added: Brons (default), Zilver after 3 completed appointments in
12 months (review points doubled, early access to webshop offers). Do not attach tier status to
treatment frequency targets ("book again within 8 weeks to keep your level"): that is a push towards
more treatments.

### Redeeming

| Where | How | Limit |
|---|---|---|
| Webshop (if built) | Points as discount at checkout | Up to 30% of the basket |
| Non-medical treatment (for example a facial) booked through Cosmediate | Voucher code shown to the clinic; Cosmediate reimburses the clinic | Max EUR 25 per appointment |
| Donation to a charity | Fixed blocks of 500 points | None |

Blocked: any treatment category flagged `medical_cosmetic` (all injectables including fillers, surgery,
laser by a doctor) and, within that, anything flagged `involves_prescription_medicine` (botulinum toxin, some
fillers with lidocaine depending on classification, prescription creams, weight-loss injections).
The flag sits on the treatment category and is set by Cosmediate, not by the clinic.

### Customer-facing copy (NL, draft)

"Spaar punten bij elke afspraak die je via Cosmediate boekt. Je krijgt 500 punten na je afspraak en
200 punten voor een review, wat je ook van de behandeling vond. Punten kun je gebruiken in de
webshop of als korting op niet-medische behandelingen. Punten zijn 24 maanden geldig."

## 4. Economics

Assumptions from `02-pricing-strategy.md`: Cosmediate earns EUR 25 to 35 per confirmed new client,
or a subscription. Repeat bookings earn Cosmediate nothing under the current price list.

Cost per appointment if everything is redeemed: EUR 5 (appointment) + EUR 2 (review, if written).
Typical breakage (points never redeemed) in retail programs is often quoted at 15 to 30%; assume 20%
until there is data. Expected cost per appointment with a 30% review rate:
(500 + 0.3 x 200) x 0.01 x 0.8 = **EUR 4.48**.

| Case | Revenue to Cosmediate | Points cost | Margin left |
|---|---|---|---|
| New client, pay-per-client clinic (EUR 35) | 35.00 | 4.48 | 30.52 |
| New client, type 1 booking module (EUR 25) | 25.00 | 4.48 | 20.52 |
| Repeat booking, no fee | 0.00 | 4.48 | -4.48 |
| Repeat booking with a EUR 5 "returning client" fee | 5.00 | 4.48 | 0.52 |

The repeat booking is the problem. Three options:

- **A. Returning-client fee.** Charge clinics a small fee (EUR 5) per completed repeat booking through
  the platform, used to fund the points. Simple, but it is a new charge on top of the price list, and
  clinics will ask why they pay for their own existing clients.
- **B. Subscription includes it.** Groei and Pro clinics get loyalty included; pay-per-client clinics
  do not take part in points for repeat bookings. This turns loyalty into a reason to upgrade.
- **C. Cosmediate absorbs it** as retention marketing, capped per customer (max 4 earning
  appointments per year, EUR 20).

Recommendation: **B, with the cap from C**. It needs no new line on the price list and gives
subscription clinics something concrete for their money.

Liability: unredeemed points are a debt on the balance sheet. At 1,000 appointments a month the
outstanding liability after a year is roughly 12,000 x EUR 4.48 = EUR 54,000 before redemptions.
Ask the accountant how to book it (provision at expected redemption value) and how VAT applies when
points are used as a discount.

Budget guard: a monthly cap on points issued (configurable); when reached, the earning rule drops to
250 points with a notice in the terms that earning rates can change for future appointments.

## 5. Clinic cost share

| Element | Who pays | How it is settled |
|---|---|---|
| Base points (appointment, review, referral) | Cosmediate | From fee or subscription revenue |
| Clinic bonus points | Clinic | Added to the monthly invoice at EUR 0.01 per point issued |
| Redemption on a treatment at the clinic | Cosmediate | Credit on the clinic's next invoice, or payout if the balance is negative |
| Redemption in the webshop | Cosmediate | Margin on the product |

Clinic bonus points are invoiced when issued, not when redeemed, so Cosmediate carries no credit
risk on the clinic. The clinic sees a ledger of points issued in its name and vouchers redeemed.

## 6. Fraud and abuse risks

| Risk | Control |
|---|---|
| Fake appointments between a clinic and friendly accounts to farm points | Points only after the clinic is billed or the appointment is under an active subscription; cap of 4 earning appointments per customer per year; flag clinics where over 20% of completed appointments come from accounts created in the last 7 days |
| Clinic marks no-shows as completed (or the other way round, to avoid the fee) | Customer confirmation e-mail "Is je afspraak doorgegaan?" on a sample; mismatch rate per clinic on the admin dashboard |
| Self-referral with several e-mail addresses | Referral points only after the friend's completed appointment; same device, payment or phone number blocks the reward; max 5 per year |
| Review farming for points | Points only for reviews tied to a completed appointment, one per appointment; text must pass the existing moderation heuristics |
| Account takeover to spend points | Re-authentication before redemption; e-mail on every redemption; voucher codes single-use and valid 30 days |
| Voucher reuse at the clinic | Clinic redeems the code in its dashboard; the code is marked used server-side |
| Points issued on bookings later cancelled or refunded | 14-day pending period; clawback of pending points on cancellation |
| Staff abuse (manual adjustments) | Every manual adjustment needs a reason and is logged; weekly report of manual adjustments above 1,000 points |

## 7. Dutch legal constraints (all "verify with a lawyer")

1. **Public advertising of prescription medicines is banned** (Geneesmiddelenwet art. 85, as used in
   `02-pricing-strategy.md`). A discount, points multiplier or voucher tied to a botulinum toxin
   treatment can be read as promoting a prescription medicine to the public. This is the reason
   redemption is blocked on those categories and earning is flat. Open question for the lawyer:
   is even flat earning on an appointment that involved a prescription medicine acceptable, given
   that the points reward the booking and not the product? If the answer is no, exclude those
   appointments from earning and say so plainly to customers.
2. **Inducement rules (gunstbetoon)** in the Geneesmiddelenwet mainly concern benefits between
   companies and prescribers. A clinic-funded bonus is a consumer benefit, so probably outside it,
   but a Cosmediate benefit to a clinic or doctor linked to prescribing volume would not be. Keep any
   clinic rewards unrelated to prescription volumes. Verify.
3. **Advertising code for medical cosmetic treatments by doctors** (Code Medische Cosmetische
   Behandelingen uitgevoerd door Artsen, CCBA, part of the Nederlandse Reclame Code). Per a search
   summary of the 2018 text (not opened directly): no time pressure, no promotional actions that
   require committing to a purchase or treatment, and no advertising aimed at minors. A consumer
   programme report (Radar) says doctors agreed that actions aimed primarily at discounts on botox
   and fillers are no longer allowed. Consequences for the design: no points discount on injectables
   (already blocked), no prize draws for treatments, no "expires this week" bonuses, 18+ only.
   **This code may also catch earning**: points that are only given when someone undergoes a
   treatment could count as a promotional action tied to a treatment. The code binds advertisers of
   treatments by doctors; whether a platform's own loyalty scheme falls under it is the first question
   for the lawyer. If it does, limit earning to reviews, profile and non-medical treatments.
   Sources: https://www.reclamecode.nl/nrc/code-for-medical-cosmetic-treatments-performed-by-physicians/?lang=en ;
   https://nvdv.nl/storage/app/media/uploaded-files/Code%20medische%20cosmetische%20behandelingen%202018.pdf ;
   https://radar.avrotros.nl/artikel/geen-kortingsacties-voor-botox-en-fillers-16171 ;
   https://www.rijksoverheid.nl/onderwerpen/cosmetische-ingrepen/voorlichting-over-cosmetische-ingrepen
4. **Unfair commercial practices and reviews** (EU Omnibus rules in the Burgerlijk Wetboek; ACM
   guidance). Rewarding reviews is allowed only if the reward does not depend on the score and is
   disclosed. Add a line near reviews: "Schrijvers van reviews ontvangen spaarpunten, ongeacht hun
   beoordeling."
   The review policy (`05-setup-plans/ops-clinic-verification-and-review-policy.md`, rule 4) says
   clinics may not reward reviews. Platform points do not break that rule as written, but the public
   policy text must be extended with the sentence above before review points go live, and clinic
   bonus points must never be linked to writing a review.
5. **AVG/GDPR.** The points ledger shows which clinic someone visited and when, which can reveal
   health-related information. Lawful basis: contract for the ledger itself, separate consent for
   marketing e-mails about points. Add the program to the processing register and DPIA starter
   (`05-setup-plans/avg-gdpr-register-and-dpia-starter.md`); delete the ledger with the account,
   keeping only what tax law requires for invoices.
6. **Financial regulation.** Points that cannot be bought and are redeemable only inside Cosmediate
   should fall outside the e-money rules. Never sell points or allow cash-out. Verify with the
   accountant or lawyer.
7. **Terms.** Program terms must state earning rates, expiry, the right to change rates for future
   earning, what happens on account closure, and that points have no cash value. Changes need notice
   (suggest 30 days).
8. **Tax.** VAT treatment of points used as a discount, and whether referral rewards have wage-tax
   consequences above certain amounts: ask the accountant.

## 8. Data model (sketch)

```sql
CREATE TABLE loyalty_accounts (
  user_id       BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  joined_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  terms_version TEXT NOT NULL
);

CREATE TABLE loyalty_ledger (
  id             BIGSERIAL PRIMARY KEY,
  user_id        BIGINT NOT NULL REFERENCES loyalty_accounts(user_id) ON DELETE CASCADE,
  kind           TEXT NOT NULL,      -- earn_appointment, earn_review, earn_referral, earn_clinic_bonus,
                                     -- redeem_webshop, redeem_treatment, expire, clawback, manual
  points         INTEGER NOT NULL,   -- positive or negative
  status         TEXT NOT NULL,      -- pending, available, void
  available_at   TIMESTAMPTZ,
  expires_at     TIMESTAMPTZ,
  appointment_id BIGINT,
  clinic_id      BIGINT,
  funded_by      TEXT NOT NULL,      -- cosmediate, clinic
  reason         TEXT,
  created_by     TEXT NOT NULL,      -- system or staff user
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (kind, appointment_id)      -- one earning row per kind per appointment
);

CREATE TABLE loyalty_vouchers (
  code           TEXT PRIMARY KEY,
  user_id        BIGINT NOT NULL,
  clinic_id      BIGINT,
  amount_cents   INTEGER NOT NULL,
  ledger_id      BIGINT NOT NULL REFERENCES loyalty_ledger(id),
  valid_until    TIMESTAMPTZ NOT NULL,
  redeemed_at    TIMESTAMPTZ
);
```

Balance = sum of `points` where status is `available` and not expired. Never store the balance as a
field that can drift; compute it or keep a cached value rebuilt from the ledger.

## 9. Acceptance criteria (first version)

- [ ] A completed appointment creates exactly one pending earning row; it becomes available after 14 days.
- [ ] Cancelling within the pending period voids the row.
- [ ] A review earns points once per appointment, whatever the score.
- [ ] Redemption is refused for treatment categories flagged as medical cosmetic or as involving a
      prescription medicine.
- [ ] A voucher can be redeemed once, only by the clinic it was issued for, before it expires.
- [ ] Expiry job voids points after 24 months and sends the 60-day warning once.
- [ ] Account deletion removes the ledger.
- [ ] Admin report: points issued, redeemed, expired, outstanding liability, per month and per clinic.
- [ ] The cap of 4 earning appointments per customer per year is enforced.

The rules above (not the vouchers or the database) are implemented as tested pure functions in
`loyalty-rules/loyalty_rules.py`.

## 10. Dependencies, effort, order

Depends on: own booking module with a reliable "completed" state (`01c-own-booking-module-v1-spec.md`),
verified reviews, clinic invoicing, and for webshop redemption a webshop (not specified anywhere yet).

Effort for a first version without tiers and without the webshop: ledger and rules 4 to 5 days,
account pages 3 days, clinic voucher redemption 3 days, admin report and fraud flags 3 days, terms
and legal review 2 to 4 weeks elapsed time. About 3 weeks of development.

## 11. Decisions for the team

1. Funding of repeat-booking points: option A, B or C in section 4 (recommended: B with a cap).
2. Whether appointments for medical cosmetic treatments may earn points at all (lawyer; see
   section 7, points 1 and 3). This can remove the core of the program, so ask before building.
3. Whether a webshop is really planned; without it, redemption is limited to non-medical
   treatments and charity, which makes the program less attractive.
4. Point values: 500 / 200 / 500 as proposed, or lower to start (it is easier to raise than to cut).
5. Whether to launch loyalty at all before the booking module has volume (recommended: no).

## 12. Unknowns

- Current text of the CCBA advertising code, whether it applies to a platform, and whether earning
  points on a treatment counts as a promotional action tied to a treatment.
- How the IGJ treats platform-level incentives on appointments that include prescription medicines.
- Real repeat-booking rate through the platform (drives the whole cost side).
- Breakage rate; 20% is an assumption.
