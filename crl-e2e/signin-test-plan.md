# CRL sign-in test plan (for the logged-in pass)

Dev only: https://dev.cosmediate.com (public), https://dev.app.cosmediate.com (dashboard). The Test Clinic is not on the public site, so use **Eemhuis Skin & Body** (https://dev.cosmediate.com/clinics/eemhuis-skin-body) and the demo accounts from DEV-TEST-GUIDE.md (patient / manager / specialist / admin). Use one private window per role.
**Real emails:** confirming bookings, cancelling, rescheduling, messages, review replies and status changes send real mail. Items marked (MAIL) send mail. Get the user's go-ahead first, or stop at the final confirm step.

## Patient (demo patient)
- **CRL-11 Sign in everywhere:** sign in on dev.cosmediate.com, then open dev.blog.cosmediate.com and the dashboard from the account menu: you are signed in on all three. Sign out on the dashboard, refresh site and blog: you are signed out on both. No password or long code shows in the address bar.
- **CRL-13 Dashboard language:** dashboard globe, choose Nederlands; sign out, sign in in another browser: Dutch straight away. Booking mails come in Dutch (MAIL).
- **CRL-14 Download my data:** Settings > Your data > Download my data. The JSON holds your profile, bookings, reviews and messages, and nothing about other people.
- **CRL-17 Book signed in (MAIL at confirm):** Eemhuis > Book now > Botox. Tue/Wed/Sat: choose Eva Brouwer, Sanne or "No preference". Thu: only Eva. Mon/Fri: the clinic assigns. Lotte never shows. Confirm takes about 5 clicks; then the mail and My appointments show the right date, time and price. Maximum 2 upcoming bookings per clinic.
- **CRL-18 Book signed out:** signed out, pick treatment, date and time, click book, sign in: you come back to the confirm step with the same choices.
- **CRL-19 Discount (MAIL at confirm):** Eemhuis > Book now > anti-wrinkle 1 area > a Wednesday: "-20%" badge, old price struck through, "You save ...". Other days have no badge. After booking, the discounted price shows in the mail and in My appointments. The price is never below 0.
- **CRL-20 My appointments:** app /appointments shows upcoming and past apart. Details > Add to calendar: the .ics has the right date, time, clinic and address.
- **CRL-21 Reschedule (MAIL):** a booking at least 2 days ahead > Reschedule > another time. The old time is free again, both sides get a mail, the price is unchanged.
- **CRL-22 Cancel (MAIL):** cancel a booking more than 24 h away: works, mails to both sides. A booking less than 24 h away: no cancel; "Message the clinic" shows instead.
- **CRL-25 Message (MAIL):** upcoming appointment > Message the clinic > send. The booking card shows, the message appears at once, and the thread is listed in the Inbox.
- **CRL-27 Attachment (MAIL):** in a thread, attach a JPG/PNG and a PDF and send. Previews open on both sides; a file over 10 MB is refused with a clear message. Only on dev.app.cosmediate.com.
- **CRL-30 Review:** write, edit, then delete a review. The name, the changed rating and text, and the clinic average update; after deleting it is gone everywhere.
- **CRL-60 Review from My appointments:** /appointments: a box "How was your visit to ...?" with Write a review / Not now. Post a review: "Verified booking" badge, the visit shows "Your score", no second review possible. "Not now" + reload: the box stays away.
- **CRL-66 / CRL-67 (patient part):** bell count and the notifications page. Settings > Notifications: switch Messages off and reload (it stays off); booking/account mails are "Always on"; "News and offers" is off by default and shows a date when on.
- **CRL-15 Delete account:** throwaway account only. Book once and review once, then Settings > Your data > Delete my account. You are signed out, cannot sign in again, the booking is cancelled and the review shows "Anonymous".
- **CRL-55 Lockout:** throwaway account only. 9 wrong passwords give "Incorrect email or password"; the 10th gives "Too many sign-in attempts" and Sign in is greyed out. An unknown email behaves the same. Forgot password gives the same neutral message; after the reset you can sign in at once; the "No account yet? Sign up" link works; messages are in NL when switched; on a phone the screen does not jump when the keyboard opens.

