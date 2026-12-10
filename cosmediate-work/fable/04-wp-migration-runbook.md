# Runbook: secure migration of the old WordPress site to on-prem

Asana: 1205154509100572 "EX: Secure work from old platform PH1" (milestone; subtasks: data backup,
list dependencies, Linux server provisioning DC1, data migration, compatibility testing, hardening,
DNS config, user 1:1 migration, password for on-premise environment)
Window from the ticket: Friday night, start Saturday 03:00.

Nothing in this runbook has been executed. Host names, paths and versions marked `<...>` must be
filled in from the real environment. Commands assume Debian 12 / Ubuntu 24.04, nginx, PHP-FPM,
MariaDB and WP-CLI.

## 0. Decisions to take before Friday

| # | Decision | Recommendation |
|---|---|---|
| 1 | Does the public keep seeing the old landing page during the build, or does cosmediate.nl go behind a password? | Keep the old LP public at the old host until launch. Put the on-prem copy on `staging.cosmediate.nl` behind a password. Only move the apex DNS when the new platform is ready. A password on the live domain removes it from Google within days to weeks |
| 2 | If the team does want cosmediate.nl itself behind a password now | Accept loss of rankings; set `X-Robots-Tag: noindex` and keep a public 200 "coming soon" page at `/` instead of a 401 on everything, so the domain keeps a minimal presence |
| 3 | Who is on call during the window, and who can approve a rollback | Name two people; one executes, one checks |
| 4 | Where do backups live | Encrypted, in two places: on-prem backup disk and one off-site bucket in the EU |
| 5 | Mail: does the WP host also handle e-mail for @cosmediate.nl? | Check MX before touching DNS. Do not move MX in this change |

## 1. T-7 days: inventory (subtask "List dependencies")

Run on the old host (SSH) or through the hosting panel:

```bash
wp core version
wp plugin list --fields=name,status,version,update_version,auto_update --format=csv > plugins.csv
wp theme list  --fields=name,status,version,update_version --format=csv > themes.csv
wp user list   --fields=ID,user_login,user_email,roles,user_registered --format=csv > users.csv
wp option get siteurl; wp option get home
wp db size --tables --format=csv > db-size.csv
wp cron event list --format=csv > cron.csv
php -v; php -m > php-modules.txt
du -sh wp-content/uploads wp-content/plugins wp-content/themes
```

Plugin audit: for every row in `plugins.csv` fill in

| Check | Action |
|---|---|
| Inactive | Delete before migration |
| No update in 12+ months or removed from wordpress.org | Replace or delete |
| Known vulnerability (look it up on wpscan.com or patchstack.com) | Update or delete before copying |
| Paid plugin | Find the licence key and re-activate for the new domain/IP |
| Forms / newsletter / analytics plugins | Note where the data goes (Mailchimp, Google, SMTP) and which API keys are in `wp_options` |
| Caching / security / backup plugins | Deactivate before export; reconfigure after import |
| Page builder (Elementor, WPBakery, Divi) | Record exact version; do not upgrade during the migration |

Also list: custom code in the theme (`functions.php`), must-use plugins (`wp-content/mu-plugins`),
`.htaccess` rules (they do not work on nginx and must be translated), scheduled jobs, SMTP settings,
external services with the domain whitelisted (reCAPTCHA, Maps keys, payment or form webhooks),
and any personal data in the database (form entries, leads). Form entries with personal data fall
under the AVG: migrate them encrypted, and delete what is no longer needed instead of migrating it.

## 2. T-3 days: provision the on-prem server (subtask "Linux server provisioning DC1")

Minimum for a landing-page WP: 2 vCPU, 4 GB RAM, 40 GB SSD, static public IP, reverse DNS set.

