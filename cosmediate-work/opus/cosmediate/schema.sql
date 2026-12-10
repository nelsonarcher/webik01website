-- Cosmediate Phase 1 MVP schema (SQLite)

CREATE TABLE IF NOT EXISTS clinics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    city TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    -- Tier 1 = established clinic (free unless it uses booking)
    -- Tier 2/3 = paid: subscription or pay-per-customer
    tier INTEGER NOT NULL DEFAULT 1 CHECK (tier IN (1, 2, 3)),
    billing_model TEXT NOT NULL DEFAULT 'free'
        CHECK (billing_model IN ('free', 'subscription', 'pay_per_customer')),
    uses_booking INTEGER NOT NULL DEFAULT 0,
    featured INTEGER NOT NULL DEFAULT 0,          -- paid "featured" placement
    featured_until TEXT,
    analytics_addon INTEGER NOT NULL DEFAULT 0,   -- paid analytics upsell (PH2)
    email_verified_at TEXT,
    logo_url TEXT NOT NULL DEFAULT '',                          -- optional end of paid period (NULL = open-ended)
    email TEXT NOT NULL UNIQUE,                   -- clinic account login
    password_hash TEXT,
    website TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Extra clinic team members (the clinic's own email/password is the owner login)
CREATE TABLE IF NOT EXISTS clinic_users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clinic_id INTEGER NOT NULL REFERENCES clinics(id) ON DELETE CASCADE,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'staff' CHECK (role IN ('admin', 'staff')),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Services: top-level categories (parent_id NULL) and sub-services
CREATE TABLE IF NOT EXISTS services (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    parent_id INTEGER REFERENCES services(id),
    UNIQUE (name, parent_id)
);

-- A clinic's concrete treatment offering
CREATE TABLE IF NOT EXISTS treatments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clinic_id INTEGER NOT NULL REFERENCES clinics(id) ON DELETE CASCADE,
    service_id INTEGER REFERENCES services(id),
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    image_url TEXT NOT NULL DEFAULT '',
    price_cents INTEGER,
    active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS doctors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    expertise TEXT NOT NULL DEFAULT '',
    bio TEXT NOT NULL DEFAULT '',
    big_number TEXT NOT NULL DEFAULT '',
    email TEXT,                  -- set when the doctor has an own account
    email_verified_at TEXT,
    password_hash TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_doctor_email ON doctors(email);

-- Doctor-initiated request to be linked to a clinic (clinic approves)
CREATE TABLE IF NOT EXISTS doctor_link_requests (
    doctor_id INTEGER NOT NULL REFERENCES doctors(id) ON DELETE CASCADE,
    clinic_id INTEGER NOT NULL REFERENCES clinics(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (doctor_id, clinic_id)
);

CREATE TABLE IF NOT EXISTS doctor_clinics (
    doctor_id INTEGER NOT NULL REFERENCES doctors(id) ON DELETE CASCADE,
    clinic_id INTEGER NOT NULL REFERENCES clinics(id) ON DELETE CASCADE,
    PRIMARY KEY (doctor_id, clinic_id)
);

CREATE TABLE IF NOT EXISTS certificates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id INTEGER NOT NULL REFERENCES doctors(id) ON DELETE CASCADE,
    name TEXT NOT NULL,          -- e.g. NVCG, BIG, KNMG cosmetisch arts
    year INTEGER
);

-- Customers: either just an email capture or a full registration (password)
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL DEFAULT '',
    password_hash TEXT,
    source TEXT NOT NULL DEFAULT 'register',      -- register | clinic_capture | review | appointment
    source_clinic_id INTEGER REFERENCES clinics(id),
    marketing_opt_in INTEGER NOT NULL DEFAULT 0,
    email_verified_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Bookable time slots (Booking Platform)
CREATE TABLE IF NOT EXISTS slots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clinic_id INTEGER NOT NULL REFERENCES clinics(id) ON DELETE CASCADE,
    doctor_id INTEGER REFERENCES doctors(id),
    start_at TEXT NOT NULL,
    duration_min INTEGER NOT NULL DEFAULT 30,
    booked INTEGER NOT NULL DEFAULT 0
);

-- Appointment requests (demand side) and bookings
CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clinic_id INTEGER NOT NULL REFERENCES clinics(id),
    treatment_id INTEGER REFERENCES treatments(id),
    doctor_id INTEGER REFERENCES doctors(id),
    slot_id INTEGER REFERENCES slots(id),
    user_id INTEGER REFERENCES users(id),
    name TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    preferred_date TEXT NOT NULL DEFAULT '',
    message TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'requested'
        CHECK (status IN ('requested', 'confirmed', 'completed', 'cancelled')),
    appointment_at TEXT,
    cookie_id TEXT,
    manage_token TEXT,           -- secret link for the customer to cancel
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clinic_id INTEGER NOT NULL REFERENCES clinics(id),
    doctor_id INTEGER REFERENCES doctors(id),
    appointment_id INTEGER REFERENCES appointments(id),
    email TEXT NOT NULL,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    body TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'rejected')),
    flags TEXT NOT NULL DEFAULT '',     -- comma separated abuse heuristics hits
    verified INTEGER NOT NULL DEFAULT 0, -- came via invite token
    report_count INTEGER NOT NULL DEFAULT 0, -- "report abuse" clicks by visitors
    clinic_reply TEXT NOT NULL DEFAULT '',     -- public right of reply by the clinic
    ip TEXT NOT NULL DEFAULT '',
    reject_reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    moderated_at TEXT
);

