# Compare Clinics PH2: spec

Asana: 1205154509100538 "Compare Clinics PH2"
Status: spec only. The Figma file linked in the ticket was not opened (no access from the research
environment); reconcile layout details with the design.

## 1. Scope

Side-by-side comparison of **2 clinics** (ticket) with room for a 3rd on desktop. Entry points:
"Vergelijk" checkbox on search-result cards and on clinic profiles; a sticky compare tray shows the
selection; the comparison opens at a shareable URL.

Out of scope for PH2: comparing individual doctors, outcome/complication statistics (no reliable
public source), any "winner" verdict.

## 2. Principles

1. **Facts only, no verdict.** No overall score invented by us, no "best choice" badge, no colour
   coding that declares a winner. Highlight differences neutrally.
2. **Payment never changes a comparison.** Sponsored clinics get no extra rows, no better order, no
   badge other than their normal labels. Column order = order in which the user selected the clinics.
3. **Every value has a source and a date** (clinic-supplied, verified by Cosmediate, or from reviews).
   Missing values show "Niet opgegeven", never a guess, and are never treated as zero.
4. **Compare like with like.** Prices are compared per treatment definition (same treatment
   category, same unit), otherwise the row shows both values with their own unit and a note.
5. No prescription-medicine brand names in row labels.

## 3. Comparison rows

| Group | Row | Type | Source | Note |
|---|---|---|---|---|
| Basis | Naam, logo, plaats, afstand tot gebruiker | text / km | clinic / geocoding | Distance only if the user gave a location |
| Basis | Aantal vestigingen | number | clinic | |
| Basis | Type kliniek | enum (cosmetisch arts, plastische chirurgie, dermatologie, huidtherapie, tandheelkunde) | clinic, checked | |
| Vertrouwen | Behandelaars BIG-geregistreerd (gecontroleerd op datum) | yes / no / deels + date | Cosmediate verification | Link to "how we verify" |
| Vertrouwen | Wie voert injectables uit | enum list (arts, verpleegkundig specialist, physician assistant) | clinic, checked | |
| Vertrouwen | Lidmaatschappen / keurmerken | list (NVCG, NVPC, NVDV, ZKN-keurmerk, ...) | clinic, checked against the register | Show only verified ones |
| Vertrouwen | Klachtenregeling en geschilleninstantie | yes/no + name | clinic | |
| Vertrouwen | Jaren actief | number | KvK registration date | |
| Reviews | Gemiddelde beoordeling | 1-5, one decimal | Cosmediate verified reviews | Hide below 5 reviews: "Nog te weinig reviews" |
| Reviews | Aantal reviews | number | Cosmediate | |
| Reviews | Deelscores (resultaat, informatie vooraf, nazorg, prijs-kwaliteit) | 1-5 | Cosmediate | Bars, same scale |
| Reviews | Reageert op reviews | % | Cosmediate | |
| Aanbod | Behandelingen (gekozen categorie eerst) | checklist per category | clinic | Rows only for categories at least one clinic offers |
| Prijs | Prijs voor gekozen behandeling | "vanaf EUR x" + unit + date | clinic price list | Only when units match; otherwise both shown with note |
| Prijs | Consult: prijs en of het verrekend wordt | EUR / gratis / verrekend | clinic | |
| Prijs | Betaalmogelijkheden | list | clinic | No instalment-credit promotion |
| Praktisch | Openingstijden (avond / zaterdag) | yes/no + hours | clinic | |
| Praktisch | Eerstvolgende beschikbaarheid | date or "op aanvraag" | booking module / integration | Only when real data exists |
| Praktisch | Reactietijd op aanvragen | median hours, last 90 days | Cosmediate booking module | Hide below 10 requests |
| Praktisch | Online afspraak aanvragen | yes/no | platform | |
| Praktisch | Talen, toegankelijkheid, parkeren | list / yes-no | clinic | |
| Nazorg | Controleafspraak inbegrepen | yes/no/onbekend | clinic | |
| Nazorg | Bereikbaarheid bij klachten na behandeling | text (e.g. 24/7 nummer) | clinic | |

Filters and sorting from the ticket apply to **rows**, not to a ranking: "Toon alleen verschillen"
toggle; collapse/expand groups; choose the treatment category that drives the price and offer rows.

Visuals: horizontal bars for review sub-scores on a shared 1-5 scale; "vanaf" prices as plain numbers
(no bar chart with one value per clinic, it adds nothing); icons for yes/no with text alternatives.
Never rely on colour alone.

Call to action per column: "Afspraak aanvragen" (booking module) or "Naar website kliniek" (deep
link with click tracking), plus "Bekijk profiel". Same button style for every clinic.

