"""Radar de bajadas de precio y errores de precio de Amazon US y Newegg US, con aviso inmediato al teléfono.

  python alertas.py prueba       → manda una notificación de prueba
  python alertas.py radar        → MODO RÁPIDO: vigila todas las fuentes sin parar, cada una a su ritmo
  python alertas.py descubrir    → una sola pasada por los feeds (para tareas programadas)
  python alertas.py vigilar      → una sola pasada por tu lista de productos

Fuentes (de la más rápida a la más lenta):
  Keepa Deals (KEEPA_KEY)       caídas de precio en todo Amazon US, minutos después del cambio
  Tus productos                 consulta directa a Amazon/Newegg cada ~60 s (desde tu PC)
  Slickdeals foro Hot Deals     publicaciones nuevas, cada 20 s
  Reddit r/buildapcsales…       publicaciones nuevas, cada 30 s (desde tu PC)

Configuración en config.json (ver config.ejemplo.json). Variables: NTFY_TOPIC, KEEPA_KEY, TELEGRAM_TOKEN, TELEGRAM_CHAT.
Solo usa la biblioteca estándar de Python 3.9+.
"""
from __future__ import annotations

import base64
import csv
import html
import json
import os
import random
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import evaluador
import publicar_x

RAIZ = Path(__file__).resolve().parent
CONFIG = RAIZ / "config.json"
ESTADO = RAIZ / "estado.json"
REGISTRO = RAIZ / "registro_alertas.csv"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
# Solo frases que de verdad indican error de precio ("glitch" solo no: hay productos llamados "Glitch Berry", "Glitch Ditch"…)
PALABRAS_ERROR = re.compile(r"\b(price|pricing)\s*(error|glitch|mistake)|error\s*de\s*precio|\bmispric|\blikely\s+typo\b|\blisting\s+error\b", re.I)
TIENDAS = {"amazon": re.compile(r"amazon\.com\b|\bamazon\b|\bamzn\b", re.I), "newegg": re.compile(r"newegg\.com\b|\bnewegg\b", re.I)}
BLOQUEO = threading.Lock()


# ------------------------------------------------------------------ utilidades
def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def leer_config() -> dict:
    base = json.loads((RAIZ / "config.ejemplo.json").read_text(encoding="utf-8"))
    if CONFIG.exists():
        propia = json.loads(CONFIG.read_text(encoding="utf-8"))
        for k, v in propia.items():
            base[k] = {**base[k], **v} if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return base


def leer_estado() -> dict:
    if ESTADO.exists():
        try:
            e = json.loads(ESTADO.read_text(encoding="utf-8"))
            e.setdefault("fuentes_iniciadas", [])
            return e
        except json.JSONDecodeError:
            pass
    return {"vistos": {}, "precios": {}, "fuentes_iniciadas": []}


def guardar_estado(e: dict) -> None:
    limite = time.time() - 14 * 86400
    with BLOQUEO:
        e["vistos"] = {k: v for k, v in e["vistos"].items() if v > limite}
        tmp = ESTADO.with_suffix(".tmp")
        tmp.write_text(json.dumps(e, indent=1, ensure_ascii=False), encoding="utf-8")
        tmp.replace(ESTADO)


