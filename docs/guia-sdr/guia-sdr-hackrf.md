# Guía práctica de SDR para el radar pasivo (HackRF One + USRP), para un físico

**Versión 3 (9 de octubre de 2026).** Tu proyecto es el **radar pasivo**: detectar drones por el eco que producen al reflejar la señal de una torre celular LTE. La escucha de la emisión del dron la hace otra persona y sale de esta guía.

**Hardware:** tienes **un HackRF One**. El radar necesita **dos canales coherentes** (referencia y vigilancia con el mismo reloj). Las opciones, en orden de preferencia, están en la sección 3.4:
- **A. NI USRP-2901** (dos canales en la misma placa, ya coherentes). El HackRF queda para explorar el espectro y como respaldo.
- **B. HackRF (referencia) + NI USRP-2900 (vigilancia)**, con los 10 MHz del CLKOUT del HackRF a la entrada REF de la USRP.
- **C. Un segundo HackRF**, con CLKOUT → CLKIN.

Las USRP-2900 y 2901 son el mismo hardware que las Ettus B200 y B210: ADC de 12 bits (unos 20 dB más de rango dinámico que los 8 bits del HackRF, justo lo que más falta en el canal de vigilancia) y USB 3.0. Se manejan con el controlador libre **UHD**. Todo lo de esta guía sobre ganancia, saturación y ruido vale para ambos equipos.

Objetivo de diciembre (realista): **un mapa distancia-Doppler, calculado a partir de grabaciones de los dos canales sincronizados, donde un auto en movimiento aparece y el detector CFAR lo marca, con su posición coherente con el GPS.** El dron se intenta en la última parte, pero no es seguro que se logre para diciembre (sección 5).

Esta guía no repite el plan. La arquitectura, las antenas y las tareas B1–B4, C1–C3 están en [plan-de-accion.md](../plan/plan-de-accion.md) y [plan-por-etapas.md](../plan/plan-por-etapas.md). Aquí está **cómo funciona y cómo se usa bien el equipo**, la física del radar pasivo, ejercicios en orden y un cronograma con entregables.

El código de procesamiento listo para usar está en [radar_pasivo_basico.py](radar_pasivo_basico.py): cancelación de la señal directa (ECA), mapa distancia-Doppler y CFAR. Sin argumentos corre una simulación (un blanco a 600 m y +80 Hz, 50 dB bajo la señal directa, cuantizado a 8 bits) y lo detecta; con dos archivos grabados (de `hackrf_transfer` o de la USRP) procesa datos reales.

---

## 0. Uso legal y seguro (léelo primero)

- **Solo recibir.** El radar pasivo no emite nada: usa una torre que ya transmite. El HackRF también puede transmitir; no lo hagas sin licencia. En esta guía ningún comando transmite. Desconfía de cualquier comando con `-t` (`hackrf_transfer -t`) o de bloques "Sink" de GNU Radio que apunten al HackRF.
- **No decodificas comunicaciones.** El radar usa la forma de onda LTE como "linterna"; no extrae el contenido de nadie. Aun así, revisa la norma de tu regulador de telecomunicaciones.
- **Blancos de prueba:** para el auto, usa el tuyo con el GPS del teléfono registrando la posición, en una calle con tráfico normal y respetando las normas de tránsito. Para el dron, respeta la norma de aviación civil de tu país.
- **Cuidar el equipo:** la entrada soporta como máximo **−5 dBm**. No conectes nunca una salida de transmisor a la entrada y no actives el "bias tee" (alimentación por la antena, `-p 1`) salvo con un LNA externo que lo necesite. Conecta y desconecta el cable de reloj con ambos equipos apagados.

---

## 1. Conceptos de SDR desde la física

### 1.1 Qué es un SDR: un lock-in amplifier de banda ancha

Si alguna vez usaste un amplificador lock-in, ya sabes el 80 % de esto.

Una señal de radio en la antena es un voltaje real:

  s(t) = A(t) · cos(2π f_c t + φ(t))

donde f_c es la "portadora" (por ejemplo 2,14 GHz, una portadora LTE) y toda la información está en cómo cambian lentamente la amplitud A(t) y la fase φ(t). Eso se escribe como

  s(t) = Re{ z(t) · e^{i 2π f_c t} },  con  z(t) = A(t) · e^{iφ(t)}

z(t) es la **envolvente compleja**. El HackRF hace exactamente lo que hace un lock-in de dos fases: multiplica la señal por cos(2π f_LO t) y por −sin(2π f_LO t) (el "oscilador local", LO, sintonizado donde pidas), filtra pasa-bajos y digitaliza las dos salidas:

- **I** (en fase) = parte real de z(t)
- **Q** (en cuadratura) = parte imaginaria de z(t)

Así, lo que te entrega el HackRF es una serie de números complejos z[n] = I[n] + i·Q[n]. Una señal a f_LO + 1 MHz aparece en z como e^{+i 2π (1 MHz) t}, que rota en un sentido; una a f_LO − 1 MHz rota en el otro. Por eso **las frecuencias negativas existen y significan "por debajo del centro"**: con muestras complejas ves a ambos lados de la frecuencia sintonizada. La diferencia con un lock-in de laboratorio es que el filtro no es de 1 Hz sino de hasta 20 MHz, así que ves una banda entera a la vez.

