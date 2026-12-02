"""Publicación automática en tu canal de Telegram (gratis y sin límite de enlaces).

Preparación:
  1. En Telegram habla con @BotFather → /newbot → copia el token.
  2. Crea tu canal (público, con un @usuario) y agrega el bot como ADMINISTRADOR con permiso de publicar.
  3. Variables: TELEGRAM_CANAL_TOKEN=<token del bot>  TELEGRAM_CANAL=@tu_canal
Sin esas variables, el mensaje se guarda en publicaciones_telegram.log (modo ensayo).
"""
from __future__ import annotations

import html
import json
import os
import urllib.request
from datetime import datetime
from pathlib import Path

import publicar_x

RAIZ = Path(__file__).resolve().parent
ENSAYO = RAIZ / "publicaciones_telegram.log"


def redactar(o: dict, ev: dict, ct: dict) -> tuple[str, str | None]:
    """(texto en HTML de Telegram, enlace para el botón)."""
    def e(t: str) -> str:
        return html.escape(t, quote=False)  # Telegram solo exige escapar <, > y &
    enlace, afiliado = publicar_x.enlace_publico(o, ct)
    lineas = [f"<b>{e(publicar_x.cabecera(o, ev))}</b>", "", e(publicar_x.nombre_limpio(o["titulo"]))[:200]]
    if o.get("actual"):
        precio = f"💲 <b>${o['actual']:,.2f}</b>"
        if o.get("anterior") and not ev.get("error_cantidad"):
            precio += f"  <s>${o['anterior']:,.2f}</s>"
        lineas.append(precio)
    if ev.get("error_cantidad"):
        lineas.append("⚠️ La ficha promete varias unidades; lo normal es que llegue 1")
    if o.get("error"):
        lineas.append("⏱️ Los errores de precio duran minutos y la tienda puede cancelar el pedido")
    if enlace:
        lineas += ["", f'🛒 <a href="{html.escape(enlace)}">Ver oferta</a>']
    if afiliado and ct.get("aviso_afiliado"):
        lineas += ["", f"<i>{e(ct['aviso_afiliado'])}</i>"]
    return "\n".join(lineas), enlace


def hay_claves() -> bool:
    return bool(os.environ.get("TELEGRAM_CANAL_TOKEN") and os.environ.get("TELEGRAM_CANAL"))


def publicar(texto: str, enlace: str | None) -> tuple[bool, str]:
    if not hay_claves():
        with ENSAYO.open("a", encoding="utf-8") as f:
            f.write(f"--- {datetime.now():%Y-%m-%d %H:%M:%S} (ensayo, sin bot de Telegram)\n{texto}\n[botón] {enlace}\n\n")
        return True, "ensayo"
    datos = {"chat_id": os.environ["TELEGRAM_CANAL"], "text": texto, "parse_mode": "HTML", "link_preview_options": {"is_disabled": False}}
    if enlace:
        datos["reply_markup"] = {"inline_keyboard": [[{"text": "🛒 Ver oferta", "url": enlace}]]}
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_CANAL_TOKEN']}/sendMessage"
    req = urllib.request.Request(url, data=json.dumps(datos).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return True, str(json.loads(r.read())["result"]["message_id"])
    except urllib.error.HTTPError as ex:
        return False, f"HTTP {ex.code}: {ex.read().decode('utf-8', 'replace')[:300]}"
    except Exception as ex:
        return False, str(ex)