```bash
apt update && apt -y upgrade
apt -y install nginx mariadb-server php-fpm php-mysql php-xml php-mbstring php-curl php-gd \
               php-zip php-intl php-imagick unzip rsync ufw fail2ban certbot python3-certbot-nginx \
               apache2-utils unattended-upgrades
# WP-CLI
curl -fsSLo /usr/local/bin/wp https://raw.githubusercontent.com/wp-cli/builds/gh-pages/phar/wp-cli.phar
chmod +x /usr/local/bin/wp
```

Match the PHP major version of the old host first (see `php -v` from step 1); upgrade PHP later as a
separate change.

Base hardening now (the rest in step 6):

```bash
adduser deploy && usermod -aG sudo deploy          # then copy SSH public keys
# /etc/ssh/sshd_config.d/10-hardening.conf
#   PermitRootLogin no
#   PasswordAuthentication no
#   AllowUsers deploy
systemctl restart ssh
ufw default deny incoming && ufw allow 22/tcp && ufw allow 80/tcp && ufw allow 443/tcp && ufw enable
mysql_secure_installation
dpkg-reconfigure -plow unattended-upgrades
```

Database and site user:

```bash
mysql -e "CREATE DATABASE cosmediate_wp CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
          CREATE USER 'cosmediate_wp'@'localhost' IDENTIFIED BY '<generated-32-char-password>';
          GRANT ALL ON cosmediate_wp.* TO 'cosmediate_wp'@'localhost'; FLUSH PRIVILEGES;"
mkdir -p /var/www/cosmediate && chown -R deploy:www-data /var/www/cosmediate
```

DNS preparation: 48 hours before the window, lower the TTL of the records that will change to 300 s.
Create `staging.cosmediate.nl` A record pointing at the on-prem IP now.

## 3. Friday 22:00: freeze and backup (subtask "Data backup")

1. Announce a content freeze: no edits in wp-admin until sign-off.
2. Put the old site in read-only if forms write to the database (maintenance plugin or disable forms).
3. Backup, on the old host:

```bash
STAMP=$(date -u +%Y%m%dT%H%MZ); echo $STAMP                       # note the value; it is needed on the new server
mkdir -p ~/migration-backup                                        # outside the web root, never inside it
wp db export --single-transaction --default-character-set=utf8mb4 ~/migration-backup/db-$STAMP.sql
tar --exclude='wp-content/cache' -czf ~/migration-backup/files-$STAMP.tar.gz .   # run from the WP root; includes wp-config.php, .htaccess
cd ~/migration-backup && sha256sum db-$STAMP.sql files-$STAMP.tar.gz > SHA256SUMS-$STAMP
```

No SSH on the old host: use the hosting panel's full backup plus phpMyAdmin export (format SQL,
utf8mb4), or a migration plugin export (All-in-One WP Migration / Duplicator) as the fallback.

4. Encrypt and store two copies before anything else:

```bash
gpg --symmetric --cipher-algo AES256 db-$STAMP.sql
gpg --symmetric --cipher-algo AES256 files-$STAMP.tar.gz
```

The passphrase goes in the team password manager, not in chat or e-mail. Copy the two `.gpg` files to
the second location now. After the migration is signed off, delete `~/migration-backup` on the old host
(the dump contains password hashes and any form entries).
5. **Restore test**: the backup counts only once the import in section 4 below has succeeded from it.

## 4. Saturday 03:00: migrate (subtasks "Data migration", "User 1:1 mig")