### 1.2 Muestreo y ancho de banda

- **Frecuencia de muestreo f_s** (en el HackRF, de 2 a 20 millones de muestras por segundo, MS/s). Con muestreo complejo, el ancho de banda visible es **igual a f_s**: de f_LO − f_s/2 a f_LO + f_s/2. A 20 MS/s ves 20 MHz.
- **Aliasing:** lo que esté fuera de ±f_s/2 se "dobla" hacia adentro (es el mismo fenómeno del efecto estroboscópico de una rueda que parece girar al revés). Para evitarlo, el HackRF tiene un **filtro de banda base** que se ajusta solo a ~0,75·f_s. Consecuencia práctica: los bordes del espectro están atenuados y pueden tener restos de señales dobladas. **Confía en el 75 % central.**
- **No bajes de 8 MS/s** aunque quieras ver poco: por debajo, el filtro no alcanza a cortar y aparecen señales dobladas. Si necesitas menos ancho, captura a 8–10 MS/s y diezma en software.
- **Resolución en frecuencia:** con una FFT de N puntos, cada "bin" mide f_s/N. Es el equivalente a la resolución de un espectrómetro: más N, bins más finos, pero más tiempo de observación (N/f_s segundos).
- **Volumen de datos:** cada muestra son 2 bytes (I y Q de 8 bits). A 20 MS/s son **40 MB/s, 2,4 GB por minuto**. Graba trozos de segundos, no de minutos.

### 1.3 Decibeles sin dolor

- **dB** es una razón de potencias: 10·log10(P2/P1). +3 dB ≈ el doble, +10 dB = ×10, +20 dB = ×100.
- **dBm** es potencia absoluta referida a 1 mW: 0 dBm = 1 mW, −30 dBm = 1 µW, −100 dBm = 0,1 pW.
- **dBi** es la ganancia de una antena respecto de una isotrópica ideal (no amplifica: concentra la potencia en una dirección, como una lente).
- **dBFS** ("full scale") es potencia relativa al máximo del ADC. **El HackRF no está calibrado en potencia absoluta**: los "dB" que muestran `hackrf_sweep`, SDR++ o GNU Radio son relativos. Sirven para comparar, no para afirmar "llegan −80 dBm" sin calibración.

### 1.4 Ruido: el límite físico

- Toda resistencia a temperatura T produce ruido de Johnson-Nyquist con potencia **kTB**. A 290 K eso es **−174 dBm por cada Hz** de ancho de banda.
- Cada amplificador agrega su propio ruido. La **figura de ruido (NF)** dice cuánto empeora la relación señal/ruido al pasar por el receptor. El HackRF tiene una NF del orden de 10–15 dB según banda y ajuste.
- **Piso de ruido** en el ancho de banda B:

  P_ruido [dBm] = −174 + 10·log10(B [Hz]) + NF

  Ejemplo: B = 7,5 MHz (lo útil de una portadora LTE de 10 MHz grabada a 10 MS/s) y NF = 12 dB → −174 + 68,8 + 12 ≈ **−93 dBm**.
- **Ganancia de integración:** correlacionar durante un tiempo T una señal de ancho B gana un factor B·T en SNR. Con 7,5 MHz y 0,5 s, B·T ≈ 3,8·10⁶, es decir **~66 dB**. Es lo mismo que hace un lock-in con constante de tiempo larga: por eso el radar pasivo detecta ecos que están muy por debajo del ruido en la señal cruda.
- **Fórmula de Friis para el ruido:** la NF total la domina **el primer amplificador**. Las pérdidas del cable antes del primer amplificador suman directamente a la NF: 3 dB de cable = 3 dB peor.

### 1.5 Las tres ganancias del HackRF y la saturación

El HackRF tiene tres etapas de ganancia, en este orden:

| Etapa | Rango | Opción en `hackrf_transfer` / `hackrf_sweep` | Dónde está |
|---|---|---|---|
| Amplificador de RF ("amp") | 0 o ~11 dB | `-a 0` / `-a 1` | Antes de todo, en RF |
| LNA ("IF gain") | 0 a 40 dB, pasos de 8 | `-l` | Después del mezclador |
| VGA ("baseband gain") | 0 a 62 dB, pasos de 2 | `-g` | En banda base, antes del ADC |

La USRP tiene una sola perilla de ganancia (de 0 a ~76 dB, `set_rx_gain`) que reparte internamente entre etapas; la lógica de abajo es la misma.

El ADC del HackRF es de **8 bits** (el de la USRP, de 12 bits, da ~20 dB más de margen): 256 niveles, de −128 a +127. Su rango dinámico ideal es 6,02·8 + 1,76 ≈ **50 dB** (en la práctica algo menos). Esto es lo más importante de todo el documento:

- **Poca ganancia:** la señal queda por debajo del escalón del ADC (ruido de cuantización). El piso de ruido que ves es el del ADC, no el del aire.
- **Mucha ganancia:** las señales fuertes (una torre celular, el WiFi del vecino) llegan a ±127 y se **recortan** (clipping). Un recorte es una no-linealidad: genera armónicos y productos de intermodulación, es decir, **señales fantasma** en frecuencias donde no hay nada. Además, cuando el ADC está saturado por una señal fuerte, una débil desaparece. En el radar pasivo esto es crítico: el canal de vigilancia recibe la señal directa de la torre, decenas de dB más fuerte que cualquier eco, y si ella satura el ADC, ninguna cancelación posterior recupera el eco.
- **Lo que hay que buscar** es el punto medio: el ruido del aire (o del receptor) apenas por encima del ruido del ADC, y la señal más fuerte del entorno sin llegar a recortar. Más ganancia **no** es mejor.

