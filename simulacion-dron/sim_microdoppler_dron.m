%% SIM_MICRODOPPLER_DRON  Doppler del cuerpo y micro-Doppler de helices en radar pasivo LTE
%
% Tutorial paso a paso (MATLAB puro, sin toolboxes; tambien corre en Octave).
% Necesita en la misma carpeta: md_espectrograma.m y md_rotores.m
%
% QUE SIMULA
%   Una torre LTE (banda 7, 2652,5 MHz) ilumina un dron cuadricoptero. El
%   receptor (USRP de 2 canales) tiene:
%     - canal de REFERENCIA: mira a la torre y graba la senal limpia x(t)
%     - canal de VIGILANCIA: mira al cielo y graba
%         directa de la torre (enorme) + rebotes en edificios (quietos)
%         + eco del dron (debil) + ruido
%   El eco del dron = copia de x(t) RETARDADA (por el camino extra) y
%   MULTIPLICADA por una "modulacion" g(t) que lleva toda la fisica del dron:
%         g(t) = [ cuerpo + palas(t) ] * exp(j*2*pi*fd*t)
%   - el cuerpo se mueve a velocidad casi constante -> un tono puro fd (Doppler)
%   - cada pala es una varilla que gira -> modelo de Chen (micro-Doppler)
%
% QUE MUESTRA
%   Figura 1: la firma IDEAL del dron (sin radar, sin ruido): que es lo que
%             queremos llegar a ver.
%   Figura 2: el mapa distancia-Doppler despues de cancelar la directa.
%   Figura 3: el corte en Doppler en la distancia del dron (lineas de las palas).
%   Figura 4: el espectrograma del eco en esa distancia (destellos de las palas).
%
% Edita solo la seccion 1. Corre con F5 (o "Run"). Tarda ~10-30 s.
%
% Referencias: V. C. Chen, "The Micro-Doppler Effect in Radar", cap. 4
% (modelo de pala como varilla rigida); Chadwick 2017 (radar pasivo 3G).

clear; close all; clc;
rng(1);                         % misma "suerte" en cada corrida (reproducible)

%% 1) PARAMETROS EDITABLES ------------------------------------------------

% --- Radar: iluminador y receptor
fc        = 2652.5e6;  % Hz. Portadora LTE de la torre (banda 7)
fs        = 7.68e6;    % Hz. Muestras/s del USRP -> celda de distancia c/fs = 39 m
Tint      = 0.5;       % s.  Tiempo de integracion. Resolucion Doppler = 1/Tint = 2 Hz
Tlote     = 0.125e-3;  % s.  Duracion de cada lote. Doppler visible = +-1/(2*Tlote) = +-4 kHz
                       %     (para el micro-Doppler hace falta MUCHO mas que los +-500 Hz
                       %      de la GUI de alerta: las puntas de las palas van a ~75 m/s)
dist_max  = 600;       % m.  Distancia biestatica maxima del mapa

% --- Escena (receptor en el origen; x = este, y = norte, z = arriba)
d_torre   = 400;             % m.  La torre esta d_torre metros al OESTE del receptor
pos_dron  = [80 50 35];      % m.  Posicion del dron (~100 m del receptor, 35 m de alto)
vel_dron  = [-4 3 0];        % m/s Velocidad del dron (~5 m/s)

% --- Dron de pruebas de m: helice de 132 mm de punta a punta (~5,2 pulgadas)
n_rotores      = 4;      % cuadricoptero. Pon 1 para ver la firma "limpia" de un solo rotor
n_palas        = 2;      % palas por rotor (2 en casi todos los drones de esta clase)
rpm            = 11000;  % vueltas por minuto EN VUELO ESTACIONARIO. Para helices de ~5"
                         %     en drones de 250-300 g: ~9000-14000 rpm (un FPV de carreras
                         %     llega a 20000-30000). Valor supuesto: si sabes el modelo, ajustalo
dispersion_rpm = 3;      % %. Los 4 motores nunca giran exactamente igual
L_pala         = 0.066;  % m. Largo de cada pala = radio de la helice = 132 mm / 2
geometria_real = true;   % true : los 4 motores en un rectangulo (abajo)
                         % false: todos los rotores en el centro del dron (modelo simple)
