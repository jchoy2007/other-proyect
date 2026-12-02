# Radar de precios (Amazon US y Newegg US)

Avisos al teléfono **en segundos** cuando un producto de Amazon o Newegg baja de golpe, tiene un error de precio o aparece lo que buscas por debajo de tu precio. Cada aviso trae un botón **"Comprar ya"** que mete el producto directo al carrito.

## Por qué cuentas como @dropperdeals llegan antes, y cómo adelantarte

Esas cuentas no esperan a que otros publiquen: vigilan los precios en la fuente (casi siempre con **Keepa**, que rastrea millones de productos de Amazon) y después publican. Cuando tú ves su post ya pasaron minutos, y los bots de compra automática ya actuaron.

| Fuente | Qué tan rápido | Requisito |
|---|---|---|
| **Keepa Deals** (todo Amazon US) | Minutos después del cambio de precio; el aviso dice hace cuánto cambió | Clave de API de Keepa (de pago) |
| **Tu lista de productos** | Cada ~60 s, consulta directa a la tienda | Correr en tu PC (Amazon/Newegg bloquean servidores) |
| **Slickdeals, foro Hot Deals** | Cada 20 s; las publicaciones llegan con 0-5 min de antigüedad | Nada |
| **Reddit r/buildapcsales** | Cada 30 s; ahí aparecen primero muchos errores de Newegg | Correr en tu PC |

Antes, el monitor leía la portada de Slickdeals, cuyas ofertas tienen en promedio casi una hora. Ahora lee el foro donde se publican, en el mismo minuto.

Para llegar primero:
1. **Consigue una clave de Keepa.** Es la misma fuente que usan esas cuentas. El radar ajusta solo su ritmo a las fichas de tu plan (cada consulta cuesta 5).
2. **Deja el radar corriendo sin parar** en tu PC (abajo). GitHub Actions solo corre cada 10 minutos o más: sirve de respaldo, no para ganar carreras.
3. **Usa `buscar`** para lo que de verdad quieres (por ejemplo, "rtx 5070" por debajo de 450): esos avisos salen aunque la publicación no diga el porcentaje de descuento.
4. **Prepara la compra:** sesión iniciada en la app de Amazon y en newegg.com del teléfono, compra en 1 clic activada y tarjeta guardada. Con "Comprar ya" son dos toques.
5. Como respaldo, activa la campanita de notificaciones de @dropperdeals en X.

El radar **no compra solo**. Los bots de compra automática violan los términos de Amazon y Newegg y pueden hacer que te cierren la cuenta. Además, las tiendas suelen cancelar los pedidos hechos con errores de precio.

## Evaluación de reventa con costo puesto en Panamá

El radar revisa **todas las categorías** de Amazon y Newegg. Tus intereses (tecnología 💻, zapatillas 👟, ropa 👕, editables en `config.json` → `intereses`) llegan con prioridad máxima; el resto solo te avisa si de verdad deja ganancia. Con `"solo_intereses": true` ignora todo lo demás.

Para cada oferta candidata calcula:

- **Peso real:** de la ficha de Amazon (vía Keepa) o de la ficha de Newegg (desde tu PC). Si no hay ficha, lo estima por tipo de producto y lo marca con ⚠️.
- **Costo puesto en Panamá:** precio + casillero por libra (`panama.tarifa_libra`, 2,75 USD por defecto). Si tu casillero cobra peso volumétrico, activa `cobra_volumetrico`. Los impuestos (de Florida y de importación) vienen en 0; si quieres incluirlos, pon `impuesto_ventas_eeuu_pct`, `arancel_pct` e `itbms_pct`.
- **Error de cantidad:** fichas que prometen "10 Pack" en productos que se venden de a uno, o que se contradicen. Calcula el peor caso (llega 1) y el mejor caso (llega todo).
- **Ganancia al revender en Panamá:** por defecto, venta local al 100% del precio normal de EE. UU., sin comisión. Ajusta `reventa` si vendes más caro, más barato o por una plataforma con comisión.
- **Demanda y vendedor** (con Keepa): ventas por mes, ranking, y si vende Amazon o un tercero.

