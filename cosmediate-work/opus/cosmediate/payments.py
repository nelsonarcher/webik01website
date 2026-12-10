"""Payment abstraction (PH2). Providers implement create_payment / get_status.

- FakeProvider: no network; the "checkout" is a local page where you click
  pay/fail, and its state lives in `fake_provider_payments`.
- MollieProvider: adapter skeleton building Mollie v2 API requests. It never
  performs network calls itself: a `transport(method, url, json, headers)`
  callable must be injected (tests inject a stub). No keys are in this repo.

Webhooks follow the Mollie pattern: the provider POSTs only `id=<ref>`, and we
fetch the authoritative status from the provider before applying side effects.
"""
import json
import secrets
from datetime import timedelta

from .db import execute, parse_ts, query, ts, utcnow

PRODUCTS = {
    # kind: (amount_cents, description)
    "subscription": (4900, "Cosmediate abonnement (maand)"),
    "featured": (9900, "Uitgelichte plaatsing (30 dagen)"),
    "analytics": (1900, "Analytics add-on"),
}
COMMISSION_CENTS = 1500  # per booking made through the platform
FEATURED_DAYS = 30
SUBSCRIPTION_DAYS = 30

MOLLIE_STATUS_MAP = {"open": "open", "pending": "open", "authorized": "open", "paid": "paid",
                     "failed": "failed", "canceled": "canceled", "expired": "expired"}


class PaymentProvider:
    name = "base"

    def create_payment(self, amount_cents, description, redirect_url, webhook_url, metadata):
        """Return (provider_ref, checkout_url)."""
        raise NotImplementedError

    def get_status(self, provider_ref):
        """Return one of open/paid/failed/canceled/expired."""
        raise NotImplementedError


class FakeProvider(PaymentProvider):
    name = "fake"

    def __init__(self, base_url):
        self.base_url = base_url

    def create_payment(self, amount_cents, description, redirect_url, webhook_url, metadata):
        ref = "tr_fake_" + secrets.token_hex(6)
        execute("INSERT INTO fake_provider_payments (ref, status) VALUES (?, 'open')", (ref,))
        return ref, f"/payments/fake-checkout/{ref}"

    def get_status(self, provider_ref):
        row = query("SELECT status FROM fake_provider_payments WHERE ref=?", (provider_ref,), one=True)
        if not row:
            raise LookupError("unknown payment")
        return row["status"]

    @staticmethod
    def set_status(provider_ref, status):
        execute("UPDATE fake_provider_payments SET status=? WHERE ref=?", (status, provider_ref))


class MollieProvider(PaymentProvider):
    """Skeleton adapter for https://api.mollie.com/v2 (no real calls here)."""
    name = "mollie"
    API = "https://api.mollie.com/v2"

    def __init__(self, api_key, transport=None):
        if not api_key:
            raise ValueError("Mollie API key missing (set COSMEDIATE_MOLLIE_KEY)")
        self.api_key = api_key
        self.transport = transport

    def _call(self, method, path, payload=None):
        if self.transport is None:
            raise RuntimeError("No HTTP transport configured for Mollie (prototype: no real API calls)")
        return self.transport(method, self.API + path, payload,
                              {"Authorization": f"Bearer {self.api_key}"})

    @staticmethod
    def build_payment_payload(amount_cents, description, redirect_url, webhook_url, metadata):
        return {"amount": {"currency": "EUR", "value": f"{amount_cents / 100:.2f}"},
                "description": description[:255], "redirectUrl": redirect_url,
                "webhookUrl": webhook_url, "metadata": metadata}

    def create_payment(self, amount_cents, description, redirect_url, webhook_url, metadata):
        data = self._call("POST", "/payments", self.build_payment_payload(
            amount_cents, description, redirect_url, webhook_url, metadata))
        return data["id"], data["_links"]["checkout"]["href"]

    def get_status(self, provider_ref):
        data = self._call("GET", f"/payments/{provider_ref}")
        return MOLLIE_STATUS_MAP.get(data["status"], "open")


def get_provider(app):
    name = app.config.get("PAYMENT_PROVIDER", "fake")
    if name == "mollie":
        return MollieProvider(app.config.get("MOLLIE_API_KEY"), app.config.get("MOLLIE_TRANSPORT"))
    return FakeProvider(app.config["BASE_URL"])


def start_payment(app, kind, amount_cents, description, clinic_id=None, user_id=None, metadata=None):
    """Create a local payment record + provider payment. Returns (payment_id, checkout_url)."""
    provider = get_provider(app)
    metadata = metadata or {}
    pid = execute("INSERT INTO payments (provider, clinic_id, user_id, kind, amount_cents, description, metadata,"
                  " created_at) VALUES (?,?,?,?,?,?,?,?)",
                  (provider.name, clinic_id, user_id, kind, amount_cents, description, json.dumps(metadata),
                   ts(utcnow())))
    base = app.config["BASE_URL"]
    ref, url = provider.create_payment(amount_cents, description, f"{base}/payments/{pid}/return",
                                       f"{base}/payments/webhook", {"payment_id": pid, **metadata})
    execute("UPDATE payments SET provider_ref=? WHERE id=?", (ref, pid))
    return pid, url


