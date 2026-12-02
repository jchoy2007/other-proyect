"""Evaluación de reventa con costo PUESTO EN PANAMÁ: ¿vale la pena comprar esta oferta para revender?

Para cada oferta calcula:
  - a qué interés pertenece (tecnología, zapatillas, ropa… o ninguno; todas las categorías se evalúan),
  - el PESO del producto (ficha de Keepa para Amazon, ficha de Newegg, o estimado por tipo de producto),
  - el costo real: precio + impuesto de ventas de Florida (dirección del casillero en Miami) + casillero por libra
    + arancel e ITBMS de Panamá si el valor pasa de 100 USD,
  - si es un "error de cantidad" (la ficha dice 10 unidades pero lo normal es que llegue 1),
  - la ganancia al revender en el PEOR caso (llega 1 unidad) y en el MEJOR caso (llega lo que promete la ficha),
  - la demanda y quién vende,
  - un veredicto: VALE LA PENA / APUESTA / MARGEN BAJO / NO VALE / REVISAR.
No compra nada: solo informa para que tú decidas.
"""
from __future__ import annotations

import json
import math
import re
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
# Categorías raíz de Amazon US (las que trae Keepa en rootCat)
RAICES = {172282: "tecnologia", 541966: "tecnologia", 468642: "tecnologia", 2335752: "tecnologia", 7141123011: "moda"}
PALABRAS_TECNOLOGIA = re.compile(
    r"\b(rtx|gtx|radeon|rx\s?\d{4}|geforce|gpu|graphics card|tarjeta de video|ryzen|threadripper|intel core|core ultra|core i[3579]|cpu|processor|"
    r"motherboard|placa base|x870e?|b850|b650|x670e?|z890|z790|b760|am5|lga ?1851|lga ?1700|ddr5|ddr4|memory kit|ssd|nvme|m\.2|hard drive|hdd|"
    r"monitor|oled|laptop|notebook|macbook|chromebook|ipad|iphone|galaxy|pixel|airpods|headphones|earbuds|tv\b|television|"
    r"ps5|playstation|xbox|nintendo|switch 2|steam deck|rog ally|legion go|console|router|wi-?fi ?7|mesh|nas|power supply|psu|aio|cpu cooler|"
    r"keyboard|mouse|webcam|microphone|camera|gopro|drone|dji|apple watch|smartwatch|tablet|kindle|projector|soundbar|speaker|"
    r"thunderbolt|dock|external drive|flash drive|microsd|sd card|pc case|computer case)\b", re.I)
# Productos que normalmente se venden de a uno: si la ficha dice "10 pack", casi seguro es un error de la ficha
SE_VENDE_DE_A_UNO = re.compile(
    r"\b(motherboard|placa base|graphics card|gpu|rtx|radeon|geforce|processor|ryzen|core ultra|cpu\b|monitor|laptop|notebook|macbook|"
    r"ipad|iphone|console|ps5|playstation|xbox|nintendo switch|steam deck|tv\b|television|router|power supply|psu|projector|drone|camera|"
    r"sneakers?|shoes?|boots?|jacket|backpack)\b", re.I)
# Peso típico por tipo de producto (libras, con caja) para cuando la ficha no trae el peso
PESOS_ESTIMADOS = [
    (r"\bsubwoofer\b", 40), (r"\b(projector)\b", 8), (r"\b(microwave|stand mixer)\b", 30), (r"\b(air fryer|vacuum|robot vacuum)\b", 15),
    (r"\b(coffee maker|espresso|blender)\b", 10), (r"\b(lego)\b", 4), (r"\b(blu-?ray|dvd|book|paperback|hardcover)\b", 1),
    (r"\b(tv|television)\b", 35), (r"\b(monitor)\b", 15), (r"\b(laptop|notebook|macbook|chromebook)\b", 6),
    (r"\b(graphics card|gpu|rtx|radeon|geforce)\b", 5), (r"\b(motherboard|placa base)\b", 5), (r"\b(pc case|computer case|chassis)\b", 20),
    (r"\b(power supply|psu)\b", 6), (r"\b(ps5|playstation 5|xbox series x)\b", 12), (r"\b(xbox|console|nintendo switch|steam deck)\b", 5),
    (r"\b(processor|ryzen|core ultra|cpu)\b", 1), (r"\b(ssd|nvme|m\.2|memory kit|ddr5|ddr4|flash drive|microsd)\b", 1),
    (r"\b(router|mesh)\b", 3), (r"\b(keyboard)\b", 3), (r"\b(mouse|earbuds|airpods|smartwatch|apple watch)\b", 1),
    (r"\b(headphones|headset|speaker|soundbar)\b", 4), (r"\b(ipad|tablet|kindle|iphone|galaxy|pixel)\b", 2),
    (r"\b(sneakers?|shoes?|running|jordan|yeezy|dunk|air max|new balance|asics|boots?)\b", 3),
    (r"\b(jacket|coat|hoodie|sweatshirt|jeans|pants)\b", 2), (r"\b(t-?shirt|shirt|polo|shorts|socks|underwear|leggings)\b", 1),
    (r"\b(backpack|bag)\b", 3),
]


