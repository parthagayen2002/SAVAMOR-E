#!/bin/zsh
# Builds Savamore in Release mode and installs it on the iPhone plugged into this Mac, signed with
# a free Apple ID ("Personal Team"). Apple limits free installs to 7 days: run this again to renew.
# Your data is on the server, so reinstalling loses nothing.
#
# Needs (one-time): Xcode signed in to your Apple ID, CocoaPods (brew install cocoapods), the
# iPhone connected by cable, trusted, with Developer Mode on. See mobile/README.md.
set -euo pipefail

cd "$(dirname "$0")/.."
export PATH="$HOME/.local/node22/bin:/opt/homebrew/bin:$PATH"
export SAVAMORE_FREE_APPLE_TEAM=1   # leaves out push, which free teams can't sign (app.config.js)
export EXPO_PUBLIC_API_URL="${EXPO_PUBLIC_API_URL:-https://savamore-api.onrender.com}"
export NODE_ENV=production

TEAM=$(defaults read com.apple.dt.Xcode IDEProvisioningTeamByIdentifier 2>/dev/null |
  grep -o 'teamID = [A-Z0-9]*' | head -1 | awk '{print $3}' || true)
[[ -n "$TEAM" ]] || { echo "No Apple ID in Xcode: Xcode → Settings → Apple Accounts → +"; exit 1; }

DEVICES_JSON=$(mktemp)
xcrun devicectl list devices --json-output "$DEVICES_JSON" >/dev/null 2>&1 || true
DEVICE=$(python3 -c '
import json, sys
for d in json.load(open(sys.argv[1]))["result"]["devices"]:
    hw, conn = d.get("hardwareProperties", {}), d.get("connectionProperties", {})
    if hw.get("deviceType") == "iPhone" and conn.get("pairingState") == "paired":
        print(hw.get("udid", "")); break
' "$DEVICES_JSON" 2>/dev/null || true)
rm -f "$DEVICES_JSON"
[[ -n "$DEVICE" ]] || { echo "No iPhone found: plug it in, unlock it, tap Trust, turn on Developer Mode"; exit 1; }
echo "→ iPhone $DEVICE, API $EXPO_PUBLIC_API_URL"

echo "→ Generating the iOS project (ios/ is generated, never committed or edited by hand)"
cp package.json ios-install.package.json.bak   # prebuild rewrites the "android" script; put it back
npx expo prebuild --platform ios --clean >/dev/null
mv ios-install.package.json.bak package.json

echo "→ Building (first time ~10–15 min)"
LOG=ios/build/xcodebuild.log
mkdir -p ios/build
if ! xcodebuild -workspace ios/Savamore.xcworkspace -scheme Savamore -configuration Release \
  -destination "id=$DEVICE" -derivedDataPath ios/build -allowProvisioningUpdates \
  DEVELOPMENT_TEAM="$TEAM" CODE_SIGN_STYLE=Automatic build >"$LOG" 2>&1; then
  grep -E "error:" "$LOG" | sort -u | head -20
  echo "Build failed; full log: mobile/$LOG"
  exit 1
fi

echo "→ Installing"
xcrun devicectl device install app --device "$DEVICE" ios/build/Build/Products/Release-iphoneos/Savamore.app | head -2
echo "✔ Installed. It opens for 7 days from today; run 'npm run ios:install' again to renew."
