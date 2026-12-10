# Cosmediate ticket work (research, strategy, ops)

Produced 2026-12-10 for the "Cosmediate" Asana project. Start with `STATUS.md`: it lists every ticket,
what is done, what remains and the decisions the team must take.

| # | Asana ticket | Deliverable |
|---|---|---|
| 1 | 1205154323826004 Research current booking platforms | `01-booking-platforms-research.md`, `01b-vendor-api-inquiry-drafts.md`, `01c-own-booking-module-v1-spec.md`, `01d-positioning-vs-direct-competitors.md` |
| 2 | 1205173279346186 Research pricing strategy | `02-pricing-strategy.md`, `02-pricing-model/` (revenue script + tests, price-page copy, ranking-page draft, Analytics Pro metrics) |
| 3 | 1205173239196824 Clinic Scraper | `03-clinic-scraper/` (Python package, 49 tests, README, /bot page draft) |
| 4 | 1205154509100572 Secure migration from old WP site | `04-wp-migration-runbook.md`, `04-wp-migration-scripts/` |
| 5 | 1207352608228796 Zendesk, 1205154513158853 Slack, 1205154325535061 Flarum, 1207338327435201 chatbot | `05-setup-plans/` (four plans, chatbot guardrail code + 65 evaluation cases, help-center article drafts, community rules, verification and review policy, AVG register and DPIA starter) |
| 6 | 1205154512632992 Symptoms checker PH2, 1205154509100538 Compare Clinics PH2 | `06-ph2-specs/` |
| 7 | 1205162330668014 Loyalty program PH3 | `06-ph2-specs/loyalty-program-spec.md`, `06-ph2-specs/loyalty-rules/` (12 tests) |
| 8 | 1205154323826010 API integration PH2 | `06-ph2-specs/api-integration-design.md`, `06-ph2-specs/billing-rules/` (10 tests) |
| 9 | Cross-review of the Opus prototype | `07-prototype-review.md`, `06-ph2-specs/ranking-rules/` (7 tests) |
| 10 | Questions for a lawyer, collected from all documents | `08-legal-questions-for-lawyer.md` |

Run the tests:

```bash
cd 03-clinic-scraper && python -m pytest -q                      # 49 passed
cd ../05-setup-plans/chatbot-guardrails && python -m pytest -q   # 32 passed
cd ../../02-pricing-model && python -m pytest -q                 # 3 passed
cd ../06-ph2-specs/loyalty-rules && python -m pytest -q          # 12 passed
cd ../billing-rules && python -m pytest -q                       # 10 passed
cd ../ranking-rules && python -m pytest -q                       # 7 passed
```

Nothing here was sent, published or written to Asana by the author, and no accounts were created.
