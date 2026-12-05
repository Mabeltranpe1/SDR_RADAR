"""Barrido de azimut con pitidos (solo recepcion). La persona gira la antena 45 grados
en sentido horario cada vez que suena un pitido corto; se mide la potencia de los 2 canales.
    python barrido_azimut.py [--pasos 8] [--espera 6]
"""
import argparse, time
import numpy as np
import campo

ap = argparse.ArgumentParser()
ap.add_argument('--pasos', type=int, default=8)
ap.add_argument('--espera', type=float, default=6.0, help='s para girar y quedarse quieto')
ap.add_argument('-g', type=float, default=40.0)
ap.add_argument('--fc', type=float, default=2652.5e6)
a = ap.parse_args()
u = campo.abrir(3.84e6, a.fc, a.g)
res = []
campo.sonido('inicio'); time.sleep(a.espera)      # posicion inicial: Norte
for k in range(a.pasos):
    d = campo.capturar(u, int(3.84e6 * 1.0), ['RX2', 'RX2'])
    p0, p1 = campo.dbfs(d[0]), campo.dbfs(d[1])
    res.append((k * 360 / a.pasos, p0, p1))
    print(f'{k*360/a.pasos:5.0f} grados: canal0 {p0:6.1f} dBFS   canal1 {p1:6.1f} dBFS', flush=True)
    if k < a.pasos - 1:
        campo.sonido('corto'); time.sleep(a.espera)
campo.sonido('doble')
np.save('capturas/barrido_azimut_%s.npy' % time.strftime('%Y%m%d_%H%M%S'), np.array(res))
