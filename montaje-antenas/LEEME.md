# Montaje de las antenas del radar pasivo (banda 7, 2652,5 MHz)

Números de `sim_montaje.m` (corre en MATLAB y Octave). Esquema: `esquema_montaje.png`.

![esquema](esquema_montaje.png)

## Veredicto sobre los motores: no vale la pena

- **Referencia con motor: no.** La torre no se mueve. Se apunta una vez y se deja fija.
- **Vigilancia con motor que barra: tampoco**, por cuatro razones medidas en números:
  1. **El haz es muy ancho.** Por conservación de la energía, una antena de ganancia G
     concentra la potencia en un ángulo sólido Ω ≈ 4π/G, o sea G ≈ 41 253/(θ_E·θ_H) en grados².
     Una paleta LPDA de 25 cm a 2,65 GHz da en la realidad unos 7–9 dBi (los "12 dB" del
     anuncio son optimistas). Eso es un haz de **~70°** a −3 dB y **~120°** a −10 dB.
     Aun creyendo los 12 dBi, el haz mide ~51°. Una antena fija ya cubre todo el cielo
     de la zona de prueba.
  2. **Revisita lenta.** El procesado tarda 1,14 s por cuadro. Barrer 180° en pasos de medio
     haz son 5–8 posiciones, es decir **8–13 s** por vuelta. El dron solo está iluminado
     una fracción de ese tiempo, y a 10 m/s se mueve 80–130 m entre visitas.
  3. **Ángulo grueso.** Comparar la amplitud del eco entre posiciones da el ángulo con un
     error de ~HPBW × (fluctuación/12 dB). El eco de un dron fluctúa 2–3 dB entre capturas,
     así que el error es de **±12–18°**. No sirve mucho más que "está hacia allá".
  4. **La placa gira con la antena.** Cuando la vigilancia mira hacia la torre, el canal
     queda ciego. Eso borra ~120° del barrido.

  Además está el costo: motor paso a paso, driver, Arduino, soporte y cable que se tuerce
  (unos 30–50 USD y varios días) antes del 17 de diciembre.

- **Lo que sí recomiendo (casi gratis):** una **base giratoria manual con transportador**.
  Puede ser un plato giratorio de cocina ("lazy susan") o la cabeza de un trípode de cámara.
  Sirve para medir la frente-espalda real y para encontrar a mano la orientación con menos
  señal directa. Más adelante también sirve para un ángulo grueso "a mano" si hace falta.
  Para un ángulo de verdad se necesitan **dos** canales de vigilancia más la referencia, o
  sea un tercer canal coherente. Queda para después del hito.

## Cómo colocar cada antena

### Referencia (canal REF)
- **Fija, apuntando a la torre**, alta y con línea de vista limpia (azotea, ventana alta o
  mástil de 2–3 m). Sobra potencia (RSRP −76 dBm). La direccionalidad sirve para que entre
  la torre *limpia*, sin ecos ni multitrayecto.
- Apunta al rumbo **receptor → torre**. Los 83° de la celda son hacia dónde mira el sector
  de la torre, no el rumbo desde tu sitio. Sácalo del mapa (coordenadas de la eNB en
  CellMapper) y afina girando hasta el máximo en la GUI.
- **Polarización:** la eNB emite ±45° (MIMO). Prueba la paleta vertical, horizontal y
  a 45°, y deja la que dé más señal. Pon la vigilancia con la misma polarización.

### Vigilancia (canal VIG)
- **De espaldas a la torre** y mirando a la zona donde volará el dron. Esto es bueno por
  dos razones físicas a la vez:
  - la señal directa entra por la espalda (frente-espalda ~15 dB) y además la tapa la placa;
  - con el dron *detrás* del receptor, el camino extra torre→dron→receptor es ≈ 2·R
    (más retardo, sale de la celda de rango cero) y el Doppler biestático es máximo
    (~2v/λ ≈ 18 Hz por cada m/s). Si el dron estuviera entre la torre y el receptor, el
    retardo y el Doppler tenderían a cero y el dron se perdería entre la señal directa.
- **Inclinada 15–20° hacia arriba.** Un dron a 20–30 m de altura y a 50–100 m de distancia
  se ve a 10–30° de elevación. Con el haz de ~70° la inclinación cubre de ~−15° a ~55°.
  Así entra menos suelo y menos edificio (eco fijo).
- Altura: 1,5–2,5 m (trípode o tubo PVC). Más alto no ayuda mucho y complica la placa.

### Placa contra la señal directa
- **Material:** cualquier lámina conductora. Lámina de aluminio o galvanizada, una bandeja
  de horno, o **cartón forrado con papel aluminio de cocina** (a 2,65 GHz la corriente vive
  en ~1,6 µm de espesor y el papel tiene ~15 µm: es un espejo perfecto). Si usas malla,
  los huecos deben ser menores que λ/10 ≈ 1 cm (la malla de gallinero no sirve).
