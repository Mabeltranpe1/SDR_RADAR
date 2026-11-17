%% sim_presupuesto_enlace.m  -  Radar pasivo LTE con NI USRP-2901: alcance vs ganancia de antena
% No requiere toolboxes. MATLAB R2016b o posterior (usa funciones locales al final).
%
% FISICA (radar biestatico, ecuacion de Friis aplicada dos veces):
%   La torre radia una potencia efectiva EIRP. La onda llega al dron (distancia Rt),
%   el dron re-radia una fraccion dada por su seccion radar sigma (m^2), y esa onda
%   llega a la antena de vigilancia (distancia Rr), que la recoge con area efectiva
%   Ae = G*lambda^2/(4*pi). Resultado:
%
%       P_eco = EIRP * Gs * lambda^2 * sigma / ((4*pi)^3 * Rt^2 * Rr^2)
%
%   Ruido termico del receptor:   N = k*T0*B*F   (F = figura de ruido del USRP)
%
%   Señal directa (torre -> antena de vigilancia, distancia L): llega por la parte
%   de atras/lateral de la antena, atenuada por la relacion frente-espalda (FBR) y por
%   lo que la tape (edificio). Despues de la cancelacion digital (ECA/LMS) queda un
%   residuo C dB por debajo, que se comporta como ruido adicional:
%
%       P_dir = EIRP * (Gs/FBR/blindaje) * lambda^2/(4*pi*L)^2 / C
%
%   Integracion coherente (correlacion cruzada referencia x vigilancia durante T s)
%   da una ganancia B*T (10 MHz x 0.1 s = 1e6 = 60 dB). Esto es lo que hace posible
%   ver un eco que llega muy por debajo del ruido.
%
%       SNR_salida = P_eco / (N + P_dir) * B*T / Lsys
%
% CONSECUENCIA CLAVE: si P_dir >> N (torre cerca), Gs aparece arriba y abajo y se
% cancela: subir la ganancia NO ayuda; ayudan FBR, blindaje y cancelacion. Si N >> P_dir
% (torre lejos), el alcance crece con la ganancia como Gs^(1/4) a Gs^(1/2).
clear; close all; clc;

%% ---------------- PARAMETROS (todas las suposiciones estan aqui) ----------------
p.EIRP   = 59;     % dBm. Sector LTE macro: ~20 W (43 dBm) por portadora x antena ~16 dBi
p.elev   = 10;     % dB.  El dron (arriba, cerca del receptor) cae fuera del haz principal
                   %      de la torre, que apunta hacia abajo (downtilt). MUY incierto: 3-20 dB
p.carga  = 5;      % dB.  LTE con poco trafico no ocupa toda la banda (solo señales de
                   %      referencia/control). 0 dB = celda llena; 5 dB = ~30 % de ocupacion
p.B      = 10e6;   % Hz.  Ancho de banda LTE capturado (5, 10, 15 o 20 MHz segun operador)
p.T      = 0.1;    % s.   Tiempo de integracion coherente (resolucion Doppler 10 Hz)
p.NF     = 8;      % dB.  Figura de ruido USRP-2901 (AD9361), hoja de datos: < 8 dB.
                   %      Con un LNA externo de ~1 dB NF delante: ~3 dB
p.Lcab   = 2;      % dB.  Perdida de cable/conectores (2 m de RG174 a 2 GHz ~ 2 dB)
p.Lsys   = 15;     % dB.  5 dB de perdidas de procesado (ventanas, forma de onda LTE no
                   %      ideal) + 10 dB de MARGEN DE REALIDAD (clutter, multitrayecto,
                   %      dron casi inmovil). Con 5 dB obtienes el caso optimista
p.FBR    = 18;     % dB.  Relacion frente-espalda de la antena de vigilancia (panel tipico 15-20)
p.blind  = 0;      % dB.  Blindaje extra hacia la torre (edificio, malla, terreno). 10-20 dB es facil
p.C      = 50;     % dB.  Cancelacion de señal directa. USRP de 12 bits: 50-60 dB realista
                   %      (con el HackRF de 8 bits se suponian 35 dB)
p.umbral = 13;     % dB.  SNR minima para detectar (Pd ~ 0.9, Pfa ~ 1e-6)

% Barridos. Iluminador real previsto: eNB 525041 junto a la universidad,
% LTE banda 7 FDD, bajada 2652.5 MHz, 15 MHz de ancho de banda, sector hacia el E (83 grados).
% RSRP medido -76 dBm => potencia total en una antena de 0 dBi ~ -76+10*log10(900) = -46 dBm:
% señal directa de sobra para el canal de referencia.
Gs   = [3 6 8 10 12 15];               % dBi, antena de vigilancia
fMHz = [850 1900 2652.5];              % banda 7 (torre real) + alternativas por si cambia
Lm   = [100 300 500 1000];             % m, distancia torre-receptor (la eNB esta al lado)
p.B  = 15e6;                           % la celda real emite 15 MHz
drones = struct('nombre', {'DJI Mini', 'Mavic/Phantom'}, 'rcs', {0.01, 0.05}); % m^2

