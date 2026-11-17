%PRUEBA_SIN_GUI  Comprueba toda la cadena con datos simulados, sin ventana.
% Ejecutar:  prueba_sin_gui
% 1) calibra con cuadros sin dron, 2) cuenta falsas detecciones sin dron,
% 3) mide la deteccion con ecos cada vez mas debiles.

p = rp_parametros();
sim = struct('dron', false, 'eco_dB', -40, 'directa_dB', 40, 'd_torre', 300, 'v', 8);
rng(1);

fprintf('Calibrando con 30 cuadros sin dron...\n');
picos = zeros(1, 30);
for k = 1:30
    [ref, vig] = rp_sintetico(p, sim, k*p.Tint);
    r = rp_procesar(ref, vig, p);
    picos(k) = r.pico_lin;
end
cal = rp_calibrar(picos, 1e-4);
fprintf('Cancelacion de la directa: %.1f dB. Residuo: %.1f dBFS\n', r.canc_dB, r.pot_res_dBFS);
fprintf('Pico de ruido medio %.1f dB, maximo %.1f dB -> UMBRAL %.1f dB\n', ...
        cal.media_dB, cal.max_dB, cal.umbral_dB);

falsas = 0;
for k = 1:30
    [ref, vig] = rp_sintetico(p, sim, k*p.Tint);
    r = rp_procesar(ref, vig, p);
    falsas = falsas + (r.pico_lin > cal.umbral);
end
fprintf('Sin dron: %d falsas detecciones en 30 cuadros\n', falsas);

sim.dron = true;
for eco = [-35 -40 -45 -50]
    sim.eco_dB = eco; n = 0; ed = 0; ef = 0;
    for k = 1:10
        [ref, vig, info] = rp_sintetico(p, sim, 3 + k*1.7);
        r = rp_procesar(ref, vig, p);
        if r.pico_lin > cal.umbral
            n = n + 1;
            ed = max(ed, abs(r.pico_dist - info.dist));
            ef = max(ef, abs(r.pico_fd - info.fd));
        end
    end
    fprintf('Eco %d dB: detectado en %d/10 cuadros (pico %.1f dB, micro-Doppler %.1f dB, error max %.0f m, %.0f Hz)\n', ...
            eco, n, r.pico_dB, r.micro_dB, ed, ef);
end
