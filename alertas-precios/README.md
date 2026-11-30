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

## Instalar (5 minutos)

1. Instala **Python 3** (python.org; en Windows marca "Add to PATH").
2. Instala la app **ntfy** en el teléfono y suscríbete a tu tema privado. Es el `ntfy_topic` de `config.json`; usa un nombre difícil de adivinar.
3. Copia `config.ejemplo.json` a `config.json`, pon tu `ntfy_topic` y ajusta lo que quieras.
4. Prueba: `python alertas.py prueba`.
5. Arranca el radar:
   - **Windows:** doble clic en `iniciar_radar.bat`. Para que arranque solo al prender la PC, pulsa Win+R, escribe `shell:startup` y pon ahí un acceso directo al `.bat`.
   - **Mac/Linux:** `./iniciar_radar.sh`.
   - Las claves van en el `.bat`/`.sh` o como variables de entorno: `KEEPA_KEY`, `NTFY_TOPIC` y, opcionales, `NTFY_TOKEN`, `TELEGRAM_TOKEN` y `TELEGRAM_CHAT`.

La PC tiene que estar encendida y con internet. Si quieres que corra aunque apagues la PC, un servidor gratuito (por ejemplo, la capa gratuita de Oracle Cloud) sirve para Keepa y Slickdeals. La consulta directa a Amazon/Newegg y Reddit necesita una conexión de casa.

## config.json

| Campo | Para qué |
|---|---|
| `descuento_minimo` | % mínimo para avisar de cualquier oferta (50) |
| `pct_error` | % a partir del cual se marca como posible error de precio (80) |
| `precio_minimo` | ignora productos de menos de X USD (15) |
| `buscar` | lista de `{"texto": "rtx 5070", "precio_max": 450}`: avisa cuando aparezca, con prioridad máxima |
| `solo_busquedas` | `true` = solo avisa de tus búsquedas y de errores de precio (menos ruido) |
| `productos` | tu lista: `url`, `precio_objetivo`, `caida_pct` |
| `intervalos` | segundos entre revisiones de cada fuente |
| `keepa.tipos_precio` | 0 = vendido por Amazon, 1 = nuevo de terceros, 9 = Warehouse |
| `keepa.categorias` | IDs de categorías de Amazon, para limitarlo (vacío = todas) |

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
