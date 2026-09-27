#!/usr/bin/env bash
# Start the API on all interfaces and print the URLs the phone can use.
# Works on the same Wi-Fi as the phone, or with the laptop joined to the phone's hotspot.
# If neither reaches the laptop (client isolation), run `make tunnel` in a second terminal.
cd "$(dirname "$0")/.." || exit 1
PORT=${PORT:-8000}
echo "CropCare server on port $PORT. Enter one of these in the app's Server address screen:"
for ifc in $(ifconfig -l); do
  ip=$(ipconfig getifaddr "$ifc" 2>/dev/null) && [ -n "$ip" ] && echo "  http://$ip:$PORT   ($ifc)"
done
echo "Check from the phone's browser: http://<address>:$PORT/health"
export PYTORCH_ENABLE_MPS_FALLBACK=1
APP=${APP:-app.main:app}
[ -f server/app/main.py ] || APP=hello:app          # phase 0 placeholder until the API exists
cd server && exec ../.venv/bin/python -m uvicorn "$APP" --host 0.0.0.0 --port "$PORT"
