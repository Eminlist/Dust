#!/usr/bin/env bash
# Publish a picture or .mp4 video to the Facebook Page: facebook.sh FILE CAPTION_FILE
# Needs FB_TOKEN (Page access token) and FB_PAGE_ID.
set -euo pipefail
G=https://graph.facebook.com/v21.0
FILE=$1; CAP=$2
fail() { echo "$2" | jq '.error | {message, code, error_subcode}' || true; echo "::error::$1"; exit 1; }

me=$(curl -s -G "$G/me" --data-urlencode "fields=id,name" --data-urlencode "access_token=$FB_TOKEN")
id=$(echo "$me" | jq -r '.id // empty')
[ -n "$id" ] || fail "FB_TOKEN işləmir" "$me"
[ "$id" = "$FB_PAGE_ID" ] || { echo "::error::FB_TOKEN səhifə tokeni deyil (id $id)"; exit 1; }
echo "Səhifə: $(echo "$me" | jq -r .name)"

exp=$(curl -s -G "$G/debug_token" --data-urlencode "input_token=$FB_TOKEN" --data-urlencode "access_token=$FB_TOKEN" | jq -r '.data.expires_at // "?"')
case "$exp" in 0) echo "Token müddətsizdir";; '?') echo "Token müddəti oxunmadı";; *) echo "::warning::Token bitir: $(date -u -d "@$exp" +%F)";; esac

if [[ "$FILE" == *.mp4 ]]; then
  res=$(curl -s -X POST "https://graph-video.facebook.com/v21.0/$FB_PAGE_ID/videos" -F "source=@$FILE" -F "description=<$CAP" --form-string "access_token=$FB_TOKEN")
else
  res=$(curl -s -X POST "$G/$FB_PAGE_ID/photos" -F "source=@$FILE" -F "message=<$CAP" --form-string "access_token=$FB_TOKEN")
fi
post=$(echo "$res" | jq -r '.post_id // .id // empty')
[ -n "$post" ] || fail "Facebook postu alınmadı" "$res"
echo "Paylaşıldı: https://www.facebook.com/$post"
[ -z "${GITHUB_STEP_SUMMARY:-}" ] || echo "### Facebook: https://www.facebook.com/$post" >> "$GITHUB_STEP_SUMMARY"
