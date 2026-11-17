# Plan de acción: radar pasivo LTE

*Revisado el 9 de octubre de 2026. Las etapas y su porqué están en [plan-por-etapas.md](plan-por-etapas.md). La escucha de la emisión del dron ya no es parte de este proyecto: sus tareas pasaron al apéndice.*

Supuestos: 2 HackRF One, una Yagi o log-periódica de 824–2700 MHz (referencia), un panel de 600–6000 MHz (vigilancia) y un PC. Mientras llegan las antenas basta la antena telescópica del HackRF.

Cada tarea dice qué necesita y cuándo está **hecha**.

## Etapa 0: base y simulación (solo PC)

**T0. Entorno.** Instala GNU Radio 3.10, las herramientas `hackrf` y Python con numpy, scipy y matplotlib. DragonOS en un USB es el atajo.
- **Hecho:** `hackrf_info` muestra las dos placas con la misma versión de firmware.

**S1. Simulación del radar completo.** Es la más importante del proyecto:
1. Genera una señal OFDM tipo LTE de 10 MHz a 15,36 MS/s, con datos aleatorios y además las señales de control periódicas (CRS, PSS/SSS) para poder simular una celda con poco tráfico.
2. Arma el canal de vigilancia: señal directa, clutter estático, eco con retardo y Doppler (por ejemplo, 300 m bistáticos y 100 Hz) y ruido.
3. Cuantiza ambos canales a 8 bits.
4. Aplica ECA, calcula el mapa distancia–Doppler con 0,5 s de integración y detecta con CA-CFAR.
- **Hecho:** el eco aparece en la celda correcta. Tienes la curva de SNR de detección frente a la relación eco/señal directa, con y sin cuantización, y el mínimo eco detectable con 8 bits.
- Reutiliza la ECA y la función de ambigüedad de pyAPRiL si te ahorra tiempo.

**S2. Presupuesto de enlace con tu geometría.** Rehaz el cálculo del otro hilo con la torre real (cuando la tengas de B1), la ganancia de tus antenas y el resultado de S1.
- **Hecho:** una tabla de RCS mínimo detectable a 100, 200 y 500 m para tu sitio, y la distancia esperada para el reflector de esquina y para el dron.

**S3. Simular las antenas** (4nec2 o MMANA-GAL): una log-periódica genérica de 824–2700 MHz.
- **Hecho:** ganancia y ancho de haz en la banda LTE elegida, para saber cuánto creerle al anuncio y qué tan ancho es el haz de vigilancia.

## Etapa 1: recepción y caracterización de la señal (1 HackRF)

**T1. Caracterizar cada HackRF.** Mide el piso de ruido por ajuste de ganancia (amplificador, LNA y VGA), la ganancia a la que satura frente a una celda LTE cercana y el error de frecuencia en ppm.
- **Hecho:** una tabla por placa con esos tres datos.

**B1. Elegir la celda iluminadora.** Con un escáner de celdas LTE (`srsRAN` cell_search o LTE-Cell-Scanner) y CellMapper u OpenCelliD.
- **Hecho:** 2 o 3 celdas candidatas de 10 MHz con frecuencia, PCI, coordenadas de la torre, distancia y rumbo desde tu sitio. Para cada una, indica si un edificio tapa la línea directa hacia la zona a vigilar.

**B2. Caracterizar la señal real.** Graba 10 s de la celda elegida a 15,36 MS/s en varios horarios y calcula su autoambigüedad (correlación de la señal consigo misma en retardo y Doppler).
- **Hecho:** sabes cuánto bajan los lóbulos laterales respecto al pico (en dB) en hora pico y en hora valle, y si hace falta filtrar las señales de control o reconstruir la referencia. Usa esas grabaciones como entrada de S1 en lugar de la señal sintética.

## Etapa 2: dos canales alineados (2 HackRF)

**B3. Sincronizar.** Conecta CLKOUT de una placa a CLKIN de la otra y el pin de disparo del header, y graba a la vez con `hackrf_transfer -H` la misma señal a través de un divisor de potencia (con atenuador si la señal es fuerte).
- **Hecho:** la correlación cruzada da el pico en retardo cero en 10 de 10 arranques, la fase relativa deriva menos de unos pocos grados en 60 s y no se pierden muestras en grabaciones de 60 s.

