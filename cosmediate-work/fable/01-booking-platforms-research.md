# Booking platforms research (PH1)

Asana: 1205154323826004 "Research current booking platforms PH1"
Feeds: 1205154323826010 (API integration PH2) and 1205154515286766 (build our own booking module)
Date: 2026-12-10. Prices are excl. VAT unless stated.

## 1. Bottom line

1. The US platforms in the ticket (Zocdoc, Healthgrades, RealSelf, Vagaro, Mindbody) are not what Dutch cosmetic clinics run on. Skip them as integration targets; keep RealSelf only as a product reference.
2. Dutch cosmetic clinics split into three groups:
   - Medical-aesthetic practice software: **Clinicminds** (Dutch, built by aesthetic physicians) and **Pabau**. These hold the patient record, consent forms and prescriptions, so the clinic will not replace them.
   - Salon software used by skin/beauty-oriented clinics: **Salonized** (Dutch, owned by Treatwell since Oct 2024), **Treatwell Connect**, plus Fresha, Booksy, Phorest, OnlineAfspraken.nl, Planobook, MijnSalon, SalonNet.
   - No system at all: phone, e-mail, contact form, WhatsApp, or a generic Calendly/SimplyBook link.
3. **No relevant vendor offers an open, self-service booking API that we can use without the clinic and the vendor both agreeing.** Clinicminds sells a Bookings API as a paid add-on per clinic; Pabau has a documented API with per-clinic keys and webhooks (plan requirements unknown); Salonized exposes read-only endpoints behind its booking widget; Treatwell, Fresha and Phorest are partner-gated.
4. **Recommendation: do not start PH2 with deep API integrations.** Ship in this order:
   - a. **Deep-link / embed** to the clinic's existing booking page (works for every system, zero vendor dependency), with click tracking so referrals can be measured and shown to the clinic.
   - b. **Our own lightweight "appointment request" module** (1205154515286766) for clinics without a system (type 2/3). Request-and-confirm, not a full calendar.
   - c. **One real integration, chosen by the scraper's market-share numbers: Clinicminds (Bookings API add-on) or Pabau (documented API, leads and appointments)**, only after 5+ live clinics on that system ask for it. Third candidate: Salonized.
   The scraper (ticket 1205173239196824) gives the market-share numbers that should confirm or overturn the order of (c).

## 2. Comparison table

Legend for "API": Open = public docs and self-service keys. Add-on = exists, paid, per clinic. Partner = need a commercial agreement. None = nothing found.

