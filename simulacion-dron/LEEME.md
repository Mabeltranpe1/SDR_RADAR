# Simulación de Doppler y micro-Doppler de un dron (radar pasivo LTE)

Archivos:
- `sim_microdoppler_dron.m` es el script principal, un tutorial comentado paso a paso. Solo se edita la sección 1.
- `md_espectrograma.m` es un espectrograma hecho a mano, para no depender del Signal Processing Toolbox.
- `md_rotores.m` calcula el eco de las palas con la posición real de cada motor y su sentido de giro.
- `comparar_geometria.m` responde si importa dónde están los motores. Genera `fig5_geometria.png`.
- `figuras_octave/` trae las figuras de referencia generadas en Octave 8.4:
  - `resumen_dron_132mm_a_100m.png`: parámetros actuales, con el dron de pruebas a 100 m y el nivel calculado con la ecuación de radar.
  - `resumen_v1_didactico_eco-10dB.png`: primera versión, con hélice de 24 cm, 6000 rpm y un eco exagerado para ver todo.

Cómo correrlo: pon los cuatro `.m` en la misma carpeta, abre `sim_microdoppler_dron.m` en MATLAB y pulsa Run (F5). Tarda entre 10 y 30 s y no usa toolboxes. En la ventana de comandos imprime las predicciones, los niveles y si las palas se distinguen del ruido.

## Parámetros por defecto: el dron de pruebas de m

- Hélice de 132 mm de punta a punta, así que cada pala mide 66 mm (unas 0,6 λ). Son 4 rotores de 2 palas.
- 11 000 rpm en vuelo estacionario. Es un valor **supuesto**, típico de hélices de ~5" en drones de 250 a 300 g; el rango probable va de 9000 a 14 000 rpm.
- Sección radar (RCS) del cuerpo: 0,01 m². Palas: −20 dB respecto al cuerpo, valor muy incierto.
- `nivel_fisico = true`: el nivel del eco sale de la ecuación de radar biestática, con las mismas suposiciones que `sim_presupuesto_enlace.m`: PIRE 59 dBm, −10 dB de elevación, −5 dB de carga, antena de 10 dBi, NF 8 dB, cable 2 dB y 10 dB de margen. Si pones `false`, se usa el `eco_dB` que escribas a mano.

- Geometría: motores en un rectángulo de 20 × 16 cm (de la nariz a la cola × de lado a lado), cuadricóptero en X con los motores en diagonal girando en el mismo sentido. `geometria_real = false` pone los 4 rotores en el centro. `rumbo_dron` y `giro_yaw` orientan y hacen girar el dron.

## La física en una línea

El eco es la señal de la torre, retardada por el camino extra y multiplicada por

    g(t) = [ cuerpo + palas(t) ] · exp(j·2π·fd·t)

- **Cuerpo**: avanza a velocidad casi constante y produce un tono puro `fd = −(b·v)/λ`, donde `b` es el vector biestático (suma de los unitarios torre→dron y receptor→dron).
- **Palas (modelo de Chen)**: cada pala es una varilla que gira, y su eco vale `L·sinc(X)·exp(−jX)` con `X = (k·L/2)·cos(ángulo)`. Cuando la pala queda perpendicular a `b` hay un **destello**.

## Hélice de 24 cm a 6000 rpm frente a hélice de 13,2 cm a 11 000 rpm

| Magnitud | Antes | Dron de pruebas | Por qué |
|---|---|---|---|
| Velocidad de punta | 75 m/s | 76 m/s | 2π·f·R: el radio se reduce a la mitad pero las vueltas casi se duplican |
| Ancho micro-Doppler | ±1290 Hz | ±1270 Hz | depende solo de la velocidad de punta |
| Destellos | cada 5 ms | cada 2,7 ms (367/s) | 2 palas × 183 vueltas/s |
| Separación de líneas | 200 Hz | 367 Hz | hay menos líneas, ~7 dentro de la banda |
| Fase a lo largo de la pala, k·L/2 | 6,4 rad | 3,5 rad | la pala mide apenas 0,6 λ: destellos más anchos y menos marcados |
| Eco de las palas | −15 dB | −20 dB | menos plástico reflector |

## Detectabilidad (simulado, con eco calculado y 0,5 s de integración)

