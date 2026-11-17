"""Alerta de dron por radar pasivo LTE: ventana en Python (PySide6 + pyqtgraph).

Uso:
    conda activate radar-pae
    python alerta_dron.py              # abre la aplicacion
    python alerta_dron.py --autoprueba # prueba automatica en simulacion y sale

1. Elegir la fuente (Simulacion / USRP-2901 / Archivo .npz) y pulsar Iniciar.
2. Con el cielo SIN dron, pulsar Calibrar: mide la linea base y fija el umbral.
3. La app alerta cuando el pico del mapa supera el umbral en M de los ultimos
   N cuadros.

El procesamiento esta en radar_pasivo.py y corre en un hilo aparte para que la
ventana no se congele.
"""
import sys
import time
import datetime

import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore, QtGui, QtWidgets

import radar_pasivo as rp

FUENTES = ['Simulacion', 'USRP-2901', 'Archivo .npz']


# ============================================================ fuentes de datos
class FuenteSimulacion:
    def __init__(self, p, ventana):
        self.p, self.v, self.t0 = p, ventana, time.time()

    def cuadro(self):
        v = self.v
        return rp.sintetico(self.p, time.time() - self.t0, dron=v.sim_dron,
                            eco_dB=v.sim_eco, v=v.sim_vel)

    def cerrar(self):
        pass


class FuenteUSRP:
    """NI USRP-2901 (= Ettus B210) con la libreria UHD. Canal 0 (RF A, RX2) =
    referencia hacia la torre; canal 1 (RF B, RX2) = vigilancia hacia el cielo.
    Los dos canales comparten oscilador, por eso son coherentes.
    AVISO: sin probar, todavia no hay equipo."""

    def __init__(self, p, ventana):
        try:
            import uhd
        except ImportError as e:
            raise RuntimeError('No esta instalada la libreria uhd de Python '
                               '(conda install -c conda-forge uhd).') from e
        self.uhd, self.p = uhd, p
        self.n = int(round(p['fs'] * p['Tint']))
        u = uhd.usrp.MultiUSRP('num_recv_frames=1000')
        for ch in (0, 1):
            u.set_rx_rate(p['fs'], ch)
            u.set_rx_freq(uhd.types.TuneRequest(p['fc']), ch)
            u.set_rx_gain(p['ganancia'], ch)
            u.set_rx_antenna('RX2', ch)
        st = uhd.usrp.StreamArgs('fc32', 'sc16')
        st.channels = [0, 1]
        self.usrp = u
        self.rx = u.get_rx_stream(st)
        self.buf = np.zeros((2, self.rx.get_max_num_samps()), np.complex64)
        self.md = uhd.types.RXMetadata()
        time.sleep(0.5)          # tiempo para que el oscilador se estabilice

    def cuadro(self):
        uhd = self.uhd
        cmd = uhd.types.StreamCMD(uhd.types.StreamMode.num_done)
        cmd.num_samps = self.n
        cmd.stream_now = False   # arranque simultaneo de los dos canales
        cmd.time_spec = uhd.types.TimeSpec(self.usrp.get_time_now().get_real_secs() + 0.05)
        self.rx.issue_stream_cmd(cmd)
        datos = np.zeros((2, self.n), np.complex64)
        k = 0
        while k < self.n:
            m = self.rx.recv(self.buf, self.md, 1.0)
            if self.md.error_code != uhd.types.RXMetadataErrorCode.none:
                raise RuntimeError('USRP: ' + self.md.strerror())
            m = min(m, self.n - k)
            datos[:, k:k + m] = self.buf[:, :m]
            k += m
        info = dict(dron=False, dist=float('nan'), fd=float('nan'))
        return datos[0].astype(complex), datos[1].astype(complex), info

    def cerrar(self):
        self.rx = None
        self.usrp = None


