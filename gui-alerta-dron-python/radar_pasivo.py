"""Nucleo del radar pasivo LTE (solo numpy). Equivale a los rp_*.m de MATLAB.

Cadena por cuadro: cancelacion de la senal directa (eca) -> mapa
distancia-Doppler (mapa_rd) -> CFAR (cfar) -> pico (procesar).
La calibracion (calibrar) fija el umbral con cuadros sin dron.

Prueba sin ventana:  python radar_pasivo.py
"""
import numpy as np

C = 299792458.0


def parametros():
    """Parametros por defecto (iluminador: eNB 525041, LTE banda 7)."""
    return dict(
        fc=2652.5e6,      # Hz, frecuencia central de la celda
        fs=7.68e6,        # Hz, muestreo (c/fs = 39 m por celda de distancia)
        Tint=0.2,         # s, integracion por cuadro (resolucion Doppler 1/T)
        Tlote=1e-3,       # s, lote: Doppler visible +-1/(2*Tlote) = +-500 Hz
        dist_max=1500.0,  # m, maxima distancia biestatica del mapa
        dist_min=40.0,    # m, se ignora lo mas cercano (residuo de la directa)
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
    N = len(vig)
    K = ntaps + nneg
    nfft = _pot2(2 * N)
    Rf = np.fft.fft(ref, nfft)
    Sf = np.fft.fft(vig, nfft)
    a = np.fft.ifft(np.abs(Rf) ** 2)[:K].copy()      # autocorrelacion de ref
    a[0] = a[0].real * (1 + 1e-7)                    # regularizacion minima
    b = np.fft.ifft(Sf * np.conj(Rf))                # correlacion vig-ref
    b = np.r_[b[nfft - nneg:], b[:ntaps]]
    i = np.arange(K)
    d = i[:, None] - i[None, :]
    A = np.where(d >= 0, a[np.abs(d)], np.conj(a[np.abs(d)]))
    w = np.linalg.solve(A, b)
    e = np.fft.ifft(Rf * np.fft.fft(w, nfft))
    out = vig - e[nneg:N + nneg]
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
    X = np.fft.ifft(np.fft.fft(S, nfft, 1) * np.conj(np.fft.fft(R, nfft, 1)), axis=1)[:, :nlags]
    win = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(M) / (M - 1))
    Y = np.fft.fftshift(np.fft.fft(X * win[:, None], axis=0), axes=0)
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
