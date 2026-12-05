"""RADAR PASIVO LTE - Vigilancia de drones (PySide6 + pyqtgraph).

    conda activate radar-pae
    cd gui-alerta-dron-python
    python alerta_dron.py                      # abre la app
    python alerta_dron.py capturas/ARCHIVO.npz # abre la app reproduciendo esa grabacion
    python alerta_dron.py --autoprueba         # prueba automatica en simulacion y sale

Pasos:
 1. Elegir la fuente: Simulacion, USRP-2901 o Grabacion (.npz de campo.py).
 2. Iniciar. Con la zona SIN blancos en movimiento, pulsar Calibrar (8 s).
 3. La app avisa cuando un detector supera su umbral en 3 de 5 cuadros:
    - Integrado: perfil Doppler de la celda 0 (< 78 m) promediado ~1 s
      (lo que mejor funciono con las grabaciones de campo).
    - CFAR: mapa distancia-Doppler, cuadro a cuadro.

Procesamiento en radar_pasivo.py; fuentes en fuentes.py; panel de Claude en
asistente_claude.py.
"""
import csv
import datetime
import os
import subprocess
import sys
import tempfile
import time
import wave
import warnings

import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore, QtGui, QtWidgets

import radar_pasivo as rp
import fuentes as fu
from asistente_claude import PanelClaude

AQUI = os.path.dirname(os.path.abspath(__file__))
CAPTURAS = os.path.join(AQUI, 'capturas')
FUENTES = ['Simulacion (escena de campo)', 'USRP-2901 (en vivo)', 'Grabacion .npz']

# ------------------------------------------------------------------ colores
FONDO, PANEL, BORDE, TEXTO, TENUE = '#0d1117', '#161b22', '#30363d', '#e6edf3', '#8b949e'
VERDE, AMBAR, ROJO, GRIS, AZUL = '#238636', '#bb8009', '#da3633', '#484f58', '#2f81f7'

ESTILO = f"""
QWidget {{ background: {FONDO}; color: {TEXTO}; font-size: 13px; }}
QGroupBox {{ border: 1px solid {BORDE}; border-radius: 8px; margin-top: 14px; padding: 8px 6px 6px 6px;
            background: {PANEL}; font-weight: bold; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {TENUE}; }}
QGroupBox QWidget {{ background: {PANEL}; }}
QPushButton {{ background: #21262d; border: 1px solid {BORDE}; border-radius: 6px; padding: 6px 10px; }}
QPushButton:hover {{ background: #30363d; }}
QPushButton:disabled {{ color: #6e7681; }}
QPushButton#principal {{ background: {VERDE}; border-color: #2ea043; font-weight: bold; font-size: 14px; }}
QPushButton#principal[activo="true"] {{ background: {ROJO}; border-color: #f85149; }}
QPushButton#grabar[activo="true"] {{ background: {ROJO}; }}
QComboBox, QDoubleSpinBox, QSpinBox, QLineEdit, QPlainTextEdit {{ background: #0d1117; border: 1px solid {BORDE};
            border-radius: 5px; padding: 3px; }}
QTabWidget::pane {{ border: 1px solid {BORDE}; border-radius: 6px; }}
QTabBar::tab {{ background: {PANEL}; padding: 6px 14px; border: 1px solid {BORDE}; border-bottom: none;
            border-top-left-radius: 6px; border-top-right-radius: 6px; color: {TENUE}; }}
QTabBar::tab:selected {{ color: {TEXTO}; background: #21262d; }}
QTableWidget {{ background: {PANEL}; gridline-color: {BORDE}; }}
QHeaderView::section {{ background: #21262d; color: {TENUE}; border: none; padding: 4px; }}
QSlider::groove:horizontal {{ height: 6px; background: {BORDE}; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: {AZUL}; width: 14px; margin: -5px 0; border-radius: 7px; }}
QScrollArea {{ border: none; }}
QToolTip {{ background: #21262d; color: {TEXTO}; border: 1px solid {BORDE}; }}
"""