Reglas prácticas de ajuste ("gain staging"):
1. Empieza con `-a 0 -l 16 -g 20`. **Cada canal (referencia y vigilancia) se ajusta por separado**: reciben niveles muy distintos.
2. Sube primero el **LNA** (en pasos de 8) y después el **VGA**. Ganancia temprana mejora la NF (Friis); ganancia tardía solo escala todo, ruido incluido.
3. Usa el **amp de RF** (`-a 1`) solo si la señal es débil *y* no hay emisores fuertes cerca. Cerca de una torre celular, casi siempre conviene dejarlo apagado.
4. Comprueba siempre con el histograma de las muestras (ejercicio E4): menos de 1 muestra en 10 000 en ±127/−128.
5. Señal de alerta: si al subir 10 dB de ganancia **todo** el espectro sube 10 dB por igual y aparecen picos nuevos, estás saturando.

### 1.6 Artefactos propios del HackRF

- **Pico de DC en el centro.** Siempre aparece un pico justo en f_LO (fuga del oscilador local y offsets de los ADC). En el radar pasivo molesta poco porque la correlación lo trata como una señal más que la referencia no contiene, pero quítalo restando la media de z (el script lo hace).
- **Imagen espejo.** Si I y Q no están perfectamente balanceados, una señal en +Δf aparece débil también en −Δf.
- **Espurios internos:** picos fijos que no cambian al mover la antena. Para identificarlos, desconecta la antena.
- **Deriva de frecuencia.** El reloj del HackRF es un cristal de cuarzo con tolerancia del orden de ±10–20 ppm, que cambia con la temperatura. A 2,1 GHz, 20 ppm son **~42 kHz**. El Doppler de un dron son decenas de Hz. **Dos receptores con relojes independientes difieren entre sí en kilohertz, y eso destruye por completo la correlación entre canales.** Por eso los dos canales deben compartir el mismo reloj (sección 3.4). Con reloj común, el error de frecuencia es el mismo en ambos canales y se cancela al correlacionar.
- **Fase aleatoria entre placas.** Aun con reloj común, dos equipos distintos tienen sintetizadores distintos, así que la fase relativa entre canales es aleatoria en cada arranque o resintonización (constante durante la grabación). Para el radar pasivo no importa, porque la cancelación y el módulo del mapa la absorben. Para medir ángulo más adelante sí importará y habrá que calibrarla.
- **Desfase de arranque.** Dos equipos distintos nunca empiezan a grabar exactamente en la misma muestra (en la USRP-2901 este problema no existe: sus dos canales arrancan juntos). Se corrige por software: la señal directa entra a ambos canales con retardo físico casi cero, así que el pico de su correlación cruzada marca el desfase (función `alinear` del script).

### 1.7 Antenas, cables y conectores

- Una antena es un resonador: transfiere potencia bien solo en su banda. La Yagi de 824–2700 MHz y el panel de 600–6000 MHz cubren las bandas LTE de 1,8–2,7 GHz; la telescópica (ANT500) sirve para aprender, no para medir.
- **Conectores:** el HackRF usa **SMA hembra**. Muchas antenas WiFi son **RP-SMA** (el pin está al revés) y "encajan" sin hacer contacto. Si las dos piezas tienen agujero, no hay conexión.
- **Cables:** a 2 GHz un cable delgado (RG-174) pierde ~0,5–1 dB por metro. Usa cables cortos y alarga por USB, no por coaxial. **Ambos canales deben tener cables parecidos**: el retardo del cable (~5 ns por metro) desplaza el cero de distancia.
- El NanoVNA (tarea C1) mide cuánta potencia refleja la antena (S11/VSWR). Úsalo antes de culpar al software.

---

## 2. Física del radar pasivo

### 2.1 La idea en una frase

La torre LTE ilumina todo con una señal parecida a ruido (OFDM). Un canal (**referencia**, la Yagi apuntada a la torre) graba esa señal limpia. El otro canal (**vigilancia**, el panel apuntado a la zona a vigilar) graba la mezcla de la señal directa, los ecos de edificios y, muy por debajo, el eco del blanco. **Correlacionar la vigilancia con copias de la referencia retardadas y corridas en frecuencia** encuentra el eco: el retardo da la distancia y el corrimiento da la velocidad. Es un filtro adaptado (matched filter), o un lock-in cuya referencia es la propia señal de la torre.

### 2.2 Geometría bistática