largo_dron     = 0.20;   % m. Distancia entre centros de motores, de la nariz a la cola
ancho_dron     = 0.16;   % m. Distancia entre centros de motores, de lado a lado
rumbo_dron     = 0;      % grados. Hacia donde apunta la nariz (0 = este, 90 = norte)
giro_yaw       = 0;      % grados/s. Giro del dron sobre su eje vertical (prueba 90)
palas_dB       = -20;    % dB. Potencia TOTAL del eco de las palas respecto al cuerpo.
                         %     Palas de plastico de 6,6 cm (~0,6 lambda): reflejan muy poco.
                         %     Muy incierto: -15 a -25 dB

% --- Niveles de potencia (referidos al ruido del receptor por muestra = 0 dB)
nivel_fisico = true;  % true  = el nivel del eco sale de la ECUACION DE RADAR (seccion 2b)
                      % false = usas eco_dB a mano (modo didactico, p.ej. -10 para ver todo)
eco_dB     = -10;     % dB. Solo se usa si nivel_fisico = false
directa_dB = 50;      % dB. Senal directa de la torre que se cuela en vigilancia

% Ecuacion de radar (mismas suposiciones que simulacion-antenas/sim_presupuesto_enlace.m)
rcs_cuerpo = 0.01;    % m^2. Seccion radar del cuerpo: dron de ~250 g (una moneda grande)
PIRE_dBm   = 59;      % dBm. Potencia radiada efectiva del sector LTE (20 W x 16 dBi)
elev_dB    = 10;      % dB. El dron esta por encima del haz de la torre (que apunta abajo)
carga_dB   = 5;       % dB. La celda no transmite a plena carga
BW_lte     = 15e6;    % Hz. Ancho de banda de la celda (el USRP captura fs de ese ancho)
G_vig_dBi  = 10;      % dBi. Ganancia de la antena de vigilancia
NF_dB      = 8;       % dB. Figura de ruido del USRP-2901 (3 dB con un LNA delante)
cable_dB   = 2;       % dB. Perdidas de cable
margen_dB  = 10;      % dB. Margen de realidad (multitrayecto, desajustes, forma de onda)

guardar_png = false;     % true = guarda las 4 figuras como .png en esta carpeta

%% 2) CONSTANTES Y GEOMETRIA BIESTATICA -----------------------------------
% En un radar pasivo el transmisor (torre) y el receptor estan en sitios
% distintos. Lo que mide el radar es el camino EXTRA que recorre el eco:
%     distancia biestatica = (torre->dron) + (dron->receptor) - (torre->receptor)

c      = 299792458;           % m/s
lambda = c / fc;              % longitud de onda: ~11,3 cm
N      = round(fs * Tint);    % muestras totales por canal

tx = [-d_torre, 0, 30];       % antena de la torre (30 m de alto)
rx = [0, 0, 0];               % receptor
R1 = norm(pos_dron - tx);     % torre -> dron
R2 = norm(pos_dron - rx);     % dron  -> receptor
dist_bi = R1 + R2 - norm(tx - rx);

% Vector biestatico b = u1 + u2 (suma de los dos vectores unitarios
% torre->dron y receptor->dron). Si el dron se desplaza un vector d, la
% longitud del camino cambia en b.d (producto punto). Por eso:
%   - Doppler del cuerpo:   fd = -(b . v) / lambda
%   - fase de un punto r de la pala respecto al centro: -2*pi*(b . r)/lambda
% En un radar monostatico (torre = receptor) |b| = 2: el famoso "2v/lambda".
u1 = (pos_dron - tx) / R1;
u2 = (pos_dron - rx) / R2;
b  = u1 + u2;
angulo_bi = acosd(dot(-u1, -u2));      % angulo torre-dron-receptor
fd_cuerpo = -dot(b, vel_dron) / lambda;

% Las helices giran en el plano horizontal: solo "ven" la parte horizontal de b
b_h = norm(b(1:2));
psi = atan2(b(2), b(1));               % hacia donde apunta b en el plano

