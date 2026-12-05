# Tono de 2,4 GHz con ESP32-S3 + nRF24L01+PA+LNA

Prueba sencilla: el nRF24 emite una **portadora pura** (un tono sin modular, una sola
frecuencia) y el USRP-2901 la "escucha". En el espectro aparece como una raya delgada.

## 1. La física en dos párrafos

Un tono sin modular es un campo eléctrico que oscila a una sola frecuencia,
E(t) = E0·cos(2π f t). Su espectro es una delta: toda la potencia en un punto. Cualquier
información (datos, voz) obliga a variar amplitud, fase o frecuencia y eso ensancha el
espectro. Por eso el tono es la señal de prueba más limpia que hay.

El nRF24 genera la frecuencia con un sintetizador que multiplica su cristal de 16 MHz.
La frecuencia es **f = 2400 MHz + canal** (canal 50 → 2450 MHz). El cristal tiene un error
típico de ±20 a ±60 ppm, así que el tono puede caer **50–150 kHz corrido** de lo esperado.
Es normal. El USRP también tiene su error (~±2 ppm, unos ±5 kHz).

## 2. Material

- ESP32-S3 (cualquier placa DevKit).
- Módulo **nRF24L01+PA+LNA** con su antena dipolo de 2,4 GHz (el de la foto). Ese módulo
  trae un amplificador de potencia (PA): a potencia "mínima" sale aprox. 0 dBm (1 mW) y a
  máxima unos +20 dBm (100 mW).
- **Capacitor** electrolítico de 10–100 µF (mejor si además pones uno cerámico de 100 nF)
  directamente entre VCC y GND del módulo. El PA pide picos de corriente de ~120 mA y sin
  capacitor el módulo se reinicia o no responde.
- Cables cortos (< 10 cm).

## 3. Cableado

Vista superior del módulo, con los pines hacia ti (el pin 1, GND, suele tener el pad cuadrado):

```
   nRF24          ESP32-S3
 1 GND  ───────── GND
 2 VCC  ───────── 3V3   (¡NUNCA 5 V!)   + capacitor entre VCC y GND
 3 CE   ───────── GPIO 9
 4 CSN  ───────── GPIO 10
 5 SCK  ───────── GPIO 12
 6 MOSI ───────── GPIO 11
 7 MISO ───────── GPIO 13
 8 IRQ            (sin conectar)
```

Distribución de pines del conector de 2×4 del módulo:

```
  [1 GND ] [2 VCC ]
  [3 CE  ] [4 CSN ]
  [5 SCK ] [6 MOSI]
  [7 MISO] [8 IRQ ]
```

Los pines se cambian al inicio de `src/main.cpp` si tu placa los usa para otra cosa.

## 4. Compilar y subir (VS Code + PlatformIO)

1. VS Code → *File → Open Folder* → esta carpeta (`esp32-tono-nrf24`).
2. PlatformIO descarga la plataforma ESP32 y la librería RF24 la primera vez (tarda).
3. Conecta el ESP32-S3. Si la placa tiene dos USB-C, usa el marcado **COM / UART**.
4. Barra inferior: ✓ (*Build*), → (*Upload*), 🔌 (*Serial Monitor*).
   Por terminal: `pio run -t upload` y luego `pio device monitor`.
5. Si la subida falla, mantén presionado **BOOT**, pulsa **RST**, suelta BOOT y vuelve a subir.
6. Si usas el USB nativo y el monitor no muestra nada, descomenta
   `-D ARDUINO_USB_CDC_ON_BOOT=1` en `platformio.ini`.

En Linux, si no te deja abrir el puerto: `sudo usermod -aG dialout $USER` y cierra sesión.

El monitor debe mostrar:

```
=== Tono 2,4 GHz con nRF24 ===
nRF24 detectado (nRF24L01+)
Canal 50 -> 2450 MHz | potencia -18 dBm | tono ENCENDIDO
```

"-18 dBm" es el ajuste del chip; con el PA del módulo lo radiado es bastante más (≈0 dBm).
Si dice `ERROR: el nRF24 no responde`, revisa cableado, 3,3 V y capacitor.

### Comandos (escribir en el monitor serie y Enter)