## Clinic manager (demo manager, Eemhuis)
- **CRL-26 Live reply (MAIL):** patient and manager both on /inbox, same thread. The manager replies; the patient sees it within seconds without a reload; unread badges clear on both sides. Check the phone layout (full screen, back button, input above the keyboard).
- **CRL-31 Reply to review (MAIL):** /reviews > reply, then delete it. It shows on the clinic page; the "Replies" count goes up and down without a refresh; texts are translated in NL.
- **CRL-33 Open times:** Schedule > open Tue 10:00-16:00 for a treatment and for consultation. It shows in day/week/month; the public page shows the times; booked or blocked times do not show. Open a whole-clinic window and a one-specialist window at the same time: that specialist never gets two bookings at once.
- **CRL-34 Block time:** block an afternoon (also try weekly repeat every 1-4 weeks, reason "Already booked (elsewhere)"). The public page loses those times; removing the block brings them back; profile opening hours stay unchanged.
- **CRL-35 Discount:** open-times window > discount 20% for all treatments; then a fixed amount, a date range, one treatment + consultation. The schedule shows "-20%"; the public page shows strike-through only where chosen; 150% or more than the price is refused.
- **CRL-36 Handle bookings (MAIL):** keep Bookings open while the patient books: it appears live. Cancel with a reason: the patient gets a mail. Completed/no-show only for past bookings. Check the "1" badge on the Bookings tab.
- **CRL-37 Remove specialist (MAIL):** add a throwaway specialist with open times; the patient books with them; delete them. The booking becomes "cancelled by clinic - This specialist is no longer available", the patient gets a mail, and the open times are gone. Never delete Eva, Sanne or Lotte.
- **CRL-39 / CRL-68 Dashboard:** /analytics: switch week/month and 7/30/90 days. The rating follows the period; cards are equal height; tooltips work; the bookings tile matches the Bookings list for the same period; Upcoming shows the next 5 and "Show all" opens Bookings. Check on a phone.
- **CRL-40 Profile:** Settings > Basic information: change the phone and the about text (bold + list), upload a photo, then try a photo over 5 MB ("File too large. Max 5MB per file."; Lizza saw a 2 MB message). Check whether the phone shows on the public page. Links in the text are refused.
- **CRL-41 Team:** add a specialist with a missing name, a bad email and a negative age: an error under each field. Fix and save: listed in the dashboard and on the site. Then remove.
- **CRL-42 Languages:** NL and DE through every menu item: no English leftovers or "dashboard.x.y" keys (reviews at the bottom of the dashboard were English), no cut-off text.
- **CRL-62 Setup checklist:** dashboard card "Get your clinic ready for bookings" > Continue setup. 7 steps, progress "x of 7", Edit links, step buttons go to the right screen, the right-hand box reads "Not ready"/"Ready for bookings"; also in all languages and on a phone. Undo test changes.
- **CRL-63 Remembers clinic:** needs an account linked to 2+ clinics (ask Nelson). Pick clinic B, sign out and in: B opens. Remove access: a "Choose your clinic" dialog appears.
- **CRL-65 Treatments:** Settings > Treatments Management: add and remove a treatment; change a sub-treatment price and put it back; change a specialist's years and put them back. Changes survive a reload; exactly one empty row; durations show "45m"; on a phone only the table scrolls sideways. Also check the "Assign specialists" page: tattoo removal is unlinked, so the "niet boekbaar" warning shows.
- **CRL-66 Bell:** after a patient booking or message, the bell number rises without a reload; clicking goes to the item; mark read / mark all read.
- **CRL-69 Offerings:** /settings/treatments-management/sub-treatments/offerings: new offering (from-price 250, consult 50). The completeness bar updates; the price history shows; a device/practitioner change shows "awaiting approval"; the old sub-treatment page is locked with a link. Admin approves in /moderation.
- **CRL-74 Day view:** Schedule day view shows that day's bookings per specialist; clicking a booking opens it; "today" is clickable.

