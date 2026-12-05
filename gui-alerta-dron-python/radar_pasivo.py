"""Nucleo del radar pasivo LTE (solo numpy). Equivale a los rp_*.m de MATLAB.

Cadena por cuadro: cancelacion de la senal directa (eca) -> mapa
distancia-Doppler (mapa_rd) -> CFAR (cfar) -> pico (procesar).
La calibracion (calibrar) fija el umbral con cuadros sin dron.

Prueba sin ventana:  python radar_pasivo.py
"""
import numpy as np

try:                                     # scipy.fft usa todos los nucleos: ~5-10x mas rapido
    import os as _os
    import scipy.fft as _sfft
    _HILOS = _os.cpu_count() or 1

    def _fft(x, n=None, axis=-1):
        return _sfft.fft(x, n, axis=axis, workers=_HILOS)

    def _ifft(x, n=None, axis=-1):
        return _sfft.ifft(x, n, axis=axis, workers=_HILOS)
except ImportError:                      # solo numpy
    _fft, _ifft = np.fft.fft, np.fft.ifft

C = 299792458.0


def parametros():
    """Parametros por defecto (iluminador: eNB 525041, LTE banda 7)."""
    return dict(
        fc=2652.5e6,      # Hz, frecuencia central de la celda
        fs=3.84e6,        # Hz, muestreo (c/fs = 78 m por celda; USB 2 del PC de campo)
        Tint=0.2,         # s, integracion por cuadro (resolucion Doppler 1/T)
        Tlote=1e-3,       # s, lote: Doppler visible +-1/(2*Tlote) = +-500 Hz
        dist_max=1500.0,  # m, maxima distancia biestatica del mapa
        dist_min=0.0,     # m, 0 = incluir la celda 0 (los blancos a 5-40 m caen ahi; campo 2-dic)
        fd_min=15.0,      # Hz, se ignora |Doppler| menor (lo quieto)
        fd_max=400.0,     # Hz, se ignora |Doppler| mayor
        eca_neg=4,        # coeficientes adelantados del cancelador
        cfar_guarda=(2, 1),   # celdas de guarda (Doppler, distancia) por lado
        cfar_entren=(8, 4),   # celdas de entrenamiento por lado
        M=3, N=5,         # alerta si hay deteccion en M de los ultimos N cuadros
        md_banda=150.0,   # Hz, banda del micro-Doppler alrededor del eco
        ganancia=40.0,    # dB, ganancia del USRP (0-76)
        fd_peine=100.0,   # Hz, LTE repite su estructura cada 10 ms: lineas falsas en multiplos de 100 Hz
        fd_peine_ancho=8.0,  # Hz, se ignora +-este ancho alrededor de cada multiplo (0 = desactivado)
    )


def _pot2(n):
    return 1 << int(np.ceil(np.log2(n)))


def eca(ref, vig, ntaps, nneg):
    """Resta de la vigilancia la mejor combinacion lineal (minimos cuadrados) de
    copias de la referencia retardadas -nneg..ntaps-1 muestras: elimina la senal
    directa y los ecos quietos. Devuelve (vigilancia limpia, cancelacion en dB)."""
    # Correlaciones y filtro en el dominio del tiempo: solo hacen falta K retardos,
    # asi que K productos escalares son mas rapidos que FFT de 2N muestras.
    N = len(vig)
    K = ntaps + nneg
    a = np.array([np.vdot(ref[:N - k], ref[k:]) for k in range(K)])    # autocorrelacion de ref
    a[0] = a[0].real * (1 + 1e-7)                    # regularizacion minima
    ds = np.arange(-nneg, ntaps)                     # retardos de las copias de ref
    b = np.array([np.vdot(ref[:N - d], vig[d:]) if d >= 0 else np.vdot(ref[-d:], vig[:N + d])
                  for d in ds])                      # correlacion vig-ref
    i = np.arange(K)
    d = i[:, None] - i[None, :]
    A = np.where(d >= 0, a[np.abs(d)], np.conj(a[np.abs(d)]))
    w = np.linalg.solve(A, b)
    out = np.array(vig, dtype=complex)
    for wk, dk in zip(w, ds):                        # out[n] = vig[n] - sum_d w_d ref[n-d]
        if dk >= 0:
            out[dk:] -= wk * ref[:N - dk]
        else:
            out[:N + dk] -= wk * ref[-dk:]
    canc = 10 * np.log10(np.mean(np.abs(vig) ** 2) / np.mean(np.abs(out) ** 2))
    return out, canc


