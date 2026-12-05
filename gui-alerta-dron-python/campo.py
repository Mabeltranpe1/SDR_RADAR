"""Herramienta de pruebas de campo con el USRP-2901 (B210), solo RECEPCION.

    conda activate radar-pae
    python campo.py puertos                 # dBFS en cada canal y cada puerto
    python campo.py captura NOMBRE [-t 2]   # graba ref/vig en capturas/NOMBRE.npz

Mapeo por defecto (se cambia con --ref / --vig, formato canal:puerto):
    ref = 0:RX2   vig = 1:RX2
"""
import argparse
import datetime
import os
import time

import numpy as np

import radar_pasivo as rp

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'capturas')


def abrir(fs, fc, gan):
    import uhd
    u = uhd.usrp.MultiUSRP('num_recv_frames=1000')
    u.set_rx_subdev_spec(uhd.usrp.SubdevSpec('A:A A:B'))
    for ch in (0, 1):
        u.set_rx_rate(fs, ch)
        u.set_rx_freq(uhd.types.TuneRequest(fc), ch)
        u.set_rx_gain(gan, ch)
        u.set_rx_bandwidth(fs, ch)
    return u


def sonido(tipo):
    """Pitido por el parlante del PC: 'inicio' = 3 pitidos agudos, 'fin' = 1 largo grave."""
    import subprocess, tempfile, wave
    fs = 44100
    if tipo == 'inicio':
        t = np.arange(int(0.18 * fs)) / fs
        b = np.sin(2 * np.pi * 1500 * t)
        sil = np.zeros(int(0.12 * fs))
        x = np.concatenate([b, sil, b, sil, b])
    elif tipo == 'corto':
        t = np.arange(int(0.25 * fs)) / fs
        x = np.sin(2 * np.pi * 700 * t)
    elif tipo == 'despega':
        t = np.arange(int(1.2 * fs)) / fs
        x = np.sin(2 * np.pi * (400 * t + 500 * t ** 2))   # barrido ascendente 400 -> 1600 Hz
    elif tipo == 'doble':
        t = np.arange(int(0.25 * fs)) / fs
        b = np.sin(2 * np.pi * 700 * t)
        x = np.concatenate([b, np.zeros(int(0.15 * fs)), b])
    else:
        t = np.arange(int(1.0 * fs)) / fs
        x = np.sin(2 * np.pi * 500 * t)
    x = (0.9 * 32767 * x).astype(np.int16)
    ruta = os.path.join(tempfile.gettempdir(), f'campo_{tipo}.wav')
    with wave.open(ruta, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(fs); w.writeframes(x.tobytes())
    subprocess.Popen(['paplay', ruta])
    import json, time as _t
    with open(os.path.join(tempfile.gettempdir(), 'campo_eventos.json'), 'w') as fh:
        json.dump({'id': _t.time(), 'tipo': tipo}, fh)


AVISO = False
PROTOCOLO = None   # (t_inicio, t_fin) en s: pitidos de trotar/parar durante la grabacion


def capturar(u, n, ants):
    """Captura n muestras simultaneas de los canales 0 y 1 con los puertos ants."""
    import uhd
    for ch in (0, 1):
        u.set_rx_antenna(ants[ch], ch)
    time.sleep(0.2)
    st = uhd.usrp.StreamArgs('fc32', 'sc16')
    st.channels = [0, 1]
    rx = u.get_rx_stream(st)
    buf = np.zeros((2, rx.get_max_num_samps()), np.complex64)
    md = uhd.types.RXMetadata()
    cmd = uhd.types.StreamCMD(uhd.types.StreamMode.num_done)
    cmd.num_samps = n
    cmd.stream_now = False
    cmd.time_spec = uhd.types.TimeSpec(u.get_time_now().get_real_secs() + (0.8 if AVISO else 0.1))
    timers = []
    if PROTOCOLO:
        import threading
        t0 = 0.8
        evs = PROTOCOLO if isinstance(PROTOCOLO[0], tuple) else \
            ((0, 'corto'), (PROTOCOLO[0], 'inicio'), (PROTOCOLO[1], 'fin'))
        for dt, tipo in evs:
            timers.append(threading.Timer(t0 + dt - (0.6 if tipo == 'inicio' else 0), sonido, (tipo,)))
        for tm in timers:
            tm.start()
    elif AVISO:
        sonido('inicio')
    rx.issue_stream_cmd(cmd)
    d = np.zeros((2, n), np.complex64)
    k = 0
    while k < n:
        m = rx.recv(buf, md, 2.0)
        if md.error_code not in (uhd.types.RXMetadataErrorCode.none,):
            if md.error_code == uhd.types.RXMetadataErrorCode.overflow:
                print('  aviso: overflow (USB lento), sigo')
                continue
            raise RuntimeError('USRP: ' + md.strerror())
        m = min(m, n - k)
        d[:, k:k + m] = buf[:, :m]
        k += m
    del rx
    if PROTOCOLO:
        sonido('doble')
    elif AVISO:
        sonido('fin')
    return d


def dbfs(x):
    x = x - x.mean()
    return 10 * np.log10(np.mean(np.abs(x) ** 2) + 1e-20)


def sat(x):
    return float(np.mean((np.abs(x.real) > 0.98) | (np.abs(x.imag) > 0.98)) * 100)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('modo', choices=['puertos', 'captura'])
    ap.add_argument('nombre', nargs='?', default='captura')
    ap.add_argument('-t', type=float, default=2.0, help='segundos a grabar')
    ap.add_argument('-g', type=float, default=40.0, help='ganancia dB (0-76)')
    ap.add_argument('--fs', type=float, default=3.84e6)
    ap.add_argument('--fc', type=float, default=2652.5e6)
    ap.add_argument('--ref', default='0:RX2')
    ap.add_argument('--vig', default='1:RX2')
    ap.add_argument('--sonido', action='store_true', help='pitidos al empezar y terminar de grabar')
    ap.add_argument('--protocolo', help='t_inicio,t_fin: pitidos para trotar/parar (ej. 10,20)')
    a = ap.parse_args()
    global AVISO, PROTOCOLO
    AVISO = a.sonido or bool(a.protocolo)
    if a.protocolo:
        if ':' in a.protocolo:   # lista de eventos, ej. 0:corto,10:despega,18:inicio,38:fin
            PROTOCOLO = tuple((float(e.split(':')[0]), e.split(':')[1]) for e in a.protocolo.split(','))
        else:
            PROTOCOLO = tuple(float(x) for x in a.protocolo.split(','))
    u = abrir(a.fs, a.fc, a.g)

    if a.modo == 'puertos':
        n = int(a.fs * 0.1)
        print(f'ganancia {a.g} dB, fc {a.fc/1e6} MHz, fs {a.fs/1e6} MHz')
        for ant in ('RX2', 'TX/RX'):
            d = capturar(u, n, [ant, ant])
            print(f'  canal0 {ant:5s}: {dbfs(d[0]):6.1f} dBFS   canal1 {ant:5s}: {dbfs(d[1]):6.1f} dBFS')
        return

    rc, ra = a.ref.split(':')
    vc, va = a.vig.split(':')
    rc, vc = int(rc), int(vc)
    if rc == vc:
        raise SystemExit('ref y vig deben ir en canales distintos')
    ants = [None, None]
    ants[rc], ants[vc] = ra, va
    n = int(a.fs * a.t)
    d = capturar(u, n, ants)
    ref, vig = d[rc], d[vc]
    os.makedirs(DIR, exist_ok=True)
    sello = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    ruta = os.path.join(DIR, f'{a.nombre}_{sello}.npz')
    np.savez(ruta, ref=ref, vig=vig, fs=a.fs, fc=a.fc, ganancia=a.g, protocolo=str(a.protocolo),
             mapeo=f'ref={a.ref} vig={a.vig}')
    nr = min(len(ref), int(a.fs * 2))   # resumen sobre 2 s: evita quedarse sin memoria
    r0 = ref[:nr] - ref[:nr].mean()
    v0 = vig[:nr] - vig[:nr].mean()
    rho = abs(np.vdot(r0, v0)) / np.sqrt(np.vdot(r0, r0).real * np.vdot(v0, v0).real)
    print(f'guardado {ruta}')
    print(f'ref {dbfs(ref[:nr]):6.1f} dBFS (sat {sat(ref[:nr]):.2f}%)   vig {dbfs(vig[:nr]):6.1f} dBFS (sat {sat(vig[:nr]):.2f}%)')
    print(f'diferencia ref-vig {dbfs(ref[:nr])-dbfs(vig[:nr]):5.1f} dB   correlacion |rho| {rho:.3f}')
    p = rp.parametros()
    p['fs'] = a.fs
    L = int(round(a.fs * p['Tint']))
    r = None
    for k in range(min(5, n // L)):
        r = rp.procesar(ref[k*L:(k+1)*L].astype(complex), vig[k*L:(k+1)*L].astype(complex), p)
        print(f"  cuadro {k}: cancelacion {r['canc_dB']:5.1f} dB  pico {r['pico_dB']:5.1f} dB"
              f"  en {r['pico_dist']:6.0f} m, {r['pico_fd']:6.1f} Hz  sat {r['saturacion']*100:.2f}%")
    figura(ruta[:-4] + ".png", a, ref[:nr], vig[:nr], r)


def figura(ruta, a, ref, vig, r):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.8))
    nf = 4096
    f = np.fft.fftshift(np.fft.fftfreq(nf, 1 / a.fs)) / 1e6 + a.fc / 1e6
    for x, nom in ((ref, 'ref'), (vig, 'vig')):
        x = x - x.mean()
        m = len(x) // nf
        S = np.mean(np.abs(np.fft.fft(x[:m*nf].reshape(m, nf) * np.hanning(nf), axis=1)) ** 2, 0)
        S = S / (np.sum(np.hanning(nf) ** 2) * nf)
        ax[0].plot(f, 10 * np.log10(np.fft.fftshift(S) + 1e-20), label=f'{nom} ({dbfs(x):.1f} dBFS)')
    ax[0].set_xlabel('Frecuencia (MHz)'); ax[0].set_ylabel('dBFS/bin'); ax[0].grid(alpha=.3)
    ax[0].legend(); ax[0].set_title('Espectro')
    if r is not None:
        im = ax[1].imshow(r['mapa_dB'].T, aspect='auto', origin='lower', vmin=0, vmax=25, cmap='viridis',
                          extent=[r['dop'][0], r['dop'][-1], r['dist'][0], r['dist'][-1]])
        ax[1].set_xlabel('Doppler (Hz)'); ax[1].set_ylabel('Distancia biestatica (m)')
        ax[1].set_title(f"Mapa distancia-Doppler (canc {r['canc_dB']:.1f} dB)")
        fig.colorbar(im, ax=ax[1], label='dB sobre piso')
    fig.suptitle(os.path.basename(ruta)[:-4] + f'  |  {a.ref}=ref  {a.vig}=vig  ganancia {a.g:.0f} dB')
    fig.tight_layout(); fig.savefig(ruta, dpi=130); plt.close(fig)
    print('figura', ruta)


if __name__ == '__main__':
    main()