def obtener(url: str, timeout: int = 15, encabezados: dict | None = None, datos: bytes | None = None) -> tuple[int, str]:
    req = urllib.request.Request(url, data=datos, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9", **(encabezados or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        try:
            cuerpo = e.read().decode("utf-8", "replace")
        except Exception:
            cuerpo = ""
        return e.code, cuerpo
    except Exception as e:
        return 0, str(e)


def precio_de(texto: str) -> float | None:
    m = re.search(r"\$\s?(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)", texto)
    return float(m.group(1).replace(",", "")) if m else None


def descuento_de(texto: str) -> tuple[float | None, float | None, float | None]:
    """(precio actual, precio anterior, % de descuento) a partir de textos como '$49.99 (Reg. $199.99)' o '75% off'."""
    actual = precio_de(texto)
    anterior = None
    m = re.search(r"(?:reg\.?|was|list(?:\s*price)?|msrp|retail|orig(?:inal)?\.?|compare(?:\s*at)?|typical(?:\s*price)?)[:\s]*\$\s?(\d[\d,]*(?:\.\d{1,2})?)", texto, re.I)
    if m:
        anterior = float(m.group(1).replace(",", ""))
    pct = None
    m = re.search(r"(\d{2})\s?%\s*off", texto, re.I)
    if m:
        pct = float(m.group(1))
    if actual and anterior and anterior > actual:
        pct = max(pct or 0, round((1 - actual / anterior) * 100, 1))
    return actual, anterior, pct


def tienda_de(texto: str) -> str | None:
    for nombre, rx in TIENDAS.items():
        if rx.search(texto or ""):
            return nombre
    return None


def asin_de(url: str) -> str | None:
    m = re.search(r"/(?:dp|gp/product|gp/aw/d|o/ASIN)/([A-Z0-9]{10})", url or "", re.I)
    return m.group(1).upper() if m else None


def item_newegg(url: str) -> str | None:
    m = re.search(r"/p/([A-Za-z0-9-]{6,})", url or "") or re.search(r"[?&]Item=([A-Za-z0-9-]{6,})", url or "", re.I)
    return m.group(1) if m else None


def enlace_compra(tienda: str, url: str) -> str | None:
    """Enlace que mete el producto directo al carrito (un toque desde la notificación)."""
    if tienda == "amazon" and asin_de(url):
        return f"https://www.amazon.com/gp/aws/cart/add.html?ASIN.1={asin_de(url)}&Quantity.1=1"
    if tienda == "newegg" and item_newegg(url):
        return f"https://secure.newegg.com/Shopping/AddtoCart.aspx?Submit=ADD&ItemList={item_newegg(url)}"
    return None


def hace(segundos: float | None) -> str:
    if segundos is None or segundos < 0:
        return ""
    if segundos < 90:
        return f"{segundos:.0f} s"
    if segundos < 5400:
        return f"{segundos / 60:.0f} min"
    return f"{segundos / 3600:.1f} h"


# ------------------------------------------------------------------ notificaciones
def notificar(cfg: dict, titulo: str, mensaje: str, url: str = "", prioridad: int = 3, etiquetas: str = "moneybag", comprar: str | None = None) -> None:
    tema = os.environ.get("NTFY_TOPIC") or cfg.get("ntfy_topic")
    if tema:
        servidor = cfg.get("ntfy_servidor", "https://ntfy.sh").rstrip("/")
        enc = {"Title": "=?UTF-8?B?" + base64.b64encode(titulo.encode()).decode() + "?=", "Priority": str(prioridad), "Tags": etiquetas}
        acciones = []
        if comprar:
            acciones.append(f"view, Comprar ya, {comprar}")
        if url:
            enc["Click"] = url
            acciones.append(f"view, Ver, {url}")
        if acciones:
            enc["Actions"] = "; ".join(acciones)
        token = os.environ.get("NTFY_TOKEN")  # opcional: cuenta de ntfy con límites más altos
        if token:
            enc["Authorization"] = f"Bearer {token}"
        # Un aviso perdido es lo peor que puede pasar: reintentar si ntfy limita (429) o falla la red
        for intento, espera in enumerate((0, 1, 3, 6, 12)):
            time.sleep(espera)
            req = urllib.request.Request(f"{servidor}/{urllib.parse.quote(tema)}", data=mensaje.encode("utf-8"), headers=enc, method="POST")
            try:
                urllib.request.urlopen(req, timeout=10).read()
                break
            except urllib.error.HTTPError as e:
                if e.code not in (429, 500, 502, 503, 504):
                    log(f"ntfy falló: HTTP {e.code}")
                    break
                log(f"ntfy respondió {e.code}, reintento {intento + 1}")
            except Exception as e:
                log(f"ntfy falló ({e}), reintento {intento + 1}")
    tok, chat = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT")
    if tok and chat:
        texto = f"{titulo}\n{mensaje}\n{comprar or url}"
        datos = urllib.parse.urlencode({"chat_id": chat, "text": texto}).encode()
        try:
            urllib.request.urlopen(f"https://api.telegram.org/bot{tok}/sendMessage", data=datos, timeout=10).read()
        except Exception as e:
            log(f"Telegram falló: {e}")


def anotar_registro(o: dict, motivo: str, ev: dict | None = None) -> None:
    nuevo = not REGISTRO.exists()
    ev = ev or {}
    with BLOQUEO, REGISTRO.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if nuevo:
            w.writerow(["detectado_utc", "fuente", "tienda", "motivo", "veredicto", "ganancia_peor", "ganancia_mejor", "pct", "precio",
                        "antiguedad_en_fuente", "titulo", "url"])
        w.writerow([datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), o["fuente"], o["tienda"], motivo, ev.get("veredicto", ""),
                    ev.get("ganancia_peor", ""), ev.get("ganancia_mejor", ""), o.get("pct") or "", o.get("actual") or "",
                    hace(o.get("edad")), o["titulo"][:150], o.get("url_producto") or o["url"]])