```bash
# from the on-prem server, pull over SSH (never plain FTP)
STAMP=<value noted in section 3>
mkdir -p /root/migration && chmod 700 /root/migration
rsync -avz -e ssh "<olduser>@<oldhost>:migration-backup/*-$STAMP*" /root/migration/
cd /root/migration && sha256sum -c SHA256SUMS-$STAMP            # must print OK twice

tar -xzf files-$STAMP.tar.gz -C /var/www/cosmediate
cd /var/www/cosmediate
wp config set DB_NAME cosmediate_wp --allow-root
wp config set DB_USER cosmediate_wp --allow-root
wp config set DB_PASSWORD '<password>' --allow-root
wp config set DB_HOST localhost --allow-root
wp config shuffle-salts --allow-root                             # logs every user out; intended
wp db import /root/migration/db-$STAMP.sql --allow-root

# staging URL; dry-run first, then for real. search-replace handles serialized data
wp search-replace 'https://cosmediate.nl' 'https://staging.cosmediate.nl' --all-tables --dry-run --allow-root
wp search-replace 'https://cosmediate.nl' 'https://staging.cosmediate.nl' --all-tables --allow-root
wp search-replace 'https://www.cosmediate.nl' 'https://staging.cosmediate.nl' --all-tables --allow-root
wp option update blog_public 0 --allow-root                      # WP "discourage search engines"
wp cache flush --allow-root; wp rewrite flush --allow-root

chown -R deploy:www-data /var/www/cosmediate
find /var/www/cosmediate -type d -exec chmod 750 {} \; ; find /var/www/cosmediate -type f -exec chmod 640 {} \;
chmod -R g+w /var/www/cosmediate/wp-content/uploads
chmod 600 /var/www/cosmediate/wp-config.php && chown www-data /var/www/cosmediate/wp-config.php
shred -u /root/migration/db-$STAMP.sql                            # keep only the encrypted copy
```

Users 1:1: the database import carries all accounts, roles and password hashes. Verify:

```bash
wp user list --fields=ID,user_login,user_email,roles,user_registered --format=csv --allow-root | diff - users.csv && echo USERS-IDENTICAL
```

Then remove accounts nobody uses, make sure no account is called `admin`, and force a password reset
for all administrators (`wp user reset-password <login>`), because old hashes travelled over the network.

## 5. Web server, TLS and password (subtask "Password for on premise environment")

Order matters: get the certificate first, then switch on the password.

```bash
htpasswd -c -B /etc/nginx/.htpasswd-cosmediate cosmediate-team     # bcrypt; share via password manager
```

`/etc/nginx/sites-available/cosmediate` (replace the PHP socket version):

```nginx
server {
    listen 80;
    server_name staging.cosmediate.nl;
    location ^~ /.well-known/acme-challenge/ { root /var/www/letsencrypt; auth_basic off; }
    location / { return 301 https://$host$request_uri; }
}
server {
    listen 443 ssl http2;
    server_name staging.cosmediate.nl;
    root /var/www/cosmediate;
    index index.php;

    ssl_certificate     /etc/letsencrypt/live/staging.cosmediate.nl/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/staging.cosmediate.nl/privkey.pem;

    # keep crawlers out: password + noindex header on every response
    auth_basic           "Cosmediate - besloten omgeving";
    auth_basic_user_file /etc/nginx/.htpasswd-cosmediate;
    add_header X-Robots-Tag "noindex, nofollow, noarchive" always;
    add_header Strict-Transport-Security "max-age=31536000" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;

    client_max_body_size 32m;

    location / { try_files $uri $uri/ /index.php?$args; }
    location ~ \.php$ {
        include snippets/fastcgi-php.conf;
        fastcgi_pass unix:/run/php/php<version>-fpm.sock;
        # Do not pass the basic-auth header to WordPress: it would treat it as an
        # application-password login and answer REST requests with 401.
        fastcgi_param HTTP_AUTHORIZATION "";
    }
    location = /xmlrpc.php { deny all; }
    location ~* ^/wp-content/uploads/.*\.php$ { deny all; }
    location ~ /\.(?!well-known) { deny all; }
    location ~* ^/(wp-config\.php|readme\.html|license\.txt) { deny all; }
}
```

```bash
mkdir -p /var/www/letsencrypt
certbot certonly --webroot -w /var/www/letsencrypt -d staging.cosmediate.nl   # run with the port-80 block only, first
ln -s /etc/nginx/sites-available/cosmediate /etc/nginx/sites-enabled/ && nginx -t && systemctl reload nginx
```