| Comando | Qué hace |
|---|---|
| `c50` | cambia al canal 50 → 2450 MHz (0..83, dentro de la banda libre 2400–2483 MHz) |
| `p0` … `p3` | potencia del chip: -18, -12, -6, 0 dBm (con PA ≈ 0 a +20 dBm radiados) |
| `o` | apaga / enciende el tono |
| `b` | parpadeo: 1 s encendido, 1 s apagado. Sirve para reconocer **tu** raya entre el WiFi |
| `?` | estado |

El canal inicial también se cambia en `platformio.ini` (`-D CANAL_INICIAL=50`).

## 5. Ver el tono con el USRP-2901

### Antenas

- Ideal: una antena dipolo de 2,4 GHz en el nRF24 y otra en el puerto **RX2 del canal A** del USRP.
- Si solo tienes **una** antena: ponla en el **USRP**. El nRF24 sin antena igual "fuga" lo
  suficiente para verse a 1 m con potencia `p0`. No uses `p2`/`p3` sin antena en el módulo
  (la potencia rebota hacia el amplificador y puede dañarlo).
- Truco de física: una antena de cuarto de onda mide λ/4 = c/(4f) = 3·10⁸/(4·2,45·10⁹) ≈
  **3,1 cm**. Un trozo de alambre de 3 cm metido en el pin central del SMA del USRP ya es
  una antena aceptable para esta prueba.
- Las antenas LPDA nuevas (800–2700 MHz) también sirven, cuando tengas el adaptador F→SMA.

### Distancia y ganancia (no saturar)

A 1 m la pérdida de espacio libre es 20·log10(4πd/λ) ≈ **40 dB**. Con ≈0 dBm emitidos y
dos dipolos (~2 dBi cada uno) llegan unos **-36 dBm** al USRP: una señal fuerte. Por eso:

- Empieza a **1–2 m** de distancia, potencia `p0` y **ganancia 10 dB** en el USRP.
- **Nunca** conectes el nRF24 al USRP con un cable directo: con el PA podrías superar la
  potencia máxima de entrada del receptor y dañarlo.
- Si el script dice `¡SATURADO!`, baja la ganancia o aléjate. Si no ves nada, súbela de
  10 en 10 dB.

### Python (recomendado, entorno conda `radar-pae`)

```fish
conda activate radar-pae
cd ~/SDR_RADAR/esp32-tono-nrf24
python ver_tono.py --canal 50 --ganancia 10
```

Se abre una ventana con el espectro de ±1,9 MHz (muestreo 3,84 MS/s, compatible con USB 2),
una línea roja donde debería estar el tono, y el texto con la frecuencia del pico, su
corrimiento en kHz y la relación señal/ruido (S/R).

El USRP se sintoniza a propósito **0,5 MHz por debajo** del tono: todo receptor de este
tipo muestra una raya propia en el centro exacto (0 Hz, fuga de su oscilador local) y así no
se confunde con la del nRF24.

### MATLAB

```matlab
cd ~/SDR_RADAR/esp32-tono-nrf24
ver_tono      % cambia canal y ganancia al inicio del archivo
```

### Qué deberías ver

- Una raya estrecha cerca de 2450 MHz, 40–70 dB por encima del piso de ruido.
- Con `o` desaparece y con `b` parpadea cada segundo: así confirmas que es tuya.
- Ruido "en bloques" de ~20 MHz que aparece y desaparece es WiFi (2450 MHz cae en los
  canales WiFi 8–9). Si molesta, prueba `c80` (2480 MHz, por encima de casi todo el WiFi)
  y corre el script con `--canal 80`.
- Al mover el transmisor o poner la mano entre ambos, la altura de la raya cambia varios
  dB: son reflexiones y multitrayecto, la misma física de la que vive el radar pasivo.

## Problemas comunes

| Síntoma | Causa probable |
|---|---|
| `el nRF24 no responde` | MISO/MOSI cruzados, falta 3,3 V o capacitor, cables largos |
| Arranca y luego se reinicia | Caída de tensión por el PA: pon capacitor más grande |
| Raya presente pero ancha o con "bigotes" | Módulo clon (Si24R1) o alimentación ruidosa |
| Nada en el espectro | Revisa canal del script = canal del ESP32, puerto RX2, sube ganancia |
| Raya en el centro exacto aunque apagues el nRF24 | Es la raya propia del USRP (normal) |
