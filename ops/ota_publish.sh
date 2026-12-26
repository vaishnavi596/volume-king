#!/usr/bin/env bash
# B703 (26 Dec): publish the phone's code package so that the phones ALWAYS find a whole one.
# Until now the old release was deleted first and the new one made after; on 26 Dec 00:34 GitHub refused the "create" and no package was left.
# Now the release ota-latest stays. The two new files go up beside the old ones under their own names, both are read back and compared, and
# only then the names are swapped; the old files are deleted last. If anything fails, the old package keeps its place and this step is red.
# While the names change (about a second) a phone finds either no manifest or a manifest whose bundle does not match its hash: it takes
# neither and asks again later (src/ota_boot.py checks zip and files). A swap that broke off is finished by the next run.
# Used by the B3 gate workflow (ota-publish). Needs GH_TOKEN, GITHUB_REPOSITORY, GITHUB_SHA.   ota_publish.sh bundle.zip manifest.json
set -euo pipefail
ZIP="$1"; MAN="$2"; TAG="ota-latest"; R="repos/$GITHUB_REPOSITORY"; N="${GITHUB_RUN_NUMBER:-0}-${GITHUB_RUN_ATTEMPT:-1}"
NOTES="Gate-verified src bundle for the in-app code updater (not an APK)."
D="$(mktemp -d)"; trap 'rm -rf "$D"' EXIT
if ! ID="$(gh api "$R/releases/tags/$TAG" --jq .id 2>/dev/null)"; then
  # no release at all (first time, or removed by hand): there is nothing old to protect
  gh release create "$TAG" "$ZIP" "$MAN" --target "$GITHUB_SHA" --prerelease --title "OTA code bundle" --notes "$NOTES"
  exit 0
fi
assets(){ gh api "$R/releases/$ID/assets?per_page=100" --jq '.[]|"\(.id) \(.name)"'; }
drop(){ gh api -X DELETE "$R/releases/assets/$1" >/dev/null; }
name(){ gh api -X PATCH "$R/releases/assets/$1" -f name="$2" >/dev/null; }
name3(){ local k; for k in 1 2 3; do name "$1" "$2" && return 0; sleep 3; done; return 1; }
id_of(){ assets | awk -v n="$1" '$2==n{print $1}' | head -n 1; }
# 1. the new files go up beside the old ones
cp "$ZIP" "$D/new-$N-bundle.zip"; cp "$MAN" "$D/new-$N-manifest.json"
gh release upload "$TAG" "$D/new-$N-bundle.zip" "$D/new-$N-manifest.json" --clobber
# 2. read back and compare
mkdir "$D/back"; gh release download "$TAG" --dir "$D/back" --pattern "new-$N-*"
cmp "$ZIP" "$D/back/new-$N-bundle.zip"; cmp "$MAN" "$D/back/new-$N-manifest.json"
NZ="$(id_of "new-$N-bundle.zip")"; NM="$(id_of "new-$N-manifest.json")"
[ -n "$NZ" ] && [ -n "$NM" ]
# 3. swap by names: old ones step aside (nothing is deleted yet), the new manifest comes last, when its bundle is in place.
#    If a call fails (each is tried three times) the old names are put back
OM="$(id_of manifest.json)"; OZ="$(id_of bundle.zip)"
swap(){ { [ -z "$OM" ] || name3 "$OM" "old-$N-manifest.json"; } && { [ -z "$OZ" ] || name3 "$OZ" "old-$N-bundle.zip"; } \
  && name3 "$NZ" bundle.zip && name3 "$NM" manifest.json; }
back(){ echo "swap failed, the old package keeps its place"
  name "$NM" "new-$N-manifest.json" || true; name "$NZ" "new-$N-bundle.zip" || true
  [ -z "$OZ" ] || name3 "$OZ" bundle.zip || true; [ -z "$OM" ] || name3 "$OM" manifest.json || true; }
swap || { back; exit 1; }
# 4. now the old files go, and leftovers of runs that broke off; this never fails the publish
assets | awk '$2 ~ /^(new|old)-/{print $1}' | while read -r a; do drop "$a" || true; done || true
gh release edit "$TAG" --notes "$NOTES Commit $GITHUB_SHA" >/dev/null 2>&1 || true
echo "published $TAG for $GITHUB_SHA"
