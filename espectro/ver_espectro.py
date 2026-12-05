"""Espectro en vivo (frecuencia vs potencia) de un canal del USRP-2901.
Uso:  python ver_espectro.py [fc_MHz] [fs_MHz] [canal]
Ej.:  python ver_espectro.py 2660 16 0
Con un solo canal el USB 2 aguanta mas muestreo; si salen 'O' (overflow) baje fs.
Barre 2645-2680 MHz automaticamente con:  python ver_espectro.py barrido
"""
import sys, numpy as np, uhd
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

barrido = len(sys.argv) > 1 and sys.argv[1] == "barrido"
fc = 2660e6 if barrido or len(sys.argv) < 2 else float(sys.argv[1]) * 1e6
fs = (float(sys.argv[2]) if len(sys.argv) > 2 and not barrido else 16) * 1e6
ch = int(sys.argv[3]) if len(sys.argv) > 3 else 0
N = 4096; GAN = 40

usrp = uhd.usrp.MultiUSRP("type=b200")
usrp.set_rx_rate(fs, ch); usrp.set_rx_gain(GAN, ch)
usrp.set_rx_antenna("RX2", ch)  # en la B210 la entrada de recepcion se llama RX2 (o TX/RX)

def capturar(f):
    usrp.set_rx_freq(uhd.types.TuneRequest(f), ch)
    x = usrp.recv_num_samps(N * 32, f, fs, [ch], GAN)[0]
    X = np.abs(np.fft.fftshift(np.fft.fft(x[N:].reshape(-1, N) * np.hanning(N), axis=1), axes=1)) ** 2
    return 10 * np.log10(X.mean(0) / N**2 + 1e-20)

app = QtWidgets.QApplication([])
w = pg.plot(title="Espectro USRP (canal %d)" % ch)
w.setLabel("bottom", "Frecuencia (MHz)"); w.setLabel("left", "Potencia (dBFS por bin)")
w.showGrid(x=True, y=True)
curva = w.plot(pen="y"); maxh = w.plot(pen=(255, 80, 80))
for f0, t in [(2652.5, "Celda 101"), (2669.6, "Celda 152")]:
    w.addItem(pg.InfiniteLine(f0, angle=90, label=t, pen=pg.mkPen("c", style=QtCore.Qt.DashLine)))
hold = None

def actualizar():
    global hold
    if barrido:
        fcs = np.arange(2645e6, 2680e6 + 1, fs * 0.75)
        xs, ys = [], []
        for f in fcs:
            p = capturar(f); fr = (f + np.fft.fftshift(np.fft.fftfreq(N, 1 / fs))) / 1e6
            m = np.abs(fr - f / 1e6) < fs * 0.375 / 1e6
            xs.append(fr[m]); ys.append(p[m])
        x, y = np.concatenate(xs), np.concatenate(ys)
    else:
        y = capturar(fc); x = (fc + np.fft.fftshift(np.fft.fftfreq(N, 1 / fs))) / 1e6
    hold = y if hold is None or len(hold) != len(y) else np.maximum(hold, y)
    curva.setData(x, y); maxh.setData(x, hold)

t = QtCore.QTimer(); t.timeout.connect(actualizar); t.start(300)
app.exec()