def mapa_rd(ref, vig, fs, L, nlags):
    """Mapa distancia-Doppler por lotes. Devuelve (P[Doppler, distancia], dop Hz,
    dist m). dist es la diferencia de caminos torre-dron-receptor menos directo."""
    N = min(len(ref), len(vig))
    M = (N - nlags) // L
    R = ref[:M * L].reshape(M, L)
    idx = np.arange(L + nlags)[None, :] + (np.arange(M) * L)[:, None]
    S = vig[idx]
    nfft = _pot2(L + nlags)
    X = _ifft(_fft(S, nfft, 1) * np.conj(_fft(R, nfft, 1)), axis=1)[:, :nlags]
    win = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(M) / (M - 1))
    Y = np.fft.fftshift(_fft(X * win[:, None], axis=0), axes=0)
    dop = (np.arange(M) - M // 2) * fs / (L * M)
    return np.abs(Y) ** 2, dop, np.arange(nlags) * C / fs


def _caja(A, h, w):
    """Suma de A en una ventana centrada de (2h+1) x (2w+1), con ceros fuera."""
    S = np.pad(A, ((h + 1, h), (w + 1, w))).cumsum(0).cumsum(1)
    n0, n1 = A.shape
    return (S[2 * h + 1:2 * h + 1 + n0, 2 * w + 1:2 * w + 1 + n1] - S[:n0, 2 * w + 1:2 * w + 1 + n1]
            - S[2 * h + 1:2 * h + 1 + n0, :n1] + S[:n0, :n1])


def cfar(P, guarda, entren, usable):
    """CA-CFAR 2D: T = potencia de la celda / media de sus vecinas (sin la guarda)."""
    g0, g1 = guarda
    t0, t1 = g0 + entren[0], g1 + entren[1]
    u = usable.astype(float)
    suma = _caja(P * u, t0, t1) - _caja(P * u, g0, g1)
    cuenta = np.round(_caja(u, t0, t1) - _caja(u, g0, g1))
    T = P / np.maximum(suma / np.maximum(cuenta, 1), 1e-300)
    T[(~usable) | (cuenta < 8)] = 0
    return T


def procesar(ref, vig, p, mascara=None):
    """Un cuadro completo. Devuelve un dict; 'pico_lin'/'pico_dB' es el numero
    que decide: mayor cociente celda/ruido local fuera de Doppler ~ 0."""
    r = {}
    sat = lambda z: np.maximum(np.abs(z.real), np.abs(z.imag)) >= 0.99
    r['saturacion'] = float(np.mean(sat(ref) | sat(vig)))
    ref = ref - ref.mean()
    vig = vig - vig.mean()
    L = int(round(p['fs'] * p['Tlote']))
    nlags = int(np.ceil(p['dist_max'] * p['fs'] / C)) + 1
    vc, r['canc_dB'] = eca(ref, vig, nlags + 4, p['eca_neg'])
    r['pot_res_dBFS'] = 10 * np.log10(np.mean(np.abs(vc) ** 2))
    P, dop, dist = mapa_rd(ref, vc, p['fs'], L, nlags)
    ok = np.abs(dop) >= p['fd_min']
    if p.get('fd_peine_ancho', 0) > 0:
        resto = np.abs(dop) % p['fd_peine']
        ok &= ~((np.minimum(resto, p['fd_peine'] - resto) <= p['fd_peine_ancho']) & (np.abs(dop) > p['fd_min']))
    usable = np.repeat(ok[:, None], nlags, 1)
    if mascara is not None and mascara.shape == P.shape:
        usable &= mascara
    zona = usable & (np.abs(dop) <= p['fd_max'])[:, None] & (dist >= p['dist_min'])[None, :]
    T = cfar(P, p['cfar_guarda'], p['cfar_entren'], usable)
    T[~zona] = 0
    piso = P[usable].mean()
    i, j = np.unravel_index(T.argmax(), T.shape)
    df = dop[1] - dop[0]
    b = (np.abs(dop - dop[i]) <= p['md_banda']) & (np.abs(dop - dop[i]) > 3 * df) & usable[:, j]
    r['micro_dB'] = 10 * np.log10(P[b, j].mean() / piso) if b.any() else float('nan')
    r.update(pico_lin=float(T[i, j]), pico_dB=10 * np.log10(max(T[i, j], 1e-300)),
             pico_fd=float(dop[i]), pico_dist=float(dist[j]), T=T,
             mapa_dB=10 * np.log10(P / piso), dop=dop, dist=dist,
             usable_fd=ok | (np.abs(dop) < p['fd_min']))
    return r


def calibrar(picos_lin, pfa):
    """Umbral a partir de los picos de cuadros SIN dron: ajuste de valores
    extremos (Gumbel) por momentos, extrapolado a la probabilidad pfa por cuadro.
    Nunca queda por debajo del mayor pico observado."""
    x = np.asarray(picos_lin, float)
    beta = x.std(ddof=1) * np.sqrt(6) / np.pi
    mu = x.mean() - 0.5772 * beta
    u = max(mu - beta * np.log(-np.log(1 - pfa)), x.max())
    return dict(n=len(x), pfa=pfa, umbral=u, umbral_dB=10 * np.log10(u),
                media_dB=10 * np.log10(x.mean()), max_dB=10 * np.log10(x.max()))


# ----------------------------------------------------- detector integrado
def columna_dt(r, ncel=3):
    """Columna del espectrograma Doppler-tiempo (como espectrograma.py): para
    cada Doppler, el maximo del mapa en las ncel primeras celdas de distancia
    (0-156 m con fs 3,84 MHz), en dB sobre el piso. NaN en las lineas LTE."""
    Y = r['mapa_dB'][:, :ncel].max(1).copy()
    Y[~r['usable_fd']] = np.nan
    return Y


def velocidad(fd, fc):
    """Velocidad radial aproximada (m/s) de un blanco cerca del receptor:
    v = fd * lambda / 2 (con la torre lejos, el camino cambia ~2 veces lo que
    se acerca o aleja el blanco). fd > 0 = se acerca."""
    return fd * (C / fc) / 2


class DetectorIntegrado:
    """Perfil Doppler de las celdas de distancia cercanas, integrado K cuadros.

    Lo que se aprendio en campo (bitacora, 2-dic): el CFAR cuadro a cuadro pierde
    ecos que si se ven en el espectrograma Doppler-tiempo. Este detector mira lo
    mismo que el espectrograma: el maximo de las primeras `ncel` celdas de
    distancia en cada Doppler, promediado K cuadros (con tolerancia de +-1 celda
    Doppler para seguir un blanco que acelera). El numero que decide es el pico
    del perfil sobre su mediana. En la carrera del 2-dic (d2_montaje28_correr):
    CFAR 3/95 cuadros detectados; este detector con K=5, 52/95, sin falsas alarmas.
    """

    def __init__(self, K=5, ncel=1, fd_max=200.0):
        self.K, self.ncel, self.fd_max = int(K), int(ncel), float(fd_max)
        self.hist = []

    def reiniciar(self):
        self.hist = []

    def actualizar(self, r, p):
        """r = salida de procesar(). Devuelve dict con columna (dB, para la cascada),
        pico_lin / pico_dB / pico_fd del perfil integrado y ok (Doppler usados)."""
        dop = r['dop']
        Y = (10 ** (r['mapa_dB'][:, :self.ncel] / 10)).max(1)
        ok = r['usable_fd'] & (np.abs(dop) >= p['fd_min']) & (np.abs(dop) <= self.fd_max)
        if self.hist and self.hist[-1].shape != Y.shape:
            self.hist = []
        self.hist = (self.hist + [Y])[-self.K:]
        H = np.array(self.hist)
        H = np.maximum(np.maximum(H, np.roll(H, 1, 1)), np.roll(H, -1, 1)).mean(0)
        col = 10 * np.log10(Y)
        col[~r['usable_fd']] = np.nan
        if not ok.any():
            return dict(columna=col, pico_lin=0.0, pico_dB=float('nan'), pico_fd=float('nan'), ok=ok,
                        lleno=len(self.hist) == self.K)
        v = H[ok]
        i = int(v.argmax())
        lin = float(v[i] / np.median(v))
        return dict(columna=col, pico_lin=lin, pico_dB=10 * np.log10(lin), pico_fd=float(dop[ok][i]), ok=ok,
                    lleno=len(self.hist) == self.K)


# ------------------------------------------------------------ grabaciones
def abrir_npz(ruta):
    """Abre una grabacion .npz sin cargarla en RAM: los arreglos grandes (ref, vig)
    se devuelven como np.memmap (las capturas de campo pesan 1-3 GB). Funciona con
    los .npz sin comprimir que escribe np.savez (campo.py); si estan comprimidos
    se cargan normalmente."""
    import zipfile
    zf = zipfile.ZipFile(ruta)
    out = {}
    with open(ruta, 'rb') as fh:
        for info in zf.infolist():
            k = info.filename[:-4] if info.filename.endswith('.npy') else info.filename
            if info.compress_type != zipfile.ZIP_STORED or info.file_size < (1 << 20):
                with zf.open(info) as m:
                    out[k] = np.lib.format.read_array(m, allow_pickle=False)
                continue
            fh.seek(info.header_offset)
            h = fh.read(30)
            fh.seek(info.header_offset + 30 + int.from_bytes(h[26:28], 'little') + int.from_bytes(h[28:30], 'little'))
            ver = np.lib.format.read_magic(fh)
            leer = np.lib.format.read_array_header_1_0 if ver == (1, 0) else np.lib.format.read_array_header_2_0
            forma, fortran, dt = leer(fh)
            out[k] = np.memmap(ruta, dt, 'r', fh.tell(), forma, 'F' if fortran else 'C')
    return out


def leer_protocolo(texto):
    """Protocolo guardado por campo.py: '10,30' (quieto / corre / quieto) o
    '0:corto,10:despega,18:inicio,38:fin'. Devuelve [(t_s, etiqueta)]."""
    nombres = {'corto': 'quieto (grabando)', 'inicio': 'CORRE / VUELA', 'fin': 'PARA', 'despega': 'despega',
               'doble': 'termina'}
    texto = str(texto).strip()
    if not texto or texto == 'None':
        return []
    try:
        if ':' in texto:
            ev = [(float(e.split(':')[0]), e.split(':')[1]) for e in texto.split(',')]
        else:
            a, b = (float(x) for x in texto.split(','))
            ev = [(0.0, 'corto'), (a, 'inicio'), (b, 'fin')]
    except ValueError:
        return []
    return [(t, nombres.get(n, n)) for t, n in ev]


# ------------------------------------------------- escena de campo simulada
class EscenaCampo:
    """Escena parecida a las pruebas del campus (fs 3,84 MHz, torre a ~200 m):
    senal LTE con estructura cada 10 ms (lineas en multiplos de 100 Hz),
    trayectos quietos, clutter de ramas/viento, una persona trotando ida y
    vuelta a 5-10 m (+-60-70 Hz) y un dron que va y viene entre 15 y 75 m.
    Las potencias se dan en dB respecto al ruido por muestra."""

    def __init__(self, p):
        self.p = p
        self.rng = np.random.default_rng(7)
        # viento: suma de pocas sinusoides lentas de fase (ramas que se mecen)
        self.viento_f = self.rng.uniform(0.3, 3.0, 6)
        self.viento_ph = self.rng.uniform(0, 2 * np.pi, 6)
        self.persona, self.dron, self.viento = False, False, True
        self.eco_persona, self.eco_dron = -38.0, -41.0
        self.v_dron = 8.0

    def senal_lte(self, N, fs):
        nfft, ncp = 256, 18                       # 3,84 MHz: simbolo de 66,7 us + prefijo
        nsym = -(-N // (nfft + ncp))
        act = 90
        k = np.r_[1:act + 1, nfft - act:nfft]
        sc = np.zeros((nsym, nfft), complex)
        sc[:, k] = (np.sign(self.rng.standard_normal((nsym, len(k))))
                    + 1j * np.sign(self.rng.standard_normal((nsym, len(k)))))
        x = _ifft(sc, axis=1)
        x = np.hstack([x[:, -ncp:], x]).ravel()[:N]
        # estructura de trama de 10 ms: subtramas 0 y 5 mas cargadas (sincronismo y control)
        sub = (np.arange(N) / fs * 1000).astype(int) % 10
        x *= 1 + 0.12 * (sub == 0) + 0.06 * (sub == 5)
        return x / np.sqrt(np.mean(np.abs(x) ** 2))

    def _cache(self, N, fs):
        """Funciones de retardo de los trayectos fijos (no cambian entre cuadros)."""
        clave = (N, fs)
        if getattr(self, '_clave', None) != clave:
            self._clave = clave
            self._f = np.fft.fftfreq(N, 1 / fs)
            ret = lambda d: np.exp(-2j * np.pi * self._f * d / C)
            self._H = 10 ** (40 / 20) * (1 + 10 ** (-24 / 20) * ret(60) * np.exp(1j)
                                         + 10 ** (-30 / 20) * ret(250) * np.exp(2j))
            self._r20, self._r10 = ret(20), ret(10)
        return self._f

    def cuadro(self, t):
        p = self.p
        fs = p['fs']
        N = int(round(fs * p['Tint']))
        f = self._cache(N, fs)
        tt = t + np.arange(N) / fs
        x = self.senal_lte(N, fs)
        X = _fft(x)
        lam = C / p['fc']
        vig = _ifft(X * self._H)
        info = dict(dron=False, dist=float('nan'), fd=float('nan'), persona=False, fd_persona=float('nan'))
        if self.viento:
            # fase lenta: se calcula cada 64 muestras y se interpola
            tg = tt[::64]
            fg = sum(0.9 * np.sin(2 * np.pi * fv * tg + ph) for fv, ph in zip(self.viento_f, self.viento_ph))
            fase = np.interp(tt, tg, fg)
            vig = vig + 10 ** (-40 / 20) * _ifft(X * self._r20) * np.exp(1j * fase)
        if self.persona:
            # trota ida y vuelta: velocidad radial +-3,6 m/s con periodo de 9 s
            fd0 = 2 * 3.6 / lam
            fdp = fd0 * np.sin(2 * np.pi * tt / 9.0)
            fdp = np.clip(fdp * 1.4, -fd0, fd0)
            fase = 2 * np.pi * np.cumsum(fdp) / fs
            brazos = 1 + 0.4 * np.cos(2 * np.pi * 1.4 * tt)
            vig = vig + 10 ** (self.eco_persona / 20) * _ifft(X * self._r10) * np.exp(1j * fase) * brazos
            info.update(persona=True, fd_persona=float(fdp[N // 2]))
        if self.dron:
            tx = np.array([-200.0, 0.0, 15.0])
            u = (self.v_dron * tt[N // 2]) % 120
            xx, sx = (15 + u, 1) if u < 60 else (135 - u, -1)
            pos = np.array([xx * 0.5, xx * 0.85, 25.0])
            vel = sx * self.v_dron * np.array([0.5, 0.85, 0.0])
            R1, R2 = np.linalg.norm(pos - tx), np.linalg.norm(pos)
            dist = R1 + R2 - np.linalg.norm(tx)
            fd = -(vel @ (pos - tx) / R1 + vel @ pos / R2) / lam
            helices = 1 + 0.35 * np.cos(2 * np.pi * 180 * tt + 1)
            eco = _ifft(X * np.exp(-2j * np.pi * f * dist / C))
            vig = vig + 10 ** (self.eco_dron / 20) * eco * np.exp(2j * np.pi * fd * (tt - t)) * helices
            info.update(dron=True, dist=float(dist), fd=float(fd))
        ruido = lambda: (self.rng.standard_normal(N) + 1j * self.rng.standard_normal(N)) / np.sqrt(2)
        return _adc(10 ** 2.5 * x + ruido()), _adc(vig + ruido()), info


# ------------------------------------------------------------------ simulador
_rng = np.random.default_rng()


def _adc(z):
    """Ganancia (rms = 10 % del fondo de escala) y cuantizacion a 12 bits."""
    z = z / np.sqrt(np.mean(np.abs(z) ** 2)) * 0.1
    return (np.clip(np.round(z.real * 2048), -2048, 2047)
            + 1j * np.clip(np.round(z.imag * 2048), -2048, 2047)) / 2048


def sintetico(p, t, dron=False, eco_dB=-40.0, directa_dB=40.0, d_torre=300.0, v=8.0):
    """Cuadro simulado de los dos canales. Potencias relativas al ruido por
    muestra (0 dB). Receptor en el origen, torre a d_torre m al oeste; el dron
    va y viene entre 100 y 500 m a v m/s. Devuelve (ref, vig, info)."""
    N = int(round(p['fs'] * p['Tint']))
    nfft, ncp = 1024, 72
    nsym = -(-N // (nfft + ncp))
    act = round(0.45 * nfft)
    k = np.r_[1:act + 1, nfft - act:nfft]
    sc = np.zeros((nsym, nfft), complex)
    sc[:, k] = (np.sign(_rng.standard_normal((nsym, len(k))))
                + 1j * np.sign(_rng.standard_normal((nsym, len(k)))))
    s = np.fft.ifft(sc, axis=1)
    x = np.hstack([s[:, -ncp:], s]).ravel()[:N]
    x /= np.sqrt(np.mean(np.abs(x) ** 2))
    X = np.fft.fft(x)
    f = np.fft.fftfreq(N, 1 / p['fs'])
    ret = lambda d: np.exp(-2j * np.pi * f * d / C)      # retardo fraccionario
    H = np.ones(N, complex)
    for q, (d, nivel) in enumerate([(150, -26), (420, -30), (800, -40)], 1):   # edificios
        H += 10 ** (nivel / 20) * np.exp(2j * np.pi * 0.37 * q) * ret(d)
    vig = 10 ** (directa_dB / 20) * np.fft.ifft(X * H)
    info = dict(dron=bool(dron), dist=float('nan'), fd=float('nan'))
    if dron:
        lam = C / p['fc']
        tx = np.array([-d_torre, 0.0, 30.0])
        u = (v * t) % 800
        xx, sx = (100 + u, 1) if u < 400 else (900 - u, -1)
        pos = np.array([xx, 50.0, 60.0])
        vel = np.array([sx * v, 0.0, 0.0])
        R1, R2 = np.linalg.norm(pos - tx), np.linalg.norm(pos)
        info['dist'] = R1 + R2 - np.linalg.norm(tx)
        info['fd'] = -(vel @ (pos - tx) / R1 + vel @ pos / R2) / lam   # -(1/lambda) d(R1+R2)/dt
        tt = np.arange(N) / p['fs']
        helices = 1 + 0.3 * np.cos(2 * np.pi * 70 * tt + 1) + 0.15 * np.cos(2 * np.pi * 140 * tt + 2)
        vig = vig + (10 ** (eco_dB / 20) * np.fft.ifft(X * ret(info['dist']))
                     * np.exp(2j * np.pi * (info['fd'] * tt + _rng.random())) * helices)
    ruido = lambda: (_rng.standard_normal(N) + 1j * _rng.standard_normal(N)) / np.sqrt(2)
    return _adc(10 ** 2.5 * x + ruido()), _adc(vig + ruido()), info


if __name__ == '__main__':
    import time
    p = parametros()
    print('Calibrando con 30 cuadros sin dron...')
    t0 = time.time()
    picos = []
    for k in range(30):
        ref, vig, _ = sintetico(p, k * p['Tint'])
        r = procesar(ref, vig, p)
        picos.append(r['pico_lin'])
    print(f"Tiempo por cuadro: {(time.time() - t0) / 30:.2f} s")
    cal = calibrar(picos, 1e-4)
    print(f"Cancelacion de la directa: {r['canc_dB']:.1f} dB. Residuo: {r['pot_res_dBFS']:.1f} dBFS")
    print(f"Pico de ruido medio {cal['media_dB']:.1f} dB, maximo {cal['max_dB']:.1f} dB -> UMBRAL {cal['umbral_dB']:.1f} dB")
    falsas = sum(procesar(*sintetico(p, k * p['Tint'])[:2], p)['pico_lin'] > cal['umbral'] for k in range(30))
    print(f"Sin dron: {falsas} falsas detecciones en 30 cuadros")
    for eco in (-35, -40, -45, -50):
        n = 0
        for k in range(10):
            ref, vig, info = sintetico(p, 3 + k * 1.7, dron=True, eco_dB=eco)
            r = procesar(ref, vig, p)
            n += r['pico_lin'] > cal['umbral']
        print(f"Eco {eco} dB: detectado en {n}/10 cuadros (ultimo pico {r['pico_dB']:.1f} dB, "
              f"{r['pico_dist']:.0f} m / {r['pico_fd']:+.0f} Hz; real {info['dist']:.0f} m / {info['fd']:+.0f} Hz)")
