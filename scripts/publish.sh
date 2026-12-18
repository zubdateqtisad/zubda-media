#!/usr/bin/env bash
# Publish one image or reel to Instagram (zubdateqtisad) via the Graph API.
# The token is injected by the environment's network secret for graph.facebook.com.
# Reels go to the Reels tab and the posts grid (share_to_feed) and are also shared as a story.
# Usage: publish.sh image|reel <path-in-repo> <caption-file> [--dry-run]
set -euo pipefail
TYPE=$1; FILE=$2; CAPTION_FILE=$3; DRY=${4:-}
IG=${IG_USER_ID:-17841464276975465}
API=https://graph.facebook.com/v21.0
URL="https://raw.githubusercontent.com/zubdateqtisad/zubda-media/${MEDIA_REF:-main}/$FILE"
curl -sfI "$URL" >/dev/null || { echo "Media not public yet: $URL" >&2; exit 1; }
if [ "$TYPE" = reel ]; then
  RES=$(curl -s -X POST "$API/$IG/media" --form-string media_type=REELS --form-string "video_url=$URL" \
        --form-string share_to_feed=true --form-string thumb_offset=${THUMB_MS:-5000} --form-string "caption=$(cat "$CAPTION_FILE")")
else
  RES=$(curl -s -X POST "$API/$IG/media" --form-string "image_url=$URL" --form-string "caption=$(cat "$CAPTION_FILE")")
fi
ID=$(echo "$RES" | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])') || { echo "$RES" >&2; exit 1; }
for i in $(seq 1 40); do
  S=$(curl -s "$API/$ID?fields=status_code" | python3 -c 'import sys,json;print(json.load(sys.stdin).get("status_code",""))')
  [ "$S" = FINISHED ] && break
  [ "$S" = ERROR ] && { curl -s "$API/$ID?fields=status" >&2; exit 1; }
  sleep 10
done
echo "container=$ID status=$S"
[ "$DRY" = --dry-run ] && exit 0
curl -s -X POST "$API/$IG/media_publish" --form-string "creation_id=$ID"; echo

# Every published reel is also shared as a story (owner's standing request, 15.12.2026),
# unless NO_STORY=1 (owner, 18.12.2026: no automatic story after the account restore, until further notice).
if [ "$TYPE" = reel ] && [ "$DRY" != --dry-run ] && [ "${NO_STORY:-0}" != 1 ]; then
  SRES=$(curl -s -X POST "$API/$IG/media" --form-string media_type=STORIES --form-string "video_url=$URL")
  SID=$(echo "$SRES" | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])') || { echo "story container failed: $SRES" >&2; exit 2; }
  for i in $(seq 1 40); do
    S=$(curl -s "$API/$SID?fields=status_code" | python3 -c 'import sys,json;print(json.load(sys.stdin).get("status_code",""))')
    [ "$S" = FINISHED ] && break; [ "$S" = ERROR ] && { echo "story processing failed" >&2; exit 2; }; sleep 10
  done
  echo "story:"; curl -s -X POST "$API/$IG/media_publish" --form-string "creation_id=$SID"; echo
fi
