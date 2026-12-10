"""Production-readiness: email verification, image uploads, health check and
production config validation."""
import os
import secrets
from datetime import timedelta

from flask import abort, flash, g, jsonify, redirect, request, send_from_directory, url_for

from . import logic
from .db import execute, get_db, query, ts, utcnow

VERIFY_TABLES = {"user": "users", "clinic": "clinics", "doctor": "doctors"}
VERIFY_TTL = timedelta(days=3)
# endpoints that need a verified customer account when verification is required
VERIFIED_ONLY = {"clinic_review", "book_slot", "repeat_subscribe"}

ALLOWED_IMAGE_TYPES = {  # extension -> magic byte prefixes
    "png": (b"\x89PNG\r\n\x1a\n",),
    "jpg": (b"\xff\xd8\xff",),
    "jpeg": (b"\xff\xd8\xff",),
    "gif": (b"GIF87a", b"GIF89a"),
    "webp": (b"RIFF",),
}
DEFAULT_SECRET = "dev-secret-change-me"


class UploadError(ValueError):
    pass


def send_verification(app, kind, account_id, email):
    if not app.config["REQUIRE_EMAIL_VERIFICATION"]:
        return None  # verification switched off (dev/tests): nothing to send
    token = secrets.token_urlsafe(24)
    execute("INSERT INTO email_verifications (token, kind, account_id, expires_at) VALUES (?,?,?,?)",
            (token, kind, account_id, ts(utcnow() + VERIFY_TTL)))
    logic.send_mail(email, "Bevestig je e-mailadres",
                    f"Bevestig je e-mailadres voor Cosmediate: {app.config['BASE_URL']}/verify/{token}")
    return token


def save_upload(app, file_storage, prefix):
    """Validate type (extension + magic bytes) and size; store under a random name.
    Returns the public URL path (/uploads/<name>)."""
    name = (file_storage.filename or "").lower()
    ext = name.rsplit(".", 1)[-1] if "." in name else ""
    if ext not in ALLOWED_IMAGE_TYPES:
        raise UploadError("Alleen PNG, JPG, GIF of WEBP afbeeldingen zijn toegestaan.")
    data = file_storage.read(app.config["MAX_UPLOAD_BYTES"] + 1)
    if len(data) > app.config["MAX_UPLOAD_BYTES"]:
        raise UploadError(f"Afbeelding is te groot (max {app.config['MAX_UPLOAD_BYTES'] // 1024} KB).")
    if not data or not any(data.startswith(m) for m in ALLOWED_IMAGE_TYPES[ext]) or \
            (ext == "webp" and data[8:12] != b"WEBP"):
        raise UploadError("Bestand is geen geldige afbeelding.")
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    fname = f"{prefix}-{secrets.token_hex(8)}.{'jpg' if ext == 'jpeg' else ext}"
    with open(os.path.join(app.config["UPLOAD_FOLDER"], fname), "wb") as fh:
        fh.write(data)
    return f"/uploads/{fname}"


def production_problems(config):
    """Return a list of config problems that must be fixed before running in production."""
    problems = []
    if config.get("SECRET_KEY") in (None, "", DEFAULT_SECRET) or len(config.get("SECRET_KEY", "")) < 32:
        problems.append("COSMEDIATE_SECRET must be set to a random value of at least 32 characters")
    if config.get("ADMIN_PASSWORD") in (None, "", "admin") or len(config.get("ADMIN_PASSWORD", "")) < 12:
        problems.append("COSMEDIATE_ADMIN_PASSWORD must be set (min. 12 chars, not 'admin')")
    if not config.get("SESSION_COOKIE_SECURE"):
        problems.append("SESSION_COOKIE_SECURE must be enabled (HTTPS)")
    if not config.get("CSRF_ENABLED"):
        problems.append("CSRF protection must be enabled")
    if config.get("PAYMENT_PROVIDER") == "mollie" and not config.get("MOLLIE_API_KEY"):
        problems.append("COSMEDIATE_MOLLIE_KEY is required when PAYMENT_PROVIDER=mollie")
    if not str(config.get("BASE_URL", "")).startswith("https://"):
        problems.append("COSMEDIATE_BASE_URL must be an https:// URL")
    return problems


AGE_GATED = {"appointment_request", "clinic_review", "book_slot", "review_invite"}


