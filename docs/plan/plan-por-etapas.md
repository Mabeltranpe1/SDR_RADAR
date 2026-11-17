# Radar pasivo LTE con dos HackRF One: plan por etapas

*Revisado el 9 de octubre de 2026. El proyecto es el radar pasivo en sí. La escucha de la emisión de radio del dron la hace otra persona y ya no forma parte de este plan (ver el apéndice de [plan-de-accion.md](plan-de-accion.md)).*

## Idea en una línea

Una torre LTE ilumina la zona. Un HackRF graba la señal directa de la torre (**referencia**, con la Yagi apuntada a la torre) y otro graba la zona vigilada (**vigilancia**, con el panel). Se resta la señal directa y se correlaciona lo que queda con la referencia. Un blanco que se mueve aparece como un pico en el mapa **distancia–Doppler**. Es el enfoque de Chadwick (2017) llevado de 3G a LTE.

## Supuestos

- **Hardware:** 2 HackRF One, una Yagi o log-periódica de 824–2700 MHz (referencia), un panel de 600–6000 MHz (vigilancia), microcontroladores y un PC con dos controladores USB.
- **Iluminador:** una portadora LTE FDD de 10 MHz. En Colombia lo más probable es AWS (downlink 2110–2155 MHz), 1900 MHz (1930–1990) o 2600 MHz, todas cubiertas por la Yagi. La banda de 700 MHz no la cubre. Se confirma en la Etapa 1.
- **Muestreo:** 15,36 MS/s por canal, la tasa nativa de LTE de 10 MHz. Da unos 30 m de resolución en distancia bistática.
- **Doppler esperado** a 2,1 GHz (λ ≈ 14 cm): un dron a 10 m/s da hasta unos 140 Hz y un auto a 15 m/s unos 210 Hz. Con integración de 0,5–1 s, la resolución es de 1–2 Hz.
- **Límite real del sistema:** cuánta señal directa logres cancelar con un conversor de 8 bits. El presupuesto de enlace supuso 35 dB. Con eso, un DJI Mini se detectaría a unos 100–150 m y un Phantom a unos 300–400 m. Son estimaciones mías, sin medir.

## Etapas

Cada etapa tiene una pregunta que responde y una prueba de salida. No conviene pasar a la siguiente sin cumplirla, porque cada una depende de la anterior.

| Etapa | Pregunta que responde | Prueba de salida | Necesita |
|---|---|---|---|
| **0. Simulación** | ¿Funciona la cadena completa con 8 bits y cuánta cancelación hace falta? | Simulación que detecta un dron sintético; curva de SNR frente a la cancelación | Solo PC |
| **1. Recepción y caracterización** | ¿Qué torre uso y cómo es su señal real? | Celda elegida (frecuencia, PCI, ubicación) y su función de ambigüedad medida | 1 HackRF, cualquier antena |
| **2. Dos canales alineados** | ¿Graban los dos HackRF muestra a muestra? | Retardo de 0 muestras en 10 de 10 arranques y deriva de fase pequeña en 60 s | 2 HackRF, cable de reloj, divisor |
| **3. Cancelación de la señal directa** | ¿Cuántos dB de señal directa logro quitar? | Cancelación medida en datos reales (meta ≥ 35 dB) | 2 HackRF, Yagi y panel |
| **4. Mapa distancia–Doppler** | ¿Veo un mapa limpio, con el clutter solo en Doppler cero? | Mapa con piso de ruido plano y CFAR funcionando sobre datos reales | Lo anterior |
| **5. Blancos fáciles** | ¿Detecto algo que se mueve y que yo conozco? | Autos en una vía (grabados en video) y luego un reflector de esquina llevado por una persona, en la distancia y Doppler correctos | Lo anterior y un reflector casero |
| **6. Dron** | ¿Detecto un dron y a qué distancia? | Detección a distancias conocidas, comparada con el registro GPS del dron | Dron de prueba y vuelo conforme al RAC 100 |
| **7. Ángulo** | ¿Desde qué dirección viene el eco? | Ángulo del reflector o del dron con error medido | Ver opciones abajo |