CREATE TABLE IF NOT EXISTS review_invites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    appointment_id INTEGER NOT NULL REFERENCES appointments(id),
    token TEXT NOT NULL UNIQUE,
    used INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Generic job queue (e.g. review invite 14 days after appointment)
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    payload TEXT NOT NULL DEFAULT '{}',
    run_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'done', 'failed', 'cancelled')),
    error TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    processed_at TEXT
);

-- Fake outgoing mail (no real email is sent)
CREATE TABLE IF NOT EXISTS outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    to_email TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS support_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clinic_id INTEGER REFERENCES clinics(id),
    email TEXT NOT NULL,
    subject TEXT NOT NULL DEFAULT '',
    message TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- CTA click tracking / conversion detection
CREATE TABLE IF NOT EXISTS clicks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cta TEXT NOT NULL,                  -- book | request | website | phone ...
    clinic_id INTEGER REFERENCES clinics(id),
    doctor_id INTEGER REFERENCES doctors(id),
    cookie_id TEXT NOT NULL DEFAULT '',
    utm_source TEXT NOT NULL DEFAULT '',
    utm_medium TEXT NOT NULL DEFAULT '',
    utm_campaign TEXT NOT NULL DEFAULT '',
    referrer TEXT NOT NULL DEFAULT '',
    page TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_clicks_clinic ON clicks(clinic_id);
CREATE INDEX IF NOT EXISTS idx_clicks_cookie ON clicks(cookie_id);
CREATE INDEX IF NOT EXISTS idx_reviews_clinic ON reviews(clinic_id, status);
CREATE INDEX IF NOT EXISTS idx_jobs_due ON jobs(status, run_at);

-- Failed login attempts (brute-force throttling)
CREATE TABLE IF NOT EXISTS login_failures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_login_failures ON login_failures(key, created_at);

-- Password reset tokens for users / clinics / doctors
CREATE TABLE IF NOT EXISTS password_resets (
    token TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('user', 'clinic', 'doctor')),
    account_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL,
    used INTEGER NOT NULL DEFAULT 0
);

-- ===================== Phase 2 =====================
-- Clinic profile views (analytics)
CREATE TABLE IF NOT EXISTS page_views (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clinic_id INTEGER NOT NULL REFERENCES clinics(id) ON DELETE CASCADE,
    cookie_id TEXT NOT NULL DEFAULT '',
    utm_source TEXT NOT NULL DEFAULT '',
    referrer TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_views_clinic ON page_views(clinic_id, created_at);

-- Payments through a provider abstraction (fake or Mollie)
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider TEXT NOT NULL,
    provider_ref TEXT UNIQUE,
    clinic_id INTEGER REFERENCES clinics(id),
    user_id INTEGER REFERENCES users(id),
    kind TEXT NOT NULL CHECK (kind IN ('subscription', 'featured', 'analytics', 'commission', 'user_subscription')),
    amount_cents INTEGER NOT NULL,
    currency TEXT NOT NULL DEFAULT 'EUR',
    description TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'paid', 'failed', 'canceled', 'expired')),
    metadata TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    paid_at TEXT
);

-- State kept by the fake provider (stands in for the PSP's own database)
CREATE TABLE IF NOT EXISTS fake_provider_payments (
    ref TEXT PRIMARY KEY,
    status TEXT NOT NULL DEFAULT 'open'
);

CREATE TABLE IF NOT EXISTS clinic_subscriptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clinic_id INTEGER NOT NULL REFERENCES clinics(id),
    plan TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'active', 'canceled')),
    started_at TEXT,
    current_period_end TEXT,
    created_at TEXT NOT NULL
);

-- Commission per booking made through the platform
CREATE TABLE IF NOT EXISTS commissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    appointment_id INTEGER NOT NULL UNIQUE REFERENCES appointments(id),
    clinic_id INTEGER NOT NULL REFERENCES clinics(id),
    amount_cents INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'invoiced', 'paid', 'void')),
    payment_id INTEGER REFERENCES payments(id),
    created_at TEXT NOT NULL
);

-- Customer subscription for repeat treatments (e.g. botox every 16 weeks)
CREATE TABLE IF NOT EXISTS user_subscriptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    clinic_id INTEGER NOT NULL REFERENCES clinics(id),
    treatment_id INTEGER NOT NULL REFERENCES treatments(id),
    interval_weeks INTEGER NOT NULL CHECK (interval_weeks BETWEEN 1 AND 104),
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'paused', 'canceled')),
    next_due_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- Email verification tokens (users / clinics / doctors)
CREATE TABLE IF NOT EXISTS email_verifications (
    token TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('user', 'clinic', 'doctor')),
    account_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL,
    used INTEGER NOT NULL DEFAULT 0
);
