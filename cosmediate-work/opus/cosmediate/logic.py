"""Domain logic: tiers/billing, ranking, moderation heuristics, job queue,
review invites and conversion attribution. Kept free of request handling so it
can be unit-tested directly."""
import json
import math
import re
import secrets
from datetime import timedelta

from .db import execute, get_db, parse_ts, query, ts, utcnow

# ---------------------------------------------------------------- tiers ----

TIERS = {
    1: "Type 1 - gevestigde kliniek (gratis, tenzij booking wordt gebruikt)",
    2: "Type 2 - betaald (abonnement of per klant)",
    3: "Type 3 - betaald (abonnement of per klant)",
}
BILLING_MODELS = ("free", "subscription", "pay_per_customer")


def validate_tier(tier, billing_model):
    """Return an error string or None. Tier 1 is free; tier 2/3 must pay."""
    if tier not in TIERS:
        return "Ongeldig tier"
    if billing_model not in BILLING_MODELS:
        return "Ongeldig betaalmodel"
    if tier == 1 and billing_model != "free":
        return "Type 1 klinieken zijn gratis (betaalmodel 'free')"
    if tier in (2, 3) and billing_model == "free":
        return "Type 2/3 klinieken hebben een abonnement of betalen per klant"
    return None


def billing_status(clinic):
    """Human readable billing status (no real payments)."""
    if clinic["tier"] == 1:
        if clinic["uses_booking"]:
            return "billable: booking"
        return "free"
    return "billable: " + clinic["billing_model"]


def billable_customers(clinic, month=None):
    """Count billable customers in a month ('YYYY-MM'), no real invoicing.

    - tier 2/3 pay_per_customer: every appointment (request or booking) counts
    - tier 1 using booking: only bookings made via a slot count
    - subscription / free: 0 (flat fee or free)
    """
    month = month or utcnow().strftime("%Y-%m")
    if clinic["tier"] in (2, 3) and clinic["billing_model"] == "pay_per_customer":
        extra = ""
    elif clinic["tier"] == 1 and clinic["uses_booking"]:
        extra = " AND slot_id IS NOT NULL"
    else:
        return 0
    return query("SELECT COUNT(*) n FROM appointments WHERE clinic_id=? AND status!='cancelled'"
                 " AND substr(created_at,1,7)=?" + extra, (clinic["id"], month), one=True)["n"]


# -------------------------------------------------------------- ranking ----

PRIOR_MEAN = 3.5   # Bayesian prior rating
PRIOR_WEIGHT = 3   # number of virtual reviews
CLICK_WINDOW_DAYS = 30


def clinic_stats(clinic_id):
    row = query(
        "SELECT COUNT(*) n, AVG(rating) avg FROM reviews WHERE clinic_id=? AND status='approved'",
        (clinic_id,), one=True)
    since = ts(utcnow() - timedelta(days=CLICK_WINDOW_DAYS))
    # Click-fraud damping: one click per visitor (cookie) per day counts for ranking.
    clicks = query("SELECT COUNT(DISTINCT cookie_id || substr(created_at, 1, 10)) c FROM clicks "
                   "WHERE clinic_id=? AND created_at>=?", (clinic_id, since), one=True)["c"]
    return {"review_count": row["n"], "avg_rating": row["avg"], "clicks": clicks}


def rank_score(review_count, avg_rating, clicks):
    """Bayesian-averaged rating (0-5) plus a log-damped click popularity bonus."""
    total = (avg_rating or 0) * review_count
    bayes = (PRIOR_MEAN * PRIOR_WEIGHT + total) / (PRIOR_WEIGHT + review_count)
    return round(bayes + 0.5 * math.log1p(clicks), 4)


def is_featured(clinic):
    """Featured flag is active when set and the paid period (if any) has not ended."""
    if not clinic["featured"]:
        return False
    until = clinic["featured_until"]
    return not until or until[:10] >= utcnow().strftime("%Y-%m-%d")