## 4. Data model additions

```sql
-- facts that are compared; one row per clinic per attribute, with provenance
CREATE TABLE clinic_fact (
  clinic_id    INT NOT NULL REFERENCES clinic(id),
  attribute    TEXT NOT NULL,              -- 'big_verified', 'memberships', 'consult_price', ...
  value        JSONB NOT NULL,             -- typed by attribute definition
  source       TEXT NOT NULL CHECK (source IN ('clinic','cosmediate_verified','computed')),
  verified_at  DATE,
  updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (clinic_id, attribute)
);

CREATE TABLE compare_attribute (            -- drives the table; lets us add rows without code changes
  attribute   TEXT PRIMARY KEY,
  group_key   TEXT NOT NULL,               -- 'vertrouwen', 'reviews', 'prijs', ...
  label_nl    TEXT NOT NULL, label_en TEXT,
  value_type  TEXT NOT NULL CHECK (value_type IN ('bool','number','money','enum','list','text','rating','date')),
  min_sample  INT,                          -- hide below this sample size (reviews, response time)
  help_nl     TEXT,
  sort_order  INT NOT NULL
);

CREATE TABLE clinic_price (
  id SERIAL PRIMARY KEY,
  clinic_id INT NOT NULL REFERENCES clinic(id),
  treatment_category_id INT NOT NULL REFERENCES treatment_category(id),
  unit TEXT NOT NULL,                       -- 'per zone', 'per ml', 'per behandeling', 'per sessie'
  price_from_cents INT NOT NULL, price_to_cents INT,
  valid_from DATE NOT NULL, source_url TEXT
);
```

Computed facts (rating, review count, response time) are refreshed nightly into `clinic_fact` with
`source='computed'`.

## 5. API and URL

- `GET /api/compare?clinics=12,48&treatment=rimpelbehandeling-injectables`
  returns `{ clinics: [...], groups: [{ key, label, rows: [{ attribute, label, type, values: [{clinic_id, value, source, verified_at, hidden_reason}], differs: true }] }] }`
- Page URL: `/vergelijk/kliniek-a-vs-kliniek-b?behandeling=...` Canonical: alphabetical order of slugs
  so A-vs-B and B-vs-A are one page. `noindex` for comparison pages at launch (thin, combinatorial
  content); revisit for popular pairs later.
- Selection kept in local storage (compare tray), max 3; no account required.
- Events (aggregated, no personal data): compare_opened, row_group_expanded, cta_clicked {clinic_id, position}.
  These feed the clinic Analytics Pro add-on ("how often were you compared, and with whom" only as
  anonymous counts with a minimum group size of 10).

## 6. Fairness, legal and privacy

- Platform-to-Business Regulation and consumer law: publish how comparison rows and search ranking
  work, and that payment does not affect comparison content. Add the comparison to the "Hoe wij
  rangschikken" page.
- Clinics can see and correct their own facts in the dashboard; corrections to verified facts go
  through re-verification. Log every change.
- Comparative statements must be accurate and verifiable. Because we show facts with sources and
  dates, keep the audit trail in `clinic_fact`.
- Reviews: only verified reviews count; show the count; no cherry-picked quotes in the comparison.
- No personal data in comparison URLs or analytics.
- Practitioner names appear only as provided by the clinic for publication; the BIG row shows the
  result of the check, not BIG numbers.

## 7. Edge cases

- One clinic lacks a value: "Niet opgegeven" and the row is not counted as a difference.
- Different price units: show both with unit, flag "niet direct vergelijkbaar".
- A clinic is unpublished after the URL was shared: show the remaining clinic with a notice and a
  link to search.
- Same clinic selected twice: prevented in the tray.
- Mobile: columns swipeable with the row label sticky; 2 clinics max on small screens.

## 8. Acceptance criteria

- [ ] Selecting 2 clinics from search or profile opens the comparison in under 2 seconds (cached API).
- [ ] Every value shows source and date on hover/tap.
- [ ] "Toon alleen verschillen" hides identical and both-missing rows.
- [ ] Sponsored status changes nothing on the page (automated test with a sponsored and a non-sponsored clinic).
- [ ] Ratings hidden below 5 reviews; response time hidden below 10 requests.
- [ ] Keyboard and screen-reader usable table (proper `<th scope>`), WCAG 2.1 AA.
- [ ] CTA clicks are attributed to the clinic for billing/analytics.

## 9. Dependencies and effort

Depends on: clinic profiles with structured treatments and prices, verification process (BIG,
memberships), verified reviews, booking module for response-time data. Effort once those exist:
API + data model 4-5 days, front end 6-8 days, clinic dashboard fact editing 3-4 days, QA 2 days.
