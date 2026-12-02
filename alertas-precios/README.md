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

## Publicación automática: canal de Telegram + X

Cuando una oferta sale **VALE LA PENA** o **APUESTA** y tiene menos de 60 minutos, el radar la publica:

1. **Primero en tu canal de Telegram**, con el enlace al producto y un botón "🛒 Ver oferta". En Telegram publicar es gratis y sin límite de enlaces: ahí se comparte el enlace normal o el de afiliado.
2. **Después en X**, con el enlace del producto o, si prefieres no pagar el extra por enlace, invitando a unirse a tu Telegram.

Las publicaciones nunca mencionan Panamá ni el costo puesto en Panamá: eso queda solo en tus avisos privados.

**Telegram:**
```
🔥 OFERTA en Amazon · -62%

Nike Men's Air Max 270 Sneakers
💲 $59.97  $̶1̶6̶0̶.̶0̶0̶

🛒 Ver oferta
[ 🛒 Ver oferta ]   ← botón
```

**X, modo `"enlace": "producto"`:**
```
🔥 OFERTA en Amazon · -62%

Nike Men's Air Max 270 Sneakers
💲 $59.97 (antes $160.00)

https://www.amazon.com/dp/B0…
📲 Más ofertas al instante en nuestro Telegram (link en la bio)
#Ofertas #Amazon
```

**X, modo `"enlace": "telegram"`** (sin enlace; más barato):
```
🔥 OFERTA en Amazon · -62%

Nike Men's Air Max 270 Sneakers
💲 $59.97 (antes $160.00)

🔗 El enlace está en nuestro Telegram (link en la bio)
#Ofertas #Amazon
```

**Costo de X:** X cobra por uso desde 2026: unos 0,015 USD por publicación sin enlace y unos 0,20 USD con enlace. Diez publicaciones al día cuestan unos 4,50 USD al mes en modo `telegram` y unos 60 USD en modo `producto`. Verifica la tarifa vigente en developer.x.com. Telegram es gratis.

### Paso 1: canal de Telegram (gratis)

1. Crea un **canal público** en Telegram (por ejemplo, @OfertasYErrores) con nombre, foto y descripción.
2. Habla con **@BotFather** → `/newbot` → ponle nombre → copia el **token**.
3. En tu canal: Administradores → Agregar administrador → busca tu bot → permiso **Publicar mensajes**.
4. Pon en `iniciar_radar.bat`:
   ```
   set TELEGRAM_CANAL_TOKEN=el_token_de_BotFather
   set TELEGRAM_CANAL=@tu_canal
   ```
5. En `config.json`: `"telegram_canal": {"activo": true}`.

### Paso 2: cuenta de X

1. Crea la cuenta de la página y pon en la **bio el enlace de tu canal de Telegram** (t.me/tu_canal).
2. Configuración → Tu cuenta → Información de la cuenta → **Automatización**: indica tu cuenta personal como responsable. X exige la etiqueta "Automatizada" a las cuentas que publican con bots.
3. En **developer.x.com**, con esa cuenta: crea un proyecto y una app, y carga crédito.
4. En la app: **User authentication settings** → permisos **Read and write**. **Después** genera en "Keys and tokens" el Access Token y su Secret. Si los generas antes, solo podrán leer.
5. Pon las 4 claves en `iniciar_radar.bat` (`X_API_KEY`, `X_API_SECRET`, `X_ACCESS_TOKEN`, `X_ACCESS_SECRET`).
6. En `config.json`: `"x": {"activo": true, "enlace": "producto"}` (o `"telegram"`).

Sin claves, las publicaciones se guardan en `publicaciones_telegram.log` y `publicaciones_x.log` (modo ensayo), para revisar el estilo antes de activar.

### Paso 3: enlaces de afiliado (cuando te aprueben)

1. **Amazon Associates** (affiliate-program.amazon.com): regístrate usando tu canal de Telegram y tu cuenta de X como sitios. Te dan una etiqueta tipo `tuetiqueta-20`. Necesitas 3 ventas en 180 días para conservarla. Revisa en su acuerdo de operación las reglas para cada red social antes de publicar.
2. **Newegg**: su programa funciona a través de una red de afiliados. Cuando te aprueben, pon la plantilla de enlace en `plantilla_newegg`, con `{url}` donde va el producto.
3. Pon `tag_amazon` (y `plantilla_newegg`) en `telegram_canal` y en `x`. Con eso, los enlaces pasan a ser de afiliado: X agrega `#ad` y Telegram agrega el aviso de comisión.

## Instalar (5 minutos)
## Instalar (5 minutos)

1. Instala **Python 3** (python.org; en Windows marca "Add to PATH").
2. Instala la app **ntfy** en el teléfono y suscríbete a tu tema privado. Es el `ntfy_topic` de `config.json`; usa un nombre difícil de adivinar.
3. Copia `config.ejemplo.json` a `config.json`, pon tu `ntfy_topic` y ajusta lo que quieras.
4. Prueba: `python alertas.py prueba`.
5. Arranca el radar:
   - **Windows:** doble clic en `iniciar_radar.bat`. Para que arranque solo al prender la PC, pulsa Win+R, escribe `shell:startup` y pon ahí un acceso directo al `.bat`.
   - **Mac/Linux:** `./iniciar_radar.sh`.
   - Las claves van en el `.bat`/`.sh` o como variables de entorno: `KEEPA_KEY`, `NTFY_TOPIC` y, opcionales, `NTFY_TOKEN`, `TELEGRAM_TOKEN`/`TELEGRAM_CHAT` (avisos privados), `TELEGRAM_CANAL_TOKEN`/`TELEGRAM_CANAL` (canal público) y las 4 de X.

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
| `telegram_canal` | publicación automática en tu canal de Telegram |
| `x` | publicación automática en X: `enlace` = `producto` o `telegram` |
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
