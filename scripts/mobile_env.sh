#!/usr/bin/env bash
# Write mobile/.env with the laptop's current LAN address (prefills the app's Server address field).
cd "$(dirname "$0")/.." || exit 1
ip=$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null)
[ -z "$ip" ] && { echo "No LAN address on en0/en1. Join the Wi-Fi or the phone hotspot first."; exit 1; }
echo "EXPO_PUBLIC_API_URL=http://$ip:${PORT:-8000}" > mobile/.env
echo "mobile/.env -> EXPO_PUBLIC_API_URL=http://$ip:${PORT:-8000}"