def register_prod(app):
    logic.PERIODIC_HOOKS.append(purge_expired_data)

    @app.before_request
    def require_age_confirmation():
        """18+ only for requests, bookings and reviews (checkbox `age_18`)."""
        if (app.config["REQUIRE_AGE_CONFIRMATION"] and request.method == "POST"
                and request.endpoint in AGE_GATED and request.form.get("age_18") != "1"):
            flash("Bevestig dat je 18 jaar of ouder bent.", "error")
            return redirect(request.path if request.endpoint != "appointment_request"
                            else request.path.rsplit("/", 1)[0] + "#request")
        return None
    @app.before_request
    def require_verified_customer():
        if not (app.config["REQUIRE_EMAIL_VERIFICATION"] and request.method == "POST"
                and request.endpoint in VERIFIED_ONLY):
            return None
        if not g.user:
            flash("Log in met een geverifieerd account om dit te doen.", "error")
            return redirect(url_for("login"))
        if not g.user["email_verified_at"]:
            flash("Bevestig eerst je e-mailadres (zie je mail) om dit te doen.", "error")
            return redirect(url_for("account"))
        return None

    @app.route("/verify/<token>")
    def verify_email(token):
        row = query("SELECT * FROM email_verifications WHERE token=? AND used=0 AND expires_at>=?",
                    (token, ts(utcnow())), one=True)
        if not row:
            flash("Deze bevestigingslink is ongeldig of verlopen.", "error")
            return redirect(url_for("index"))
        execute(f"UPDATE {VERIFY_TABLES[row['kind']]} SET email_verified_at=? WHERE id=?",
                (ts(utcnow()), row["account_id"]))
        execute("UPDATE email_verifications SET used=1 WHERE token=?", (token,))
        flash("Je e-mailadres is bevestigd.", "ok")
        return redirect(url_for("index"))

    @app.route("/verify/resend", methods=["POST"])
    def resend_verification():
        for kind, acc in (("user", g.user), ("clinic", g.clinic_account), ("doctor", g.doctor_account)):
            if acc and not acc["email_verified_at"]:
                send_verification(app, kind, acc["id"], acc["email"])
        flash("Nieuwe bevestigingsmail verstuurd.", "ok")
        return redirect(request.referrer if (request.referrer or "").startswith(app.config["BASE_URL"])
                        else url_for("index"))

    @app.route("/uploads/<path:name>")
    def uploads(name):
        if "/" in name or name.startswith("."):
            abort(404)
        resp = send_from_directory(app.config["UPLOAD_FOLDER"], name)
        resp.headers["X-Content-Type-Options"] = "nosniff"
        return resp

    @app.route("/manage/<int:clinic_id>/logo", methods=["POST"])
    def clinic_logo(clinic_id):
        if not (g.is_admin or (g.clinic_account and g.clinic_account["id"] == clinic_id)):
            abort(403)
        f = request.files.get("logo_file")
        url = request.form.get("logo_url", "").strip()
        try:
            if f and f.filename:
                url = save_upload(app, f, f"logo{clinic_id}")
            elif url and not url.startswith(("https://", "http://")):
                raise UploadError("Logo moet een http(s) URL of een upload zijn.")
        except UploadError as exc:
            flash(str(exc), "error")
            return redirect(url_for("manage_clinic", clinic_id=clinic_id))
        execute("UPDATE clinics SET logo_url=? WHERE id=?", (url, clinic_id))
        flash("Logo opgeslagen.", "ok")
        return redirect(url_for("manage_clinic", clinic_id=clinic_id))

    @app.route("/healthz")
    def healthz():
        try:
            get_db().execute("SELECT 1").fetchone()
            return jsonify(status="ok", db="ok"), 200
        except Exception:  # noqa: BLE001
            return jsonify(status="error", db="unavailable"), 503

    @app.errorhandler(413)
    def too_large(_e):
        return "Upload te groot", 413


RETENTION = {  # data type -> days (AVG/GDPR retention proposal; confirm with DPO)
    "review_ip": 183, "clicks": 396, "page_views": 396, "email_only_leads": 365, "outbox": 183,
}


def purge_expired_data(_base_url=None):
    """Retention purge, run with the periodic jobs. Returns 0 (housekeeping is not counted as jobs)."""
    now = utcnow()

    def cutoff(key):
        return ts(now - timedelta(days=RETENTION[key]))
    execute("UPDATE reviews SET ip='' WHERE ip!='' AND created_at<?", (cutoff("review_ip"),))
    execute("DELETE FROM clicks WHERE created_at<?", (cutoff("clicks"),))
    execute("DELETE FROM page_views WHERE created_at<?", (cutoff("page_views"),))
    execute("DELETE FROM outbox WHERE created_at<?", (cutoff("outbox"),))
    execute("DELETE FROM users WHERE password_hash IS NULL AND created_at<? AND id NOT IN "
            "(SELECT user_id FROM appointments WHERE user_id IS NOT NULL) AND id NOT IN "
            "(SELECT user_id FROM user_subscriptions)", (cutoff("email_only_leads"),))
    return 0
