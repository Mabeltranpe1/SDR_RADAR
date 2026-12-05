# CLAUDE.md — Radar pasivo LTE para detectar drones

Contexto para Claude Code (y para quien llegue nuevo al repo). Idioma de trabajo: **español**.
El autor es ingeniero físico, no de telecomunicaciones: explica RF, antenas y procesado
**desde la física** (ondas, Doppler, correlación), sin dar por sabida la jerga de telecom.
Respuestas breves y concretas; si algo no se ha comprobado con datos, dilo.

## Objetivo
Detectar drones con un **radar pasivo biestático**: no emite nada, usa como "linterna" la señal
LTE de una torre celular cercana. Etapas: (1) detectar, (2) estimar posición/ángulo, al menor costo.
Plazo de entrega: antes del 17 de diciembre de 2026. La escucha de la radio del propio dron
NO es parte de este proyecto (la hace otra persona).

## Hardware
- **SDR:** NI USRP-2901 (= Ettus B210), 2 canales coherentes. El PC de campo solo logra USB 2:
  usar **fs = 3,84 MHz** con 2 canales. Alimentado por USB (la fuente externa de 6 V falla con carga).
  Desconexiones por USB con viento: usar puerto directo y PC con cargador.
- **Puertos:** ref = **RF0/RX2** (canal 0, apunta a la torre); vig = **RF1/RX2** (canal 1, vigila la zona).
- **Antenas:** 2 LPDA tipo "paleta" 800-2700 MHz (12 dB anunciados), conector F hembra,
  cables RG6 de 4 m iguales + adaptador F→SMA. Relación frente/espalda real solo ~6 dB.
  Cara buena marcada con cinta; las dos antenas y los dos canales son iguales (±0,6 dB).
- **Dron de pruebas:** pequeño, hélices de 132 mm (RCS ~0,01-0,05 m², batería corta).

## Iluminador
- eNB 525041 (macro) junto al campus, LTE banda 7, celda PCI 455, EARFCN 3075:
  **DL 2652,5 MHz**, 15 MHz de ancho. Desde el sitio de pruebas la torre está al **oeste (~255°)**, ~200 m.
- Alternativa (edificio con antenas, sin probar en radar): 1980 MHz (respaldo 1957,5), ~10 dB más fuerte.

## Física útil
- λ = c/fc = 11,3 cm a 2652,5 MHz. Blanco cerca del receptor con la torre lejos: **fd ≈ 2·v/λ**
  (persona trotando 3,5 m/s → ~±60 Hz; dron a 8 m/s → ~±140 Hz). fd > 0 = se acerca.
- Celda de distancia biestática = c/fs = 78 m a 3,84 MHz (los blancos a 5-30 m caen en la celda 0).
- Resolución Doppler = 1/Tint = 5 Hz con cuadros de 0,2 s.

## Lo aprendido en campo (pruebas/bitacora-campo.md tiene el detalle)
- El límite real es la **señal directa** en la vigilancia: importa el aislamiento ref-vig
  (8,7 dB entre árboles; 14 dB el mejor montaje) y **hacia dónde mira la vig** (frente a fachadas
  se "ciega"; correlación ref-vig ~0).
- **Clutter** de ramas/viento: franja central de ±25-40 Hz.
- LTE repite su estructura cada 10 ms → **líneas falsas cada 100 Hz**. Filtro peine (±8 Hz en
  múltiplos de 100 Hz): falsas alarmas de ~50 % a 0 %.
- El CFAR cuadro a cuadro pierde trazos que a ojo sí se ven en el espectrograma → **integrar
  varios cuadros** (~1 s) sobre la celda 0 (`DetectorIntegrado`, K=5). Con eso la carrera del 2-dic
  pasó de 3/95 a 47/95 cuadros detectados, con 0 falsas alarmas en el tramo quieto. `dist_min`
  debe ser 0 para no excluir la celda 0.
- Persona corriendo: **detectada** (trazos ±65-70 Hz). Dron pequeño: **no detectado** todavía
  (RCS baja, vuelos lentos por viento → Doppler dentro del clutter). Micro-Doppler de hélices
  a 20-40 m: no concluyente (+0,7 dB, dentro de la variación natural).
- Pendiente: dron con batería cargada y pasadas rectas rápidas (8-10 m/s), reflector de aluminio,
  día sin viento; motor brushless fijo a 3-6 m para medir la firma de las hélices.

## Software (Python, entorno conda `radar-pae`)
- `gui-alerta-dron-python/alerta_dron.py` — **app de vigilancia** (PySide6 + pyqtgraph):
  espectrograma Doppler-tiempo en vivo, mapa distancia-Doppler, alerta, grabación, reproducción
  de grabaciones y panel con Claude. Fuentes: simulación, USRP, grabación .npz.
- `radar_pasivo.py` — núcleo: ECA (cancelación de la directa), mapa distancia-Doppler, CFAR,
  filtro peine LTE, detector integrado de varios cuadros, simulador de escena de campo.
- `fuentes.py` — simulación / USRP (UHD) / lector de .npz con memmap (las grabaciones pesan 1-3 GB).
- `asistente_claude.py` — panel de chat que llama a `claude -p` en la raíz del repo.
- `campo.py` — grabación de campo con pitidos (`python campo.py captura NOMBRE -t 40 --protocolo 10,30`).
- `espectrograma.py`, `microdoppler2.py` — análisis offline de grabaciones.
- Grabaciones en `gui-alerta-dron-python/capturas/*.npz` (fuera de git): `ref`, `vig` complex64,
  `fs`, `fc`, `ganancia`, `protocolo` ('10,30' = quieto/corre/quieto, o '0:corto,10:despega,…').
  Con 16 GB de RAM, procesar por bloques de 0,2 s (no cargar 3 GB de golpe).
- MATLAB (`gui-alerta-dron/`, `simulacion-*/`): versión pedida por el profesor; licencia vence ~1-dic-2026,
  por eso la versión Python es el respaldo principal.

## Cómo ayudar desde la app
El panel de Claude manda el **estado en vivo del radar** (cancelación, niveles de los detectores,
alertas, fuente). Úsalo para explicar lo que se ve y proponer qué revisar en campo. No inventes
detecciones: si el nivel no supera el umbral, no hay detección.