def ranked_clinics(service_id=None, city=None, q=None):
    sql = "SELECT DISTINCT c.* FROM clinics c LEFT JOIN treatments t ON t.clinic_id=c.id AND t.active=1 " \
          "LEFT JOIN services s ON s.id=t.service_id WHERE 1=1"
    args = []
    if service_id:
        sql += " AND (s.id=? OR s.parent_id=?)"
        args += [service_id, service_id]
    if city:
        sql += " AND lower(c.city)=lower(?)"
        args.append(city)
    if q:
        sql += " AND (c.name LIKE ? OR t.name LIKE ? OR c.description LIKE ?)"
        args += ["%" + q + "%"] * 3
    result = []
    for c in query(sql, args):
        st = clinic_stats(c["id"])
        score = rank_score(st["review_count"], st["avg_rating"], st["clicks"])
        extra = query("SELECT MIN(price_cents) min_price, COUNT(*) n_treatments FROM treatments "
                      "WHERE clinic_id=? AND active=1", (c["id"],), one=True)
        free_slots = query("SELECT COUNT(*) n FROM slots WHERE clinic_id=? AND booked=0 AND start_at>=?",
                           (c["id"], ts(utcnow())), one=True)["n"]
        result.append({"clinic": c, "score": score, "min_price": extra["min_price"],
                       "n_treatments": extra["n_treatments"], "free_slots": free_slots, **st})
    # Paid featured clinics are pinned on top, then sorted by organic score.
    result.sort(key=lambda r: (-int(is_featured(r["clinic"])), -r["score"], r["clinic"]["name"]))
    return result


def ranked_doctors(q=None):
    """Doctors ranked with the same formula: approved reviews + 'book' clicks (30d)."""
    since = ts(utcnow() - timedelta(days=CLICK_WINDOW_DAYS))
    sql = ("SELECT d.*, (SELECT COUNT(*) FROM reviews r WHERE r.doctor_id=d.id AND r.status='approved') n,"
           " (SELECT AVG(rating) FROM reviews r WHERE r.doctor_id=d.id AND r.status='approved') avg,"
           " (SELECT COUNT(DISTINCT k.cookie_id || substr(k.created_at, 1, 10)) FROM clicks k"
           "  WHERE k.doctor_id=d.id AND k.cta='book' AND k.created_at>=?) clicks"
           " FROM doctors d WHERE EXISTS (SELECT 1 FROM doctor_clinics dc WHERE dc.doctor_id=d.id)")
    args = [since]
    if q:
        sql += " AND (d.name LIKE ? OR d.expertise LIKE ?)"
        args += ["%" + q + "%"] * 2
    out = [{"doctor": d, "review_count": d["n"], "avg_rating": d["avg"], "clicks": d["clicks"],
            "score": rank_score(d["n"], d["avg"], d["clicks"])} for d in query(sql, args)]
    out.sort(key=lambda r: (-r["score"], r["doctor"]["name"]))
    return out


# ----------------------------------------------------------- moderation ----

BANNED_WORDS = ("oplichter", "scam", "kanker", "klootzak", "fraud", "viagra", "casino")
DISPOSABLE_DOMAINS = ("mailinator.com", "10minutemail.com", "guerrillamail.com",
                      "trashmail.com", "yopmail.com", "tempmail.com")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def valid_email(email):
    return bool(email) and bool(EMAIL_RE.match(email)) and len(email) <= 254


def abuse_flags(clinic_id, email, rating, body, ip):
    """Return list of heuristic flags for a review submission."""
    flags = []
    text = (body or "").strip()
    low = text.lower()
    if re.search(r"https?://|www\.", low):
        flags.append("contains_link")
    if any(w in low for w in BANNED_WORDS):
        flags.append("banned_word")
    letters = [ch for ch in text if ch.isalpha()]
    if len(letters) >= 12 and sum(ch.isupper() for ch in letters) / len(letters) > 0.7:
        flags.append("shouting")
    if len(text) < 15:
        flags.append("too_short")
    if re.search(r"(.)\1{5,}", text):
        flags.append("repeated_chars")
    domain = email.rsplit("@", 1)[-1].lower() if "@" in email else ""
    if domain in DISPOSABLE_DOMAINS:
        flags.append("disposable_email")
    if query("SELECT 1 FROM reviews WHERE clinic_id=? AND lower(email)=lower(?) AND status!='rejected'",
             (clinic_id, email), one=True):
        flags.append("duplicate_email")
    since = ts(utcnow() - timedelta(hours=24))
    if ip and query("SELECT COUNT(*) c FROM reviews WHERE ip=? AND created_at>=?",
                    (ip, since), one=True)["c"] >= 3:
        flags.append("ip_burst")
    if rating in (1, 5) and len(text) < 30:
        flags.append("extreme_low_effort")
    return flags


HARD_REJECT = {"banned_word", "ip_burst"}