def sonido(tipo='alerta'):
    """Pitido por el parlante (paplay, como en campo.py); si no hay, el beep de Qt."""
    if os.environ.get('RADAR_SILENCIO'):
        return
    try:
        fs = 44100
        t = np.arange(int(0.15 * fs)) / fs
        if tipo == 'alerta':
            b = np.sin(2 * np.pi * 1400 * t)
            x = np.concatenate([b, np.zeros(int(0.08 * fs)), b, np.zeros(int(0.08 * fs)), b])
        else:
            x = np.sin(2 * np.pi * 600 * np.arange(int(0.4 * fs)) / fs)
        x = (0.8 * 32767 * x).astype(np.int16)
        ruta = os.path.join(tempfile.gettempdir(), f'radar_{tipo}.wav')
        if not os.path.exists(ruta):
            with wave.open(ruta, 'wb') as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(fs)
                w.writeframes(x.tobytes())
        subprocess.Popen(['paplay', ruta], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:                               # noqa: BLE001
        QtWidgets.QApplication.beep()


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
                try:
                    ref, vig, info = self.fuente.cuadro()
                except StopIteration:
                    break
                t1 = time.time()
                r = rp.procesar(ref.astype(complex), vig.astype(complex), self.p, self.v.mascara)
                r['info'] = info
                r['t_proceso'] = time.time() - t1
                r['t_cuadro'] = time.time() - t0
                if self.v.grabador is not None:
                    r['ref'], r['vig'] = ref, vig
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
    NCOL = 200            # columnas del espectrograma (200 x 0,2 s = 40 s)

    def __init__(self, archivo=None):
        super().__init__()
        self.setWindowTitle('Radar pasivo LTE - Vigilancia de drones')
        self.resize(1600, 940)
        self.p = rp.parametros()
        self.p['fs'] = 3.84e6                     # USB 2 del PC de campo: 3,84 MHz con 2 canales
        self.hilo = None
        self.fuente = None
        self.archivo = archivo
        self.grabador = None
        self.det = rp.DetectorIntegrado(K=5, ncel=1, fd_max=200.0)
        self.cal = None              # calibracion del CFAR (lejos)
        self.cal_seg = None          # umbral del detector integrado (cerca), en dB
        self.calibrando = False
        self.cal_picos, self.cal_niveles, self.cal_sumaT, self.cal_nT = [], [], None, 0
        self.mascara = None
        self.hist_cfar, self.hist_int = [], []
        self.alerta, self.alerta_tipo = False, ''
        self.ultimo = None
        self.t_cuadro = 0.2
        self.n_cuadros = 0
        self.dets = []               # (t, fd) de cuadros confirmados, para pintar el trazo
        self.wf = None
        self.wf_t = None
        self.serie = {k: np.full(200, np.nan) for k in ('seg', 'cfar')}
        self.serie_t = np.full(200, np.nan)
        self._construir()
        self.anotar('App abierta')
        if archivo:
            self.cbFuente.setCurrentIndex(2)
            self.lbArchivo.setText(os.path.basename(archivo))

    # ------------------------------------------------------------ interfaz
    def _construir(self):
        self.setStyleSheet(ESTILO)
        pg.setConfigOptions(antialias=True, background=PANEL, foreground=TENUE)
        centro = QtWidgets.QWidget()
        self.setCentralWidget(centro)
        raiz = QtWidgets.QVBoxLayout(centro)
        raiz.setContentsMargins(8, 8, 8, 8)
        raiz.setSpacing(8)
        raiz.addLayout(self._barra_superior())

        cuerpo = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        cuerpo.setHandleWidth(6)
        raiz.addWidget(cuerpo, 1)
        cuerpo.addWidget(self._panel_controles())
        cuerpo.addWidget(self._panel_graficas())
        cuerpo.addWidget(self._panel_derecho())
        cuerpo.setSizes([300, 900, 420])
        cuerpo.setStretchFactor(1, 1)

    def _barra_superior(self):
        fila = QtWidgets.QHBoxLayout()
        tit = QtWidgets.QVBoxLayout()
        a = QtWidgets.QLabel('RADAR PASIVO LTE')
        a.setStyleSheet('font-size: 22px; font-weight: 800; letter-spacing: 2px;')
        b = QtWidgets.QLabel('Vigilancia de drones con la señal de la torre celular  ·  USRP-2901, 2 canales coherentes')
        b.setStyleSheet(f'color: {TENUE}; font-size: 12px;')
        tit.addWidget(a)
        tit.addWidget(b)
        fila.addLayout(tit)
        fila.addStretch(1)
        self.chips = {}
        for clave, nombre in (('fuente', 'Fuente'), ('fc', 'Frecuencia'), ('canc', 'Cancelación'),
                              ('vel', 'Velocidad'), ('ritmo', 'Cuadro')):
            caja = QtWidgets.QFrame()
            caja.setStyleSheet(f'QFrame {{ background: {PANEL}; border: 1px solid {BORDE}; border-radius: 8px; }}'
                               'QLabel { border: none; background: transparent; }')
            v = QtWidgets.QVBoxLayout(caja)
            v.setContentsMargins(10, 4, 10, 4)
            v.setSpacing(0)
            n = QtWidgets.QLabel(nombre)
            n.setStyleSheet(f'color: {TENUE}; font-size: 10px;')
            val = QtWidgets.QLabel('—')
            val.setStyleSheet('font-size: 15px; font-weight: bold;')
            v.addWidget(n)
            v.addWidget(val)
            fila.addWidget(caja)
            self.chips[clave] = val
        self.lbEstado = QtWidgets.QLabel()
        self.lbEstado.setAlignment(QtCore.Qt.AlignCenter)
        self.lbEstado.setMinimumSize(360, 66)
        fila.addWidget(self.lbEstado)
        self._estado('DETENIDO', GRIS, 'Elige una fuente y pulsa Iniciar')
        return fila

    def _grupo(self, titulo):
        g = QtWidgets.QGroupBox(titulo)
        f = QtWidgets.QFormLayout(g)
        f.setLabelAlignment(QtCore.Qt.AlignLeft)
        f.setContentsMargins(6, 10, 6, 6)
        return g, f

    @staticmethod
    def _numero(valor, minimo, maximo, dec=1, paso=1.0, sufijo=''):
        w = QtWidgets.QDoubleSpinBox()
        w.setDecimals(dec)
        w.setRange(minimo, maximo)
        w.setSingleStep(paso)
        w.setValue(valor)
        if sufijo:
            w.setSuffix(' ' + sufijo)
        return w

    def _panel_controles(self):
        cont = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(cont)
        lay.setContentsMargins(0, 0, 4, 0)

        g, f = self._grupo('Fuente de datos')
        self.cbFuente = QtWidgets.QComboBox()
        self.cbFuente.addItems(FUENTES)
        self.cbFuente.currentIndexChanged.connect(self._cambio_fuente)
        f.addRow(self.cbFuente)
        self.btArchivo = QtWidgets.QPushButton('Elegir grabación…')
        self.btArchivo.clicked.connect(self.elegir_archivo)
        self.lbArchivo = QtWidgets.QLabel('(ninguna)')
        self.lbArchivo.setStyleSheet(f'color: {TENUE}; font-size: 11px;')
        self.lbArchivo.setWordWrap(True)
        f.addRow(self.btArchivo)
        f.addRow(self.lbArchivo)
        self.sbFc = self._numero(self.p['fc'] / 1e6, 70, 6000, 2, 0.5, 'MHz')
        self.cbFs = QtWidgets.QComboBox()
        self.cbFs.addItems(['3.84', '7.68'])
        self.sbGan = self._numero(self.p['ganancia'], 0, 76, 0, 1, 'dB')
        f.addRow('Frecuencia', self.sbFc)
        f.addRow('Muestreo (MHz)', self.cbFs)
        f.addRow('Ganancia USRP', self.sbGan)
        lay.addWidget(g)

        self.btIniciar = QtWidgets.QPushButton('▶  Iniciar')
        self.btIniciar.setObjectName('principal')
        self.btIniciar.setMinimumHeight(40)
        self.btIniciar.clicked.connect(self.al_iniciar)
        lay.addWidget(self.btIniciar)
        self.btCal = QtWidgets.QPushButton('Calibrar  (sin nada moviéndose)')
        self.btCal.setToolTip('Mide 8 s de "zona vacía" y fija los umbrales de alerta.')
        self.btCal.clicked.connect(self.al_calibrar)
        lay.addWidget(self.btCal)

        self.gSim, f = self._grupo('Escena simulada')
        self.chPersona = QtWidgets.QCheckBox('Persona trotando a 5-10 m')
        self.chDron = QtWidgets.QCheckBox('Dron (15-75 m, 8 m/s)')
        self.chViento = QtWidgets.QCheckBox('Viento en las ramas')
        self.chViento.setChecked(True)
        self.sbEcoDron = self._numero(-41, -70, -20, 0, 1, 'dB')
        self.sbEcoDron.setToolTip('Potencia del eco del dron respecto al ruido por muestra')
        for w in (self.chPersona, self.chDron, self.chViento):
            f.addRow(w)
            w.toggled.connect(self._sim_cambio)
        f.addRow('Eco del dron', self.sbEcoDron)
        self.sbEcoDron.valueChanged.connect(self._sim_cambio)
        lay.addWidget(self.gSim)

        g, f = self._grupo('Detector')
        self.sbClutter = self._numero(15, 5, 150, 0, 5, 'Hz')
        self.sbClutter.setToolTip('Se ignora |Doppler| menor que esto: viento, ramas, cosas quietas.')
        self.sbInteg = self._numero(1.0, 0.2, 3.0, 1, 0.2, 's')
        self.sbInteg.setToolTip('Tiempo que se promedia el espectrograma antes de decidir.')
        self.chPeine = QtWidgets.QCheckBox('Filtrar líneas LTE (±100, ±200 Hz…)')
        self.chPeine.setChecked(True)
        self.chPeine.setToolTip('LTE repite su estructura cada 10 ms: crea líneas falsas cada 100 Hz.\n'
                                'En campo, este filtro bajó las falsas alarmas de ~50 % a 0 %.')
        f.addRow('Ignorar clutter ±', self.sbClutter)
        f.addRow('Integración', self.sbInteg)
        f.addRow(self.chPeine)
        for w in (self.sbClutter, self.sbInteg):
            w.valueChanged.connect(self._detector_cambio)
        self.chPeine.toggled.connect(self._detector_cambio)
        self.lbUmbrales = QtWidgets.QLabel('Umbrales: sin calibrar')
        self.lbUmbrales.setStyleSheet(f'color: {TENUE}; font-size: 11px;')
        f.addRow(self.lbUmbrales)
        lay.addWidget(g)

        g, f = self._grupo('Registro')
        self.btGrabar = QtWidgets.QPushButton('●  Grabar señal')
        self.btGrabar.setObjectName('grabar')
        self.btGrabar.setToolTip('Guarda ref y vig en capturas/ (formato de campo.py), máximo 60 s.')
        self.btGrabar.clicked.connect(self.al_grabar)
        bt2 = QtWidgets.QPushButton('Captura de pantalla')
        bt2.clicked.connect(self.al_captura_pantalla)
        bt3 = QtWidgets.QPushButton('Guardar eventos (.csv)')
        bt3.clicked.connect(self.al_guardar_log)
        f.addRow(self.btGrabar)
        f.addRow(bt2)
        f.addRow(bt3)
        lay.addWidget(g)

        self.lbDatos = QtWidgets.QLabel('')
        self.lbDatos.setFont(QtGui.QFontDatabase.systemFont(QtGui.QFontDatabase.FixedFont))
        self.lbDatos.setStyleSheet(f'color: {TENUE}; font-size: 11px;')
        self.lbDatos.setWordWrap(True)
        lay.addWidget(self.lbDatos)
        lay.addStretch(1)

        area = QtWidgets.QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(cont)
        area.setMinimumWidth(290)
        self._cambio_fuente(0)
        return area

    def _panel_graficas(self):
        cont = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(cont)
        lay.setContentsMargins(0, 0, 0, 0)
        try:
            cmap = pg.colormap.get('viridis')
        except Exception:                           # noqa: BLE001
            cmap = None

        # --- espectrograma Doppler-tiempo (protagonista)
        self.grWF = pg.PlotWidget()
        self.grWF.setTitle('<span style="font-size:13pt;color:#e6edf3">Espectrograma Doppler-tiempo '
                           '(zona cercana)</span>  <span style="color:#8b949e">— lo que se mueve deja un trazo fuera de la franja central</span>')
        self.grWF.setLabel('left', 'Doppler (Hz)   [+ se acerca  /  − se aleja]')
        self.grWF.setLabel('bottom', 'Tiempo (s)')
        self.imgWF = pg.ImageItem()
        if cmap:
            self.imgWF.setColorMap(cmap)
        self.grWF.addItem(self.imgWF)
        barra = pg.ColorBarItem(values=(0, 20), colorMap=cmap, label='dB sobre el piso', interactive=False)
        barra.setImageItem(self.imgWF, insert_in=self.grWF.getPlotItem())
        self.grWF.setYRange(-250, 250)
        self.ptTrazo = pg.ScatterPlotItem(size=9, symbol='o', pen=pg.mkPen('#ff4d4d', width=2), brush=None)
        self.grWF.addItem(self.ptTrazo)
        self.ptVerdad = pg.ScatterPlotItem(size=5, symbol='x', pen=pg.mkPen('w', width=1), brush='w')
        self.grWF.addItem(self.ptVerdad)
        self.bandaClutter = pg.LinearRegionItem(values=(-15, 15), orientation='horizontal', movable=False,
                                                brush=pg.mkBrush(255, 255, 255, 18), pen=pg.mkPen(None))
        self.grWF.addItem(self.bandaClutter)
        self.lineasProt = []
        lay.addWidget(self.grWF, 5)

        # --- barra de reproduccion
        self.barraRep = QtWidgets.QWidget()
        h = QtWidgets.QHBoxLayout(self.barraRep)
        h.setContentsMargins(4, 0, 4, 0)
        self.btPausa = QtWidgets.QPushButton('⏸')
        self.btPausa.setFixedWidth(40)
        self.btPausa.clicked.connect(self.al_pausa)
        self.slRep = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.slRep.sliderReleased.connect(lambda: self.fuente and self.fuente.ir_a(self.slRep.value() / 10))
        self.lbRep = QtWidgets.QLabel('0.0 / 0.0 s')
        self.chRapido = QtWidgets.QCheckBox('lo más rápido posible')
        self.chRapido.toggled.connect(lambda v: self.fuente is not None and hasattr(self.fuente, 'tiempo_real')
                                      and setattr(self.fuente, 'tiempo_real', not v))
        for w in (self.btPausa, self.slRep, self.lbRep, self.chRapido):
            h.addWidget(w, 1 if w is self.slRep else 0)
        self.barraRep.setVisible(False)
        lay.addWidget(self.barraRep)

        abajo = QtWidgets.QHBoxLayout()
        lay.addLayout(abajo, 3)
        # --- mapa distancia-Doppler
        self.grMapa = pg.PlotWidget()
        self.grMapa.setTitle('Mapa distancia-Doppler (último cuadro)')
        self.grMapa.setLabel('bottom', 'Distancia biestática (m)')
        self.grMapa.setLabel('left', 'Doppler (Hz)')
        self.imgMapa = pg.ImageItem()
        if cmap:
            self.imgMapa.setColorMap(cmap)
        self.grMapa.addItem(self.imgMapa)
        self.grMapa.setYRange(-400, 400)
        self.ptDet = pg.ScatterPlotItem(size=20, symbol='o', pen=pg.mkPen('#ff4d4d', width=2.5), brush=None)
        self.ptReal = pg.ScatterPlotItem(size=10, symbol='+', pen=pg.mkPen('w', width=1.5), brush='w')
        self.grMapa.addItem(self.ptDet)
        self.grMapa.addItem(self.ptReal)
        abajo.addWidget(self.grMapa, 1)

        # --- nivel de los detectores vs umbral
        self.grSerie = pg.PlotWidget()
        self.grSerie.setTitle('Nivel de los detectores')
        self.grSerie.setLabel('left', 'dB')
        self.grSerie.setLabel('bottom', 'Tiempo (s)')
        self.grSerie.showGrid(x=True, y=True, alpha=0.2)
        self.grSerie.addLegend(offset=(8, 4), labelTextSize='9pt')
        self.curvaSeg = self.grSerie.plot([], [], pen=pg.mkPen('#3fb950', width=2), name='Integrado ~1 s (espectrograma)')
        self.curvaCfar = self.grSerie.plot([], [], pen=pg.mkPen('#58a6ff', width=1.2), name='CFAR cuadro a cuadro (mapa)')
        self.umbSeg = pg.InfiniteLine(angle=0, pen=pg.mkPen('#3fb950', width=1.5, style=QtCore.Qt.DashLine))
        self.umbCfar = pg.InfiniteLine(angle=0, pen=pg.mkPen('#58a6ff', width=1.5, style=QtCore.Qt.DashLine))
        for u in (self.umbSeg, self.umbCfar):
            u.setVisible(False)
            self.grSerie.addItem(u)
        abajo.addWidget(self.grSerie, 1)
        return cont

    def _panel_derecho(self):
        tabs = QtWidgets.QTabWidget()
        self.claude = PanelClaude(contexto=self.estado_texto)
        tabs.addTab(self.claude, 'Asistente Claude')
        self.tabla = QtWidgets.QTableWidget(0, 4)
        self.tabla.setHorizontalHeaderLabels(['Hora', 'Evento', 'Doppler / dist.', 'Nivel'])
        self.tabla.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tabla.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tabla.verticalHeader().setVisible(False)
        tabs.addTab(self.tabla, 'Eventos')
        ayuda = QtWidgets.QTextBrowser()
        ayuda.setMarkdown(AYUDA)
        tabs.addTab(ayuda, '¿Cómo funciona?')
        tabs.setMinimumWidth(360)
        return tabs

    # --------------------------------------------------------- estado/alerta
    def _estado(self, texto, color, sub=''):
        self.lbEstado.setText(f'<div style="font-size:22px;font-weight:800;">{texto}</div>'
                              + (f'<div style="font-size:11px;">{sub}</div>' if sub else ''))
        self.lbEstado.setStyleSheet(f'color: white; background: {color}; border-radius: 10px; padding: 4px 12px;')

    def _cambio_fuente(self, i):
        sim, usrp, arch = i == 0, i == 1, i == 2
        self.btArchivo.setVisible(arch)
        self.lbArchivo.setVisible(arch)
        self.gSim.setVisible(sim)
        self.sbGan.setEnabled(usrp)
        self.sbFc.setEnabled(not arch)
        self.cbFs.setEnabled(not arch)

    def _sim_cambio(self, *_):
        if isinstance(self.fuente, fu.FuenteSimulacion):
            e = self.fuente.escena
            e.persona, e.dron, e.viento = (self.chPersona.isChecked(), self.chDron.isChecked(),
                                           self.chViento.isChecked())
            e.eco_dron = self.sbEcoDron.value()

    def _detector_cambio(self, *_):
        self.p['fd_min'] = self.sbClutter.value()
        self.det.K = max(1, int(round(self.sbInteg.value() / self.p['Tint'])))
        if self.hilo is not None:
            self.hilo.p['fd_min'] = self.p['fd_min']
        self.bandaClutter.setRegion((-self.sbClutter.value(), self.sbClutter.value()))
        self.p['fd_peine_ancho'] = 8.0 if self.chPeine.isChecked() else 0.0
        if self.hilo is not None:
            self.hilo.p['fd_peine_ancho'] = self.p['fd_peine_ancho']

    def elegir_archivo(self):
        ruta, _ = QtWidgets.QFileDialog.getOpenFileName(self, 'Grabación de campo (.npz con ref, vig, fs)',
                                                        CAPTURAS if os.path.isdir(CAPTURAS) else AQUI, '*.npz')
        if ruta:
            self.archivo = ruta
            self.lbArchivo.setText(os.path.basename(ruta))

    # ----------------------------------------------------------- arranque
    def al_iniciar(self):
        if self.hilo is not None:
            self.hilo.seguir = False
            if isinstance(self.fuente, fu.FuenteArchivo):
                self.fuente.pausa = False
            self.btIniciar.setEnabled(False)
            return
        p = self.p
        p['fc'] = self.sbFc.value() * 1e6
        p['fs'] = float(self.cbFs.currentText()) * 1e6
        p['ganancia'] = self.sbGan.value()
        i = self.cbFuente.currentIndex()
        try:
            if i == 0:
                fuente = fu.FuenteSimulacion(p)
            elif i == 1:
                fuente = fu.FuenteUSRP(p)
            else:
                if not self.archivo:
                    self.elegir_archivo()
                if not self.archivo:
                    return
                fuente = fu.FuenteArchivo(p, self.archivo)
                fuente.tiempo_real = not self.chRapido.isChecked()
        except Exception as e:                      # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, 'No se pudo iniciar', str(e))
            return
        self.fuente = fuente
        self._sim_cambio()
        self._detector_cambio()
        self.sbFc.setValue(p['fc'] / 1e6)
        self._reiniciar_vistas()
        self.hilo = Trabajador(fuente, dict(p), self)
        self.hilo.cuadro_listo.connect(self.al_cuadro)
        self.hilo.fallo.connect(self.al_fallo)
        self.hilo.finished.connect(self.al_terminar)
        self.btIniciar.setText('■  Detener')
        self.btIniciar.setProperty('activo', True)
        self.btIniciar.style().polish(self.btIniciar)
        for w in (self.cbFuente, self.sbFc, self.cbFs, self.sbGan, self.btArchivo):
            w.setEnabled(False)
        es_arch = isinstance(fuente, fu.FuenteArchivo)
        self.barraRep.setVisible(es_arch)
        if es_arch:
            self.slRep.setRange(0, int(fuente.duracion * 10))
            for t, nombre in fuente.protocolo:
                ln = pg.InfiniteLine(pos=t, angle=90, pen=pg.mkPen('#ff7b72', width=1.5, style=QtCore.Qt.DashLine),
                                     label=nombre, labelOpts={'position': 0.95, 'color': '#ff7b72'})
                self.grWF.addItem(ln)
                self.lineasProt.append(ln)
        self.chips['fuente'].setText(fuente.nombre)
        self.chips['fc'].setText(f"{p['fc'] / 1e6:.1f} MHz")
        self.anotar('Inicio: ' + fuente.nombre + (f' ({os.path.basename(self.archivo)})' if es_arch else ''))
        self.hilo.start()

    def _reiniciar_vistas(self):
        self.wf, self.wf_t = None, None
        self.dets = []
        self.det.reiniciar()
        self.det.ncel = 1 if self.p['fs'] < 5e6 else 2
        self.hist_int = []
        self.hist_cfar = []
        self.alerta = False
        for k in self.serie:
            self.serie[k][:] = np.nan
        self.serie_t[:] = np.nan
        for ln in self.lineasProt:
            self.grWF.removeItem(ln)
        self.lineasProt = []

    def al_fallo(self, mensaje):
        self.anotar('Error: ' + mensaje)
        QtWidgets.QMessageBox.warning(self, 'Error durante la adquisición o el procesamiento', mensaje)

    def al_terminar(self):
        self.hilo = None
        self.calibrando = False
        if self.grabador is not None:
            self.al_grabar()
        self.btIniciar.setText('▶  Iniciar')
        self.btIniciar.setProperty('activo', False)
        self.btIniciar.style().polish(self.btIniciar)
        self.btIniciar.setEnabled(True)
        self.btCal.setText('Calibrar  (sin nada moviéndose)')
        for w in (self.cbFuente, self.sbFc, self.cbFs, self.btArchivo):
            w.setEnabled(True)
        self._cambio_fuente(self.cbFuente.currentIndex())
        self._estado('DETENIDO', GRIS, 'Pulsa Iniciar')
        self.anotar('Detenido')

    def al_pausa(self):
        if isinstance(self.fuente, fu.FuenteArchivo):
            self.fuente.pausa = not self.fuente.pausa
            self.btPausa.setText('▶' if self.fuente.pausa else '⏸')

    # --------------------------------------------------------- calibracion
    def al_calibrar(self):
        if self.hilo is None:
            QtWidgets.QMessageBox.information(self, 'Calibrar',
                                              'Pulsa primero Iniciar y luego Calibrar, sin nada moviéndose cerca.')
            return
        self.calibrando = True
        self.cal, self.cal_seg, self.mascara = None, None, None
        self.cal_picos, self.cal_niveles, self.cal_sumaT, self.cal_nT = [], [], None, 0
        self.alerta = False
        self.hist_cfar, self.hist_int = [], []
        self.anotar('Calibración iniciada')

    def _calibrar(self, r, o):
        """40 cuadros (8 s) sin blancos. Los 10 primeros marcan las celdas del mapa
        que siempre destacan; el resto da la estadistica de los picos. Umbrales por
        ajuste de Gumbel (rp.calibrar), como en la validacion con grabaciones."""
        total, n1 = 40, 10
        if self.cal_nT < n1:
            if self.cal_sumaT is None or self.cal_sumaT.shape != r['T'].shape:
                self.cal_sumaT, self.cal_nT = np.zeros_like(r['T']), 0
            self.cal_sumaT += r['T']
            self.cal_nT += 1
            if self.cal_nT == n1:
                self.mascara = (self.cal_sumaT / n1) < 4      # celdas que siempre destacan
        else:
            self.cal_picos.append(r['pico_lin'])
        if o['lleno'] and o['pico_lin'] > 0:
            self.cal_niveles.append(o['pico_lin'])
        hechos = self.cal_nT + len(self.cal_picos)
        self.btCal.setText(f'Calibrando… {hechos} / {total}')
        if hechos >= total:
            pfa = min(0.5, 1.0 * self.p['Tint'] / 3600)      # ~1 falsa por hora y cuadro
            self.cal = rp.calibrar(self.cal_picos, pfa)
            if self.cal['umbral_dB'] < 13.0:
                self.cal['umbral_dB'], self.cal['umbral'] = 13.0, 10 ** 1.3
            ci = rp.calibrar(self.cal_niveles, 1e-3) if len(self.cal_niveles) > 5 else dict(umbral_dB=11.0)
            self.cal_seg = ci['umbral_dB']
            self.calibrando = False
            self.btCal.setText('Calibrar  (sin nada moviéndose)')
            self.lbUmbrales.setText(f"Umbrales: integrado {self.cal_seg:.1f} dB · CFAR {self.cal['umbral_dB']:.1f} dB")
            self.anotar(f"Calibrado: integrado {self.cal_seg:.1f} dB, CFAR {self.cal['umbral_dB']:.1f} dB, "
                        f"{int((~self.mascara).sum())} celdas enmascaradas")

    # ------------------------------------------------------------ por cuadro
    def al_cuadro(self, r):
        if self.hilo is None:
            return
        self.n_cuadros += 1
        self.t_cuadro = 0.8 * self.t_cuadro + 0.2 * r['t_cuadro']
        self.ultimo = r
        t = r['info'].get('t', self.n_cuadros * self.p['Tint'])
        o = self.det.actualizar(r, self.p)
        r['col'] = o['columna']
        r['seg'] = o
        if self.grabador is not None and 'ref' in r:
            self.grabador.agregar(r['ref'], r['vig'])
            if self.grabador.lleno:
                self.al_grabar()

        if self.calibrando:
            self._calibrar(r, o)
        sup_int = sup_cfar = False
        if self.cal is not None and not self.calibrando:
            sup_int = o['lleno'] and o['pico_dB'] > self.cal_seg
            sup_cfar = r['pico_lin'] > self.cal['umbral']
        N, M = self.p['N'], self.p['M']
        self.hist_int = (self.hist_int + [sup_int])[-N:]
        self.hist_cfar = (self.hist_cfar + [sup_cfar])[-N:]
        alarma = sum(a or b for a, b in zip(self.hist_int, self.hist_cfar)) >= M
        cerca = alarma and sum(self.hist_int) >= sum(self.hist_cfar)
        lejos = alarma and not cerca
        if sup_int:
            self.dets.append((t, o['pico_fd']))
        ahora = cerca or lejos
        if ahora and not self.alerta:
            if cerca:
                v = rp.velocidad(o['pico_fd'], self.p['fc'])
                self.anotar('ALERTA: blanco en movimiento (espectrograma)', f"{o['pico_fd']:+.0f} Hz · {abs(v):.1f} m/s",
                            o['pico_dB'])
            else:
                self.anotar('ALERTA: blanco en movimiento (mapa CFAR)', f"{r['pico_fd']:+.0f} Hz · {r['pico_dist']:.0f} m",
                            r['pico_dB'])
            sonido('alerta')
        elif not ahora and self.alerta:
            self.anotar('Fin de la alerta')
        self.alerta = ahora
        self.alerta_tipo = 'cerca' if cerca else ('lejos' if lejos else '')
        self._pintar(r, t)

    def _pintar(self, r, t):
        dop, dist = r['dop'], r['dist']
        dy = dop[1] - dop[0]
        o = r['seg']
        # --- espectrograma
        col = r['col']
        if self.wf is None or self.wf.shape[1] != len(col):
            self.wf = np.full((self.NCOL, len(col)), np.nan)
            self.wf_t = np.full(self.NCOL, np.nan)
        self.wf = np.roll(self.wf, -1, 0)
        self.wf_t = np.roll(self.wf_t, -1)
        self.wf[-1], self.wf_t[-1] = col, t
        T = self.p['Tint']
        t0 = t - (self.NCOL - 1) * T
        img = np.nan_to_num(self.wf, nan=-5.0)
        self.imgWF.setImage(img, levels=(0, 20), autoLevels=False)
        self.imgWF.setRect(QtCore.QRectF(t0 - T / 2, dop[0] - dy / 2, T * self.NCOL, dy * len(dop)))
        self.grWF.setXRange(t0, t + T, padding=0)
        self.dets = [d for d in self.dets if d[0] >= t0]
        if self.dets:
            a = np.array(self.dets)
            self.ptTrazo.setData(a[:, 0], a[:, 1])
        else:
            self.ptTrazo.setData([], [])
        info = r['info']
        # --- mapa
        self.imgMapa.setImage(r['mapa_dB'].T, levels=(0, 25), autoLevels=False)
        dx = dist[1] - dist[0]
        self.imgMapa.setRect(QtCore.QRectF(dist[0] - dx / 2, dop[0] - dy / 2, dx * len(dist), dy * len(dop)))
        if self.alerta_tipo == 'lejos':
            self.ptDet.setData([r['pico_dist']], [r['pico_fd']])
        else:
            self.ptDet.setData([], [])
        if info.get('dron') and np.isfinite(info.get('dist', np.nan)):
            self.ptReal.setData([info['dist']], [info['fd']])
        else:
            self.ptReal.setData([], [])
        # --- series
        self.serie_t = np.r_[self.serie_t[1:], t]
        self.serie['seg'] = np.r_[self.serie['seg'][1:], o['pico_dB']]
        self.serie['cfar'] = np.r_[self.serie['cfar'][1:], r['pico_dB']]
        ok = np.isfinite(self.serie_t)
        self.curvaSeg.setData(self.serie_t[ok], self.serie['seg'][ok])
        self.curvaCfar.setData(self.serie_t[ok], self.serie['cfar'][ok])
        self.umbSeg.setVisible(self.cal_seg is not None)
        self.umbCfar.setVisible(self.cal is not None)
        if self.cal_seg is not None:
            self.umbSeg.setValue(self.cal_seg)
        if self.cal is not None:
            self.umbCfar.setValue(self.cal['umbral_dB'])
        # --- barra superior
        v = rp.velocidad(o['pico_fd'], self.p['fc']) if np.isfinite(o['pico_fd']) else np.nan
        self.chips['canc'].setText(f"{r['canc_dB']:.1f} dB")
        self.chips['ritmo'].setText(f"{r['t_proceso']:.2f} s / {self.p['Tint']:.1f} s")
        self.chips['vel'].setText(f'{abs(v):.1f} m/s' if self.alerta_tipo == 'cerca' else '—')
        if self.calibrando:
            self._estado('CALIBRANDO', AMBAR, 'Que nada se mueva frente a la antena de vigilancia')
        elif self.cal is None:
            self._estado('SIN CALIBRAR', GRIS, 'Pulsa Calibrar con la zona vacía')
        elif self.alerta_tipo == 'cerca':
            tipo = 'rápido: posible dron' if abs(v) > 6 else 'velocidad de persona'
            sentido = 'se acerca' if v > 0 else 'se aleja'
            self._estado('⚠ ALERTA: BLANCO EN MOVIMIENTO', ROJO,
                         f'{abs(v):.1f} m/s, {sentido} ({tipo}) · Doppler {o["pico_fd"]:+.0f} Hz · zona cercana')
        elif self.alerta_tipo == 'lejos':
            self._estado('⚠ ALERTA: BLANCO EN MOVIMIENTO', ROJO,
                         f"a {r['pico_dist']:.0f} m (biestática) · Doppler {r['pico_fd']:+.0f} Hz")
        else:
            self._estado('DESPEJADO', VERDE, 'Vigilando…')
        if isinstance(self.fuente, fu.FuenteArchivo):
            if not self.slRep.isSliderDown():
                self.slRep.setValue(int(t * 10))
            self.lbRep.setText(f'{t:5.1f} / {self.fuente.duracion:.1f} s')
        txt = (f"Señal directa cancelada: {r['canc_dB']:5.1f} dB\n"
               f"Residuo: {r['pot_res_dBFS']:6.1f} dBFS\n"
               f"Integrado: {o['pico_dB']:4.1f} dB en {o['pico_fd']:+4.0f} Hz\n"
               f"CFAR: pico {r['pico_dB']:4.1f} dB, {r['pico_dist']:4.0f} m, {r['pico_fd']:+4.0f} Hz")
        if r['saturacion'] > 1e-4:
            txt += f"\n⚠ SATURACIÓN {100 * r['saturacion']:.2f} %: baja la ganancia"
        if self.grabador is not None:
            txt += f'\n● Grabando: {self.grabador.segundos:.0f} s'
        self.lbDatos.setText(txt)

    # ------------------------------------------------------------- estado para Claude
    def estado_texto(self):
        r = self.ultimo
        lin = [f"Fuente: {self.fuente.nombre if self.fuente else 'ninguna'}"
               + (f" ({os.path.basename(self.archivo)})" if isinstance(self.fuente, fu.FuenteArchivo) else '')
               + (', en marcha' if self.hilo else ', detenida'),
               f"fc {self.p['fc'] / 1e6:.1f} MHz, fs {self.p['fs'] / 1e6:.2f} MHz, cuadro {self.p['Tint']} s, "
               f"ganancia {self.p['ganancia']:.0f} dB",
               f"Detector integrado: ignora |fd|<{self.p['fd_min']:.0f} Hz, integra {self.det.K} cuadros, celdas {self.det.ncel}, "
               f"filtro lineas LTE {'si' if self.p['fd_peine_ancho'] > 0 else 'no'}",
               'Calibracion: ' + ('no' if self.cal is None else
                                  f"umbral integrado {self.cal_seg:.1f} dB, CFAR {self.cal['umbral_dB']:.1f} dB")]
        if r is not None:
            o = r['seg']
            lin += [f"Ultimo cuadro (t={r['info'].get('t', 0):.1f} s): cancelacion {r['canc_dB']:.1f} dB, "
                    f"residuo {r['pot_res_dBFS']:.1f} dBFS, saturacion {100 * r['saturacion']:.2f} %",
                    f"Detector integrado: pico {o['pico_dB']:.1f} dB sobre la mediana en {o['pico_fd']:+.0f} Hz",
                    f"CFAR del mapa: pico {r['pico_dB']:.1f} dB en {r['pico_dist']:.0f} m / {r['pico_fd']:+.0f} Hz",
                    f"Estado: {'ALERTA ' + self.alerta_tipo if self.alerta else 'sin alerta'}"]
            if isinstance(self.fuente, fu.FuenteSimulacion):
                e = self.fuente.escena
                lin.append(f'(Simulacion: persona={e.persona}, dron={e.dron}, viento={e.viento})')
        ev = self.eventos()[-8:]
        if ev:
            lin.append('Ultimos eventos: ' + ' | '.join(f'{h} {e} {d}' for h, e, d, _ in ev))
        return '\n'.join(lin)

    # ------------------------------------------------------------- registro
    def anotar(self, evento, detalle='', nivel=None):
        celdas = [datetime.datetime.now().strftime('%H:%M:%S'), evento, detalle,
                  '' if nivel is None else f'{nivel:.1f} dB']
        self.tabla.insertRow(0)
        for k, c in enumerate(celdas):
            it = QtWidgets.QTableWidgetItem(c)
            if evento.startswith('ALERTA'):
                it.setForeground(QtGui.QColor('#ff7b72'))
            self.tabla.setItem(0, k, it)

    def eventos(self):
        t = self.tabla
        return [[t.item(i, k).text() for k in range(4)] for i in range(t.rowCount() - 1, -1, -1)]

    def al_guardar_log(self):
        nombre = datetime.datetime.now().strftime('eventos_%Y%m%d_%H%M%S.csv')
        ruta, _ = QtWidgets.QFileDialog.getSaveFileName(self, 'Guardar eventos', os.path.join(AQUI, nombre), '*.csv')
        if ruta:
            self.guardar_log(ruta)

    def guardar_log(self, ruta):
        with open(ruta, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['Hora', 'Evento', 'Detalle', 'Nivel'])
            w.writerows(self.eventos())

    def al_captura_pantalla(self):
        os.makedirs(CAPTURAS, exist_ok=True)
        ruta = os.path.join(CAPTURAS, datetime.datetime.now().strftime('pantalla_%Y%m%d_%H%M%S.png'))
        self.grab().save(ruta)
        self.anotar('Captura de pantalla', os.path.basename(ruta))

    def al_grabar(self):
        if self.grabador is None:
            if self.hilo is None:
                QtWidgets.QMessageBox.information(self, 'Grabar', 'Pulsa primero Iniciar.')
                return
            nombre, ok = QtWidgets.QInputDialog.getText(self, 'Grabar', 'Nombre de la grabación:', text='app')
            if not ok:
                return
            self.grabador = fu.Grabador(self.p, CAPTURAS, nombre.strip() or 'app')
            self.btGrabar.setText('■  Detener grabación')
            self.btGrabar.setProperty('activo', True)
            self.anotar('Grabación iniciada')
        else:
            g, self.grabador = self.grabador, None
            self.btGrabar.setText('●  Grabar señal')
            self.btGrabar.setProperty('activo', False)
            if g.ref:
                ruta = g.guardar()
                self.anotar('Grabación guardada', f'{os.path.basename(ruta)} ({g.segundos:.0f} s)')
        self.btGrabar.style().polish(self.btGrabar)

    def closeEvent(self, ev):
        if self.hilo is not None:
            self.hilo.seguir = False
            if isinstance(self.fuente, fu.FuenteArchivo):
                self.fuente.pausa = False
            self.hilo.wait(5000)
        ev.accept()


AYUDA = """
### ¿Cómo funciona este radar?

**No emite nada.** Usa la señal de la torre celular LTE (2652,5 MHz) como "linterna".

1. **Antena de referencia** (mira a la torre): copia limpia de la señal.
2. **Antena de vigilancia** (mira la zona): recibe la señal directa más los **ecos** de lo que hay alrededor.
3. Se **resta la señal directa** y los ecos quietos (cancelación, ~30-40 dB).
4. Se busca la copia de la referencia **retrasada** (distancia) y **corrida en frecuencia** (efecto Doppler: velocidad).

Un blanco que se mueve a *v* m/s corre la frecuencia **f = 2·v/λ** (λ = 11,3 cm):
una persona trotando a 3,5 m/s da ~±60 Hz; un dron a 8 m/s, ~±140 Hz.

### Qué muestra la pantalla
* **Espectrograma Doppler-tiempo**: cada columna es un cuadro de 0,2 s. Lo quieto queda en la franja central (sombreada, viento y ramas); un blanco en movimiento deja un **trazo** fuera de ella. Las franjas vacías en ±100, ±200 Hz son líneas propias de LTE que se filtran.
* **Mapa distancia-Doppler**: el último cuadro completo, para ecos más lejanos.
* **Nivel de los detectores**: verde = detector integrado; azul = CFAR del mapa. Las líneas punteadas son los umbrales calibrados.

### Detectores
* **Integrado (verde)**: toma la zona más cercana (celda de distancia 0, < 78 m), promedia ~1 s del espectrograma siguiendo al blanco aunque cambie un poco su Doppler, y mide el pico sobre la mediana. Es lo que mejor funcionó con las grabaciones de campo: en la carrera del 2-dic detecta 47 de 95 cuadros sin falsas alarmas (el CFAR solo detectaba 3).
* **CFAR (azul)**: compara cada celda del mapa distancia-Doppler con su vecindario, cuadro a cuadro; sirve también para ecos más lejanos.
* La **alerta** salta si alguno supera su umbral en 3 de los últimos 5 cuadros. Los umbrales se calibran con 8 s de zona vacía (ajuste de valores extremos de Gumbel).

La velocidad mostrada es aproximada (v = fd·λ/2, válida cerca del receptor con la torre lejos). La etiqueta "posible dron" solo indica que va más rápido que una persona: **no es un clasificador**.
"""


# ================================================================ autoprueba
def autoprueba(app, v):
    """Simulacion: iniciar -> calibrar -> activar persona y dron -> esperar alerta -> captura -> salir."""
    os.environ['RADAR_SILENCIO'] = '1'
    estado = {'fase': 0, 't': time.time()}
    v.btIniciar.click()

    def paso():
        f = estado['fase']
        if time.time() - estado['t'] > 240:
            print('AUTOPRUEBA: FALLO por tiempo agotado en la fase', f)
            app.exit(1)
        elif f == 0 and v.n_cuadros >= 8:
            v.btCal.click()
            estado['fase'] = 1
        elif f == 1 and v.cal is not None:
            v.chPersona.setChecked(True)
            v.chDron.setChecked(True)
            estado['fase'] = 2
        elif f == 2 and v.alerta:
            estado['fase'] = 3
            estado['t3'] = time.time()
        elif f == 3 and time.time() - estado["t3"] > 20:
            v.grab().save(os.path.join(AQUI, 'captura_gui.png'))
            v.guardar_log(os.path.join(tempfile.gettempdir(), 'autoprueba_eventos.csv'))
            print(v.estado_texto())
            v.btIniciar.click()
            estado['fase'] = 4
        elif f == 4 and v.hilo is None:
            for fila in v.eventos():
                print(' | '.join(fila))
            print('AUTOPRUEBA: OK')
            app.exit(0)

    reloj = QtCore.QTimer(v)
    reloj.timeout.connect(paso)
    reloj.start(200)


def main():
    warnings.simplefilter('ignore', RuntimeWarning)
    app = QtWidgets.QApplication(sys.argv)
    app.setApplicationName('Radar pasivo LTE')
    archivo = next((a for a in sys.argv[1:] if a.endswith('.npz')), None)
    v = Ventana(archivo)
    v.show()
    if '--autoprueba' in sys.argv:
        autoprueba(app, v)
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