class FuenteArchivo:
    """Grabacion .npz con las variables ref, vig y fs (y opcionalmente fc)."""

    def __init__(self, p, ventana):
        ruta, _ = QtWidgets.QFileDialog.getOpenFileName(ventana, 'Grabacion con ref, vig y fs', '', '*.npz')
        if not ruta:
            raise RuntimeError('No se eligio ningun archivo.')
        z = np.load(ruta)
        if not all(k in z for k in ('ref', 'vig', 'fs')):
            raise RuntimeError('El archivo debe contener ref, vig y fs.')
        self.ref, self.vig = z['ref'].ravel().astype(complex), z['vig'].ravel().astype(complex)
        p['fs'] = float(z['fs'])
        if 'fc' in z:
            p['fc'] = float(z['fc'])
        p['Tint'] = min(p['Tint'], len(self.ref) / p['fs'])
        self.n = int(round(p['fs'] * p['Tint']))
        self.pos = 0

    def cuadro(self):
        if self.pos + self.n > len(self.ref):
            self.pos = 0
        s = slice(self.pos, self.pos + self.n)
        self.pos += self.n
        time.sleep(0.05)
        return self.ref[s], self.vig[s], dict(dron=False, dist=float('nan'), fd=float('nan'))

    def cerrar(self):
        pass


# ============================================================ hilo de proceso
class Trabajador(QtCore.QThread):
    cuadro_listo = QtCore.Signal(object)
    fallo = QtCore.Signal(str)

    def __init__(self, fuente, p, ventana):
        super().__init__(ventana)
        self.fuente, self.p, self.v = fuente, p, ventana
        self.seguir = True

    def run(self):
        try:
            while self.seguir:
                t0 = time.time()
                ref, vig, info = self.fuente.cuadro()
                r = rp.procesar(ref, vig, self.p, self.v.mascara)
                r['info'], r['ref'], r['vig'] = info, ref, vig
                r['t_cuadro'] = time.time() - t0
                self.cuadro_listo.emit(r)
        except Exception as e:                      # noqa: BLE001
            self.fallo.emit(f'{type(e).__name__}: {e}')
        finally:
            try:
                self.fuente.cerrar()
            except Exception:                       # noqa: BLE001
                pass