| Distancia al receptor | Eco del cuerpo por muestra | Cuerpo en el mapa | Palas, caso base | Palas con LNA y sin margen |
|---|---|---|---|---|
| 30 m | −18 dB | 38 dB | no (11 dB) | **sí (22 dB)** |
| 60 m | −25 dB | 37 dB | no (11 dB) | **sí (21 dB)** |
| 100 m | −30 dB | 30 dB | no (10 dB) | **sí (16 dB)** |
| 190 m | −37 dB | 26 dB | no | — |
| 380 m | −45 dB | 15 dB | no | — |

El umbral es de 12 dB, porque el ruido por sí solo alcanza ~9 dB en alguna de las ~1000 celdas. Conclusión: **el cuerpo se detecta hasta varios cientos de metros**. Las palas, en el caso base, no se ven ni a 30 m. Se empiezan a ver a 100 m o menos si se gana 15 dB, por ejemplo con un LNA (NF de 8 a 3 dB) y buenas condiciones (margen de 0 dB), o integrando 2 a 4 s.

## ¿Importa la geometría del dron? (`comparar_geometria.m`, figura 5)

Mover un punto del dron un vector **r** cambia el camino en **b·r**. La diagonal mide 25,6 cm, que con |b_h| ≈ 1,9 da una diferencia de camino de **4,3 λ** entre motores opuestos, es decir, fases de hasta 1540°. Las fases sí cambian mucho. Lo que hay que ver es si eso se nota en lo que mide el radar.

- **(a, b) Motores a rpm algo distintas (caso real):** cada motor pone sus líneas en frecuencias propias, así que no interfieren. La fase de cada buje es una constante que desaparece al tomar la potencia, y el espectro es el mismo con rotores en el centro o en el rectángulo. **Excepción:** la componente de 0 Hz de las palas (su reflejo medio) cae junto al cuerpo. Ahí los 4 motores sí interfieren y el eco aparente del cuerpo fluctúa unos dB según la orientación ("centelleo").
- **(c) Si los 4 motores giraran a rpm idénticas:** las líneas coinciden e interfieren como 4 rendijas de Young. La altura de cada línea sube y baja 10 a 20 dB cada pocos grados de rumbo, más rápido con la geometría real (lóbulos de unos λ/(|b_h|·D) ≈ 13°).
- **(d) Si el dron gira sobre su eje:** los bujes se mueven a ω·r. A 90°/s eso da un Doppler extra de hasta |b_h|·ω·r/λ ≈ 3 Hz, que corre y ensancha las líneas un par de Hz.
- **Lo que NO cambia:** la distancia (20 cm frente a celdas de 39 m), el ancho del peine (lo fija la velocidad de punta) y la detectabilidad (el script principal da lo mismo con ambos modelos: 31,4 dB el cuerpo y 10,4 dB las palas a 100 m).
- Para "ver" cada motor por separado haría falta resolución de centímetros, es decir, GHz de ancho de banda. LTE da 39 m.

## Experimentos sugeridos

1. `n_rotores = 1`: la firma de un solo rotor, limpia.
1b. `dispersion_rpm = 0` con `rumbo_dron = 0, 10, 20…`: las líneas centellean al girar el dron.
2. `nivel_fisico = false` con `eco_dB = -10`: modo didáctico, se ve todo.
3. `NF_dB = 3` y `margen_dB = 0`: el caso optimista de la tabla.
4. `Tint = 2`: 6 dB más de integración, aunque tarda más y usa más memoria.
5. `rpm = 14000` o `rpm = 9000`: cambian el ancho del peine y la separación de las líneas.
6. `Tlote = 1e-3`, como en la GUI de alerta: el Doppler visible baja a ±500 Hz y el micro-Doppler se dobla (aliasing).

## Límites del modelo

- Las palas son varillas rígidas y delgadas en un plano horizontal; no se modelan la torsión ni el ancho de la pala.
- No se modelan la cuantización del ADC ni el ruido de fase del USRP.
- El dron no cambia de celda de distancia durante `Tint`.
- RCS y rpm son supuestos; medir las rpm del dron real (con audio o telemetría) mejora la predicción.
- Probado en Octave 8.4 (2026-11-17), incluida la geometría de motores. Aún no se ha corrido en MATLAB.