# ------------------------------------------------------------------ intereses
def intereses_de(o: dict, cfg: dict) -> list[str]:
    """Nombres de tus intereses que coinciden con la oferta (por categoría de Amazon o por palabras del título)."""
    texto = o.get("titulo", "")
    encontrados = []
    raiz = RAICES.get(o.get("rootCat"))
    for i in cfg.get("intereses", []):
        if (raiz and raiz in i.get("categorias_amazon", [])) or re.search(i["palabras"], texto, re.I):
            encontrados.append(i["nombre"])
    return encontrados


def es_tecnologia(o: dict) -> bool:
    return RAICES.get(o.get("rootCat")) == "tecnologia" or bool(PALABRAS_TECNOLOGIA.search(o.get("titulo", "")))


def cantidad_en_titulo(titulo: str) -> int:
    for patron in (r"\b(\d{1,3})\s*[- ]?(?:pack|pk|count|ct|pcs|pieces|unidades|units)\b", r"\bpack of (\d{1,3})\b", r"\bset of (\d{1,3})\b",
                   r"\b(\d{1,3})\s*x\s+(?=[a-z])"):
        m = re.search(patron, titulo, re.I)
        if m and 1 < int(m.group(1)) <= 500:
            return int(m.group(1))
    return 1


# ------------------------------------------------------------------ datos de las tiendas
def _get_json(url: str, timeout: int = 20):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"}), timeout=timeout) as r:
        return json.loads(r.read())


def datos_keepa(asin: str, clave: str) -> dict | None:
    """Ficha completa del producto en Keepa (3 fichas: 1 base + 2 por Buy Box)."""
    try:
        productos = _get_json(f"https://api.keepa.com/product?key={clave}&domain=1&asin={asin}&stats=90&buybox=1&history=0").get("products") or []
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

    def positivo(v):
        return v if isinstance(v, (int, float)) and v > 0 else None
    avg90 = st.get("avg90") or []
    cur = st.get("current") or []
    unit = p.get("unitCount") or {}
    gramos = positivo(p.get("packageWeight")) or positivo(p.get("itemWeight"))
    dims = [positivo(p.get(f"package{d}")) for d in ("Length", "Width", "Height")]
    return {
        "titulo": p.get("title"), "marca": p.get("brand"), "modelo": p.get("model"),
        "numberOfItems": p.get("numberOfItems"), "packageQuantity": p.get("packageQuantity"), "eachUnitCount": unit.get("eachUnitCount"),
        "rootCat": p.get("rootCategory"),
        "promedio90": max([v for v in (idx(avg90, 0), idx(avg90, 1)) if v] or [0]) / 100 or None,
        "ranking": idx(cur, 3),
        "ventas_mes": positivo(p.get("monthlySold")), "caidas_ranking_30": positivo(st.get("salesRankDrops30")),
        "vende_amazon": st.get("buyBoxIsAmazon"),
        "peso_lb": round(gramos / 453.592, 2) if gramos else None,
        "medidas_pulg": [round(x / 25.4, 1) for x in dims] if all(dims) else None,
        "fuente_peso": "ficha de Amazon (Keepa)" if gramos else None,
    }


