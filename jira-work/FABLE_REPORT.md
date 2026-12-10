# Fable report: Jira "Retest" verification and review of the `claude/ctf-*` branches

Date: 10 Dec 2026. Read-only work: no Jira writes, no AWS calls, no deploys, no calls to the dev or prod APIs, no edits in `/home/user/cosmediate` or `/home/user/cosmediate-backend`.

What was checked against: `origin/dev` of both repos (frontend `8baf0ed`, backend `c7716b3`), in separate detached worktrees.

## Tests run on `origin/dev`

| Area | Command | Result |
|---|---|---|
| Backend, all suites | `infra/ci/run-tests.sh` (every `npm run test:*` except `test:booking:db`, which needs Postgres) | 70 suites passed, 0 failed |
| Frontend `apps/web` | `vitest run` | 39 files, 338 tests passed |
| Frontend `apps/app` | `vitest run` | 44 files, 286 tests passed |
| `packages/i18n` | `vitest run` | 39 tests passed |
| `packages/config` (CSP, locale cookie) | `vitest run` | 133 tests passed |
| Hard-coded English text | the dashboard's `lint:strings` rules applied to `apps/web/src` and the shared packages | 10 hits in `apps/web`, listed under CRL-7 |

Not run: Playwright e2e (`apps/web/e2e`) and `test:booking:db`; both need a running site or database.

These tests show the code does what it says. They do not show what is deployed on dev or what data dev holds. Every "likely passes" below still needs the tester's click-through.

## Task 1: CRL tickets in Retest

Verdicts: **A** = fix present in code (likely passes), **B** = still broken, **C** = cannot tell from code (manual test needed).