| Veredicto | Significa | ¿Te avisa? |
|---|---|---|
| ✅ VALE LA PENA | Ganas al menos 30 USD y 15% aunque llegue lo mínimo | Sí |
| 🎲 APUESTA | Solo ganas si llega lo que promete la ficha | Sí |
| 🔎 REVISAR | Sin precio de referencia; solo si es error de precio, tu búsqueda o −70% | A veces |
| 🤏 MARGEN BAJO / ❌ NO VALE | No deja ganancia suficiente | No (queda en el registro) |

Ejemplo de aviso:

```
✅ VALE LA PENA · 👟 -62% · Amazon
Nike Men's Air Max 270 Sneakers $59.97 (Reg. $160)
Peso: 3.0 lb por unidad
Puesto en Panamá: $68.22 = precio $59.97 + casillero $8.25 (3 lb)
Valor normal ~$160.00 · al revender te quedan ~$160.00
Ganancia estimada: +$92 (+135%)
Slickdeals (nuevas) · publicado hace 45 s
[Comprar ya]  [Ver]
```

El radar **nunca compra**: tú decides con esa información.

## Publicación automática en X (Twitter)

Cuando una oferta sale **VALE LA PENA** o **APUESTA** y tiene menos de 60 minutos, el radar la publica en tu cuenta de X, en español y con el costo puesto en Panamá. Máximo 10 por día (`x.max_por_dia`).

```
🔥 OFERTA en Amazon · -62%

Nike Men's Air Max 270 Sneakers
💲 $59.97 (antes $160.00)
🇵🇦 Puesto en Panamá ~$68 (3.0 lb por casillero)

Búscalo en la tienda por el nombre 👆
#Ofertas #Panamá
```

**Costo:** X cobra por uso desde 2026: unos 0,015 USD por publicación sin enlace y 0,20 con enlace. Diez publicaciones al día cuestan unos 4,50 USD al mes sin enlace y unos 60 con enlace. Verifica la tarifa vigente en developer.x.com.

### Fase 1: publicar sin enlace (ahora)

1. Crea la cuenta de X de la página (nombre, foto y bio: "Ofertas y errores de precio de Amazon y Newegg, con costo puesto en Panamá").
2. En la cuenta: Configuración → Tu cuenta → Información de la cuenta → **Automatización** → indica tu cuenta personal como responsable. Así aparece la etiqueta "Automatizada", que X exige a las cuentas que publican con bots.
3. Entra a **developer.x.com** con esa cuenta, crea un proyecto y una app, y carga crédito (las cuentas nuevas suelen recibir crédito inicial).
4. En la app: **User authentication settings** → permisos **Read and write**.
5. En **Keys and tokens**: copia API Key y Secret, y **después** de activar Read and write, genera Access Token y Secret. Si los generas antes, solo podrán leer.
6. Ponlos en `iniciar_radar.bat` (o `.sh`):
   ```
   set X_API_KEY=...
   set X_API_SECRET=...
   set X_ACCESS_TOKEN=...
   set X_ACCESS_SECRET=...
   ```
7. En `config.json`: `"x": {"activo": true}`.

Sin claves, el radar escribe cada publicación en `publicaciones_x.log` en lugar de publicarla: sirve para revisar el estilo antes de gastar.

### Fase 2: con enlace de afiliado (cuando te aprueben)

1. **Amazon Associates** (affiliate-program.amazon.com): regístrate con la cuenta de X como sitio. Te dan una etiqueta tipo `tuetiqueta-20`. Para conservar la cuenta necesitas 3 ventas en 180 días.
2. **Newegg**: su programa de afiliados funciona por una red de afiliados. Cuando te aprueben, pon tu plantilla de enlace en `x.plantilla_newegg` con `{url}` donde va el producto.
3. En `config.json`: `"enlace": "afiliado"` y `"tag_amazon": "tuetiqueta-20"`. Las publicaciones con enlace de afiliado llevan `#ad`, como exige Amazon.