%% 2b) NIVEL DEL ECO CON LA ECUACION DE RADAR BIESTATICA -------------------
% La torre radia PIRE; a R1 metros la densidad de potencia es PIRE/(4*pi*R1^2) W/m^2.
% El dron intercepta y re-radia como si tuviera un area rcs_cuerpo (m^2). A R2
% metros esa potencia se reparte en 4*pi*R2^2, y la antena la recoge con area
% efectiva G*lambda^2/(4*pi). Juntando:
%     P_eco = PIRE * G * lambda^2 * rcs / ((4*pi)^3 * R1^2 * R2^2)
% El ruido del receptor por muestra es k*T0*fs*F (fisica estadistica: kT por Hz).
if nivel_fisico
    kB = 1.380649e-23;  T0 = 290;
    Pe_dBW = PIRE_dBm - 30 - elev_dB - carga_dB + G_vig_dBi - cable_dB - margen_dB ...
             + 10*log10(lambda^2 * rcs_cuerpo / ((4*pi)^3 * R1^2 * R2^2)) ...
             + 10*log10(min(1, 0.9*fs/BW_lte));     % solo se captura una parte de la banda
    N_dBW  = 10*log10(kB*T0*fs) + NF_dB;
    eco_dB = Pe_dBW - N_dBW;
end

%% 3) PREDICCIONES TEORICAS (hazlas a mano y compara con las figuras) ---
f_rot   = rpm / 60;                    % vueltas por segundo
v_punta = 2*pi*f_rot*L_pala;           % m/s, velocidad de la punta de la pala
fd_md   = b_h * v_punta / lambda;      % Hz, maximo corrimiento micro-Doppler
if mod(n_palas, 2) == 0
    destellos = n_palas * f_rot;       % palas pares: destellos por segundo
else
    destellos = 2 * n_palas * f_rot;   % palas impares: el doble
end
sep_lineas = n_palas * f_rot;          % Hz, separacion de las lineas espectrales

fprintf('--- Geometria ---\n');
fprintf('lambda = %.1f cm | distancia biestatica = %.0f m | angulo biestatico = %.0f grados\n', ...
        100*lambda, dist_bi, angulo_bi);
fprintf('|b| = %.2f (2 = monostatico) | parte horizontal |b_h| = %.2f\n', norm(b), b_h);
fprintf('--- Predicciones ---\n');
fprintf('Doppler del cuerpo          fd     = %+.1f Hz\n', fd_cuerpo);
fprintf('Velocidad de punta de pala  v      = %.1f m/s\n', v_punta);
fprintf('Ancho micro-Doppler         fd +- %.0f Hz\n', fd_md);
fprintf('Destellos de las palas      %.0f por segundo (uno cada %.1f ms)\n', destellos, 1e3/destellos);
fprintf('Lineas espectrales (palas)  separadas %.0f Hz\n', sep_lineas);

%% 4) MODULACION DEL ECO g(t): CUERPO + PALAS (modelo de Chen) -----------
% Una pala = varilla de largo L que gira. Cada pedacito dl a distancia l del
% eje esta en r = l*[cos(a) sin(a) 0], con a = angulo de giro, y aporta una
% fase -k*l*cos(a - psi), con k = 2*pi*b_h/lambda. Sumando (integrando) a lo
% largo de la pala de 0 a L:
%
%   pala(t) = L * sinc(X) * exp(-j*X),   X = (k*L/2) * cos(a(t) - psi)
%
% con sinc(X) = sin(X)/X. Interpretacion fisica:
%   - exp(-j*X): la fase del CENTRO de la pala -> su Doppler oscila como una
%     sinusoide entre +-fd_md: la "S" del espectrograma.
%   - sinc(X): cuando la pala queda perpendicular a b (cos = 0 -> X = 0), todos
%     sus pedacitos llegan EN FASE y la reflexion es maxima: un DESTELLO
%     (como el brillo de una varilla metalica que gira al sol). El resto del
%     tiempo los pedacitos se cancelan entre si y la pala casi no se ve.

sinc_ = @(X) (sin(X) + (X == 0)) ./ (X + (X == 0));   % sin(X)/X, con sinc(0) = 1
k     = 2*pi*b_h / lambda;
t     = (0:N-1).' / fs;

