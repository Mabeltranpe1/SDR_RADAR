# Bitácora de pruebas de campo: radar pasivo LTE con USRP-2901

Notas para el reporte. Datos en `gui-alerta-dron-python/capturas/` (`.npz` con `ref`, `vig`, `fs`, `fc`; `.png` con figuras).

## Equipo y configuración

- Receptor: NI USRP-2901 (= Ettus B210), UHD 4.11, solo USB 2 y alimentado solo por USB.
- Muestreo 3,84 MHz por canal (2 canales coherentes, mismo oscilador). Resolución en distancia biestática c/fs ≈ 78 m.
- Ganancia 40 dB (señal de −18 a −22 dBFS sin saturar; piso de ruido ≈ −60 dBFS).
- Iluminador: celda LTE banda 7, 2652,5 MHz, 15 MHz de ancho (se capturan los 3,84 MHz centrales). Celda 101, PCI 455; el sector apunta a 83°.
- Geometría: torre en 6.2602394, −75.5792427; sitio de prueba en 6.260719, −75.577493 → **200 m, azimut 255°** desde el sitio. Desde la torre el sitio está a 75°, dentro del haz del sector.
- Antenas: 2 direccionales LPDA (800-2700 MHz). Apuntan hacia su punta delgada.
- Mapeo verificado: **RF0/RX2 = canal 0 = referencia; RF1/RX2 = canal 1 = vigilancia.**
- Herramientas: `campo.py` (medición de puertos, capturas, pitidos de protocolo), `espectrograma.py` (Doppler-tiempo), `barrido_azimut.py`, `radar_pasivo.py` (ECA + mapa distancia-Doppler + CFAR).

## 27 de noviembre: verificación de canales

- Con una antena a la vez: RF0/RX2 → canal 0 (−21 dBFS); RF1/RX2 → canal 1 (−22 dBFS). Los puertos TX/RX quedan ~20 dB por debajo. El código ya estaba bien; la captura previa que salía en `vig` tenía la antena en RF1.
- Primera prueba con las dos antenas en la mano: vig 3 dB más fuerte que ref. Causa: se apuntó con el azimut del sector (83°, Este) en vez del azimut hacia la torre (255°). Cancelación ECA inestable por el movimiento de las manos.
- La celda vecina en 2669,6 MHz (PCI 453) llega 1-3 dB más débil → se mantiene 2652,5 MHz.

## 28 de noviembre: soportes, caras, aislamiento y persona

- **Prueba de caras / antenas** (las dos juntas mirando a la torre): antenas iguales ±0,6 dB; canales del USRP ±0,5 dB (cruzando cables); girar una antena 180° → −6 dB. Relación frente/espalda baja por el multitrayecto del entorno.
- La potencia LTE fluctúa ±3 dB en décimas de segundo por el tráfico de la celda (igual en ambos canales).
- Correlación ref-vig con antenas juntas: 0,75 (no 1): parte de la señal no es común (multitrayecto y celdas co-canal).
- **Aislamiento** con ref y vig en árboles distintos y la vig detrás del tronco: **8,7 dB**. La cancelación ECA solo logra ~1 dB porque la vig está dominada por señal que no está en la ref.
- **Línea base** (150 cuadros de 0,2 s): pico medio 12,3 dB, máximo 16,5 dB → umbral (Pfa 1e-3) 17,2 dB. Picos espurios en Doppler múltiplos de 100 Hz (estructura LTE de 10 ms).
- Persona trotando a 20-50 m: no detectada. A 5-10 m: solo indicios.
- **Contraste de 50 s** (quieto/corre 30 s/quieto): en el espectrograma aparecen trazos alternos **+60/−55 Hz** solo mientras corre → v = f_D·λ/2 ≈ 3,4 m/s; periodo ida y vuelta 6-7 s. El CFAR cuadro a cuadro no lo detecta (1/145).
- Banda de clutter permanente de ±40 Hz: antenas en árboles + viento.
- Observación de m: entre la zona de carrera y la torre había árboles.

## 2 de diciembre: campus, montaje rígido

