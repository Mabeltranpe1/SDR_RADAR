"""Fuentes de datos de la app: escena simulada, USRP-2901 y grabaciones .npz.

Todas tienen el mismo uso:  ref, vig, info = fuente.cuadro()   y   fuente.cerrar().
info lleva al menos 't' (s, tiempo de la escena o de la grabacion) y, en
simulacion, la "verdad" (donde esta el dron o la persona) para comparar.
"""
import os
import time
import zipfile

import numpy as np

import radar_pasivo as rp


# ------------------------------------------------------------------ simulacion
class FuenteSimulacion:
    """Escena de campo simulada (rp.EscenaCampo). Avanza al ritmo real."""
    nombre = 'Simulacion'

    def __init__(self, p):
        self.p = p
        self.escena = rp.EscenaCampo(p)
        self.t = 0.0
        self.t_real = time.time()

    def cuadro(self):
        ref, vig, info = self.escena.cuadro(self.t)
        info['t'] = self.t
        self.t += self.p['Tint']
        # no ir mas rapido que el tiempo real
        espera = self.t_real + self.p['Tint'] - time.time()
        if espera > 0:
            time.sleep(espera)
        self.t_real = time.time()
        return ref, vig, info

    def cerrar(self):
        pass


# ------------------------------------------------------------------ USRP
class FuenteUSRP:
    """NI USRP-2901 (= Ettus B210) con UHD, mismos ajustes que campo.py (probados
    en campo): ref = canal 0 (RF0/RX2), vig = canal 1 (RF1/RX2), ancho de banda
    analogico = fs. Captura un cuadro de Tint segundos por vez (rafaga)."""
    nombre = 'USRP-2901'

    def __init__(self, p):
        try:
            import uhd
        except ImportError as e:
            raise RuntimeError('No esta instalada la libreria uhd de Python. '
                               'Activa el entorno: conda activate radar-pae') from e
        self.uhd, self.p = uhd, p
        self.n = int(round(p['fs'] * p['Tint']))
        try:
            u = uhd.usrp.MultiUSRP('num_recv_frames=1000')
        except RuntimeError as e:
            raise RuntimeError('No encuentro el USRP. Revisa el cable USB (mejor en un puerto directo del PC) '
                               'y prueba "uhd_find_devices".\n\n' + str(e)) from e
        u.set_rx_subdev_spec(uhd.usrp.SubdevSpec('A:A A:B'))
        for ch in (0, 1):
            u.set_rx_rate(p['fs'], ch)
            u.set_rx_freq(uhd.types.TuneRequest(p['fc']), ch)
            u.set_rx_gain(p['ganancia'], ch)
            u.set_rx_bandwidth(p['fs'], ch)
            u.set_rx_antenna('RX2', ch)
        st = uhd.usrp.StreamArgs('fc32', 'sc16')
        st.channels = [0, 1]
        self.usrp = u
        self.rx = u.get_rx_stream(st)
        self.buf = np.zeros((2, self.rx.get_max_num_samps()), np.complex64)
        self.md = uhd.types.RXMetadata()
        self.t0 = time.time()
        time.sleep(0.3)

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
            m = self.rx.recv(self.buf, self.md, 2.0)
            if self.md.error_code != uhd.types.RXMetadataErrorCode.none:
                if self.md.error_code == uhd.types.RXMetadataErrorCode.overflow:
                    continue             # USB lento: se pierde un pedazo, se sigue
                raise RuntimeError('USRP: ' + self.md.strerror())
            m = min(m, self.n - k)
            datos[:, k:k + m] = self.buf[:, :m]
            k += m
        return datos[0], datos[1], dict(t=time.time() - self.t0, dron=False)

    def cerrar(self):
        self.rx = None
        self.usrp = None


# ------------------------------------------------------------------ archivo
def abrir_npz(ruta):
    """Abre un .npz de campo SIN cargarlo entero (pesan 2-3 GB): si esta guardado
    sin compresion (np.savez), devuelve vistas memmap de ref y vig. Devuelve
    (ref, vig, metadatos dict)."""
    meta = {}
    arr = {}
    with zipfile.ZipFile(ruta) as zf:
        nombres = {i.filename[:-4]: i for i in zf.infolist() if i.filename.endswith('.npy')}
        if not {'ref', 'vig', 'fs'} <= set(nombres):
            raise RuntimeError('El archivo debe contener ref, vig y fs.')
        for k, info in nombres.items():
            if k in ('ref', 'vig'):
                continue
            with zf.open(info) as fh:
                v = np.lib.format.read_array(fh, allow_pickle=False)
            meta[k] = v.item() if v.ndim == 0 else v
        directos = all(nombres[k].compress_type == zipfile.ZIP_STORED for k in ('ref', 'vig'))
    if directos:
        with open(ruta, 'rb') as f:
            for k in ('ref', 'vig'):
                info = nombres[k]
                f.seek(info.header_offset)
                cab = f.read(30)
                n_nombre = int.from_bytes(cab[26:28], 'little')
                n_extra = int.from_bytes(cab[28:30], 'little')
                f.seek(info.header_offset + 30 + n_nombre + n_extra)
                version = np.lib.format.read_magic(f)
                if version == (1, 0):
                    forma, fortran, tipo = np.lib.format.read_array_header_1_0(f)
                else:
                    forma, fortran, tipo = np.lib.format.read_array_header_2_0(f)
                arr[k] = np.memmap(ruta, dtype=tipo, mode='r', offset=f.tell(), shape=forma,
                                   order='F' if fortran else 'C').ravel()
    else:
        z = np.load(ruta)
        arr = {'ref': z['ref'].ravel(), 'vig': z['vig'].ravel()}
    return arr['ref'], arr['vig'], meta


