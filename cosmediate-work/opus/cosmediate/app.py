import functools
import json
import os
import re
import secrets
import unicodedata
from datetime import timedelta
from urllib.parse import urlencode, urlparse

from flask import (Flask, abort, flash, g, redirect, render_template, request, session,
                   url_for)
from markupsafe import Markup
from werkzeug.security import check_password_hash, generate_password_hash

from . import logic
from .prod import send_verification
from .db import close_db, connect, execute, get_db, init_db, parse_ts, query, ts, utcnow

HERE = os.path.dirname(__file__)


def slugify(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "item"


def unique_slug(table, name):
    base = slugify(name)
    slug, n = base, 2
    while query(f"SELECT 1 FROM {table} WHERE slug=?", (slug,), one=True):
        slug, n = f"{base}-{n}", n + 1
    return slug


def parse_price(value):
    value = (value or "").strip().replace("€", "").replace(",", ".")
    if not value:
        return None
    try:
        cents = int(round(float(value) * 100))
    except ValueError:
        return None
    return cents if cents >= 0 else None


def clean_url(value):
    """Only allow http(s) URLs (prevents javascript: links); otherwise empty."""
    value = (value or "").strip()
    return value if re.match(r"^https?://[^\s]+$", value) else ""


def create_app(config=None):
    app = Flask(__name__, template_folder=os.path.join(HERE, "templates"))
    app.config.update(
        SECRET_KEY=os.environ.get("COSMEDIATE_SECRET", "dev-secret-change-me"),
        DATABASE=os.environ.get("COSMEDIATE_DB", os.path.join(os.path.dirname(HERE), "cosmediate.db")),
        ADMIN_PASSWORD=os.environ.get("COSMEDIATE_ADMIN_PASSWORD", "admin"),
        SUPPORT_EMAIL="support@cosmediate.example",
        UPLOAD_FOLDER=os.environ.get("COSMEDIATE_UPLOADS", os.path.join(os.path.dirname(HERE), "uploads")),
        MAX_UPLOAD_BYTES=int(os.environ.get("COSMEDIATE_MAX_UPLOAD_KB", "2048")) * 1024,
        MAX_CONTENT_LENGTH=8 * 1024 * 1024,
        PAYMENT_PROVIDER=os.environ.get("COSMEDIATE_PAYMENT_PROVIDER", "fake"),
        MOLLIE_API_KEY=os.environ.get("COSMEDIATE_MOLLIE_KEY", ""),
        SESSION_COOKIE_SECURE=os.environ.get("COSMEDIATE_SECURE_COOKIES") == "1",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        ENV_NAME=os.environ.get("COSMEDIATE_ENV", "development"),
        BASE_URL=os.environ.get("COSMEDIATE_BASE_URL", "http://localhost:5000"),
        CSRF_ENABLED=True,
        REQUIRE_AGE_CONFIRMATION=os.environ.get("COSMEDIATE_REQUIRE_AGE", "1") == "1",
        # Customers must verify their email before reviewing/booking; unverified clinics are unlisted
        REQUIRE_EMAIL_VERIFICATION=os.environ.get("COSMEDIATE_REQUIRE_VERIFICATION", "1") == "1",
        # When True, tracking cookies are only set after the visitor accepts the banner (opt-in)
        TRACKING_REQUIRES_CONSENT=os.environ.get("COSMEDIATE_REQUIRE_CONSENT", "1") == "1",
        # When True, treatment prices are only shown after email capture/login
        CAPTURE_GATES_PRICES=os.environ.get("COSMEDIATE_GATE_PRICES") == "1",
    )
    if config:
        app.config.update(config)

    if app.config["ENV_NAME"] == "production":
        from .prod import production_problems
        problems = production_problems(app.config)
        if problems:
            raise RuntimeError("Refusing to start in production:\n- " + "\n- ".join(problems))

    with app.app_context():
        conn = connect(app.config["DATABASE"])
        init_db(conn)
        conn.close()

    app.teardown_appcontext(close_db)

    @app.template_filter("euro")
    def euro(cents):
        if cents is None:
            return "op aanvraag"
        return "€ {:,.2f}".format(cents / 100).replace(",", "X").replace(".", ",").replace("X", ".")

    @app.template_filter("stars")
    def stars(avg):
        if avg is None:
            return "nog geen reviews"
        return f"{avg:.1f} / 5"

    # ------------------------------------------------------------ CSRF --
    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(24)
        return session["csrf"]

    CSRF_EXEMPT = {"payments_webhook"}  # server-to-server callbacks from the PSP

    @app.before_request
    def check_csrf():
        if request.method == "POST" and app.config["CSRF_ENABLED"] and request.endpoint not in CSRF_EXEMPT:
            sent = request.form.get("csrf_token", "")
            if not session.get("csrf") or not secrets.compare_digest(sent, session["csrf"]):
                abort(400, "CSRF token ontbreekt of is ongeldig")

    # ------------------------------------------------- login throttle --
    LOGIN_ENDPOINTS = {"login", "clinic_login", "doctor_login", "admin_login"}
    MAX_FAILURES, WINDOW = 5, timedelta(minutes=15)

    def throttle_key():
        return f"{request.endpoint}:{request.remote_addr}"

    @app.before_request
    def check_login_throttle():
        if request.method == "POST" and request.endpoint in LOGIN_ENDPOINTS:
            n = query("SELECT COUNT(*) n FROM login_failures WHERE key=? AND created_at>=?",
                      (throttle_key(), ts(utcnow() - WINDOW)), one=True)["n"]
            if n >= MAX_FAILURES:
                return "Te veel mislukte inlogpogingen. Probeer het over 15 minuten opnieuw.", 429

    @app.after_request
    def record_login_result(resp):
        if request.method == "POST" and request.endpoint in LOGIN_ENDPOINTS:
            if resp.status_code == 200:  # form re-rendered = failed attempt
                execute("INSERT INTO login_failures (key, created_at) VALUES (?,?)", (throttle_key(), ts(utcnow())))
            elif resp.status_code == 302:
                execute("DELETE FROM login_failures WHERE key=?", (throttle_key(),))
        return resp

    # ------------------------------------------------ tracking cookies --
    @app.before_request
    def load_identity():
        consent = request.cookies.get("cm_consent")
        g.consent = consent if consent in ("yes", "no") else None
        g.tracking_allowed = g.consent == "yes" or (
            g.consent is None and not app.config["TRACKING_REQUIRES_CONSENT"])
        g.cookie_id = request.cookies.get("cm_cid")
        g.set_cookie_id = False
        if not g.cookie_id or not re.fullmatch(r"[A-Za-z0-9_\-]{8,64}", g.cookie_id):
            g.cookie_id = secrets.token_urlsafe(12)
            g.set_cookie_id = True
        # First-touch source attribution: utm params or external referrer
        g.attribution = {}
        raw = request.cookies.get("cm_src")
        if raw:
            try:
                g.attribution = {k: str(v)[:200] for k, v in json.loads(raw).items()}
            except (ValueError, AttributeError):
                g.attribution = {}
        g.set_attribution = False
        utm = {k: request.args[k][:200] for k in ("utm_source", "utm_medium", "utm_campaign")
               if request.args.get(k)}
        ref = request.referrer or ""
        external_ref = ref and urlparse(ref).netloc not in ("", request.host)
        if utm or (external_ref and not g.attribution):
            new = dict(utm)
            if external_ref:
                new["referrer"] = ref[:300]
            g.attribution = new
            g.set_attribution = True
        if not g.tracking_allowed:
            # No tracking cookies: clicks are still counted, but anonymously and only
            # with the utm params of the current request.
            g.cookie_id, g.set_cookie_id, g.set_attribution = "", False, False
            g.attribution = utm
        g.user = query("SELECT * FROM users WHERE id=?", (session["user_id"],), one=True) \
            if session.get("user_id") else None
        g.clinic_account = query("SELECT * FROM clinics WHERE id=?", (session["clinic_id"],), one=True) \
            if session.get("clinic_id") else None
        if g.clinic_account and session.get("clinic_user_id") and not query(
                "SELECT 1 FROM clinic_users WHERE id=? AND clinic_id=?",
                (session["clinic_user_id"], g.clinic_account["id"]), one=True):
            # team member was removed: revoke the session's clinic access
            for k in ("clinic_id", "clinic_role", "clinic_user_id"):
                session.pop(k, None)
            g.clinic_account = None
        g.doctor_account = query("SELECT * FROM doctors WHERE id=?", (session["doctor_id"],), one=True) \
            if session.get("doctor_id") else None
        g.is_admin = bool(session.get("admin"))

    @app.after_request
    def save_identity(resp):
        year = 60 * 60 * 24 * 365
        if getattr(g, "set_cookie_id", False):
            resp.set_cookie("cm_cid", g.cookie_id, max_age=year, httponly=True, samesite="Lax",
                            secure=app.config["SESSION_COOKIE_SECURE"])
        if getattr(g, "set_attribution", False):
            resp.set_cookie("cm_src", json.dumps(g.attribution), max_age=60 * 60 * 24 * 30,
                            httponly=True, samesite="Lax", secure=app.config["SESSION_COOKIE_SECURE"])
        return resp

    # ------------------------------------------------------- guards ----
    def admin_required(view):
        @functools.wraps(view)
        def wrapped(*a, **kw):
            if not g.is_admin:
                return redirect(url_for("admin_login", next=request.path))
            return view(*a, **kw)
        return wrapped

    def clinic_required(view):
        @functools.wraps(view)
        def wrapped(*a, **kw):
            if not g.clinic_account:
                return redirect(url_for("clinic_login"))
            return view(*a, **kw)
        return wrapped

    def can_manage(clinic_id):
        return g.is_admin or (g.clinic_account and g.clinic_account["id"] == clinic_id)

    def services_tree():
        cats = query("SELECT * FROM services WHERE parent_id IS NULL ORDER BY name")
        return [{"cat": c, "subs": query("SELECT * FROM services WHERE parent_id=? ORDER BY name", (c["id"],))}
                for c in cats]

    def get_clinic_or_404(slug):
        c = query("SELECT * FROM clinics WHERE slug=?", (slug,), one=True)
        if not c:
            abort(404)
        return c

    # ======================================================= PUBLIC =====
    @app.route("/")
    def index():
        service_id = request.args.get("service", type=int)
        city = request.args.get("city", "").strip()
        q = request.args.get("q", "").strip()
        results = logic.ranked_clinics(service_id, city or None, q or None)
        if app.config["REQUIRE_EMAIL_VERIFICATION"]:  # unverified clinics are not listed
            results = [r for r in results if r["clinic"]["email_verified_at"]]
        cities = [r["city"] for r in query("SELECT DISTINCT city FROM clinics WHERE city!='' ORDER BY city")]
        show_prices = bool(g.user) or session.get("captured_email") or not app.config["CAPTURE_GATES_PRICES"]
        return render_template("index.html", results=results, tree=services_tree(), cities=cities,
                               service_id=service_id, city=city, q=q, show_prices=show_prices)

    @app.route("/privacy")
    def privacy():
        return render_template("privacy.html")

    @app.route("/hoe-wij-rangschikken")
    def how_we_rank():
        return render_template("how_we_rank.html")

    @app.route("/clinic/<slug>")
    def clinic_profile(slug):
        c = get_clinic_or_404(slug)
        treatments = query(
            "SELECT t.*, s.name sub_name, s.parent_id, p.name cat_name FROM treatments t "
            "LEFT JOIN services s ON s.id=t.service_id LEFT JOIN services p ON p.id=s.parent_id "
            "WHERE t.clinic_id=? AND t.active=1 ORDER BY cat_name, sub_name, t.name", (c["id"],))
        grouped = {}
        for t in treatments:
            cat = t["cat_name"] or t["sub_name"] or "Overig"
            sub = t["sub_name"] if t["cat_name"] else ""
            grouped.setdefault(cat, {}).setdefault(sub, []).append(t)
        doctors = query("SELECT d.* FROM doctors d JOIN doctor_clinics dc ON dc.doctor_id=d.id "
                        "WHERE dc.clinic_id=? ORDER BY d.name", (c["id"],))
        reviews = query("SELECT * FROM reviews WHERE clinic_id=? AND status='approved' "
                        "ORDER BY created_at DESC", (c["id"],))
        slots = query("SELECT s.*, d.name doctor_name FROM slots s LEFT JOIN doctors d ON d.id=s.doctor_id "
                      "WHERE s.clinic_id=? AND s.booked=0 AND s.start_at>=? ORDER BY s.start_at LIMIT 20",
                      (c["id"], ts(utcnow())))
        stats = logic.clinic_stats(c["id"])
        if not (g.clinic_account and g.clinic_account["id"] == c["id"]):  # don't count own views
            execute("INSERT INTO page_views (clinic_id, cookie_id, utm_source, referrer, created_at) "
                    "VALUES (?,?,?,?,?)", (c["id"], g.cookie_id, g.attribution.get("utm_source", ""),
                                           g.attribution.get("referrer", ""), ts(utcnow())))
        captured = bool(g.user) or session.get("captured_email")
        show_prices = captured or g.clinic_account or g.is_admin or not app.config["CAPTURE_GATES_PRICES"]
        return render_template("clinic.html", c=c, grouped=grouped, treatments=treatments, doctors=doctors,
                               reviews=reviews, slots=slots, stats=stats, captured=captured,
                               show_prices=show_prices,
                               billing=logic.billing_status(c))

    @app.route("/clinic/<slug>/capture", methods=["POST"])
    def clinic_capture(slug):
        c = get_clinic_or_404(slug)
        email = request.form.get("email", "").strip().lower()
        if not logic.valid_email(email):
            flash("Vul een geldig e-mailadres in.", "error")
            return redirect(url_for("clinic_profile", slug=slug))
        logic.upsert_user(email, "clinic_capture", c["id"], opt_in=bool(request.form.get("opt_in")))
        session["captured_email"] = email
        flash("Bedankt! Je kunt nu verder kijken.", "ok")
        return redirect(url_for("clinic_profile", slug=slug))

    @app.route("/clinic/<slug>/request", methods=["POST"])
    def appointment_request(slug):
        c = get_clinic_or_404(slug)
        f = request.form
        email = f.get("email", "").strip().lower()
        name = f.get("name", "").strip()
        if not logic.valid_email(email) or not name:
            flash("Naam en geldig e-mailadres zijn verplicht.", "error")
            return redirect(url_for("clinic_profile", slug=slug) + "#request")
        treatment_id = f.get("treatment_id", type=int)
        if treatment_id and not query("SELECT 1 FROM treatments WHERE id=? AND clinic_id=?",
                                      (treatment_id, c["id"]), one=True):
            treatment_id = None
        doctor_id = f.get("doctor_id", type=int)
        if doctor_id and not query("SELECT 1 FROM doctor_clinics WHERE doctor_id=? AND clinic_id=?",
                                   (doctor_id, c["id"]), one=True):
            doctor_id = None
        logic.upsert_user(email, "appointment", c["id"], name=name)  # lead capture
        # Only link to an account when logged in (emails are not verified, so linking
        # by email would let anyone see someone else's appointments).
        uid = g.user["id"] if g.user else None
        execute("INSERT INTO appointments (clinic_id, treatment_id, doctor_id, user_id, name, email, phone,"
                " preferred_date, message, cookie_id, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (c["id"], treatment_id, doctor_id, uid, name, email, f.get("phone", "").strip(),
                 f.get("preferred_date", "").strip(), f.get("message", "").strip()[:2000],
                 g.cookie_id, ts(utcnow())))
        logic.send_mail(c["email"], "Nieuwe afspraakaanvraag via Cosmediate",
                        f"{name} ({email}) vraagt een afspraak aan.")
        flash("Je aanvraag is verstuurd. De kliniek neemt contact met je op.", "ok")
        return redirect(url_for("clinic_profile", slug=slug))

    @app.route("/clinic/<slug>/review", methods=["GET", "POST"])
    def clinic_review(slug):
        c = get_clinic_or_404(slug)
        doctors = query("SELECT d.* FROM doctors d JOIN doctor_clinics dc ON dc.doctor_id=d.id "
                        "WHERE dc.clinic_id=?", (c["id"],))
        if request.method == "POST":
            err = _handle_review_post(c, None)
            if not err:
                return redirect(url_for("clinic_profile", slug=slug))
            flash(err, "error")
        return render_template("review_form.html", c=c, doctors=doctors, invite=None)

    def _handle_review_post(c, invite):
        f = request.form
        email = invite["email"] if invite else f.get("email", "").strip().lower()
        rating = f.get("rating", type=int)
        body = f.get("body", "").strip()[:3000]
        if not logic.valid_email(email):
            return "Vul een geldig e-mailadres in."
        if rating not in (1, 2, 3, 4, 5):
            return "Kies een score van 1 t/m 5."
        doctor_id = f.get("doctor_id", type=int)
        if doctor_id and not query("SELECT 1 FROM doctor_clinics WHERE doctor_id=? AND clinic_id=?",
                                   (doctor_id, c["id"]), one=True):
            doctor_id = None
        if invite and invite["doctor_id"]:
            doctor_id = invite["doctor_id"]
        _, status, _ = logic.submit_review(
            c["id"], email, rating, body, ip=request.remote_addr or "", doctor_id=doctor_id,
            appointment_id=invite["appointment_id"] if invite else None, verified=bool(invite))
        logic.upsert_user(email, "review", c["id"])
        if invite:
            execute("UPDATE review_invites SET used=1 WHERE id=?", (invite["id"],))
        flash("Bedankt voor je review! Na controle wordt deze geplaatst." if status == "pending"
              else "Je review kon niet geplaatst worden.", "ok" if status == "pending" else "error")
        return None

    @app.route("/review/invite/<token>", methods=["GET", "POST"])
    def review_invite(token):
        invite = query("SELECT ri.*, a.email, a.clinic_id, a.doctor_id FROM review_invites ri "
                       "JOIN appointments a ON a.id=ri.appointment_id WHERE ri.token=?", (token,), one=True)
        if not invite:
            abort(404)
        c = query("SELECT * FROM clinics WHERE id=?", (invite["clinic_id"],), one=True)
        if invite["used"]:
            flash("Deze uitnodiging is al gebruikt.", "error")
            return redirect(url_for("clinic_profile", slug=c["slug"]))
        if request.method == "POST":
            err = _handle_review_post(c, invite)
            if not err:
                return redirect(url_for("clinic_profile", slug=c["slug"]))
            flash(err, "error")
        return render_template("review_form.html", c=c, doctors=[], invite=invite)

    @app.route("/doctors")
    def doctors_list():
        q = request.args.get("q", "").strip()
        return render_template("doctors.html", results=logic.ranked_doctors(q or None), q=q)

    @app.route("/doctor/<slug>")
    def doctor_profile(slug):
        d = query("SELECT * FROM doctors WHERE slug=?", (slug,), one=True)
        if not d:
            abort(404)
        clinics = query("SELECT c.* FROM clinics c JOIN doctor_clinics dc ON dc.clinic_id=c.id "
                        "WHERE dc.doctor_id=? ORDER BY c.name", (d["id"],))
        certs = query("SELECT * FROM certificates WHERE doctor_id=? ORDER BY name", (d["id"],))
        reviews = query("SELECT r.*, c.name clinic_name FROM reviews r JOIN clinics c ON c.id=r.clinic_id "
                        "WHERE r.doctor_id=? AND r.status='approved' ORDER BY r.created_at DESC", (d["id"],))
        clicks = query("SELECT COUNT(*) n FROM clicks WHERE doctor_id=? AND cta='book'", (d["id"],), one=True)["n"]
        return render_template("doctor.html", d=d, clinics=clinics, certs=certs, reviews=reviews,
                               book_clicks=clicks)

    @app.route("/go/<cta>")
    def go(cta):
        """Tracked CTA redirect. Records click with cookie id + source attribution."""
        if not re.fullmatch(r"[a-z_]{2,30}", cta):
            abort(400)
        clinic_id = request.args.get("clinic", type=int)
        doctor_id = request.args.get("doctor", type=int)
        clinic = query("SELECT * FROM clinics WHERE id=?", (clinic_id,), one=True) if clinic_id else None
        doctor = query("SELECT * FROM doctors WHERE id=?", (doctor_id,), one=True) if doctor_id else None
        if (clinic_id and not clinic) or (doctor_id and not doctor):
            abort(404)
        attribution = dict(g.attribution)
        page = request.args.get("page", "")[:200] or (request.referrer or "")[:200]
        logic.record_click(cta, clinic_id, doctor_id, g.cookie_id, attribution, page)
        target = request.args.get("to", "")
        if cta == "website" and clinic and clinic["website"]:
            return redirect(clinic["website"])
        if target.startswith("/") and not target.startswith("//"):
            return redirect(target)
        if clinic:
            return redirect(url_for("clinic_profile", slug=clinic["slug"]) + "#request")
        if doctor:
            return redirect(url_for("doctor_profile", slug=doctor["slug"]))
        return redirect(url_for("index"))

    @app.route("/consent", methods=["POST"])
    def consent():
        choice = "yes" if request.form.get("choice") == "yes" else "no"
        ref = request.referrer or ""
        target = urlparse(ref).path if ref and urlparse(ref).netloc == request.host else url_for("index")
        resp = redirect(target or url_for("index"))
        resp.set_cookie("cm_consent", choice, max_age=60 * 60 * 24 * 365, samesite="Lax")
        if choice == "no":
            resp.delete_cookie("cm_cid")
            resp.delete_cookie("cm_src")
            g.set_cookie_id = g.set_attribution = False
        return resp

    @app.route("/slots/<int:slot_id>/book", methods=["GET", "POST"])
    def book_slot(slot_id):
        slot = query("SELECT s.*, c.name clinic_name, c.slug clinic_slug, d.name doctor_name FROM slots s "
                     "JOIN clinics c ON c.id=s.clinic_id LEFT JOIN doctors d ON d.id=s.doctor_id WHERE s.id=?",
                     (slot_id,), one=True)
        if not slot:
            abort(404)
        treatments = query("SELECT * FROM treatments WHERE clinic_id=? AND active=1", (slot["clinic_id"],))
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            name = request.form.get("name", "").strip()
            if not logic.valid_email(email) or not name:
                flash("Naam en geldig e-mailadres zijn verplicht.", "error")
            elif slot["booked"]:
                flash("Dit tijdslot is helaas al geboekt.", "error")
            elif slot["start_at"] < ts(utcnow()):
                flash("Dit tijdslot ligt in het verleden.", "error")
            else:
                tid = request.form.get("treatment_id", type=int)
                if tid and not any(t["id"] == tid for t in treatments):
                    tid = None
                logic.upsert_user(email, "appointment", slot["clinic_id"], name=name)
                uid = g.user["id"] if g.user else None
                appt = logic.book_slot(slot_id, name, email, request.form.get("phone", ""), tid, uid, g.cookie_id,
                                       app.config["BASE_URL"])
                if appt:
                    flash(f"Geboekt! Je afspraak is op {slot['start_at']}.", "ok")
                    return redirect(url_for("clinic_profile", slug=slot["clinic_slug"]))
                flash("Dit tijdslot is helaas al geboekt.", "error")
        return render_template("book.html", slot=slot, treatments=treatments)

    @app.route("/appointment/<token>", methods=["GET", "POST"])
    def manage_appointment(token):
        appt = query("SELECT a.*, c.name clinic_name, c.slug clinic_slug FROM appointments a "
                     "JOIN clinics c ON c.id=a.clinic_id WHERE a.manage_token=?", (token,), one=True)
        if not appt:
            abort(404)
        if request.method == "POST":
            result = logic.cancel_appointment(appt, by_customer=True)
            msgs = {"cancelled": ("Je afspraak is geannuleerd.", "ok"),
                    "already": ("Deze afspraak was al geannuleerd.", "error"),
                    "too_late": ("Annuleren kan tot 24 uur vooraf. Neem contact op met de kliniek.", "error")}
            flash(*msgs[result])
            return redirect(url_for("manage_appointment", token=token))
        return render_template("appointment.html", a=appt)

    # ---------------------------------------------------- user accounts --
    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            pw = request.form.get("password", "")
            if not logic.valid_email(email) or len(pw) < 8:
                flash("Geldig e-mailadres en wachtwoord van min. 8 tekens vereist.", "error")
            else:
                row = query("SELECT * FROM users WHERE email=?", (email,), one=True)
                if row and row["password_hash"]:
                    flash("Er bestaat al een account met dit e-mailadres.", "error")
                else:
                    if row:  # upgrade an email capture into a full account
                        execute("UPDATE users SET password_hash=?, name=? WHERE id=?",
                                (generate_password_hash(pw), request.form.get("name", ""), row["id"]))
                        uid = row["id"]
                    else:
                        uid = execute("INSERT INTO users (email, name, password_hash, source, created_at) "
                                      "VALUES (?,?,?,?,?)", (email, request.form.get("name", ""),
                                                             generate_password_hash(pw), "register", ts(utcnow())))
                    session["user_id"] = uid
                    send_verification(app, "user", uid, email)
                    flash("Account aangemaakt. Bevestig je e-mailadres via de link in je mail.", "ok")
                    nxt = request.args.get("next", "")
                    return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for("account"))
        return render_template("auth.html", mode="register", title="Account aanmaken")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            row = query("SELECT * FROM users WHERE email=?",
                        (request.form.get("email", "").strip().lower(),), one=True)
            if row and row["password_hash"] and check_password_hash(row["password_hash"],
                                                                    request.form.get("password", "")):
                session["user_id"] = row["id"]
                return redirect(url_for("account"))
            flash("Onjuiste inloggegevens.", "error")
        return render_template("auth.html", mode="login", title="Inloggen")

    @app.route("/logout")
    def logout():
        csrf = session.get("csrf")
        session.clear()
        if csrf:
            session["csrf"] = csrf
        return redirect(url_for("index"))

    @app.route("/account")
    def account():
        if not g.user:
            return redirect(url_for("login"))
        appts = query("SELECT a.*, c.name clinic_name FROM appointments a JOIN clinics c ON c.id=a.clinic_id "
                      "WHERE a.user_id=? ORDER BY a.created_at DESC", (g.user["id"],))
        return render_template("account.html", appts=appts)

    RESET_TABLES = {"user": "users", "clinic": "clinics", "doctor": "doctors"}
    RESET_LOGIN = {"user": "login", "clinic": "clinic_login", "doctor": "doctor_login"}

    @app.route("/forgot/<kind>", methods=["GET", "POST"])
    def forgot_password(kind):
        if kind not in RESET_TABLES:
            abort(404)
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            row = query(f"SELECT id FROM {RESET_TABLES[kind]} WHERE email=?", (email,), one=True)
            if row:
                token = secrets.token_urlsafe(24)
                execute("INSERT INTO password_resets (token, kind, account_id, expires_at) VALUES (?,?,?,?)",
                        (token, kind, row["id"], ts(utcnow() + timedelta(hours=1))))
                logic.send_mail(email, "Wachtwoord opnieuw instellen",
                                f"Stel een nieuw wachtwoord in (1 uur geldig): {app.config['BASE_URL']}/reset/{token}")
            # Same answer whether or not the account exists (no account enumeration)
            flash("Als dit e-mailadres bekend is, ontvang je een link om je wachtwoord te herstellen.", "ok")
            return redirect(url_for(RESET_LOGIN[kind]))
        return render_template("password.html", mode="forgot", kind=kind)

    @app.route("/reset/<token>", methods=["GET", "POST"])
    def reset_password(token):
        r = query("SELECT * FROM password_resets WHERE token=? AND used=0 AND expires_at>=?",
                  (token, ts(utcnow())), one=True)
        if not r:
            flash("Deze link is ongeldig of verlopen.", "error")
            return redirect(url_for("index"))
        if request.method == "POST":
            pw = request.form.get("password", "")
            if len(pw) < 8:
                flash("Wachtwoord moet minimaal 8 tekens zijn.", "error")
            else:
                execute(f"UPDATE {RESET_TABLES[r['kind']]} SET password_hash=? WHERE id=?",
                        (generate_password_hash(pw), r["account_id"]))
                execute("UPDATE password_resets SET used=1 WHERE token=?", (token,))
                flash("Wachtwoord gewijzigd. Je kunt nu inloggen.", "ok")
                return redirect(url_for(RESET_LOGIN[r["kind"]]))
        return render_template("password.html", mode="reset", kind=r["kind"])

    @app.route("/account/delete", methods=["POST"])
    def account_delete():
        """GDPR: delete the account and anonymise the person's reviews/leads."""
        if not g.user:
            return redirect(url_for("login"))
        email, uid = g.user["email"], g.user["id"]
        anon = f"deleted-{uid}@invalid"
        execute("UPDATE reviews SET email=?, ip='' WHERE lower(email)=?", (anon, email))
        # appointments are health-related: keep only what invoicing needs
        execute("UPDATE appointments SET user_id=NULL, name='', email=?, phone='', message='' "
                "WHERE user_id=? OR lower(email)=?", (anon, uid, email))
        execute("DELETE FROM users WHERE id=?", (uid,))
        session.clear()
        flash("Je account en gegevens zijn verwijderd.", "ok")
        return redirect(url_for("index"))

    # ===================================================== CLINIC =======
    @app.route("/clinic-register", methods=["GET", "POST"])
    def clinic_register():
        if request.method == "POST":
            f = request.form
            name, email, pw = f.get("name", "").strip(), f.get("email", "").strip().lower(), f.get("password", "")
            tier = f.get("tier", type=int) or 1
            billing = f.get("billing_model", "free")
            err = logic.validate_tier(tier, billing)
            if not name or not logic.valid_email(email) or len(pw) < 8:
                err = "Naam, geldig e-mailadres en wachtwoord (min. 8 tekens) zijn verplicht."
            elif query("SELECT 1 FROM clinics WHERE email=?", (email,), one=True):
                err = "Er bestaat al een kliniek met dit e-mailadres."
            if err:
                flash(err, "error")
            else:
                cid = execute("INSERT INTO clinics (name, slug, city, description, tier, billing_model, email,"
                              " password_hash, website, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                              (name, unique_slug("clinics", name), f.get("city", "").strip(),
                               f.get("description", "").strip(), tier, billing, email,
                               generate_password_hash(pw), clean_url(f.get("website")), ts(utcnow())))
                send_verification(app, "clinic", cid, email)
                session["clinic_id"], session["clinic_role"] = cid, "owner"
                session.pop("clinic_user_id", None)
                flash("Kliniek geregistreerd.", "ok")
                return redirect(url_for("clinic_dashboard"))
        return render_template("clinic_register.html", tiers=logic.TIERS)

    @app.route("/clinic-login", methods=["GET", "POST"])
    def clinic_login():
        if request.method == "POST":
            row = query("SELECT * FROM clinics WHERE email=?",
                        (request.form.get("email", "").strip().lower(),), one=True)
            pw = request.form.get("password", "")
            if row and row["password_hash"] and check_password_hash(row["password_hash"], pw):
                session["clinic_id"], session["clinic_role"] = row["id"], "owner"
                session.pop("clinic_user_id", None)
                return redirect(url_for("clinic_dashboard"))
            member = query("SELECT * FROM clinic_users WHERE email=?",
                           (request.form.get("email", "").strip().lower(),), one=True)
            if member and check_password_hash(member["password_hash"], pw):
                session["clinic_id"], session["clinic_role"] = member["clinic_id"], member["role"]
                session["clinic_user_id"] = member["id"]
                return redirect(url_for("clinic_dashboard"))
            flash("Onjuiste inloggegevens.", "error")
        return render_template("auth.html", mode="clinic", title="Inloggen voor klinieken")

    def can_manage_team(clinic_id):
        return g.is_admin or (can_manage(clinic_id) and session.get("clinic_role") in ("owner", "admin"))

    @app.route("/manage/<int:clinic_id>/team", methods=["POST"])
    def add_team_member(clinic_id):
        if not can_manage_team(clinic_id):
            abort(403)
        f = request.form
        email, pw, role = f.get("email", "").strip().lower(), f.get("password", ""), f.get("role", "staff")
        if role not in ("admin", "staff") or not logic.valid_email(email) or len(pw) < 8:
            flash("Geldig e-mailadres, rol en wachtwoord (min. 8 tekens) zijn verplicht.", "error")
        elif query("SELECT 1 FROM clinic_users WHERE email=?", (email,), one=True) or \
                query("SELECT 1 FROM clinics WHERE email=?", (email,), one=True):
            flash("Dit e-mailadres is al in gebruik.", "error")
        else:
            execute("INSERT INTO clinic_users (clinic_id, email, password_hash, role, created_at) VALUES (?,?,?,?,?)",
                    (clinic_id, email, generate_password_hash(pw), role, ts(utcnow())))
            flash("Teamlid toegevoegd.", "ok")
        return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#team")

    @app.route("/manage/<int:clinic_id>/team/<int:uid>/delete", methods=["POST"])
    def delete_team_member(clinic_id, uid):
        if not can_manage_team(clinic_id):
            abort(403)
        execute("DELETE FROM clinic_users WHERE id=? AND clinic_id=?", (uid, clinic_id))
        return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#team")

    @app.route("/dashboard")
    @clinic_required
    def clinic_dashboard():
        return redirect(url_for("manage_clinic", clinic_id=g.clinic_account["id"]))

    @app.route("/manage/<int:clinic_id>", methods=["GET", "POST"])
    def manage_clinic(clinic_id):
        if not can_manage(clinic_id):
            abort(403)
        c = query("SELECT * FROM clinics WHERE id=?", (clinic_id,), one=True)
        if not c:
            abort(404)
        if request.method == "POST":
            f = request.form
            execute("UPDATE clinics SET name=?, city=?, description=?, website=? WHERE id=?",
                    (f.get("name", c["name"]).strip() or c["name"], f.get("city", "").strip(),
                     f.get("description", "").strip(), clean_url(f.get("website")), clinic_id))
            flash("Profiel opgeslagen.", "ok")
            return redirect(url_for("manage_clinic", clinic_id=clinic_id))
        treatments = query("SELECT t.*, s.name service_name FROM treatments t LEFT JOIN services s "
                           "ON s.id=t.service_id WHERE t.clinic_id=? ORDER BY t.name", (clinic_id,))
        doctors = query("SELECT d.* FROM doctors d JOIN doctor_clinics dc ON dc.doctor_id=d.id "
                        "WHERE dc.clinic_id=? ORDER BY d.name", (clinic_id,))
        appts = query("SELECT a.*, t.name treatment_name FROM appointments a LEFT JOIN treatments t "
                      "ON t.id=a.treatment_id WHERE a.clinic_id=? ORDER BY a.created_at DESC", (clinic_id,))
        slots = query("SELECT s.*, d.name doctor_name FROM slots s LEFT JOIN doctors d ON d.id=s.doctor_id "
                      "WHERE s.clinic_id=? ORDER BY s.start_at", (clinic_id,))
        link_requests = query("SELECT d.* FROM doctors d JOIN doctor_link_requests r ON r.doctor_id=d.id "
                              "WHERE r.clinic_id=?", (clinic_id,))
        reviews = query("SELECT * FROM reviews WHERE clinic_id=? AND status='approved' ORDER BY created_at DESC",
                        (clinic_id,))
        stats = logic.clinic_stats(clinic_id)
        stats["score"] = logic.rank_score(stats["review_count"], stats["avg_rating"], stats["clicks"])
        stats["pending_reviews"] = query("SELECT COUNT(*) n FROM reviews WHERE clinic_id=? AND status='pending'",
                                         (clinic_id,), one=True)["n"]
        team = query("SELECT * FROM clinic_users WHERE clinic_id=? ORDER BY email", (clinic_id,))
        return render_template("manage.html", c=c, team=team, can_team=can_manage_team(clinic_id),
                               link_requests=link_requests, stats=stats, reviews=reviews, treatments=treatments, tree=services_tree(),
                               doctors=doctors, appts=appts, slots=slots, billing=logic.billing_status(c),
                               tiers=logic.TIERS)

    @app.route("/manage/<int:clinic_id>/treatments", methods=["POST"])
    @app.route("/manage/<int:clinic_id>/treatments/<int:tid>", methods=["POST"])
    def save_treatment(clinic_id, tid=None):
        if not can_manage(clinic_id):
            abort(403)
        f = request.form
        if f.get("delete") and tid:
            execute("DELETE FROM treatments WHERE id=? AND clinic_id=?", (tid, clinic_id))
            flash("Behandeling verwijderd.", "ok")
            return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#treatments")
        name = f.get("name", "").strip()
        image = f.get("image_url", "").strip()
        upload = request.files.get("image_file")
        if upload and upload.filename:
            from .prod import UploadError, save_upload
            try:
                image = save_upload(app, upload, f"t{clinic_id}")
            except UploadError as exc:
                flash(str(exc), "error")
                return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#treatments")
        elif image and not re.match(r"^https?://", image) and not (
                image.startswith("/uploads/") and tid and query(
                    "SELECT 1 FROM treatments WHERE id=? AND image_url=?", (tid, image), one=True)):
            flash("Afbeelding moet een http(s) URL zijn.", "error")
            return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#treatments")
        if not name:
            flash("Naam is verplicht.", "error")
            return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#treatments")
        service_id = f.get("service_id", type=int)
        if service_id and not query("SELECT 1 FROM services WHERE id=?", (service_id,), one=True):
            service_id = None
        vals = (service_id, name, f.get("description", "").strip(), image, parse_price(f.get("price")),
                1 if f.get("active", "1") == "1" else 0)
        if tid:
            execute("UPDATE treatments SET service_id=?, name=?, description=?, image_url=?, price_cents=?,"
                    " active=? WHERE id=? AND clinic_id=?", vals + (tid, clinic_id))
        else:
            execute("INSERT INTO treatments (service_id, name, description, image_url, price_cents, active,"
                    " clinic_id) VALUES (?,?,?,?,?,?,?)", vals + (clinic_id,))
        flash("Behandeling opgeslagen.", "ok")
        return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#treatments")

    @app.route("/manage/<int:clinic_id>/doctors", methods=["POST"])
    def add_doctor(clinic_id):
        if not can_manage(clinic_id):
            abort(403)
        f = request.form
        existing = f.get("existing_slug", "").strip()
        if existing:
            d = query("SELECT * FROM doctors WHERE slug=?", (existing,), one=True)
            if not d:
                flash("Arts niet gevonden.", "error")
                return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#doctors")
            did = d["id"]
        else:
            name = f.get("name", "").strip()
            if not name:
                flash("Naam van de arts is verplicht.", "error")
                return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#doctors")
            did = execute("INSERT INTO doctors (name, slug, expertise, bio, big_number, created_at) "
                          "VALUES (?,?,?,?,?,?)", (name, unique_slug("doctors", name),
                                                   f.get("expertise", "").strip(), f.get("bio", "").strip(),
                                                   f.get("big_number", "").strip(), ts(utcnow())))
            for cert in [x.strip() for x in f.get("certificates", "").split(",") if x.strip()]:
                execute("INSERT INTO certificates (doctor_id, name) VALUES (?,?)", (did, cert))
        execute("INSERT OR IGNORE INTO doctor_clinics (doctor_id, clinic_id) VALUES (?,?)", (did, clinic_id))
        flash("Arts gekoppeld.", "ok")
        return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#doctors")

    @app.route("/manage/<int:clinic_id>/doctors/<int:did>/unlink", methods=["POST"])
    def unlink_doctor(clinic_id, did):
        if not can_manage(clinic_id):
            abort(403)
        execute("DELETE FROM doctor_clinics WHERE doctor_id=? AND clinic_id=?", (did, clinic_id))
        return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#doctors")

    @app.route("/manage/<int:clinic_id>/doctors/<int:did>/certificates", methods=["POST"])
    def add_certificate(clinic_id, did):
        if not can_manage(clinic_id) or not query(
                "SELECT 1 FROM doctor_clinics WHERE doctor_id=? AND clinic_id=?", (did, clinic_id), one=True):
            abort(403)
        name = request.form.get("name", "").strip()
        if name:
            execute("INSERT INTO certificates (doctor_id, name, year) VALUES (?,?,?)",
                    (did, name, request.form.get("year", type=int)))
        return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#doctors")

    @app.route("/manage/<int:clinic_id>/appointments/<int:aid>", methods=["POST"])
    def update_appointment(clinic_id, aid):
        if not can_manage(clinic_id):
            abort(403)
        appt = query("SELECT * FROM appointments WHERE id=? AND clinic_id=?", (aid, clinic_id), one=True)
        if not appt:
            abort(404)
        status = request.form.get("status")
        if status not in ("requested", "confirmed", "completed", "cancelled"):
            abort(400)
        when = request.form.get("appointment_at", "").strip().replace("T", " ") or appt["appointment_at"]
        if status in ("confirmed", "completed") and not when:
            flash("Vul datum/tijd van de afspraak in.", "error")
            return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#appointments")
        if when and len(when) == 16:
            when += ":00"
        if status == "cancelled":
            logic.cancel_appointment(appt)
        else:
            execute("UPDATE appointments SET status=?, appointment_at=? WHERE id=?", (status, when, aid))
            if status in ("confirmed", "completed"):
                logic.schedule_review_invite(aid)
        flash("Afspraak bijgewerkt.", "ok")
        return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#appointments")

    @app.route("/manage/<int:clinic_id>/reviews/<int:rid>/reply", methods=["POST"])
    def reply_review(clinic_id, rid):
        if not can_manage(clinic_id):
            abort(403)
        reply = request.form.get("reply", "").strip()[:2000]
        execute("UPDATE reviews SET clinic_reply=? WHERE id=? AND clinic_id=? AND status='approved'",
                (reply, rid, clinic_id))
        flash("Reactie opgeslagen.", "ok")
        return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#reviews")

    @app.route("/manage/<int:clinic_id>/slots", methods=["POST"])
    def add_slots(clinic_id):
        if not can_manage(clinic_id):
            abort(403)
        f = request.form
        start = f.get("start_at", "").strip().replace("T", " ")
        count = max(1, min(f.get("count", type=int) or 1, 20))
        duration = max(10, min(f.get("duration_min", type=int) or 30, 240))
        doctor_id = f.get("doctor_id", type=int)
        if doctor_id and not query("SELECT 1 FROM doctor_clinics WHERE doctor_id=? AND clinic_id=?",
                                   (doctor_id, clinic_id), one=True):
            doctor_id = None
        try:
            first = parse_ts(start)
        except ValueError:
            flash("Ongeldige starttijd.", "error")
            return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#slots")
        weeks = max(1, min(f.get("repeat_weeks", type=int) or 1, 12))  # recurring weekly availability
        added = skipped = 0
        starts = [first + timedelta(weeks=w, minutes=duration * i) for w in range(weeks) for i in range(count)]
        for start in starts:
            if logic.slot_overlaps(clinic_id, doctor_id, start, duration):
                skipped += 1
                continue
            execute("INSERT INTO slots (clinic_id, doctor_id, start_at, duration_min) VALUES (?,?,?,?)",
                    (clinic_id, doctor_id, ts(start), duration))
            added += 1
        flash(f"{added} tijdslot(en) toegevoegd" + (f", {skipped} overlappend overgeslagen." if skipped else "."),
              "ok")
        return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#slots")

    @app.route("/manage/<int:clinic_id>/slots/<int:sid>/delete", methods=["POST"])
    def delete_slot(clinic_id, sid):
        if not can_manage(clinic_id):
            abort(403)
        execute("DELETE FROM slots WHERE id=? AND clinic_id=? AND booked=0", (sid, clinic_id))
        return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#slots")

    # ============================================== DOCTOR ACCOUNTS =====
    def doctor_required(view):
        @functools.wraps(view)
        def wrapped(*a, **kw):
            if not g.doctor_account:
                return redirect(url_for("doctor_login"))
            return view(*a, **kw)
        return wrapped

    @app.route("/doctor-register", methods=["GET", "POST"])
    def doctor_register():
        if request.method == "POST":
            f = request.form
            name, email, pw = f.get("name", "").strip(), f.get("email", "").strip().lower(), f.get("password", "")
            if not name or not logic.valid_email(email) or len(pw) < 8:
                flash("Naam, geldig e-mailadres en wachtwoord (min. 8 tekens) zijn verplicht.", "error")
            elif query("SELECT 1 FROM doctors WHERE email=?", (email,), one=True):
                flash("Er bestaat al een arts-account met dit e-mailadres.", "error")
            else:
                did = execute("INSERT INTO doctors (name, slug, expertise, big_number, email, password_hash,"
                              " created_at) VALUES (?,?,?,?,?,?,?)",
                              (name, unique_slug("doctors", name), f.get("expertise", "").strip(),
                               f.get("big_number", "").strip(), email, generate_password_hash(pw), ts(utcnow())))
                send_verification(app, "doctor", did, email)
                session["doctor_id"] = did
                flash("Arts-account aangemaakt. Koppel je nu aan je kliniek(en).", "ok")
                return redirect(url_for("doctor_dashboard"))
        return render_template("doctor_register.html")

    @app.route("/doctor-login", methods=["GET", "POST"])
    def doctor_login():
        if request.method == "POST":
            row = query("SELECT * FROM doctors WHERE email=?",
                        (request.form.get("email", "").strip().lower(),), one=True)
            if row and row["password_hash"] and check_password_hash(row["password_hash"],
                                                                    request.form.get("password", "")):
                session["doctor_id"] = row["id"]
                return redirect(url_for("doctor_dashboard"))
            flash("Onjuiste inloggegevens.", "error")
        return render_template("auth.html", mode="doctor", title="Inloggen voor artsen")

    @app.route("/doctor-dashboard", methods=["GET", "POST"])
    @doctor_required
    def doctor_dashboard():
        d = g.doctor_account
        if request.method == "POST":
            f = request.form
            action = f.get("action")
            if action == "profile":
                execute("UPDATE doctors SET name=?, expertise=?, bio=?, big_number=? WHERE id=?",
                        (f.get("name", "").strip() or d["name"], f.get("expertise", "").strip(),
                         f.get("bio", "").strip(), f.get("big_number", "").strip(), d["id"]))
                flash("Profiel opgeslagen.", "ok")
            elif action == "add_cert" and f.get("name", "").strip():
                execute("INSERT INTO certificates (doctor_id, name, year) VALUES (?,?,?)",
                        (d["id"], f.get("name").strip(), f.get("year", type=int)))
            elif action == "del_cert":
                execute("DELETE FROM certificates WHERE id=? AND doctor_id=?", (f.get("cert_id", type=int), d["id"]))
            elif action == "request_link" and app.config["REQUIRE_EMAIL_VERIFICATION"] \
                    and not d["email_verified_at"]:
                flash("Bevestig eerst je e-mailadres voordat je een kliniek om koppeling vraagt.", "error")
            elif action == "request_link":
                cid = f.get("clinic_id", type=int)
                if cid and query("SELECT 1 FROM clinics WHERE id=?", (cid,), one=True) and not query(
                        "SELECT 1 FROM doctor_clinics WHERE doctor_id=? AND clinic_id=?", (d["id"], cid), one=True):
                    execute("INSERT OR IGNORE INTO doctor_link_requests (doctor_id, clinic_id, created_at) "
                            "VALUES (?,?,?)", (d["id"], cid, ts(utcnow())))
                    flash("Koppelverzoek verstuurd naar de kliniek.", "ok")
            elif action == "unlink":
                execute("DELETE FROM doctor_clinics WHERE doctor_id=? AND clinic_id=?",
                        (d["id"], f.get("clinic_id", type=int)))
            return redirect(url_for("doctor_dashboard"))
        linked = query("SELECT c.* FROM clinics c JOIN doctor_clinics dc ON dc.clinic_id=c.id WHERE dc.doctor_id=?",
                       (d["id"],))
        pending = query("SELECT c.* FROM clinics c JOIN doctor_link_requests r ON r.clinic_id=c.id "
                        "WHERE r.doctor_id=?", (d["id"],))
        certs = query("SELECT * FROM certificates WHERE doctor_id=? ORDER BY name", (d["id"],))
        clinics = query("SELECT id, name, city FROM clinics ORDER BY name")
        clicks = query("SELECT COUNT(*) n FROM clicks WHERE doctor_id=? AND cta='book'", (d["id"],), one=True)["n"]
        return render_template("doctor_dashboard.html", d=d, linked=linked, pending=pending, certs=certs,
                               clinics=clinics, book_clicks=clicks)

    @app.route("/manage/<int:clinic_id>/link-requests/<int:did>", methods=["POST"])
    def handle_link_request(clinic_id, did):
        if not can_manage(clinic_id):
            abort(403)
        if not query("SELECT 1 FROM doctor_link_requests WHERE doctor_id=? AND clinic_id=?",
                     (did, clinic_id), one=True):
            abort(404)
        if request.form.get("action") == "approve":
            execute("INSERT OR IGNORE INTO doctor_clinics (doctor_id, clinic_id) VALUES (?,?)", (did, clinic_id))
        execute("DELETE FROM doctor_link_requests WHERE doctor_id=? AND clinic_id=?", (did, clinic_id))
        return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#doctors")

    @app.route("/support", methods=["GET", "POST"])
    def support():
        clinic = g.clinic_account
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower() or (clinic["email"] if clinic else "")
            message = request.form.get("message", "").strip()
            if not logic.valid_email(email) or not message:
                flash("E-mailadres en bericht zijn verplicht.", "error")
            else:
                execute("INSERT INTO support_requests (clinic_id, email, subject, message, created_at) "
                        "VALUES (?,?,?,?,?)", (clinic["id"] if clinic else None, email,
                                               request.form.get("subject", "").strip(), message[:5000],
                                               ts(utcnow())))
                logic.send_mail(app.config["SUPPORT_EMAIL"], "Supportverzoek: " + request.form.get("subject", ""),
                                f"Van {email}: {message}")
                flash("Je bericht is naar support verstuurd.", "ok")
                return redirect(url_for("clinic_dashboard") if clinic else url_for("index"))
        return render_template("support.html", clinic=clinic)

    # ====================================================== ADMIN =======
    @app.route("/admin/login", methods=["GET", "POST"])
    def admin_login():
        if request.method == "POST":
            if secrets.compare_digest(request.form.get("password", ""), app.config["ADMIN_PASSWORD"]):
                session["admin"] = True
                nxt = request.args.get("next", "")
                return redirect(nxt if nxt.startswith("/admin") else url_for("admin_home"))
            flash("Onjuist wachtwoord.", "error")
        return render_template("auth.html", mode="admin", title="Admin login")

    @app.route("/admin")
    @admin_required
    def admin_home():
        clinics = query("SELECT * FROM clinics ORDER BY name")
        counts = {
            "pending_reviews": query("SELECT COUNT(*) n FROM reviews WHERE status='pending'", one=True)["n"],
            "due_jobs": query("SELECT COUNT(*) n FROM jobs WHERE status='pending' AND run_at<=?",
                              (ts(utcnow()),), one=True)["n"],
            "pending_jobs": query("SELECT COUNT(*) n FROM jobs WHERE status='pending'", one=True)["n"],
            "support": query("SELECT COUNT(*) n FROM support_requests WHERE status='open'", one=True)["n"],
            "users": query("SELECT COUNT(*) n FROM users", one=True)["n"],
        }
        return render_template("admin_home.html", clinics=clinics, counts=counts, tiers=logic.TIERS,
                               billing_status=logic.billing_status,
                               billable=logic.billable_customers, month=utcnow().strftime("%Y-%m"))

    @app.route("/admin/clinic/<int:clinic_id>", methods=["POST"])
    @admin_required
    def admin_update_clinic(clinic_id):
        tier = request.form.get("tier", type=int)
        billing = request.form.get("billing_model", "")
        err = logic.validate_tier(tier, billing)
        if err:
            flash(err, "error")
        else:
            until = request.form.get("featured_until", "").strip()
            if until and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", until):
                until = ""
            execute("UPDATE clinics SET tier=?, billing_model=?, featured=?, featured_until=? WHERE id=?",
                    (tier, billing, 1 if request.form.get("featured") else 0, until or None, clinic_id))
            flash("Kliniek bijgewerkt.", "ok")
        return redirect(url_for("admin_home"))

    @app.route("/admin/services", methods=["POST"])
    @admin_required
    def admin_add_service():
        name = request.form.get("name", "").strip()
        parent = request.form.get("parent_id", type=int)
        if name:
            execute("INSERT OR IGNORE INTO services (name, parent_id) VALUES (?,?)", (name, parent))
        return redirect(url_for("admin_home"))

    @app.route("/admin/reviews")
    @admin_required
    def admin_reviews():
        status = request.args.get("status", "pending")
        if status not in ("pending", "approved", "rejected"):
            status = "pending"
        rows = query("SELECT r.*, c.name clinic_name, d.name doctor_name FROM reviews r "
                     "JOIN clinics c ON c.id=r.clinic_id LEFT JOIN doctors d ON d.id=r.doctor_id "
                     "WHERE r.status=? ORDER BY (r.flags!='') DESC, r.created_at", (status,))
        return render_template("admin_reviews.html", rows=rows, status=status)

    @app.route("/admin/reviews/<int:rid>", methods=["POST"])
    @admin_required
    def admin_moderate(rid):
        action = request.form.get("action")
        if action not in ("approve", "reject"):
            abort(400)
        logic.moderate_review(rid, action == "approve", request.form.get("reason", "").strip())
        return redirect(url_for("admin_reviews"))

    @app.route("/admin/jobs", methods=["GET", "POST"])
    @admin_required
    def admin_jobs():
        if request.method == "POST":
            n = logic.run_due_jobs(app.config["BASE_URL"])
            flash(f"{n} job(s) verwerkt.", "ok")
            return redirect(url_for("admin_jobs"))
        jobs = query("SELECT * FROM jobs ORDER BY run_at DESC LIMIT 200")
        outbox = query("SELECT * FROM outbox ORDER BY id DESC LIMIT 100")
        support_rows = query("SELECT s.*, c.name clinic_name FROM support_requests s LEFT JOIN clinics c "
                             "ON c.id=s.clinic_id ORDER BY s.id DESC LIMIT 100")
        return render_template("admin_jobs.html", jobs=jobs, outbox=outbox, support_rows=support_rows,
                               now=ts(utcnow()))

    @app.route("/admin/support/<int:sid>/close", methods=["POST"])
    @admin_required
    def admin_close_support(sid):
        execute("UPDATE support_requests SET status='closed' WHERE id=?", (sid,))
        return redirect(url_for("admin_jobs"))

    @app.route("/admin/report")
    @admin_required
    def admin_report():
        days = request.args.get("days", type=int)
        days = days if days and days > 0 else None
        return render_template("admin_report.html", r=logic.conversion_report(days), days=days)

    @app.route("/admin/report/clicks.csv")
    @admin_required
    def admin_clicks_csv():
        import csv
        import io
        buf = io.StringIO()
        w = csv.writer(buf)
        cols = ["id", "created_at", "cta", "clinic_id", "doctor_id", "cookie_id", "utm_source", "utm_medium",
                "utm_campaign", "referrer", "page"]
        w.writerow(cols)
        for r in query("SELECT * FROM clicks ORDER BY id"):
            w.writerow([r[c] for c in cols])
        return app.response_class(buf.getvalue(), mimetype="text/csv",
                                  headers={"Content-Disposition": "attachment; filename=clicks.csv"})

    @app.route("/reviews/<int:rid>/report", methods=["POST"])
    def report_review(rid):
        reported = session.get("reported_reviews", [])
        row = query("SELECT r.id, c.slug FROM reviews r JOIN clinics c ON c.id=r.clinic_id WHERE r.id=?",
                    (rid,), one=True)
        if not row:
            abort(404)
        if rid not in reported:
            logic.report_review(rid)
            session["reported_reviews"] = (reported + [rid])[-200:]
        flash("Bedankt, we bekijken deze review.", "ok")
        return redirect(url_for("clinic_profile", slug=row["slug"]))

    @app.route("/admin/users")
    @admin_required
    def admin_users():
        return render_template("admin_users.html", users=query(
            "SELECT u.*, c.name clinic_name FROM users u LEFT JOIN clinics c ON c.id=u.source_clinic_id "
            "ORDER BY u.id DESC"))

    @app.context_processor
    def helpers():
        def track(cta, clinic=None, doctor=None, to=None):
            params = {}
            if clinic:
                params["clinic"] = clinic
            if doctor:
                params["doctor"] = doctor
            if to:
                params["to"] = to
            params["page"] = request.path
            return url_for("go", cta=cta) + "?" + urlencode(params)
        def csrf_field():
            return Markup(f'<input type="hidden" name="csrf_token" value="{csrf_token()}">')
        return {"track": track, "csrf_field": csrf_field, "is_featured": logic.is_featured}

    from .ph2 import register_ph2
    register_ph2(app)
    from .prod import register_prod
    register_prod(app)
    from .i18n import register_i18n
    register_i18n(app)

    @app.cli.command("run-jobs")
    def run_jobs_cmd():
        """Process due jobs (e.g. review invites). Run from cron."""
        print(logic.run_due_jobs(app.config["BASE_URL"]), "job(s) processed")

    @app.cli.command("seed")
    def seed_cmd():
        from .seed import seed
        seed(get_db())
        print("seeded")

    return app