- Transmisor (torre) y receptor están separados por la **línea de base** L. Un blanco a distancia R_T de la torre y R_R del receptor produce un eco que recorre R_T + R_R, frente a L de la señal directa.
- Lo que mides es la **distancia bistática** ΔR = R_T + R_R − L, que es retardo × c. Los puntos con el mismo ΔR forman un **elipsoide con focos en la torre y en el receptor** (como en óptica: todos los caminos de igual longitud entre dos focos). Por eso una sola medida de distancia no da la posición: da una elipse. La posición necesita el ángulo (Etapa 2) o varias torres.
- **Resolución en distancia:** ΔR_min ≈ c / B. Con 7,5 MHz útiles, unos **40 m**; con una portadora de 20 MHz bien aprovechada, ~15 m. Cada muestra de retardo a 10 MS/s equivale a c/f_s = 30 m.
- **Doppler bistático:** f_D = −(1/λ)·d(R_T + R_R)/dt. Si el blanco se mueve a velocidad v, como máximo |f_D| = 2v/λ (cuando se mueve en la bisectriz). A 2,1 GHz (λ ≈ 14 cm): un auto a 15 m/s da hasta ~210 Hz; un dron a 5 m/s, hasta ~70 Hz. Un blanco que se mueve sobre la elipse (tangente a ella) da Doppler cero.
- **Resolución en Doppler:** 1/T. Con 0,5 s de integración, 2 Hz.

### 2.3 Cuánta señal vuelve (y por qué empezar con un auto)

Ecuación del radar bistático (potencia recibida del eco):

  P_eco = PIRE_torre · G_rx · λ² · σ / ((4π)³ · R_T² · R_R²)

σ es la **sección eficaz radar** (RCS), el "tamaño aparente" del blanco para las ondas: un auto, ~10 m²; un dron pequeño, ~0,01 m² (30 dB menos).

Ejemplo ideal (espacio libre, PIRE de la torre 60 dBm, R_T = 1 km, R_R = 100 m, panel de 8 dBi, λ = 0,14 m):
- Auto: P_eco ≈ −72 dBm, unos 20 dB sobre el ruido de −93 dBm, antes de integrar.
- Dron: P_eco ≈ −102 dBm, ~9 dB bajo el ruido, pero +66 dB de integración lo dejan muy arriba.

Con esos números el dron parecería fácil. **No lo es**, por lo de la sección siguiente: en la práctica se pierden varias decenas de dB. El auto, en cambio, tiene 30 dB de margen extra y se mueve rápido, lejos del Doppler cero. Por eso es el **primer blanco**.

### 2.4 El verdadero enemigo: la señal directa y el clutter

- En el canal de vigilancia la señal directa de la torre y los ecos de edificios (**clutter**, Doppler cero) son 50–90 dB más fuertes que el eco del dron.
- El ADC de 8 bits tiene ~50 dB de rango dinámico. Si la señal directa satura el ADC, el eco se pierde para siempre. Por eso, en este orden:
  1. **Física:** ubica el panel de vigilancia con la torre detrás o tapada por un edificio. Cada dB que la geometría quita es un dB que el ADC no tiene que manejar.
  2. **Ganancia:** ajusta el canal de vigilancia para que la señal directa no recorte (sección 1.5).
  3. **Cancelación en software (ECA):** resta de la vigilancia la combinación de copias retardadas de la referencia que mejor la explica (mínimos cuadrados). Elimina la señal directa y todo lo quieto. Tarea B4 del plan: medir cuántos dB cancelas.
- **Lo que limita la cancelación:**
  - El ruido del canal de **referencia**: la ECA lo copia a la salida. En la simulación del script, con la referencia a 30 dB sobre su ruido, la cancelación se queda en ~29 dB. Por eso la Yagi debe apuntar bien a la torre y su canal no debe recortar.
  - Relojes no compartidos (deriva relativa): la cancelación cae a casi nada.
  - Movimiento de árboles, ventiladores, tráfico: clutter con Doppler pequeño que la ECA no quita del todo.
- **Consecuencia importante:** la ECA borra todo lo que tiene Doppler ~0. **Un dron quieto en el aire (hover) es invisible** para este radar; solo se ve si se mueve con una componente a lo largo de la elipse.

### 2.5 Mapa distancia-Doppler y CFAR

- El **mapa distancia-Doppler** (función de ambigüedad cruzada) es |∑ vig[n] · ref*[n − τ] · e^{−i2π f_D n/f_s}|² sobre una grilla de retardos τ y Doppler f_D. Un blanco es un punto brillante en (ΔR, f_D).
- El script lo calcula "por lotes": corta la grabación en trozos de 1 ms, correlaciona cada trozo con la referencia (vía FFT) y luego hace una FFT a través de los trozos para obtener el Doppler. Ve Doppler de ±500 Hz, suficiente para autos y drones.
- **CFAR (tasa de falsa alarma constante):** en vez de un umbral fijo, compara cada celda con el promedio de sus vecinas (dejando unas celdas de guarda). Así se adapta a zonas del mapa más ruidosas. Es la misma idea del código CFAR de PLFM_RADAR, que puedes reutilizar.
- **Particularidades de LTE como iluminador:**
  - La señal LTE tiene estructuras periódicas (prefijo cíclico, señales de sincronización cada 5 ms, pilotos), que crean picos falsos en el mapa. Casi todos caen a distancias de kilómetros, fuera de tu zona, pero conviene conocerlos.
  - **El tráfico cambia la iluminación:** con poca carga (de noche) la torre transmite casi solo pilotos y la señal es más pobre. Mide a distintas horas.
  - Usa la frecuencia de **bajada** (downlink, la que emite la torre), no la de subida (la que emiten los teléfonos).

---

## 3. Operar bien los equipos

### 3.1 Software (de más visual a más programable)