def resolver_producto(o: dict) -> None:
    """Para ofertas de Slickdeals de Amazon: el botón "See Deal" de la página trae el ASIN (data-aps-asin)."""
    if o.get("url_producto") or "slickdeals.net/f/" not in o["url"] or o["tienda"] != "amazon":
        return
    st, pagina = obtener(o["url"], timeout=8)
    m = re.search(r'data-qa-ddp-seedeal-button[^>]*data-aps-asin="([A-Z0-9]{10})"', pagina) or re.search(r'data-aps-asin="([A-Z0-9]{10})"', pagina)
    if m:
        o["url_producto"] = f"https://www.amazon.com/dp/{m.group(1)}"


def avisar(cfg: dict, estado: dict, o: dict, motivo: str) -> bool:
    with BLOQUEO:
        if o["id"] in estado["vistos"]:
            return False
        estado["vistos"][o["id"]] = time.time()
    try:
        resolver_producto(o)
    except Exception:
        pass
    # Ficha del producto: Keepa para Amazon (3 fichas), Newegg directo (desde tu PC). Trae peso, valor normal, demanda…
    k = None
    asin = o.get("asin") or asin_de(o.get("url_producto") or o["url"])
    if o["tienda"] == "amazon" and asin and os.environ.get("KEEPA_KEY"):
        k = evaluador.datos_keepa(asin, os.environ["KEEPA_KEY"])
        if k and k.get("rootCat"):
            o["rootCat"] = k["rootCat"]
    elif o["tienda"] == "newegg":
        item = item_newegg(o.get("url_producto") or o["url"])
        k = evaluador.datos_newegg(item) if item else None
    intereses = evaluador.intereses_de(o, cfg)
    if cfg.get("solo_intereses") and not intereses:
        log(f"Descartada (fuera de tus intereses): {o['titulo'][:70]}")
        return False
    ev = evaluador.evaluar(o, cfg, k)
    pct = o.get("pct") or 0
    importante = o.get("error") or motivo == "busqueda" or pct >= 70
    descartar = (ev["veredicto"] in ("NO VALE", "MARGEN BAJO") and not cfg["reventa"].get("avisar_no_vale") and motivo != "busqueda") or \
                (ev["veredicto"] == "REVISAR" and not importante)
    if descartar:
        anotar_registro(o, f"{motivo} · descartada: {ev['veredicto']}", ev)
        log(f"Descartada ({ev['veredicto']}): {o['titulo'][:70]}")
        return False
    tienda = o["tienda"].capitalize()
    de_interes = bool(intereses)
    prioridad = 5 if (importante or (de_interes and ev["veredicto"] in ("VALE LA PENA", "APUESTA"))) else 4 if ev["veredicto"] in ("VALE LA PENA", "APUESTA") else 3
    emojis = "".join(i.get("emoji", "") for i in cfg.get("intereses", []) if i["nombre"] in intereses)
    etiqueta = "🚨 POSIBLE ERROR · " if o.get("error") else f"🎯 {o.get('busqueda')} · " if motivo == "busqueda" else (f"-{pct:.0f}% · " if pct else "")
    titulo = f"{ev['emoji']} {ev['veredicto']} · {emojis + ' ' if emojis else ''}{etiqueta}{tienda}"
    tags = {"VALE LA PENA": "white_check_mark", "APUESTA": "game_die", "REVISAR": "mag"}.get(ev["veredicto"], "chart_with_downwards_trend")
    lineas = [o["titulo"][:160]] + ev["lineas"]
    origen = f"{o['fuente']}"
    if o.get("edad") is not None:
        origen += f" · el cambio/publicación fue hace {hace(o['edad'])}"
    lineas.append(origen)
    producto = o.get("url_producto") or o["url"]
    comprar = enlace_compra(o["tienda"], producto) if cfg.get("boton_comprar", True) else None
    notificar(cfg, titulo, "\n".join(lineas), producto, prioridad, tags, comprar)
    anotar_registro(o, motivo, ev)
    log(f"AVISO {titulo} | {o['titulo'][:80]} | {origen}")
    publicar_en_x(cfg, estado, o, ev, intereses)
    return True