%% ---------------- TABLA: alcance maximo de deteccion Rr (m) ----------------
fprintf('Alcance de deteccion (m) receptor-dron.  NF=%g dB, C=%g dB, Lsys=%g dB\n', p.NF, p.C, p.Lsys);
for d = 1:numel(drones)
    fprintf('\n== %s (RCS %.2f m^2) ==\n', drones(d).nombre, drones(d).rcs);
    fprintf('%6s %6s %8s |', 'f[MHz]', 'L[m]', 'Pdir/N');
    fprintf(' G=%2d dBi', Gs); fprintf('\n');
    for f = fMHz
        for L = Lm
            [~, dsi] = snr_salida(100, f*1e6, L, 10, drones(d).rcs, p);
            fprintf('%6.0f %6d %6.0fdB |', f, L, dsi);
            for g = Gs
                fprintf(' %8.0f', alcance_max(f*1e6, L, g, drones(d).rcs, p));
            end
            fprintf('\n');
        end
    end
end
fprintf('\nPdir/N > 0 dB: domina la señal directa residual -> la ganancia casi no importa.\n');
fprintf('Pdir/N < 0 dB: domina el ruido termico -> la ganancia SI aumenta el alcance.\n');

%% ---------------- ANCHO DE HAZ que implica cada ganancia ----------------
% Para un haz "redondo": G ~ 41253 / (theta_E * theta_H)  (grados^2)
fprintf('\nGanancia -> ancho de haz aproximado (cuanto cielo cubre la antena):\n');
for g = Gs
    fprintf('  %2d dBi -> ~%3.0f grados\n', g, sqrt(41253/10^(g/10)));
end

%% ---------------- FIGURAS ----------------
gg = linspace(0, 18, 37);
for d = 1:numel(drones)
    figure('Name', drones(d).nombre);
    for i = 1:numel(fMHz)
        subplot(2, 2, i); hold on; grid on;
        for L = Lm
            R = arrayfun(@(g) alcance_max(fMHz(i)*1e6, L, g, drones(d).rcs, p), gg);
            plot(gg, R, 'LineWidth', 1.5, 'DisplayName', sprintf('torre a %d m', L));
        end
        xline(8, ':', '8 dBi'); xline(12, ':', '12 dBi');
        xlabel('Ganancia antena de vigilancia (dBi)'); ylabel('Alcance (m)');
        title(sprintf('%s, LTE %d MHz', drones(d).nombre, fMHz(i)));
        legend('Location', 'northwest');
    end
end

% Efecto del LNA y de la cancelacion (1900 MHz, torre a 1 km, DJI Mini)
figure('Name', 'Que conviene mejorar'); hold on; grid on;
casos = {struct('NF', 8, 'C', 50, 'n', 'USRP solo, C=50 dB'), ...
         struct('NF', 3, 'C', 50, 'n', 'USRP + LNA, C=50 dB'), ...
         struct('NF', 8, 'C', 35, 'n', 'USRP solo, C=35 dB (mala cancelacion)'), ...
         struct('NF', 3, 'C', 60, 'n', 'USRP + LNA, C=60 dB')};
for k = 1:numel(casos)
    q = p; q.NF = casos{k}.NF; q.C = casos{k}.C;
    R = arrayfun(@(g) alcance_max(2652.5e6, 300, g, 0.01, q), gg);
    plot(gg, R, 'LineWidth', 1.5, 'DisplayName', casos{k}.n);
end
xlabel('Ganancia antena de vigilancia (dBi)'); ylabel('Alcance DJI Mini (m)');
title('Banda 7 (2652.5 MHz), torre a 300 m'); legend('Location', 'northwest');

% Efecto del blindaje hacia la torre (clave con la eNB al lado de la universidad)
figure('Name', 'Blindaje hacia la torre'); hold on; grid on;
for blind = [0 10 15 20]
    q = p; q.blind = blind;
    R = arrayfun(@(g) alcance_max(2652.5e6, 300, g, 0.01, q), gg);
    plot(gg, R, 'LineWidth', 1.5, 'DisplayName', sprintf('blindaje %d dB', blind));
end
xlabel('Ganancia antena de vigilancia (dBi)'); ylabel('Alcance DJI Mini (m)');
title('Banda 7, torre a 300 m: tapar la torre vale mas que la ganancia');
legend('Location', 'northwest');

%% ================= FUNCIONES LOCALES =================
function [snr_dB, dsi_dB] = snr_salida(Rr, f, L, Gs, sigma, p)
    % SNR despues de integrar, para un dron a Rr metros del receptor.
    % Geometria: dron perpendicular a la linea torre-receptor -> Rt = sqrt(L^2+Rr^2)
    k = 1.380649e-23; T0 = 290; c = 299792458;
    lam = c/f;
    Rt  = hypot(L, Rr);
    dB  = @(x) 10.^(x/10);
    Peco = dB(p.EIRP - 30 - p.elev - p.carga + Gs - p.Lcab) * lam^2 * sigma ...
           / ((4*pi)^3 * Rt^2 * Rr^2);                                     % W
    N    = k * T0 * p.B * dB(p.NF);                                          % W
    Pdir = dB(p.EIRP - 30 - p.carga + Gs - p.FBR - p.blind - p.Lcab - p.C) ...
           * lam^2 / (4*pi*L)^2;                                             % W (residuo)
    snr_dB = 10*log10(Peco/(N + Pdir) * p.B * p.T) - p.Lsys;
    dsi_dB = 10*log10(Pdir/N);
end

function R = alcance_max(f, L, Gs, sigma, p)
    % Mayor Rr con SNR >= umbral (biseccion en escala logaritmica; SNR decrece con Rr)
    lo = 1; hi = 1e5;
    if snr_salida(lo, f, L, Gs, sigma, p) < p.umbral, R = 0; return; end
    for it = 1:80
        m = sqrt(lo*hi);
        if snr_salida(m, f, L, Gs, sigma, p) >= p.umbral, lo = m; else, hi = m; end
    end
    R = lo;
end
