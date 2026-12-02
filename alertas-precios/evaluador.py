"""Evaluación de reventa: ¿vale la pena comprar esta oferta para revender?

Para cada oferta calcula:
  - si es tecnología (para ignorar lo demás),
  - si es un "error de cantidad" (la ficha dice 10 unidades pero lo normal es que llegue 1),
  - el valor normal por unidad (precio promedio de 90 días en Keepa, o el precio anterior que diga la oferta),
  - la ganancia al revender en el PEOR caso (llega 1 unidad) y en el MEJOR caso (llega lo que dice la ficha),
  - la demanda (ventas por mes, ranking) y quién vende (Amazon o terceros),
  - un veredicto: VALE LA PENA / APUESTA / NO VALE / REVISAR.
No compra nada: solo informa para que tú decidas.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request

# Categorías raíz de Amazon US que cuentan como tecnología
RAICES_TECNOLOGIA = {172282: "Electrónica", 541966: "Computadoras", 468642: "Videojuegos", 2335752: "Celulares"}
PALABRAS_TECNOLOGIA = re.compile(
    r"\b(rtx|gtx|radeon|rx\s?\d{4}|geforce|gpu|graphics card|tarjeta de video|ryzen|threadripper|intel core|core ultra|core i[3579]|cpu|processor|"
    r"motherboard|placa base|x870|b850|b650|x670|z890|z790|b760|am5|lga ?1851|lga ?1700|ddr5|ddr4|ram|memory kit|ssd|nvme|m\.2|hard drive|hdd|"
    r"monitor|oled|qd-oled|gaming|laptop|notebook|macbook|chromebook|ipad|iphone|galaxy|pixel|airpods|headphones|earbuds|tv\b|television|"
    r"ps5|playstation|xbox|nintendo|switch 2|steam deck|rog ally|legion go|console|router|wi-?fi ?7|mesh|nas|power supply|psu|aio|cpu cooler|"
    r"keyboard|mouse|webcam|microphone|camera|gopro|drone|dji|apple watch|smartwatch|tablet|kindle|projector|soundbar|speaker|ups\b|"
    r"usb-?c|thunderbolt|dock|external drive|flash drive|microsd|sd card|graphics|pc case|computer case|chassis)\b", re.I)
# Productos que normalmente se venden de a uno: si la ficha dice "10 pack", casi seguro es un error de la ficha
SE_VENDE_DE_A_UNO = re.compile(
    r"\b(motherboard|placa base|graphics card|gpu|rtx|radeon|geforce|processor|ryzen|core ultra|cpu\b|monitor|laptop|notebook|macbook|"
    r"ipad|iphone|console|ps5|playstation|xbox|nintendo switch|steam deck|tv\b|television|router|power supply|psu|projector|drone|camera)\b", re.I)


def es_tecnologia(o: dict) -> bool:
    if o.get("rootCat") in RAICES_TECNOLOGIA:
        return True
    return bool(PALABRAS_TECNOLOGIA.search(o.get("titulo", "")))


def cantidad_en_titulo(titulo: str) -> int:
    for patron in (r"\b(\d{1,3})\s*[- ]?(?:pack|pk|count|ct|pcs|pieces|unidades|units)\b", r"\bpack of (\d{1,3})\b", r"\bset of (\d{1,3})\b",
                   r"\b(\d{1,3})\s*x\s+(?=[a-z])"):
        m = re.search(patron, titulo, re.I)
        if m and 1 < int(m.group(1)) <= 500:
            return int(m.group(1))
    return 1


def datos_keepa(asin: str, clave: str) -> dict | None:
    """Ficha completa del producto en Keepa (3 fichas: 1 base + 2 por Buy Box)."""
    url = f"https://api.keepa.com/product?key={clave}&domain=1&asin={asin}&stats=90&buybox=1&history=0"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "alertas-precios/2.0"}), timeout=20) as r:
            productos = json.loads(r.read()).get("products") or []
    except Exception:
        return None
    if not productos:
        return None
    p = productos[0]
    st = p.get("stats") or {}

    def idx(arr, i):
        try:
            v = arr[i]
            return v if v is not None and v > 0 else None
        except (IndexError, TypeError):
            return None
    avg90 = st.get("avg90") or []
    cur = st.get("current") or []
    unit = p.get("unitCount") or {}
    return {
        "titulo": p.get("title"),
        "marca": p.get("brand"),
        "modelo": p.get("model"),
        "numberOfItems": p.get("numberOfItems"),
        "packageQuantity": p.get("packageQuantity"),
        "eachUnitCount": unit.get("eachUnitCount"),
        "rootCat": p.get("rootCategory"),
        "promedio90": max([v for v in (idx(avg90, 0), idx(avg90, 1)) if v] or [0]) / 100 or None,
        "usado90": (idx(avg90, 2) or 0) / 100 or None,
        "ranking": idx(cur, 3),
        "ventas_mes": p.get("monthlySold") if (p.get("monthlySold") or 0) > 0 else None,
        "caidas_ranking_30": st.get("salesRankDrops30") if (st.get("salesRankDrops30") or 0) > 0 else None,
        "vende_amazon": st.get("buyBoxIsAmazon"),
        "amazon_en_stock": p.get("availabilityAmazon") == 0,
    }


def _neto_por_unidad(valor: float, r: dict) -> float:
    """Lo que te queda por unidad al revender: precio de venta − comisión de la plataforma − envío."""
    venta = valor * r["precio_reventa_pct"] / 100
    return venta * (1 - r["comision_reventa_pct"] / 100) - r["envio_reventa_por_unidad"]


def evaluar(o: dict, cfg: dict, k: dict | None = None) -> dict:
    """Devuelve {'veredicto', 'emoji', 'lineas', 'ganancia_peor', 'ganancia_mejor', ...}."""
    r = cfg["reventa"]
    titulo = o.get("titulo", "")
    precio = o.get("actual")
    lineas, alertas = [], []

    # 1) Cantidad: ¿la ficha promete más unidades de las que probablemente llegarán?
    n_titulo = cantidad_en_titulo(titulo + " " + ((k or {}).get("titulo") or ""))
    n_ficha = max((k or {}).get("numberOfItems") or 1, 1)
    paquetes = (k or {}).get("packageQuantity")
    n_prometido = max(n_titulo, n_ficha)
    error_cantidad = False
    if n_prometido > 1:
        contradictoria = paquetes in (1,) or ((k or {}).get("eachUnitCount") or 0) == 1
        if contradictoria or SE_VENDE_DE_A_UNO.search(titulo):
            error_cantidad = True
            alertas.append(f"La ficha promete {n_prometido} unidades, pero el producto normalmente se vende de a uno"
                           + (" y la propia ficha dice 'paquetes: 1'" if contradictoria else "")
                           + ". Lo más probable es que llegue 1.")

    # 2) Valor normal por unidad
    valor = None
    fuente_valor = ""
    if k and k.get("promedio90"):
        valor, fuente_valor = k["promedio90"], "promedio 90 días (Keepa)"
        if not error_cantidad and n_prometido > 1:
            valor = valor / n_prometido  # un pack real: el promedio es por el pack completo
    elif o.get("anterior"):
        valor, fuente_valor = o["anterior"] / (1 if error_cantidad else n_prometido), "precio anterior según la oferta"

    if not precio or not valor:
        return {"veredicto": "REVISAR", "emoji": "🔎", "lineas": [f"Precio ${precio or 0:,.2f}. Sin precio normal de referencia: revísalo tú."] + alertas,
                "ganancia_peor": None, "ganancia_mejor": None, "error_cantidad": error_cantidad}

    costo = precio * (1 + r["impuesto_pct"] / 100) + r["envio_compra"]
    neto = _neto_por_unidad(valor, r)
    unidades_peor = 1 if error_cantidad else n_prometido
    unidades_mejor = n_prometido
    gan_peor = unidades_peor * neto - costo
    gan_mejor = unidades_mejor * neto - costo
    roi_peor = gan_peor / costo * 100

    # 3) Demanda y vendedor
    demanda = "desconocida"
    if k:
        ventas = k.get("ventas_mes") or k.get("caidas_ranking_30")
        if ventas:
            demanda = "alta" if ventas >= 50 else "media" if ventas >= 10 else "baja"
            lineas_demanda = f"~{ventas} ventas/mes"
        else:
            lineas_demanda = ""
        if k.get("ranking"):
            lineas_demanda += f"{' · ' if lineas_demanda else ''}ranking #{k['ranking']:,}"
    vende_amazon = (k or {}).get("vende_amazon")
    devolvible = vende_amazon is True and r.get("contar_devolucion", True)

    # 4) Veredicto
    if gan_peor >= r["ganancia_minima"] and roi_peor >= r["roi_minimo"] and demanda != "baja":
        veredicto, emoji = "VALE LA PENA", "✅"
    elif error_cantidad and gan_mejor >= r["ganancia_minima"] and (gan_peor >= -r["perdida_tolerable"] or devolvible):
        veredicto, emoji = "APUESTA", "🎲"
    elif gan_peor >= 0 and gan_peor < r["ganancia_minima"]:
        veredicto, emoji = "MARGEN BAJO", "🤏"
    else:
        veredicto, emoji = "NO VALE", "❌"

    lineas.append(f"Pagas ${costo:,.2f} · valor normal ~${valor:,.2f} por unidad ({fuente_valor})")
    lineas.append(f"Al revender te quedan ~${neto:,.2f} por unidad (vendiendo al {r['precio_reventa_pct']}% menos {r['comision_reventa_pct']}% de comisión y ${r['envio_reventa_por_unidad']} de envío)")
    if error_cantidad:
        lineas.append(f"Peor caso (llega 1): {'+' if gan_peor >= 0 else '−'}${abs(gan_peor):,.0f}" + (" · o lo devuelves gratis a Amazon" if devolvible and gan_peor < 0 else ""))
        lineas.append(f"Mejor caso (llegan {unidades_mejor}): +${gan_mejor:,.0f}")
    else:
        lineas.append(f"Ganancia estimada: {'+' if gan_peor >= 0 else '−'}${abs(gan_peor):,.0f} ({roi_peor:+.0f}%)" + (f" por {unidades_peor} unidades" if unidades_peor > 1 else ""))
    if k:
        lineas.append(f"Demanda {demanda}" + (f" ({lineas_demanda})" if lineas_demanda else ""))
        lineas.append("Vende y envía: " + ("Amazon ✓ (devolución fácil; los errores enormes a veces se cancelan)" if vende_amazon else
                                           "un tercero ⚠️ (más riesgo de cancelación o de que no llegue)" if vende_amazon is False else "desconocido"))
    if o.get("pct") and o["pct"] >= 90:
        alertas.append("Descuento de 90% o más: alto riesgo de que cancelen el pedido.")
    return {"veredicto": veredicto, "emoji": emoji, "lineas": lineas + [f"⚠️ {a}" for a in alertas],
            "ganancia_peor": round(gan_peor, 2), "ganancia_mejor": round(gan_mejor, 2), "error_cantidad": error_cantidad, "demanda": demanda}