| Ticket | What failed last time | Verdict | Evidence |
|---|---|---|---|
| CRL-26 Clinic replies, patient sees it live | Live delivery worked. On a phone the screen "got ugly" while typing. | **A**, phone check needed | Full-screen thread on phone and tablet: `apps/app/src/modules/CosmediateInbox/index.tsx:196-198, 344-356`. Composer follows the on-screen keyboard: `hooks/useVisualViewport.ts:13-40`. Back button and "i" for booking details: `components/chatBox/ChatList.tsx:119-148`. "New message" pill instead of forced scroll: `ChatList.tsx:72-77, 213-223`. Textarea is 16px on phones, which stops the iOS zoom-in: `components/chatBox/ChatInput.tsx:147-148`. Time and truncated preview in the list: `components/conversationBox/ConversationItem.tsx:60-82`. |
| CRL-17 Book while signed in | Booking block looked untidy; tester wanted a named specialist instead of "first available". | **A** | Specialist step (sole / choice / "No preference" / clinic assigns): `apps/web/src/features/Booking/useBookingFlow.ts:156-187, 430-489`, rendered in `BookingForm.tsx:169-200, 359-366`. Backend sends the linked specialists: `modules/cosmediate-bookings/services/slots.service.mjs:405`. "Specialist to be assigned" in My appointments: `apps/app/src/tenants/patient/tabs/appointments/config/table.config.tsx:158`. `useBookingFlow.test.ts` and `tests/booking/qualified-specialists.test.mjs` pass. The layout itself needs eyes. |
| CRL-39 Clinic dashboard | Rating did not move with the chosen period. | **A** | Backend returns the rating for the period and the one before: `modules/cosmediate-bookings/services/dashboard.service.mjs:174-193, 258-273, 320`. Tile uses it, with the change and the all-time figure in the hint: `apps/app/src/tenants/Clinic/sections/Analytics/components/BookingsDashboard.tsx:141-161, 198-201`. Review cards use period values: `hooks/useAnalyticsData.ts:149-170`. Caveat: the review cards work from the newest 100 reviews (`hooks/useAnalyticsReviews.ts:41`), so a clinic with more than 100 reviews inside two periods would be undercounted. Not an issue on dev. |
| CRL-7 Switch language | Treatment text did not change; booking (clinic) page was half Dutch, half English. | **A** for the clinic page, **C** for the treatment text | Clinic page: the string lint finds no hard-coded text in `apps/web/src/features/Clinics`. Treatment text: the page asks for content in the page language on the server (`apps/web/src/app/(pages)/treatments/[slug]/page.tsx:35-38`) and on client refresh (`features/Treatments/Profile/index.tsx:37-44`); the backend localises it (`modules/cosmediate-treatments/services/treatment.service.mjs:225`). Whether Dutch text shows depends on the translations stored on dev. Leftover English in `apps/web`: `components/EntityMap/index.tsx:124, 135` (map empty and error states, used on the clinic Contact tab), `layout/SubHeader.tsx:145` ("Cosmetic specialist at:" on specialist pages), `modules/PaginatedAsyncSelect/components/PaginatedAsyncSelect.tsx:391` ("Scroll for more"), `context/AppContext.tsx:53` ("Connection lost" toast). A tester who opens a specialist page in Dutch will see the SubHeader one. |
| CRL-31 Clinic replies to a review | Function worked; "Replies", "(Edited)", dates, toasts and the delete dialog were English. | **A** | Strings come from `packages/i18n/src/reviews/*` (`nl.ts:27, 60, 158-177`); no literals left in `packages/ui/src/components/custom/reviews/`. Dates use the page locale: `apps/web/src/modules/Reviews/EntityReviewsPanel.tsx:180`. |
| CRL-34 Clinic: block time | Missing: repeat every 2 or 3 weeks, and "already booked" as a reason. | **A** | Interval 1 to 4 weeks, several weekdays, end date: `apps/app/src/tenants/Clinic/sections/Schedule/components/WindowDialog.tsx:661-728`, `lib/windowForm.ts:437-453, 467-495`. Reason `BOOKED_ELSEWHERE`: `lib/mapApi.ts:23`, `packages/i18n/src/schedule/nl.ts:55`. Backend honours the interval when building slots: `lambda-service-provider/nodejs/lib/booking/slots.mjs:71`, validation in `validation/api/schemas/booking/availability.mjs:30, 109`, limit in `modules/cosmediate-bookings/lib/limits.mjs:59`. `windowForm.test.ts` and the backend slot tests pass. |
| CRL-27 Photo or PDF in a message | Sending a photo failed (the enforced CSP on dev blocked the upload). | **A** in code, **C** for the bucket setting | The S3 upload host is now in `connect-src`: `packages/config/next-headers.mjs:40-48, 168`, covered by `next-headers.test.mjs`. The presigned URL uses exactly that host: `lambda-service-provider/nodejs/lib/storage/s3/presigned-post.mjs:94`. Size and type checks with messages: `apps/app/src/modules/CosmediateInbox/lib/attachments.ts:15-62`, server limit in `presigned-post.mjs:83`. The bucket CORS in Terraform allows only `app.cosmediate.com`, `dev.app.cosmediate.com` and localhost (`infra/terraform/envs/prod/s3.tf:305-314`), so uploads from the country domains still fail, as Nelson's comment says. Whether the live bucket matches Terraform cannot be seen from here. |
| CRL-6 Sponsored clinics | Tester asked whether sponsored exists; a 30-day demo campaign was created on 7 Nov. | **C** | The code path is there: `apps/web/src/features/Search/index.tsx:254-270, 584-612`, `modules/cosmediate-clinics/services/sponsored-public.service.mjs:59-100`, `lib/sponsored-query.mjs:31-80`. The block only shows while a campaign is live (`endsAt > now`). The demo campaign runs 30 days (`scripts/lib/dev-demo/sponsored-plan.mjs:42`); created on 7 Nov, it ended around 7 Dec unless someone re-ran the script. It also stops for the day after about 13 clicks (EUR 20 daily cap at EUR 1.50 a click, same file, lines 47-49). The ticket's step "search for botox amsterdam" in one box does not work by design: the city has to be in the location field. |
| CRL-4 Clinic and specialist pages | Tab headers overlapped in other languages; price list names were cut off. | **A** | Tabs take the width of their label and the row scrolls: `apps/web/src/layout/DetailLayout/index.tsx:125-141`, `packages/ui/src/components/custom/primary-tabs.tsx:47`. Price names wrap: `apps/web/src/features/Clinics/components/profile/tabs/PriceTab.tsx:110-118`. "No reviews found" is translated: `packages/i18n/src/profile/nl.ts:100`. |
| CRL-3 Treatment page: "Where to get it" | No failure; a question about filters. Follow-up removed two filters from the Clinics tab. | **A** | Treatment category and brand filters are hidden and ignored on that tab: `apps/web/src/features/Clinics/lib/config.ts:79`, `features/Treatments/components/profile/tabs/ClinicsTab.tsx:63-66`. Nearest-first and Book: `features/Treatments/components/profile/TreatmentOffers.tsx:136-165, 237-245`. The clean-up of the old test categories is dev data. |
| CRL-2 Search by everyday name | Order and counts were unclear ("botox" also returned Sculptra). | **A** | Name matches rank above text mentions, and text matches are exact words: `modules/cosmediate-treatments/services/treatment-search.service.mjs:44-93, 98-101`. "Also mentioned in" group and a tab count of name matches only: `apps/web/src/features/Search/index.tsx:247-252, 286, 627-641`. `tests/search/treatment-aliases.test.mjs` passes. Counts on dev depend on the search index being current. |

No ticket is "still broken" in the code on `origin/dev`.

### Manual steps for the "C" items

