# Resumen para la reunión: radar pasivo para detectar drones con HackRF One

*Actualizado el 9 de octubre de 2026. El alcance cambió: este proyecto es el radar pasivo. La escucha de la emisión de radio del dron la desarrolla otra persona. Base: [plan-de-accion.md](../plan/plan-de-accion.md) (bloque B) y [guia-sdr-hackrf.md](../guia-sdr/guia-sdr-hackrf.md).*

## 1. Qué voy a hacer (para decirlo en 30 segundos)

Un radar pasivo de bajo costo: no transmite nada. Usa como "iluminador" la señal de una torre celular LTE que ya existe en la ciudad. Un canal recibe la señal directa de la torre (referencia) y otro canal vigila la zona (vigilancia). Al correlacionar los dos se detectan los ecos de objetos en movimiento por su retardo (distancia) y su corrimiento Doppler (velocidad). La ventaja frente a escuchar al dron es que también detecta drones que no transmiten. Es el enfoque de Chadwick (2017), que detectó un quadcopter con 3G y un SDR barato, adaptado a LTE y a dos HackRF One sincronizados.

**Meta final:** detectar un dron pequeño a algunos cientos de metros y, después, estimar su ángulo.
**Compromiso realista para diciembre:** el sistema funcionando de punta a punta sobre un blanco fácil (un auto en una calle), con la cancelación de la señal directa medida. El dron queda como meta deseable, no comprometida.

## 2. Hitos hasta diciembre

| Fechas | Hito | Cómo se demuestra |
|---|---|---|
| 12–31 oct | Entorno listo y simulación de punta a punta (B2): LTE sintético, señal directa, clutter, eco de dron, 8 bits, cancelación y mapa distancia-Doppler | El dron simulado aparece en la celda correcta; curva del mínimo eco detectable con 8 bits |
| 12–31 oct | Elegir la torre (B1): escáner de celdas con el HackRF y mapas de antenas | 2–3 celdas candidatas con banda, distancia y rumbo |
| 1–15 nov | Dos HackRF sincronizados (B3): reloj compartido y disparo común | Correlación entre canales con el pico en retardo cero en 10 de 10 arranques |
| 15–30 nov | Capturas reales y cancelación medida (B4) | Cuántos dB de señal directa se cancelan con datos reales (el presupuesto supuso 35 dB) |
| 1–18 dic | Primer blanco real: auto en una calle cercana | Mapa distancia-Doppler con el auto visible y su trayectoria |
| Después | Dron, ángulo de llegada y tracking (reutilizando CFAR y tracking del repo PLFM_RADAR) | Detección del dron a una distancia medida |

## 3. ¿Sirven las antenas?

| Antena | Nuevo papel | ¿Suficiente? |
|---|---|---|
| Yagi / log-periódica de 824–2700 MHz | **Referencia**, apuntada a la torre | Sí. Cubre las bandas de 850, 1900, AWS y 2600 MHz, pero no la de 700 MHz. |
| Panel de 600–6000 MHz, 4 puertos (~8 dBi) | **Vigilancia**, apuntada a la zona y de espaldas a la torre | Sí. Su directividad ayuda a rechazar la señal directa, que es el problema central. Con sus 4 puertos podría dar más canales de vigilancia más adelante (falta confirmar qué es cada puerto). |
| Panel de 5,8 GHz (FPV) | Ninguno en el radar pasivo (no hay iluminadores LTE en 5,8 GHz) | No aporta; puede servirle a la otra persona. |

Conclusión: **para el radar pasivo no hace falta comprar antenas.** La pieza que falta es un filtro de la banda LTE elegida, que se compra después de elegir la torre.

## 4. Lista de compras priorizada (precios estimados, sin verificar hoy)

**Situación actual (9 oct):** hay **un solo HackRF** y se puede conseguir una USRP de NI. Opciones, en orden de preferencia:
1. **USRP-2901** (2 canales coherentes, equivalente a la B210): resuelve sola la sincronía.
2. **HackRF + USRP-2900** (1 canal, 12 bits, equivalente a la B200): viable. La USRP va en vigilancia, donde hace falta rango dinámico, y el HackRF en referencia. Los 10 MHz de CLKOUT del HackRF entran a la REF de la USRP (sin verificar si hace falta atenuador). El desfase de arranque y de fase se corrige después de grabar, correlacionando la señal directa presente en ambos canales. Hay que validar la estabilidad con el divisor.
3. **Segundo HackRF:** la sincronía es la más simple, pero ambos canales quedan en 8 bits.

Si la USRP es prestada, la fila del segundo HackRF de la tabla siguiente sobra.