### Punto alterno (cerca del anterior, carpa)
- Con la vig apuntando de frente a un edificio: vig 5-9 dB **más** fuerte que ref (reflexión especular). Reorientada: **aislamiento 9-11 dB**, pero correlación ref-vig ≈ 0.
- Clutter de ±40 Hz desaparece (montaje rígido, lejos de árboles).
- Líneas LTE en ±100/±200 Hz → ~50 % de falsas alarmas. **Se añadió un filtro peine** en `radar_pasivo.py` (`fd_peine=100 Hz`, `fd_peine_ancho=8 Hz`) → **0 % de falsas alarmas**, pico máximo sin blanco 14,5 dB.
- Dos carreras (5-15 m y radial 10-30 m): **sin detección**.
- Diagnóstico: vig junto a la ref mirando a la torre → vig −22 dBFS, correlación 0,43-0,60 → el hardware de la vig está bien.
- Fotos: la vig miraba fachadas grandes (edificio de ladrillo, edificio gris, baranda metálica del kiosko) a 30-60 m; la ref parecía desviada ~30° de la torre.

### Montaje del 28 (mismo sitio)
- Primer intento: ref −30 dBFS (mal apuntada o conectada); corregido → **ref −19, vig −27 dBFS, aislamiento 8-10 dB, correlación 0,2**.
- **Carrera de 20 s: detección clara.** Trazos continuos y curvos **+70 → 0 → −65 Hz**, dos idas y vueltas, nada en los tramos quietos. v ≈ 70·0,113/2 ≈ 4 m/s. Con el filtro peine: 0 falsas alarmas quieto, 3/95 alarmas corriendo. Archivo `d2_montaje28_correr_20261202_144431`.

### Lecciones
1. Apuntar la ref hacia la **torre** (255°), no según el azimut del sector de CellMapper.
2. La vig no debe mirar fachadas ni estructuras metálicas cercanas: reflejan la señal de todas las celdas y la "ciegan".
3. Pesa más hacia dónde mira la vig que tener ramas entre el blanco y la torre: el follaje atenúa ~3-10 dB y la integración de 0,2 s gana ~59 dB.
4. Montaje rígido: los árboles y el viento generan clutter de ±40 Hz.
5. Filtrar las líneas Doppler múltiplos de 100 Hz propias de LTE.
6. El detector cuadro a cuadro (CFAR) pierde ecos débiles que sí se ven en el espectrograma: hace falta integrar o seguir varios cuadros.
7. Logística: los avisos sonoros desde el PC sirven para sincronizar al blanco con la grabación; las capturas > ~30 s requieren procesar por bloques (16 GB de RAM).

### Dron (montaje del 28, 2 de diciembre)
- Dos intentos con protocolo suelo/vuelo/suelo: el dron no despegó (viento) → grabaciones renombradas `INVALIDA_nodespego_*`. Sirven como línea base con el dron en el suelo: energía en 30-120 Hz ≈ 13,1 dB, sin alarmas.
- Protocolo nuevo: dron ya en el aire; al "listo" se graban 30 s de vuelo ida y vuelta frente a la vig (`d2_dron3_volando_30s_20261202_151018`).
- Resultado: **sin detección**. Energía en 30-120 Hz 12,9 dB (igual que en el suelo); 1/145 cuadros sobre el umbral.
- Interpretación: la sección radar de un dron pequeño (~0,01-0,05 m²) es 13-20 dB menor que la de una persona (~1 m²); el trazo de la persona salió ~10-15 dB sobre el fondo → el dron queda bajo el fondo. **Límite de sensibilidad del montaje actual.**
- Próximos pasos: reflector de esquina en el dron (prueba de cadena), volar a 5-15 m de la vig, integración de 1 s (+7 dB) y seguimiento multi-cuadro.
- Nota de m: el dron (económico, batería casi agotada, con viento) hizo idas y vueltas cortas desde el primer pitido. Si la velocidad radial fue < ~2 m/s, el Doppler (< 35 Hz) cae dentro de la franja central de clutter → otra posible causa de la no detección. Próxima vez: batería cargada, pasadas largas y rectas a máxima velocidad (8-10 m/s → 140-180 Hz).