% Geometria del multirrotor (la cuenta esta en md_rotores.m). Cuadricoptero en X:
% motores delantero-derecho y trasero-izquierdo giran en un sentido, los otros
% dos en el contrario (asi se anulan los torques y el dron no gira solo).
geo.n_palas = n_palas;  geo.L_pala = L_pala;
geo.rumbo   = rumbo_dron*pi/180;  geo.giro = giro_yaw*pi/180;
if geometria_real && n_rotores == 4
    geo.pos = [ largo_dron/2, -ancho_dron/2;     % delantero derecho
                largo_dron/2,  ancho_dron/2;     % delantero izquierdo
               -largo_dron/2,  ancho_dron/2;     % trasero izquierdo
               -largo_dron/2, -ancho_dron/2];    % trasero derecho
    geo.sentido = [1; -1; 1; -1];
else
    geo.pos = zeros(n_rotores, 2);               % todos en el centro
    geo.sentido = (-1).^(1:n_rotores).';
end
if n_rotores > 1
    geo.f_rot = f_rot * (1 + dispersion_rpm/100 * (2*((1:n_rotores).'-1)/(n_rotores-1) - 1));
else
    geo.f_rot = f_rot;
end
geo.a0 = 2*pi*rand(n_rotores, 1);                % angulo inicial de las palas de cada motor
[palas, fase_bujes] = md_rotores(t, lambda, b, geo);
fprintf('Fase de camino de cada motor (grados): %s\n', sprintf('%5.0f ', mod(fase_bujes*180/pi, 360)));
% Escala: la potencia media de las palas queda palas_dB por debajo del cuerpo
palas = palas / sqrt(mean(abs(palas).^2)) * 10^(palas_dB/20);

cuerpo = 1;
g = (cuerpo + palas) .* exp(1j*(2*pi*fd_cuerpo*t + 2*pi*rand));

%% 5) FIGURA 1: FIRMA IDEAL (lo que el radar intentara reconstruir) ------
% Se muestrea g(t) a 1/Tlote (= lo que vera el radar, un valor por lote)
L     = round(Tlote * fs);                 % muestras por lote
g_len = g(1:L:end);
fs_l  = 1 / Tlote;                         % "frecuencia de muestreo lenta"

figure('Name', '1 - Firma ideal', 'Color', 'w', 'Position', [40 420 1100 420]);
% Izquierda: SOLO las palas (sin el cuerpo, que las tapa con su brillo),
% muestreadas mas fino (64 kHz) para ver bien la forma de cada destello.
dec   = round(fs / 64e3);
p_fin = palas(1:dec:end) .* exp(1j*2*pi*fd_cuerpo*t(1:dec:end));
[S, f, tt] = md_espectrograma(p_fin, fs/dec, 48, 4, 512);    % ventana 0,75 ms
subplot(1,2,1);
imagesc(1e3*tt, f, 10*log10(S / max(S(:))));
axis xy; caxis([-40 0]); colormap(jet); colorbar;
xlim([0 30]); ylim(fd_cuerpo + 1.5*fd_md*[-1 1]);
hold on;
plot([0 30], fd_cuerpo*[1 1], 'w--');
plot([0 30], (fd_cuerpo+fd_md)*[1 1], 'w:', [0 30], (fd_cuerpo-fd_md)*[1 1], 'w:');
xlabel('tiempo (ms)'); ylabel('Doppler (Hz)');
title(sprintf('Solo palas (ideal): destellos cada %.1f ms', 1e3/destellos));

subplot(1,2,2);
G = fftshift(abs(fft(g_len .* hann_(numel(g_len)))).^2);
fG = ((0:numel(g_len)-1) - floor(numel(g_len)/2)) * fs_l / numel(g_len);
plot(fG, 10*log10(G / max(G)), 'b');
grid on; xlim(fd_cuerpo + 1.5*fd_md*[-1 1]); ylim([-80 3]);
xlabel('Doppler (Hz)'); ylabel('dB');
title(sprintf('Cuerpo + palas, todo Tint: lineas cada %.0f Hz', sep_lineas));

%% 6) SENAL DE LA TORRE Y LOS DOS CANALES --------------------------------
% Senal tipo LTE: OFDM (muchas subportadoras con datos al azar). Para el
% radar solo importa que parezca RUIDO de banda ancha: su autocorrelacion es
% una aguja, y eso es lo que permite medir el retardo.
nfft_o = 1024; ncp = 72;
nsim   = ceil(N / (nfft_o + ncp));
act    = round(0.45 * nfft_o);
kk     = [2:act+1, nfft_o-act+1:nfft_o];
sc     = zeros(nfft_o, nsim);
sc(kk, :) = sign(randn(numel(kk), nsim)) + 1j*sign(randn(numel(kk), nsim));   % QPSK
s  = ifft(sc, [], 1);
s  = [s(end-ncp+1:end, :); s];          % prefijo ciclico
x  = s(1:N).';
x  = x / sqrt(mean(abs(x).^2));         % potencia 1

% Retardar una senal tau segundos = multiplicar su espectro por exp(-j*2*pi*f*tau)
Xf = fft(x);
ff = [0:ceil(N/2)-1, -floor(N/2):-1].' * fs / N;
retardo = @(d) exp(-2j*pi*ff*d/c);      % d = camino extra en metros

% Parte quieta de la vigilancia: directa + 3 edificios (distancia, nivel relativo)
edif = [150 -26; 320 -30; 500 -40];
H = ones(N, 1);
for q = 1:size(edif, 1)
    H = H + 10^(edif(q,2)/20) * exp(2j*pi*rand) * retardo(edif(q,1));
end
quieto = 10^(directa_dB/20) * ifft(Xf .* H);

% Eco del dron: x retardada por dist_bi y multiplicada por g(t).
% Ojo: las palas se mueven centimetros, mucho menos que la celda de 39 m, asi
% que NO cambian el retardo: solo cambian la FASE. Todo el micro-Doppler vive
% en g(t).
eco = 10^(eco_dB/20) * ifft(Xf .* retardo(dist_bi)) .* g;

ruido = @() (randn(N,1) + 1j*randn(N,1)) / sqrt(2);   % potencia 1 por muestra
vig = quieto + eco + ruido();
ref = 10^(50/20) * x + ruido();

fprintf('--- Niveles en vigilancia ---\n');
fprintf('directa: %+.0f dB | eco cuerpo: %+.1f dB | eco palas: %+.1f dB (ruido = 0 dB)\n', ...
        directa_dB, eco_dB, eco_dB + palas_dB);
fprintf('Dron a %.0f m del receptor y %.0f m de la torre. Integrar %.1f s gana %.0f dB\n', ...
        R2, R1, Tint, 10*log10(N));
clear s sc H Xf;                        % liberar memoria

%% 7) CANCELACION DE LA SENAL DIRECTA (ECA) ------------------------------
% La directa es ~75 dB mas fuerte que el eco: hay que restarla. Se busca la
% mezcla de copias retardadas de la referencia que mejor explica la
% vigilancia (minimos cuadrados) y se resta. Todo lo QUIETO es una copia fija
% y desaparece; el dron (que tiene Doppler) sobrevive.
nlags = ceil(dist_max / (c/fs)) + 1;     % retardos del mapa
ntaps = nlags; nneg = 4;                 % coeficientes del cancelador
Kc = ntaps + nneg;
nf = 2^nextpow2(2*N);
Rf = fft(ref, nf); Sf = fft(vig, nf);
aa = ifft(abs(Rf).^2);  aa = aa(1:Kc);  aa(1) = real(aa(1))*(1 + 1e-7);
bb = ifft(Sf .* conj(Rf));  bb = [bb(nf-nneg+1:nf); bb(1:ntaps)];
w  = toeplitz(aa, conj(aa)) \ bb;
e  = ifft(Rf .* fft(w, nf));
vig_c = vig - e(1+nneg : N+nneg);
clear Rf Sf e;
fprintf('Cancelacion de la directa: %.1f dB\n', 10*log10(mean(abs(vig).^2)/mean(abs(vig_c).^2)));

