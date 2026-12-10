#!/usr/bin/env bash
# Encrypted WordPress backup: database dump + files, checksums, retention.
# Used twice: once on the old host before migration (runbook section 3), then nightly on-prem (section 6).
#
#   WP_ROOT=/var/www/cosmediate BACKUP_DIR=/var/backups/cosmediate \
#   GPG_PASSPHRASE_FILE=/root/.backup-passphrase ./wp-backup.sh
#
# Cron example (as root):  15 2 * * * WP_ROOT=... BACKUP_DIR=... GPG_PASSPHRASE_FILE=... /usr/local/bin/wp-backup.sh
# Not run against a real site yet: test on staging and do one restore before relying on it.
set -euo pipefail

WP_ROOT="${WP_ROOT:?set WP_ROOT to the WordPress directory}"
BACKUP_DIR="${BACKUP_DIR:?set BACKUP_DIR}"
GPG_PASSPHRASE_FILE="${GPG_PASSPHRASE_FILE:?set GPG_PASSPHRASE_FILE (chmod 600)}"
KEEP_DAYS="${KEEP_DAYS:-14}"
WP_CLI="${WP_CLI:-wp}"

[ -f "$WP_ROOT/wp-config.php" ] || { echo "no wp-config.php in $WP_ROOT" >&2; exit 1; }
[ -r "$GPG_PASSPHRASE_FILE" ] || { echo "cannot read $GPG_PASSPHRASE_FILE" >&2; exit 1; }

umask 077
STAMP="$(date -u +%Y%m%dT%H%MZ)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$BACKUP_DIR"

WP_ARGS=(--path="$WP_ROOT")
[ "$(id -u)" -eq 0 ] && WP_ARGS+=(--allow-root)

"$WP_CLI" "${WP_ARGS[@]}" db export "$WORK/db-$STAMP.sql" --single-transaction --default-character-set=utf8mb4
tar --exclude='wp-content/cache' -C "$WP_ROOT" -czf "$WORK/files-$STAMP.tar.gz" .

for f in "db-$STAMP.sql" "files-$STAMP.tar.gz"; do
  gpg --batch --yes --pinentry-mode loopback --passphrase-file "$GPG_PASSPHRASE_FILE" \
      --symmetric --cipher-algo AES256 -o "$BACKUP_DIR/$f.gpg" "$WORK/$f"
done
( cd "$BACKUP_DIR" && sha256sum "db-$STAMP.sql.gpg" "files-$STAMP.tar.gz.gpg" > "SHA256SUMS-$STAMP" )

# retention: delete encrypted backups and checksum files older than KEEP_DAYS
find "$BACKUP_DIR" -maxdepth 1 -type f \( -name 'db-*.sql.gpg' -o -name 'files-*.tar.gz.gpg' -o -name 'SHA256SUMS-*' \) \
     -mtime +"$KEEP_DAYS" -delete

echo "backup $STAMP written to $BACKUP_DIR"
# Off-site copy is a separate step (rsync/rclone to the EU bucket); alert if this script exits non-zero.
