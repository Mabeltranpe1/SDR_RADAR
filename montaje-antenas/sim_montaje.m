%% sim_montaje.m  -  Montaje de las 2 LPDA del radar pasivo LTE (banda 7, 2652,5 MHz)
% Corre en MATLAB y en Octave (sin toolboxes; solo funciones anonimas).
% Responde 5 preguntas con numeros:
%   1) Que tan ancho es el haz de la LPDA "paleta"  -> sirve barrer con un motor?
%   2) Cuanto atenua una placa metalica la señal directa (difraccion de Fresnel)
%   3) Cuanto aislamiento necesita la antena de vigilancia
%   4) Hacia donde inclinar la vigilancia (elevacion) y que pierden los cables RG6
%   5) Montaje motorizado: tiempo de revisita y precision de angulo
clear; close all; clc;
c = 299792458; f = 2652.5e6; lam = c/f;           % lambda = 11,3 cm
dB = @(x) 10*log10(x);
% En Octave sin entorno grafico se omiten las figuras
graficar = ~exist('OCTAVE_VERSION', 'builtin') || ~isempty(available_graphics_toolkits());
fprintf('lambda = %.1f cm\n\n', 100*lam);

%% 1) GANANCIA -> ANCHO DE HAZ ------------------------------------------------
% Conservacion de la energia: el haz cubre un angulo solido Omega ~ 4*pi/G.
% Con haz "rectangular" de anchos thE x thH (grados): G ~ 41253/(thE*thH).
% Una paleta LPDA de ~25 cm a 2,65 GHz suele tener 7-9 dBi reales; los "12 dB"
% del anuncio probablemente son optimistas. Se muestran los dos casos.
G = [7 8 9 10 12];
hpbw = sqrt(41253 ./ 10.^(G/10));
fprintf('1) Ganancia -> ancho de haz a -3 dB (haz redondo equivalente)\n');
for k = 1:numel(G), fprintf('   %2d dBi -> %3.0f grados\n', G(k), hpbw(k)); end
% Patron simple: lobulo cos^n con el HPBW dado y un piso trasero = -FBR
FBR = 15;                                        % dB, frente-espalda tipico LPDA
patron = @(th, bw) max(cosd(min(abs(th), 90)).^(log(0.5)/log(cosd(bw/2))), 10^(-FBR/10)) ...
                   .* (abs(th) <= 90) + 10^(-FBR/10)*(abs(th) > 90);
fprintf('   Con 9 dBi (%.0f grados) el haz a -10 dB mide ~%.0f grados.\n\n', hpbw(3), ...
        2*fzero(@(t) dB(patron(t, hpbw(3))) + 10, [1 89]));

%% 2) PLACA METALICA DETRAS DE LA VIGILANCIA (difraccion de Fresnel) ------------
% La torre esta lejos comparada con la placa: llega una onda plana. Detras de una
% placa W x W, a una distancia d, el campo se obtiene con el principio de Babinet:
%   E/E0 = 1 - (campo que pasaria por un HUECO del mismo tamaño)
% y el hueco se calcula con las integrales de Fresnel F(v) = int_0^v exp(j*pi*t^2/2) dt,
% con v = x*sqrt(2/(lambda*d)). OJO fisico: justo en el eje detras de una placa simetrica
% las ondas difractadas por los 4 bordes llegan EN FASE (mancha de Arago/Poisson):
% conviene NO poner la antena exactamente centrada o usar una placa irregular.
tt = linspace(0, 40, 400001); dt = tt(2)-tt(1);
Ftab = [0, cumsum((exp(1j*pi*tt(1:end-1).^2/2) + exp(1j*pi*tt(2:end).^2/2))/2*dt)];
Fr  = @(v) sign(v) .* interp1(tt, Ftab, min(abs(v), 40));   % F(v) impar
hueco = @(v1, v2) (Fr(v2) - Fr(v1)) / (1+1j);                 % factor 1D del hueco
E_placa = @(W, H, d, x0, y0) 1 - hueco((-W/2 - x0)*sqrt(2/(lam*d)), (W/2 - x0)*sqrt(2/(lam*d))) ...
                              .* hueco((-H/2 - y0)*sqrt(2/(lam*d)), (H/2 - y0)*sqrt(2/(lam*d)));