**CRL-6 (sponsored)**
1. As admin on https://dev.app.cosmediate.com open the sponsored campaigns and check that "Doctors at Soap Amsterdam Centrum, botox, Amsterdam" is Active with an end date in the future. If it has ended, extend it or have `node scripts/dev-demo-sponsored.mjs --apply` re-run.
2. Signed out, open https://dev.cosmediate.com/search?query=botox&location=Amsterdam.
3. Expect a "Sponsored" block above the results with that clinic, and the same clinic again in the normal list.
4. Click "Why am I seeing these?" and read the explanation.
5. If the block is missing although the campaign is active: check the daily budget is not used up, and that the admin setting for sponsored slots is not 0.

**CRL-7 (treatment text)**
1. Signed out, open https://dev.cosmediate.com/treatments/botulinum-toxin (or pick Botox from the list), then choose Nederlands in the globe menu.
2. Expect the About text and the FAQ in Dutch after the page reloads. Repeat for two other treatments and for Deutsch.
3. Close the browser, reopen the page: still Dutch.
4. If a treatment stays English, note which one: it has no stored translation, which is data, not code.

**CRL-27 (upload)**
1. On https://dev.app.cosmediate.com/inbox as the patient, attach one JPG and one PDF and send. Open both as the clinic in a second browser.
2. Try a file above 10 MB: expect a refusal message under the text box.
3. If the upload fails, open the browser console. A CSP message means the frontend deploy is old; a CORS message from `eu-cosmediate.s3...` means the bucket setting differs from Terraform.

**CRL-26 (phone)**
1. On a phone open https://dev.app.cosmediate.com/inbox as the patient and open a conversation.
2. Tap the text box: the box must stay directly above the keyboard and the page must not zoom.
3. Scroll up, let the clinic send a message: a "Nieuw bericht" button appears instead of a jump.
4. Tap the back arrow: the list returns.

## Task 2: review of Opus's branches

All three branches are in `cosmediate-backend`, one commit each on top of `origin/dev` (`c7716b3`). There is no frontend branch. I ran `infra/ci/run-tests.sh` on each commit in a separate worktree; results are in the table.

| Branch | Ticket | Verdict | Full suite on the commit |
|---|---|---|---|
| `claude/ctf-125-shadow-read-posts` (`f89500b`) | CTF-125 | **Changes requested** (one small tenant-scope gap, one open question) | 70 of 70 suites pass |
| `claude/ctf-127-reindex-retired-demo-patients` (`a17dd16`) | CTF-127 | **Approve** (tooling only; the dev run is still to do) | 70 of 70 suites pass |
| `claude/ctf-128-email-city-twice` (`554937a`) | CTF-128 | **Approve** | 70 of 70 suites pass |

### CTF-125 `claude/ctf-125-shadow-read-posts`: changes requested

What is right:
- The design is an explicit allowlist (`shadowRead: true` on the route definition), so a new POST write stays refused in shadow by default: `lambda-service-provider/nodejs/config/routes/_builders.mjs:46-61`, `lib/routing/router.mjs:90-93`.
- Only two routes are marked, and both only read: `config/routes/booking.routes.mjs:89-90` (calendar) and `config/routes/platform.routes.mjs:105-106` (entity analytics). I listed every non-GET, non-`/list` route in the registry; no other clinic-dashboard read is a POST.
- The calendar is scoped correctly in shadow: `modules/cosmediate-bookings/services/calendar.service.mjs:38` calls `assertClinicStaffAccess`, which intersects with the shadow clinic (`services/access.mjs:52-55, 79-84`), and a shadowed specialist is held to their own items (`calendar.service.mjs:43-46`).
- Clinic analytics are scoped correctly in shadow: `modules/cosmediate-platform/services/entity-analytics.service.mjs:40-44`.
- The new tests pin the two routes, keep four neighbouring writes refused, and assert the allowlist is exactly these two keys: `tests/booking/shadow-scope.test.mjs:84-107`. `test:shadow` 11 of 11, `test:permissions` and `test:security` pass, eslint clean on the changed files.

