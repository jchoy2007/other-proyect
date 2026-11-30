#!/usr/bin/env bash
# Radar de precios en Mac/Linux. Se reinicia solo si se cae.
#   export KEEPA_KEY=...   export NTFY_TOPIC=...
cd "$(dirname "$0")"
while true; do
  python3 alertas.py radar
  echo "El radar se detuvo. Reiniciando en 10 s..."; sleep 10
done
