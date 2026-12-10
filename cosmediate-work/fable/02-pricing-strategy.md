# Pricing strategy

Asana: 1205173279346186 "Research pricing strategy"
Related: 1205154256420907 (analytics upsell), 1205154515286766 (own booking module)
Date: 2026-12-10. All prices excl. 21% VAT.

## 1. Proposal in one table

| Plan | For | Monthly fee | Variable fee | Includes |
|---|---|---|---|---|
| **Basis** | Type 1 (established clinics), and any clinic that only wants a listing | EUR 0 | none | Verified profile, treatments + price list, link to own site/booking page, reviews, 1 location |
| **Basis + Boekingsmodule** | Type 1 clinics that switch on our request/booking module | EUR 0 | **EUR 25 per confirmed new-client appointment** (returning clients free) | Everything in Basis + booking module + monthly statement. Monthly cap EUR 250, above that it is free |
| **Per klant** (pay-per-customer) | Type 2/3 that do not want a fixed cost | EUR 0 | **EUR 35 per confirmed new-client appointment** | Booking module, basic statistics. No cap |
| **Groei** (subscription) | Type 2/3 | **EUR 99/month** (EUR 79 with annual payment) | 10 confirmed new-client appointments included, then EUR 15 each | Booking module, basic analytics, review-invite tool, 2 locations |
| **Pro** | Type 2/3 chains or ambitious clinics | **EUR 199/month** (EUR 169 annual) | unlimited | Everything in Groei + analytics Pro + 1 featured slot credit per quarter (1 month) + up to 5 locations |

Add-ons:

| Add-on | Price | Rules |
|---|---|---|
| **Featured ranking** (Uitgelicht) | **EUR 149/month** per slot = one city (or region) x one treatment category. EUR 249/month for Amsterdam, Rotterdam, Den Haag, Utrecht | Max 3 slots per results page, always labelled "Gesponsord", clinic must meet the quality bar (verified BIG practitioner, 4.0+ rating or fewer than 5 reviews, response time under 48h). Sold per month, first-come, waitlist |
| **Analytics Pro** (1205154256420907) | **EUR 49/month**, included in Pro | Demand by treatment and postcode area, profile funnel (views, clicks, requests, confirmations), price position vs. local median, response-time benchmark, CSV export |
| **Extra location** | EUR 19/month | Above plan limit |

Launch offer ("Founding clinic", first 50 clinics): 6 months of Groei free, then 30% off for as long as they stay subscribed. Type 1 clinics: booking module fee waived for the first 3 months.

## 2. Why these numbers

### What a new customer is worth to a clinic

| Input | Value | Source |
|---|---|---|
| Botox, 1 zone | roughly EUR 120-250 | Dutch clinic price lists (Van Lennep EUR 225, Dokter Frodo EUR 220, ABC Clinic EUR 149, Jeroen Bosch Ziekenhuis EUR 250) |
| Filler, 1 ml | roughly EUR 350-500 | Van Lennep EUR 495, JBZ EUR 350 |
| Typical first visit | about EUR 250 (assumption: 1-2 zones or a partial filler) | derived |
| Repeat behaviour | botox is repeated about every 3-4 months, so EUR 600-900/year for a retained client (assumption) | derived |
| Market size | botox treatments NL: 250k (2019) to 550k (2022); fillers 162k to 294k (Erasmus MC, via NOS). About 285 private clinics providing cosmetic care in 2024 (IGJ, via RSM); about 1,179 injectables locations early 2025, many belonging to chains | NOS / RSM |

So a retained new client is worth EUR 600+ in year one. A EUR 25-35 fee is 10-14% of the first visit and about 4-6% of first-year revenue.

### What clinics pay elsewhere

| Benchmark | Model | Price | Reading |
|---|---|---|---|
| Treatwell (NL) | Commission | **35% of the first booking** of a new client (+ subscription about EUR 35+/month, + about 2% on prepaid) | On a EUR 250 first visit that is EUR 87.50. Our EUR 25-35 is 60-70% cheaper and is our strongest sales line |
| Fresha | Subscription + one-time new-client fee | Fee on the full value of the first appointment of a marketplace client; third-party figures say 20% (UK minimum GBP 4). NL rate not found | On EUR 250 that is EUR 50. Still above our EUR 25-35 |
| Treatwell Boost (UK reference) | Optional visibility | 30% on boosted new-client bookings, min GBP 5 | Paid visibility is accepted in this market |
| WhatClinic | Free listing + pay per lead | "from EUR 10 per lead", varies by clinic type and location | Leads, not confirmed appointments. Ours are confirmed, so 2.5-3.5x the price is defensible |
| Google Ads (UK aesthetics) | CPC/CPL | about GBP 20-80 per lead; cost per booked injectable patient several times higher (US vendor figures USD 90-300) | Our price per confirmed appointment sits below the clinic's own paid-search cost per booked patient |
| Jameda (DE doctor portal) | Subscription | Gold Pro EUR 119/month, Platin EUR 199/month, free basic profile | Our Groei/Pro are priced just under |
| Doctoralia (ES) | Subscription | EUR 69-129/month | Same band |
| Doctolib | Subscription | about EUR 135-149 per practitioner/month | Same band, but includes full agenda software |
| Booksy / Salonized / Fresha | Software subscription | about EUR 21-59/month (Salonized), EUR 35-44 + per-staff (Booksy) | We are not agenda software; we must sell customers, not software |
| Injectablesbooking.nl (NL) | Listing, booking link, sponsored placement | Prices to clinics not public | The direct competitor already sells sponsored placement; find out its rates from clinics before fixing ours |
| RealSelf (US) | Advertising | third-party estimates USD 1,500-5,000/month | Ceiling for featured placement in a mature market; NL is far smaller |
| Werkspot (NL, other sector) | Pay per lead | lead price varies by job; anecdotes EUR 17-28 | Dutch SMEs know the pay-per-lead model, and also its main complaint: paying for leads that go nowhere. Hence we bill only confirmed appointments |

