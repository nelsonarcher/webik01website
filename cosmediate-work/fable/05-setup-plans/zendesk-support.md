# Zendesk customer support setup (support.cosmediate.nl)

Asana: 1207352608228796 "Zendesk - Customer Support PH1"
Not executed: no Zendesk account was created. Prices are indicative; check zendesk.com/pricing in EUR.

## 1. Recommendation

- Plan: **Zendesk Suite Team**, 2 agent seats to start (about USD 55 per agent/month billed annually,
  USD 69 monthly). It bundles ticketing, help center, messaging widget and basic bots. The cheaper
  Support Team plan has no proper help center/messaging and sources disagree on whether host mapping
  works with it.
- Cheaper alternative if budget is the constraint: a shared inbox (support@cosmediate.nl in Google
  Workspace/Front/Freshdesk free tier) for the first 3 months. Zendesk pays off once there are two
  audiences (consumers and clinics) and more than about 20 tickets a week.
- Two audiences, one account: use **ticket forms + organisations** to separate consumers from clinics.
  Do not buy multi-brand yet.

## 2. Architecture

```
consumer / clinic
   |-- support.cosmediate.nl  (Zendesk help center, host-mapped)   NL default, EN second
   |-- web widget on cosmediate.nl (messaging)  --> AI bot (see chatbot plan) --> ticket / live agent
   |-- support@cosmediate.nl  (forwarded to Zendesk)
   |-- contact form (ticket forms: "Consument", "Kliniek", "Privacyverzoek")
Zendesk --> Slack #support-alerts (urgent + SLA breaches)
Zendesk <-- platform backend (webhook/API: create ticket on failed booking, sync clinic org + plan)
```

## 3. Step list

Menu paths below are written from memory of the Zendesk Admin Center and may have moved; search the
admin help for the setting name if a path does not match.

1. Create the account as `cosmediate.zendesk.com` with an owner address on the cosmediate.nl domain
   (role mailbox such as it@cosmediate.nl, not a personal mailbox). Choose **EU data centre location** at
   signup if offered, and ask sales about the Data Locality option; record the answer for the AVG register.
2. Security: require 2FA for all agents, or Google Workspace SSO; set password level high; session
   timeout 8 hours; restrict admin role to 2 people.