1. **SDR++**: receptor visual con espectro y cascada. Sirve para encontrar las portadoras LTE y probar ganancias en vivo.
2. **Herramientas `hackrf_*`** (libhackrf): `hackrf_info`, `hackrf_transfer` (graba I/Q a un archivo), `hackrf_sweep` (barre bandas anchas), `hackrf_clock` (reloj externo).
   **UHD** para la USRP: `uhd_find_devices`, `uhd_usrp_probe` y el módulo de Python `uhd`. En Windows, NI instala UHD con su controlador NI-USRP; en Linux, el paquete `uhd-host` y `python3-uhd`. Para UHD, la USRP-2900 aparece como "B200" y la 2901 como "B210".
3. **Python** (numpy, scipy, matplotlib) para el procesamiento: [radar_pasivo_basico.py](radar_pasivo_basico.py).
4. **GNU Radio**, para tiempo real más adelante. Para diciembre no es imprescindible: se trabaja sobre grabaciones.

DragonOS (tarea T0 del plan) trae libhackrf y UHD instalados.

### 3.2 Comandos base

Ver los equipos conectados y sus números de serie:
```bash
hackrf_info
```

Barrer las bandas LTE para encontrar portadoras de bajada (bins de 100 kHz):
```bash
hackrf_sweep -f 1800:2700 -w 100000 -a 0 -l 16 -g 20 -N 20 > lte_sweep.csv
```
`-f` va en **MHz**. Cada línea del CSV es `fecha, hora, Hz_bajo, Hz_alto, ancho_bin, n_muestras, dB, dB, ...`. Los dB son relativos (sin calibrar). Una portadora LTE se ve como una "meseta" plana de 5, 10, 15 o 20 MHz de ancho, siempre encendida.

Grabar 1 s de un canal a 2,14 GHz con 10 MS/s (20 MB), eligiendo la placa por número de serie:
```bash
hackrf_transfer -d <serie> -r ref.iq -f 2140000000 -s 10000000 \
  -a 0 -l 16 -g 20 -n 10000000
```
Cada segundo imprime la tasa de transferencia; debe estar cerca de 2 × f_s bytes/s. Si baja, se pierden muestras.

### 3.3 Leer una grabación en Python y revisar la ganancia

```python
import numpy as np
from scipy import signal
import matplotlib.pyplot as plt

fs = 10e6
raw = np.fromfile("ref.iq", dtype=np.int8)
z = (raw[0::2] + 1j * raw[1::2]).astype(np.complex64) / 128.0   # escala a ±1

clip = np.mean(np.abs(raw.astype(np.int16)) >= 127)
print(f"recorte: {clip:.2e}  (objetivo < 1e-4)")
print(f"potencia media: {10*np.log10(np.mean(np.abs(z)**2)):.1f} dBFS")
z = z - z.mean()   # quita el pico de DC

f, P = signal.welch(z, fs=fs, nperseg=4096, return_onesided=False)
plt.plot(np.fft.fftshift(f)/1e6, 10*np.log10(np.fft.fftshift(P)))
plt.xlabel("MHz respecto del centro"); plt.ylabel("dB/Hz (relativo)"); plt.show()
```

### 3.4 Dos canales coherentes: las tres configuraciones

En todas, la condición es la misma: **los dos canales deben derivar su frecuencia y su muestreo del mismo oscilador de 10 MHz**. Cambia cómo se logra.

**A. USRP-2901 sola (recomendada).** Sus dos entradas RX comparten el mismo oscilador local y el mismo reloj de muestreo, y arrancan juntas. No hay cable de reloj ni desfase de arranque. Referencia en RX de un canal (Yagi), vigilancia en el otro (panel), cada uno con su propia ganancia. Con dos canales, la placa admite un reloj maestro de hasta ~30 MHz, así que usa `master_clock_rate=20e6` para obtener 10 MS/s exactos.

**B. HackRF como referencia + USRP-2900 como vigilancia.** El HackRF es el que manda en el reloj:
1. Con ambos apagados, cable SMA corto de **CLKOUT del HackRF** a **REF IN de la USRP**. Revisa en la hoja de datos de la USRP el nivel admitido en REF IN; si la señal del HackRF lo excede, intercala un atenuador SMA de 6–10 dB.
2. Activa CLKOUT en el HackRF con `hackrf_clock` (revisa `hackrf_clock -h` en tu versión de firmware).
3. En la USRP, fija la fuente de reloj externa y comprueba que enganchó (sensor `ref_locked`, en el código de abajo).
4. La USRP va en vigilancia porque su ADC de 12 bits aguanta mejor la señal directa fuerte; la referencia es una señal limpia y fuerte que los 8 bits del HackRF manejan bien.
5. Los dos programas arrancan en momentos distintos: la función `alinear` del script corrige el desfase usando la señal directa.

**C. Dos HackRF.** CLKOUT de la placa A a CLKIN de la placa B (con `hackrf_clock` para activar CLKOUT), mismo firmware en ambas. Opcionalmente, `hackrf_transfer -H` espera un pulso de disparo en un pin del conector de expansión para arrancar a la vez (la documentación oficial, "Hardware Triggering", indica qué pines unir); si no, `alinear` corrige por software. Es la opción más barata, pero ambos canales tienen solo 8 bits.

