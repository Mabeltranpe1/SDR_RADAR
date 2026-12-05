#!/usr/bin/env python3
"""Muestra en vivo el espectro alrededor del tono del nRF24, usando el USRP-2901.

Uso (en el entorno conda radar-pae):
    python ver_tono.py                      # tono en 2450 MHz, ganancia 10 dB
    python ver_tono.py --canal 60 --ganancia 20

El SDR se sintoniza 0,5 MHz por debajo del tono a propósito: en el centro exacto
del espectro (0 Hz) el receptor siempre muestra una raya propia (fuga de su
oscilador local). Así no se confunde con el tono del nRF24.
"""
import argparse
import time

import numpy as np
import matplotlib.pyplot as plt
import uhd

ap = argparse.ArgumentParser()
ap.add_argument('--canal', type=int, default=50, help='canal del nRF24 (f = 2400 + canal MHz)')
ap.add_argument('--fs', type=float, default=3.84e6, help='muestras por segundo')
ap.add_argument('--ganancia', type=float, default=10, help='ganancia RX en dB (0..76). Empieza bajo')
ap.add_argument('--antena', default='RX2', help='puerto del USRP: RX2 o TX/RX')
ap.add_argument('--canal-usrp', type=int, default=0, help='0 = canal A (RF A), 1 = canal B')
a = ap.parse_args()

f_tono = (2400 + a.canal) * 1e6
f_sdr = f_tono - 0.5e6
N, M = 8192, 16                       # FFT de N puntos, se promedian M
ch = a.canal_usrp

u = uhd.usrp.MultiUSRP('num_recv_frames=1000')
u.set_rx_rate(a.fs, ch)
u.set_rx_freq(uhd.types.TuneRequest(f_sdr), ch)
u.set_rx_gain(a.ganancia, ch)
u.set_rx_antenna(a.antena, ch)
fs = u.get_rx_rate(ch)
st = uhd.usrp.StreamArgs('fc32', 'sc16')
st.channels = [ch]
rx = u.get_rx_stream(st)
buf = np.zeros((1, rx.get_max_num_samps()), np.complex64)
md = uhd.types.RXMetadata()
time.sleep(0.5)


def bloque(n):
    cmd = uhd.types.StreamCMD(uhd.types.StreamMode.num_done)
    cmd.num_samps = n
    cmd.stream_now = True
    rx.issue_stream_cmd(cmd)
    x = np.zeros(n, np.complex64)
    k = 0
    while k < n:
        m = rx.recv(buf, md, 1.0)
        if md.error_code not in (uhd.types.RXMetadataErrorCode.none,
                                 uhd.types.RXMetadataErrorCode.overflow):
            raise RuntimeError('USRP: ' + md.strerror())
        m = min(m, n - k)
        x[k:k + m] = buf[0, :m]
        k += m
    return x


f = (np.arange(N) - N // 2) * fs / N           # Hz relativos al centro del SDR
f_abs = (f_sdr + f) / 1e6                       # MHz absolutos
w = np.hanning(N).astype(np.float32)
lejos_dc = np.abs(f) > 20e3                     # ignorar la raya propia en 0 Hz

plt.ion()
fig, ax = plt.subplots(figsize=(10, 5))
linea, = ax.plot(f_abs, np.zeros(N), lw=0.8)
ax.axvline(f_tono / 1e6, color='r', ls='--', lw=0.8, label='tono esperado')
pico, = ax.plot([], [], 'rv')
ax.set_xlabel('Frecuencia (MHz)')
ax.set_ylabel('Potencia (dBFS por bin)')
ax.set_ylim(-140, 0)
ax.grid(True)
ax.legend(loc='upper right')
texto = ax.text(0.01, 0.97, '', transform=ax.transAxes, va='top', family='monospace')
print(f'Escuchando {f_tono/1e6:.1f} MHz, fs={fs/1e6:.2f} MS/s, ganancia {a.ganancia} dB, '
      f'resolución {fs/N:.0f} Hz. Cierra la ventana para salir.')

while plt.fignum_exists(fig.number):
    x = bloque(N * M)
    recorte = np.mean((np.abs(x.real) > 0.95) | (np.abs(x.imag) > 0.95))
    X = np.fft.fftshift(np.fft.fft(x.reshape(M, N) * w, axis=1), axes=1)
    P = 10 * np.log10(np.mean(np.abs(X) ** 2, axis=0) / (np.sum(w) ** 2) + 1e-20)
    i = np.argmax(np.where(lejos_dc, P, -np.inf))
    piso = np.median(P)
    linea.set_ydata(P)
    pico.set_data([f_abs[i]], [P[i] + 3])
    msg = (f'pico: {f_abs[i]:.4f} MHz  (desvío {(f_abs[i]*1e6 - f_tono)/1e3:+.1f} kHz)\n'
           f'potencia pico: {P[i]:.1f} dBFS   piso: {piso:.1f} dBFS   '
           f'S/R: {P[i]-piso:.1f} dB')
    if recorte > 1e-4:
        msg += '\n¡SATURADO! baja --ganancia o aleja el transmisor'
    texto.set_text(msg)
    fig.canvas.draw_idle()
    plt.pause(0.05)