## 3 de diciembre
- USRP se desconectaba del USB (resets en el puerto 5-2); se resolvió reconectando (PC con cargador / otro puerto).
- Primer montaje: ref −20,5, vig −27 dBFS (aislamiento 6-7 dB). Carrera (`d3_correr_*`): sin trazo claro.
- Montaje reajustado ("posición con los mejores resultados"): **ref −12,5 a −13,5 dBFS, vig −26 a −28 → aislamiento 14 dB** (el mejor), correlación 0,08-0,10.
- Carrera (`d3b_correr_q10_c20_q10_20261203_153631`): trazos tenues −60 Hz (12-14 s) y +65→0 Hz (23-26 s), misma forma que el 2-dic pero ~5-10 dB más débil; 0 alarmas. Franja central más ancha (±25 Hz), probablemente viento.
- Antenas intercambiadas (la de vig pasa a ref): ref −15 a −19 dBFS (vs −12,5 a −13,5 con la otra), vig −28 (igual). Diferencia 2-3 dB, dentro de la fluctuación del tráfico + reapuntado → antenas sin falla. Mucho viento: no se voló el dron.
- Dron con protocolo de 4 eventos (suelo 0-10 s, barrido "despega" a 10 s, rápido 18-38 s, aterriza 38 s): 1er intento inválido (dron mal conectado, `INVALIDA_dron_desconectado_*`). 2º (`d3_dron2_*_20261203_155401`): voló pero el viento impidió pasadas rápidas. **Sin detección**: energía 30-120 Hz 13,6 dB en el aire vs 13,3 en el suelo; 2/135 alarmas. Trazo −40 Hz a 41-43 s (probablemente m caminando tras aterrizar). Recomendación: repetir sin viento y con reflector.
- **Cambio de enfoque (m, 3-dic):** detectar el dron aunque esté quieto, por el micro-Doppler de las hélices (puntas ~100 m/s → hasta ±1,8 kHz; destellos de palas ~500 Hz). Nuevo script `microdoppler.py` (lote 0,1 ms → ±5 kHz). Reanálisis de `d3_dron2_*`: sin diferencia aire/suelo (<1 dB en 100-5000 Hz). La señal LTE genera líneas cada 1 kHz (subtramas de 1 ms) y una meseta de ±1 kHz que tapan el eco de hélices (RCS ~1e-3 m²). Pendiente: limpieza de la referencia LTE (quitar CRS/PSS/SSS) y prueba de dron en hover a 3-5 m de la vig (eco ~+35 dB vs 30 m).
- Micro-Doppler sobre el vuelo del 2-dic (`d2_dron3_volando_30s`) vs dron en el suelo (`INVALIDA_nodespego_d2_dron2`): sin huella visible; energía aire−suelo: 100-500 Hz +0,3; 500-1500 0,0; 1500-3000 +0,3; **3000-5000 Hz +0,9 dB**. El 3-dic también +0,75 dB en 3-5 kHz. Indicio pequeño y repetido en la banda donde caerían las puntas de hélice; no concluyente. Verificar tras limpiar la referencia LTE.

## Plan 4 de diciembre: motor brushless fijo (micro-Doppler de hélices)
- Motor en palo a 3 m (y luego 6 m) frente a la punta de la vig, misma altura, eje vertical. Varias hélices.
- Protocolo por hélice: 10 s apagado → 20 s girando a acelerador fijo → 10 s apagado.
- Esperado: Doppler máximo f = 2·v_punta/λ (5" a 10 000 rpm ≈ ±1,2 kHz); líneas de destello a N_palas·rpm/60.
- Datos a pedir: kV, voltaje, tamaños/palas, material, control de acelerador.

## Mejora de software (noche del 3-dic): micro-Doppler v2
- Diagnóstico: la meseta de ±1 kHz desaparece (13 → 3 dB) si la vig se desalinea en el tiempo → es el eco quieto (directa + edificios) "embarrado" en Doppler por la variación de potencia de LTE en cada subtrama de 1 ms (función de ambigüedad de LTE: ref×ref da meseta 14 dB y líneas cada 1 kHz de 19 dB).
- `microdoppler2.py`: filtro recíproco por lote de 0,1 ms (meseta −5 dB), piso de ruido con la vig desplazada (sin ecos), líneas LTE cada 1 kHz excluidas, normalización cuadro a cuadro (quita la deriva por tráfico). Caché `*_md2_cache.npz`.
- Dron 3-dic (aire vs suelo), dB sobre piso: 1-2 kHz 3,0 vs 3,1; 2-3 kHz 1,0 vs 1,4; 3-5 kHz 2,5 vs 1,8 (+0,7).
- Control sin dron (`d3b_correr`): 3-5 kHz varía 1,3 → 2,3 → 2,7 entre tramos (±1,4 dB). → El +0,7 dB del dron está dentro de la variación natural: **hélices no detectadas a 20-40 m**.
- Conclusión: el procesamiento ya está limpio; falta señal. La prueba con motor brushless fijo a 3 m (eco ~+35 dB) es la adecuada.
