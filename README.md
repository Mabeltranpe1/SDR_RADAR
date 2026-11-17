# Radar pasivo LTE para detección de drones

Proyecto de radar pasivo biestático que usa como iluminador la bajada de una estación base LTE
(banda 7, 2652,5 MHz, 15 MHz) y un receptor NI USRP-2901 de dos canales: uno de **referencia**
apuntando a la torre y uno de **vigilancia** apuntando al cielo. El eco de un dron aparece en el
mapa distancia-Doppler después de cancelar la señal directa y los ecos estáticos.

Entrega: 17 de diciembre de 2026.

## Contenido

| Carpeta | Qué hay |
|---|---|
| [`gui-alerta-dron/`](gui-alerta-dron/) | Aplicación de alerta en MATLAB: simulación o USRP-2901, cancelación ECA, mapa distancia-Doppler, CFAR, calibración del umbral |
| [`gui-alerta-dron-python/`](gui-alerta-dron-python/) | La misma cadena y ventana en Python (numpy, PySide6, pyqtgraph, uhd), sin licencia de MATLAB |
| [`simulacion-antenas/`](simulacion-antenas/) | Patrones de antena, presupuesto de enlace biestático y requisitos mínimos de las antenas |
| [`simulacion-dron/`](simulacion-dron/) | Doppler y micro-Doppler de un cuadricóptero (rotores, geometría, espectrograma) con figuras de referencia |
| [`estudio-telecom/`](estudio-telecom/) | Material de estudio de telecomunicaciones (señales IQ) |
| [`pruebas/`](pruebas/) | Pruebas rápidas del SDR (espectro de una emisora FM) |
| [`docs/`](docs/) | Plan de acción, plan por etapas, resumen para reuniones y guía de SDR |

## Inicio rápido

**MATLAB** (R2020b o posterior; el modo USRP necesita el *Communications Toolbox Support Package for USRP Radio*):

```matlab
cd gui-alerta-dron
prueba_sin_gui   % cadena completa con datos simulados
AlertaDron       % abre la aplicación
```

**Python**:

```bash
conda env create -f environment-radar-pae.yml
conda activate radar-pae
cd gui-alerta-dron-python
python alerta_dron.py
```

**Simulación de micro-Doppler**: abrir `simulacion-dron/sim_microdoppler_dron.m` y ejecutarlo (F5). No usa toolboxes.

## Hardware

- NI USRP-2901 (equivalente a un USRP B210), 2 canales coherentes, 12 bits.
- Antena de referencia: Yagi o log-periódica que cubra 2500–2690 MHz.
- Antena de vigilancia: panel de 10–12 dBi, haz de 40° o más, relación frente-espalda de 15 dB o más (ver `simulacion-antenas/requisitos-antenas.md`).

## Datos

Las capturas IQ (`.npz`, `.mat`, `.bin`, etc.) y los artículos en PDF no se suben al repositorio
(ver `.gitignore`). Se guardan localmente en `capturas/` y `referencias/`.