## Specialist (demo specialist, Sanne)
- **CRL-44:** the header shows the clinic name. Bookings: own bookings plus whole-clinic bookings, not other specialists' bookings. Other specialists' calendars cannot be edited.
- **CRL-75:** as a specialist with no linked treatments, check whether a consultation window can still be opened (the bug report says yes). Expected per the 9b rules: consultation is open to every specialist. Ask Nelson whether that is intended.
- **CRL-68 (specialist part):** the dashboard shows only their own numbers.

## Admin (demo admin)
- **CRL-46 Overview:** periods and markets change the numbers; tiles open filtered lists with a removable chip; test clinics and patients are not counted.
- **CRL-47 Bookings (MAIL on cancel):** filter by clinic and status; eye icon > "Internal notes" > Add note (saved with name and time); cancelling a test booking mails the patient.
- **CRL-48 Shadow mode:** Manage clinics > Eemhuis > view as clinic: read-only with a shadow bar; leaving it returns you to the admin.
- **CRL-49 Sponsored listings:** Manage clinics > Sponsored listings > add (clinic, a treatment it offers, its city, today + 7 days). It shows publicly with "Sponsored"; pause or delete hides it; wrong treatment, past dates and duplicates are refused. Also renew botox/Amsterdam for CRL-6 (that block is currently missing).
- **CRL-50 Search words:** a treatment in the admin list > "Search words" > add "anti wrinkle". Searching it on the site finds the treatment. Lizza could not find the field.
- **CRL-51 Block clinic:** only the agreed demo clinic. Block it: within a minute it is gone from the list, search and prices, and its staff are signed out. Unblock: it is back as before.
- **CRL-52 Sign out everywhere:** the patient in another browser is signed out on the next click.
- **CRL-61 Review mode:** Settings > Platform > Reviews "Verified bookings only". The patient on a clinic never visited sees a note and is refused with a clear message; on a visited clinic the review gets a badge. Switch back to "Open to everyone".
- **CRL-64 Setup column:** Manage clinics "Setup" column ("Ready" / "Ready, not live" / "5/7") matches the manager's checklist.
- **CRL-70 Body map:** /treatments/discovery: change a mapping weight > "sent for review", preview Now vs After approval, approve in Moderation; add a new mapping and reject it with a reason; who and when are shown.
- **CRL-73 (admin part):** change a test blog article title. The article stays reachable at the new and the old address.

## Email-only (need the inbox; ask Nelson)
- **CRL-10 / CRL-12 / CRL-56:** sign-up code, welcome, forgot-password and password-changed mails, in the page language (NL sign-up, DE then EN for forgot password), a real code (not {####}), and "Care for confidence" stays English.
- **CRL-23 Reminder:** book for the day after tomorrow: one reminder about 24 h before, with the right times, the 15-minute text and the clinic's cancellation rule.
- **CRL-28 Unread mail:** a message left unread for 5+ min: one mail 5-20 min later; more messages before reading send no more mails.
- **CRL-54:** booking, reschedule, cancellation, message and review-reply mails, each arriving once, in Dutch for an NL patient, and looking right on a phone.
- **CRL-58 Review invite:** the manager marks a past booking as completed: one "How was your appointment at ...?" mail (valid 14 days), one reminder 2 days later, nothing for no-show or cancelled bookings.
- **CRL-59 Review link:** open the mail link signed out: the form shows treatment, date and clinic; the code leaves the URL; after posting there is a thank-you and the review shows "Verified booking"; a second open says already reviewed; an expired link (>14 days) points to My appointments.