def eventos_protocolo(texto):
    """'10,20' -> [(10,'inicio'),(20,'fin')];  '0:corto,10:despega' -> [(0,'corto'),(10,'despega')]."""
    texto = str(texto or '').strip()
    if not texto or texto == 'None':
        return []
    try:
        if ':' in texto:
            return [(float(e.split(':')[0]), e.split(':')[1]) for e in texto.split(',')]
        a, b = (float(x) for x in texto.split(','))
        return [(a, 'inicio'), (b, 'fin')]
    except ValueError:
        return []


class FuenteArchivo:
    """Reproduce una grabacion .npz (ref, vig, fs y opcional fc, protocolo).
    Al ritmo real o lo mas rapido posible; se puede saltar a cualquier instante."""
    nombre = 'Grabacion'

    def __init__(self, p, ruta):
        self.ruta = ruta
        self.ref, self.vig, self.meta = abrir_npz(ruta)
        p['fs'] = float(self.meta['fs'])
        if 'fc' in self.meta:
            p['fc'] = float(self.meta['fc'])
        self.p = p
        self.n = int(round(p['fs'] * p['Tint']))
        self.total = len(self.ref) // self.n            # cuadros
        if self.total < 1:
            raise RuntimeError('La grabacion es mas corta que un cuadro.')
        self.duracion = self.total * p['Tint']
        self.k = 0
        self.tiempo_real = True
        self.en_bucle = True
        self.pausa = False
        self.salto = None
        self.t_real = time.time()
        self.protocolo = eventos_protocolo(self.meta.get('protocolo'))

    def ir_a(self, t):
        self.salto = int(max(0, min(self.total - 1, round(t / self.p['Tint']))))

    def cuadro(self):
        while self.pausa and self.salto is None:
            time.sleep(0.05)
        if self.salto is not None:
            self.k, self.salto = self.salto, None
        if self.k >= self.total:
            if not self.en_bucle:
                raise StopIteration
            self.k = 0
        s = slice(self.k * self.n, (self.k + 1) * self.n)
        ref = np.asarray(self.ref[s], np.complex64)
        vig = np.asarray(self.vig[s], np.complex64)
        info = dict(t=self.k * self.p['Tint'], dron=False, k=self.k, total=self.total)
        self.k += 1
        if self.tiempo_real:
            espera = self.t_real + self.p['Tint'] - time.time()
            if espera > 0:
                time.sleep(espera)
        self.t_real = time.time()
        return ref, vig, info

    def cerrar(self):
        self.ref = self.vig = None


# ------------------------------------------------------------------ grabador
class Grabador:
    """Junta cuadros en memoria y los guarda en un .npz con el formato de campo.py
    (ref, vig, fs, fc, ganancia, protocolo). Limite de duracion para no llenar la RAM."""

    def __init__(self, p, carpeta, nombre, max_s=60.0):
        self.p = dict(p)
        os.makedirs(carpeta, exist_ok=True)
        sello = time.strftime('%Y%m%d_%H%M%S')
        self.ruta = os.path.join(carpeta, f'{nombre}_{sello}.npz')
        self.ref, self.vig = [], []
        self.max_cuadros = int(max_s / p['Tint'])
        self.marcas = []
        self.t0 = time.time()

    @property
    def segundos(self):
        return len(self.ref) * self.p['Tint']

    @property
    def lleno(self):
        return len(self.ref) >= self.max_cuadros

    def agregar(self, ref, vig):
        if not self.lleno:
            self.ref.append(np.asarray(ref, np.complex64))
            self.vig.append(np.asarray(vig, np.complex64))

    def marcar(self, texto):
        self.marcas.append(f'{self.segundos:.1f}:{texto}')

    def guardar(self):
        np.savez(self.ruta, ref=np.concatenate(self.ref), vig=np.concatenate(self.vig),
                 fs=self.p['fs'], fc=self.p['fc'], ganancia=self.p.get('ganancia', np.nan),
                 protocolo=','.join(self.marcas), mapeo='ref=0:RX2 vig=1:RX2',
                 nota='grabado con la app alerta_dron.py (cuadros de %.2f s, puede haber huecos entre cuadros)'
                      % self.p['Tint'])
        return self.ruta