| Platform | Type | Relevance for NL cosmetic clinics | Indicative price | API | Integration feasibility |
|---|---|---|---|---|---|
| **Clinicminds** | Practice management for aesthetic clinics (EHR, consent, photos, online booking, prescriptions) | High. Dutch product aimed exactly at injectables clinics | From about EUR 149-160/month for 1 practitioner + support staff; priced per practitioner, surcharge for extra locations | Add-on: Bookings API, Analytics API, Triggers & Actions API, each a separate monthly add-on | Medium. Real API, but the clinic must buy the add-on and authorise us. A Zapier trigger for new/rescheduled online appointments also exists, which a clinic could use to report bookings back to us without the API add-on. Best first target |
| **Pabau** | Practice management / CRM for aesthetic and private clinics | Medium. UK-origin, pushing hard into NL (Dutch-language marketing) | Entry plan around USD 59 / GBP 49 per month for a solo user; higher tiers per user/location; no public EUR price | Documented API: overview, API keys with per-key permissions, rate limits, and webhooks for appointment, client, lead and invoice objects. Developer terms and a partner/app programme exist. Which plan includes API access is not stated | Medium. Most open of the clinic systems on paper. Pushing a Cosmediate request into Pabau as a lead looks feasible; confirm booking-creation and plan requirements with Pabau |
| **Medicore, Skinadmin, Clinic-Pro, The Clinic Organizers, MDDB, Wio Clinic** | Dutch/EU practice and EPD software seen as Clinicminds alternatives (Medicore: EPD-heavy, agenda mainly internal; Skinadmin: skin therapists and cosmetic dermatology; Clinic-Pro: multi-practitioner agenda with online booking) | Medium as a group, each small. Count them with the scraper before spending time on any | Mostly not public (Wio Clinic from USD 149/clinic/month) | None found | Deep-link only |
| **Salonized** | Salon software: calendar, POS, online booking widget | High for skin clinics / beauty salons doing injectables days | About EUR 21-59/month depending on team size (third-party figures conflict; one says Pro from EUR 35) | Read-only public endpoints behind the booking widget (config, locations, staff, services, available days) per a `salonized/public-api` GitHub wiki; no documented write/booking endpoint found | Medium-low. Availability display is feasible; creating a booking means deep-linking to the widget |
| **Treatwell** (marketplace + Connect software) | Consumer marketplace + salon software | High brand awareness; mostly hair/beauty, but it has a "Medical Aesthetics" category in NL | Subscription about EUR 35+/month (not published for NL) + **35% commission on the first booking of a new client**, 0% on repeat, about 2% on prepaid | Partner only. Supplier terms mention "Treatwell APIs"; no public developer portal. Third-party tools integrate by forwarding booking e-mails | Low. Treatwell is a competitor for the booking relationship; do not expect API access |
| **Fresha** | Marketplace + free/cheap salon software | Medium, growing in NL with beauty/aesthetics | Per-team-member subscription (third-party: about EUR 9-15 per bookable member/month, varies by country) + one-time marketplace new-client fee on the full value of the first appointment (third-party figures: 20%, minimum GBP 4 in the UK; NL rate not found) | Partner only / docs behind login | Low |
| **Booksy** | Marketplace + software | Low-medium (barbers/beauty) | NL price not found; IE EUR 44/month + EUR 5 per extra staff; DE EUR 35 + EUR 7. Says it charges no new-client commission | None found | Low |
| **Phorest** | Salon/clinic software | Low-medium (some larger salons) | Not found | Partner-gated appointments/bookings API | Low |
| **OnlineAfspraken.nl** | Generic Dutch appointment scheduler | Medium among small practices | From about EUR 20/month, paid quarterly/annually | Conflicting: one directory says no API. Verify with vendor | Unknown |
| **Planobook, MijnSalon, SalonNet, SARA Salonsoft** | Dutch salon software | Low-medium, long tail | Roughly EUR 20-60/month class | None found | Deep-link only |
| **Calendly / SimplyBook.me / Setmore / Acuity** | Generic schedulers | Used by solo practitioners | EUR 0-20/user/month class | Open APIs, but OAuth per account and mostly read + scheduling links | Deep-link / embed is enough |
| **Zocdoc, Healthgrades** | US doctor marketplaces | None (not in NL) | - | - | Skip |
| **RealSelf** | US cosmetic treatment content + provider directory | Product reference only | Advertising-funded; third-party estimates USD 1,500-5,000/month per provider | - | Skip; copy ideas (Q&A, before/after, "worth it" rating) |
| **Vagaro, Mindbody, Bookwell** | US/AU salon and wellness software | Negligible in NL clinics | - | Mindbody has a public API | Skip |
| **Injectablesbooking.nl** | Dutch compare-and-book site for injectables clinics. From its public pages: clinic profiles with listed prices, reviews, "artsen geverifieerd" (BIG) label, a booking link that is activated per clinic, a "Gesponsord" label in city lists, and yearly awards that clinics cite in their marketing | **Closest direct competitor found; its feature set overlaps heavily with our plan.** Do a manual teardown (number of clinics, share with active booking, what clinics pay) | Not found | - | Competitor |
| **WhatClinic** | International clinic directory, lead-gen | Direct competitor model | Free listing; paid per lead "from EUR 10", varies by clinic type and location | - | Competitor, see pricing doc |
| **Kliniekervaringen.nl, ZorgkaartNederland** | Dutch review / directory sites. Kliniekervaringen lists about 618 clinics (all clinic types) and offers priority appointments with clinics; ZorgkaartNederland lists 69 cosmetic doctors with few reviews | Direct or adjacent competitors | Kliniekervaringen: not public; Zorgkaart: paid organisation packages, price not public | - | Competitor / data source |