3. **Host mapping** to `support.cosmediate.nl`:
   - DNS: `support  CNAME  cosmediate.zendesk.com.` (TTL 3600). Subdomains only; it cannot be the root domain.
   - If the zone has CAA records, add `0 issue "letsencrypt.org"`.
   - Zendesk Admin Center > Account > Appearance > Branding: set host mapping to `support.cosmediate.nl`.
   - Admin Center > Account > Security > SSL: enable the Zendesk-provisioned certificate (Let's Encrypt, auto-renewed).
   - Test: `https://support.cosmediate.nl` loads without warning, and old `cosmediate.zendesk.com` links redirect.
4. E-mail channel:
   - Forward `support@cosmediate.nl` to the Zendesk support address.
   - Send as cosmediate.nl: add Zendesk to SPF (`include:mail.zendesk.com`), publish the DKIM CNAME
     records Zendesk shows, then enable DKIM signing. Check DMARC alignment with a test mail.
5. Languages: Dutch default, English added. Dynamic content for macros in both.
6. Ticket fields and forms:

   | Field | Values |
   |---|---|
   | Aanvrager type | Consument, Kliniek, Overig |
   | Onderwerp | Afspraak/boeking, Review, Account/inloggen, Kliniekprofiel, Facturatie (kliniek), Klacht over kliniek, Privacyverzoek (AVG), Medische vraag, Technisch probleem |
   | Kliniek | lookup to organisation |
   | Urgentie medisch | checkbox, set by trigger or agent |

7. Groups: `Consumenten`, `Klinieken`, `Privacy`. With 2 agents everyone is in all groups; routing still
   uses them so it scales.
8. Business hours and SLA (Suite Team has basic SLAs; verify): Mon-Fri 09:00-17:30 CET.

   | Priority | First reply | Resolution target |
   |---|---|---|
   | Urgent (complication reported, privacy incident, clinic cannot receive bookings) | 1 business hour | 1 business day |
   | High (booking problem within 48h, billing dispute) | 4 business hours | 2 business days |
   | Normal | 1 business day | 5 business days |
   | Privacyverzoek | 1 business day acknowledgement | within the 1-month AVG deadline |

9. Triggers (minimum set):
   - Words such as "allergische reactie", "zwelling", "ontsteking", "blind", "pijn na behandeling",
     "complicatie", "spoed" in subject/body: priority Urgent, tag `medisch`, apply macro "Medische vraag", notify Slack.
   - Form "Privacyverzoek": group Privacy, tag `avg`, due date +30 days.
   - Requester's organisation has tag `kliniek`: group Klinieken.
   - Auto-acknowledgement in NL/EN with expected reply time.
   - CSAT survey 24h after solve (not on `medisch` or `avg` tickets).
10. Macros (write in NL, translate to EN):
    - **Medische vraag**: "Wij zijn geen zorgverlener en kunnen geen medisch advies geven. Neem bij
      klachten na een behandeling direct contact op met de kliniek die u behandeld heeft. Bij ernstige
      of snel verergerende klachten: bel uw huisarts of de huisartsenpost; bij levensgevaar 112."
      Then offer the clinic's contact details.
    - Afspraak wijzigen/annuleren, Review plaatsen/verwijderen (with the review policy), Klacht over
      kliniek (explain: first the clinic's own complaint procedure and geschilleninstantie, we record
      the signal and may review the listing), Kliniek onboarding, Factuurvraag, Account verwijderen.
11. Help center structure (10-15 articles at launch):
    - Voor consumenten: Hoe werkt Cosmediate; Afspraak maken, wijzigen, annuleren; Reviews en
      verificatie; Hoe wij klinieken rangschikken en wat "Gesponsord" betekent; Veiligheid: wie mag
      injectables zetten, BIG-register controleren; Klachten; Privacy en uw gegevens.
    - Voor klinieken: Aanmelden en verificatie; Profiel beheren; Boekingsmodule; Tarieven en facturatie;
      Reviews beantwoorden; Verwerkersovereenkomst.
    - No treatment advice articles in the help center. Medical-information content lives on the main
      site with medical review, not in support.
12. Widget: embed Zendesk messaging on cosmediate.nl behind cookie consent only if it sets
    non-essential cookies; pre-chat text states that an AI assistant answers first (see chatbot plan).
13. Integrations: Slack app (notifications to `#support-alerts`), API token for the platform backend
    (store in the secrets manager; one token per integration), webhook to the platform on ticket solved for bookings.
14. Reporting: weekly view of volume by Onderwerp, first-reply time, CSAT, and top 5 help-center searches without results.
15. Go-live test: send e-mail, submit each form, trigger the medical keyword rule, check DKIM pass,
    check NL/EN, check that an agent without admin rights cannot export users.

## 4. AVG/GDPR

- Sign Zendesk's DPA (in the admin centre / on request); add Zendesk and its sub-processors to the
  processing register; note the hosting region.
- Tickets will contain health-related details because people describe treatments. Minimise: no photo
  requests by e-mail, redact card/BSN numbers with the redaction tool, never ask for medical history.
- Retention: auto-delete closed tickets after 24 months (deletion schedule or API job); `medisch`
  tickets after 12 months unless a complaint is open.
- Data-subject requests: use the Privacyverzoek form; verify identity by replying to the registered
  address; fulfil with Zendesk's user deletion and export functions.
- Agent access: least privilege; quarterly review of agent list; remove leavers the same day.
- Privacy statement on cosmediate.nl must name Zendesk as processor for support.

## 5. Open decisions

1. Zendesk now, or shared inbox until volume justifies it?
2. Who are the 2 agents, and who covers holidays?
3. Is live chat staffed, or bot + ticket only? (Recommendation: bot + ticket; no promise of live chat.)
4. Support hours and whether to publish a phone number.

## Sources

- Host mapping and SSL: https://support.zendesk.com/hc/en-us/articles/4408838571930-Host-mapping-Changing-the-URL-of-your-help-center ; https://www.eesel.ai/blog/zendesk-brand-host-mapping
- Pricing: https://www.zendesk.co.uk/pricing/ ; https://featurebase.app/blog/zendesk-pricing
