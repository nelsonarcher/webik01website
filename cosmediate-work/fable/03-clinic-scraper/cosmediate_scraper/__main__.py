"""Command line: python -m cosmediate_scraper <command>

  discover --out seeds.csv                       build a seed list from OpenStreetMap
  discover-kvk --out seeds_kvk.csv               seed list from the KVK APIs (needs KVK_API_KEY; paid per profile)
  run --seeds seeds.csv --out clinics.csv        crawl sites and detect booking systems
  detect page.html [--url https://clinic.nl/]    fingerprint one saved HTML file (offline)
  report clinics.csv                             booking-system market share table
  evaluate clinics.csv truth.csv                 compare detections with a hand-made truth file (website,booking_system)
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import sys

from . import fingerprints as fp
from .crawl import OUTPUT_FIELDS, crawl_site
from .fetcher import DEFAULT_DELAY, USER_AGENT, PoliteFetcher
from .sources import fetch_osm_seeds, load_seeds_csv

HARD_SITE_LIMIT = 2000


def cmd_discover(args) -> int:
    seeds = fetch_osm_seeds(args.user_agent)
    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(seeds[0].as_dict()) if seeds else ["name", "website"])
        writer.writeheader()
        for s in seeds:
            writer.writerow(s.as_dict())
    with_site = sum(1 for s in seeds if s.website)
    print(f"{len(seeds)} seeds written to {args.out} ({with_site} with a website)")
    return 0


def cmd_discover_kvk(args) -> int:
    from .sources_kvk import KvkClient, discover

    seeds, profiles = discover(KvkClient(), max_profiles=args.max_profiles)
    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        fields = ["name", "website", "city", "street", "postcode", "phone", "source",
                  "kvk_number", "employees", "registered", "sbi_codes", "non_mailing"]
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        by_kvk = {p["kvk_number"]: p for p in profiles}
        for s in seeds:
            p = by_kvk.get(s.source.removeprefix("kvk:"), {})
            writer.writerow({**s.as_dict(), "kvk_number": p.get("kvk_number", ""),
                             "employees": p.get("employees", ""), "registered": p.get("registered", ""),
                             "sbi_codes": ";".join(p.get("sbi_codes", [])),
                             "non_mailing": p.get("non_mailing", "")})
    print(f"{len(seeds)} seeds written to {args.out}")
    return 0


def cmd_run(args) -> int:
    seeds = load_seeds_csv(args.seeds)[: min(args.max_sites, HARD_SITE_LIMIT)]
    fetcher = PoliteFetcher(user_agent=args.user_agent, delay=args.delay)
    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()
        for i, seed in enumerate(seeds, 1):
            row = crawl_site(seed, fetcher, max_pages=args.max_pages)
            writer.writerow(row)
            fh.flush()
            print(f"[{i}/{len(seeds)}] {seed.website or seed.name}: {row['status']} -> {row['booking_system']}",
                  file=sys.stderr)
    return 0


def cmd_detect(args) -> int:
    with open(args.html, encoding="utf-8", errors="replace") as fh:
        html = fh.read()
    detections = fp.detect(html, args.url)
    signals = fp.extract_signals(html, args.url)
    print(json.dumps({"detections": [d.as_dict() for d in detections],
                      "summary": fp.summarise(detections, signals.contact_channels)}, indent=2))
    return 0


def cmd_report(args) -> int:
    with open(args.csv, newline="", encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r.get("status") == "ok"]
    counts = collections.Counter(r["booking_system"] for r in rows)
    print(f"{len(rows)} sites crawled successfully")
    for system, n in counts.most_common():
        print(f"{system:28s} {n:5d}  {100 * n / max(len(rows), 1):5.1f}%")
    return 0


def evaluate(rows: list[dict], truth: list[dict]) -> dict:
    """Compare detected systems with a truth list. Sites are matched on website host."""
    from .sources import normalise_website, site_key

    expected = {site_key(normalise_website(t["website"])): t["booking_system"].strip() for t in truth}
    per_system: dict[str, dict[str, int]] = collections.defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    mismatches, compared = [], 0
    for r in rows:
        key = site_key(normalise_website(r.get("website", "")))
        if key not in expected or r.get("status") != "ok":
            continue
        compared += 1
        want, got = expected[key], r["booking_system"]
        if want == got:
            per_system[want]["tp"] += 1
        else:
            per_system[want]["fn"] += 1
            per_system[got]["fp"] += 1
            mismatches.append({"website": r["website"], "expected": want, "detected": got,
                               "evidence": r.get("booking_evidence", "")})
    correct = sum(v["tp"] for v in per_system.values())
    return {"compared": compared, "correct": correct,
            "accuracy": round(correct / compared, 3) if compared else None,
            "per_system": dict(per_system), "mismatches": mismatches}


def cmd_evaluate(args) -> int:
    with open(args.csv, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    with open(args.truth, newline="", encoding="utf-8") as fh:
        truth = list(csv.DictReader(fh))
    result = evaluate(rows, truth)
    print(json.dumps(result, indent=2))
    return 0 if result["compared"] and not result["mismatches"] else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cosmediate_scraper", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--user-agent", default=USER_AGENT)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("discover")
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_discover)

    p = sub.add_parser("discover-kvk")
    p.add_argument("--out", required=True)
    p.add_argument("--max-profiles", type=int, default=500)
    p.set_defaults(func=cmd_discover_kvk)

    p = sub.add_parser("run")
    p.add_argument("--seeds", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--max-sites", type=int, default=20)
    p.add_argument("--max-pages", type=int, default=4)
    p.add_argument("--delay", type=float, default=DEFAULT_DELAY)
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("detect")
    p.add_argument("html")
    p.add_argument("--url", default="")
    p.set_defaults(func=cmd_detect)

    p = sub.add_parser("report")
    p.add_argument("csv")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("evaluate")
    p.add_argument("csv")
    p.add_argument("truth")
    p.set_defaults(func=cmd_evaluate)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