| Prioridad | Ítem | Para qué | USD aprox. |
|---|---|---|---|
| 1 (solo si tienes 1 HackRF) | Segundo HackRF One, u otro SDR de 2 canales coherentes (bladeRF 2.0 micro, ~500–900; USRP B210, ~1500–2000) | Tener un canal de referencia y otro de vigilancia | ~340 |
| 1 | Cable SMA corto para conectar CLKOUT con CLKIN, y cables para el disparo común | Que los dos HackRF muestreen con el mismo reloj | 5–15 |
| 1 | Divisor de potencia de 2 vías (SMA) | Prueba de sincronía: misma señal en ambos canales | 10–20 |
| 1 | Atenuadores SMA de 10, 20 y 30 dB | Proteger las entradas y evitar la saturación por la torre cercana | 15–25 |
| 1 | Adaptadores N/SMA y 2 cables SMA de baja pérdida de 1–3 m | Conectar las dos antenas | 20–40 |
| 1 | NanoVNA | Comprobar que las antenas resuenan en la banda LTE elegida | 50–70 |
| 2 | Filtro pasabanda de la banda LTE elegida (uno por canal) | Quitar las bandas vecinas que saturan los conversores de 8 bits | 40–120 (dos) |
| 2 | LNA externo para el canal de vigilancia (por ejemplo, Nooelec LaNA) | Subir el eco débil si el cable es largo | ~30 |
| 2 | Dos trípodes o mástiles | Separar y orientar referencia y vigilancia | 30–60 |
| Más tarde | GPSDO | Solo si referencia y vigilancia van en sitios separados | 100–250 |

**Subtotal sin SDR adicional: ~200–380 USD. Con un segundo HackRF: ~540–720 USD.**

Alternativa a considerar: un **KrakenSDR** (5 canales coherentes, ~500–700 USD, estimado) tiene software de radar pasivo propio, pero llega solo hasta ~1,77 GHz. Cubriría LTE de 700 y 850 MHz y la TV digital, no las bandas de 1900 ni de 2600 MHz.

## 5. Riesgos principales

| Riesgo | Efecto | Mitigación |
|---|---|---|
| **Cancelación insuficiente de la señal directa** (el riesgo central) | El eco del dron, decenas de dB más débil, queda enterrado bajo la señal de la torre en un conversor de 8 bits | Aislar en el espacio (vigilancia de espaldas a la torre, edificios en medio), cancelación ECA, medirla temprano (B2 y B4) |
| Saturación por una torre muy cercana | Productos falsos y pérdida de sensibilidad | Atenuadores, filtro, elegir una torre a media distancia |
| Sincronía de los dos HackRF | Sin coherencia no hay correlación útil | Reloj compartido y verificación con el divisor (B3) |
| Señal LTE con carga variable | Con poco tráfico la torre emite menos y la señal es menos "ruidosa", lo que empeora el mapa | Medir a distintas horas; preferir celdas con carga |
| Estructura de la trama LTE | Picos falsos en el mapa distancia-Doppler por las partes repetitivas de la señal | Técnicas de la literatura para suprimirlos (por revisar) |
| Eco del dron muy pequeño (sección radar de ~0,01 m²) | Alcance de solo ~100–150 m para un DJI Mini (estimado) | Empezar con un auto, después un dron grande, después uno pequeño |

## 6. Lo que se sabe y lo que está inferido

- **Sabido:** Chadwick 2017 detectó un quadcopter con radar pasivo 3G y SDR barato, a distancias cortas, con micro-Doppler de ±150 Hz. Los HackRF se pueden sincronizar compartiendo el reloj (CLKOUT→CLKIN) y disparando a la vez (`hackrf_transfer -H`). El HackRF tiene un conversor de 8 bits y capta hasta 20 MHz de ancho, suficiente para una portadora LTE de 10 MHz (resolución en distancia bistática del orden de 30 m).
- **Inferido (cálculos propios, sin medición):** alcance de ~100–150 m para un DJI Mini y ~300–400 m para un Mavic o Phantom, suponiendo 35 dB de cancelación; que 8 bits alcanzan para eso. Es lo que la simulación B2 y la medición B4 deben confirmar o refutar.

## 7. ¿Basta con los papers? No. Vacíos que vale la pena cerrar

Chadwick 2017 sirve como prueba de concepto, pero usa 3G y un USRP, y es de hace casi 10 años. Fu 2018 sirve para el ángulo, pero sobre la emisión del dron. Falta:

1. **Torres y bandas LTE reales en Medellín.** De memoria, sin verificar hoy: en Colombia se usan las bandas de 700, 850, 1900, AWS (1700/2100) y 2600 MHz, y la de 1800 MHz de los papers europeos casi no se usa. Se cierra con B1 (escáner de celdas con el HackRF y CellMapper u OpenCelliD).
2. **Literatura reciente de radar pasivo con LTE o 5G para drones** (posterior a 2018): qué cancelación lograron, cómo suprimieron los picos de la trama LTE y qué alcance midieron. Es la investigación más útil antes de invertir.
3. **Software abierto que ya hace esto:** blah2 (radar pasivo con SDR), pyAPRiL (cancelación y función de ambigüedad) y el software de radar pasivo de KrakenSDR. No verifiqué hoy si blah2 soporta dos HackRF.
4. **Iluminador alternativo:** Colombia adoptó DVB-T2 para la TV digital (de memoria, sin verificar), no ISDB-T, como se dijo antes en el proyecto. Una torre de TV transmite de forma continua y con mucha potencia, así que es un iluminador clásico; habría que comparar con LTE (menos Doppler y menos resolución, pero más señal). El panel cubre desde 600 MHz; la Yagi no.
5. **Normas:** la recepción pasiva no transmite nada, pero conviene confirmar con la ANE que grabar señales celulares sin decodificar contenido es legal (sin verificar). Para los vuelos de prueba aplica el RAC 100 de la Aerocivil (verificado que existe; no revisé hoy sus requisitos).
6. **Sitio de prueba:** un lugar con la torre a la vista para la referencia y una zona despejada de espaldas a ella para vigilar, con una calle con tráfico como primer blanco.
