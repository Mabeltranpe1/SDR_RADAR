# Radar pasivo LTE: app de vigilancia de drones (Python)

![App en simulación](captura_gui.png)

App de monitoreo en tiempo real: espectrograma Doppler-tiempo en vivo, mapa distancia-Doppler,
alerta sonora y visual, grabación, reproducción de grabaciones de campo y un panel con Claude
que conoce el proyecto.

```bash
conda activate radar-pae
cd gui-alerta-dron-python
python alerta_dron.py                                            # abre la app
python alerta_dron.py capturas/d2_montaje28_correr_20261202_144431.npz   # abre reproduciendo esa grabación
python alerta_dron.py --autoprueba                               # prueba automática en simulación (~1 min) y sale
python radar_pasivo.py                                           # prueba del procesamiento, en texto
```

## Uso

1. **Fuente de datos**
   - **Simulación (escena de campo):** señal LTE con líneas cada 100 Hz, viento en las ramas y
     casillas para agregar una persona trotando a 5-10 m y un dron a 15-75 m.
   - **USRP-2901 (en vivo):** mismos ajustes que `campo.py`: fs = 3,84 MHz, ref = RF0/RX2,
     vig = RF1/RX2, ganancia 40 dB.
   - **Grabación .npz:** cualquier captura de `campo.py`. Se lee con memmap, sin cargar los 1-3 GB
     en RAM. Hay barra de reproducción (pausa, salto) y la opción "lo más rápido posible". Las
     marcas del protocolo (inicio y fin de la carrera o del vuelo) se dibujan en el espectrograma.
2. **Iniciar**, y con la zona **sin nada moviéndose** pulsar **Calibrar**. Mide 40 cuadros (8 s)
   y fija los umbrales con un ajuste de valores extremos (Gumbel).
3. **Alerta:** salta si alguno de los dos detectores supera su umbral en **3 de los últimos 5 cuadros**.
   - **Integrado (verde):** perfil Doppler de la **celda de distancia 0** (< 78 m), promediado
     ~1 s (5 cuadros) con tolerancia de ±1 celda Doppler. Es lo que mejor funcionó con las
     grabaciones de campo.
   - **CFAR (azul):** mapa distancia-Doppler cuadro a cuadro. Sirve para ecos más lejanos.
   - Muestra la velocidad aproximada (v = fd·λ/2) y el sentido (se acerca o se aleja). La etiqueta
     "posible dron" solo indica que el blanco va más rápido que una persona: **no es un clasificador**.
4. **Registro:** **Grabar señal** guarda ref/vig en `capturas/` con el formato de `campo.py`
   (máximo 60 s). **Captura de pantalla** guarda la ventana en `capturas/`. **Guardar eventos**
   exporta la tabla de eventos a .csv.

Ajustes del detector: banda de clutter ignorada (±15 Hz), tiempo de integración (1 s) y filtro de
las líneas LTE en múltiplos de 100 Hz. Este filtro bajó las falsas alarmas de ~50 % a 0 % en campo.

## Asistente Claude (panel derecho)

Chat con Claude Code dentro de la app:
- Usa la sesión con la que ya iniciaste Claude Code en este PC, así que no hace falta clave de API.
- Trabaja en la raíz del repo y lee `CLAUDE.md`, que resume el proyecto: hardware, iluminador,
  lecciones de campo y software.
- Cada pregunta lleva el **estado en vivo del radar**: fuente, cancelación, niveles de los
  detectores, umbrales y últimos eventos.

Detalles:
- Los botones rápidos son "Explica la pantalla", "¿Por qué no detecta?" y "Resumen para el reporte".
- Por defecto Claude **solo puede leer** archivos. La casilla "Permitir que ejecute Python y edite
  archivos" le da más permisos.
- **Terminal** abre Claude Code completo en `alacritty`, en la carpeta del proyecto, y continúa la
  conversación.
- La conversación se mantiene entre mensajes (`--resume`). **Nueva** empieza otra.

## Archivos

| Archivo | Función |
|---|---|
| `alerta_dron.py` | La app (PySide6 + pyqtgraph): interfaz, detectores, alerta, registro |
| `radar_pasivo.py` | Núcleo: ECA rápida (0,15 s por cuadro de 0,2 s, tiempo real), mapa distancia-Doppler, CFAR, filtro peine LTE, `DetectorIntegrado`, `EscenaCampo`, `abrir_npz` |
| `fuentes.py` | Fuentes: simulación, USRP-2901 (UHD), reproducción de .npz y grabador |
| `asistente_claude.py` | Panel de chat con Claude Code (`claude -p --output-format stream-json`) |
| `campo.py` | Capturas de campo con pitidos de protocolo (`python campo.py captura NOMBRE -t 40 --protocolo 10,30`) |
| `pitidos_web.py` | Pitidos del protocolo en el celular (http://IP_DEL_PC:8000) |
| `espectrograma.py`, `microdoppler.py`, `microdoppler2.py`, `barrido_azimut.py` | Análisis offline y pruebas de antena |

## Validación del detector integrado con grabaciones de campo (K = 5, celda 0)

El umbral se calibra con el tramo quieto inicial (de 2 s hasta el comienzo del protocolo) con
Pfa = 1e-3. "Detectados" se cuenta en el tramo activo; "falsas" en el tramo quieto final.

| Grabación | Qué pasa | CFAR solo | Integrado: detectados | Integrado: falsas |
|---|---|---|---|---|
| `d2_montaje28_correr` | persona corre 10-30 s, mejor montaje | 3/95 | **47/95** | 0/42 |
| `d3b_correr` | persona corre, trazo tenue (viento) | 5/95 | 12/95 | 3/42 |
| `d2_correr_q10_c20_q10` | persona corre, vig mirando fachadas | 3/95 | 8/95 | 0/42 |
| `p5d_contraste` | persona trota tras árboles | 2/45 | 0/45 | 0/42 |
| `d3_dron2` | dron con viento, sin pasadas rápidas | 3/135 | 1/135 | 0/52 |
| `INVALIDA_nodespego_d2_dron` | dron en el suelo todo el tiempo (todo cuenta como falsa) | 4/120 | 4/120 | 0/42 |

En la app, reproduciendo `d2_montaje28_correr` con calibración entre 1,5 y 9,6 s, hubo alertas a
los 10,6 s, 17,2 s (+70 Hz, 4,0 m/s) y 21,0 s, dentro del tramo de carrera.

![Reproducción de la carrera del 2-dic](demo_carrera.png)

## Límites

- La alerta significa "algo se mueve y refleja la señal de la torre", no "es un dron".
- La calibración vale solo para el sitio y el montaje en que se hizo.
- El dron pequeño (RCS ~0,01-0,05 m²) todavía no se ha detectado en campo. Ver
  `../pruebas/bitacora-campo.md`.
- Las detecciones del integrado pegadas al borde de la franja de clutter (±15-20 Hz) pueden ser
  viento o un blanco lento. Para ser conservador, sube "Ignorar clutter" a 25-40 Hz en días de viento.