### Notas por etapa

**Etapa 0.** Es lo que más reduce el riesgo antes de gastar en hardware. Simula una señal tipo LTE con sus señales de control periódicas (CRS, PSS/SSS), la señal directa, el clutter, el eco y el ruido, cuantiza a 8 bits, cancela con ECA, calcula el mapa y detecta con CA-CFAR.

**Etapa 1.** La señal LTE real no es ruido ideal. Con poco tráfico, las señales de control generan picos falsos en la autoambigüedad. Medirla en la celda elegida te dice qué tan limpio será el mapa y si hace falta filtrar o reconstruir la referencia.

**Etapa 2.** El HackRF permite compartir reloj (CLKOUT → CLKIN) y disparar las dos placas a la vez. El error de fase restante se corrige grabando la misma señal en ambos canales con un divisor y midiendo la diferencia.

**Etapa 3.** Combina geometría y algoritmo. Elige un sitio donde un edificio tape la línea directa hacia el panel de vigilancia, apunta la Yagi a la torre y aplica ECA (o su versión por lotes, ECA-B) sobre las primeras decenas o centenas de retardos.

**Etapa 5.** El reflector de esquina triédrico es un blanco calibrado y barato (lámina de aluminio, unos 10 USD). Con aristas de 20 cm, a 2,1 GHz su RCS es de unos 0,3 m² (−5 dBsm), unos 20 dB más que un DJI Mini (~−25 dBsm) y 10 dB más que un Phantom (~−15 dBsm). Con un reflector más chico (aristas de 10 cm, unos −17 dBsm) se imita a un Phantom. Si no lo ves, tampoco verás el dron. Si lo ves, el margen que sobra te dice a qué distancia esperar al dron.

**Etapa 6.** Sumar micro-Doppler de hélices es opcional: es mucho más débil que el eco del cuerpo.

**Etapa 7.** Hay tres opciones, de menor a mayor costo:
1. **Girar el panel de vigilancia** con un servo y tomar el ángulo del máximo del eco. Es lento y de baja precisión (±10–20°), pero cuesta unos 20 USD.
2. **Conmutar dos antenas de vigilancia** separadas λ/2 sobre el mismo HackRF, con un conmutador RF manejado por un microcontrolador, y comparar la fase del pico del eco en cada mitad de la integración. Es barato (unos 20–40 USD) y lo propongo yo, sin haberlo validado.
3. **Agregar un tercer HackRF** como segundo canal de vigilancia coherente y hacer interferometría (unos 300–350 USD más).

Antes de elegir, hay que confirmar qué son los 4 puertos del panel. Si son elementos independientes, podrían servir para la opción 2.

## Qué es realista para diciembre

- **Muy probable:** Etapas 0 a 4, que dependen sobre todo de tu trabajo y no del entorno.
- **Probable:** Etapa 5 con autos y con el reflector.
- **Meta ideal, sin garantía:** Etapa 6 (dron). Depende de cuánta cancelación logres en la Etapa 3. Si en la Etapa 3 la cancelación queda muy por debajo de 35 dB, ese es el resultado a reportar, junto con lo que lo limita.
- **Después de diciembre:** Etapa 7.

## Proyectos y referencias para reutilizar

- **Chadwick (2017):** el método base, ya revisado en el proyecto.
- **pyAPRiL:** ECA y función de ambigüedad en Python.
- **blah2:** radar pasivo abierto con SDR. Conviene revisar si ya soporta dos HackRF.
- **PLFM_RADAR:** su código de CFAR, clustering y tracking (`9_Firmware/9_3_GUI/v7/processing.py`) sirve para las Etapas 4 y 5.

Todo esto lo conozco, pero no lo revisé hoy.
