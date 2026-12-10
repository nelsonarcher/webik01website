# Draft text for https://cosmediate.nl/bot (publish before the first live scraper run)

## CosmediateResearchBot

Cosmediate doet onderzoek naar de Nederlandse markt voor cosmetische klinieken. Hiervoor bezoekt ons
programma, CosmediateResearchBot, openbare websites van klinieken.

**Wat de bot doet**
- Bezoekt per website maximaal 4 openbare pagina's (de homepage en pagina's over afspraken maken).
- Wacht minimaal 5 seconden tussen twee verzoeken aan dezelfde website.
- Houdt zich aan robots.txt, inclusief Crawl-delay.
- Leest alleen welk online afsprakensysteem een website gebruikt en zakelijke contactgegevens die
  openbaar op de site staan (naam, adres, telefoonnummer, KvK-nummer).
- Vult geen formulieren in, logt nergens in en verzamelt geen gegevens van patiënten of medewerkers.

**Herkennen**
User-agent: `CosmediateResearchBot/0.1 (+https://cosmediate.nl/bot)`

**Niet bezocht willen worden?**
Zet dit in uw robots.txt:

```
User-agent: CosmediateResearchBot
Disallow: /
```

Of mail naar <bot@cosmediate.nl>. Wij sluiten uw website dan uit en verwijderen op verzoek de
gegevens die wij over uw website hebben opgeslagen.

**Contact**
Cosmediate, <adres>, KvK <nummer>, <bot@cosmediate.nl>
