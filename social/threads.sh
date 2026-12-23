#!/usr/bin/env bash
# Publish a post to Threads: threads.sh IMAGE|VIDEO PUBLIC_URL CAPTION_FILE
# Needs THREADS_TOKEN (long-lived user token, 60 days).
set -euo pipefail
G=https://graph.threads.net
TYPE=$1; URL=$2; CAP=$3
api() { curl -s -G "$G/$1" "${@:2}" --data-urlencode "access_token=$THREADS_TOKEN"; }
post() { curl -s -X POST "$G/$1" "${@:2}" --data-urlencode "access_token=$THREADS_TOKEN"; }
fail() { echo "$2" | jq '{message: .error.message, code: .error.code, status, error_message}' || true; echo "::error::$1"; exit 1; }

[ -n "$URL" ] && [ "$URL" != null ] || { echo "::error::Threads üçün faylın linki yoxdur"; exit 1; }
me=$(api v1.0/me --data-urlencode "fields=id,username")
[ -n "$(echo "$me" | jq -r '.id // empty')" ] || fail "THREADS_TOKEN işləmir" "$me"
echo "Hesab: $(echo "$me" | jq -r .username)"

# Threads allows 500 characters: drop hashtags from the end if the caption is longer
python3 - "$CAP" > /tmp/threads.txt <<'P'
import sys
t = open(sys.argv[1], encoding="utf-8").read().strip()
while len(t.encode()) > 500 and " #" in t:
    t = t[:t.rindex(" #")].rstrip()
print(t, end="")
P

res=$(post v1.0/me/threads --data-urlencode "media_type=$TYPE" --data-urlencode "${TYPE,,}_url=$URL" --data-urlencode "text@/tmp/threads.txt")
CID=$(echo "$res" | jq -r '.id // empty')
[ -n "$CID" ] || fail "Threads postu alınmadı" "$res"
for i in $(seq 1 60); do
  st=$(api "v1.0/$CID" --data-urlencode "fields=status,error_message")
  s=$(echo "$st" | jq -r '.status // empty'); echo "status: $s"
  [ "$s" = FINISHED ] && break
  case "$s" in ERROR|EXPIRED) fail "Threads faylı qəbul etmədi" "$st";; esac
  sleep "${WAIT:-5}"
done
[ "$s" = FINISHED ] || fail "Threads faylı vaxtında hazır olmadı" "$st"
pub=$(post v1.0/me/threads_publish --data-urlencode "creation_id=$CID")
PID=$(echo "$pub" | jq -r '.id // empty')
[ -n "$PID" ] || fail "Threads postu dərc olunmadı" "$pub"
link=$(api "v1.0/$PID" --data-urlencode "fields=permalink" | jq -r '.permalink // empty')
echo "Paylaşıldı: $link"
[ -z "${GITHUB_STEP_SUMMARY:-}" ] || echo "### Threads: $link" >> "$GITHUB_STEP_SUMMARY"

# keep the token alive (works once it is 24 h old) and warn before it ends
new=$(curl -s -G "$G/refresh_access_token" --data-urlencode "grant_type=th_refresh_token" --data-urlencode "access_token=$THREADS_TOKEN" | jq -r '.access_token // empty' || true)
[ -z "$new" ] || [ "$new" = "$THREADS_TOKEN" ] || { echo "::add-mask::$new"; echo "Yeniləmə başqa token qaytardı, köhnəsi öz tarixində bitəcək"; }
exp=$(api v1.0/debug_token --data-urlencode "input_token=$THREADS_TOKEN" | jq -r '.data.expires_at // empty' || true)
if [ -n "$exp" ]; then
  echo "Token bitir: $(date -u -d "@$exp" +%F)"
  [ $((exp - $(date +%s))) -gt 864000 ] || echo "::warning::THREADS_TOKEN 10 gündən az qalıb, yenisini əlavə edin"
else echo "Token müddəti oxunmadı"; fi
