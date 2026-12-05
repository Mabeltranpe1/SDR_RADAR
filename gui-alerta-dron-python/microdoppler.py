"""Micro-Doppler de helices: mapa Doppler-tiempo de banda ancha (lote corto) en las celdas cercanas.
    python microdoppler.py ARCHIVO.npz t_aire_ini t_aire_fin [Tlote_s]
"""
import sys, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
import radar_pasivo as rp
f, a, b = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
Tl = float(sys.argv[4]) if len(sys.argv) > 4 else 1e-4
z = np.load(f); r = z['ref']; v = z['vig']; fs = float(z['fs'])
T = 0.2; L = int(fs * T); Llote = int(round(fs * Tl)); nlags = 3
cols = []
for k in range(len(r) // L):
    ref = r[k*L:(k+1)*L].astype(complex); vig = v[k*L:(k+1)*L].astype(complex)
    ref -= ref.mean(); vig -= vig.mean()
    vc, _ = rp.eca(ref, vig, 24, 4)
    P, dop, dist = rp.mapa_rd(ref, vc, fs, Llote, nlags)
    piso = np.median(P)
    cols.append(10 * np.log10(P.max(1) / piso))
X = np.array(cols); t = np.arange(len(X)) * T
fin = len(X) * T
bandas = ((100, 500), (500, 1500), (1500, 3000), (3000, 5000))
for lo, hi in bandas:
    m = (abs(dop) >= lo) & (abs(dop) < hi)
    seg = []
    for x0, x1 in ((0, a), (a, b), (b, fin)):
        s = (t >= x0 + .5) & (t < x1 - .5)
        seg.append(10 * np.log10(np.mean(10 ** (X[s][:, m] / 10))) if s.any() else np.nan)
    print(f'{lo:5d}-{hi:5d} Hz: suelo {seg[0]:.2f}  aire {seg[1]:.2f}  suelo {seg[2]:.2f} dB  (aire-suelo {seg[1]-np.nanmean([seg[0],seg[2]]):+.2f})')
fig, ax = plt.subplots(figsize=(12, 5))
im = ax.imshow(X.T, aspect='auto', origin='lower', extent=[0, fin, dop[0], dop[-1]], vmin=0, vmax=15, cmap='viridis')
for x in (a, b): ax.axvline(x, color='r', ls='--')
ax.set_xlabel('Tiempo (s)'); ax.set_ylabel('Doppler (Hz)')
ax.set_title(f'Micro-Doppler banda ancha (lote {Tl*1e3:.2f} ms, celdas 0-156 m): {f.split("/")[-1][:40]}')
fig.colorbar(im, label='dB sobre mediana'); fig.tight_layout()
out = f[:-4] + '_microdoppler.png'; fig.savefig(out, dpi=130); print(out)