- **Tamaño y distancia** (difracción de Fresnel por los 4 bordes, antena puntual):

  | lado de la placa | 40 cm | 60 cm | 80 cm | 100 cm |
  |---|---|---|---|---|
  | antena a 5 cm | 17 dB | 20 dB | 22 dB | 24 dB |
  | antena a 10 cm | 12 dB | 17 dB | 20 dB | 21 dB |
  | antena a 20 cm | 16 dB | 13 dB | 15 dB | 18 dB |

  **Recomendado: 60×60 cm, con la parte trasera de la antena a 5–10 cm.** Pegada a la placa
  funciona mejor por dos razones. Los bordes quedan "de costado" visto desde la antena, y
  la LPDA atenúa ~15 dB lo que llega a 108° de su frente. Además, la zona activa de la LPDA
  a 2,65 GHz son los elementos cortos de la punta, que quedan ~20 cm por delante de la
  placa, así que la placa no la desajusta.
- **Detalle de física (mancha de Arago):** justo en el eje detrás de una placa simétrica,
  las ondas difractadas por los bordes llegan en fase y hay una mancha brillante. Por eso
  conviene **descentrar la antena** unos 10 cm o recortar la placa de forma irregular.
- **Expectativa realista:** el cálculo da 15–20 dB de la placa más los ~15 dB de la
  frente-espalda. Pero en tu primera captura, girar la antena cambió solo ~3 dB: la señal
  directa llega también rebotada en paredes y suelo, y esos rebotes rodean la placa. En
  campo abierto espera 15–25 dB de mejora. **Lo mejor y gratis:** poner la vigilancia a la
  sombra de un edificio, muro o caseta de azotea que tape la torre (30 dB o más). La placa
  completa lo que falte.

### ¿Cuánto aislamiento hace falta?
Con la captura a 3,84 MHz (USB 2), la señal directa en una vigilancia sin protección
quedaría ~56 dB sobre el ruido térmico (−44 vs −100 dBm). La cancelación digital (ECA) no
la baja más allá de unos 30–50 dB. Lo que sobra se queda como ruido. **Hacen falta 15–25 dB
de aislamiento físico** (16 dB si el ECA logra 40 dB, 26 dB si solo logra 30 dB). Además,
cada dB que se quita permite subir la ganancia del canal VIG sin saturar el ADC, y eso baja
el ruido efectivo. Objetivo práctico: **VIG al menos 20–25 dB por debajo de REF** con la
misma ganancia.

### Separación y cables
- **1,5–3 m entre REF y VIG**, con la REF del lado de la torre y la placa entre las dos.
  No hace falta más: la REF no emite. La separación evita que la REF tape o refleje
  hacia la VIG. Si la REF queda justo en el camino del reflejo de la placa hacia la torre,
  desplázala un poco a un lado. De todos modos ese reflejo llega con ~13 ns de retardo,
  muy por debajo de una celda de rango (260 ns), así que es inofensivo.
- **USRP y portátil detrás de la placa** (del lado de la VIG). Los 4 m alcanzan: ~2 m de
  subida a la REF más ~1,5 m de recorrido horizontal.
- **Pérdida RG6 a 2,65 GHz:** ~1,3 dB en 4 m más ~0,4 dB por la desadaptación 75/50 Ω
  ≈ **1,7 dB por canal**. Para la REF no importa (sobra señal). En la VIG la señal directa
  limita más que el ruido, así que tampoco pesa.
- Los cables iguales dan el mismo retardo (15,7 ns). 1 cm de diferencia son 0,04 ns,
  despreciable frente a los 260 ns de una celda de rango. No hay que calibrar nada por eso.

## Materiales (bajo costo)
| Cosa | Opción barata |
|---|---|
| Placa | cartón 60×60 cm + papel aluminio, o lámina galvanizada calibre 26 |
| Soporte VIG | trípode de cámara o tubo PVC 1" con base, abrazaderas |
| Inclinación | bisagra o cuña de madera de 15–20° |
| Base giratoria | plato giratorio de cocina + transportador impreso pegado |
| Soporte REF | tubo PVC 2–3 m o baranda/ventana alta, amarres plásticos |

## Pruebas que siguen (en orden)
1. **Mapa de canales.** Conecta solo la antena REF y graba. La señal debe aparecer en la
   variable `ref`. En la primera captura apareció en `vig`, así que hay que confirmar si los
   puertos están cruzados en el código antes de seguir.
2. **Dos antenas, sin placa, ambas mirando a la torre.** Los dos niveles deben ser parecidos
   (±3 dB) y la correlación entre canales debe dar un pico claro en retardo ≈ 0. Esto
   verifica que los dos canales son coherentes y que los cables quedaron iguales.
3. **Aislamiento de la VIG.** Gira la VIG de espaldas a la torre, luego pon la placa y
   luego prueba sitios a la sombra de un edificio. Anota el nivel VIG − REF en dB en cada
   caso con la base giratoria. Meta: ≤ −20 dB.
4. **Cancelación.** Con el montaje final, mide cuántos dB baja la VIG después del ECA
   (la GUI ya lo calcula) y ajusta la ganancia de la VIG hacia arriba sin saturar.
5. **Blanco fácil.** Graba un auto o una persona caminando en la zona de vuelo, a 50–150 m:
   tiene que aparecer en el mapa distancia-Doppler. Después, el dron.