def handle_webhook(app, provider_ref):
    """Fetch status from provider and apply side effects once. Returns new status or None."""
    pay = query("SELECT * FROM payments WHERE provider_ref=?", (provider_ref,), one=True)
    if not pay:
        return None
    status = get_provider(app).get_status(provider_ref)
    if status == pay["status"]:
        return status  # idempotent: repeated webhooks do nothing
    if pay["status"] == "paid":
        return "paid"  # never downgrade a paid payment
    execute("UPDATE payments SET status=?, paid_at=? WHERE id=?",
            (status, ts(utcnow()) if status == "paid" else None, pay["id"]))
    if status == "paid":
        _fulfil(pay)
    elif status in ("failed", "canceled", "expired") and pay["kind"] == "commission":
        execute("UPDATE commissions SET status='pending', payment_id=NULL WHERE payment_id=?", (pay["id"],))
    return status


def _extend(current, days):
    now = utcnow()
    start = parse_ts(current) if current and parse_ts(current) > now else now
    return ts(start + timedelta(days=days))


def _fulfil(pay):
    cid = pay["clinic_id"]
    if pay["kind"] == "featured":
        c = query("SELECT featured, featured_until FROM clinics WHERE id=?", (cid,), one=True)
        until = _extend(c["featured_until"] if c["featured"] else None, FEATURED_DAYS)
        execute("UPDATE clinics SET featured=1, featured_until=? WHERE id=?", (until[:10], cid))
    elif pay["kind"] == "analytics":
        execute("UPDATE clinics SET analytics_addon=1 WHERE id=?", (cid,))
    elif pay["kind"] == "subscription":
        sub = query("SELECT * FROM clinic_subscriptions WHERE clinic_id=? AND status!='canceled' "
                    "ORDER BY id DESC", (cid,), one=True)
        if sub:
            execute("UPDATE clinic_subscriptions SET status='active', started_at=COALESCE(started_at, ?),"
                    " current_period_end=? WHERE id=?",
                    (ts(utcnow()), _extend(sub["current_period_end"], SUBSCRIPTION_DAYS), sub["id"]))
        else:
            execute("INSERT INTO clinic_subscriptions (clinic_id, plan, amount_cents, status, started_at,"
                    " current_period_end, created_at) VALUES (?,?,?, 'active', ?,?,?)",
                    (cid, "monthly", pay["amount_cents"], ts(utcnow()), _extend(None, SUBSCRIPTION_DAYS),
                     ts(utcnow())))
        execute("UPDATE clinics SET billing_model='subscription', tier=CASE WHEN tier=1 THEN 2 ELSE tier END "
                "WHERE id=?", (cid,))
    elif pay["kind"] == "commission":
        execute("UPDATE commissions SET status='paid' WHERE payment_id=?", (pay["id"],))


def record_commission(appointment_id):
    """Booking commission record (idempotent per appointment)."""
    appt = query("SELECT * FROM appointments WHERE id=?", (appointment_id,), one=True)
    if not appt:
        return None
    execute("INSERT OR IGNORE INTO commissions (appointment_id, clinic_id, amount_cents, created_at) "
            "VALUES (?,?,?,?)", (appointment_id, appt["clinic_id"], COMMISSION_CENTS, ts(utcnow())))
    return query("SELECT id FROM commissions WHERE appointment_id=?", (appointment_id,), one=True)["id"]


def void_commission(appointment_id):
    execute("UPDATE commissions SET status='void' WHERE appointment_id=? AND status='pending'", (appointment_id,))


def invoice_commissions(app, clinic_id):
    """Bundle pending commissions of a clinic into one payment. Returns (payment_id, url) or None."""
    rows = query("SELECT * FROM commissions WHERE clinic_id=? AND status='pending'", (clinic_id,))
    if not rows:
        return None
    total = sum(r["amount_cents"] for r in rows)
    pid, url = start_payment(app, "commission", total, f"Boekingscommissie ({len(rows)} boekingen)",
                             clinic_id=clinic_id)
    for r in rows:
        execute("UPDATE commissions SET status='invoiced', payment_id=? WHERE id=?", (pid, r["id"]))
    return pid, url


def run_subscription_renewals(app, base_url):
    """For active clinic subscriptions whose period ended, open one renewal payment
    and mail the checkout link. (With Mollie this would be a recurring payment on a
    mandate; the fake provider needs a manual checkout.) Unpaid for 14 days -> canceled."""
    now = utcnow()
    n = 0
    for sub in query("SELECT s.*, c.email FROM clinic_subscriptions s JOIN clinics c ON c.id=s.clinic_id "
                     "WHERE s.status='active' AND s.current_period_end<=?", (ts(now),)):
        period = sub["current_period_end"]
        if parse_ts(period) + timedelta(days=14) <= now:
            execute("UPDATE clinic_subscriptions SET status='canceled' WHERE id=?", (sub["id"],))
            execute("UPDATE clinics SET billing_model='pay_per_customer' WHERE id=? AND billing_model='subscription'",
                    (sub["clinic_id"],))
            n += 1
            continue
        if query("SELECT 1 FROM payments WHERE kind='subscription' AND clinic_id=? "
                 "AND json_extract(metadata,'$.renews')=?", (sub["clinic_id"], period), one=True):
            continue
        _, url = start_payment(app, "subscription", sub["amount_cents"], "Verlenging Cosmediate abonnement",
                               clinic_id=sub["clinic_id"], metadata={"renews": period})
        full = url if url.startswith("http") else base_url + url
        from .logic import send_mail
        send_mail(sub["email"], "Je Cosmediate abonnement verlengen", f"Betaal de verlenging: {full}")
        n += 1
    return n


def cancel_subscription(clinic_id):
    execute("UPDATE clinic_subscriptions SET status='canceled' WHERE clinic_id=? AND status!='canceled'",
            (clinic_id,))