% Atenuacion promediada sobre la zona activa de la LPDA (~6 cm = lambda/2) y sobre
% posiciones descentradas, para no depender de la mancha de Arago:
aten_placa = @(W, d, x0) -dB(mean(abs(E_placa(W, W, d, x0 + linspace(-0.03, 0.03, 13), 0)).^2));
Ws = [0.30 0.40 0.50 0.60 0.80 1.00];  ds = [0.05 0.10 0.20 0.30];
fprintf('2) Atenuacion de la placa sola (antena puntual, onda de frente), dB\n');
fprintf('   lado placa:'); fprintf(' %5.0fcm', 100*Ws); fprintf('\n');
for d = ds
    fprintf('   d=%2.0f cm   ', 100*d);
    fprintf(' %7.1f', arrayfun(@(W) aten_placa(W, d, W/6), Ws)); fprintf('\n');
end
% La onda difractada sale del borde y llega a la antena desde un angulo atan((W/2)/d)
% medido desde la parte de ATRAS: la antena la ve casi de costado/espalda y la atenua.
fprintf('   + la antena atenua lo que llega del borde: placa 60 cm a 10 cm -> borde a %.0f grados\n', ...
        atand(0.30/0.10));
fprintf('     de la espalda (= %.0f grados del frente): patron ~ %.0f dB\n', 180-atand(0.30/0.10), ...
        dB(patron(180-atand(0.30/0.10), hpbw(3))));
fprintf('   Sin placa, la torre entra solo con la frente-espalda: -%d dB.\n', FBR);
fprintf('   En la practica los rebotes en suelo y paredes rodean la placa: esperar 15-25 dB\n');
fprintf('   extra en sitio despejado y 30+ dB con un edificio tapando la torre.\n\n');

% Figura: atenuacion vs tamaño y mapa del campo detras de la placa
if graficar
figure('Name', 'Placa'); subplot(1, 2, 1); hold on; grid on;
Wf = linspace(0.2, 1.2, 41);
for d = ds
    plot(100*Wf, arrayfun(@(W) aten_placa(W, d, W/6), Wf), 'LineWidth', 1.5, ...
         'DisplayName', sprintf('antena a %d cm de la placa', round(100*d)));
end
xlabel('Lado de la placa cuadrada (cm)'); ylabel('Atenuacion de la señal directa (dB)');
title('Placa sola (sin contar el patron de la antena)'); legend('Location', 'northwest');
subplot(1, 2, 2);
xg = linspace(-0.5, 0.5, 301); zg = linspace(0.02, 1.0, 200);
mapa = zeros(numel(zg), numel(xg));
for i = 1:numel(zg), mapa(i, :) = dB(abs(E_placa(0.6, 0.6, zg(i), xg, 0)).^2); end
imagesc(100*xg, 100*zg, max(mapa, -40)); axis xy; colorbar; hold on;
plot([-30 30], [0 0], 'w', 'LineWidth', 4);
xlabel('Posicion lateral (cm)'); ylabel('Distancia detras de la placa (cm)');
title('Placa 60x60 cm: |E|^2 (dB) detras. Raya central = mancha de Arago');
end

%% 3) CUANTO AISLAMIENTO HACE FALTA ------------------------------------------
% La cancelacion digital (ECA) no puede bajar la señal directa por debajo del piso
% de ruido del canal; lo que sobre se suma al ruido. Necesitamos:
%   P_directa_vig - aislamiento - C  <=  N   (C = cancelacion digital alcanzable)
RSRP = -76; fs = 3.84e6;                        % USB 2 -> se capturan 3,84 MHz
nsub = fs/15e3;                                 % subportadoras LTE dentro de la captura
Gv = 9; Lcab = 1.5; NF = 8;
Pdir = RSRP + dB(nsub) + Gv - Lcab;             % dBm, vigilancia apuntando a la torre
N = -174 + dB(fs) + NF;
fprintf('3) Señal directa en la vigilancia sin proteccion: %.0f dBm; ruido %.0f dBm -> %.0f dB sobre el ruido\n', ...
        Pdir, N, Pdir - N);
