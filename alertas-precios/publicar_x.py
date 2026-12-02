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


def enlace_publico(o: dict, conf: dict) -> tuple[str | None, bool]:
    """(enlace al producto, ¿es de afiliado?). Con tag_amazon / plantilla_newegg configurados, el enlace es de afiliado."""
    url = o.get("url_producto") or o.get("url")
    if not url:
        return None, False
    m = re.search(r"/dp/([A-Z0-9]{10})", url)
    if o.get("tienda") == "amazon" and m:
        base = f"https://www.amazon.com/dp/{m.group(1)}"
        return (f"{base}?tag={conf['tag_amazon']}", True) if conf.get("tag_amazon") else (base, False)
    if o.get("tienda") == "newegg" and conf.get("plantilla_newegg") and "newegg.com" in url:
        return conf["plantilla_newegg"].replace("{url}", urllib.parse.quote(url, safe="")), True
    return url, False


def nombre_limpio(titulo: str) -> str:
    """Quita del título el precio y lo que viene después ('$59.97 (Reg. $160) + Free Shipping')."""
    return re.sub(r"\s+", " ", re.sub(r"\$[\d,.]+.*$", "", titulo)).strip(" -–|:") or titulo


def cabecera(o: dict, ev: dict) -> str:
    tienda = o["tienda"].capitalize()
    if o.get("error"):
        return f"🚨 POSIBLE ERROR DE PRECIO en {tienda}"
    if ev["veredicto"] == "APUESTA":
        return f"🎲 {tienda}: ficha dudosa, ojo"
    return f"🔥 OFERTA en {tienda}" + (f" · -{o['pct']:.0f}%" if o.get("pct") else "")


def redactar(o: dict, ev: dict, cx: dict) -> str:
    """Texto para X. Modos de cx['enlace']: 'producto' (enlace a la oferta, de afiliado si hay tag) o 'telegram'
    (sin enlace: invita a unirse al canal de Telegram, que sale más barato en X)."""
    nombre = nombre_limpio(o["titulo"])
    lineas = [cabecera(o, ev), "", nombre[:110]]
    if o.get("actual"):
        lineas.append(f"💲 ${o['actual']:,.2f}" + (f" (antes ${o['anterior']:,.2f})" if o.get("anterior") and not ev.get("error_cantidad") else ""))
    if ev.get("error_cantidad"):
        lineas.append("⚠️ La ficha promete varias unidades; lo normal es que llegue 1")
    enlace, afiliado = enlace_publico(o, cx) if cx.get("enlace", "producto") == "producto" else (None, False)
    if enlace:
        lineas += ["", enlace]
        if cx.get("texto_extra"):
            lineas.append(cx["texto_extra"])
    elif cx.get("texto_telegram"):
        lineas += ["", cx["texto_telegram"]]
    etiquetas = list(cx.get("hashtags", [])) + ([f"#{o['tienda'].capitalize()}"] if cx.get("hashtag_tienda", True) else [])
    if afiliado and cx.get("etiqueta_publicidad"):
        etiquetas.append(cx["etiqueta_publicidad"])
    texto = "\n".join(lineas) + ("\n" + " ".join(etiquetas) if etiquetas else "")
    while _largo_x(texto) > 280 and len(nombre) > 30:  # recortar el nombre hasta que quepa
        anterior = lineas[2]
        nombre = nombre[: len(nombre) - 10]
        lineas[2] = nombre + "…"
        texto = texto.replace(anterior, lineas[2], 1)
    return texto
