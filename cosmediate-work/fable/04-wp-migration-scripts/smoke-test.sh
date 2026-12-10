#!/usr/bin/env bash
# Post-migration checks for the password-protected site (runbook section 7).
#   ./smoke-test.sh https://staging.cosmediate.nl user:password [old-host-to-look-for]
# Exits non-zero if any check fails. Only sends GET/HEAD requests.
set -uo pipefail

BASE="${1:?base URL, e.g. https://staging.cosmediate.nl}"
CRED="${2:?basic-auth credentials as user:password}"
OLD_HOST="${3:-}"
fail=0
check() { if eval "$2"; then echo "ok   $1"; else echo "FAIL $1"; fail=1; fi; }

anon_headers="$(curl -sI --max-time 15 "$BASE/")"
check "anonymous request gets 401"            'grep -qE "^HTTP/[0-9.]+ 401" <<<"$anon_headers"'
check "X-Robots-Tag noindex on anonymous 401" 'grep -qiE "^x-robots-tag:.*noindex" <<<"$anon_headers"'

auth_headers="$(curl -sI --max-time 15 -u "$CRED" "$BASE/")"
check "authenticated home page gets 200"      'grep -qE "^HTTP/[0-9.]+ 200" <<<"$auth_headers"'
check "HSTS header present"                   'grep -qi "^strict-transport-security:" <<<"$auth_headers"'
check "noindex also on authenticated pages"   'grep -qiE "^x-robots-tag:.*noindex" <<<"$auth_headers"'

code() { curl -s -o /dev/null --max-time 15 -u "$CRED" -w "%{http_code}" "$1"; }
check "xmlrpc.php blocked"                    '[ "$(code "$BASE/xmlrpc.php")" = "403" ]'
check "wp-config.php not served"              '[ "$(code "$BASE/wp-config.php")" = "403" ]'
check "wp-login.php reachable with password"  '[ "$(code "$BASE/wp-login.php")" = "200" ]'
check "REST API answers"                      '[ "$(code "$BASE/wp-json/")" = "200" ]'
check "http redirects to https"               '[ "$(curl -s -o /dev/null --max-time 15 -w "%{http_code}" "${BASE/https:/http:}/")" = "301" ]'

body="$(curl -s --max-time 20 -u "$CRED" "$BASE/")"
check "home page has a <title>"               'grep -qi "<title>" <<<"$body"'
check "no mixed content (http:// assets)"     '! grep -qiE "(src|href)=[\"'"'"']http://" <<<"$body"'
if [ -n "$OLD_HOST" ]; then
  check "no references to old host $OLD_HOST" '! grep -qF "$OLD_HOST" <<<"$body"'
fi

exit "$fail"
