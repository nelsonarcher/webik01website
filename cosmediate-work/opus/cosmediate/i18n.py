"""Minimal NL/EN string table. Dutch is the default; ?lang=en or the `lang` cookie switches."""
from flask import g, request

LANGS = ("nl", "en")
DEFAULT_LANG = "nl"

STRINGS = {
    "nav.clinics": {"nl": "Klinieken", "en": "Clinics"},
    "nav.doctors": {"nl": "Artsen", "en": "Doctors"},
    "nav.compare": {"nl": "Vergelijken", "en": "Compare"},
    "nav.login": {"nl": "Inloggen", "en": "Log in"},
    "nav.register": {"nl": "Registreren", "en": "Sign up"},
    "nav.for_clinics": {"nl": "Voor klinieken", "en": "For clinics"},
    "nav.for_doctors": {"nl": "Voor artsen", "en": "For doctors"},
    "nav.logout": {"nl": "Uitloggen", "en": "Log out"},
    "index.title": {"nl": "Vind een cosmetische kliniek", "en": "Find a cosmetic clinic"},
    "index.search_placeholder": {"nl": "Zoek op kliniek of behandeling", "en": "Search clinic or treatment"},
    "index.all_treatments": {"nl": "Alle behandelingen", "en": "All treatments"},
    "index.all_cities": {"nl": "Alle steden", "en": "All cities"},
    "index.search": {"nl": "Zoeken", "en": "Search"},
    "index.none": {"nl": "Geen klinieken gevonden.", "en": "No clinics found."},
    "index.compare_selected": {"nl": "Vergelijk 2 geselecteerde klinieken", "en": "Compare 2 selected clinics"},
    "cta.request": {"nl": "Afspraak aanvragen", "en": "Request appointment"},
    "cta.write_review": {"nl": "Schrijf een review", "en": "Write a review"},
    "clinic.treatments": {"nl": "Behandelingen", "en": "Treatments"},
    "clinic.doctors": {"nl": "Artsen", "en": "Doctors"},
    "clinic.slots": {"nl": "Vrije tijdsloten", "en": "Available time slots"},
    "clinic.reviews": {"nl": "Reviews", "en": "Reviews"},
    "clinic.no_reviews": {"nl": "Nog geen reviews.", "en": "No reviews yet."},
    "clinic.send_request": {"nl": "Aanvraag versturen", "en": "Send request"},
}


def detect_lang():
    lang = request.args.get("lang") or request.cookies.get("lang") or DEFAULT_LANG
    return lang if lang in LANGS else DEFAULT_LANG


def translate(key):
    entry = STRINGS.get(key)
    if not entry:
        return key
    return entry.get(getattr(g, "lang", DEFAULT_LANG)) or entry[DEFAULT_LANG]


def register_i18n(app):
    @app.before_request
    def set_lang():
        g.lang = detect_lang()

    @app.after_request
    def remember_lang(resp):
        if request.args.get("lang") in LANGS:
            resp.set_cookie("lang", request.args["lang"], max_age=60 * 60 * 24 * 365, samesite="Lax")
        return resp

    @app.context_processor
    def i18n_helpers():
        return {"t": translate, "lang": getattr(g, "lang", DEFAULT_LANG)}