def _buscar_peso(obj) -> float | None:
    """Busca en un JSON cualquier campo de peso (ej. 'Weight': '4.89 lbs') y lo devuelve en libras."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if "weight" in k.lower() and isinstance(v, (str, int, float)):
                lb = convertir_peso(str(v))
                if lb:
                    return lb
            r = _buscar_peso(v)
            if r:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = _buscar_peso(v)
            if r:
                return r
    return None


def convertir_peso(texto: str) -> float | None:
    m = re.search(r"([\d.]+)\s*(lbs?|pounds?|libras?|kg|kilograms?|oz|ounces?|g\b|grams?)", texto, re.I)
    if not m:
        return None
    v, u = float(m.group(1)), m.group(2).lower()
    if u.startswith(("lb", "pound", "libra")):
        return round(v, 2)
    if u.startswith("k"):
        return round(v * 2.20462, 2)
    if u.startswith(("oz", "ounce")):
        return round(v / 16, 2)
    return round(v / 453.592, 2)


def datos_newegg(item: str) -> dict | None:
    """Peso y precio desde Newegg (solo funciona desde una conexión de casa; Newegg bloquea servidores)."""
    try:
        d = _get_json(f"https://www.newegg.com/product/api/ProductRealtime?ItemNumber={item}", timeout=12)
    except Exception:
        d = None
    peso = _buscar_peso(d) if d else None
    if not peso:
        try:
            req = urllib.request.Request(f"https://www.newegg.com/p/{item}", headers={"User-Agent": UA})
            pagina = urllib.request.urlopen(req, timeout=12).read().decode("utf-8", "replace")
            m = re.search(r"(?:Shipping\s*)?Weight</th>\s*<td[^>]*>([^<]+)", pagina, re.I) or re.search(r'"weight"\s*:\s*"([^"]+)"', pagina, re.I)
            peso = convertir_peso(m.group(1)) if m else None
        except Exception:
            pass
    return {"peso_lb": peso, "fuente_peso": "ficha de Newegg"} if peso else None


def estimar_peso(titulo: str) -> float:
    for patron, lb in PESOS_ESTIMADOS:
        if re.search(patron, titulo, re.I):
            return lb
    return 2.0


# ------------------------------------------------------------------ costo puesto en Panamá
def costo_panama(precio: float, peso_lb: float, medidas: list | None, unidades: int, cfg: dict) -> dict:
    """Precio + impuesto de ventas en EE. UU. + casillero + arancel/ITBMS de Panamá (si el valor pasa de 100 USD)."""
    pa = cfg["panama"]
    impuesto_eeuu = precio * pa["impuesto_ventas_eeuu_pct"] / 100
    libras = peso_lb * unidades
    if pa.get("cobra_volumetrico") and medidas:
        volumetrico = medidas[0] * medidas[1] * medidas[2] / pa.get("divisor_volumetrico", 166) * unidades
        libras = max(libras, volumetrico)
    libras_cobradas = max(pa.get("minimo_libras", 1), math.ceil(libras))
    casillero = libras_cobradas * pa["tarifa_libra"] + pa.get("cargo_fijo_casillero", 0)
    arancel = itbms = 0.0
    if precio > pa["minimo_impuestos"]:
        cif = precio + casillero
        arancel = cif * pa["arancel_pct"] / 100
        itbms = (cif + arancel) * pa["itbms_pct"] / 100
    total = precio + impuesto_eeuu + casillero + arancel + itbms
    return {"impuesto_eeuu": impuesto_eeuu, "libras": libras_cobradas, "casillero": casillero, "arancel": arancel, "itbms": itbms, "total": total}


def _neto_por_unidad(valor: float, r: dict) -> float:
    """Lo que te queda por unidad al revender: precio de venta − comisión − entrega."""
    venta = valor * r["precio_reventa_pct"] / 100
    return venta * (1 - r["comision_reventa_pct"] / 100) - r["envio_reventa_por_unidad"]


# ------------------------------------------------------------------ evaluación
def evaluar(o: dict, cfg: dict, k: dict | None = None) -> dict:
    r = cfg["reventa"]
    titulo = o.get("titulo", "")
    precio = o.get("actual")
    k = k or {}
    alertas = []

    # 1) Cantidad: ¿la ficha promete más unidades de las que probablemente llegarán?
    n_prometido = max(cantidad_en_titulo(titulo + " " + (k.get("titulo") or "")), k.get("numberOfItems") or 1, 1)
    error_cantidad = False
    if n_prometido > 1:
        contradictoria = k.get("packageQuantity") == 1 or k.get("eachUnitCount") == 1
        if contradictoria or SE_VENDE_DE_A_UNO.search(titulo):
            error_cantidad = True
            alertas.append(f"La ficha promete {n_prometido} unidades, pero el producto normalmente se vende de a uno"
                           + (" y la propia ficha dice 'paquetes: 1'" if contradictoria else "") + ". Lo más probable es que llegue 1.")

    # 2) Peso por unidad
    peso = k.get("peso_lb")
    fuente_peso = k.get("fuente_peso")
    if peso and n_prometido > 1 and not error_cantidad:
        peso = peso / n_prometido  # pack real: la ficha pesa el pack completo
    if not peso:
        peso, fuente_peso = estimar_peso(titulo), "estimado por tipo de producto ⚠️"

    # 3) Valor normal por unidad
    valor, fuente_valor = None, ""
    if k.get("promedio90"):
        valor, fuente_valor = k["promedio90"], "promedio 90 días"
        if n_prometido > 1 and not error_cantidad:
            valor /= n_prometido
    elif o.get("anterior"):
        valor, fuente_valor = o["anterior"] / (1 if error_cantidad else n_prometido), "precio anterior según la oferta"

    unidades_peor = 1 if error_cantidad else n_prometido
    unidades_mejor = n_prometido
    c_peor = costo_panama(precio or 0, peso, k.get("medidas_pulg"), unidades_peor, cfg)
    c_mejor = costo_panama(precio or 0, peso, k.get("medidas_pulg"), unidades_mejor, cfg)
    linea_peso = f"Peso: {peso:.1f} lb por unidad ({fuente_peso})"
    linea_costo = (f"Puesto en Panamá: ${c_peor['total']:,.2f} = precio ${precio or 0:,.2f}"
                   + (f" + tax EE.UU. ${c_peor['impuesto_eeuu']:,.2f}" if c_peor["impuesto_eeuu"] else "")
                   + f" + casillero ${c_peor['casillero']:,.2f} ({c_peor['libras']} lb)"
                   + (f" + arancel ${c_peor['arancel']:,.2f} + ITBMS ${c_peor['itbms']:,.2f}" if c_peor["arancel"] or c_peor["itbms"]
                      else " · sin impuestos de Panamá (≤ $100)" if cfg["panama"]["arancel_pct"] or cfg["panama"]["itbms_pct"] else ""))
    if not precio or not valor:
        return {"veredicto": "REVISAR", "emoji": "🔎", "lineas": [linea_peso, linea_costo, "Sin precio normal de referencia: revísalo tú."] + [f"⚠️ {a}" for a in alertas],
                "ganancia_peor": None, "ganancia_mejor": None, "error_cantidad": error_cantidad, "costo_panama": c_peor["total"], "peso_lb": peso}

    neto = _neto_por_unidad(valor, r)
    gan_peor = unidades_peor * neto - c_peor["total"]
    gan_mejor = unidades_mejor * neto - c_mejor["total"]
    roi_peor = gan_peor / c_peor["total"] * 100

    # 4) Demanda y vendedor
    demanda, detalle_demanda = "desconocida", ""
    ventas = k.get("ventas_mes") or k.get("caidas_ranking_30")
    if ventas:
        demanda = "alta" if ventas >= 50 else "media" if ventas >= 10 else "baja"
        detalle_demanda = f"~{ventas} ventas/mes"
    if k.get("ranking"):
        detalle_demanda += f"{' · ' if detalle_demanda else ''}ranking #{k['ranking']:,}"
    vende_amazon = k.get("vende_amazon")
    devolvible = vende_amazon is True and r.get("contar_devolucion", True)

    # 5) Veredicto
    if gan_peor >= r["ganancia_minima"] and roi_peor >= r["roi_minimo"] and demanda != "baja":
        veredicto, emoji = "VALE LA PENA", "✅"
    elif error_cantidad and gan_mejor >= r["ganancia_minima"] and (gan_peor >= -r["perdida_tolerable"] or devolvible):
        veredicto, emoji = "APUESTA", "🎲"
    elif 0 <= gan_peor < r["ganancia_minima"]:
        veredicto, emoji = "MARGEN BAJO", "🤏"
    else:
        veredicto, emoji = "NO VALE", "❌"

    lineas = [linea_peso, linea_costo,
              f"Valor normal ~${valor:,.2f} por unidad ({fuente_valor}) · al revender te quedan ~${neto:,.2f}"]
    if error_cantidad:
        lineas.append(f"Peor caso (llega 1): {'+' if gan_peor >= 0 else '−'}${abs(gan_peor):,.0f}"
                      + (" · o lo devuelves a Amazon (el casillero no se recupera)" if devolvible and gan_peor < 0 else ""))
        lineas.append(f"Mejor caso (llegan {unidades_mejor}, {c_mejor['libras']} lb): +${gan_mejor:,.0f}")
    else:
        lineas.append(f"Ganancia estimada: {'+' if gan_peor >= 0 else '−'}${abs(gan_peor):,.0f} ({roi_peor:+.0f}%)"
                      + (f" por {unidades_peor} unidades" if unidades_peor > 1 else ""))
    if k:
        lineas.append(f"Demanda {demanda}" + (f" ({detalle_demanda})" if detalle_demanda else ""))
        if o.get("tienda") == "amazon":
            lineas.append("Vende y envía: " + ("Amazon ✓" if vende_amazon else "un tercero ⚠️ (más riesgo de cancelación)" if vende_amazon is False else "desconocido"))
    if o.get("pct") and o["pct"] >= 90:
        alertas.append("Descuento de 90% o más: alto riesgo de que cancelen el pedido.")
    return {"veredicto": veredicto, "emoji": emoji, "lineas": lineas + [f"⚠️ {a}" for a in alertas],
            "ganancia_peor": round(gan_peor, 2), "ganancia_mejor": round(gan_mejor, 2), "error_cantidad": error_cantidad,
            "demanda": demanda, "costo_panama": round(c_peor["total"], 2), "peso_lb": peso}