All benchmark prices are indicative: most come from third-party articles and directories, not vendor price pages.

### Design choices

- **Bill confirmed new-client appointments, not clicks or raw leads.** It is the thing clinics trust, and it matches the type 2/3 "pay-per-customer" idea in the plan. "Confirmed" = the clinic accepted the request in our module (or 48h passed after an accepted time without cancellation).
- **Definition of "new client":** a person the clinic has not treated in the previous 12 months, as declared by the clinic when confirming. Treatwell's UK partner terms use the same idea (not in the client base, or no completed booking in the last 365 days), so clinics know it.
- **Flat fee, not a percentage of treatment revenue.** We never see the invoice amount, percentages invite disputes, and a flat fee looks less like fee-splitting on medical care (see section 5).
- **Type 1 stays free** for listing. They give us supply, reviews and credibility. They pay only when they use our module, and at a lower rate with a cap, so there is no reason to stay away.
- **Subscription beats pay-per-customer above about 3 new clients/month** (EUR 99 vs. 3 x EUR 35 = EUR 105). That is the intended upgrade path.
- **No-show / dispute rule:** the clinic can flag a no-show or an existing client within 14 days; we credit it without discussion up to 20% of the monthly volume, review above that.

## 3. Revenue model

Revenue streams: (1) subscriptions, (2) per confirmed appointment, (3) featured ranking, (4) analytics add-on. Later options: (5) verified-review widget for clinic sites, (6) sponsored content from manufacturers of non-prescription products only, (7) prepayment/deposit handling with a payment fee.

Month-12 scenario (conservative; all volumes are assumptions to be replaced with real funnel data):

| Stream | Volume | Price | MRR |
|---|---|---|---|
| Groei | 12 clinics | EUR 99 | EUR 1,188 |
| Pro | 4 clinics | EUR 199 | EUR 796 |
| Per klant | 10 clinics x 6 confirmed/month | EUR 35 | EUR 2,100 |
| Type 1 booking module | 8 clinics x 5 confirmed/month | EUR 25 | EUR 1,000 |
| Featured ranking | 6 slots | EUR 149 | EUR 894 |
| Analytics Pro add-on | 5 clinics | EUR 49 | EUR 245 |
| **Total** | about 80 listed, 34 paying | | **about EUR 6,200 MRR** |

The scenario is reproducible and adjustable in `02-pricing-model/revenue_model.py` (low / base / high: about EUR 2,300 / 6,200 / 14,000 MRR).

Sensitivity: the model is driven by confirmed appointments per clinic per month. At 2 instead of 5-6, the two variable lines drop from EUR 3,100 to about EUR 1,100 and the pitch for Groei weakens. So the first KPI to prove with founding clinics is: **3+ confirmed new clients per clinic per month**.

Chains: the market is consolidating (for example Cosmetique Totale with 42 to 68 branches, depending on the source). List prices above are per clinic organisation with a per-location add-on; expect chains to ask for a group deal. Proposal: Pro per brand plus EUR 19 per extra location, per-appointment fees unchanged, featured slots sold per city as for everyone else. Do not give chains ranking advantages.

The base case of 80 listed clinics equals roughly 28% of the 285 clinic organisations; treat that as ambitious for month 12.

Consumer side stays free. Do not charge visitors.

## 4. Rollout

1. Months 0-3: everything free for founding clinics; instrument the funnel (profile view, click-out, request, confirmation).
2. Month 3: publish the price page; start billing Per klant and type 1 module fees.
3. Month 4-6: sell Featured in the 4 big cities once a results page has 8+ clinics (featured has no value on an empty page).
4. Month 6: launch Analytics Pro when there are 3 months of data to show.
5. Review prices at month 9 with real conversion data. Raise prices only for new clinics.

