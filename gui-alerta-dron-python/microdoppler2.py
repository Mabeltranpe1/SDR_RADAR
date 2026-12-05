"""Micro-Doppler de helices con limpieza de la estructura LTE (v2).

Mejoras sobre microdoppler.py:
  * Filtro reciproco por lote: divide por el espectro de la referencia en cada lote de 0,1 ms,
    asi el eco quieto (directa + edificios) ya no se 'embarra' en Doppler por las variaciones
    de potencia de LTE (baja la meseta de +-1 kHz ~5 dB).
  * Piso de ruido honesto: se calcula con la vigilancia desplazada en el tiempo (sin ecos
    reales). Las bandas se dan en dB sobre ese piso, no sobre la mediana (un eco ancho de
    helices subiria tambien la mediana y se esconderia).
  * Se ignoran +-1 celda alrededor de las lineas LTE cada 1 kHz.

    python microdoppler2.py ARCHIVO.npz "t0-t1:etiqueta,t1-t2:etiqueta,..."
"""
import sys, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
import radar_pasivo as rp

TL, NL, T = 1e-4, 3, 0.2


def corr_lotes(ref, vig, fs, eps=1e-2):
    Ll = int(round(fs * TL)); M = (len(ref) - NL) // Ll
    R = ref[:M * Ll].reshape(M, Ll)
    S = vig[np.arange(Ll + NL)[None, :] + (np.arange(M) * Ll)[:, None]]
    n = rp._pot2(Ll + NL); FR = np.fft.fft(R, n, 1); P = np.abs(FR) ** 2
    H = np.conj(FR) / (P + eps * P.mean(1, keepdims=True))
    X = np.fft.ifft(np.fft.fft(S, n, 1) * H, axis=1)[:, :NL]
    w = np.hanning(M)
    Y = np.fft.fftshift(np.fft.fft(X * w[:, None], axis=0), axes=0)
    return (np.abs(Y) ** 2).max(1), (np.arange(M) - M // 2) * fs / (Ll * M)


def procesar(f):
    import os
    c = f[:-4] + '_md2_cache.npz'
    if os.path.exists(c):
        q = np.load(c); X, pisos, d = q['X'], q['pisos'], q['dop']
        linea = np.zeros_like(d, bool)
        for x in np.arange(-5000, 5001, 1000):
            linea |= np.abs(d - x) <= 1.5 * (d[1] - d[0])
        return 10 * np.log10(X / pisos[:, None]), d, ~linea
    z = np.load(f); fs = float(z['fs']); L = int(fs * T)
    cols = []; pisos = []
    for k in range(len(z['ref']) // L):
        r = z['ref'][k*L:(k+1)*L].astype(complex); v = z['vig'][k*L:(k+1)*L].astype(complex)
        r -= r.mean(); v -= v.mean()
        vc, _ = rp.eca(r, v, 24, 4)
        p, d = corr_lotes(r, vc, fs)
        p0, _ = corr_lotes(r, np.roll(vc, len(vc) // 2), fs)   # piso sin ecos
        cols.append(p); pisos.append(np.median(p0))
    X = np.array(cols); pisos = np.array(pisos)
    np.savez(f[:-4] + '_md2_cache.npz', X=X, pisos=pisos, dop=d)
    piso = pisos[:, None]   # piso cuadro a cuadro: quita la deriva por trafico de la celda
    linea = np.zeros_like(d, bool)
    for x in np.arange(-5000, 5001, 1000):
        linea |= np.abs(d - x) <= 1.5 * (d[1] - d[0])
    return 10 * np.log10(X / piso), d, ~linea


if __name__ == '__main__':
    f = sys.argv[1]
    segs = [(float(s.split(':')[0].split('-')[0]), float(s.split(':')[0].split('-')[1]), s.split(':')[1])
            for s in sys.argv[2].split(',')]
    XdB, d, ok = procesar(f)
    t = np.arange(len(XdB)) * T
    bandas = ((100, 500), (500, 1000), (1000, 2000), (2000, 3000), (3000, 5000))
    print('banda (Hz)   ' + '  '.join(f'{e:>9s}' for _, _, e in segs) + '   (dB sobre piso sin ecos)')
    for lo, hi in bandas:
        m = (np.abs(d) >= lo) & (np.abs(d) < hi) & ok
        fila = []
        for a, b, _ in segs:
            s = (t >= a + .5) & (t < b - .5)
            fila.append(10 * np.log10(np.mean(10 ** (XdB[s][:, m] / 10))))
        print(f'{lo:5d}-{hi:<5d}  ' + '  '.join(f'{x:9.2f}' for x in fila))
    XdB[:, ~ok] = np.nan
    fig, ax = plt.subplots(figsize=(12, 5))
    im = ax.imshow(XdB.T, aspect='auto', origin='lower', extent=[0, t[-1] + T, d[0], d[-1]],
                   vmin=0, vmax=20, cmap='viridis')
    for a, b, e in segs:
        ax.axvline(a, color='r', ls='--', lw=.8)
    ax.set_xlabel('Tiempo (s)'); ax.set_ylabel('Doppler (Hz)')
    ax.set_title('Micro-Doppler v2 (filtro reciproco, sin lineas LTE): ' + f.split('/')[-1][:45])
    fig.colorbar(im, label='dB sobre piso sin ecos'); fig.tight_layout()
    out = f[:-4] + '_microdoppler2.png'; fig.savefig(out, dpi=130); print(out)