Notes on keeping crawlers out:
- HTTP basic auth is the actual barrier: a crawler gets 401 and cannot read anything.
- Do **not** add `Disallow: /` in robots.txt as the only measure. It does not stop indexing of known
  URLs, and it prevents crawlers from seeing the noindex header. With basic auth in place robots.txt
  is irrelevant.
- If pages of the staging host are already indexed, remove them in Google Search Console
  (Removals) after verifying the property through a DNS TXT record.
- Basic auth breaks WP loopback requests (WP-Cron, Site Health, some REST calls). Run cron from the
  system instead: `define('DISABLE_WP_CRON', true);` and a crontab line
  `*/5 * * * * cd /var/www/cosmediate && wp cron event run --due-now` for the `www-data` user.
- The `fastcgi_param HTTP_AUTHORIZATION ""` line also disables WordPress application passwords. If an
  integration needs them, exempt that path from basic auth instead and remove the line for it.
- Any external webhook into the site (form provider, payment) will get 401. Whitelist by path only if
  needed: `location = /wp-json/<plugin>/webhook { auth_basic off; ... }`.

## 6. Hardening (subtask "Hardening")

| Area | Setting |
|---|---|
| wp-config.php | `DISALLOW_FILE_EDIT true`; `FORCE_SSL_ADMIN true`; `WP_DEBUG false`; `WP_AUTO_UPDATE_CORE 'minor'`; unique salts (done) |
| Accounts | 2FA plugin for all admins and editors; minimum roles; no shared logins |
| Login | fail2ban jail on `wp-login.php` POSTs, or limit-login plugin; basic auth already shields it on staging |
| Updates | Core minor + plugin security updates automatic; monthly manual update round on staging first |
| Database | MariaDB bound to 127.0.0.1; app user limited to its own database |
| Files | Ownership and modes from step 4; PHP execution denied in uploads (nginx rule above) |
| PHP | `expose_php = Off`; `disable_functions = exec,passthru,shell_exec,system,proc_open,popen` unless a plugin needs one |
| Network | ufw: 22 (restrict to office/VPN IPs if possible), 80, 443 only |
| Backups | Nightly encrypted database + files backup with `04-wp-migration-scripts/wp-backup.sh` (14 days kept by default; syntax-checked only, test it on staging), copy off-site; restore test each quarter |
| Monitoring | Uptime check on a path excluded from auth or with credentials; disk and certificate-expiry alerts; nginx and auth logs kept 90 days |
| TLS | certbot renewal timer active (check with `systemctl list-timers certbot.timer`) |

## 7. Compatibility testing (subtask "Compatibility testing")

Automated part: `04-wp-migration-scripts/smoke-test.sh https://staging.cosmediate.nl user:password <old-host>`
(13 checks: 401 + noindex without credentials, 200 with, blocked files, HTTPS redirect, mixed content,
old-host references). It was tried against a local fake server only, not against a real WordPress.

Through `https://staging.cosmediate.nl` with the password:

- [ ] Home page and every page in the sitemap return 200 (script: `wp post list --post_type=page,post --field=url | xargs -n1 curl -s -o /dev/null -w '%{http_code} %{url_effective}\n' -u user:pass`)
- [ ] No mixed-content warnings; no references to the old host in page source (`grep -r` or `wp db search '<old host>'`)
- [ ] Images and media load; upload a test image in wp-admin
- [ ] Permalinks work (nginx `try_files` replaces .htaccess); old redirects re-created in nginx
- [ ] Every form submits and the e-mail arrives (SMTP from the new IP: check SPF includes the new server or use an SMTP relay)
- [ ] Newsletter / CRM integrations fire once (use a test address)
- [ ] wp-admin login for each role; 2FA enrolment
- [ ] Page builder editor opens and saves
- [ ] Cron events run (`wp cron event list`)
- [ ] `wp plugin verify-checksums --all` and `wp core verify-checksums` are clean
- [ ] Mobile and desktop render check on the 3 most visited pages
- [ ] `curl -I https://staging.cosmediate.nl/` without credentials returns 401 and `X-Robots-Tag: noindex`
- [ ] Two team members sign off in the Asana task

