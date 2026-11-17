# Requisitos mínimos de antenas — radar pasivo LTE banda 7 (eNB 525041)

Derivados de `sim_presupuesto_enlace.m` (presupuesto de enlace biestático, estilo Chadwick
adaptado a LTE) con el iluminador real: eNB 525041 junto a la universidad, LTE banda 7 FDD,
**bajada 2652,5 MHz**, **15 MHz** de ancho de banda, sector apuntando al E (83°),
RSRP medido −76 dBm. Receptor: NI USRP-2901 (NF ≈ 8 dB, 12 bits).

## Antena de VIGILANCIA (canal 2, mira al cielo, de espaldas a la torre)

| Parámetro | Mínimo | Recomendado | Por qué (de la simulación) |
|---|---|---|---|
| Banda | cubre 2500–2690 MHz (banda 7) | 1700–2700 MHz (sirve si cambias de celda) | la celda baja en 2652,5 MHz |
| Ganancia | **8 dBi** | **10–12 dBi** | con la torre a 300 m y 15 dB de blindaje: 6 dBi→350 m, 8→400 m, 12→520 m (DJI Mini). Por encima de 12 dBi se gana <15 % y el haz se estrecha demasiado |
| Ancho de haz −3 dB | — | **≥ 40°** en ambos planos | es la zona de cielo que vigilas sin mover la antena; 12 dBi ≈ 40–45°, 15 dBi ≈ 35° |
| Relación frente-espalda | **≥ 15 dB** | ≥ 20 dB | con la eNB al lado, la señal directa que entra por la espalda es lo que limita, no el ruido |
| Tipo | direccional plana (panel/parche) | panel | un panel tiene naturalmente buena espalda; una yagi también sirve |
| Polarización | lineal (cualquiera) | vertical o +45° | el eco del dron llega despolarizado; no es crítico |
| Adaptación | ROE ≤ 2 (S11 ≤ −10 dB) en 2500–2690 MHz | ROE ≤ 1,5 | que la potencia entre y no se refleje |
| Impedancia / conector | 50 Ω, llegar a **SMA macho** | cable ≤ 2 m | el USRP-2901 tiene SMA hembra; a 2,65 GHz un cable fino pierde ≈ 1 dB/m |

## Antena de REFERENCIA (canal 1, mira a la torre)

Con RSRP −76 dBm, la potencia total de la celda en una antena de 0 dBi es ≈ −46 dBm:
**sobra señal**. Aquí la ganancia casi no importa; lo que importa es que la antena sea
direccional para que a la referencia entre la torre limpia y no los ecos ni el multitrayecto
(una referencia sucia arruina la cancelación y la correlación).

| Parámetro | Mínimo | Recomendado |
|---|---|---|
| Banda | cubre 2500–2690 MHz | igual que la de vigilancia |
| Ganancia | 2 dBi (cualquiera) | 6–10 dBi por su directividad, no por la potencia |
| Directividad | direccional | haz ≤ 60°, apuntada al sector E de la torre |
| Saturación | — | con −46+G dBm estás lejos del máximo del USRP (~−15 dBm); sin problema hasta ~15 dBi |
| Resto | 50 Ω, ROE ≤ 2, SMA macho | igual que arriba |

Puede ser el mismo modelo que la de vigilancia (dos unidades iguales ayudan a que los
dos canales se parezcan).

## Lo que la simulación dice que importa MÁS que la ganancia

1. **Blindaje hacia la torre**: colocar la antena de vigilancia donde un edificio tape la
   línea directa a la eNB vale 10–20 dB; es la variable más rentable (gratis).
2. **Cancelación digital** (ECA/LMS): se supuso 50 dB; con 12 bits del USRP es alcanzable.
3. **LNA externo** (NF 8→3 dB, ~10 USD): equivale a ~+5 dB de antena en el canal de vigilancia.

## Alcances que predice el modelo (banda 7, umbral 13 dB, margen de realismo 10 dB incluido)

Torre a 300 m, blindaje 15 dB, antena de 10 dBi: **DJI Mini ≈ 460 m, Mavic/Phantom ≈ 720 m**.
Sin blindaje: Mini ≈ 400 m, Mavic ≈ 640 m. Con LNA además: Mini ≈ 630 m, Mavic ≈ 970 m.
Son estimaciones de modelo con las suposiciones listadas en el `.m`, no medidas.

## Suposiciones principales (editables al inicio del `.m`)

EIRP de la torre 59 dBm; el dron queda 10 dB fuera del haz principal (downtilt); celda al
~30 % de carga; integración coherente 0,1 s sobre 15 MHz (ganancia ≈ 61,8 dB); RCS 0,01 m²
(Mini) y 0,05 m² (Mavic/Phantom); geometría con el dron perpendicular a la línea torre-receptor.
