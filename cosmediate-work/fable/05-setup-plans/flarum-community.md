# Flarum community on-prem

Asana: 1205154325535061 "Flarum integration: Community PH1" (milestone)
Not executed: nothing was installed.

## 1. Recommendation

- Host at **community.cosmediate.nl** on its own VM or container in the on-prem environment, separate
  from the main platform and from WordPress (own database user, own PHP-FPM pool).
- Version: check flarum.org on install day. Sources during research disagreed on whether 2.0 is a
  stable release or still a release candidate. Rule: install **2.x only if it is tagged stable and
  every extension in section 3 supports it**; otherwise install the latest 1.8.x and plan the upgrade.
- Single sign-on with the Cosmediate platform account from day one (one identity, one privacy
  consent), with pseudonymous display names in the forum.
- Launch small: 5 categories, pre-moderation for first posts, clinics allowed only with a verified badge.
- Honest effort estimate: install 1 day, SSO 2-4 days (depends on the platform's auth), theme 2 days,
  policies and seeding content 1 week. Ongoing: about 30 minutes of moderation a day at launch.

## 2. Architecture

```
visitor -> nginx (TLS) -> PHP-FPM 8.3 (Flarum) -> MariaDB 10.6+/MySQL 8
                              |-> Redis (cache, sessions, queue)   optional at launch
                              |-> SMTP relay (transactional mail; SPF/DKIM for cosmediate.nl)
                              |-> object storage or local disk for uploads (avatars only at launch)
platform (identity provider, OAuth2/OIDC)  <-- login redirect --  Flarum (fof/oauth or fof/passport)
platform profile pages  <-- Flarum REST API (JSON:API) -- "latest discussions about this treatment"
Zendesk  <-- flagged-post and report notifications by e-mail
```

Server: 2 vCPU, 4 GB RAM, 40 GB disk is enough for the first year. PHP extensions: curl, dom,
fileinfo, gd, json, mbstring, openssl, pdo_mysql, tokenizer, zip. Composer 2. Flarum 2.x needs
PHP 8.3+ and treats MariaDB and MySQL as different drivers (`mariadb` vs `mysql` in config.php).

## 3. Extensions

| Purpose | Extension | Note |
|---|---|---|
| Categories | flarum/tags (bundled) | Required |
| Pre-moderation | flarum/approval (bundled) | First posts of new users held for approval |
| Reporting | flarum/flags (bundled) | Report button on every post |
| Sanctions | flarum/suspend, flarum/lock, flarum/sticky (bundled) | |
| Basics | flarum/mentions, likes, subscriptions, markdown, bbcode off, emoji (bundled) | |
| Pseudonyms | flarum/nicknames (bundled) | Display name separate from platform account name |
| SSO | fof/oauth (generic provider) or fof/passport | Disable native sign-up and password login when SSO works |
| Terms consent | fof/terms | Forced acceptance of community rules + privacy statement, with versioning |
| GDPR | a maintained GDPR extension (data export, erasure/anonymisation requests) | Check which one is current for the chosen Flarum version |
| Anti-spam | fof/stopforumspam + a honeypot/captcha extension | |
| SEO | sitemap extension (fof/sitemap) | Flarum renders server-side HTML for crawlers |
| Uploads | fof/upload | **Off at launch** except avatars; see section 5 |
| Verified badge | Group "Geverifieerde kliniek" + "Arts (BIG-geregistreerd)" with group badges | Assigned manually after verification |
| Language | Dutch language pack | Set NL default, EN optional |

Keep the list short: every extension is an upgrade risk.

## 4. Step list

1. DNS: `community.cosmediate.nl A <on-prem IP>`; TLS certificate with certbot.
2. Server packages: nginx, php8.3-fpm + extensions above, mariadb-server, composer, redis (optional).
   Apply the same base hardening as in the WordPress runbook (SSH keys, ufw, unattended upgrades, fail2ban).
3. Database: `CREATE DATABASE flarum CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;` plus a dedicated user.
4. Install: `composer create-project flarum/flarum:^1.8 /var/www/community` (or `^2.0` per section 1).
   Web root is `/var/www/community/public`. Use Flarum's shipped nginx include (`.nginx.conf`).
   Permissions: web user may write `storage/` and `public/assets/` only.
5. Run the installer over HTTPS; create the admin with a role mailbox; enable 2FA for admins (extension) or
   protect `/admin` by IP allowlist in nginx.
6. Mail: SMTP relay settings in Admin > Email; send a test; check SPF/DKIM pass.
7. Install extensions with composer, one at a time, enabling and testing each.
8. SSO: register Flarum as an OAuth client in the platform (redirect URI
   `https://community.cosmediate.nl/auth/<provider>`); map `sub` to the Flarum user, e-mail verified
   flag, and let the user pick a nickname at first login. Turn off "allow sign up" once SSO works.
9. Tags (primary): `Injectables (rimpelbehandeling, fillers)`, `Huid & laser`, `Plastische chirurgie`,
   `Ervaringen met klinieken`, `Vraag het de arts` (only verified doctors can be marked as answer),
   `Over Cosmediate`. Secondary tags per treatment later.
10. Permissions: guests read; members start discussions and reply; first 3 posts go through approval;
    posting links allowed after 3 approved posts; `Vraag het de arts` answers can be given by anyone
    but only the "Arts" group gets the badge.
11. Appearance: logo, colours from the Figma design, custom header link back to cosmediate.nl, footer
    links to community rules, privacy statement, report-content contact.
12. Scheduler and queue: cron entry `* * * * * cd /var/www/community && php flarum schedule:run`.
13. Backups: nightly database dump + `public/assets` + `composer.json/lock` + `config.php`, encrypted,
    off-site copy; restore test before launch.
14. Monitoring: uptime check, disk, `storage/logs` errors to `#dev-alerts`.
15. Seed 15-20 discussions with the team and 2-3 friendly clinics before opening registration. An
    empty forum does not start.
16. Upgrade routine: monthly `composer update --prefer-dist --no-dev -a -W` on a staging copy first,
    then `php flarum migrate && php flarum cache:clear`.

## 5. Moderation rules specific to cosmetic-medical content

Write these into the community rules (accepted through fof/terms) and the moderator handbook:

1. **No medical advice from the platform; members share experiences.** Banner on every discussion in
   medical tags: "Ervaringen van leden zijn geen medisch advies. Raadpleeg bij klachten uw behandelend
   arts; bij spoed de huisartsenpost of 112."
2. **Complication posts** (swelling, discolouration, vision problems, severe pain after a treatment):
   moderators reply with the standard urgent-care text within working hours and pin it; do not leave
   such a thread unanswered. Flag keywords to the moderators by e-mail.
3. **Clinics and practitioners** post only from verified accounts with a badge. No promotions, prices,
   discount codes or time-limited offers. No direct solicitation by private message.
4. **No advertising of prescription medicines**: brand names of prescription products may appear in
   members' own experience reports, but not in promotional posts, clinic signatures, tags or
   Cosmediate's own headings. Remove dosing instructions and "where to buy" posts. No do-it-yourself
   injection content, no sources for buying fillers/botulinum toxin online.
5. **18+ only.** State it at sign-up; remove accounts that state they are minors.
6. **Photos**: uploads disabled at launch. If enabled later: only own photos, faces optional, EXIF
   stripped, pre-moderated, deletable by the user at any time. Before/after photos are health data.
7. **Naming clinics and doctors**: experiences allowed; accusations of malpractice need moderation
   (right of reply for the clinic, no personal data of staff beyond the practitioner's professional
   name, defamation removed).
8. **Reviews** belong on the clinic profile (verified), not in the forum; link across.
9. Moderation SLA: flagged posts handled within 24 hours on working days; illegal content on notice
   promptly, with a short statement of reasons to the poster.

## 6. AVG/GDPR and DSA

- Legal basis: account = contract/consent; public posts are published by the user. Posts in this
  forum can reveal health information about the poster. Tell users this clearly at sign-up, default
  to pseudonyms, never show real names or e-mail addresses, keep profiles out of search engines
  (`noindex` on user pages).
- Data-subject rights: export and erasure through the GDPR extension; on erasure anonymise the
  author and offer deletion of posts.
- Retention: IP addresses in post metadata 90 days (purge job); inactive accounts notified and
  removed after 24 months.
- Cookies: session cookie only (functional). No analytics or ad scripts without consent.
- Processor list: SMTP relay, hosting/DC, backup storage. On-prem hosting keeps the data in NL.
- DPIA: recommended, because of health-related user content at scale. One DPIA can cover the forum,
  the chatbot and the booking requests.
- Digital Services Act: the forum makes Cosmediate a hosting service. Needed regardless of company
  size: a contact point, clear terms on moderation, a notice-and-action channel for illegal content,
  and a statement of reasons when content is removed. Micro and small enterprises are exempt from
  the heavier online-platform duties; confirm status with the lawyer.

## 7. Open decisions

1. Flarum 1.8 or 2.x (after checking release status and extension support).
2. Does the platform expose OAuth2/OIDC for SSO at launch, or does the forum start with its own accounts and migrate later? (Recommendation: wait for SSO; migrating accounts later is painful.)
3. Who moderates daily, and who is the medical reviewer for escalations.
4. Are clinics allowed to answer at launch.

## Sources

- Requirements and install: https://docs.flarum.org/install ; https://docs.flarum.org/de/2.x/install/ ; https://discuss.flarum.org/d/38960-flarum-200-beta8-released-20-is-now-feature-complete
- OAuth extensions: https://flarum.org/extension/fof/oauth ; https://flarum.org/extension/fof/passport
- Prescription-medicine advertising: https://ondernemersplein.overheid.nl/wetten-en-regels/reclame-maken-voor-geneesmiddelen/