for C = [30 40 50]
    fprintf('   con cancelacion C=%d dB hacen falta %2.0f dB de aislamiento fisico\n', C, max(Pdir - N - C, 0));
end
fprintf('   Ademas, cada dB que baja la señal directa permite subir la ganancia del canal\n');
fprintf('   de vigilancia sin saturar el ADC (eso baja el ruido efectivo).\n\n');

%% 4) ELEVACION Y CABLES ----------------------------------------------------
fprintf('4) Angulo de elevacion del dron visto desde la antena (a 2 m del suelo)\n');
hd = [10 20 30 50]; Rh = [30 50 100 150];
fprintf('   altura\\dist'); fprintf(' %5dm', Rh); fprintf('\n');
for h = hd, fprintf('   %4d m     ', h); fprintf(' %5.0f°', atand((h-2)./Rh)); fprintf('\n'); end
% RG6 (75 ohm) a 2,65 GHz: ~33 dB/100 m; desadaptacion 75->50 ohm: Gamma = 0,2
a_rg6 = 0.33; Gam = (75-50)/(75+50);
Lml = -dB(1 - Gam^2);
fprintf('   Cable RG6 4 m: %.1f dB + desadaptacion 75/50 ohm %.2f dB x2 = %.1f dB por canal\n', ...
        4*a_rg6, Lml, 4*a_rg6 + 2*Lml);
vel = 0.85;                                     % factor de velocidad RG6 (espuma)
fprintf('   Retardo %.1f ns; 1 cm de diferencia = %.2f ns vs celda de rango %.0f ns\n\n', ...
        4/(vel*c)*1e9, 0.01/(vel*c)*1e9, 1/fs*1e9);

%% 5) MONTAJE MOTORIZADO: VALE LA PENA? --------------------------------------
% Revisita = (posiciones del barrido) x (captura + procesado + giro)
Tcpi = 0.2; Tproc = 1.14; Tgiro = 0.3;          % s (procesado medido en la GUI Python)
sector = [180 240];                             % grados utiles (no se puede mirar a la torre)
fprintf('5) Barrido motorizado de la vigilancia (paso = medio haz)\n');
for k = [3 5]
    paso = hpbw(k)/2;
    for s = sector
        npos = ceil(s/paso);
        Trev = npos*(Tcpi + Tproc + Tgiro);
        fprintf('   %2d dBi (haz %2.0f°), sector %3d°: %2d posiciones, revisita %4.1f s -> un dron a 10 m/s se mueve %3.0f m\n', ...
                G(k), hpbw(k), s, npos, Trev, 10*Trev);
    end
end
% Precision de angulo por comparacion de amplitudes entre posiciones vecinas:
% en el borde del haz la pendiente del patron es ~ 12 dB por HPBW (cos^n).
% Una fluctuacion de amplitud de 2-3 dB entre capturas (centelleo del dron,
% multitrayecto) da un error ~ HPBW*(fluct/12).
for fl = [1 3]
    fprintf('   fluctuacion %d dB -> error de angulo ~ %2.0f grados con haz de %2.0f grados\n', ...
            fl, hpbw(3)*fl/12, hpbw(3));
end
fprintf('   Ademas la placa giraria con la antena: al pasar frente a la torre se ciega el canal.\n');
fprintf('   Conclusion: el haz es tan ancho que una antena fija ya cubre el sector de prueba;\n');
fprintf('   el motor da angulo grueso (+-10-20 grados) a costa de perder el dron la mayor parte del tiempo.\n');

%% Figura: patron de la LPDA y haz en el plano horizontal
if graficar
figure('Name', 'Patron LPDA');
th = -180:1:180;
for k = [1 3 5]
    polar(th*pi/180, max(dB(patron(th, hpbw(k))), -25) + 25); hold on;
end
title('Patron aproximado (dB + 25): 7, 9 y 12 dBi, frente-espalda 15 dB');
end