%% 8) MAPA DISTANCIA-DOPPLER (correlacion por lotes) ----------------------
% 1) se corta en lotes de L muestras; en cada lote, correlacion
%    vigilancia-referencia -> un valor complejo por retardo (distancia)
% 2) la fase de ese valor gira de lote en lote al ritmo del Doppler:
%    una FFT a lo largo de los lotes lo mide
M   = floor((N - nlags) / L);
Rm  = reshape(ref(1:M*L), L, M);
idx = bsxfun(@plus, (1:L+nlags).', (0:M-1)*L);
Sm  = vig_c(idx);
nfl = 2^nextpow2(L + nlags);
Xc  = ifft(fft(Sm, nfl, 1) .* conj(fft(Rm, nfl, 1)), [], 1);
Xc  = Xc(1:nlags, :);                    % retardo x lote = "tiempo lento"
clear Rm Sm idx;

win = hann_(M).';
Y   = fftshift(fft(bsxfun(@times, Xc, win), [], 2), 2);
P   = abs(Y).^2;                         % filas = distancia, columnas = Doppler
dop = ((0:M-1) - floor(M/2)) / (M * Tlote);
dist = (0:nlags-1) * c / fs;
piso = median(P(:));
PdB = 10*log10(P / piso);                % dB sobre el piso de ruido

% Celda del dron: el maximo con |Doppler| > 10 Hz (lo quieto queda en 0 Hz)
Pm = P;  Pm(:, abs(dop) < 10) = 0;  Pm(dist < 40, :) = 0;
[~, im] = max(Pm(:));
[ir, id] = ind2sub(size(Pm), im);
fprintf('--- Deteccion ---\n');
fprintf('Pico del cuerpo: %.0f m (esperado %.0f m, celda de %.0f m), %+.1f Hz (esperado %+.1f Hz), %.1f dB sobre el piso\n', ...
        dist(ir), dist_bi, c/fs, dop(id), fd_cuerpo, PdB(ir, id));
% Las palas: la linea mas fuerte en la fila del dron, lejos del cuerpo. El ruido
% solo (en ~1000 celdas) llega por azar a ~9 dB, asi que se exige > 12 dB.
fuera = abs(dop - dop(id)) > 0.5*sep_lineas & abs(dop - dop(id)) < 1.1*fd_md;
lin_max = max(PdB(ir, fuera));
if lin_max > 12, veredicto = 'SE VEN'; else, veredicto = 'NO se distinguen del ruido'; end
fprintf('Linea de palas mas fuerte: %.1f dB sobre el piso -> las palas %s\n', lin_max, veredicto);

% Para DIBUJAR: el mapa tiene 4000 columnas de 2 Hz y la pantalla ~500 pixeles;
% al achicar, MATLAB puede saltarse justo la columna del dron. Se agrupan de a
% 'ag' columnas quedandose con el maximo (no cambia la deteccion, solo el dibujo).
ag  = 10;
Ma  = floor(M/ag);
PdBv = squeeze(max(reshape(PdB(:, 1:Ma*ag), nlags, ag, Ma), [], 2));
dopv = mean(reshape(dop(1:Ma*ag), ag, Ma), 1);

figure('Name', '2 - Mapa distancia-Doppler', 'Color', 'w', 'Position', [40 40 1100 500]);
subplot(1,2,1);
imagesc(dopv, dist, PdBv); axis xy; caxis([5 max(PdB(:))]); colormap(jet); colorbar;
xlabel('Doppler (Hz)'); ylabel('distancia biestatica (m)');
title(sprintf('Mapa completo (+-%.0f kHz), dB sobre el piso', 1e-3/(2*Tlote)));
subplot(1,2,2);
imagesc(dopv, dist, PdBv); axis xy; caxis([5 max(PdB(:))]); colorbar;
xlim(fd_cuerpo + 1.5*fd_md*[-1 1]);
xlabel('Doppler (Hz)'); ylabel('distancia biestatica (m)');
title('Zoom: cuerpo (punto) y palas (franja horizontal)');

%% 9) FIGURA 3: CORTE EN DOPPLER EN LA DISTANCIA DEL DRON -----------------
ivacia = mod(ir + 4, nlags) + 1;     % una distancia sin dron, para comparar
figure('Name', '3 - Corte Doppler', 'Color', 'w', 'Position', [1160 420 700 420]);
plot(dop, PdB(ir, :), 'b', dop, PdB(ivacia, :), 'Color', [0.6 0.6 0.6]); hold on;
plot(fd_cuerpo + fd_md*[1 1 NaN -1 -1], max(PdB(:))*[-0.3 1 NaN 1 -0.3], 'r--');
grid on; xlim(fd_cuerpo + 1.5*fd_md*[-1 1]);
xlabel('Doppler (Hz)'); ylabel('dB sobre el piso');
legend(sprintf('distancia del dron (%.0f m)', dist(ir)), sprintf('distancia vacia (%.0f m)', dist(ivacia)), ...
       'limite teorico +-fd_{md}', 'Location', 'northeast');
