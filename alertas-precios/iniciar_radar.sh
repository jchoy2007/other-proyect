#!/usr/bin/env bash
# Radar de precios en Mac/Linux. Se reinicia solo si se cae.
#   export KEEPA_KEY=...   export NTFY_TOPIC=...
#   export TELEGRAM_CANAL_TOKEN=... TELEGRAM_CANAL=@tu_canal
#   export X_API_KEY=... X_API_SECRET=... X_ACCESS_TOKEN=... X_ACCESS_SECRET=...
cd "$(dirname "$0")"
while true; do
  python3 alertas.py radar
  echo "El radar se detuvo. Reiniciando en 10 s..."; sleep 10
done
