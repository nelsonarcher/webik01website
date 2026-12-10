# Symptoms checker PH2: content and data model spec

Asana: 1205154512632992 "Symptoms checker PH2"
Status: spec only. The Figma file linked in the ticket was not opened (no access from the research
environment), so screen details must be reconciled with the design.

## 1. The main decision: build a "concern explorer", not a symptom checker

The ticket describes clicking a body part, seeing symptoms, then "possible causes or conditions" and
"recommended actions or remedies". As written, that is software that gives information used for
diagnosis or treatment decisions. Under the EU Medical Device Regulation such software can qualify
as a medical device (Rule 11: class IIa or higher; one academic analysis puts symptom checkers at
IIb). That means CE marking, a quality system, clinical evaluation and a notified body: out of reach
for a small team, and not needed for the business goal.

The business goal is: help a visitor get from "something about my forehead bothers me" to a list of
treatment categories and clinics. That can be done without diagnosing anything.

| | Symptom checker (ticket text) | Concern explorer (proposed) |
|---|---|---|
| Question to the user | "What symptoms do you have?" | "What would you like to change?" |
| Input | Body area + symptoms | Body area + cosmetic concern (appearance wish) |
| Output | Possible conditions, causes, remedies | Treatment categories commonly offered for that wish, what to ask a clinic, clinics offering them |
| Individual assessment | Yes | No. Same content for everyone who picks the concern; no scoring, no questions about the person's health |
| Regulatory position | Likely medical device software | General information + directory navigation. Still have a regulatory lawyer confirm in writing |
| Name in the UI | Symptoomchecker | "Behandelwijzer" or "Wat wil je verbeteren?" |

Rules that keep it on the right side of the line:
1. No word "symptoom", "diagnose", "oorzaak" (as a medical cause for this person) or "advies" in the UI.
2. No free-text input, no photo upload, no questionnaire about age, medication or medical history.
3. No ranking of treatments as "best for you". Fixed editorial order, the same for everyone.
4. No conditions that need a doctor's diagnosis (moles, lumps, rashes, pain, hair loss with a medical
   cause, anything changing or bleeding). Those appear only as a referral: "Laat dit beoordelen door uw huisarts."
5. Every page states: general information, not medical advice; a doctor at the clinic decides in a consultation.
6. Do not name prescription medicines (public advertising of prescription medicines is banned in NL).
   Use category names such as "rimpelbehandeling met injectables".

If the team does want a true symptom checker later, license a CE-marked third-party product instead of building one.

## 2. User flow

1. Body map (front/back toggle; face enlarged because most demand is there). Accessible alternative:
   a plain list of areas. Body illustration neutral, adult, with skin-tone and gender options or a neutral figure.
2. Click an area: list of 3-8 concerns for that area, in plain words ("Rimpels tussen de wenkbrauwen").
3. Click a concern: concern page with
   - short neutral description (40-80 words),
   - treatment categories commonly offered (cards: what it is, who may perform it, typical duration
     of a session, typical price range from listed clinic prices with "vanaf" and the date, recovery
     in general terms, link to the full treatment page),
   - "Vragen om aan de kliniek te stellen" (5 fixed questions),
   - "Wanneer eerst naar de huisarts" box where relevant,
   - CTA: "Bekijk klinieken voor <treatment category> bij jou in de buurt" (goes to normal search; sponsored labels unchanged),
   - disclaimer and "medisch gecontroleerd door <name>, <BIG number>, <date>".
4. No account needed. Nothing stored about the selection beyond anonymous analytics counts.

## 3. Data model