def publicar_en_x(cfg: dict, estado: dict, o: dict, ev: dict, intereses: list) -> None:
    cx = cfg.get("x", {})
    if not cx.get("activo"):
        return
    if ev["veredicto"] not in cx.get("veredictos", []):
        return
    if cx.get("solo_intereses") and not intereses:
        return
    if o.get("edad") is not None and o["edad"] > cx.get("edad_maxima_minutos", 60) * 60:
        return  # no publicar ofertas viejas: daña la reputación de la cuenta
    hoy = datetime.now().strftime("%Y-%m-%d")
    with BLOQUEO:
        cuenta = estado.setdefault("x_publicadas", {})
        if cuenta.get(hoy, 0) >= cx.get("max_por_dia", 10):
            log("X: límite diario de publicaciones alcanzado")
            return
        cuenta[hoy] = cuenta.get(hoy, 0) + 1
        for d in [d for d in cuenta if d != hoy]:
            cuenta.pop(d)
    ok, res = publicar_x.publicar(publicar_x.redactar(o, ev, cx))
    log(f"X: {'publicado ' + res if ok else 'falló: ' + res}")


def motivo_de(cfg: dict, o: dict) -> str | None:
    """Devuelve por qué avisar ('error', 'busqueda', 'descuento') o None."""
    if o["tienda"] not in cfg["tiendas"]:
        return None
    if o.get("edad") is not None and o["edad"] > cfg.get("edad_maxima_horas", 6) * 3600:
        return None  # publicación vieja (las búsquedas de Slickdeals traen ofertas de hace semanas)
    t = o["titulo"].lower()
    if any(p.lower() in t for p in cfg.get("excluir", [])):
        return None
    if cfg.get("solo_intereses") and not evaluador.intereses_de(o, cfg):
        return None
    if o.get("error"):
        return "error"
    for b in cfg.get("buscar", []):
        palabras = [p.lower() for p in b["texto"].split()]
        if all(p in t for p in palabras):
            if b.get("precio_max") is None or (o.get("actual") and o["actual"] <= b["precio_max"]):
                o["busqueda"] = b["texto"]
                return "busqueda"
    if (o.get("pct") or 0) >= cfg["descuento_minimo"] and (o.get("actual") or 0) >= cfg.get("precio_minimo", 0):
        if not cfg.get("solo_busquedas"):
            return "descuento"
    return None