## Instalar (5 minutos)
## Instalar (5 minutos)

1. Instala **Python 3** (python.org; en Windows marca "Add to PATH").
2. Instala la app **ntfy** en el teléfono y suscríbete a tu tema privado. Es el `ntfy_topic` de `config.json`; usa un nombre difícil de adivinar.
3. Copia `config.ejemplo.json` a `config.json`, pon tu `ntfy_topic` y ajusta lo que quieras.
4. Prueba: `python alertas.py prueba`.
5. Arranca el radar:
   - **Windows:** doble clic en `iniciar_radar.bat`. Para que arranque solo al prender la PC, pulsa Win+R, escribe `shell:startup` y pon ahí un acceso directo al `.bat`.
   - **Mac/Linux:** `./iniciar_radar.sh`.
   - Las claves van en el `.bat`/`.sh` o como variables de entorno: `KEEPA_KEY`, `NTFY_TOPIC` y, opcionales, `NTFY_TOKEN`, `TELEGRAM_TOKEN`, `TELEGRAM_CHAT` y las 4 de X.

La PC tiene que estar encendida y con internet. Si quieres que corra aunque apagues la PC, un servidor gratuito (por ejemplo, la capa gratuita de Oracle Cloud) sirve para Keepa y Slickdeals. La consulta directa a Amazon/Newegg y Reddit necesita una conexión de casa.

## config.json

| Campo | Para qué |
|---|---|
| `descuento_minimo` | % mínimo para avisar de cualquier oferta (50) |
| `pct_error` | % a partir del cual se marca como posible error de precio (80) |
| `precio_minimo` | ignora productos de menos de X USD (15) |
| `buscar` | lista de `{"texto": "rtx 5070", "precio_max": 450}`: avisa cuando aparezca, con prioridad máxima |
| `solo_busquedas` | `true` = solo avisa de tus búsquedas y de errores de precio (menos ruido) |
| `intereses` | tus categorías favoritas (nombre, emoji, palabras); llegan con prioridad máxima |
| `solo_intereses` | `true` = ignora todo lo que no esté en tus intereses |
| `edad_maxima_horas` | ignora publicaciones más viejas que esto (6) |
| `panama` | tarifa del casillero por libra, volumétrico, e impuestos opcionales |
| `reventa` | supuestos de la reventa: precio, comisión, ganancia mínima |
| `x` | publicación automática en X (ver arriba) |
| `productos` | tu lista: `url`, `precio_objetivo`, `caida_pct` |
| `intervalos` | segundos entre revisiones de cada fuente |
| `keepa.tipos_precio` | 0 = vendido por Amazon, 1 = nuevo de terceros, 9 = Warehouse |
| `keepa.categorias` | IDs de categorías raíz de Amazon para limitar Keepa (vacío = todas) |

## Qué recibes

- 🚨 **Posible error de precio**: palabras como "price error" o "glitch", o una caída de 80% o más. Prioridad máxima.
- 🎯 **Tu búsqueda**: apareció algo de tu lista `buscar` por debajo de tu precio. Prioridad máxima.
- 🔥 **Caída de 70% o más**: prioridad máxima.
- 📉 **Caída de 50% o más**: prioridad alta.

Cada aviso dice la fuente y hace cuánto cambió el precio o se publicó la oferta. Todo queda en `registro_alertas.csv` con la hora exacta, para que compares contra la hora en que publica @dropperdeals.

## Otros modos

```bash
python alertas.py descubrir   # una pasada por los feeds (lo usa GitHub Actions)
python alertas.py vigilar     # una pasada por tu lista
```
