"""Doppler-tiempo de una captura con protocolo (quieto/corre/quieto), por cuadros para no llenar RAM.
    python espectrograma.py ARCHIVO.npz t_inicio t_fin [titulo]
"""
import sys, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
import radar_pasivo as rp
f, a, b = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
tit = sys.argv[4] if len(sys.argv) > 4 else ''
z = np.load(f); r = z['ref']; v = z['vig']; p = rp.parametros(); p['fs'] = float(z['fs'])
L = int(p['fs'] * p['Tint']); cols = []; pk = []
for k in range(len(r) // L):
    o = rp.procesar(r[k*L:(k+1)*L].astype(complex), v[k*L:(k+1)*L].astype(complex), p)
    Y = o['mapa_dB'][:, :3].max(1).copy(); Y[~o['usable_fd']] = np.nan; cols.append(Y); pk.append((o['pico_dB'], o['pico_fd'], o['pico_dist'], o['canc_dB']))
X = np.array(cols); d = o['dop']; pk = np.array(pk); T = p['Tint']; t = np.arange(len(X)) * T
fin = len(X) * T
for x0, x1, n in ((0, a, 'quieto1'), (a, b, 'corre'), (b, fin, 'quieto2')):
    s = (t >= x0 + .5) & (t < x1 - .5)
    if not s.any():
        continue
    m = (abs(d) >= 30) & (abs(d) < 120)
    print(f'{n}: pico medio {pk[s,0].mean():.1f} max {pk[s,0].max():.1f} >17.2: {(pk[s,0]>17.2).sum()}/{s.sum()}'
          f'  energia 30-120Hz {10*np.log10(np.nanmean(10**(X[s][:,m]/10))):.1f} dB  canc {pk[s,3].mean():.1f}')
fig, ax = plt.subplots(figsize=(12, 5))
im = ax.imshow(X.T, aspect='auto', origin='lower', extent=[0, fin, d[0], d[-1]], vmin=0, vmax=20, cmap='viridis')
for x in (a, b): ax.axvline(x, color='r', ls='--')
ax.set_ylim(-200, 200); ax.set_xlabel('Tiempo (s)'); ax.set_ylabel('Doppler (Hz)'); ax.set_title(tit)
fig.colorbar(im, label='dB sobre piso (celdas 0-156 m)'); fig.tight_layout()
np.savez(f[:-4] + '_espectrograma.npz', X=X, dop=d, picos=pk, T=T)
out = f[:-4] + '_doppler_tiempo_peine.png'; fig.savefig(out, dpi=130); print(out)
