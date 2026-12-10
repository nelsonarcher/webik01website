"""Fictional demo data (no real people or clinics)."""
from datetime import datetime, timedelta, timezone

from werkzeug.security import generate_password_hash

SERVICES = {
    "Injectables": ["Botox", "Fillers", "Lipfillers"],
    "Huidbehandelingen": ["Peeling", "Microneedling", "Laserbehandeling"],
    "Lichaam": ["Liposuctie", "Cryolipolyse"],
}

CLINICS = [
    # name, city, tier, billing, featured, description
    ("Demo Kliniek Amstel", "Amsterdam", 1, "free", 0, "Gevestigde demokliniek voor injectables en huid."),
    ("Voorbeeld Huidcentrum", "Utrecht", 2, "subscription", 1, "Fictief huidcentrum met lasers en peelings."),
    ("Testkliniek Maas", "Rotterdam", 3, "pay_per_customer", 0, "Fictieve kliniek voor lichaamsbehandelingen."),
]


def seed(conn):
    if conn.execute("SELECT COUNT(*) FROM clinics").fetchone()[0]:
        return False
    sid = {}
    for cat, subs in SERVICES.items():
        cid = conn.execute("INSERT INTO services (name) VALUES (?)", (cat,)).lastrowid
        sid[cat] = cid
        for s in subs:
            sid[s] = conn.execute("INSERT INTO services (name, parent_id) VALUES (?,?)", (s, cid)).lastrowid
    pw = generate_password_hash("demo-password")
    clinic_ids = []
    for i, (name, city, tier, billing, featured, desc) in enumerate(CLINICS, 1):
        slug = name.lower().replace(" ", "-")
        cid = conn.execute(
            "INSERT INTO clinics (name, slug, city, description, tier, billing_model, featured, email,"
            " password_hash, website, email_verified_at) VALUES (?,?,?,?,?,?,?,?,?,?, datetime('now'))",
            (name, slug, city, desc, tier, billing, featured, f"kliniek{i}@example.com", pw,
             f"https://example.com/kliniek{i}")).lastrowid
        clinic_ids.append(cid)
    treatments = [
        (0, "Botox", "Botox voorhoofd", "Rimpelbehandeling voorhoofd.", 19900),
        (0, "Lipfillers", "Lipfiller 1ml", "Natuurlijk volume.", 29900),
        (0, "Peeling", "Chemische peeling", "Oppervlakkige peeling.", 12500),
        (1, "Laserbehandeling", "Laser pigmentvlekken", "Behandeling van pigment.", 24900),
        (1, "Microneedling", "Microneedling gezicht", "Collageenstimulatie.", 17500),
        (1, "Fillers", "Wangfiller", "Volume in de wangen.", None),
        (2, "Cryolipolyse", "Cryolipolyse buik", "Vet bevriezen.", 39900),
        (2, "Liposuctie", "Liposuctie heupen", "Na consult.", 250000),
    ]
    for ci, svc, name, desc, price in treatments:
        conn.execute("INSERT INTO treatments (clinic_id, service_id, name, description, image_url, price_cents)"
                     " VALUES (?,?,?,?,?,?)", (clinic_ids[ci], sid[svc], name, desc,
                                               "https://placehold.co/400x200?text=" + name.replace(" ", "+"), price))
    doctors = [
        ("Dr. A. Voorbeeld", "dr-a-voorbeeld", "Injectables", "00000000001", [0, 1], ["NVCG", "KNMG Cosmetisch arts"]),
        ("Dr. B. Demo", "dr-b-demo", "Huid en laser", "00000000002", [1], ["NVCG"]),
        ("Dr. C. Test", "dr-c-test", "Lichaamscontouren", "00000000003", [2], ["NVPC"]),
    ]
    for name, slug, exp, big, cl, certs in doctors:
        did = conn.execute("INSERT INTO doctors (name, slug, expertise, bio, big_number) VALUES (?,?,?,?,?)",
                           (name, slug, exp, "Fictieve demo-arts.", big)).lastrowid
        for ci in cl:
            conn.execute("INSERT INTO doctor_clinics (doctor_id, clinic_id) VALUES (?,?)", (did, clinic_ids[ci]))
        for cert in certs:
            conn.execute("INSERT INTO certificates (doctor_id, name, year) VALUES (?,?,?)", (did, cert, 2020))
    reviews = [(0, 5, "Heel tevreden over de behandeling en uitleg."),
               (0, 4, "Prettige kliniek, korte wachttijd."),
               (1, 4, "Goede laserbehandeling, resultaat zichtbaar.")]
    for i, (ci, rating, body) in enumerate(reviews):
        conn.execute("INSERT INTO reviews (clinic_id, email, rating, body, status) VALUES (?,?,?,?, 'approved')",
                     (clinic_ids[ci], f"reviewer{i}@example.com", rating, body))
    start = (datetime.now(timezone.utc) + timedelta(days=2)).replace(hour=9, minute=0, second=0, microsecond=0)
    for i in range(6):
        conn.execute("INSERT INTO slots (clinic_id, doctor_id, start_at, duration_min) VALUES (?,?,?,30)",
                     (clinic_ids[1], 2, (start + timedelta(minutes=30 * i)).strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    return True
