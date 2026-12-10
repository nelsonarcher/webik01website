# Analytics Pro add-on: metric definitions

Supports 1205154256420907 (analytics upsell) as priced in `../02-pricing-strategy.md` (EUR 49/month,
included in Pro). Short spec; not built. Launch only when 3 months of data exist.

## Free (basic statistics, every clinic)

| Metric | Definition |
|---|---|
| Profielweergaven | Unique sessions viewing the clinic profile, per week |
| Kliks naar website / telefoon | Click-outs and phone reveals |
| Afspraakverzoeken | Requests submitted, accepted, declined, expired |
| Reviews | Count and average |

## Analytics Pro

| Metric | Definition | Guard |
|---|---|---|
| Funnel | Search impressions -> profile views -> clicks/requests -> accepted, with conversion per step, per treatment category | - |
| Vraag in uw regio | Searches per treatment category in the clinic's region (2-digit postcode area), trend over 12 months | Show a cell only with 10+ searches |
| Uw aandeel | Clinic's share of profile views in its city + category | Hide when fewer than 3 clinics in the group |
| Prijspositie | Clinic's listed "vanaf" price vs. median and quartiles of clinics in the region for the same treatment and unit | Only with 5+ clinics listing a comparable price; never show another clinic's individual price beyond what is public |
| Reactietijd | Clinic's median response time vs. regional median | 10+ requests |
| Vergelijkingen | How often the clinic was opened in Compare, and in how many of those the visitor clicked through to it | Counts only; no names of the other clinics below 10 comparisons per pair |
| Zoektermen | Top internal search terms leading to the profile | 10+ occurrences |
| Reviews in detail | Sub-scores over time vs. regional average | 5+ reviews |
| Export | CSV of the above, monthly e-mail summary | - |

## Rules

- No personal data and no visitor-level rows. All figures aggregated; minimum group sizes as above.
- No data that reveals a competitor's confidential numbers (their requests, their conversion).
- Paid analytics never changes ranking. State this on the "Hoe wij rangschikken" page.
- Measurement must be cookieless or consent-based; no third-party ad pixels on treatment pages.

## Effort

Event pipeline and nightly aggregates 5 days; dashboard 6-8 days; export and e-mail 2 days.