**Grabar con la USRP (Python + UHD), configuraciones A y B:**
```python
import numpy as np, uhd

fs, f0, T = 10e6, 2140e6, 5          # muestreo, frecuencia de bajada LTE, segundos
usrp = uhd.usrp.MultiUSRP("master_clock_rate=20e6")
usrp.set_clock_source("external")     # solo configuración B (reloj del HackRF)
print("reloj externo enganchado:", usrp.get_mboard_sensor("ref_locked").to_bool())

canales = [0, 1]                      # A: [0, 1] (ref, vig); B: [0] (vig)
ganancias = 40                        # dB; ajústala con la sección 3.3
x = usrp.recv_num_samps(int(fs * T), f0, fs, canales, ganancias)
for k, c in enumerate(canales):
    np.save(f"usrp_ch{c}.npy", x[k].astype(np.complex64))
```
En la configuración A, después de abrir la placa, puedes dar ganancias distintas a cada canal con `usrp.set_rx_gain(g, canal)`. En la B, lanza al mismo tiempo el HackRF:
```bash
hackrf_transfer -r ref.iq -f 2140000000 -s 10000000 -a 0 -l 16 -g 10 -n 50000000
```
y procesa con `python radar_pasivo_basico.py ref.iq usrp_ch0.npy 10e6`. El script lee tanto los `.iq` de 8 bits del HackRF como los `.npy` de la USRP.

**Configuración C (dos HackRF):**
```bash
F=2140000000; FS=10000000; N=50000000   # 5 s
hackrf_transfer -d <serie_A> -r ref.iq -f $F -s $FS -a 0 -l 16 -g 10 -n $N &
hackrf_transfer -d <serie_B> -r vig.iq -f $F -s $FS -a 0 -l 24 -g 30 -n $N &
wait
python radar_pasivo_basico.py ref.iq vig.iq 10e6
```

**USB:** la USRP necesita un puerto **USB 3.0** (azul). El HackRF va en otro puerto, idealmente en otro controlador. Graba en un SSD: a 10 MS/s, la USRP guarda 80 MB/s por canal en `.npy` (complejos de 32 bits).

### 3.5 Errores típicos (y cómo reconocerlos)

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| La correlación entre canales tiene el pico "borroso" o rotando en fase | Relojes no compartidos: CLKOUT apagado, cable suelto o la USRP sin `ref_locked` | Revisar el cable, `hackrf_clock` y el sensor de la USRP; repetir el ejercicio R3 |
| La USRP no aparece o pierde muestras ("O" en pantalla) | Puerto USB 2.0, cable USB malo | Puerto USB 3.0, cable corto; `uhd_find_devices` |
| La cancelación ECA da pocos dB (< 20) | Referencia ruidosa o saturada, relojes no compartidos | Apuntar mejor la Yagi, ajustar la ganancia de la referencia, verificar el reloj |
| Picos nuevos al subir la ganancia, o "todo sube igual" | Saturación del ADC, casi siempre en vigilancia por la señal directa | Bajar LNA/VGA, apagar `-a`, reubicar el panel para que la torre quede detrás |
| El blanco aparece "corrido" en distancia | Desfase de arranque sin corregir, o cables de distinto largo | Usar `alinear`, igualar cables |
| Mapa vacío con un auto pasando | Auto moviéndose sobre la elipse (Doppler ~0), o fuera del haz del panel | Cambiar de calle o de orientación; calcular el Doppler esperado con el GPS |
| Puntos fijos lejanos en el mapa | Estructura periódica de LTE (pilotos, sincronización) | Normal; anotarlos y excluirlos |
| Huecos o saltos en el tiempo | Muestras perdidas por USB | Puertos y controladores distintos, bajar f_s, SSD |
| Resultados que cambian mucho de día a noche | Carga de tráfico de la torre | Medir en varios horarios; elegir la portadora más cargada |
| Picos que siguen con la antena desconectada | Espurios internos | Anotarlos |
| "No veo nada" | Conector RP-SMA, cable largo, frecuencia de subida en vez de bajada | Revisar conectores y la banda |

---

## 4. Ejercicios, en orden creciente

Cada ejercicio dice qué aprendes y cuándo está **hecho**. Entre paréntesis, la tarea del plan de acción a la que corresponde.

### Base (un receptor a la vez; se puede empezar ya con el HackRF)

**E0. Equipos vivos** (T0). Instala libhackrf y UHD. Ejecuta `hackrf_info` y actualiza el firmware del HackRF. Cuando llegue la USRP, `uhd_find_devices` y `uhd_usrp_probe`.
- **Hecho:** salida de `hackrf_info` (y luego de `uhd_usrp_probe`) sin errores.

**E1. Escuchar radio FM con SDR++.** Sintoniza una emisora de 88–108 MHz con la antena telescópica. Mueve LNA y VGA y observa qué cambia.
- **Hecho:** escuchas una emisora con audio limpio y puedes explicar por qué el espectro de FM tiene unos 200 kHz de ancho.

**E2. El pico de DC y la imagen.** Deja el centro en una zona vacía y observa el pico central. Corre la sintonía 1 MHz: el pico se mueve con el centro, la emisora no.
- **Hecho:** una captura con la emisora, el pico de DC y (si aparece) la imagen identificados.

