# Ops procedures: clinic verification and review policy

Not tied to one ticket. Several deliverables depend on these two procedures: the featured-slot
quality bar (1205173279346186), Compare Clinics rows (1205154509100538), support macros
(1207352608228796) and chatbot answers (1207338327435201). Drafts for the team and a lawyer.

## A. Clinic and practitioner verification

### What "geverifieerd" means on Cosmediate (publish this wording)

"Wij hebben op de vermelde datum gecontroleerd dat de kliniek is ingeschreven bij de KVK en dat de
door de kliniek opgegeven behandelaars een geldige registratie hebben in het BIG-register. Wij
controleren niet de kwaliteit van behandelingen."

### Checklist per clinic (15-20 minutes)

| # | Check | How | Record |
|---|---|---|---|
| 1 | Business exists | KVK number from the clinic; look up name and address (KVK API or kvk.nl) | KVK number, date checked |
| 2 | Contact person may act for the clinic | Request from a domain e-mail of the clinic, or phone call to the number on the clinic site | Name, method |
| 3 | Practitioners | Clinic supplies name + BIG number for each practitioner who performs medical treatments | List |
| 4 | BIG registration | Look up each BIG number in the public BIG register: name matches, profession (arts, verpleegkundig specialist, physician assistant, tandarts, ...), no restriction shown | Profession, date checked, screenshot or reference |
| 5 | Who performs injectables | Clinic declares per treatment category which profession performs it; must be arts, verpleegkundig specialist or physician assistant for injectables | Declaration |
| 6 | Memberships / quality marks | Only show those found in the association's own public register (NVCG, NVPC, NVDV, ZKN) | Link, date |
| 7 | Complaints scheme | Name of the complaints officer scheme and dispute body, as declared | Text |
| 8 | Prices | "Vanaf" price and unit per treatment, with date | Date |
| 9 | Terms and processing roles accepted | Clinic terms signed in the dashboard | Version, date |

Rules:
- Badge shows the date of the last check. Re-check BIG registrations every 6 months and when the clinic
  changes practitioners. Expired checks remove the badge automatically.
- A failed or unclear check means no badge, not a negative label. Tell the clinic privately.
- Store BIG numbers for our own audit trail only; show the profession and the check date, not the number.
- If the IGJ publishes a measure against a clinic, or we receive repeated serious complaints: suspend
  featured placement immediately, review the listing within 5 working days, document the decision and
  give the clinic the reasons (needed under platform rules as well).
- Two people can verify; a second person samples 1 in 10.

## B. Review policy (draft, Dutch, public)

### Reviewbeleid

1. **Wie kan een review schrijven?** Iedereen met een account. Reviews van mensen met een via Cosmediate
   bevestigde afspraak krijgen het label "Geverifieerde afspraak". Andere reviews tonen wij zonder dat
   label <of: tonen wij niet - team to decide>.
2. **Hoe controleren wij reviews?** Bij een geverifieerde review is er een bevestigde afspraak bij deze
   kliniek. Wij controleren niet of de inhoud van een review feitelijk juist is.
3. **Wat mag niet?** Beledigingen, discriminatie, persoonsgegevens van anderen, reclame, medische
   claims over anderen, beschuldigingen van strafbare feiten, en reviews door de kliniek zelf,
   medewerkers of concurrenten.
4. **Geen beloning.** Klinieken mogen geen korting of cadeau geven in ruil voor een (positieve) review.
5. **Reactie van de kliniek.** Klinieken kunnen openbaar reageren. Zij delen daarbij geen gegevens over uw behandeling.
6. **Melden en verwijderen.** Iedereen kan een review melden. Wij beoordelen meldingen binnen 5
   werkdagen. Verwijderen wij een review, dan laten wij de schrijver weten waarom, en kan die bezwaar maken.
   Een review wordt niet verwijderd omdat hij negatief is.
7. **Score.** De gemiddelde score is het gewone gemiddelde van alle gepubliceerde reviews van de laatste
   <36> maanden. Onder de 5 reviews tonen wij geen gemiddelde.
8. **Uw gegevens.** U kiest een weergavenaam. U kunt uw review altijd aanpassen of verwijderen.

### Internal notes

- Consumer law requires stating whether and how we check that reviews come from real customers; points
  1-2 do that. Do not call reviews "verified" unless tied to a confirmed appointment.
- Decide: publish unverified reviews with a clear label, or only verified ones. Recommendation: only
  verified reviews count towards the score; unverified ones are shown separately or not at all.
- Reviews in this sector contain health-related details about the writer: explicit consent at
  submission, pseudonymous display names, deletion on request.
- No review import from other sites without their permission and the reviewer's consent.
- Keep the moderation log (who, when, reason) for 3 years.