Findings:
1. **Tenant scope, low severity, newly reachable.** A manager who views as a freelance specialist (`specialist:shadow`) can now call `POST /platform/analytics/entity` with `entityType: "specialist"`. The check at `entity-analytics.service.mjs:47-50` only compares the specialist id; it does not apply `shadowClinicId`. The booking counts come from `analytics.queries.mjs:61-70`, which counts that specialist's appointments at every clinic. So the manager sees the freelancer's booking totals for other clinics too. The comment at `entity-analytics.service.mjs:30-31` promises the opposite. Before this branch the route was refused in shadow, so the gap was not reachable. These are counts only, no patient data. Requested change: when the request is shadowed and `shadowClinicId` is set, either restrict the specialist booking rows to those clinics or refuse the specialist variant, and add a test.
2. **The inbox part of the ticket is not explained.** The ticket reports 403 on `POST /conversations/list` as well. The router on `origin/dev` already let `/list` through, so this branch changes nothing there. Opus says so and offers an unchecked guess. Candidates I can see in the code: `sideOf` refuses an empty `entityId` (`modules/cosmediate-bookings/services/conversation.service.mjs:88-89`); the list refuses a `scopeClinicId` outside the scope (`:349-354`); and `resolveShadowTarget` picks "the first linked manager" without an order and without excluding deleted managers (`modules/cosmediate-api-authorizer/lib/shadow.mjs:60-69`), while the scope lookup does exclude them (`lambda-service-provider/nodejs/services/prisma/org/manager/effective-scope.mjs:61`). If that manager is deleted, the scope is empty and the calendar and analytics would still answer 403 after this fix, with a different reason. Requested: after the dev deploy, repeat the ticket's steps and read the 403 body. `shadow_read_only` means the router; anything else means one of the above, and the ticket should stay open for the inbox.
3. **Deploy note.** The change is in the shared layer, so it needs a layer publish and the functions moved to it; the authorizer imports the same route registry. Opus states this. Nothing has been deployed.
4. Style: fine. Comments are short and say why. `router.mjs` now imports the full route registry, which every function already loads.

### CTF-127 `claude/ctf-127-reindex-retired-demo-patients`: approve

- The change is ten lines in a dev-only script plus the README: `scripts/dev-demo-reindex.mjs:16, 43-51`. No API code changes.
- The mechanism holds: the patient indexer rebuilds the document from Postgres, including `deleted` (`modules/cosmediate-opensearch-indexing/domains/patient/patient.upsert.mjs:14-52`); the merged identity fields do not include `deleted`, so they cannot overwrite it (`lib/identity-select.mjs`); the list query drops deleted documents (`lambda-service-provider/nodejs/lib/search/list-query.mjs:7-17`).
- Side effects of the extra events: the only other consumer on the dev bus is the HubSpot consumer, which handles leads only (`modules/cosmediate-hubspot-consumer/lib/registry.mjs:2`). No mail, no CRM write.
- The SQL joins `Patient.identityId` to `Identity.id`, which matches the schema (`prisma/schema.prisma:104-105`), and all eight demo logins are in `DEMO_ACCOUNTS` (`scripts/lib/dev-demo/accounts-plan.mjs:34-43`).
- Caveats, none blocking:
  - The commit message states as fact that Postgres already has these profiles soft-deleted. Nobody has looked at the dev database. The report words it correctly as an assumption. If the rows are still `deleted = false`, `dev-demo-accounts --apply` has to run first.
  - The script was not run, not even as a dry run (it needs the dev database). `node --check`, eslint and `test:dev-demo` (44 of 44) pass.
  - The ticket stays open until someone with dev credentials runs the reindex. A staff account created the same way outside the demo list would show up again; Opus raises that as a product question.

### CTF-128 `claude/ctf-128-email-city-twice`: approve

- `clinicLocation()` now leaves the city out when the address already holds it as a whole word: `lambda-service-provider/nodejs/lib/mailer/templates/booking/_booking-utils.mjs:126-142`. The city is regex-escaped, the match is case-insensitive and Unicode-aware, and "Amsterdamseweg 5" still gets ", Amsterdam".
- Both callers are covered, the details box and the calendar file location (same file, lines 160 and 190 on the branch).
- Tests: seven unit cases plus the rendered booked and cancelled mails and their attachments (`tests/booking/emails.test.mjs:151-179`). `test:booking-emails` 24 of 24, `test:booking` 160 of 160, `test:i18n` 86 of 86, eslint clean.
- Notes, none blocking:
  - A city stored under another name than the one in the address ("Den Haag" against "The Hague") is still appended, as before.
  - The same join exists outside the mails at `lambda-service-provider/nodejs/services/prisma/comparison/comparison-engine.mjs:457` (`completeAddress, postalCode, city`). The clinic comparison may repeat the city the same way. Out of scope for this ticket; worth a look.
  - Layer change: needs a layer deploy. No real mail was sent.

### Opus's "no change" conclusions

- **CTF-126** (specialist Patients page empty): I agree with stopping. The demo bookings are written by `scripts/lib/dev-demo/activity-plan.mjs`, which contains no `PatientClinic` or `PatientSpecialist` rows, while the API path does create them (`modules/cosmediate-bookings/services/appointment.service.mjs:204-228`). Whether specialists should see patients is the privacy decision the ticket itself asks for.
- **CTF-106 and CTF-77**: not re-verified by me beyond the test suites passing; the report's reasoning was not checked line by line.
