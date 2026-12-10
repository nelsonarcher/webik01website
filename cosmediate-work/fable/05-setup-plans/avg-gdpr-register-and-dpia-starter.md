# AVG/GDPR: processing register rows and DPIA starter

Cross-cutting support for 1207352608228796 (Zendesk), 1205154513158853 (Slack), 1205154325535061
(Flarum), 1207338327435201 (chatbot), 1205173239196824 (scraper) and the booking module.
Starter for the team and its privacy adviser. Not legal advice; retention periods are proposals.

## 1. Register of processing activities (Article 30) - rows to add

| Processing | Purpose | Data subjects | Data | Special category? | Legal basis | Processor / location | Retention (proposal) |
|---|---|---|---|---|---|---|---|
| Appointment requests (booking module) | Pass a request to the chosen clinic | Consumers | Name, e-mail, phone, treatment category, preferred times, note | Yes in practice (reveals interest in a medical-cosmetic treatment): treat as health data | Explicit consent at submission | Hosting on-prem NL; clinic receives it as independent controller | 12 months after last activity |
| Customer support (Zendesk) | Answer questions and complaints | Consumers, clinic staff | Contact details, ticket text, attachments | Incidentally (people describe treatments) | Contract / legitimate interest; consent for anything health-related the user volunteers | Zendesk (ask for EU hosting; record region) | 24 months after closing; `medisch` tickets 12 months |
| Website chatbot | First-line support | Website visitors | Chat text, session id, IP for rate limiting | Incidentally | Legitimate interest for support; notice not to share medical details | OpenAI API (Europe-region project, zero retention where eligible); own logs on-prem | 30 days; 90 days when handed to a ticket |
| Community forum (Flarum) | Peer experience sharing | Members | Nickname, e-mail, posts, IP | Yes in practice (posts about own treatments) | Contract (membership) + explicit consent for publishing health-related posts | On-prem NL; SMTP relay | Account life; IP 90 days; inactive accounts 24 months |
| Reviews | Publish verified experiences | Consumers | Display name, review text, clinic, treatment category, verification link to appointment | Yes in practice | Explicit consent | On-prem NL | Until withdrawn; verification data 24 months |
| Clinic accounts and billing | Contract with clinics | Clinic owners and staff | Name, work e-mail, role, invoices | No | Contract; legal obligation (7 years for invoices) | Payment provider (Mollie/Stripe), accounting | Account life + 7 years for financial records |
| Clinic market research (scraper, KVK) | Market sizing and sales prospecting | Clinics (companies; sole proprietors are natural persons) | Business name, address, phone, website, booking system, KVK number | No | Legitimate interest (document the balancing test) | On-prem; KVK as source | 24 months; delete on objection |
| Internal communication (Slack) | Team collaboration | Employees, contractors | Names, messages | No (rule: no customer health data in Slack) | Legitimate interest / contract | Slack (US by default) | Free plan 90 days visible; policy 2 years on paid |

For each processor: signed DPA on file, sub-processor list reviewed, transfer mechanism noted (EU hosting, or EU-US Data Privacy Framework / SCCs).

## 2. Is a DPIA required?

Yes, plan one before launch. Reasons: health-related data of consumers at some scale (booking
requests, reviews, forum), a new technology (LLM chatbot), and combining datasets for clinic analytics.
One DPIA can cover the consumer-facing platform as a whole.

## 3. DPIA starter: risks and measures

| Risk | Likelihood / impact | Measures |
|---|---|---|
| Someone's interest in a cosmetic treatment becomes known to others (data leak, misdirected e-mail, shared device) | Medium / high | Minimal fields; no treatment details in e-mail subject lines; encryption in transit and at rest; access logging; short retention; neutral sender name |
| Clinic uses request data for marketing beyond the appointment | Medium / medium | Clinic terms: data only for handling the request; clinic is controller for its own patient file; audit right; one-click complaint route |
| Chatbot gives medical advice or wrong safety information | Medium / high | Rule pre-filter, restricted scope, fixed safety texts reviewed by a doctor, test set, human handover, kill switch |
| Chat or ticket content with health data stored longer than needed or used for other purposes | Medium / medium | 30/90-day deletion jobs, masking before model calls, no training on chats, access limited to two roles |
| Forum posts identify a person and their treatment | Medium / high | Pseudonyms by default, no real names, profile pages not indexed, easy deletion, uploads off |
| Analytics for clinics reveal individuals in small groups | Low / medium | Aggregation with a minimum group size of 10, no free-text, postcode at 2-digit level only |
| Tracking pixels leak page visits about treatments to ad networks | Medium / high | No third-party ad pixels on treatment, concern-explorer, booking and forum pages; consent-based analytics only; cookieless measurement preferred |
| Minors use the platform | Low / high | 18+ statement, no targeting of minors, fixed chatbot route, removal on discovery |
| Processor outside the EU | Medium / medium | Prefer EU regions (Zendesk, OpenAI Europe project); document transfers for Slack |
| Data-subject requests missed | Low / medium | Privacyverzoek form in Zendesk with 30-day timer; documented export/erase steps per system |
| Scraped data about sole proprietors used for cold outreach against their wishes | Low / low | Business data only, honour KVK non-mailing indicator and opt-outs, public /bot page |

## 4. To do

1. Appoint a privacy owner in the team; decide whether a DPO is required (large-scale processing of health data would require one; assess with the adviser as volumes grow).
2. Fill in the register with the real processors and regions once accounts exist.
3. Write the privacy statement and the clinic terms (roles: Cosmediate and each clinic as separate controllers for the booking request; Cosmediate as processor only where it runs tools on the clinic's behalf).
4. Run the DPIA workshop (2 hours) using section 3; record decisions; revisit after 6 months of operation.
5. Data-breach procedure: who decides, 72-hour notification to the Autoriteit Persoonsgegevens, template message to affected users.