def submit_review(clinic_id, email, rating, body, ip="", doctor_id=None,
                  appointment_id=None, verified=False):
    flags = abuse_flags(clinic_id, email, rating, body, ip)
    status, reason, moderated = "pending", "", None
    if HARD_REJECT & set(flags) and not verified:
        status, reason, moderated = "rejected", "auto: " + ",".join(sorted(HARD_REJECT & set(flags))), ts(utcnow())
    rid = execute(
        "INSERT INTO reviews (clinic_id, doctor_id, appointment_id, email, rating, body, status, flags,"
        " verified, ip, reject_reason, created_at, moderated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (clinic_id, doctor_id, appointment_id, email.lower(), rating, body, status, ",".join(flags),
         1 if verified else 0, ip, reason, ts(utcnow()), moderated))
    return rid, status, flags


def moderate_review(review_id, approve, reason=""):
    execute("UPDATE reviews SET status=?, reject_reason=?, moderated_at=? WHERE id=?",
            ("approved" if approve else "rejected", "" if approve else reason, ts(utcnow()), review_id))


REPORT_THRESHOLD = 3


def report_review(review_id):
    """A visitor reports an approved review. After REPORT_THRESHOLD reports it is
    pulled back into the moderation queue. Returns the new status."""
    row = query("SELECT * FROM reviews WHERE id=?", (review_id,), one=True)
    if not row or row["status"] != "approved":
        return None
    count = row["report_count"] + 1
    status = row["status"]
    flags = row["flags"]
    if count >= REPORT_THRESHOLD:
        status = "pending"
        if "user_reports" not in flags.split(","):
            flags = ",".join(x for x in (flags, "user_reports") if x)
    execute("UPDATE reviews SET report_count=?, status=?, flags=? WHERE id=?", (count, status, flags, review_id))
    return status


# ------------------------------------------------------------ job queue ----

REVIEW_INVITE_DELAY = timedelta(days=14)


def enqueue(kind, payload, run_at):
    return execute("INSERT INTO jobs (kind, payload, run_at, created_at) VALUES (?,?,?,?)",
                   (kind, json.dumps(payload), ts(run_at), ts(utcnow())))


REMINDER_LEAD = timedelta(hours=24)


def _upsert_appointment_job(kind, appointment_id, run_at):
    existing = query("SELECT id FROM jobs WHERE kind=? AND status='pending' "
                     "AND json_extract(payload,'$.appointment_id')=?", (kind, appointment_id), one=True)
    if existing:
        execute("UPDATE jobs SET run_at=? WHERE id=?", (ts(run_at), existing["id"]))
        return existing["id"]
    return enqueue(kind, {"appointment_id": appointment_id}, run_at)


def schedule_review_invite(appointment_id):
    """Schedule the review invite 2 weeks after the appointment (idempotent), plus a
    reminder 24 h before the appointment when that is still in the future."""
    appt = query("SELECT * FROM appointments WHERE id=?", (appointment_id,), one=True)
    if not appt or not appt["appointment_at"]:
        return None
    when = parse_ts(appt["appointment_at"])
    job_id = _upsert_appointment_job("review_invite", appointment_id, when + REVIEW_INVITE_DELAY)
    if when - REMINDER_LEAD > utcnow() and appt["status"] != "completed":
        _upsert_appointment_job("appointment_reminder", appointment_id, when - REMINDER_LEAD)
    else:
        execute("UPDATE jobs SET status='cancelled' WHERE kind='appointment_reminder' AND status='pending' "
                "AND json_extract(payload,'$.appointment_id')=?", (appointment_id,))
    return job_id


def cancel_review_invite(appointment_id):
    """Cancel all pending jobs (invite + reminder) for an appointment."""
    execute("UPDATE jobs SET status='cancelled' WHERE kind IN ('review_invite', 'appointment_reminder') "
            "AND status='pending' AND json_extract(payload,'$.appointment_id')=?", (appointment_id,))


def send_mail(to, subject, body):
    """Fake mail transport: writes to the outbox table."""
    return execute("INSERT INTO outbox (to_email, subject, body, created_at) VALUES (?,?,?,?)",
                   (to, subject, body, ts(utcnow())))


def _job_review_invite(payload, base_url):
    appt = query("SELECT a.*, c.name clinic_name FROM appointments a JOIN clinics c ON c.id=a.clinic_id "
                 "WHERE a.id=?", (payload["appointment_id"],), one=True)
    if not appt:
        raise ValueError("appointment not found")
    if appt["status"] == "cancelled":
        return "skipped: cancelled"
    token = secrets.token_urlsafe(16)
    execute("INSERT INTO review_invites (appointment_id, token, created_at) VALUES (?,?,?)",
            (appt["id"], token, ts(utcnow())))
    send_mail(appt["email"], f"Hoe was je behandeling bij {appt['clinic_name']}?",
              f"Laat een review achter: {base_url}/review/invite/{token}")
    return "sent"