Confidence notes:
- Several price points come from competitor blogs (Pabau publishes many "X prijzen" articles) and software directories. Treat them as indicative and confirm on the vendor site before quoting them to clinics.
- Vendor sites (salonized.com, clinicminds.com, whatclinic.com) could not be fetched from the research environment (network allowlist), so nothing here was read from a vendor pricing page directly; it comes from search-result summaries.

### Market context (for sizing the integration question)

- About 285 private clinics provided cosmetic care in 2024 (IGJ figure, via RSM), up from 273 in 2023. Injectables are offered at roughly 1,179 locations (early 2025), up from about 895 in 2023, mostly through chains adding locations.
- The market is consolidating: Cosmetique Totale (42 branches in NL/BE and 400+ treatment locations according to the takeover announcement; its Trustpilot profile says 68 branches in NL, BE and FR) took over Van Lennep Kliniek; investor Vendis Capital bought Soap and BM Clinics.
- Consequence: a handful of chains decide the booking system for a large share of locations. Find out what the 10 largest chains use before choosing an integration; one chain can outweigh fifty independents.

## 3. What each integration level costs us

| Level | What the visitor sees | Build effort | Works with | Billing signal |
|---|---|---|---|---|
| 0. Contact reveal | Phone / e-mail / site link | Hours | All clinics | Click (weak) |
| 1. Deep link or iframe to clinic's own booking page | "Book at clinic" button opening Salonized/Clinicminds/Treatwell page | 1-2 days incl. UTM + click log | Every system that has a public booking URL | Click-out (medium). Ask the clinic to add a "via Cosmediate" source option |
| 2. Our own request form | Visitor picks treatment + preferred times; clinic confirms by e-mail/dashboard | 2-3 weeks | All clinics, including those with no system | Confirmed request (strong) |
| 3. Read-only availability | Real open slots shown on our site, booking completes at the vendor | 2-4 weeks per vendor | Salonized (public read endpoints), Clinicminds (add-on) | Click-out with slot (medium-strong) |
| 4. Full two-way API | Book and pay on Cosmediate, lands in the clinic calendar | 1-2 months per vendor + maintenance + contract | Clinicminds add-on; Pabau API (to be confirmed); others by partnership only | Booking (strongest) |

Level 4 for every vendor is not realistic for a small team. Levels 1 + 2 cover 100% of clinics.

## 4. Recommendation for 1205154323826010 vs 1205154515286766

**Build our own, but keep it small; integrate later and selectively.**

Why:
- The clinic tiers decide this. Type 1 (established) clinics already have Clinicminds/Pabau/Salonized and will not move their calendar. For them we should send traffic to their existing flow (level 1) and later offer level 3/4 for the one or two systems that dominate. Type 2/3 clinics often have no system, and for them our own module is the product we charge for.
- APIs are gated. There is no vendor where we can write into clinic calendars today without a per-clinic key or add-on and, in practice, a conversation with the vendor. Every integration is a sales conversation plus a per-clinic add-on cost. That is a bad dependency for an MVP.
- Medical-aesthetic bookings usually start with an intake or consult with the practitioner (injectables may only be given by a doctor, nurse specialist or physician assistant, and botulinum toxin is prescription-only), so "instant book a 15-minute slot" matters less than in hair/beauty. A request-and-confirm flow fits the domain.
- Treatwell owns Salonized and takes 35% on first bookings. They have no incentive to let a competing marketplace write into their calendar. Plan as if that door stays closed.

