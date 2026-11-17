%% COMPARAR_GEOMETRIA  Importa donde estan los motores? (lambda = 11,3 cm)
%
% Compara la firma IDEAL de las palas (sin radar, sin ruido; la cadena del
% radar no cambia su forma) en dos modelos:
%   "centro" : los 4 rotores en el mismo punto (centro del dron)
%   "real"   : motores en un rectangulo de largo_dron x ancho_dron
% Necesita md_rotores.m en la misma carpeta. Tarda unos segundos.

clear; close all; clc;
rng(2);

% --- mismos valores que sim_microdoppler_dron.m
fc = 2652.5e6;  c = 299792458;  lambda = c/fc;
d_torre = 400;  pos_dron = [80 50 35];
n_palas = 2;  L_pala = 0.066;  rpm = 11000;  dispersion_rpm = 3;
largo_dron = 0.20;  ancho_dron = 0.16;

tx = [-d_torre 0 30];
b  = (pos_dron - tx)/norm(pos_dron - tx) + pos_dron/norm(pos_dron);
b_h = norm(b(1:2));

fs = 32e3;  T = 1;  t = (0:round(fs*T)-1).'/fs;     % 1 s -> resolucion 1 Hz
f_rot = rpm/60;
fd_md = b_h*2*pi*f_rot*L_pala/lambda;

pos_real = [ largo_dron/2 -ancho_dron/2;  largo_dron/2 ancho_dron/2;
            -largo_dron/2  ancho_dron/2; -largo_dron/2 -ancho_dron/2];
base.n_palas = n_palas;  base.L_pala = L_pala;  base.sentido = [1;-1;1;-1];
base.rumbo = 0;  base.giro = 0;
f_disp = f_rot * (1 + dispersion_rpm/100 * [-1; -1/3; 1/3; 1]);

espectro = @(x) fftshift(abs(fft(x .* (0.5-0.5*cos(2*pi*(0:numel(x)-1).'/numel(x))))).^2);
f = ((0:numel(t)-1) - floor(numel(t)/2)).' * fs/numel(t);
dBn = @(P, ref) 10*log10(P / ref);

% --- Cuanto cambia la fase de un motor a otro? (la cuenta clave)
fprintf('lambda = %.1f cm, |b_h| = %.2f\n', 100*lambda, b_h);
fprintf('Diferencia maxima de camino entre motores: |b_h| x diagonal = %.1f cm = %.1f lambda\n', ...
        100*b_h*hypot(largo_dron, ancho_dron), b_h*hypot(largo_dron, ancho_dron)/lambda);
fprintf('-> diferencias de fase de hasta %.0f grados entre los ecos de los motores\n', ...
        360*b_h*hypot(largo_dron, ancho_dron)/lambda);

figure('Name', 'Geometria del dron', 'Color', 'w', 'Position', [40 40 1200 780]);

% (a) Una realizacion: mismos angulos iniciales de palas, rpm algo distintas
g = base;  g.f_rot = f_disp;  g.a0 = 2*pi*rand(4,1);
g.pos = zeros(4,2);  Pc = espectro(md_rotores(t, lambda, b, g));
g.pos = pos_real;    Pr = espectro(md_rotores(t, lambda, b, g));
ref = max(Pc);
subplot(2,2,1);
plot(f, dBn(Pc, ref), 'b', f, dBn(Pr, ref), 'r'); grid on;
xlim(1.3*fd_md*[-1 1]); ylim([-60 5]);
xlabel('Doppler (Hz)'); ylabel('dB');
legend('rotores en el centro', 'rectangulo 20x16 cm', 'Location', 'south');
title('(a) Una toma, rpm distintas: mismas lineas, alturas algo distintas');

% (b) Promedio de 40 tomas (angulos de palas al azar, rumbo al azar)
nprom = 40;  Pc = 0;  Pr = 0;
for q = 1:nprom
    g = base;  g.f_rot = f_disp;  g.a0 = 2*pi*rand(4,1);  g.rumbo = 2*pi*rand;
    g.pos = zeros(4,2);  Pc = Pc + espectro(md_rotores(t, lambda, b, g));
    g.pos = pos_real;    Pr = Pr + espectro(md_rotores(t, lambda, b, g));
end
ref = max(Pc);
subplot(2,2,2);
plot(f, dBn(Pc, ref), 'b', f, dBn(Pr, ref), 'r--'); grid on;
xlim(1.3*fd_md*[-1 1]); ylim([-60 5]);
xlabel('Doppler (Hz)'); ylabel('dB');
legend('rotores en el centro', 'rectangulo 20x16 cm', 'Location', 'south');
title(sprintf('(b) Promedio de %d tomas: las dos curvas coinciden', nprom));

% (c) Mismas rpm exactas en los 4 motores: las lineas coinciden e INTERFIEREN.
% Se gira el dron (rumbo) y se mira la potencia de la primera linea del peine.
rumbos = 0:5:360;  Lc = zeros(size(rumbos));  Lr = Lc;
g = base;  g.f_rot = f_rot*ones(4,1);  g.a0 = 2*pi*rand(4,1);
[~, il] = min(abs(f - n_palas*f_rot));                 % celda de la 1a linea
for q = 1:numel(rumbos)
    g.rumbo = rumbos(q)*pi/180;
    g.pos = zeros(4,2);  P = espectro(md_rotores(t, lambda, b, g));  Lc(q) = max(P(il-2:il+2));
    g.pos = pos_real;    P = espectro(md_rotores(t, lambda, b, g));  Lr(q) = max(P(il-2:il+2));
end
ref = max([Lc Lr]);
subplot(2,2,3);
plot(rumbos, dBn(Lc, ref), 'b', rumbos, dBn(Lr, ref), 'r'); grid on; xlim([0 360]);
xlabel('rumbo del dron (grados)'); ylabel('dB');
legend('rotores en el centro', 'rectangulo 20x16 cm', 'Location', 'south');
title(sprintf('(c) rpm IDENTICAS: linea de %.0f Hz al girar el dron', n_palas*f_rot));

% (d) El dron gira sobre su eje a 90 grados/s: los bujes se mueven
g = base;  g.f_rot = f_disp;  g.a0 = 2*pi*rand(4,1);  g.pos = pos_real;
P0 = espectro(md_rotores(t, lambda, b, g));
g.giro = pi/2;  P1 = espectro(md_rotores(t, lambda, b, g));
ref = max(P0);
subplot(2,2,4);
plot(f, dBn(P0, ref), 'b', f, dBn(P1, ref), 'r'); grid on;
xlim(n_palas*f_disp(1) + [-25 40]); ylim([-50 5]);
xlabel('Doppler (Hz)'); ylabel('dB');
legend('sin giro', 'girando 90 grados/s', 'Location', 'south');
title('(d) Zoom a la 1a linea: el giro del dron la ensancha unos Hz');

print(gcf, '-dpng', '-r110', 'fig5_geometria.png');
