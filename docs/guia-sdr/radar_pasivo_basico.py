"""Radar pasivo básico: cancelación ECA, mapa distancia-Doppler y CA-CFAR.

Uso con datos sintéticos (prueba):   python radar_pasivo_basico.py
Uso con grabaciones reales:          python radar_pasivo_basico.py ref.iq vig.npy 10e6
(.iq = int8 intercalado de hackrf_transfer; .npy = complex64 de la USRP;
 misma frecuencia y muestreo en ambos canales)
"""
import sys
import numpy as np
from scipy import ndimage, linalg, signal

C = 3e8


def leer_iq(ruta, n=None):
    """Lee .iq de hackrf_transfer (int8 intercalado) o .npy de la USRP (complex64)."""
    if ruta.endswith(".npy"):
        z = np.load(ruta)[:n].astype(np.complex64)
        lleno = np.maximum(np.abs(z.real), np.abs(z.imag)) >= 0.99
    else:
        raw = np.fromfile(ruta, dtype=np.int8, count=-1 if n is None else 2 * n)
        z = (raw[0::2] + 1j * raw[1::2]).astype(np.complex64) / 128.0
        lleno = np.abs(raw.astype(np.int16)) >= 127
    print(f"{ruta}: recorte = {np.mean(lleno):.1e}")
    return z - z.mean()


def alinear(ref, vig, max_lag=2000):
    """Corrige el desfase de arranque entre placas usando el camino directo,
    que siempre se cuela en el canal de vigilancia (retardo cero físico)."""
    n = min(len(ref), 1 << 18)
    nfft = 1 << int(np.ceil(np.log2(2 * n)))
    xc = np.fft.ifft(np.fft.fft(vig[:n], nfft) * np.conj(np.fft.fft(ref[:n], nfft)))
    lags = np.r_[0:max_lag, -max_lag:0]
    k = lags[np.argmax(np.abs(np.r_[xc[:max_lag], xc[-max_lag:]]))]
    print(f"desfase entre canales: {k} muestras")
    if k > 0:
        vig = vig[k:]
    elif k < 0:
        ref = ref[-k:]
    m = min(len(ref), len(vig))
    return ref[:m], vig[:m]


def eca(ref, vig, n_taps=64, bloque=None):
    """ECA: resta de la vigilancia la mejor combinación lineal (mínimos cuadrados)
    de copias retardadas 0..n_taps-1 de la referencia. Elimina la señal directa y
    los ecos de objetos quietos (Doppler ~ 0). Bloques largos (por defecto, toda la
    grabación) evitan cancelar también el blanco móvil."""
    bloque = bloque or len(vig)
    out = np.empty_like(vig)
    for i in range(0, len(vig), bloque):
        r, s = ref[i:i + bloque], vig[i:i + bloque]
        nfft = 1 << int(np.ceil(np.log2(2 * len(s))))
        Rf, Sf = np.fft.fft(r, nfft), np.fft.fft(s, nfft)
        acf = np.fft.ifft(np.abs(Rf) ** 2)[:n_taps]        # autocorrelación de ref
        xc = np.fft.ifft(Sf * np.conj(Rf))[:n_taps]         # correlación vig-ref
        w = linalg.solve_toeplitz((acf, acf.conj()), xc)   # ecuaciones normales
        out[i:i + bloque] = s - signal.fftconvolve(r, w)[:len(s)]
    return out


def mapa_rd(ref, vig, fs, n_lags=200, L=None):
    """Función de ambigüedad cruzada por lotes. Devuelve |mapa|^2 (Doppler x retardo),
    eje Doppler en Hz y eje de distancia bistática (diferencia de caminos) en m."""
    L = L or int(fs / 1000)            # lotes de 1 ms -> Doppler visible +-500 Hz
    M = (len(ref) - n_lags) // L
    nfft = 1 << int(np.ceil(np.log2(L + n_lags)))
    filas = np.empty((M, n_lags), np.complex64)
    for m in range(M):
        r = ref[m * L:(m + 1) * L]
        s = vig[m * L:(m + 1) * L + n_lags]
        filas[m] = np.fft.ifft(np.fft.fft(s, nfft) * np.conj(np.fft.fft(r, nfft)))[:n_lags]
    win = np.hanning(M)[:, None]
    rd = np.fft.fftshift(np.fft.fft(filas * win, axis=0), axes=0)
    dop = np.fft.fftshift(np.fft.fftfreq(M, d=L / fs))
    rng = np.arange(n_lags) * C / fs
    return np.abs(rd) ** 2, dop, rng


