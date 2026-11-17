# Alerta de dron por radar pasivo LTE: version en Python

Misma cadena y misma ventana que la version de MATLAB (`../gui-alerta-dron`), sin licencia.

```bash
conda activate radar-pae
cd gui-alerta-dron-python
python radar_pasivo.py              # prueba del procesamiento, en texto
python alerta_dron.py               # abre la aplicacion
python alerta_dron.py --autoprueba  # prueba automatica: calibra, activa el dron simulado, espera la alerta
```

Librerias: numpy, PySide6 y pyqtgraph. Para el USRP-2901, ademas `uhd` (todas estan en el
entorno conda `radar-pae`).

| Archivo | Funcion |
|---|---|
| `radar_pasivo.py` | Procesamiento: simulador, cancelacion de la senal directa, mapa distancia-Doppler, CFAR, calibracion |
| `alerta_dron.py` | Ventana: controles, mapa, historia del pico, alerta, registro. Fuentes: simulacion, USRP-2901, archivo .npz |

Uso: fuente **Simulacion**, **Iniciar**, **Calibrar** con "dron presente" desmarcado, y luego
marcar "dron presente". La alerta salta si el pico supera el umbral en 3 de los ultimos 5 cuadros.

Diferencias con MATLAB: las grabaciones se guardan y leen en `.npz` (variables `ref`, `vig`,
`fs`, `fc`) en vez de `.mat`; el procesamiento corre en un hilo aparte.

## Limites

Los mismos que la version de MATLAB (ver `../gui-alerta-dron/LEEME.md`): validada solo en
simulacion; la alerta indica "algo se mueve y refleja la senal de la torre", no "es un dron";
la calibracion vale solo para el sitio y la configuracion en que se hizo. La captura con el
USRP (`FuenteUSRP`, libreria UHD) esta escrita sin equipo y SIN PROBAR.
