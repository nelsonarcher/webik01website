"""Phase 2 features: clinic comparison, analytics upsell, payments (fake/Mollie)
and customer subscriptions for repeat treatments."""
import re
from datetime import timedelta

from flask import abort, flash, g, redirect, render_template, request, url_for

from . import logic, payments
from .db import execute, parse_ts, query, ts, utcnow

ANALYTICS_PERIODS = (7, 30, 90)


# ------------------------------------------------------------ comparison --
def clinic_comparison(clinic):
    cid = clinic["id"]
    st = logic.clinic_stats(cid)
    services = query("SELECT DISTINCT COALESCE(p.name, s.name) cat FROM treatments t JOIN services s ON s.id=t.service_id "
                     "LEFT JOIN services p ON p.id=s.parent_id WHERE t.clinic_id=? AND t.active=1 ORDER BY cat", (cid,))
    subs = query("SELECT DISTINCT s.name FROM treatments t JOIN services s ON s.id=t.service_id "
                 "WHERE t.clinic_id=? AND t.active=1 AND s.parent_id IS NOT NULL ORDER BY s.name", (cid,))
    price = query("SELECT MIN(price_cents) lo, MAX(price_cents) hi, COUNT(*) n FROM treatments "
                  "WHERE clinic_id=? AND active=1", (cid,), one=True)
    doctors = query("SELECT d.* FROM doctors d JOIN doctor_clinics dc ON dc.doctor_id=d.id WHERE dc.clinic_id=? "
                    "ORDER BY d.name", (cid,))
    certs = sorted({r["name"] for r in query(
        "SELECT DISTINCT ce.name FROM certificates ce JOIN doctor_clinics dc ON dc.doctor_id=ce.doctor_id "
        "WHERE dc.clinic_id=?", (cid,))})
    return {"clinic": clinic, "services": [r["cat"] for r in services], "subs": [r["name"] for r in subs],
            "price_lo": price["lo"], "price_hi": price["hi"], "n_treatments": price["n"],
            "avg_rating": st["avg_rating"], "review_count": st["review_count"],
            "doctors": doctors, "certs": certs, "featured": logic.is_featured(clinic)}


# ------------------------------------------------------------- analytics --
def analytics_allowed(clinic):
    return clinic["tier"] in (2, 3) or bool(clinic["analytics_addon"])


def clinic_analytics(clinic_id, days=30):
    since = ts(utcnow() - timedelta(days=days))
    v = query("SELECT COUNT(*) n, COUNT(DISTINCT NULLIF(cookie_id,'')) u FROM page_views "
              "WHERE clinic_id=? AND created_at>=?", (clinic_id, since), one=True)
    clicks = query("SELECT cta, COUNT(*) n FROM clicks WHERE clinic_id=? AND created_at>=? GROUP BY cta "
                   "ORDER BY n DESC", (clinic_id, since))
    appts = query("SELECT COUNT(*) n, SUM(slot_id IS NOT NULL) booked FROM appointments "
                  "WHERE clinic_id=? AND created_at>=? AND status!='cancelled'", (clinic_id, since), one=True)
    popular = query("SELECT t.name, COUNT(a.id) n FROM treatments t JOIN appointments a ON a.treatment_id=t.id "
                    "WHERE t.clinic_id=? AND a.created_at>=? GROUP BY t.id ORDER BY n DESC LIMIT 10",
                    (clinic_id, since))
    src = {}
    for r in query("SELECT utm_source, referrer FROM page_views WHERE clinic_id=? AND created_at>=?",
                   (clinic_id, since)):
        label = logic.source_label(r["utm_source"], r["referrer"])
        src[label] = src.get(label, 0) + 1
    sources = sorted(src.items(), key=lambda kv: -kv[1])
    daily = query("SELECT substr(created_at,1,10) day, COUNT(*) n FROM page_views WHERE clinic_id=? "
                  "AND created_at>=? GROUP BY day ORDER BY day", (clinic_id, since))
    ranked = [r["clinic"]["id"] for r in logic.ranked_clinics()]
    position = ranked.index(clinic_id) + 1 if clinic_id in ranked else None
    repeat = query("SELECT t.name, COUNT(us.id) n FROM user_subscriptions us JOIN treatments t ON t.id=us.treatment_id "
                   "WHERE us.clinic_id=? AND us.status='active' GROUP BY t.id ORDER BY n DESC", (clinic_id,))
    conversions = appts["n"] or 0
    visitors = v["u"] or 0
    return {"days": days, "views": v["n"], "visitors": visitors, "clicks": clicks,
            "total_clicks": sum(c["n"] for c in clicks), "conversions": conversions,
            "bookings": appts["booked"] or 0,
            "conversion_rate": round(100.0 * conversions / visitors, 1) if visitors else 0.0,
            "popular": popular, "sources": sources, "daily": daily,
            "rank_position": position, "rank_total": len(ranked), "repeat": repeat}


