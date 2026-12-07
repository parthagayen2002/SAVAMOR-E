#!/usr/bin/env bash
# Builds the home-screen web app for GitHub Pages into dist/ (the Pages workflow runs this too).
# The server address is built in and can't be changed in the app, so it is always set here.
set -euo pipefail
cd "$(dirname "$0")/.."

export WEB_BASE_URL="${WEB_BASE_URL:-/SAVAMOR-E}"
export EXPO_PUBLIC_API_URL="${EXPO_PUBLIC_API_URL:-https://savamore-api.onrender.com}"

rm -rf dist
npx expo export --platform web --clear
node scripts/finish-web-pages.mjs dist "$WEB_BASE_URL" "$EXPO_PUBLIC_API_URL"