```sql
CREATE TABLE body_area (
  id            SERIAL PRIMARY KEY,
  slug          TEXT UNIQUE NOT NULL,          -- 'voorhoofd'
  name_nl       TEXT NOT NULL, name_en TEXT,
  parent_id     INT REFERENCES body_area(id),  -- 'gezicht' > 'voorhoofd'
  svg_region_id TEXT NOT NULL,                 -- id of the clickable path in the body SVG
  view          TEXT NOT NULL CHECK (view IN ('front','back','face')),
  sort_order    INT NOT NULL DEFAULT 0
);

CREATE TABLE concern (
  id              SERIAL PRIMARY KEY,
  slug            TEXT UNIQUE NOT NULL,        -- 'fronsrimpels'
  title_nl        TEXT NOT NULL, title_en TEXT,
  description_nl  TEXT NOT NULL, description_en TEXT,   -- neutral, no diagnosis language
  kind            TEXT NOT NULL CHECK (kind IN ('cosmetic','refer_to_gp')),
  gp_referral_nl  TEXT,                        -- shown when kind='refer_to_gp' or as extra box
  status          TEXT NOT NULL CHECK (status IN ('draft','in_review','published','retired')),
  version         INT NOT NULL DEFAULT 1,
  reviewed_by     INT REFERENCES medical_reviewer(id),
  reviewed_at     DATE,
  review_due_at   DATE,                        -- reviewed_at + 12 months
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE concern_body_area (
  concern_id INT REFERENCES concern(id), body_area_id INT REFERENCES body_area(id),
  sort_order INT NOT NULL DEFAULT 0, PRIMARY KEY (concern_id, body_area_id)
);

-- treatment_category already exists in the platform (clinics list treatments against it)
CREATE TABLE concern_treatment (
  concern_id            INT REFERENCES concern(id),
  treatment_category_id INT REFERENCES treatment_category(id),
  editorial_order       INT NOT NULL,          -- fixed order, not personalised, not paid
  note_nl               TEXT,                  -- one neutral sentence
  PRIMARY KEY (concern_id, treatment_category_id)
);

CREATE TABLE concern_question (                -- "questions to ask the clinic"
  id SERIAL PRIMARY KEY, concern_id INT REFERENCES concern(id),
  question_nl TEXT NOT NULL, question_en TEXT, sort_order INT NOT NULL DEFAULT 0
);

CREATE TABLE medical_reviewer (
  id SERIAL PRIMARY KEY, name TEXT NOT NULL, big_number TEXT NOT NULL,
  profession TEXT NOT NULL, active BOOLEAN NOT NULL DEFAULT true
);

CREATE TABLE concern_revision (                -- audit trail: who changed what, who approved
  id SERIAL PRIMARY KEY, concern_id INT REFERENCES concern(id), version INT NOT NULL,
  snapshot JSONB NOT NULL, changed_by INT NOT NULL, approved_by INT REFERENCES medical_reviewer(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Constraints to enforce in code: a concern can be `published` only with `reviewed_by` and
`reviewed_at` set; any text edit sets status back to `in_review`; concerns past `review_due_at` show
a warning in the CMS and are unpublished after 60 days' grace; `concern_treatment.editorial_order`
is never influenced by clinic payments.

API (read-only, cached):
- `GET /api/body-areas?view=face` -> areas with `svg_region_id`
- `GET /api/body-areas/{slug}/concerns` -> published concerns
- `GET /api/concerns/{slug}` -> concern, treatments, questions, reviewer, reviewed_at
- Clinic search is the existing endpoint filtered by `treatment_category`.

## 4. Starter content (draft for medical review, not for publication)

| Area | Concern (title_nl) | kind | Treatment categories to link |
|---|---|---|---|
| Voorhoofd | Lijnen op het voorhoofd | cosmetic | Rimpelbehandeling met injectables; huidverbetering (peeling, laser) |
| Tussen de wenkbrauwen | Fronsrimpels | cosmetic | Rimpelbehandeling met injectables |
| Ogen | Kraaienpootjes | cosmetic | Rimpelbehandeling met injectables; huidverbetering |
| Ogen | Hangende oogleden | cosmetic + GP box (if vision is affected, an assessment may be insured care) | Ooglidcorrectie (plastische chirurgie) |
| Ogen | Wallen of donkere kringen | cosmetic | Fillers (traangoot); ooglidcorrectie |
| Wangen | Volumeverlies | cosmetic | Fillers; biostimulatoren |
| Lippen | Dunnere lippen | cosmetic | Lipfillers |
| Kaaklijn / kin | Minder strakke kaaklijn | cosmetic | Fillers; huidverstrakking; facelift |
| Huid gezicht | Littekens na acne | cosmetic | Laser; microneedling; peeling |
| Huid gezicht | Pigmentvlekken | cosmetic + GP box (a changing spot must be seen by a doctor first) | Laser; peeling |
| Huid | Moedervlek die verandert, jeukt of bloedt | refer_to_gp | none |
| Lichaam | Ongewenste haargroei | cosmetic | Laserontharing |
| Lichaam | Overmatig zweten | cosmetic + GP box | Behandeling met injectables (no product names) |
| Buik | Plaatselijk vet | cosmetic | Liposuctie; niet-chirurgische vetreductie |
| Hoofdhuid | Dunner wordend haar | cosmetic + GP box (sudden or patchy loss: GP first) | Haartransplantatie; PRP |

Aim for 30-40 concerns at launch. Each needs: description, 2-4 treatment links, 5 questions, reviewer sign-off.

## 5. Content workflow

1. Content editor drafts in the CMS from a template; sources recorded (professional guidelines, patient
   information from Dutch professional associations).
2. Medical reviewer (BIG-registered doctor with cosmetic experience, under contract, named publicly) approves in the CMS.
3. Publish; revision stored. Annual re-review; immediate review when the IGJ or a professional body changes guidance.
4. Complaints or corrections from doctors/clinics go through support with tag `content-medisch`, answered within 5 working days.

## 6. Safety, legal and privacy caveats

- Medical-device qualification: get written confirmation from a regulatory lawyer that the concern
  explorer as specified is not medical device software. Re-check if features change (for example
  adding questions about the user).
- Advertising rules: no prescription-medicine names, no time-pressure offers, nothing aimed at minors;
  18+ notice on the entry screen.
- Body selections are health-related data when tied to a person. Do not tie them: no storage per
  user, no use for ad targeting or retargeting pixels, analytics aggregated and cookieless on these pages.
- Accessibility: body map must work by keyboard and screen reader (list alternative), WCAG 2.1 AA.
- Liability text on each page and in the terms.
- Do not let the chatbot answer from this content beyond quoting the published concern pages.

## 7. Acceptance criteria

- [ ] Every published concern has reviewer, review date and a visible "medisch gecontroleerd" line.
- [ ] No page contains the blocked terms list (diagnose, symptoom, prescription brand names); automated check in CI on content export.
- [ ] `refer_to_gp` concerns show no treatments and no clinic CTA.
- [ ] Treatment order identical for all users and unaffected by sponsored status.
- [ ] Body map usable by keyboard; list alternative present.
- [ ] No personal data stored for a session on these pages; verified in a network trace.
- [ ] Legal sign-off on medical-device qualification attached to the Asana task.

## 8. Effort (rough)

Data model + API 3-4 days; body-map front end 5-8 days (SVG regions from Figma); CMS screens 3-4
days; content 30-40 concerns about 2-3 weeks elapsed including medical review; legal check 1-2 weeks elapsed.

## Sources

- MDR software qualification and Rule 11 (MDCG 2019-11): https://health.ec.europa.eu/document/download/b45335c5-1679-4c71-a91c-fc7a4d37f12b_en ; https://blog.johner-institute.com/regulatory-affairs/mdr-rule-11/
- Symptom checkers under MDR (academic analysis): https://trepo.tuni.fi/bitstream/10024/143766/1/SHTI_295_SHTI220652_1.pdf
- Prescription-medicine advertising ban: https://ondernemersplein.overheid.nl/wetten-en-regels/reclame-maken-voor-geneesmiddelen/