Scope for our own module v1 (PH1/PH2 boundary):
- Treatment + clinic + 2-3 preferred time windows + contact details + consent checkbox.
- Clinic gets e-mail + dashboard item; confirms, proposes another time, or declines. Reminder after 24h; auto-expire after 72h and tell the visitor.
- ICS attachment on confirmation. No payments in v1.
- Data: store the minimum (name, e-mail, phone, treatment category, free-text note). Treatment interest in a cosmetic-medical context should be handled as health-related data under the AVG: explicit consent, processor agreements with clinics, retention limit (proposal: delete 12 months after last activity).
- No own calendar/agenda in v1. Add a simple availability calendar only if clinics ask.

Decision gates for starting a vendor integration (PH2):
1. Scraper shows a vendor holds 20%+ of target clinics, and
2. at least 5 onboarded clinics on that vendor ask for it, and
3. the vendor confirms API access terms in writing.

Actions for the team:
- E-mail Clinicminds: price and terms of the Bookings API add-on; is there a partner/marketplace programme so the clinic does not pay extra?
- E-mail Salonized/Treatwell: are the widget endpoints allowed for third-party use; any partner programme?
- E-mail Pabau: which plan includes API keys/webhooks; EUR pricing for NL.
- Run the scraper on the full clinic list and add the market-share table to this document.
- List the 10 largest chains with their number of locations and booking system (manual, one afternoon).
- Manual teardown of Injectablesbooking.nl and Kliniekervaringen.nl (clinic count, booking flow, what clinics pay). Neither publishes clinic pricing; ask two friendly clinics what they were quoted.

## 5. Competitive advantages (subtasks 1205154509100536 / 1205154509100537)

Current (what we can claim at launch):
- Focus on cosmetic-medical clinics only, with a booking/request flow. Treatwell and Fresha are beauty-first (both do list injectables treatments in NL), ZorgkaartNederland is general healthcare reviews, WhatClinic is international lead-gen with little Dutch depth. **Injectablesbooking.nl already offers BIG verification, listed prices, reviews, sponsored placement and booking for injectables clinics**, so focus alone is not a differentiator. Candidates for real differentiation: broader scope than injectables (plastic surgery, dermatology, dentistry as in the scraper ticket), verified reviews tied to appointments, the compare feature, the community, and clinic-side pricing and analytics. Decide after the teardown.
- Neutral towards the clinic's software: works with whatever they use.
- Trust layer specific to the sector: BIG registration check of the practitioner, who may inject (doctor, nurse specialist, physician assistant), complaint scheme, prices shown per treatment area.
- No 35% first-booking commission.

Future:
- Verified reviews tied to a confirmed appointment.
- Price transparency and comparison (Compare Clinics PH2), symptoms/concern checker (PH2).
- Clinic analytics (1205154256420907): demand by treatment and region, conversion benchmarks.
- Real-time availability for the dominant practice systems.
- Community (Flarum) content that ranks for long-tail questions.

## Sources