# ------------------------------------------------------------------ fuentes
def _rss_slickdeals(url: str, fuente: str) -> list[dict]:
    st, xml = obtener(url)
    if st != 200:
        raise RuntimeError(f"HTTP {st}")
    ofertas = []
    ahora = time.time()
    for item in re.findall(r"<item>(.*?)</item>", xml, re.S):
        def campo(tag):
            m = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", item, re.S)
            return html.unescape(re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", m.group(1), flags=re.S)).strip() if m else ""
        titulo, enlace, contenido = campo("title"), campo("link").split("?")[0], campo("content:encoded")
        slug = re.search(r'data-store-slug="([^"]+)"', contenido)
        tienda = tienda_de(slug.group(1) if slug else "") or tienda_de(titulo)
        if not tienda:
            continue
        texto = titulo + " " + re.sub(r"<[^>]+>", " ", contenido)[:800]
        # Slickdeals muestra el enlace de Newegg recortado ("newegg.com/…6888026010"): los 10 últimos caracteres
        # del código de artículo N82E1xxxxxxxxxx bastan para reconstruirlo
        neg = re.search(r"newegg\.com/[^\s<]*?\.\.\.(\d{10})\b", html.unescape(contenido))
        actual, anterior, pct = descuento_de(texto)
        try:
            edad = ahora - parsedate_to_datetime(campo("pubDate")).timestamp()
        except Exception:
            edad = None
        ofertas.append({"id": "sd:" + enlace, "fuente": fuente, "tienda": tienda, "titulo": titulo, "url": enlace,
                        "url_producto": f"https://www.newegg.com/p/N82E1{neg.group(1)}" if (tienda == "newegg" and neg) else None,
                        "actual": actual, "anterior": anterior, "pct": pct, "error": bool(PALABRAS_ERROR.search(texto)), "edad": edad})
    return ofertas


def fuente_slickdeals_rapido(cfg: dict) -> list[dict]:
    # Foro "Hot Deals": cada publicación nueva aparece aquí en el mismo minuto
    return _rss_slickdeals("https://slickdeals.net/newsearch.php?forumchoice%5B%5D=9&searcharea=deals&searchin=first&rss=1", "Slickdeals (nuevas)")


def fuente_slickdeals_busquedas(cfg: dict) -> list[dict]:
    ofertas = []
    for q in ("price error", "pricing error", "glitch", "newegg"):
        ofertas += _rss_slickdeals(f"https://slickdeals.net/newsearch.php?q={urllib.parse.quote_plus(q)}&searcharea=deals&searchin=first&rss=1", "Slickdeals")
    return ofertas


def fuente_reddit(cfg: dict) -> list[dict]:
    ofertas = []
    ahora = time.time()
    for sub in cfg.get("subreddits", ["buildapcsales", "deals"]):
        st, txt = obtener(f"https://www.reddit.com/r/{sub}/new.json?limit=50", encabezados={"User-Agent": "alertas-precios/2.0 (uso personal)"})
        if st != 200:
            raise RuntimeError(f"r/{sub} HTTP {st} (Reddit bloquea servidores; desde tu PC funciona)")
        for h in json.loads(txt)["data"]["children"]:
            d = h["data"]
            url = d.get("url") or ""
            tienda = tienda_de(url) or tienda_de(d.get("title", ""))
            if not tienda:
                continue
            actual, anterior, pct = descuento_de(d.get("title", ""))
            ofertas.append({"id": "rd:" + d["id"], "fuente": f"r/{sub}", "tienda": tienda, "titulo": d.get("title", ""),
                            "url": url or f"https://reddit.com{d['permalink']}", "actual": actual, "anterior": anterior, "pct": pct,
                            "error": bool(PALABRAS_ERROR.search(f"{d.get('title', '')} {d.get('link_flair_text') or ''}")),
                            "edad": ahora - d.get("created_utc", ahora)})
    return ofertas


KEEPA_EPOCA_MIN = 21_564_000  # minutos Keepa → Unix: (t + 21564000) * 60
NOMBRE_TIPO = {0: "Amazon", 1: "Nuevo (terceros)", 9: "Warehouse", 8: "Lightning", 10: "Nuevo FBA"}
_keepa_info = {"refillRate": None, "tokensLeft": None}


def fuente_keepa(cfg: dict) -> list[dict]:
    """Caídas de precio en todo Amazon US (API oficial de Keepa, 5 fichas por consulta)."""
    clave = os.environ.get("KEEPA_KEY")
    if not clave:
        return []
    k = cfg["keepa"]
    ofertas = []
    ahora = time.time()
    for tipo in k["tipos_precio"]:
        consulta = {
            "page": 0, "domainId": 1, "priceTypes": [tipo], "dateRange": k["rango"], "sortType": 1,  # 1 = las más nuevas primero
            "isRangeEnabled": True, "deltaPercentRange": [max(10, int(cfg["descuento_minimo"])), 100],
            "currentRange": [int(cfg.get("precio_minimo", 0) * 100), int(k.get("precio_maximo", 20000) * 100)],
            "isFilterEnabled": True, "filterErotic": True, "singleVariation": True, "hasReviews": k.get("con_resenas", False), "minRating": -1,
        }
        if k.get("categorias"):
            consulta["includeCategories"] = k["categorias"]
        st, txt = obtener(f"https://api.keepa.com/deal?key={clave}", timeout=30, encabezados={"Content-Type": "application/json"},
                          datos=json.dumps(consulta).encode())
        if st != 200:
            raise RuntimeError(f"Keepa HTTP {st}: {txt[:200]}")
        r = json.loads(txt)
        _keepa_info.update(refillRate=r.get("refillRate"), tokensLeft=r.get("tokensLeft"))
        for d in (r.get("deals") or {}).get("dr", []):
            try:
                cur = d["current"][tipo]
                pct = d["deltaPercent"][k["rango"]][tipo]
                media90 = d["avg"][3][tipo] if len(d.get("avg", [])) > 3 else -1
            except (IndexError, KeyError, TypeError):
                continue
            if cur is None or cur <= 0:
                continue
            actual = cur / 100
            anterior = media90 / 100 if media90 and media90 > 0 else None
            pct90 = round((1 - actual / anterior) * 100, 1) if anterior and anterior > actual else None
            pct_final = max(abs(pct or 0), pct90 or 0)
            edad = ahora - (d["creationDate"] + KEEPA_EPOCA_MIN) * 60 if d.get("creationDate", -1) > 0 else None
            ofertas.append({"id": f"kp:{d['asin']}:{tipo}:{cur}", "fuente": f"Keepa · {NOMBRE_TIPO.get(tipo, tipo)}", "tienda": "amazon",
                            "asin": d["asin"], "rootCat": d.get("rootCat"),
                            "titulo": html.unescape(d.get("title") or d["asin"]), "url": f"https://www.amazon.com/dp/{d['asin']}",
                            "actual": actual, "anterior": anterior, "pct": pct_final, "error": pct_final >= cfg.get("pct_error", 80), "edad": edad})
    return ofertas


# ------------------------------------------------------------------ lista de productos (consulta directa)
_pausa_amazon = {"hasta": 0.0}


def precio_amazon(url: str) -> tuple[float | None, str]:
    asin = asin_de(url)
    clave = os.environ.get("KEEPA_KEY")
    if clave and asin:
        st, txt = obtener(f"https://api.keepa.com/product?key={clave}&domain=1&asin={asin}&stats=1", timeout=30)
        if st == 200:
            p = json.loads(txt)["products"][0]
            cur = p.get("stats", {}).get("current", [])
            vals = [v for v in (cur[0] if len(cur) > 0 else -1, cur[1] if len(cur) > 1 else -1) if v and v > 0]
            return (min(vals) / 100 if vals else None), p.get("title", asin)
    if time.time() < _pausa_amazon["hasta"]:
        return None, "Amazon en pausa por captcha"
    st, pagina = obtener(f"https://www.amazon.com/dp/{asin}?th=1&psc=1" if asin else url)
    if st != 200 or "api-services-support@amazon.com" in pagina or "validateCaptcha" in pagina:
        _pausa_amazon["hasta"] = time.time() + 600  # Amazon pidió captcha: esperar 10 min antes de volver a consultar
        return None, "Amazon pidió captcha o bloqueó; pausa de 10 min (usa KEEPA_KEY para evitarlo)"
    titulo = re.search(r'id="productTitle"[^>]*>\s*([^<]+)', pagina)
    m = re.search(r'class="a-price[^"]*priceToPay[^"]*"[\s\S]{0,300}?class="a-offscreen">\$([\d,]+\.\d{2})', pagina) or \
        re.search(r'id="corePrice(?:Display_desktop)?_feature_div"[\s\S]{0,2000}?class="a-offscreen">\$([\d,]+\.\d{2})', pagina)
    return (float(m.group(1).replace(",", "")) if m else None), (html.unescape(titulo.group(1).strip()) if titulo else url)


def precio_newegg(url: str) -> tuple[float | None, str]:
    item = item_newegg(url)
    if item:
        st, txt = obtener(f"https://www.newegg.com/product/api/ProductRealtime?ItemNumber={item}", encabezados={"Accept": "application/json"})
        if st == 200:
            try:
                d = json.loads(txt)["MainItem"]
                if d.get("Instock") is False:
                    return None, "agotado"
                return float(d["FinalPrice"]), d.get("Description", {}).get("Title", url)
            except (KeyError, ValueError, json.JSONDecodeError):
                pass
    st, pagina = obtener(url)
    if st != 200:
        return None, f"Newegg HTTP {st} (ejecútalo desde tu PC)"
    m = re.search(r'"price"\s*:\s*"?([\d.]+)', pagina) or re.search(r'itemprop="price"\s+content="([\d.]+)"', pagina)
    t = re.search(r'<h1 class="product-title">([^<]+)', pagina)
    return (float(m.group(1)) if m else None), (html.unescape(t.group(1).strip()) if t else url)


def revisar_producto(cfg: dict, estado: dict, p: dict) -> bool:
    url = p["url"]
    tienda = "amazon" if ("amazon." in url or "amzn." in url) else "newegg"
    precio, nombre = (precio_amazon if tienda == "amazon" else precio_newegg)(url)
    if precio is None:
        log(f"Sin precio {tienda}: {nombre[:70]}")
        return False
    with BLOQUEO:
        hist = estado["precios"].setdefault(url, [])
        ultimo = hist[-1][1] if hist else None
        minimo = min((x[1] for x in hist), default=None)
        hist.append([int(time.time()), precio])
        del hist[:-500]
    caida = round((1 - precio / ultimo) * 100, 1) if ultimo else 0
    objetivo = p.get("precio_objetivo")
    motivo = None
    if objetivo and precio <= objetivo and (ultimo is None or ultimo > objetivo):
        motivo = f"bajó de tu objetivo ${objetivo:,.2f}"
    elif ultimo and caida >= p.get("caida_pct", 10):
        motivo = f"cayó {caida:.0f}% desde la revisión anterior"
    elif minimo and precio < minimo * 0.97:
        motivo = "precio más bajo registrado"
    if not motivo:
        return False
    o = {"id": f"pr:{url}:{precio}", "fuente": "Tu lista", "tienda": tienda, "titulo": f"{nombre[:150]} — {motivo}", "url": url, "asin": asin_de(url),
         "actual": precio, "anterior": ultimo, "pct": caida, "error": caida >= cfg.get("pct_error", 80), "edad": None}
    with BLOQUEO:
        estado["vistos"].pop(o["id"], None)
    return avisar(cfg, estado, o, "busqueda")  # tu lista siempre avisa, con la evaluación incluida


# ------------------------------------------------------------------ ejecución
FUENTES = {
    "keepa": fuente_keepa,
    "slickdeals_rapido": fuente_slickdeals_rapido,
    "slickdeals_busquedas": fuente_slickdeals_busquedas,
    "reddit": fuente_reddit,
}


def pasada(cfg: dict, estado: dict, nombre: str, silenciar_primera: bool = True) -> int:
    ofertas = FUENTES[nombre](cfg)
    if silenciar_primera and nombre not in estado["fuentes_iniciadas"]:
        # Primera vez que corre esta fuente: memorizar lo que ya existe sin avisar
        with BLOQUEO:
            for o in ofertas:
                estado["vistos"].setdefault(o["id"], time.time())
            estado["fuentes_iniciadas"].append(nombre)
        log(f"{nombre}: primera pasada, {len(ofertas)} ofertas memorizadas sin avisar")
        return 0
    return sum(avisar(cfg, estado, o, m) for o in ofertas if (m := motivo_de(cfg, o)))


def hilo_fuente(cfg: dict, estado: dict, nombre: str, parar: threading.Event) -> None:
    intervalo = cfg["intervalos"][nombre]
    errores = 0
    while not parar.is_set():
        inicio = time.time()
        try:
            pasada(cfg, estado, nombre)
            errores = 0
        except Exception as e:
            errores += 1
            if errores in (1, 5) or errores % 30 == 0:
                log(f"{nombre}: {e}")
        espera = intervalo
        if nombre == "keepa" and _keepa_info["refillRate"]:
            # Ajustar el ritmo a las fichas de tu plan: cada consulta cuesta 5 fichas por tipo de precio
            costo = 5 * len(cfg["keepa"]["tipos_precio"])
            espera = max(intervalo, 60 * costo / _keepa_info["refillRate"])
        espera *= 1 if errores == 0 else min(10, 1 + errores)
        parar.wait(max(1.0, espera - (time.time() - inicio)) * random.uniform(0.9, 1.1))


def hilo_productos(cfg: dict, estado: dict, parar: threading.Event) -> None:
    productos = cfg.get("productos", [])
    if not productos:
        return
    intervalo = cfg["intervalos"]["productos"]
    while not parar.is_set():
        for p in productos:
            if parar.is_set():
                break
            try:
                revisar_producto(cfg, estado, p)
            except Exception as e:
                log(f"producto {p['url'][:50]}: {e}")
            parar.wait(cfg.get("pausa_entre_productos", 3) * random.uniform(0.7, 1.3))
        parar.wait(intervalo * random.uniform(0.85, 1.15))


def radar(cfg: dict) -> None:
    estado = leer_estado()
    parar = threading.Event()
    activos = [n for n in FUENTES if cfg["intervalos"].get(n)]
    if not os.environ.get("KEEPA_KEY"):
        activos = [n for n in activos if n != "keepa"]
        log("Sin KEEPA_KEY: Amazon solo se detecta por Slickdeals, Reddit y tu lista (Keepa es la fuente más rápida).")
    hilos = [threading.Thread(target=hilo_fuente, args=(cfg, estado, n, parar), daemon=True, name=n) for n in activos]
    hilos.append(threading.Thread(target=hilo_productos, args=(cfg, estado, parar), daemon=True, name="productos"))
    for h in hilos:
        h.start()
    log(f"Radar en marcha: {', '.join(f'{n} cada {cfg['intervalos'][n]}s' for n in activos)}, "
        f"{len(cfg.get('productos', []))} productos cada {cfg['intervalos']['productos']}s. Ctrl+C para salir.")
    try:
        while True:
            time.sleep(30)
            guardar_estado(estado)
    except KeyboardInterrupt:
        parar.set()
        guardar_estado(estado)
        log("Radar detenido.")


def main() -> None:
    args = sys.argv[1:]
    modo = args[0] if args else "radar"
    cfg = leer_config()
    if modo == "prueba":
        notificar(cfg, "✅ Radar de precios conectado", "Así llegará cada aviso. 'Comprar ya' mete el producto al carrito.",
                  "https://www.amazon.com/dp/B0CL5KNB9M", 4, "white_check_mark", enlace_compra("amazon", "https://www.amazon.com/dp/B0CL5KNB9M"))
        log("Notificación de prueba enviada")
    elif modo == "radar":
        radar(cfg)
    elif modo in ("descubrir", "vigilar", "todo"):
        estado = leer_estado()
        if modo in ("descubrir", "todo"):
            for n in FUENTES:
                try:
                    pasada(cfg, estado, n)
                except Exception as e:
                    log(f"{n}: {e}")
        if modo in ("vigilar", "todo"):
            for p in cfg.get("productos", []):
                revisar_producto(cfg, estado, p)
        guardar_estado(estado)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