Billing: Mollie or Stripe with SEPA direct debit, monthly in arrears, invoice with VAT. Annual plans paid upfront.

## 5. Legal and trust constraints that affect pricing

Not legal advice; have a Dutch healthcare/advertising lawyer confirm before the price page goes live.

- **Paid ranking must be disclosed.** EU consumer rules (Omnibus directive, in force in NL since 2022) and the Platform-to-Business Regulation 2019/1150 require that paid placements are clearly marked and that the main ranking parameters are explained to consumers and to business users. Keep a public "Hoe wij rangschikken" page. Never let payment alter the organic order or review scores.
- **No advertising of prescription medicines to the public.** Botulinum toxin is prescription-only; article 85 Geneesmiddelenwet bans public advertising for prescription medicines, and the IGJ states this applies to clinics too. A clinic may advertise the treatment, not the medicine. Consequence for us: featured slots, category names and ad copy must use treatment terms ("rimpelbehandeling met injectables"), not brand names, and we should not sell placements to pharma for prescription products. Decide with a lawyer whether "botox" as a generic category label on our site is acceptable; many Dutch clinic sites use it, but it is a known enforcement topic.
- **No pressure tactics.** The Dutch advertising code for cosmetic treatments restricts time-pressure promotions (e.g. monthly deals). Do not build "deal of the week" or discount-countdown products, even though they would sell.
- **Minors.** No targeting of under-18s; keep featured placements off any content likely to attract minors.
- **Paying per referred patient.** Flat platform fees for a booking service are common (Treatwell, WhatClinic), but payments tied to patient referral can raise professional-conduct questions for doctors (KNMG rules on independence). Keep the fee flat, tied to use of the booking tool, transparent to the consumer, and never dependent on what treatment is sold.
- **AVG/GDPR.** Appointment requests reveal interest in a cosmetic-medical treatment; treat as health-related data. Analytics for clinics must be aggregated (minimum group size of 10) and contain no personal data.

## 6. Decisions needed from the team

1. Confirm definition of clinic types 1/2/3 and who decides the type (proposal: type 1 = existing practice software with online booking and 50+ reviews elsewhere; type 2 = established but no online booking; type 3 = new/solo).
2. Per-appointment fee: EUR 25 / EUR 35 as proposed, or a single EUR 29?
3. Is featured ranking allowed for clinics with no reviews yet?
4. Billing provider (Mollie vs. Stripe).
5. Legal review of the points in section 5.

## Sources

- Treatwell commission: https://pabau.com/nl/blog/salonized-vs-treatwell/ ; new-client definition (UK terms, third-party summary): https://whito.co.uk/beauty-salons/tools/treatwell-cost-salons-uk/ ; Treatwell Boost (UK): https://biz.booksy.com/en-gb/comparison/treatwell-compariso
- Fresha new-client fee: https://www.fresha.com/help-center/knowledge-base/billing-and-fees/101357-about-the-marketplace-new-client-fee ; https://whito.co.uk/beauty-salons/tools/fresha-cost-salons-uk/
- WhatClinic price per lead: https://www.whatclinic.com/about/faqs/
- Jameda: https://pabau.com/de/blog/jameda-kosten/ ; Doctoralia: https://www.capterra.com/p/253301/Doctoralia-Pro/pricing/ ; Doctolib: https://www.capterra.com/p/184480/Doctolib/pricing/
- Salonized: https://pabau.com/nl/blog/salonized-prijzen/ ; Booksy: https://biz.booksy.com/en-ie/pricing
- RealSelf: https://www.realself.com/dr/advertise ; third-party estimates: https://www.jasminedirectory.com/blog/americas-top-plastic-surgery-business-directory/
- Werkspot: https://www.werkspot.nl/blog/faq
- Google Ads benchmarks: https://aestheticmed.co.uk/how-much-will-google-ads-cost-my-clinic- ; https://www.graphed.com/blog/google-ads-for-aesthetic-clinics
- NL treatment prices: https://www.vanlennepkliniek.nl/en/pricing ; https://dokterfrodo.nl/en/botox/prices ; https://www.jeroenboschziekenhuis.nl/afdelingen/dermatologie/prijslijst-cosmetische-dermatologie/pdf
- Market size: https://nos.nl/l/2541321 ; https://www.rsm.global/netherlands/nl/injectable-klinieken-fusie-overname-investering ; https://www.nhnieuws.nl/nieuws/340018/bijprikken-is-populair-explosieve-toename-aantal-botoxklinieken
- Competitor with sponsored placement in NL: https://injectablesbooking.enflow.nl/best-cosmetic-clinic-in-the-hague
- Prescription-medicine advertising ban: https://ondernemersplein.overheid.nl/wetten-en-regels/reclame-maken-voor-geneesmiddelen/ ; https://radar.avrotros.nl/artikel/reactie-inspectie-gezondheidszorg-en-jeugd-63190