# --------------------------------------------------------- repeat subs ----
def run_repeat_reminders(base_url):
    """Send a reminder for each due repeat-treatment subscription and roll it forward."""
    now = utcnow()
    n = 0
    for s in query("SELECT us.*, u.email, t.name treatment, c.name clinic_name, c.slug FROM user_subscriptions us "
                   "JOIN users u ON u.id=us.user_id JOIN treatments t ON t.id=us.treatment_id "
                   "JOIN clinics c ON c.id=us.clinic_id WHERE us.status='active' AND us.next_due_at<=?", (ts(now),)):
        logic.send_mail(s["email"], f"Tijd voor je volgende {s['treatment']}",
                        f"Plan je volgende behandeling bij {s['clinic_name']}: {base_url}/clinic/{s['slug']}#slots")
        nxt = parse_ts(s["next_due_at"])
        while nxt <= now:
            nxt += timedelta(weeks=s["interval_weeks"])
        execute("UPDATE user_subscriptions SET next_due_at=? WHERE id=?", (ts(nxt), s["id"]))
        n += 1
    return n


def register_ph2(app):
    logic.PERIODIC_HOOKS.append(run_repeat_reminders)
    logic.PERIODIC_HOOKS.append(lambda base_url: payments.run_subscription_renewals(app, base_url))

    def can_manage(clinic_id):
        return g.is_admin or (g.clinic_account and g.clinic_account["id"] == clinic_id)

    def clinic_or_404(clinic_id):
        c = query("SELECT * FROM clinics WHERE id=?", (clinic_id,), one=True)
        if not c:
            abort(404)
        return c

    # ---- 1205154509100538 Compare Clinics ----
    @app.route("/compare")
    def compare():
        ids = [int(x) for x in request.args.getlist("c") if x.isdigit()][:2]
        all_clinics = query("SELECT id, name, city FROM clinics ORDER BY name")
        if len(ids) != 2 or ids[0] == ids[1]:
            if request.args.getlist("c"):
                flash("Kies precies 2 verschillende klinieken om te vergelijken.", "error")
            return render_template("compare.html", cols=None, all_clinics=all_clinics, ids=ids)
        clinics = [query("SELECT * FROM clinics WHERE id=?", (i,), one=True) for i in ids]
        if not all(clinics):
            abort(404)
        return render_template("compare.html", cols=[clinic_comparison(c) for c in clinics],
                               all_clinics=all_clinics, ids=ids)

    # ---- 1205154256420907 Analytics upsell ----
    @app.route("/manage/<int:clinic_id>/analytics")
    def clinic_analytics_view(clinic_id):
        if not can_manage(clinic_id):
            abort(403)
        c = clinic_or_404(clinic_id)
        if not (g.is_admin or analytics_allowed(c)):
            return render_template("analytics_upsell.html", c=c, price=payments.PRODUCTS["analytics"][0]), 402
        days = request.args.get("days", type=int)
        days = days if days in ANALYTICS_PERIODS else 30
        return render_template("analytics.html", c=c, a=clinic_analytics(clinic_id, days),
                               periods=ANALYTICS_PERIODS)

    @app.route("/manage/<int:clinic_id>/analytics.csv")
    def clinic_analytics_csv(clinic_id):
        if not can_manage(clinic_id):
            abort(403)
        c = clinic_or_404(clinic_id)
        if not (g.is_admin or analytics_allowed(c)):
            return "Analytics vereist type 2/3 of de analytics add-on", 402
        days = request.args.get("days", type=int)
        a = clinic_analytics(clinic_id, days if days in ANALYTICS_PERIODS else 30)
        lines = ["metric,value", f"views,{a['views']}", f"visitors,{a['visitors']}",
                 f"clicks,{a['total_clicks']}", f"conversions,{a['conversions']}",
                 f"conversion_rate_pct,{a['conversion_rate']}"]
        lines += [f"views_{d['day']},{d['n']}" for d in a["daily"]]
        return app.response_class("\n".join(lines) + "\n", mimetype="text/csv",
                                  headers={"Content-Disposition": "attachment; filename=analytics.csv"})

    # ---- 1205154325034096 Payments (Mollie / fake) ----
    @app.route("/manage/<int:clinic_id>/buy/<product>", methods=["POST"])
    def buy_product(clinic_id, product):
        if not can_manage(clinic_id):
            abort(403)
        clinic_or_404(clinic_id)
        if product not in payments.PRODUCTS:
            abort(404)
        amount, desc = payments.PRODUCTS[product]
        _, url = payments.start_payment(app, product, amount, desc, clinic_id=clinic_id)
        return redirect(url)

    @app.route("/manage/<int:clinic_id>/subscription/cancel", methods=["POST"])
    def cancel_clinic_subscription(clinic_id):
        if not can_manage(clinic_id):
            abort(403)
        payments.cancel_subscription(clinic_id)
        flash("Abonnement opgezegd; het loopt af aan het einde van de periode.", "ok")
        return redirect(url_for("manage_clinic", clinic_id=clinic_id) + "#billing")

    @app.route("/payments/fake-checkout/<ref>", methods=["GET", "POST"])
    def fake_checkout(ref):
        if app.config.get("PAYMENT_PROVIDER", "fake") != "fake":
            abort(404)
        pay = query("SELECT * FROM payments WHERE provider_ref=?", (ref,), one=True)
        if not pay:
            abort(404)
        if request.method == "POST":
            outcome = request.form.get("outcome")
            if outcome not in ("paid", "failed", "canceled"):
                abort(400)
            payments.FakeProvider.set_status(ref, outcome)
            payments.handle_webhook(app, ref)  # the fake PSP "calls" our webhook
            return redirect(url_for("payment_return", pid=pay["id"]))
        return render_template("fake_checkout.html", pay=pay)

    @app.route("/payments/webhook", methods=["POST"])
    def payments_webhook():
        ref = request.form.get("id", "")
        if not re.fullmatch(r"[A-Za-z0-9_]{3,64}", ref):
            return "bad id", 400
        try:
            status = payments.handle_webhook(app, ref)
        except LookupError:
            status = None
        if status is None:
            return "unknown payment", 404
        return "ok", 200

    @app.route("/payments/<int:pid>/return")
    def payment_return(pid):
        pay = query("SELECT * FROM payments WHERE id=?", (pid,), one=True)
        if not pay:
            abort(404)
        if pay["status"] == "paid":
            flash("Betaling ontvangen. Bedankt!", "ok")
        elif pay["status"] == "open":
            flash("Betaling wordt verwerkt.", "ok")
        else:
            flash(f"Betaling niet gelukt ({pay['status']}).", "error")
        if pay["clinic_id"] and can_manage(pay["clinic_id"]):
            return redirect(url_for("manage_clinic", clinic_id=pay["clinic_id"]) + "#billing")
        return redirect(url_for("index"))

    @app.route("/admin/payments", methods=["GET", "POST"])
    def admin_payments():
        if not g.is_admin:
            return redirect(url_for("admin_login", next=request.path))
        if request.method == "POST":
            res = payments.invoice_commissions(app, request.form.get("clinic_id", type=int))
            flash("Commissiefactuur aangemaakt." if res else "Geen openstaande commissies.", "ok")
            return redirect(url_for("admin_payments"))
        rows = query("SELECT p.*, c.name clinic_name FROM payments p LEFT JOIN clinics c ON c.id=p.clinic_id "
                     "ORDER BY p.id DESC LIMIT 200")
        comm = query("SELECT c.id, c.name, SUM(k.status='pending') pending_n, "
                     "SUM(CASE WHEN k.status='pending' THEN k.amount_cents ELSE 0 END) pending_cents, "
                     "SUM(k.status='paid') paid_n FROM clinics c JOIN commissions k ON k.clinic_id=c.id "
                     "GROUP BY c.id ORDER BY c.name")
        subs = query("SELECT s.*, c.name clinic_name FROM clinic_subscriptions s JOIN clinics c ON c.id=s.clinic_id "
                     "ORDER BY s.id DESC")
        return render_template("admin_payments.html", rows=rows, comm=comm, subs=subs)

    # ---- 1205162330668016 Repeat-treatment subscriptions ----
    @app.route("/clinic/<slug>/repeat", methods=["POST"])
    def repeat_subscribe(slug):
        c = query("SELECT * FROM clinics WHERE slug=?", (slug,), one=True)
        if not c:
            abort(404)
        if not g.user:
            flash("Log in of maak een account aan om een herhaalabonnement te starten.", "error")
            return redirect(url_for("login"))
        tid = request.form.get("treatment_id", type=int)
        weeks = request.form.get("interval_weeks", type=int)
        if not tid or not query("SELECT 1 FROM treatments WHERE id=? AND clinic_id=? AND active=1",
                                (tid, c["id"]), one=True) or not weeks or not 1 <= weeks <= 104:
            flash("Kies een behandeling en een interval (1-104 weken).", "error")
            return redirect(url_for("clinic_profile", slug=slug))
        execute("INSERT INTO user_subscriptions (user_id, clinic_id, treatment_id, interval_weeks, next_due_at,"
                " created_at) VALUES (?,?,?,?,?,?)",
                (g.user["id"], c["id"], tid, weeks, ts(utcnow() + timedelta(weeks=weeks)), ts(utcnow())))
        flash(f"Herhaalabonnement gestart: we herinneren je elke {weeks} weken.", "ok")
        return redirect(url_for("repeat_list"))

    @app.route("/account/repeat", methods=["GET", "POST"])
    def repeat_list():
        if not g.user:
            return redirect(url_for("login"))
        if request.method == "POST":
            action = request.form.get("action")
            if action in ("pause", "resume", "cancel"):
                status = {"pause": "paused", "resume": "active", "cancel": "canceled"}[action]
                execute("UPDATE user_subscriptions SET status=? WHERE id=? AND user_id=?",
                        (status, request.form.get("sub_id", type=int), g.user["id"]))
            return redirect(url_for("repeat_list"))
        subs = query("SELECT us.*, t.name treatment, c.name clinic_name, c.slug FROM user_subscriptions us "
                     "JOIN treatments t ON t.id=us.treatment_id JOIN clinics c ON c.id=us.clinic_id "
                     "WHERE us.user_id=? ORDER BY us.id DESC", (g.user["id"],))
        return render_template("repeat.html", subs=subs)

    @app.context_processor
    def ph2_helpers():
        def clinic_subscription(cid):
            return query("SELECT * FROM clinic_subscriptions WHERE clinic_id=? ORDER BY id DESC", (cid,), one=True)
        return {"analytics_allowed": analytics_allowed, "products": payments.PRODUCTS,
                "clinic_subscription": clinic_subscription}
