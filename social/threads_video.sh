#!/usr/bin/env bash
# Post a local video to Threads: threads_video.sh FILE CAPTION_FILE
# The video is not kept in the repo: it goes to a temporary branch, Threads reads it
# through jsDelivr (served as video/mp4), then the branch is removed.
set -euo pipefail
FILE=$1; CAP=$2
blob=$(git hash-object -w "$FILE")
tree=$(printf '100644 blob %s\tvideo.mp4\n' "$blob" | git mktree)
sha=$(git -c user.name=Eminlist -c user.email=152479686+Eminlist@users.noreply.github.com commit-tree "$tree" -m "tmp: video for Threads")
branch="tmp-threads-${GITHUB_RUN_ID:-$$}-${GITHUB_RUN_ATTEMPT:-1}"
git push -q origin "$sha:refs/heads/$branch"
trap 'git push -q origin ":refs/heads/$branch" || true' EXIT
url="https://cdn.jsdelivr.net/gh/$GITHUB_REPOSITORY@$sha/video.mp4"
for i in $(seq 1 12); do [ "$(curl -s -o /dev/null -w '%{http_code}' "$url")" = 200 ] && break; sleep 5; done
bash "$(dirname "$0")/threads.sh" VIDEO "$url" "$CAP"