- Clinicminds alternatives in NL (competitor-authored comparisons): https://pabau.com/nl/blog/alternatieven-voor-clinicminds/ , https://pabau.com/nl/blog/clinic-pro-vs-clinicminds/ , https://pabau.com/nl/blog/clinicminds-vs-medicore/ , https://pabau.com/nl/blog/skinadmin-vs-clinicminds/
- Clinicminds booking widget and Zapier trigger: https://www.clinicminds.com/?p=1154 , https://zapier.com/templates/details/ce9ec411b3eff4681ef61882aa67c007c1a48ffc6ca9ec636162e0aa15e5ca50
- Salonized pricing (third-party): https://pabau.com/nl/blog/salonized-prijzen/ , https://hackceleration.com/nl/labs/beste/kassasysteem-schoonheidssalon , https://www.capterra.com/p/141697/Salonized/pricing/
- Salonized public API wiki (mirror): https://github-wiki-see.page/m/salonized/public-api/wiki/Bookings-API
- Treatwell acquires Salonized: https://hji.co.uk/treatwell-acquires-dutch-salon-software-company-salonized , https://www.cosmeticsdesign-europe.com/Article/2024/10/10/treatwell-acquires-salonized-plans-to-expand-b2b-retail-offer
- Salonized-Treatwell integration: https://help.salonized.com/en/articles/6417703-treatwell-integration-how-does-it-work-in-salonized , https://salonized.com/en/features/treatwell
- Treatwell commission/pricing (third-party): https://pabau.com/nl/blog/salonized-vs-treatwell/ , https://pabau.com/de/blog/treatwell-kosten/ , https://pabau.com/fr/blog/treatwell-tarif/
- Treatwell API mentions: https://www.treatwell.es/en/info/supplier-terms-and-conditions/ , https://docs.anny.co/en/treatwell , https://apitracker.io/a/treatwell
- Clinicminds: https://www.clinicminds.com/pricing/ , https://www.capterra.com/p/189488/Clinicminds/ , https://www.softwareadvice.com/medical/clinicminds-profile , https://sourceforge.net/software/product/Clinicminds
- Pabau: https://pabau.com/pricing/ , https://www.g2.com/products/pabau/pricing ; API: https://support.pabau.com/en/api/overview , https://support.pabau.com/en/api/webhooks , https://www.pabau.com/partners/developer-terms
- Fresha new-client fee: https://www.fresha.com/help-center/knowledge-base/billing-and-fees/101357-about-the-marketplace-new-client-fee , https://whito.co.uk/beauty-salons/tools/fresha-cost-salons-uk/
- Fresha: https://glossgenius.com/blog/fresha-pricing , https://frontdeskreview.com/software/salon-spa-software/fresha/ , https://www.xpay.sh/agent-ready-index/fresha/
- Booksy: https://biz.booksy.com/en-ie/pricing , https://biz.booksy.com/de-de/pricing
- OnlineAfspraken.nl: https://onlineafspraken.nl/en_US/pakketten , https://www.getapp.com/customer-management-software/a/onlineafspraken-nl
- Phorest APIs: https://apis.io/apis/phorest/phorest-appointments-api/
- Kliniekervaringen (clinic count, via Trustpilot): https://nl.trustpilot.com/review/kliniekervaringen.nl
- WhatClinic: https://www.whatclinic.com/about/faqs/ , https://www.whatclinic.com/beauty-clinics/netherlands
- Injectablesbooking: https://injectablesbooking.enflow.nl/best-cosmetic-clinic-in-the-hague , https://injectablesbooking.enflow.nl/kliniek/dr-tara-aesthetics , https://injectablesbooking.enflow.nl/kliniek/dameto-clinics-international
- Market size and consolidation: https://www.rsm.global/netherlands/nl/injectable-klinieken-fusie-overname-investering , https://www.vanlennepkliniek.nl/en/media/cosmetique-totale-neemt-injectables-specialist-van-lennep-kliniek-over , https://www.consultancy.nl/nieuws/53962/investeerder-koopt-cosmetische-klinieken-soap-en-bm-clinics
- Cosmetique Totale branch count (Trustpilot profile): https://nl.trustpilot.com/review/cosmetique-totale.nl/location/breda
- Treatwell medical aesthetics category: https://www.treatwell.nl/en/places/treatment-group-medical-aesthetics/offer-type-local/in-nl/ ; Fresha injectables page: https://fresha.com/lp/en/tt/anti-wrinkle-injections/in/nl-the-hague/bomenbuurt
- OnlineAfspraken.nl page for cosmetic doctors: https://onlineafspraken.nl/en/cosmetic-doctors
- ZorgkaartNederland cosmetic doctors: https://www.zorgkaartnederland.nl/cosmetisch-arts
- RealSelf: https://www.realself.com/dr/advertise
- Who may inject (IGJ, via NOS): https://nos.nl/l/2628510