def _job_appointment_reminder(payload, base_url):
    appt = query("SELECT a.*, c.name clinic_name FROM appointments a JOIN clinics c ON c.id=a.clinic_id "
                 "WHERE a.id=?", (payload["appointment_id"],), one=True)
    if not appt:
        raise ValueError("appointment not found")
    if appt["status"] not in ("confirmed",):
        return "skipped"
    link = f" Beheren: {base_url}/appointment/{appt['manage_token']}" if appt["manage_token"] else ""
    send_mail(appt["email"], f"Herinnering: afspraak bij {appt['clinic_name']}",
              f"Je afspraak is op {appt['appointment_at'][:16]}.{link}")
    return "sent"


JOB_HANDLERS = {"review_invite": _job_review_invite, "appointment_reminder": _job_appointment_reminder}


PERIODIC_HOOKS = []  # extra callables(base_url) run after the job queue (e.g. repeat reminders)


def run_due_jobs(base_url="http://localhost:5000"):
    now = ts(utcnow())
    done = 0
    for job in query("SELECT * FROM jobs WHERE status='pending' AND run_at<=? ORDER BY run_at", (now,)):
        handler = JOB_HANDLERS.get(job["kind"])
        try:
            if not handler:
                raise ValueError("unknown job kind " + job["kind"])
            handler(json.loads(job["payload"]), base_url)
            execute("UPDATE jobs SET status='done', processed_at=? WHERE id=?", (now, job["id"]))
            done += 1
        except Exception as exc:  # noqa: BLE001 - record failure, keep going
            execute("UPDATE jobs SET status='failed', error=?, processed_at=? WHERE id=?",
                    (str(exc), now, job["id"]))
    for hook in PERIODIC_HOOKS:
        done += hook(base_url)
    return done


# ------------------------------------------------------------ tracking -----

def record_click(cta, clinic_id, doctor_id, cookie_id, attribution, page=""):
    return execute(
        "INSERT INTO clicks (cta, clinic_id, doctor_id, cookie_id, utm_source, utm_medium, utm_campaign,"
        " referrer, page, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (cta, clinic_id, doctor_id, cookie_id, attribution.get("utm_source", ""),
         attribution.get("utm_medium", ""), attribution.get("utm_campaign", ""),
         attribution.get("referrer", ""), page, ts(utcnow())))


def source_label(utm_source, referrer):
    if utm_source:
        return utm_source
    if referrer:
        m = re.match(r"https?://([^/]+)", referrer)
        return "ref:" + (m.group(1) if m else referrer)
    return "direct"


def conversion_report(days=None):
    """Clicks by CTA / source / clinic / doctor. A visitor (cookie id) counts as
    converted when the same cookie later submitted an appointment request/booking.
    `days` limits the window (None = all time)."""
    db = get_db()
    since = ts(utcnow() - timedelta(days=days)) if days else "0000"
    by_cta = db.execute("SELECT cta, COUNT(*) n, COUNT(DISTINCT NULLIF(cookie_id, '')) visitors FROM clicks "
                        "WHERE created_at>=? GROUP BY cta ORDER BY n DESC", (since,)).fetchall()
    rows = db.execute("SELECT utm_source, referrer, cookie_id FROM clicks WHERE created_at>=?", (since,)).fetchall()
    converted = {r["cookie_id"] for r in db.execute(
        "SELECT DISTINCT cookie_id FROM appointments WHERE cookie_id IS NOT NULL AND cookie_id!='' "
        "AND created_at>=?", (since,))}
    by_source = {}
    for r in rows:
        label = source_label(r["utm_source"], r["referrer"])
        entry = by_source.setdefault(label, {"clicks": 0, "visitors": set()})
        entry["clicks"] += 1
        if r["cookie_id"]:  # anonymous (no-consent) clicks count as clicks, not visitors
            entry["visitors"].add(r["cookie_id"])
    sources = []
    for label, e in by_source.items():
        conv = len(e["visitors"] & converted)
        sources.append({"source": label, "clicks": e["clicks"], "visitors": len(e["visitors"]),
                        "conversions": conv,
                        "rate": round(100.0 * conv / len(e["visitors"]), 1) if e["visitors"] else 0})
    sources.sort(key=lambda s: -s["clicks"])
    by_clinic = db.execute(
        "SELECT c.id, c.name, COUNT(k.id) clicks, "
        " (SELECT COUNT(*) FROM appointments a WHERE a.clinic_id=c.id AND a.created_at>=?) appointments "
        "FROM clinics c LEFT JOIN clicks k ON k.clinic_id=c.id AND k.created_at>=? "
        "GROUP BY c.id ORDER BY clicks DESC", (since, since)).fetchall()
    by_doctor = db.execute(
        "SELECT d.id, d.name, COUNT(k.id) clicks FROM doctors d JOIN clicks k ON k.doctor_id=d.id "
        "AND k.cta='book' AND k.created_at>=? GROUP BY d.id ORDER BY clicks DESC", (since,)).fetchall()
    total_clicks = sum(s["clicks"] for s in sources)
    return {"by_cta": by_cta, "by_source": sources, "by_clinic": by_clinic, "by_doctor": by_doctor,
            "total_clicks": total_clicks, "converted_visitors": len(converted)}


