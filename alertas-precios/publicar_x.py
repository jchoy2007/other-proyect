"""Publicación automática de ofertas en X (Twitter) con la API oficial v2.

Claves (de developer.x.com, app con permiso "Read and write"):
  X_API_KEY, X_API_SECRET           → "API Key and Secret" (consumer keys)
  X_ACCESS_TOKEN, X_ACCESS_SECRET   → "Access Token and Secret" de TU cuenta, generados DESPUÉS de activar "Read and write"
Sin claves, el texto se guarda en publicaciones_x.log en lugar de publicarse (modo ensayo).

Costo (X cobra por uso desde 2026): ~0,015 USD por publicación sin enlace y ~0,20 USD con enlace.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
ENSAYO = RAIZ / "publicaciones_x.log"
URL_POST = "https://api.x.com/2/tweets"


def _pct(s: str) -> str:
    return urllib.parse.quote(str(s), safe="~-._")


def firma_oauth1(metodo: str, url: str, params: dict, consumer_secret: str, token_secret: str) -> str:
    """Firma HMAC-SHA1 de OAuth 1.0a (RFC 5849). Con JSON en el cuerpo, solo se firman los parámetros oauth_* y de la URL."""
    pares = sorted((_pct(k), _pct(v)) for k, v in params.items())
    cadena_params = "&".join(f"{k}={v}" for k, v in pares)
    base = "&".join([metodo.upper(), _pct(url), _pct(cadena_params)])
    clave = f"{_pct(consumer_secret)}&{_pct(token_secret)}"
    return base64.b64encode(hmac.new(clave.encode(), base.encode(), hashlib.sha1).digest()).decode()


def encabezado_oauth(metodo: str, url: str, extra: dict | None = None) -> str:
    oauth = {
        "oauth_consumer_key": os.environ["X_API_KEY"],
        "oauth_nonce": secrets.token_hex(16),
        "oauth_signature_method": "HMAC-SHA1",
        "oauth_timestamp": str(int(time.time())),
        "oauth_token": os.environ["X_ACCESS_TOKEN"],
        "oauth_version": "1.0",
    }
    oauth["oauth_signature"] = firma_oauth1(metodo, url, {**oauth, **(extra or {})}, os.environ["X_API_SECRET"], os.environ["X_ACCESS_SECRET"])
    return "OAuth " + ", ".join(f'{_pct(k)}="{_pct(v)}"' for k, v in sorted(oauth.items()))


def hay_claves() -> bool:
    return all(os.environ.get(k) for k in ("X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_SECRET"))


def publicar(texto: str) -> tuple[bool, str]:
    """Publica el texto. Devuelve (ok, id o error). Sin claves, lo deja en publicaciones_x.log."""
    if not hay_claves():
        with ENSAYO.open("a", encoding="utf-8") as f:
            f.write(f"--- {datetime.now():%Y-%m-%d %H:%M:%S} (ensayo, sin claves de X)\n{texto}\n\n")
        return True, "ensayo"
    req = urllib.request.Request(URL_POST, data=json.dumps({"text": texto}).encode(), method="POST",
                                 headers={"Authorization": encabezado_oauth("POST", URL_POST), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return True, json.loads(r.read())["data"]["id"]
    except urllib.error.HTTPError as e:
        return False, f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:300]}"
    except Exception as e:
        return False, str(e)


# ------------------------------------------------------------------ redacción
def _largo_x(texto: str) -> int:
    """X cuenta cada enlace como 23 caracteres."""
    return len(re.sub(r"https?://\S+", "x" * 23, texto))


def enlace_para_x(o: dict, cx: dict) -> str | None:
    modo = cx.get("enlace", "ninguno")
    url = o.get("url_producto") or o.get("url")
    if modo == "ninguno" or not url:
        return None
    m = re.search(r"/dp/([A-Z0-9]{10})", url)
    if o.get("tienda") == "amazon" and m:
        base = f"https://www.amazon.com/dp/{m.group(1)}"
        return f"{base}?tag={cx['tag_amazon']}" if modo == "afiliado" and cx.get("tag_amazon") else base
    if o.get("tienda") == "newegg" and modo == "afiliado" and cx.get("plantilla_newegg"):
        return cx["plantilla_newegg"].replace("{url}", urllib.parse.quote(url, safe=""))
    return url


def redactar(o: dict, ev: dict, cx: dict) -> str:
    tienda = o["tienda"].capitalize()
    if o.get("error"):
        cabeza = f"🚨 POSIBLE ERROR DE PRECIO en {tienda}"
    elif ev["veredicto"] == "VALE LA PENA":
        cabeza = f"🔥 OFERTA en {tienda}" + (f" · -{o['pct']:.0f}%" if o.get("pct") else "")
    else:
        cabeza = f"🎲 {tienda}: ficha dudosa, ojo"
    nombre = re.sub(r"\s+", " ", re.sub(r"\$[\d,.]+.*$", "", o["titulo"])).strip(" -–|:") or o["titulo"]
    lineas = [cabeza, "", nombre[:110]]
    if o.get("actual"):
        lineas.append(f"💲 ${o['actual']:,.2f}" + (f" (antes ${o['anterior']:,.2f})" if o.get("anterior") and not ev.get("error_cantidad") else ""))
    if ev.get("error_cantidad"):
        lineas.append("⚠️ La ficha promete varias unidades; lo normal es que llegue 1")
    if cx.get("mostrar_costo_panama") and ev.get("costo_panama") and ev.get("peso_lb"):
        lineas.append(f"🇵🇦 Puesto en Panamá ~${ev['costo_panama']:,.0f} ({ev['peso_lb']:.1f} lb por casillero)")
    enlace = enlace_para_x(o, cx)
    if enlace:
        lineas += ["", enlace]
    elif cx.get("texto_sin_enlace"):
        lineas += ["", cx["texto_sin_enlace"]]
    hashtags = " ".join(cx.get("hashtags", []))
    texto = "\n".join(lineas) + (f"\n{hashtags}" if hashtags else "")
    if cx.get("etiqueta_publicidad") and enlace and cx.get("enlace") == "afiliado":
        texto += f" {cx['etiqueta_publicidad']}"
    while _largo_x(texto) > 280 and len(nombre) > 30:  # recortar el nombre hasta que quepa
        nombre = nombre[: len(nombre) - 10]
        texto = texto.replace(lineas[2], nombre + "…", 1)
        lineas[2] = nombre + "…"
    return texto