# ==================================================================== ventana
class Ventana(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Alerta de dron - radar pasivo LTE')
        self.resize(1320, 800)
        self.p = rp.parametros()
        self.hilo = None
        self.cal = None
        self.cal_firma = None
        self.firma = None
        self.calibrando = False
        self.cal_picos, self.cal_sumaT, self.cal_nT = [], None, 0
        self.mascara = None
        self.hist = [False] * self.p['N']
        self.alerta = False
        self.serie = np.full(300, np.nan)
        self.t_cuadro = 1.0
        self.ultimo = None
        self.sim_dron, self.sim_eco, self.sim_vel = False, -40.0, 8.0
        self._construir()
        self.anotar('App abierta')

    # ------------------------------------------------------------ interfaz
    def _construir(self):
        centro = QtWidgets.QWidget()
        self.setCentralWidget(centro)
        fila = QtWidgets.QHBoxLayout(centro)

        izq = QtWidgets.QVBoxLayout()
        panel = QtWidgets.QWidget()
        panel.setLayout(izq)
        panel.setFixedWidth(320)
        fila.addWidget(panel)
        form = QtWidgets.QFormLayout()
        izq.addLayout(form)

        def numero(valor, minimo, maximo, dec=1, paso=1.0):
            w = QtWidgets.QDoubleSpinBox()
            w.setDecimals(dec)
            w.setRange(minimo, maximo)
            w.setSingleStep(paso)
            w.setValue(valor)
            return w

        self.cbFuente = QtWidgets.QComboBox()
        self.cbFuente.addItems(FUENTES)
        self.sbFc = numero(self.p['fc'] / 1e6, 70, 6000, 2)
        self.cbFs = QtWidgets.QComboBox()
        self.cbFs.addItems(['3.84', '7.68', '15.36'])
        self.cbFs.setCurrentText('7.68')
        self.sbTint = numero(self.p['Tint'], 0.05, 1.0, 2, 0.05)
        self.sbGan = numero(self.p['ganancia'], 0, 76, 0)
        self.chDron = QtWidgets.QCheckBox()
        self.sbEco = numero(self.sim_eco, -70, -10, 0)
        self.sbVel = numero(self.sim_vel, 0, 25, 0)
        form.addRow('Fuente de datos', self.cbFuente)
        form.addRow('Frecuencia central (MHz)', self.sbFc)
        form.addRow('Muestreo (MHz)', self.cbFs)
        form.addRow('Integracion por cuadro (s)', self.sbTint)
        form.addRow('Ganancia USRP (dB)', self.sbGan)
        form.addRow('Simulacion: dron presente', self.chDron)
        form.addRow('Simulacion: eco / ruido (dB)', self.sbEco)
        form.addRow('Simulacion: velocidad (m/s)', self.sbVel)
        self.chDron.toggled.connect(lambda v: setattr(self, 'sim_dron', bool(v)))
        self.sbEco.valueChanged.connect(lambda v: setattr(self, 'sim_eco', float(v)))
        self.sbVel.valueChanged.connect(lambda v: setattr(self, 'sim_vel', float(v)))

        self.btIniciar = QtWidgets.QPushButton('Iniciar')
        self.btIniciar.setStyleSheet('font-weight: bold; padding: 6px;')
        self.btIniciar.clicked.connect(self.al_iniciar)
        izq.addWidget(self.btIniciar)

        form2 = QtWidgets.QFormLayout()
        izq.addLayout(form2)
        self.sbNcal = QtWidgets.QSpinBox()
        self.sbNcal.setRange(15, 2000)
        self.sbNcal.setValue(45)
        self.sbFA = numero(1.0, 0.001, 1000, 3)
        form2.addRow('Cuadros de calibracion', self.sbNcal)
        form2.addRow('Falsas detecciones por hora', self.sbFA)
        self.btCal = QtWidgets.QPushButton('Calibrar (sin dron en el cielo)')
        self.btCal.clicked.connect(self.al_calibrar)
        izq.addWidget(self.btCal)

        self.lbEstado = QtWidgets.QLabel('SIN CALIBRAR')
        self.lbEstado.setAlignment(QtCore.Qt.AlignCenter)
        self.lbEstado.setMinimumHeight(60)
        izq.addWidget(self.lbEstado)
        self._estado('SIN CALIBRAR', '#888888')

        self.lbDatos = QtWidgets.QLabel('Detenido.')
        self.lbDatos.setFont(QtGui.QFontDatabase.systemFont(QtGui.QFontDatabase.FixedFont))
        self.lbDatos.setAlignment(QtCore.Qt.AlignTop)
        self.lbDatos.setWordWrap(True)
        izq.addWidget(self.lbDatos, 1)

        bt = QtWidgets.QPushButton('Guardar registro de eventos (.csv)')
        bt.clicked.connect(self.al_guardar_log)
        izq.addWidget(bt)
        bt = QtWidgets.QPushButton('Guardar ultimo cuadro (.npz)')
        bt.clicked.connect(self.al_guardar_cuadro)
        izq.addWidget(bt)

        der = QtWidgets.QVBoxLayout()
        fila.addLayout(der, 1)
        pg.setConfigOptions(antialias=True)

        self.grMapa = pg.PlotWidget()
        self.grMapa.setTitle('Mapa distancia-Doppler   (o = pico detectado,  + = posicion real en simulacion)')
        self.grMapa.setLabel('bottom', 'Distancia biestatica: camino torre-dron-receptor menos camino directo (m)')
        self.grMapa.setLabel('left', 'Doppler (Hz)')
        self.img = pg.ImageItem()
        try:
            mapa_color = pg.colormap.get('turbo')
        except Exception:                           # noqa: BLE001
            mapa_color = pg.colormap.get('viridis')
        self.img.setColorMap(mapa_color)
        self.grMapa.addItem(self.img)
        self.barra = pg.ColorBarItem(values=(0, 25), colorMap=mapa_color, label='dB sobre el piso de ruido',
                                     interactive=False)
        self.barra.setImageItem(self.img, insert_in=self.grMapa.getPlotItem())
        self.ptDet = pg.ScatterPlotItem(size=22, symbol='o', pen=pg.mkPen('w', width=2.5), brush=None)
        self.ptReal = pg.ScatterPlotItem(size=10, symbol='+', pen=pg.mkPen('w', width=1.5), brush='w')
        self.grMapa.addItem(self.ptDet)
        self.grMapa.addItem(self.ptReal)
        der.addWidget(self.grMapa, 30)

        self.grSerie = pg.PlotWidget()
        self.grSerie.setLabel('left', 'Pico / ruido local (dB)')
        self.grSerie.setLabel('bottom', 'Cuadros (el mas reciente a la derecha)')
        self.grSerie.showGrid(x=True, y=True, alpha=0.3)
        self.grSerie.setYRange(5, 30)
        self.grSerie.addLegend(offset=(10, 5))
        self.grSerie.setXRange(0, len(self.serie))
        self.curva = self.grSerie.plot([], [], pen=pg.mkPen('#4aa3ff', width=1.5), symbol='o',
                                       symbolSize=4, symbolBrush='#4aa3ff', name='Pico del mapa')
        self.lineaUmbral = pg.InfiniteLine(angle=0, pen=pg.mkPen('r', width=2, style=QtCore.Qt.DashLine))
        self.lineaUmbral.setVisible(False)
        self.grSerie.addItem(self.lineaUmbral)
        self.grSerie.plot([], pen=pg.mkPen('r', width=2, style=QtCore.Qt.DashLine), name='Umbral calibrado')
        der.addWidget(self.grSerie, 14)

        self.tabla = QtWidgets.QTableWidget(0, 5)
        self.tabla.setHorizontalHeaderLabels(['Hora', 'Evento', 'Distancia (m)', 'Doppler (Hz)', 'Nivel (dB)'])
        self.tabla.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tabla.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tabla.verticalHeader().setVisible(False)
        der.addWidget(self.tabla, 11)

    def _estado(self, texto, color):
        self.lbEstado.setText(texto)
        self.lbEstado.setStyleSheet(f'font-size: 22px; font-weight: bold; color: white; '
                                    f'background: {color}; border-radius: 8px;')

    def _habilitar(self, si):
        for w in (self.cbFuente, self.sbFc, self.cbFs, self.sbTint, self.sbGan):
            w.setEnabled(si)

    # ----------------------------------------------------------- arranque
    def al_iniciar(self):
        if self.hilo is not None:
            self.hilo.seguir = False        # el hilo termina tras el cuadro actual
            self.btIniciar.setEnabled(False)
            return
        p = self.p
        p['fc'] = self.sbFc.value() * 1e6
        p['fs'] = float(self.cbFs.currentText()) * 1e6
        p['Tint'] = self.sbTint.value()
        p['ganancia'] = self.sbGan.value()
        nombre = self.cbFuente.currentText()
        try:
            clase = {FUENTES[0]: FuenteSimulacion, FUENTES[1]: FuenteUSRP, FUENTES[2]: FuenteArchivo}[nombre]
            fuente = clase(p, self)
        except Exception as e:                      # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, 'No se pudo iniciar', str(e))
            return
        self.firma = (p['fc'], p['fs'], p['Tint'], nombre)
        if self.cal is not None and self.firma != self.cal_firma:
            self.cal, self.mascara = None, None
            self.anotar('Parametros cambiados: calibracion anulada')
        self.hist = [False] * p['N']
        self.hilo = Trabajador(fuente, dict(p), self)
        self.hilo.cuadro_listo.connect(self.al_cuadro)
        self.hilo.fallo.connect(self.al_fallo)
        self.hilo.finished.connect(self.al_terminar)
        self.btIniciar.setText('Detener')
        self._habilitar(False)
        self.anotar('Inicio: ' + nombre)
        self.hilo.start()

    def al_fallo(self, mensaje):
        self.anotar('Error: ' + mensaje)
        QtWidgets.QMessageBox.warning(self, 'Error durante la adquisicion o el procesamiento', mensaje)

    def al_terminar(self):
        self.hilo = None
        self.calibrando = False
        self.btIniciar.setText('Iniciar')
        self.btIniciar.setEnabled(True)
        self.btCal.setText('Calibrar (sin dron en el cielo)')
        self._habilitar(True)
        self.anotar('Detenido')

    # --------------------------------------------------------- calibracion
    def al_calibrar(self):
        if self.hilo is None:
            QtWidgets.QMessageBox.information(self, 'Calibracion',
                                              'Pulsa primero Iniciar y luego Calibrar, con el cielo sin dron.')
            return
        self.calibrando = True
        self.cal, self.mascara = None, None
        self.cal_picos, self.cal_sumaT, self.cal_nT = [], None, 0
        self.alerta = False
        self.hist = [False] * self.p['N']
        self.anotar('Calibracion iniciada')

    def _calibrar(self, r):
        # Fase 1 (primer tercio): enmascarar celdas que destacan siempre
        # (interferencias fijas). Fase 2: estadistica del pico y umbral.
        total = self.sbNcal.value()
        n1 = -(-total // 3)
        if self.cal_nT < n1:
            if self.cal_sumaT is None or self.cal_sumaT.shape != r['T'].shape:
                self.cal_sumaT, self.cal_nT = np.zeros_like(r['T']), 0
            self.cal_sumaT += r['T']
            self.cal_nT += 1
            if self.cal_nT == n1:
                self.mascara = (self.cal_sumaT / n1) < 4      # media > 6 dB = celda sucia
        elif r['enmascarado']:
            self.cal_picos.append(r['pico_lin'])
        hechos = self.cal_nT + len(self.cal_picos)
        self.btCal.setText(f'Calibrando... {hechos} / {total}')
        if hechos >= total:
            pfa = min(0.5, self.sbFA.value() * self.t_cuadro / 3600)
            self.cal = rp.calibrar(self.cal_picos, pfa)
            self.cal_firma = self.firma
            self.calibrando = False
            self.btCal.setText('Calibrar (sin dron en el cielo)')
            self.anotar(f"Calibrado: umbral {self.cal['umbral_dB']:.1f} dB, "
                        f"{int((~self.mascara).sum())} celdas enmascaradas", nivel=self.cal['umbral_dB'])

    # ------------------------------------------------------------ por cuadro
    def al_cuadro(self, r):
        if self.hilo is None:
            return
        r['enmascarado'] = self.mascara is not None
        self.t_cuadro = 0.8 * self.t_cuadro + 0.2 * r['t_cuadro']
        self.ultimo = r
        if self.calibrando:
            self._calibrar(r)
        elif self.cal is not None:
            det = r['pico_lin'] > self.cal['umbral']
            self.hist = self.hist[1:] + [det]
            ahora = sum(self.hist) >= self.p['M']
            if ahora and not self.alerta:
                self.anotar('ALERTA: posible dron', r['pico_dist'], r['pico_fd'], r['pico_dB'])
                QtWidgets.QApplication.beep()
            elif not ahora and self.alerta:
                self.anotar('Fin de la alerta')
            self.alerta = ahora
        self._pintar(r)

    def _pintar(self, r):
        dist, dop = r['dist'], r['dop']
        dx, dy = dist[1] - dist[0], dop[1] - dop[0]
        self.img.setImage(r['mapa_dB'].T, levels=(0, 25), autoLevels=False)
        self.img.setRect(QtCore.QRectF(dist[0] - dx / 2, dop[0] - dy / 2, dx * len(dist), dy * len(dop)))
        calibrado = self.cal is not None
        if calibrado and r['pico_lin'] > self.cal['umbral']:
            self.ptDet.setData([r['pico_dist']], [r['pico_fd']])
        else:
            self.ptDet.setData([], [])
        info = r['info']
        if info['dron']:
            self.ptReal.setData([info['dist']], [info['fd']])
        else:
            self.ptReal.setData([], [])

        self.serie = np.r_[self.serie[1:], r['pico_dB']]
        ok = np.isfinite(self.serie)
        self.curva.setData(np.flatnonzero(ok), self.serie[ok])
        self.lineaUmbral.setVisible(calibrado)
        if calibrado:
            self.lineaUmbral.setValue(self.cal['umbral_dB'])
            umbral = f"{self.cal['umbral_dB']:.1f} dB"
        else:
            umbral = 'sin calibrar'

        if self.calibrando:
            self._estado('CALIBRANDO', '#c79a00')
        elif not calibrado:
            self._estado('SIN CALIBRAR', '#888888')
        elif self.alerta:
            self._estado('ALERTA: DRON', '#d40000')
        else:
            self._estado('DESPEJADO', '#1a9a1a')

        txt = (f"Cancelacion directa: {r['canc_dB']:5.1f} dB\n"
               f"Residuo (ruido):     {r['pot_res_dBFS']:5.1f} dBFS\n"
               f"Pico: {r['pico_dB']:4.1f} dB  {r['pico_dist']:4.0f} m  {r['pico_fd']:+4.0f} Hz\n"
               f"Umbral: {umbral}\n"
               f"Micro-Doppler: {r['micro_dB']:4.1f} dB\n"
               f"Tiempo por cuadro: {self.t_cuadro:.2f} s")
        if r['saturacion'] > 1e-4:
            txt += f"\nSATURACION {100 * r['saturacion']:.2f} %: baja la ganancia"
        self.lbDatos.setText(txt)

    # ------------------------------------------------------------- registro
    def anotar(self, evento, dist=None, fd=None, nivel=None):
        celdas = [datetime.datetime.now().strftime('%H:%M:%S'), evento,
                  '' if dist is None else f'{dist:.0f}',
                  '' if fd is None else f'{fd:+.0f}',
                  '' if nivel is None else f'{nivel:.1f}']
        self.tabla.insertRow(0)
        for k, c in enumerate(celdas):
            self.tabla.setItem(0, k, QtWidgets.QTableWidgetItem(c))

    def eventos(self):
        """Registro en orden cronologico, como lista de filas de texto."""
        t = self.tabla
        return [[t.item(i, k).text() for k in range(5)] for i in range(t.rowCount() - 1, -1, -1)]

    def al_guardar_log(self):
        nombre = datetime.datetime.now().strftime('eventos_%Y%m%d_%H%M%S.csv')
        ruta, _ = QtWidgets.QFileDialog.getSaveFileName(self, 'Guardar registro', nombre, '*.csv')
        if ruta:
            self.guardar_log(ruta)

    def guardar_log(self, ruta):
        import csv
        with open(ruta, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['Hora', 'Evento', 'Distancia_m', 'Doppler_Hz', 'Nivel_dB'])
            w.writerows(self.eventos())

    def al_guardar_cuadro(self):
        if self.ultimo is None:
            QtWidgets.QMessageBox.information(self, 'Guardar cuadro', 'Todavia no hay ningun cuadro capturado.')
            return
        nombre = datetime.datetime.now().strftime('cuadro_%Y%m%d_%H%M%S.npz')
        ruta, _ = QtWidgets.QFileDialog.getSaveFileName(self, 'Guardar cuadro', nombre, '*.npz')
        if ruta:
            self.guardar_cuadro(ruta)

    def guardar_cuadro(self, ruta):
        u = self.ultimo
        np.savez(ruta, ref=u['ref'].astype(np.complex64), vig=u['vig'].astype(np.complex64),
                 fs=self.p['fs'], fc=self.p['fc'])

    def closeEvent(self, ev):
        if self.hilo is not None:
            self.hilo.seguir = False
            self.hilo.wait(5000)
        ev.accept()


# ================================================================ autoprueba
def autoprueba(app, v):
    """Iniciar -> calibrar 15 cuadros sin dron -> activar el dron -> esperar la
    alerta -> guardar captura, registro y un cuadro -> detener y salir."""
    estado = {'fase': 0, 't': time.time()}
    v.sbNcal.setValue(15)
    v.btIniciar.click()

    def paso():
        f = estado['fase']
        if time.time() - estado['t'] > 180:
            print('AUTOPRUEBA: FALLO por tiempo agotado en la fase', f)
            app.exit(1)
        elif f == 0 and v.ultimo is not None:
            v.btCal.click()
            estado['fase'] = 1
        elif f == 1 and v.cal is not None:
            v.chDron.setChecked(True)
            estado['fase'] = 2
        elif f == 2 and v.alerta:
            v.grab().save('captura_gui.png')
            v.guardar_log('autoprueba_eventos.csv')
            v.guardar_cuadro('autoprueba_cuadro.npz')
            v.btIniciar.click()
            estado['fase'] = 3
        elif f == 3 and v.hilo is None:
            for fila in v.eventos():
                print(' | '.join(fila))
            z = np.load('autoprueba_cuadro.npz')
            print('cuadro guardado:', z['ref'].shape, float(z['fs']))
            print(v.lbDatos.text())
            print('AUTOPRUEBA: OK')
            app.exit(0)

    reloj = QtCore.QTimer(v)
    reloj.timeout.connect(paso)
    reloj.start(200)


def main():
    app = QtWidgets.QApplication(sys.argv)
    v = Ventana()
    v.show()
    if '--autoprueba' in sys.argv:
        autoprueba(app, v)
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