def ca_cfar(P, guarda=(2, 2), entren=(8, 8), umbral_db=13.0):
    """CA-CFAR 2D: compara cada celda con el promedio de un anillo de celdas vecinas."""
    g = np.array(guarda) * 2 + 1
    t = g + np.array(entren) * 2
    suma_t = ndimage.uniform_filter(P, t, mode="wrap") * t.prod()
    suma_g = ndimage.uniform_filter(P, g, mode="wrap") * g.prod()
    ruido = (suma_t - suma_g) / (t.prod() - g.prod())
    return P > ruido * 10 ** (umbral_db / 10)


def sintetico(fs=10e6, T=0.5, f0=2.1e9, seed=1):
    """Referencia tipo OFDM + vigilancia con señal directa fuerte, clutter quieto,
    un eco móvil a 600 m / +80 Hz, ruido y cuantización a 8 bits."""
    rng = np.random.default_rng(seed)
    N = int(fs * T)
    nfft, ncp = 1024, 72
    nsym = N // (nfft + ncp) + 1
    sc = np.zeros((nsym, nfft), complex)
    activo = np.r_[1:301, nfft - 300:nfft]                 # ~6 MHz ocupados
    sc[:, activo] = (rng.choice([-1, 1], (nsym, len(activo)))
                     + 1j * rng.choice([-1, 1], (nsym, len(activo))))
    sim = np.fft.ifft(sc, axis=1)
    x = np.hstack([sim[:, -ncp:], sim]).ravel()[:N]
    x /= np.std(x)

    def ret(sig, d_m, fd=0.0, a=1.0):
        k = int(round(d_m / C * fs))
        y = np.r_[np.zeros(k), sig[:N - k]]
        return a * y * np.exp(2j * np.pi * fd * np.arange(N) / fs)

    def ruido(p):
        return np.sqrt(p / 2) * (rng.standard_normal(N) + 1j * rng.standard_normal(N))

    ref = x + ruido(1e-3)
    vig = (ret(x, 0, a=1.0)                      # señal directa
           + ret(x, 150, a=0.05) + ret(x, 420, a=0.03)   # edificios (Doppler 0)
           + ret(x, 600, fd=80.0, a=10 ** (-50 / 20))    # blanco: 50 dB bajo la directa
           + ruido(10 ** (-45 / 10)))

    def q8(z, rms):
        z = z / np.std(z) * rms * 127
        return np.clip(np.round(z.real), -128, 127) + 1j * np.clip(np.round(z.imag), -128, 127)

    return q8(ref, 0.25) / 128, q8(vig, 0.25) / 128


if __name__ == "__main__":
    if len(sys.argv) == 4:
        fs = float(sys.argv[3])
        ref, vig = leer_iq(sys.argv[1]), leer_iq(sys.argv[2])
        ref, vig = alinear(ref, vig)
    else:
        fs = 10e6
        ref, vig = sintetico(fs)
    vig_c = eca(ref, vig)
    p_antes = np.mean(np.abs(vig) ** 2)
    p_despues = np.mean(np.abs(vig_c) ** 2)
    print(f"cancelación ECA: {10*np.log10(p_antes/p_despues):.1f} dB")
    P, dop, rng = mapa_rd(ref, vig_c, fs)
    det = ca_cfar(P) & (P == ndimage.maximum_filter(P, 5))   # un punto por blanco
    for i, j in zip(*np.nonzero(det)):
        if abs(dop[i]) > 5:  # ignora el residuo de Doppler cero
            print(f"detección: distancia bistática {rng[j]:.0f} m, Doppler {dop[i]:+.0f} Hz, "
                  f"{10*np.log10(P[i, j]/np.median(P)):.1f} dB sobre la mediana")
    try:
        import matplotlib.pyplot as plt
        plt.pcolormesh(rng, dop, 10 * np.log10(P / np.median(P)), shading="auto", vmin=0)
        plt.xlabel("distancia bistática (diferencia de caminos), m")
        plt.ylabel("Doppler, Hz")
        plt.colorbar(label="dB sobre la mediana")
        plt.savefig("mapa_rd.png", dpi=120)
        print("mapa guardado en mapa_rd.png")
    except ImportError:
        pass