title(sprintf('Pico = cuerpo; peine cada %.0f Hz = palas', sep_lineas));

%% 10) FIGURA 4: ESPECTROGRAMA DEL ECO EN LA DISTANCIA DEL DRON -----------
% Xc(ir, :) es la "grabacion" del dron en tiempo lento (un valor por lote,
% fs_l = 8 kHz). Su espectrograma muestra como cambia el Doppler en el tiempo.
z  = Xc(ir, :).';
tl = (0:M-1).' * Tlote;
% El cuerpo es ~15 dB mas brillante que las palas y su "mancha" tapa los
% destellos. Truco: se estima el tono del cuerpo (frecuencia medida en el mapa,
% amplitud y fase por minimos cuadrados) y se resta. Lo que queda son las palas.
% La frecuencia del mapa tiene error de +-1 Hz (celdas de 2 Hz): en 0,5 s eso ya
% desfasa el tono ~3 rad y la resta falla. Se afina buscando, alrededor de
% dop(id), la frecuencia que mejor "encaja" con z (maximo de |z . tono*|).
fprueba = dop(id) + (-2:0.01:2);
encaje  = abs(exp(-1j*2*pi*tl*fprueba).' * z);
[~, ib] = max(encaje);
fd_fino = fprueba(ib);
fprintf('Doppler del cuerpo afinado: %+.2f Hz (verdadero %+.2f Hz)\n', fd_fino, fd_cuerpo);
tono  = exp(1j*2*pi*fd_fino*tl);
z_pal = z - (tono' * z) / (tono' * tono) * tono;

figure('Name', '4 - Espectrograma', 'Color', 'w', 'Position', [1160 40 700 560]);
[S1, f1, t1] = md_espectrograma(z_pal, fs_l, 16, 2, 256); % ventana 2 ms
subplot(2,1,1);
imagesc(1e3*t1, f1, 10*log10(S1 / max(S1(:)))); axis xy; caxis([-35 0]); colormap(jet); colorbar;
xlim([0 30]); ylim(fd_cuerpo + 1.5*fd_md*[-1 1]);
xlabel('tiempo (ms)'); ylabel('Doppler (Hz)');
title('Sin el cuerpo, ventana 2 ms: DESTELLOS verticales de las palas');
[S2, f2, t2] = md_espectrograma(z, fs_l, 256, 16, 256);   % ventana 32 ms
subplot(2,1,2);
imagesc(t2, f2, 10*log10(S2 / max(S2(:)))); axis xy; caxis([-45 0]); colorbar;
ylim(fd_cuerpo + 1.5*fd_md*[-1 1]);
xlabel('tiempo (s)'); ylabel('Doppler (Hz)');
title('Con el cuerpo, ventana 32 ms: LINEAS horizontales (peine)');

if guardar_png
    nombres = {'fig1_firma_ideal', 'fig2_mapa_rd', 'fig3_corte_doppler', 'fig4_espectrograma'};
    figs = sort(findobj('Type', 'figure'));
    for q = 1:numel(figs)
        print(figs(q), '-dpng', '-r110', [nombres{q} '.png']);
    end
end

%% Funcion auxiliar (en MATLAB las funciones locales van al final del script)
function w = hann_(n)
% Ventana de Hann como columna (la de MATLAB esta en el Signal Processing Toolbox)
w = 0.5 - 0.5*cos(2*pi*(0:n-1).' / (n-1));
end