**E3. Piso de ruido vs ganancia** (T1). Antena desconectada o terminación de 50 Ω. Graba 0,5 s para LNA = 0, 8, 16, 24, 32 y 40 con VGA fija, y mide la potencia media en dBFS (3.3).
- **Hecho:** gráfico de potencia de ruido vs ganancia, **por receptor** (y por canal en la USRP-2901).

**E4. Provocar la saturación a propósito** (T1). Con antena, sintoniza una portadora LTE fuerte. Sube la ganancia hasta que el recorte pase de 10⁻⁴ y mira qué aparece en el espectro.
- **Hecho:** dos espectros (sano y saturado) y el ajuste máximo sin recorte, por receptor. En la USRP, el recorte está en |I| o |Q| ≈ 1,0.

**E5. Error de frecuencia de cada receptor** (T1). Graba 1 s de una emisora FM o de TV digital potente, ubica su centro y compáralo con el nominal: ppm = Δf/f × 10⁶. En frío y tras 15 min encendida.
- **Hecho:** ppm de cada receptor. La **diferencia** entre los dos te dice cuánto se desalinearían sin reloj común (en la USRP-2901 los dos canales comparten reloj, así que es una sola medida).

### Radar pasivo

**R1. Encontrar la torre y caracterizar su señal** (B1). Barre 1,8–2,7 GHz con `hackrf_sweep` y localiza las portadoras LTE de bajada (mesetas de 10 o 20 MHz). Ubica las torres en CellMapper u OpenCelliD. Graba 1 s de la mejor portadora y calcula su autocorrelación (la "ambigüedad propia"): un pico angosto en retardo cero y algunos picos lejanos por la estructura de LTE. Repite de día y de noche.
- **Hecho:** 2 o 3 portadoras candidatas con frecuencia, ancho, torre, distancia y rumbo; la autocorrelación de la elegida; y la diferencia de potencia día/noche.

**R2. Simulación de punta a punta** (B2). Corre `radar_pasivo_basico.py` sin argumentos y entiende cada función. Después modifícala: baja el eco de 50 a 60, 70 y 80 dB bajo la señal directa; sube el ruido de la referencia; cambia el Doppler del blanco a 0 Hz y comprueba que desaparece; pon una portadora sin reloj común (multiplica la vigilancia por e^{i2π·5000·t}) y mira cómo cae la cancelación.
- **Hecho:** dos curvas: SNR del blanco vs eco/directa, y cancelación vs SNR de la referencia. Con ellas sabes qué tan débil puede ser un eco con 8 bits.

**R3. Reloj común: verlo con tus propios ojos** (B3). Un divisor de potencia (splitter) de 2 vías, alimentado por una antena, a los dos canales. Calcula la fase de la correlación cruzada entre canales en ventanas de 10 ms y grafícala en el tiempo.
- **Configuraciones B y C:** graba 10 s **sin** el cable de reloj y 10 s **con** él. Sin reloj común, la fase gira linealmente (son batidos, como dos diapasones casi iguales) y la pendiente es la diferencia de frecuencia, que debe coincidir con E5. Con reloj común, la fase queda casi plana.
- **Configuración A:** la fase debe salir plana desde el principio. Mide además la diferencia de ganancia entre canales y repite tras resintonizar: verás que la fase relativa cambia en cada sintonía pero queda fija durante la grabación (1.6).
- **Hecho:** los gráficos, y deriva de fase < unos pocos grados en 60 s con reloj común.

**R4. Arranque y alineación** (B3). Con el splitter, arranca las grabaciones 10 veces y mide el desfase en muestras con `alinear`. En la configuración A debe ser 0 siempre; en B y C, cambia en cada arranque y `alinear` lo corrige.
- **Hecho:** tabla de 10 arranques con el desfase de cada uno, y la alineación verificada.

**R5. Montar el sitio.** Cuando lleguen las antenas, mídelas con el NanoVNA (C1). Yagi de referencia apuntada a la torre; panel de vigilancia apuntado a una calle, con la torre detrás o tapada. Graba ambos canales y compara la potencia de la señal directa en cada uno.
- **Hecho:** la señal directa en vigilancia está lo más abajo posible respecto de la referencia (anota cuántos dB), y ningún canal recorta.

**R6. Cancelación con datos reales** (B4). Graba 10 s sin blancos en movimiento evidentes y pasa la grabación por el script.
- **Hecho:** dB de cancelación logrados y un mapa "vacío" donde solo queda residuo cerca de Doppler cero.

**R7. Primer blanco: un auto.** Maneja tu auto por la calle vigilada a 30–50 km/h con el GPS del teléfono grabando (o grabate desde la acera con un auto conocido). Graba 10–30 s y procesa en tramos de 0,5 s. Con las coordenadas de la torre, del receptor y del GPS, calcula el ΔR y el f_D esperados (2.2) y compáralos con el mapa.
- **Hecho:** una secuencia de mapas donde el auto se mueve, y una tabla de ΔR y f_D medidos vs esperados.

**R8. Detección automática.** Aplica el CFAR a cada tramo y une las detecciones en el tiempo (la más cercana a la anterior; o el tracker de PLFM_RADAR).
- **Hecho:** en 5 pasadas del auto, cuántas veces lo detecta y cuántas falsas alarmas da por minuto de grabación vacía.

