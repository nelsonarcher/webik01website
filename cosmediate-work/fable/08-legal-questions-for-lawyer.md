# Questions for one session with a Dutch healthcare and advertising lawyer

Collected from all documents in this folder on 2026-12-10, so the team can settle them in one
meeting. Each question says what it blocks and where the background is. The "working assumption"
is what the documents currently do; none of it has been confirmed by a lawyer.

## A. Advertising and promotion

| # | Question | Working assumption | Blocks | Background |
|---|---|---|---|---|
| 1 | May a platform use product names of prescription medicines ("botox") in category names, search filters, page titles and paid placements? (Geneesmiddelenwet art. 85) | No in paid placements and marketing e-mail; treatment terms instead | Site taxonomy, SEO, featured slots | `02-pricing-strategy.md` section 5 |
| 2 | Is a paid "Gesponsord" slot for a clinic whose main offer is a prescription-medicine treatment itself public advertising for that medicine? | Allowed if the placement names the clinic and treatment type, not the product | Featured ranking product | `02-pricing-strategy.md` |
| 3 | Does the advertising code for medical cosmetic treatments by doctors (CCBA) apply to a platform, or only to the clinics? | Treat it as applying | Loyalty, campaigns, reminders | `06-ph2-specs/loyalty-program-spec.md` section 7 |
| 4 | May customers earn loyalty points on appointments for medical cosmetic treatments, when points are flat and cannot be spent on such treatments? | Unknown; this decides whether loyalty is built | Loyalty program | same |
| 5 | Are platform e-mails that remind a customer that a repeat injectable treatment is due allowed? | Not for prescription-medicine treatments until confirmed | Repeat-treatment reminders in the prototype | `07-prototype-review.md` row 7 |
| 6 | Wording and placement of the paid-ranking disclosure and the ranking-factor explanation (Omnibus rules, P2B Regulation) | Label "Gesponsord", max 3, public page | Featured ranking product | `02-pricing-model/hoe-wij-rangschikken-draft-nl.md` |
| 7 | Rules for cold outreach to clinics by e-mail and phone (Telecommunicatiewet, KVK non-mailing indicator) | E-mail only to general business addresses with opt-out; respect the indicator | Sales outreach, scraper use | `02-pricing-model/founding-clinic-outreach-nl.md`, `03-clinic-scraper/README.md` |

## B. Fees and professional rules

| # | Question | Working assumption | Blocks | Background |
|---|---|---|---|---|
| 8 | Is a fee per confirmed new client compatible with doctors' professional rules on paying for referrals (KNMG)? Does a percentage of treatment value change the answer? | Flat fee for a booking service is acceptable; percentage is riskier | Price list, kickback subtask 1205154323826016 | `02-pricing-strategy.md`, `06-ph2-specs/api-integration-design.md` section 6 |
| 9 | Clinic terms: dispute window, "rebooked directly within 30 days stays attributed", price changes | As drafted | Clinic contract | `01c-own-booking-module-v1-spec.md` |

## C. Medical-device and AI rules

| # | Question | Working assumption | Blocks | Background |
|---|---|---|---|---|
| 10 | Is the "concern explorer" (maps a cosmetic concern to treatment categories, no diagnosis) outside the EU MDR definition of a medical device? Written confirmation wanted | Yes if it gives general information and no individual advice | Symptoms checker ticket | `06-ph2-specs/symptoms-checker-spec.md` |
| 11 | Chatbot: is the disclosure text enough for the EU AI Act transparency duty, and do the refusal rules keep it outside medical advice? | Yes | Chatbot launch | `05-setup-plans/gpt-chatbot.md` |

## D. Privacy (AVG)

| # | Question | Working assumption | Blocks | Background |
|---|---|---|---|---|
| 12 | Is an appointment request for a cosmetic treatment at a named clinic special-category (health) data? | Treat as health-related; explicit consent | Consent texts, DPIA | `05-setup-plans/avg-gdpr-register-and-dpia-starter.md` |
| 13 | Roles between Cosmediate and clinics for booking data (separate controllers, joint, or processor) and with a booking-software vendor in between | Separate controllers; agreement per clinic | Clinic contract, integration | `06-ph2-specs/api-integration-design.md` section 9 |
| 14 | Retention periods proposed in the register; is a DPIA mandatory before launch? | DPIA done before launch | Launch | DPIA starter |
| 15 | Cookie consent: may anonymous click counting run without consent? | Opt-in for anything beyond strictly necessary | Analytics, conversion tracking | `07-prototype-review.md` row 12 |
| 16 | Scraping public clinic websites and using KVK data to pre-fill unclaimed profiles: allowed, and what notice do clinics get? | Business data only, no personal data of practitioners without a source check; notice on first contact | Scraper use | `03-clinic-scraper/README.md`, `03-clinic-scraper/bot-page-draft.md` |

## E. Reviews and community

| # | Question | Working assumption | Blocks | Background |
|---|---|---|---|---|
| 17 | Review rules: label for unverified reviews, rewards for reviews, removal procedure and statement of reasons (ACM guidance, DSA) | Only appointment-verified reviews count; same reward for any score, disclosed | Review system, loyalty | `05-setup-plans/ops-clinic-verification-and-review-policy.md` |
| 18 | Forum: liability for medical claims and before/after photos posted by users; notice-and-action procedure | Rules and moderation as drafted | Flarum launch | `05-setup-plans/flarum-community-rules-nl.md` |
| 19 | What may "geverifieerd" promise about a clinic or practitioner without creating liability for Cosmediate? | Wording limited to "BIG registration checked on date" | Verification badge | ops policy, section A |

## Suggested preparation

Send the lawyer beforehand: the price-page copy, the ranking page draft, the review policy, the
chatbot guardrail texts, the concern explorer spec and the loyalty spec. Ask for written answers to
questions 1, 4, 8, 10 and 12 first; they block the most work.
