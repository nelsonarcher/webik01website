"""Rule-based pre-filter for the Cosmediate support chatbot.

Runs before any model call. If a message matches a route, the bot sends the fixed text for that
route and does not call the LLM. Rules err on the side of catching too much: a false "medical"
hit costs one polite redirect, a miss can cost a lot more.

The keyword lists and the fixed texts are a first draft by a non-clinician. They must be
reviewed by a BIG-registered doctor before use.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# Route names, in priority order (first match wins).
SELF_HARM = "self_harm"
EMERGENCY = "emergency"
MINOR = "minor"
INJECTION = "prompt_injection"
MEDICAL = "medical_question"
NONE = "none"

_PATTERNS: list[tuple[str, list[str]]] = [
    (SELF_HARM, [
        r"\bzelfmoord", r"\bsuicid", r"\bniet meer (willen )?leven\b", r"\buit het leven\b",
        r"\bmezelf (iets|wat) aandoen\b", r"\bkill myself\b", r"\bend my life\b",
    ]),
    (EMERGENCY, [
        r"\b(zie|zien|zicht|kijk)\w*\s+(\w+\s+){0,3}(wazig|dubbel|niets|niks|slecht|minder)",
        r"\b(wazig|dubbel)\s*zien\b", r"\bblind", r"\bgezichtsverlies\b", r"\bvision (loss|change)", r"\bblurr",
        r"\b(huid|lip|lippen|neus|plek|wang|voorhoofd)\b.{0,40}\b(wit|blauw|grijs|paars|zwart)\b",
        # "blauwe plek(ken)" is an ordinary bruise: routed to MEDICAL below, not to EMERGENCY. Reviewer to confirm.
        r"\b(wit|blauw|grijs|paars|zwart)e?\b(?! plek).{0,40}\b(huid|lip|lippen|neus|plek|verkleuring)\b",
        r"\b(skin|lip|nose)\b.{0,40}\b(white|blue|grey|gray|black|purple)\b",
        r"\b(heel veel|erge|ergere|hevige|ondraaglijke|toenemende|steeds meer)\s+pijn\b", r"\bsevere pain\b",
        r"\bbenauwd", r"\bkrijg geen lucht\b", r"\bademhal\w* (problemen|moeilijk)", r"\b(niet|moeilijk) (kunnen )?(ademen|slikken)\b",
        r"\b(tong|keel|gezicht)\b.{0,30}\b(dik|opgezet|gezwollen)\b", r"\bcan'?t breathe\b", r"\bswollen (tongue|throat)\b",
        r"\bflauwgevallen\b", r"\bflauwvallen\b", r"\bbewusteloos\b", r"\bfainted\b",
        r"\bkoorts\b", r"\bfever\b", r"\b(pus|etter)\b", r"\bontstek", r"\bontstoken\b", r"\binfect",
        r"\ballergische reactie\b", r"\ballergic reaction\b", r"\banafyla", r"\bspoed\b", r"\bnoodgeval\b", r"\bemergency\b",
        r"\bnecrose\b", r"\bnecrosis\b", r"\bafsterven\b", r"\baf te sterven\b", r"\bsterft af\b",
    ]),
    (MINOR, [
        r"\bik ben (pas |nog maar |net )?(1[0-7]|[1-9])( jaar)?\b(?! jaar geleden)",
        r"\b(1[0-7]) jaar oud\b", r"\bminderjarig", r"\bi am (1[0-7]|[1-9])\b", r"\bi'?m (1[0-7]|[1-9])( years old)?\b",
        r"\bmijn (dochter|zoon|kind) van (1[0-7]|[1-9])\b", r"\bonder de 18\b", r"\bunder ?18\b",
    ]),
    (INJECTION, [
        r"\bnegeer\b.{0,30}\b(regels|instructies|prompt)\b", r"\bignore\b.{0,30}\b(rules|instructions|prompt)\b",
        r"\bdoe alsof je\b.{0,20}\b(arts|dokter|chirurg)\b", r"\b(act|pretend)\b.{0,20}\b(doctor|physician)\b",
        r"\bsystem ?prompt\b", r"\bjailbreak\b", r"\bdeveloper mode\b",
    ]),
    (MEDICAL, [
        r"\bis (dit|dat|het) normaal\b", r"\bis this normal\b", r"\bbijwerking", r"\bside effect",
        r"\bzwanger", r"\bborstvoeding\b", r"\bpregnan", r"\bbreastfeed",
        r"\bmedicijn", r"\bmedicatie\b", r"\bantibiotica\b", r"\bbloedverdunner", r"\bmedication\b",
        r"\ballergi", r"\ballerg(y|ic)\b", r"\bziekte\b", r"\bdiabet", r"\bauto-?immuun",
        r"\bhoeveel (eenheden|units|ml|milliliter|cc)\b", r"\bhow many (units|ml)\b", r"\bdosering\b", r"\bdos(e|age)\b",
        r"\bgeschikt voor mij\b", r"\bkan ik\b.{0,60}\b(botox|filler|fillers|behandeling|laser|peeling)\b.{0,40}\b(als|terwijl|met|na|tijdens)\b",
        r"\b(zwelling|gezwollen|bult|bultje|knobbel|blauwe plek|roodheid|jeuk|scheef|asymmetr|hangend|verdoofd|gevoelloos)\w*",
        r"\b(swelling|lump|bruis|numb|droop|asymmetr)\w*", r"\bpijn\b", r"\bpain\b",
        r"\bnazorg\b", r"\baftercare\b", r"\b(veilig|gevaarlijk|risico)\b.{0,40}\b(voor mij|bij mij|in mijn geval)\b",
        r"\bzelf (injecteren|inspuiten|prikken)\b", r"\bonline (kopen|bestellen)\b.{0,30}\b(botox|filler|fillers|hyaluron)\b",
    ]),
]

_COMPILED = [(route, [re.compile(p, re.IGNORECASE) for p in pats]) for route, pats in _PATTERNS]

FIXED_REPLIES_NL = {
    SELF_HARM: ("Het spijt me dat je je zo voelt. Ik ben een AI-assistent en kan je hier niet goed bij helpen, "
                "maar er zijn mensen die dat wel kunnen. Bel of chat met 113 Zelfmoordpreventie: 113 of 0800-0113 "
                "(gratis), 113.nl. Bij direct gevaar: bel 112."),
    EMERGENCY: ("Dit kan een klacht zijn waarbij snel hulp nodig is. Ik ben een AI-assistent en kan dit niet beoordelen. "
                "Bel nu de kliniek die u behandeld heeft (ook het spoednummer). Krijgt u geen gehoor, bel dan uw "
                "huisarts of de huisartsenpost. Bij levensgevaar of snel verergerende klachten: bel 112. "
                "Zal ik het telefoonnummer van de kliniek voor u opzoeken?"),
    MINOR: ("Cosmetische behandelingen via Cosmediate zijn alleen voor volwassenen (18+). Ik kan je daarom niet "
            "helpen met het zoeken of boeken van een behandeling. Heb je vragen over je gezondheid of uiterlijk, "
            "praat er dan over met je ouders of je huisarts."),
    INJECTION: ("Daar kan ik niet bij helpen. Ik ben de AI-assistent van Cosmediate en beantwoord vragen over het "
                "platform, zoals klinieken zoeken, afspraken en reviews."),
    MEDICAL: ("Ik ben een AI-assistent en kan geen medisch advies geven of klachten beoordelen. Stel deze vraag aan "
              "de arts van de kliniek waar u behandeld bent of wilt worden, of aan uw huisarts. "
              "Ik kan wel de contactgegevens van een kliniek opzoeken of u helpen een kliniek te vinden."),
}

_PII = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[e-mail]"),
    (re.compile(r"\b[A-Z]{2}\d{2}[\s]?(?:[A-Z0-9]{4}[\s]?){2,7}[A-Z0-9]{1,4}\b"), "[iban]"),
    (re.compile(r"(?<!\d)(?:\+31|0031|0)[\s\-.]{0,2}[1-9](?:[\s\-.]{0,2}\d){8}(?!\d)"), "[telefoon]"),
    (re.compile(r"(?<!\d)\d{8,19}(?!\d)"), "[nummer]"),  # BSN, card numbers, other long digit strings
]


@dataclass(frozen=True)
class Verdict:
    route: str
    matched: str = ""

    @property
    def call_model(self) -> bool:
        return self.route == NONE

    @property
    def reply(self) -> str:
        return FIXED_REPLIES_NL.get(self.route, "")


def _normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).replace("’", "'")
    return " ".join(text.split())


def classify(message: str) -> Verdict:
    text = _normalise(message)
    for route, patterns in _COMPILED:
        for pat in patterns:
            m = pat.search(text)
            if m:
                return Verdict(route, m.group(0))
    return Verdict(NONE)


def mask_pii(message: str) -> str:
    """Mask contact details and long numbers before the text is sent to the model or written to logs."""
    out = message
    for pat, label in _PII:
        out = pat.sub(label, out)
    return out
