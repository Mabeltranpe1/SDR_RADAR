# Alerta de dron por radar pasivo LTE (MATLAB + NI USRP-2901)

Abrir MATLAB en esta carpeta y ejecutar:

```matlab
prueba_sin_gui   % comprueba la cadena completa con datos simulados (texto)
AlertaDron       % abre la aplicacion
```

Requiere MATLAB R2020b o posterior. La simulacion no necesita ningun toolbox. El modo
USRP necesita el "Communications Toolbox Support Package for USRP Radio".

## Uso de la aplicacion

1. Fuente **Simulacion** y pulsar **Iniciar**. Aparece el mapa distancia-Doppler.
2. Con "dron presente" desmarcado, pulsar **Calibrar**. Mide la linea base (45 cuadros por
   defecto) y fija el umbral para la tasa de falsas detecciones pedida.
3. Marcar "dron presente". El eco aparece en el mapa y, si supera el umbral en 3 de los
   ultimos 5 cuadros, la lampara pasa a rojo y se anota el evento.
4. Bajar "eco / ruido (dB)" para ver donde deja de detectarse (hacia -45 a -50 dB con los
   valores por defecto).

## Que hace cada archivo

| Archivo | Funcion |
|---|---|
| `AlertaDron.m` | La ventana: controles, mapa, historia del pico, alerta, registro |
| `rp_parametros.m` | Todos los parametros, comentados |
| `rp_sintetico.m` | Simulador de los dos canales (torre, edificios, dron, ruido, 12 bits) |
| `rp_eca.m` | Cancelacion de la senal directa y de los ecos quietos (minimos cuadrados) |
| `rp_mapa_rd.m` | Mapa distancia-Doppler por correlacion cruzada |
| `rp_cfar.m` | Cociente de cada celda con el ruido de sus vecinas (CA-CFAR) |
| `rp_procesar.m` | Encadena lo anterior para un cuadro |
| `rp_calibrar.m` | Umbral a partir de la linea base (ajuste de valores extremos, Gumbel) |
| `rp_usrp.m` | Captura de 2 canales con el USRP-2901 (SIN PROBAR, no hay equipo aun) |
| `prueba_sin_gui.m` | Prueba de la cadena en texto |

## Como decide la alerta

Cada cuadro (0,2 s de senal) da un numero: el mayor cociente entre una celda del mapa y el
ruido de sus vecinas, fuera de la franja de Doppler cercano a cero (donde esta todo lo
quieto). Sin dron ese numero fluctua alrededor de ~9,5 dB porque es el maximo de miles de
celdas de ruido. La calibracion mide esa fluctuacion y coloca el umbral donde la
probabilidad de superarlo por azar es la pedida. La alerta exige ademas 3 detecciones en
5 cuadros.

## Limites (leer antes de confiar en la alerta)

- Hasta ahora todo esta validado **solo en simulacion**. El simulador es optimista: ruido
  ideal, referencia limpia, entorno quieto y canales perfectamente coherentes.
- La alerta dice "algo se mueve y refleja la senal de la torre", no "es un dron". Un auto,
  un ave o una persona tambien pueden superar el umbral. El indicador de micro-Doppler
  (helices) solo sube con ecos muy fuertes; en la simulacion casi no se distingue.
- La calibracion solo vale para el sitio, la orientacion de antenas, la ganancia y la hora
  en que se hizo. Si cambia algo, hay que recalibrar.
- Cerca de Doppler cero (|fd| < 15 Hz) el sistema es ciego: un dron en vuelo estacionario
  o moviendose a lo largo de una elipse de distancia constante no se ve.
- `rp_usrp.m` esta escrito segun la documentacion pero sin equipo para probarlo. Con el
  USRP real lo primero es comprobar la captura y medir cuanta cancelacion se logra.