# ------------------------------------------------------------- booking -----

CANCEL_CUTOFF = timedelta(hours=24)


def slot_overlaps(clinic_id, doctor_id, start, duration_min):
    """True if a slot for the same clinic+doctor (or clinic-wide when no doctor)
    overlaps [start, start+duration)."""
    end = start + timedelta(minutes=duration_min)
    row = query("SELECT 1 FROM slots WHERE clinic_id=? AND doctor_id IS ? AND start_at < ? "
                "AND datetime(start_at, '+' || duration_min || ' minutes') > ?",
                (clinic_id, doctor_id, ts(end), ts(start)), one=True)
    return bool(row)


def cancel_appointment(appt, by_customer=False):
    """Cancel an appointment, free its slot and cancel the review invite.
    Customers cannot cancel within CANCEL_CUTOFF of the appointment."""
    if appt["status"] == "cancelled":
        return "already"
    if by_customer and appt["appointment_at"] and parse_ts(appt["appointment_at"]) - utcnow() < CANCEL_CUTOFF:
        return "too_late"
    execute("UPDATE appointments SET status='cancelled' WHERE id=?", (appt["id"],))
    if appt["slot_id"]:
        execute("UPDATE slots SET booked=0 WHERE id=?", (appt["slot_id"],))
    cancel_review_invite(appt["id"])
    from .payments import void_commission
    void_commission(appt["id"])
    return "cancelled"


def book_slot(slot_id, name, email, phone="", treatment_id=None, user_id=None, cookie_id=None,
              base_url="http://localhost:5000"):
    """Atomically book a free slot; returns appointment id or None if taken."""
    db = get_db()
    cur = db.execute("UPDATE slots SET booked=1 WHERE id=? AND booked=0", (slot_id,))
    if cur.rowcount != 1:
        db.rollback()
        return None
    slot = db.execute("SELECT * FROM slots WHERE id=?", (slot_id,)).fetchone()
    token = secrets.token_urlsafe(16)
    cur = db.execute(
        "INSERT INTO appointments (clinic_id, treatment_id, doctor_id, slot_id, user_id, name, email, phone,"
        " status, appointment_at, cookie_id, manage_token, created_at)"
        " VALUES (?,?,?,?,?,?,?,?, 'confirmed', ?,?,?,?)",
        (slot["clinic_id"], treatment_id, slot["doctor_id"], slot_id, user_id, name, email.lower(), phone,
         slot["start_at"], cookie_id, token, ts(utcnow())))
    db.execute("UPDATE clinics SET uses_booking=1 WHERE id=?", (slot["clinic_id"],))
    db.commit()
    appt_id = cur.lastrowid
    schedule_review_invite(appt_id)
    from .payments import record_commission
    record_commission(appt_id)
    clinic = query("SELECT * FROM clinics WHERE id=?", (slot["clinic_id"],), one=True)
    send_mail(email.lower(), f"Bevestiging afspraak bij {clinic['name']}",
              f"Je afspraak is op {slot['start_at'][:16]}. Annuleren (tot 24 uur vooraf): "
              f"{base_url}/appointment/{token}")
    send_mail(clinic["email"], "Nieuwe boeking via Cosmediate", f"{name} heeft {slot['start_at'][:16]} geboekt.")
    return appt_id


def upsert_user(email, source, clinic_id=None, name="", opt_in=False):
    email = email.strip().lower()
    row = query("SELECT * FROM users WHERE email=?", (email,), one=True)
    if row:
        return row["id"], False
    uid = execute("INSERT INTO users (email, name, source, source_clinic_id, marketing_opt_in, created_at)"
                  " VALUES (?,?,?,?,?,?)", (email, name, source, clinic_id, 1 if opt_in else 0, ts(utcnow())))
    return uid, True