**R9. Intento con dron** (meta extendida). Dron moviéndose (no en hover) a 20–50 m del receptor, dentro del haz del panel, alejándose y acercándose en línea recta. Integra 0,5–1 s.
- **Hecho:** intento documentado, detecte o no, con la distancia y la velocidad del dron. Si no se ve, el informe de R2 y R6 dice cuántos dB faltan.

---

## 5. Cronograma semana a semana (12 de octubre al 18 de diciembre de 2026)

Supuesto: unas 6–8 horas por semana. En la semana 1 pide lo que falta, porque los envíos pueden tardar: **un splitter de 2 vías que cubra 0,7–3 GHz, cables SMA cortos, una carga de 50 Ω SMA y el NanoVNA**.

| Semana | Fechas | Qué hacer | Entregable verificable |
|---|---|---|---|
| 1 | 12–16 oct | **Decidir y pedir el segundo canal** (USRP-2901, o USRP-2900, o segundo HackRF). E0, E1, E2 con el HackRF. Correr la simulación (R2, primera pasada). Pedir splitter, cables, carga y NanoVNA | Pedido hecho; `hackrf_info`; el script detecta el blanco simulado en tu PC |
| 2 | 19–23 oct | E3, E4, E5 con el HackRF | Tabla del HackRF: ruido vs ganancia, ajuste máximo sin recorte, ppm |
| 3 | 26–30 oct | R1 (torres y señal LTE). R2 completo | Portadora elegida con su torre; las dos curvas de la simulación |
| 4 | 2–6 nov | Llega el segundo canal: E0, E3–E5 con él. R3 (reloj común con splitter) | Tabla del segundo receptor; gráficos de fase (cierra T1) |
| 5 | 9–13 nov | R4. Medir antenas con el NanoVNA (C1) | Tabla de 10 arranques alineados; S11 de las antenas |
| 6 | 16–20 nov | R5 (sitio y antenas) y R6 (cancelación real) | dB de cancelación con datos reales; mapa vacío |
| 7 | 23–27 nov | R7 (auto) | Secuencia de mapas con el auto y comparación con el GPS |
| 8 | 30 nov–4 dic | R8 (CFAR y seguimiento) | Tasa de detección en 5 pasadas y falsas alarmas por minuto |
| 9 | 7–11 dic | R9 (dron), o repetir R7–R8 en otra calle si algo se atrasó | Intento con dron documentado |
| 10 | 14–18 dic | Respaldo de atrasos e informe | **Hito de diciembre:** mapa distancia-Doppler con el auto detectado por CFAR desde grabaciones de dos canales sincronizados, más un informe con la cancelación lograda y lo que falta para el dron |

**Qué es realista y qué no.** El auto en diciembre es realista si el segundo canal llega a fines de octubre y el reloj común funciona en la primera semana de noviembre: es la pieza crítica, y por eso R3 va en la semana 4. Hasta entonces, las semanas 1–3 solo necesitan el HackRF y el PC. Si el segundo canal se atrasa, cada semana de atraso empuja R3–R8 y el dron sale del plan de diciembre. El dron es incierto: depende de cuántos dB de cancelación logres en R6, y Chadwick (2017) lo logró solo a corta distancia. Si te atrasas, se puede recortar R9. Lo que **no** se puede recortar es E3–E5 (sin conocer cada receptor, los datos no son confiables), R3 y R6.

### Después de diciembre

1. **Dron a más distancia:** mejor cancelación (ECA por lotes, más taps, filtros adaptativos), integración más larga, mejor ubicación del panel, portadoras de 20 MHz.
2. **Tiempo real:** pasar el procesamiento a GNU Radio o a Python en flujo continuo (blah2 y pyAPRiL son referencias).
3. **Ángulo (Etapa 2):** con la USRP-2901, el HackRF puede pasar a ser la referencia (con su CLKOUT a la REF de la USRP) y los dos canales de la USRP a ser dos antenas de vigilancia: la diferencia de fase entre ellas da el ángulo del eco, tras calibrar la fase entre canales.
4. **5G NR** como iluminador, cuando la cadena LTE funcione.

---

## 6. Glosario mínimo

- **Banda base:** la señal bajada a frecuencias alrededor de 0 (la envolvente compleja z(t)).
- **Bistático:** transmisor y receptor en lugares distintos.
- **CFAR:** detector con umbral adaptativo que mantiene constante la tasa de falsas alarmas.
- **Clutter:** ecos indeseados de objetos fijos (edificios, suelo).
- **Downlink / uplink:** bajada (torre → teléfono) / subida (teléfono → torre). El radar usa la bajada.
- **ECA (Extensive Cancellation Algorithm):** cancelación por mínimos cuadrados de la señal directa y el clutter.
- **LO (oscilador local):** la frecuencia de referencia del receptor; donde sintonizas.
- **OFDM:** modulación con muchas subportadoras paralelas (LTE, WiFi). Para el radar, parece ruido: buena "linterna".
- **PIRE:** potencia radiada equivalente isotrópica (potencia del transmisor × ganancia de su antena).
- **RCS (σ):** sección eficaz radar, el "tamaño" del blanco para las ondas.
- **SNR:** relación señal/ruido, en dB.
- **VSWR / S11:** cuánto refleja una antena; VSWR < 2 es aceptable.