## 8. DNS cutover (subtask "DNS config") - only when decision 1 says so

Pre-checks: TTL already 300 s; certificate issued for `cosmediate.nl` and `www.cosmediate.nl` on the new
server (use the DNS-01 challenge so it can be issued before the switch); `server_name` extended;
`wp search-replace` back from the staging host to `https://cosmediate.nl`; if the site goes public,
remove `auth_basic`, the `X-Robots-Tag` header and set `blog_public 1`.

1. Screenshot / export the full current zone (A, AAAA, CNAME, MX, TXT). This is the rollback record.
2. Change only: `cosmediate.nl A <new IP>`, `www CNAME/A`, and AAAA if IPv6 is served (otherwise delete the old AAAA).
3. Leave MX, SPF, DKIM, DMARC untouched. If the new server sends mail, add its IP to SPF.
4. Verify from outside: `dig +short cosmediate.nl @1.1.1.1` and `@8.8.8.8`; `curl -sI https://cosmediate.nl`.
5. Watch nginx access/error logs for 30 minutes.
6. After 48 stable hours raise TTL back to 3600 s.

## 9. Rollback plan

| Trigger | Action | Time |
|---|---|---|
| Checksum mismatch or import error during step 4 | Stop. Old site untouched. Repeat backup; reschedule if not fixed by 05:00 | 0 min impact |
| Staging tests fail | Do not cut DNS. Fix on staging next week | 0 min impact |
| Errors after DNS cutover (5xx, broken forms, wrong content) not fixed in 30 min | Put the old A/AAAA/CNAME values back from the zone export (TTL 300 s means about 5-10 min to recover). Re-enable forms on the old site | about 10 min |
| Data written on the new site after cutover (form entries) | Export those tables/entries before switching back and import them manually on the old site | case by case |
| Server compromise suspected | Take the new server offline, point DNS back, rotate all passwords and salts, restore from the pre-migration backup onto a rebuilt server | hours |

Rules: the old hosting stays paid, unchanged and reachable for at least 14 days after cutover; do not
cancel it before the first successful restore test on-prem. Rollback decision is made by the person
named in decision 3, no later than 06:00 so the site is stable before morning traffic.

## 10. Timeline for the night

| Time | Step | Owner |
|---|---|---|
| Fri 17:00 | Go / no-go: inventory done, server ready, TTL lowered, backups location ready | |
| Fri 22:00 | Content freeze, backup, checksums, encrypted copies (section 3) | |
| Sat 03:00 | Transfer, import, search-replace, permissions (section 4) | |
| Sat 03:45 | nginx, certificate, password (section 5) | |
| Sat 04:15 | Hardening items that are quick; the rest as follow-up tasks (section 6) | |
| Sat 04:45 | Test checklist (section 7) | |
| Sat 05:30 | Optional DNS cutover (section 8) or stop here with staging live | |
| Sat 06:00 | Latest rollback decision | |
| Sat 10:00 | Second person re-runs the test checklist | |
| Mon | Lift content freeze; team confirms access with the shared password | |

## 11. Final checklist

- [ ] Plugin/theme/user inventory saved in the project folder
- [ ] Vulnerable and unused plugins removed before export
- [ ] Backup made, checksummed, encrypted, stored in two places, passphrase in password manager
- [ ] Backup proven by a successful import on the new server
- [ ] Users identical to the old site; admin passwords reset; 2FA on
- [ ] Site reachable only with password; unauthenticated request returns 401 + noindex header
- [ ] TLS valid and auto-renewing
- [ ] Firewall, SSH keys only, automatic security updates
- [ ] Nightly encrypted backups running and one restore tested
- [ ] Forms and outgoing mail tested
- [ ] DNS zone export kept; TTL plan executed (if cutover)
- [ ] Old hosting kept for 14 days; cancellation date in the calendar
- [ ] Plaintext dumps shredded on both servers
- [ ] Asana subtasks closed with a one-line result each