## Etapa 3: cancelación de la señal directa (requiere las antenas)

**B4. Primer montaje real.** Yagi apuntada a la torre (referencia) y panel hacia la zona a vigilar (vigilancia), en un sitio donde un edificio tape la línea directa al panel. Antes, mide ambas antenas con el NanoVNA.
- **Hecho:** cancelación medida en datos reales, en dB, para 3 o más posiciones del panel. La meta es 35 dB o más. Si queda corta, anota qué la limita (saturación, clutter, sincronía).

## Etapa 4: mapa distancia–Doppler

**B5. Procesamiento sobre datos reales.** Pasa las grabaciones de B4 por la cadena de S1 y suma la representación del mapa. Primero fuera de línea; después, casi en tiempo real (un mapa por segundo).
- **Hecho:** el mapa muestra el clutter solo en Doppler cero, con el resto del piso plano, y el CFAR da pocas falsas alarmas en una grabación sin blancos.

## Etapa 5: blancos fáciles

**B6. Autos.** Vigila una vía con tráfico y graba video al mismo tiempo.
- **Hecho:** detecciones de autos con distancia y Doppler coherentes con el video.

**B7. Reflector de esquina.** Arma uno triédrico de aluminio (aristas de 20 cm, unos −5 dBsm a 2,1 GHz) y que alguien lo lleve caminando o en bicicleta a distancias conocidas. Después, uno de 10 cm (unos −17 dBsm, parecido a un Phantom).
- **Hecho:** la distancia máxima a la que se detecta cada reflector. Con S2 eso predice el alcance para el dron.

## Etapa 6: dron

**B8. Vuelos de prueba.** Vuela a distancias conocidas, cumpliendo el RAC 100 de la Aerocivil, con el registro GPS del dron. Una opción intermedia es colgarle el reflector pequeño al dron.
- **Hecho:** probabilidad de detección y distancia máxima comparadas con lo que predijo S2.

## Etapa 7: ángulo (después de diciembre)

**B9.** Simula primero en Python la opción de conmutar dos antenas de vigilancia sobre un HackRF (error de ángulo frente a la SNR y la separación). Después, pruébala con el reflector. La alternativa simple es girar el panel con un servo.
- **Hecho:** el ángulo del reflector con un error medido.

## Orden sugerido y qué no espera a las antenas

T0 → S1 → T1 → B1 → B2 → B3 → S2 → S3 → (llegan las antenas) → B4 → B5 → B6 → B7 → B8 → B9.

No dependen de las antenas nuevas: T0, S1, S2, S3, T1, B1, B2 y B3.

## Compras que cambian con este enfoque

- **Siguen haciendo falta:** NanoVNA (unos 50–70 USD), adaptadores N/SMA y cables cortos, atenuadores de 10 y 20 dB, un divisor de potencia de 2 vías (unos 10 USD) y el cable para CLKOUT → CLKIN.
- **Nuevo:** 2 filtros pasabanda de la banda LTE elegida (unos 20–40 USD cada uno, se compran después de B1) y lámina de aluminio para los reflectores (unos 10 USD).
- **Ya no hacen falta para ti:** el emisor sustituto de 5,8 GHz y el filtro de 2,4 GHz.

---

## Apéndice: escucha de la emisión del dron (obsoleto para este proyecto)

Esta ruta la desarrolla otra persona. Se dejan sus tareas como referencia, por si conviene compararse o combinar resultados:

- **A1.** Simular el detector de energía y el cicloestacionario (WiFi frente a OFDM tipo DJI) con curvas ROC.
- **A2.** Mapa de ocupación de 2,4 y 5,8 GHz en el sitio con `hackrf_sweep`.
- **A3.** Probar el detector con datasets públicos de RF de drones (DroneRF, CardRF, DroneDetect).
- **A4.** Detector en tiempo real con registro de alarmas.

Combinarlas puede tener sentido más adelante: una alarma por emisión de radio puede indicarle al radar dónde mirar, y el radar cubre los drones que no transmiten.
